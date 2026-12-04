"""Actual live TS + Whisper + (optional) NLLB, in an isolated Windows profile.

A generated voice fixture has known speech intervals; compare the clock-owned
display events against those intervals and the actual VLC playhead.
"""
import os,sys,time,json,threading,subprocess,tempfile,http.server,shutil,wave,argparse
from pathlib import Path
import numpy as np
from PyQt6.QtCore import QCoreApplication,QEvent,Qt
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from ui_harness import load_application,qt_application,make_player,cleanup_player,settle

OUT=Path(__file__).resolve().parents[1]/"native-v160-evidence"
OUT.mkdir(exist_ok=True)
FF=shutil.which("ffmpeg")
APPDATA=Path(os.environ["APPDATA"])
ASR_ROOT=Path(r"C:\SmartIPTV\.hf_cache\models--mobiuslabsgmbh--faster-whisper-large-v3-turbo")
MT_ROOT=APPDATA/"SmartIPTV"/"mt_model_ct2"/"facebook_nllb-200-distilled-600M"
def wait(check,timeout,desc):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        v=check()
        if v:return v
        settle(40)
    raise AssertionError(desc)

def speech(path,text):
    script=r"""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
 $voice=$s.GetInstalledVoices()|Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'en'}|Select-Object -First 1
 if(!$voice){throw 'No local English SAPI voice'}
 $s.SelectVoice($voice.VoiceInfo.Name)
 $fmt=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo -ArgumentList 16000,([System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen),([System.Speech.AudioFormat.AudioChannel]::Mono)
 $s.SetOutputToWaveFile($env:CAPTION_WAV,$fmt)
 $s.Rate=1
 $s.Speak($env:CAPTION_TEXT)
} finally {$s.Dispose()}
"""
    env=os.environ.copy();env.update(CAPTION_WAV=str(path),CAPTION_TEXT=text)
    subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],env=env,check=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
    with wave.open(str(path),"rb") as w:
        assert w.getframerate()==16000 and w.getnchannels()==1 and w.getsampwidth()==2
        a=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").copy()
    nonzero=np.flatnonzero(np.abs(a.astype(np.float32))>500)
    assert len(nonzero)>0
    a=a[max(0,nonzero[0]-400):min(len(a),nonzero[-1]+401)]
    return a

def fixture(work):
    a=speech(work/"speech1.wav","The red train leaves the station.")
    b=speech(work/"speech2.wav","Good morning, welcome to the city.")
    rate=16000
    total=70
    audio=np.zeros(rate*total,dtype="<i2")
    expected=[]
    for i,sec in enumerate(range(2,total-5,6)):
        sample=a if i%2==0 else b
        assert len(sample)<rate*3.2, len(sample)/rate
        audio[rate*sec:rate*sec+len(sample)]=sample
        expected.append([float(sec),sec+len(sample)/rate,"train" if i%2==0 else "morning"])
    wav=work/"voice.wav"
    with wave.open(str(wav),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(audio.tobytes())
    source=work/"speech.ts"
    subprocess.run([FF,"-nostdin","-v","error","-y","-f","lavfi","-i","testsrc2=size=480x270:rate=25","-i",str(wav),"-t",str(total),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","ultrafast","-g","25","-keyint_min","25","-sc_threshold","0","-c:a","aac","-b:a","64k","-f","mpegts",str(source)],check=True,timeout=45)
    return source,expected

def main(target):
    global app,m,p
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    m=load_application();app=qt_application(m)
    rev=(ASR_ROOT/"refs"/"main").read_text().strip()
    snapshot=ASR_ROOT/"snapshots"/rev
    assert (snapshot/"model.bin").is_file()
    from faster_whisper import WhisperModel
    t=time.monotonic()
    asr=WhisperModel(str(snapshot),device=m._SUB_WHISPER_DEVICE,compute_type=m._SUB_WHISPER_COMPUTE,
                     cpu_threads=m._SUB_WHISPER_CPU_THREADS,num_workers=m._SUB_WHISPER_NUM_WORKERS)
    m._whisper_model_cache=asr
    print("ASR loaded",asr.model.device,round(time.monotonic()-t,2),flush=True)
    if target!="source":
        # Use the actual installed data, with an isolated hardlinked model tree.
        dest=Path(m.USER_DATA_DIR)/"mt_model_ct2"/"facebook_nllb-200-distilled-600M"
        dest.mkdir(parents=True,exist_ok=True)
        for f in MT_ROOT.iterdir():
            if f.is_file():
                try:os.link(f,dest/f.name)
                except OSError:shutil.copyfile(f,dest/f.name)
        mt=m._LocalNLLB.instance()
        mt._ensure_loaded()
        sample=mt.translate("The red train leaves the station.","eng_Latn",m._NLLB_LANG_MAP[target])
        assert sample and sample!="The red train leaves the station."
        print("MT",mt._device,target,sample,flush=True)
    p=make_player(m,native_playback=True)
    p.ts_recorder.ffmpeg_finder=lambda:FF
    m._find_ffmpeg=lambda:FF
    p.config_data["settings"].update(ts_auto_record=True,app_language="en")
    p.volume=0
    fs=p._fs_win;h=fs._hybrid_sub
    h._mode="ai"
    h._live_sync_enabled=True;h._auto_delay_enabled=False;h._sync_delay=6.
    h._translation_enabled=target!="source"
    h._translation_target=target if target!="source" else "en"
    h._trans_engine="nllb"
    h._stt_engine="whisper"
    # Preserve the actual overlay painting, just observe its timing.
    events=[]
    original=h.overlay.show_text
    def show(text):
        original(text)
        clock=h._caption_clock
        cue=clock.shown
        if clock.state=="playing" and clock.raw and clock.raw.start is not None and cue is not None and cue.text==text:
            pos=p._ts_playback_absolute()
            events.append({"text":text,"actual":pos,"cue":clock.raw.start+cue.start,"end":clock.raw.start+cue.end,"mono":time.monotonic(),"behind":p.timeshift_status()["behind"]})
            print("CUE",json.dumps(events[-1],ensure_ascii=True),flush=True)
    h.overlay.show_text=show
    with tempfile.TemporaryDirectory() as work:
        source,expected=fixture(Path(work))
        connections=[]
        stop=threading.Event()
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                connections.append(self.path)
                self.send_response(200);self.send_header("Content-Type","video/mp2t");self.end_headers()
                proc=subprocess.Popen([FF,"-nostdin","-v","error","-re","-i",str(source),"-map","0","-c","copy","-flush_packets","1","-f","mpegts","pipe:1"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
                try:
                    while not stop.is_set():
                        chunk=proc.stdout.read(188*40)
                        if not chunk:break
                        self.wfile.write(chunk);self.wfile.flush()
                except OSError:pass
                finally:
                    proc.stdout.close()
                    try:proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=3)
        server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
        server.daemon_threads=True
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        report={}
        try:
            ch={"url":f"http://127.0.0.1:{server.server_port}/speech.ts","name":"Live speech timing test","type":"live","category":"Test","logo":""}
            p.current_items=[ch];p.play_index(0)
            wait(lambda:p.media_player.has_vout() and p._ts_request and p._ts_request.start is not None and not p._ts_seeking and h._mp is p.media_player,22,"initial picture")
            fs._ctrl.show_bar()
            QTest.mouseClick(fs._ctrl._tv_captions,Qt.MouseButton.LeftButton)
            print("enabled",h._enabled,h._live_sync_enabled,flush=True)
            wait(lambda:h._caption_clock.state=="playing" and not p._ts_seeking,45,"caption clock didn't prime")
            print("primed",h._caption_clock.raw.start,h._caption_clock.timeline.frontier,flush=True)
            wait(lambda:len(events)>=3 or not h._enabled,32,"no synchronized speech")
            assert h._enabled and len(events)>=3,(h._caption_clock.state,events)
            assert all(e["cue"]<=e["actual"]+.10 and e["actual"]<=e["end"]+.10 for e in events)
            # Compare media clock to the known spoken intervals, rather than
            # merely asserting that a caption callback matches its own timer.
            cue_errors=[]
            for e in events:
                nearest=min(expected,key=lambda interval:abs(interval[0]-e["cue"]))
                cue_errors.append(e["cue"]-nearest[0])
            assert max(abs(x) for x in cue_errors)<1.5,cue_errors
            if target=="fa":
                assert any(any("\u0600"<=x<="\u06ff" for x in e["text"]) for e in events)
            elif target=="source":
                assert any("train" in e["text"].lower() or "morning" in e["text"].lower() for e in events)
            assert len(connections)==1,connections
            fs._ctrl.show_bar()
            fs._ctrl.grab().save(str(OUT/("caption-dock-"+target+".png")))
            # The caption clock is paused with the actual media, and can replay
            # the previous prepared cues after a retained-buffer seek.
            p.timeshift_toggle_pause()
            old=p._ts_playback_absolute();settle(800)
            assert abs(p._ts_playback_absolute()-old)<.15
            p.timeshift_toggle_pause()
            wait(lambda:not p._ts_seeking,12,"resume")
            first=events[0]
            before=len(events)
            window=p.ts_recorder.window()
            assert p.timeshift_seek_to(max(0.,first["cue"]-window.start-.3))
            wait(lambda:not p._ts_seeking,12,"rewind")
            wait(lambda:len(events)>before,8,"caption on rewind")
            assert len(connections)==1
            report={"target":target,"asr_device":str(asr.model.device),"mt_device":getattr(m._LocalNLLB.instance(),"_device",None) if target!="source" else None,
                    "source_connections":len(connections),"first_events":events[:3],"speech_onset_errors_sec":cue_errors,
                    "overlay_poll_errors_sec":[round(x["actual"]-x["cue"],3) for x in events[:3]],
                    "pause_and_rewind":True,"passed":True}
            print(json.dumps(report,ensure_ascii=True),flush=True)
            (OUT/("caption-"+target+".json")).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        finally:
            h.detach()
            for thread in list(h._retired_workers):
                try:
                    if thread.isRunning():thread.wait(15000)
                except RuntimeError:pass
            if fs.isVisible():fs.stop()
            if fs._vlc_stop_event is not None:fs._vlc_stop_event.wait(4)
            p._ts_stop();p.ts_recorder.wait_stopped()
            if hasattr(p,"_tv_quality"):p._tv_quality.close()
            stop.set();server.shutdown();server.server_close();worker.join(2)
            cleanup_player(p)
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--target",default="source")
    main(parser.parse_args().target)
    import gc
    from PyQt6 import sip
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    gc.collect()
    for window in app.topLevelWidgets():
        if window.parent() is None:window.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    sip.delete(app)
