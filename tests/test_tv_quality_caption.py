"""Coverage for pinned HLS and timestamped subtitles. No external provider/model."""
import io
import queue
from types import SimpleNamespace
import urllib.request
import numpy as np
from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QWidget, QPushButton, QComboBox
import tv_quality as quality
import tv_caption_sync as captions
from ui_harness import load_application, qt_application, make_player, cleanup_player, settle

MASTER="""#EXTM3U
#EXT-X-VERSION:6
#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="English",DEFAULT=YES,URI="../audio/en.m3u8"
#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="other",NAME="Other",URI="wrong.m3u8"
#EXT-X-STREAM-INF:BANDWIDTH=2000000,RESOLUTION=1280x720,FRAME-RATE=50,AUDIO="sound",CODECS="avc1.64001f,mp4a.40.2"
hi/index.m3u8?token=fixture
#EXT-X-STREAM-INF:BANDWIDTH=500000,RESOLUTION=640x360
low.m3u8
"""

def test_pinned_master_preserves_audio_and_absolute_uris():
    master=quality.parse_master(MASTER,"http://127.0.0.1:1234/ch/master.m3u8")
    assert [v.height for v in master.variants]==[720,360]
    assert master.variants[0].fps==50
    assert "720p" in master.variants[0].label
    pinned=master.pinned(master.variants[0])
    assert pinned.count("#EXT-X-STREAM-INF:")==1
    assert 'URI="http://127.0.0.1:1234/audio/en.m3u8"' in pinned
    assert "wrong.m3u8" not in pinned and "low.m3u8" not in pinned
    assert "http://127.0.0.1:1234/ch/hi/index.m3u8?token=fixture" in pinned
    assert not quality.parse_master("#EXTM3U\n#EXTINF:2,\na.ts","https://example.test/a.m3u8").variants
    server=quality.PinnedMaster()
    try:
        url=server.add(master,master.variants[0])
        with urllib.request.urlopen(url,timeout=3) as response:
            assert response.read().decode()==pinned
        assert url.startswith("http://127.0.0.1:")
    finally:server.close()

def test_quality_controller_selects_route_without_mutating_identity():
    class Player(QObject):
        def __init__(self):
            super().__init__();self.current_playing_channel={"url":"http://127.0.0.1:1234/master.m3u8","type":"live"};self.current_index=0;self.calls=[];self.is_recording=False
            self.status_lbl=SimpleNamespace(setText=lambda t:self.calls.append(t))
        def play_index(self,*args,**kwargs):self.calls.append((args,kwargs))
    p=Player();c=quality.QualityController(p,lambda:None)
    try:
        url=p.current_playing_channel["url"];m=quality.parse_master(MASTER,url)
        assert not c.choose("stale",m,m.variants[0])
        assert c.choose(url,m,m.variants[0])
        assert c.label()=="720p" and c.route(p.current_playing_channel)!=url
        assert p.current_playing_channel["url"]==url
        assert p.calls[-1]==((0,),{"_skip_resume_save":True,"_quality_change":True})
        p.is_recording=True
        assert not c.choose(url,m,None)
        assert c.label()=="720p"
        p.is_recording=False
        assert c.choose(url,m,None)
        assert c.route(p.current_playing_channel)==url and c.label()=="Auto"
    finally:c.close()

def test_caption_timeline_silence_seek_and_progress():
    t=captions.CaptionTimeline()
    t.add("First",1.3,1.1);t.add("",3.,0)
    t.add("Second",4.1,1.7);t.add("",6.,0)
    assert t.at(0.9) is None
    assert t.at(1.3).text=="First"
    assert t.at(2.5) is None
    assert t.at(5.).text=="Second" and t.frontier==6.
    assert t.at(1.5).text=="First"
    t.prune(3.)
    assert t.at(1.5) is None and t.at(5.).text=="Second"
    t.add("invalid",float("nan"),1)
    assert len(t.cues)==1

def test_real_raw_capture_keeps_silent_samples_in_clock():
    m=load_application();qt_application(m)
    rate=m._SUB_AUDIO_SAMPLERATE
    source=np.concatenate([np.zeros(rate//2,dtype="<i2"),np.ones(rate,dtype="<i2")*2500,
                           np.zeros(rate,dtype="<i2"),np.ones(rate//2,dtype="<i2")*3500,
                           np.zeros(rate//2,dtype="<i2")])
    q=queue.Queue();cap=m.RawAudioCaptureThread("tcp://127.0.0.1:1",q)
    cap._proc=SimpleNamespace(stdout=io.BytesIO(source.tobytes()),poll=lambda:0)
    cap._running=True;cap._capture_loop(np);cap._running=False
    chunks=list(q.queue)
    assert len(chunks)>1
    cursor=0
    for _,audio,offset,duration in chunks:
        assert abs(offset-cursor/rate)<1e-7
        assert abs(duration-len(audio)/rate)<1e-7
        cursor+=len(audio)
    assert cursor==len(source)
    assert np.array_equal(np.concatenate([x[1] for x in chunks]),source.astype(np.float32)/32768.)

def test_languages_are_persisted_and_current_removal_selects_valid_target(tmp_path,monkeypatch):
    m=load_application();qt_application(m)
    monkeypatch.setattr(m,"USER_DATA_DIR",str(tmp_path))
    p=make_player(m)
    try:
        h=p._fs_win._hybrid_sub
        h.set_translation_languages(["fa","en","tr","bad","tr"])
        assert h.get_translation_languages()==("fa","en","tr")
        assert h.select_translation_language("tr")
        h.set_translation_languages(["fa","de"])
        assert h.get_translation_target()=="fa"
        assert captions.load_languages(tmp_path/"subtitle_languages.json",m._NLLB_LANG_MAP,"fa")==["fa","de"]
        assert not h.select_translation_language("tr")
        editor=captions.LanguageEditor(h,m._tv_ui,p)
        editor.available.setCurrentIndex(editor.available.findData("fr"));editor.add()
        editor.list.setCurrentRow(1);editor.remove();editor.accept()
        assert h.get_translation_languages()==("fa","fr")
        combo=QComboBox()
        captions.populate_combo(combo,h)
        assert [combo.itemData(i) for i in range(combo.count())]==["fa","fr"]
        assert combo.currentData()=="fa"
        editor.deleteLater()
    finally:cleanup_player(p)
