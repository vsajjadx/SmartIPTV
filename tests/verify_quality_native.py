"""Native quality switching with two real HLS encodings and a live local server."""
import functools,http.server,json,os,shutil,subprocess,tempfile,threading,time
from pathlib import Path
from PyQt6.QtCore import Qt,QCoreApplication
from PyQt6.QtTest import QTest
from ui_harness import load_application,qt_application,make_player,cleanup_player,settle

OUT=Path(__file__).resolve().parents[1]/"native-v160-evidence"
OUT.mkdir(exist_ok=True)
FF=shutil.which("ffmpeg")
assert FF
def wait(check,timeout,desc):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        if check():return
        settle(70)
    raise AssertionError(desc)

def main():
    global app,m,p
    m=load_application();app=qt_application(m);p=make_player(m,native_playback=True)
    p.ts_recorder.ffmpeg_finder=lambda:FF
    p.config_data["settings"].update(ts_auto_record=True,app_language="en")
    p.volume=0
    fs=p._fs_win
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        for tag,w,h in [("low",320,180),("high",640,360)]:
            subprocess.run([FF,"-nostdin","-v","error","-y","-f","lavfi","-i",f"testsrc2=size={w}x{h}:rate=25","-f","lavfi","-i","sine=frequency=440:sample_rate=48000","-t","90","-c:v","libx264","-preset","ultrafast","-g","25","-keyint_min","25","-sc_threshold","0","-c:a","aac","-hls_time","1","-hls_playlist_type","vod","-hls_segment_filename",str(base/f"{tag}-%03d.ts"),str(base/f"{tag}.m3u8")],check=True,timeout=60)
        master="#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-STREAM-INF:BANDWIDTH=400000,RESOLUTION=320x180\nlow.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=1200000,RESOLUTION=640x360\nhigh.m3u8\n"
        start=time.monotonic()
        requests=[]
        class Handler(http.server.SimpleHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                requests.append(self.path)
                if self.path=="/master.m3u8":
                    self.reply(master);return
                if self.path in ("/low.m3u8","/high.m3u8"):
                    tag=self.path.split(".")[0][1:]
                    count=min(90,5+int(time.monotonic()-start))
                    body="#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:1\n#EXT-X-MEDIA-SEQUENCE:0\n"
                    body+="".join(f"#EXTINF:1.0,\n{tag}-{i:03d}.ts\n" for i in range(count))
                    self.reply(body);return
                super().do_GET()
            def reply(self,text):
                body=text.encode()
                self.send_response(200);self.send_header("Content-Type","application/vnd.apple.mpegurl");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Handler,directory=str(base)))
        server.daemon_threads=True
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        report={}
        try:
            url=f"http://127.0.0.1:{server.server_port}/master.m3u8"
            ch={"url":url,"name":"Two-quality test","type":"live","category":"Test","logo":""}
            p.current_items=[ch];p.play_index(0)
            wait(lambda:p.media_player.has_vout() and p._ts_request and p._ts_request.start is not None and not p._ts_seeking,22,"initial picture")
            fs._ctrl.show_bar()
            def select(tag):
                fs._ctrl.show_bar();settle(150)
                QTest.mouseClick(fs._ctrl._tv_quality,Qt.MouseButton.LeftButton)
                c=p._tv_quality
                wait(lambda:c.menu and c.menu.isVisible() and any(a.text().startswith(tag) for a in c.menu.actions()),12,"quality menu")
                a=next(a for a in c.menu.actions() if a.text().startswith(tag))
                assert c.menu.grab().save(str(OUT/("quality-menu-"+tag+".png")))
                old=p._ts_request
                a.trigger();c.menu.close()
                wait(lambda:p._ts_request is not old and p._ts_request is not None and p._ts_request.start is not None and not p._ts_seeking and p.media_player.has_vout(),24,"selected source loaded")
                assert p.current_playing_channel["url"]==url
            select("180p")
            wait(lambda:p.media_player.video_get_size(0)==(320,180),12,"180p resolution")
            report["180p"]=list(p.media_player.video_get_size(0))
            assert p._tv_quality.label()=="180p"
            fs._ctrl.show_bar();settle(200);assert fs._ctrl._tv_quality.text()=="180p"
            select("360p")
            wait(lambda:p.media_player.video_get_size(0)==(640,360),12,"360p resolution")
            report["360p"]=list(p.media_player.video_get_size(0))
            assert p._tv_quality.label()=="360p"
            fs._ctrl.show_bar();settle(200)
            assert fs._ctrl.grab().save(str(OUT/"quality-dock.png"))
            fs._toggle_max_restore();settle(400)
            assert not fs.isFullScreen()
            fs._ctrl_mini.show_bar();settle(200)
            assert fs._ctrl_mini._tv_quality.text()=="360p"
            assert fs._ctrl_mini.grab().save(str(OUT/"quality-mini.png"))
            report["retained_channel_identity"]=p.current_playing_channel["url"]==url
            report["audio_tracks"]=p.media_player.audio_get_track_count()
            assert report["audio_tracks"]>0
            assert p.ts_recorder.window().count>0
            report["timeshift_buffer"]=p.ts_recorder.window().duration
            report["passed"]=True
            (OUT/"quality-report.json").write_text(json.dumps(report,indent=2))
            print(json.dumps(report),flush=True)
        finally:
            if fs.isVisible():fs.stop()
            if fs._vlc_stop_event is not None:fs._vlc_stop_event.wait(4)
            p._ts_stop();p.ts_recorder.wait_stopped()
            if hasattr(p,"_tv_quality"):p._tv_quality.close()
            cleanup_player(p)
            server.shutdown();server.server_close();worker.join(2)
    return report

if __name__=="__main__":
    main()
    import gc
    from PyQt6 import sip
    from PyQt6.QtCore import QEvent
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    gc.collect()
    for w in app.topLevelWidgets():
        if w.parent() is None:w.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    sip.delete(app)
