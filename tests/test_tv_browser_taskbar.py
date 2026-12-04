"""Coverage for living-room browser, live timeline and taskbar ownership."""
import ast
from pathlib import Path
from types import SimpleNamespace
import pytest
from PyQt6.QtCore import Qt, QPoint, QUrl
from PyQt6.QtWidgets import QApplication,QWidget,QStackedWidget,QPushButton
from PyQt6.QtTest import QTest
import tv_taskbar
import tv_browser
from timeshift import BufferWindow
from timeshift_player import TimeShiftPlaybackMixin
from test_timeshift_controller import Harness
from test_tv_transport import _bar_class
from ui_harness import load_application,qt_application,make_player,cleanup_player,settle

@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])

def test_taskbar_only_fullscreen_video_owns_it(app):
    player=QWidget()
    fs=QWidget()
    player._fs_win=fs
    state=["Opening"]
    fs._mp=SimpleNamespace(get_state=lambda:state[0],has_vout=lambda:True)
    player.showMaximized();fs.hide()
    calls=[]
    policy=tv_taskbar.TaskbarPolicy(player,lambda:calls.append("hide"),lambda:calls.append("show"))
    try:
        assert calls==["show"]
        policy.sync()
        player.showFullScreen();policy.sync()
        assert calls==["show"],"catalog fullscreen claimed taskbar"
        player.showMaximized();fs.showFullScreen();policy.sync()
        assert calls==["show"],"opening decoder claimed taskbar"
        state[0]="Playing";policy.sync()
        assert calls[-1]=="hide"
        fs.showNormal();policy.sync()
        assert calls[-1]=="show"
        fs.showFullScreen();policy.sync()
        assert calls[-1]=="hide"
        mini=QWidget();mini.show();player._mini_player=mini;policy.sync()
        assert calls[-1]=="show"
        mini.hide();policy.sync()
        assert calls[-1]=="hide"
        state[0]="Error";policy.sync()
        assert calls[-1]=="show"
        fs.hide()
        stack=QStackedWidget(player);player.right_stack=stack
        tab=QWidget();stack.addWidget(tab);stack.show()
        tab._video_native_fs=True
        player.showFullScreen();tab.show();policy.sync()
        assert calls[-1]=="hide"
        tab._video_native_fs=False;policy.sync()
        assert calls[-1]=="show"
        assert not tv_taskbar.wants_hidden(player)
        mini.deleteLater()
    finally:policy.close();player.hide();fs.hide();fs.deleteLater();player.deleteLater()

def test_live_position_is_decoder_clock_not_fake_live_edge():
    p=Harness();p.is_timeshifting=False
    assert p.timeshift_position_seconds()==5
    status=p.timeshift_status()
    assert status["buffered"]==10 and status["position"]==5
    assert status["seekable"] and status["window_start"]==10
    assert p.timeshift_back(5)
    assert p.ts_recorder.requests[-1].target==10

def test_early_rewind_request_waits_for_real_media():
    p=Harness();p._ts_request.start=None
    p.ts_recorder.current=BufferWindow(active=True)
    assert p.timeshift_back(5)
    assert p._ts_pending_rewind==5
    assert p.timeshift_status()["buffered"]==0 and not p.timeshift_status()["seekable"]
    p.ts_recorder.current=BufferWindow(10,11,1,1000,True)
    p._ts_request.start=10
    p.media_player.time=300
    p._ts_check_edge()
    assert p._ts_pending_rewind is None
    assert p.ts_recorder.requests[-1].target==10
    assert p.is_timeshifting
    p._ts_stop()
    assert p._ts_pending_rewind is None

def test_browser_address_is_explicit_search_or_direct_address(app):
    assert tv_browser.address("example.com").host()=="example.com"
    assert tv_browser.address("http://127.0.0.1:8080/a").port()==8080
    assert tv_browser.address("about:blank").scheme()=="about"
    assert tv_browser.address("nature documentary").host()=="duckduckgo.com"
    assert tv_browser.address("").isEmpty()

def test_browser_starts_even_without_saved_sites(app, monkeypatch,tmp_path):
    m=load_application();qt_application(m)
    if not m.WEBENGINE_OK:pytest.skip("WebEngine unavailable")
    monkeypatch.setattr(m,"load_browser_sites",lambda:[])
    p=make_player(m)
    try:
        p._navigate_from_home("web");settle(160)
        tab=p._browser_start
        assert tab is not None
        assert p.right_stack.currentWidget() is tab
        assert tab._tv_browser_pages.currentWidget() is tab._tv_start
        assert tab._tv_start.entry.isVisible()
        assert not p.isFullScreen()
        assert not tv_taskbar.wants_hidden(p)
        assert not tab._wd.isActive()
        html=tmp_path/"browser.html";html.write_text("<h1>Local browser fixture</h1>",encoding="utf-8")
        tab._tv_start.entry.setText(QUrl.fromLocalFile(str(html)).toString())
        tab._tv_start.go()
        deadline=__import__("time").monotonic()+8
        while __import__("time").monotonic()<deadline and tab.view.url().toLocalFile()!=str(html).replace("\\","/"):
            settle(80)
        assert tab._tv_browser_pages.currentWidget() is tab.view
        assert tab.view.url().isLocalFile()
        tv_browser.toggle_reader(tab,True)
        assert not tab._nav_bar.isVisible() and tab._fs_exit_btn.isVisible()
        assert not p.isFullScreen() and not tv_taskbar.wants_hidden(p)
        tv_browser.toggle_reader(tab,False)
        assert tab._nav_bar.isVisible()
        p._rebuild_browser_panels()
        assert p.right_stack.currentWidget() is tab
        p._open_browser_home()
        assert tab._tv_browser_pages.currentWidget() is tab._tv_start
        tab._wd.stop()
        tab.view.stop()
    finally:
        cleanup_player(p)
