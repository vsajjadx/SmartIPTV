"""Interactive Windows proof: early rewind over one paced HTTP input, browser, taskbar."""
import os,sys,time,json,threading,subprocess,shutil,tempfile,http.server,ctypes
from pathlib import Path
from PyQt6.QtCore import QCoreApplication,Qt,QPoint,QUrl
QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QCursor
from ctypes import wintypes
from ui_harness import load_application,qt_application,make_player,cleanup_player,settle,fixture_channels
import tv_taskbar,tv_browser

FFMPEG=shutil.which("ffmpeg")
assert FFMPEG, "FFmpeg missing"
OUT=Path(__file__).resolve().parents[1]/"native-v170-playback"
OUT.mkdir(exist_ok=True)
def wait(condition,seconds=15,why="condition"):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        result=condition()
        if result:return result
        settle(45)
    raise AssertionError("Timeout: "+why)

def native_drag(target, dx=85, dy=55):
    """Drive the real Windows mouse only after verifying ownership of the target."""
    u=ctypes.windll.user32
    u.WindowFromPoint.argtypes=[wintypes.POINT]
    u.WindowFromPoint.restype=wintypes.HWND
    u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
    u.GetAncestor.restype=wintypes.HWND
    w=target.window()
    w.raise_();w.activateWindow();settle(160)
    old=w.pos()
    QCursor.setPos(target.mapToGlobal(target.rect().center()))
    settle(160)
    point=wintypes.POINT()
    assert u.GetCursorPos(ctypes.byref(point))
    assert u.GetAncestor(u.WindowFromPoint(point),2)==int(w.winId()), "Pointer does not belong to test window"
    start=(point.x,point.y)
    def send():
        u.mouse_event(0x0002,0,0,0,0)
        try:
            for i in range(1,11):
                u.SetCursorPos(start[0]+dx*i//10,start[1]+dy*i//10)
                time.sleep(.045)
        finally:u.mouse_event(0x0004,0,0,0,0)
    t=threading.Thread(target=send,daemon=True);t.start()
    settle(1000);t.join(2)
    assert (w.pos()-old).manhattanLength()>35,(old,w.pos())
    return [(old.x(),old.y()),(w.pos().x(),w.pos().y())]

def main():
    global app, m, p
    m=load_application();app=qt_application(m)
    user32=ctypes.windll.user32
    hwnd=user32.FindWindowW("Shell_TrayWnd",None)
    assert hwnd
    original=bool(user32.IsWindowVisible(hwnd))
    transitions=[]
    def bar(show):
        user32.ShowWindow(hwnd,5 if show else 0)
        transitions.append(show)
    def visible():return bool(user32.IsWindowVisible(hwnd))
    m._win_taskbar_hide=lambda:bar(False)
    m._win_taskbar_show=lambda:bar(True)
    m.load_browser_sites=lambda:[]
    p=make_player(m,native_playback=True)
    p.ts_recorder.ffmpeg_finder=lambda:FFMPEG
    p.config_data["settings"].update(ts_auto_record=True,app_language="en")
    p.resize(1250,750)
    fs=p._fs_win;results={}
    try:
        assert visible(),"taskbar hidden on normal startup"
        p._tv_background.set("purple-flow",True)
        settle(250)
        assert p._tv_background.timer.isActive()
        p._navigate_from_home("tv");settle(120)
        p._navigate_from_home("web");settle(300)
        tab=p._browser_start
        assert tab is not None
        assert tab._tv_browser_pages.currentWidget() is tab._tv_start
        assert visible(),"browser hid taskbar"
        assert tab.grab().save(str(OUT/"browser-home.png"))
        sites=[{"key":str(i),"label":name,"url":"about:blank"} for i,name in enumerate(("News","Cinema","Sports","Music","Documentaries","Learning"))]
        tab._tv_start.refresh(sites);settle(150)
        assert tab.grab().save(str(OUT/"browser-sites.png"))
        # Explicit user navigation to a local document, then wait for its
        # DOM and rendered title; no external sites or credentials.
        with tempfile.TemporaryDirectory() as work:
            html=Path(work)/"test.html"
            html.write_text("<html><head><title>TV Browser fixture</title></head><body style='background:#253b62;color:white;font:36px sans-serif'><h1>TV Browser fixture</h1><p>Real WebEngine page</p></body></html>",encoding="utf-8")
            tab.url_bar.setText(QUrl.fromLocalFile(str(html)).toString())
            tab._navigate_address()
            wait(lambda:tab.view.title()=="TV Browser fixture",10,"browser document")
            value=[]
            tab.view.page().runJavaScript("document.querySelector('h1').innerText",value.append)
            wait(lambda:value,5,"browser DOM")
            assert value==["TV Browser fixture"]
            settle(250)
            assert tab.grab().save(str(OUT/"browser-page.png"))
            tv_browser.toggle_reader(tab,True);settle(100)
            assert visible() and not p.isFullScreen()
            assert tab.grab().save(str(OUT/"browser-theatre.png"))
            tv_browser.toggle_reader(tab,False)
        tab._wd.stop()
        tab.view.stop()
        p._navigate_from_home("tv")
        settle(350)
        assert p._tv_background.timer.isActive()
        assert visible(),"catalog hid taskbar"
        results["browser"]="local document, DOM, start page, theatre and taskbar passed"
        for codec in ("h264",):
            with tempfile.TemporaryDirectory() as work:
                source=Path(work)/"channel.ts"
                args=["-f","lavfi","-i","testsrc2=size=480x270:rate=25","-f","lavfi","-i","sine=frequency=440:sample_rate=48000","-t","50"]
                args+=["-c:v","libx264","-preset","ultrafast","-g","25","-keyint_min","25","-sc_threshold","0","-c:a","aac"] if codec=="h264" else ["-c:v","mpeg2video","-g","25","-sc_threshold","1000000000","-c:a","mp2"]
                subprocess.run([FFMPEG,"-nostdin","-v","error","-y",*args,"-f","mpegts",str(source)],check=True,timeout=60)
                requests=[]
                stop=threading.Event()
                class Provider(http.server.BaseHTTPRequestHandler):
                    def log_message(self,*a):pass
                    def do_GET(self):
                        requests.append(self.path)
                        self.send_response(200);self.send_header("Content-Type","video/mp2t");self.end_headers()
                        proc=subprocess.Popen([FFMPEG,"-nostdin","-v","error","-re","-i",str(source),"-map","0","-c","copy","-flush_packets","1","-f","mpegts","pipe:1"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
                        try:
                            while not stop.is_set():
                                chunk=proc.stdout.read(188*40)
                                if not chunk:break
                                self.wfile.write(chunk);self.wfile.flush()
                        except (OSError,ConnectionError):pass
                        finally:
                            proc.stdout.close()
                            try:proc.wait(timeout=2)
                            except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=3)
                server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Provider)
                server.daemon_threads=True
                worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
                try:
                    ch={"type":"live","name":"Live fixture "+codec,"url":f"http://127.0.0.1:{server.server_port}/channel.ts","category":"Test","logo":""}
                    p.current_items=[ch]
                    p.play_index(0)
                    assert fs.isVisible()
                    def active():
                        return p.media_player.has_vout() and p.media_player.get_time()>=100 and p._ts_request is not None and p._ts_request.start is not None
                    wait(active,20,"initial native picture "+codec)
                    first_frame=time.monotonic()
                    wait(lambda: not p._tv_background.timer.isActive(),2,"background timer stopped during real playback")
                    frame_count=p._tv_background.frames
                    wait(lambda: not visible(),3,"taskbar hide in full playback")
                    while time.monotonic()-first_frame < 5.0:settle(40)
                    assert frame_count==p._tv_background.frames,"wallpaper animated during VLC playback"
                    results["background_frames_during_playback"]=p._tv_background.frames-frame_count
                    before=p.timeshift_status()
                    assert before["seekable"] and before["buffered"]>=4,before
                    assert before["position"]>2.5,before
                    fs._ctrl.show_bar();fs._ctrl._tick();settle(50)
                    hist=fs._ctrl._tv_signal.history
                    assert hist.rate_kind=="capture",hist.rate_kind
                    rates=[v for _,v in hist.rate_samples if v is not None]
                    assert len(rates)>=2 and max(rates)>0,rates
                    results["capture_rates_kbps"]=rates
                    assert fs._ctrl._tv_signal.grab().save(str(OUT/"receive-area.png"))
                    assert fs._ctrl._seek._live
                    assert fs._ctrl._seek._total==int(before["buffered"]*1000) or fs._ctrl._seek._total>=4000
                    assert fs._ctrl._seek._horizon>=fs._ctrl._seek._total
                    assert fs._ctrl.grab().save(str(OUT/(codec+"-live.png")))
                    # Real button press: rewind five seconds as soon as the
                    # five-second observation expires.
                    original_request=p._ts_request
                    click_elapsed=time.monotonic()-first_frame
                    QTest.mouseClick(fs._ctrl._bb,Qt.MouseButton.LeftButton)
                    assert p._ts_request is not original_request
                    rewind_request=p._ts_request
                    wait(lambda:rewind_request.start is not None and not p._ts_seeking and p.media_player.has_vout() and p.media_player.get_time()>=100,12,"rewind playback "+codec)
                    after=p.timeshift_status()
                    assert rewind_request.start<original_request.start+before["position"],(before,after)
                    assert after["behind"]>2.5,after
                    assert len(requests)==1,requests
                    fs._ctrl.show_bar();fs._ctrl._tick();settle(50)
                    assert fs._ctrl.grab().save(str(OUT/(codec+"-rewound.png")))
                    # Seek the first retained point by clicking the visible
                    # buffered part; then return to the newest segment.
                    QTest.mouseClick(fs._ctrl._seek,Qt.MouseButton.LeftButton,pos=QPoint(6,fs._ctrl._seek.height()//2))
                    earliest=p._ts_request
                    wait(lambda:earliest.start is not None and not p._ts_seeking and p.media_player.has_vout(),12,"first retained point")
                    QTest.mouseClick(fs._ctrl._blive,Qt.MouseButton.LeftButton)
                    live=p._ts_request
                    wait(lambda:live.start is not None and not p._ts_seeking and p.media_player.has_vout(),12,"return to live")
                    assert live.start>=earliest.start
                    QCursor.setPos(fs.mapToGlobal(QPoint(260,175)));settle(250)
                    assert fs._back_button.isVisible()
                    settle(3300)
                    assert not fs._back_button.isVisible()
                    assert not fs._move_handle.isVisible()
                    QCursor.setPos(fs.mapToGlobal(QPoint(280,185)));settle(250)
                    assert fs._back_button.isVisible()
                    results["fullscreen_autohide_and_motion"]=True
                    fs._toggle_max_restore();settle(500)
                    wait(visible,3,"taskbar restored in windowed playback")
                    assert not fs.isFullScreen()
                    QCursor.setPos(fs.mapToGlobal(QPoint(260,175)));settle(200)
                    assert fs._back_button.isVisible()
                    settle(3300)
                    assert not fs._back_button.isVisible(),"back remains visible at idle"
                    settle(300)
                    assert not fs._back_button.isVisible(),"stationary cursor re-opened back"
                    QCursor.setPos(fs.mapToGlobal(QPoint(280,185)));settle(250)
                    assert fs._back_button.isVisible()
                    assert fs._move_handle.isVisible()
                    assert not p._tv_background.timer.isActive()
                    assert p._tv_background.frames==frame_count
                    results["back_autohide_and_motion"]=True
                    fs._ctrl_mini.show_bar();fs._ctrl_mini._tick();settle(50)
                    assert fs._ctrl_mini.grab().save(str(OUT/(codec+"-windowed.png")))
                    results[codec]={"click_seconds_after_first_frame":round(click_elapsed,3),"buffer_before":before["buffered"],"position_before":before["position"],"rewind_target":rewind_request.target,"rewind_actual_start":rewind_request.start,"retained_start":before["window_start"],"behind_after":after["behind"],"provider_connections":len(requests),"taskbar_windowed_visible":visible()}
                    print(codec,results[codec],flush=True)
                finally:
                    if fs.isVisible():fs.stop()
                    pending=fs._vlc_stop_event
                    if pending is not None:pending.wait(4)
                    p._ts_stop()
                    p.ts_recorder.wait_stopped()
                    stop.set();server.shutdown();server.server_close();worker.join(2)
                wait(visible,3,"taskbar restored after stop")
                wait(lambda:p._tv_background.timer.isActive(),3,"animation resumes after stop")
                results["animation_resumed"]=True
        results["taskbar_transitions"]=transitions
        (OUT/"report.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
        print(json.dumps(results),flush=True)
    finally:
        if fs.isVisible():fs.stop()
        if fs._vlc_stop_event is not None:fs._vlc_stop_event.wait(4)
        p._taskbar_policy.close()
        p._tv_background.close()
        cleanup_player(p)
        user32.ShowWindow(hwnd,5 if original else 0)
        settle(80)

if __name__=="__main__":
    main()
    # Release native Qt objects before Python tears down its wrappers.
    import gc
    from PyQt6 import sip
    from PyQt6.QtCore import QEvent
    from PyQt6.QtWidgets import QApplication
    app=QApplication.instance()
    if app is not None:
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        gc.collect()
        for window in app.topLevelWidgets():
            if window.parent() is None:window.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        sip.delete(app)
