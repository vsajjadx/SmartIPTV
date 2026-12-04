"""Pointer overlay lifetime, drag fallbacks and receive-rate chart regressions."""
from types import SimpleNamespace
import pytest
from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QMouseEvent, QCursor
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton, QWidget
from PyQt6.QtTest import QTest
import tv_pointer
import tv_transport
from ui_harness import load_application, qt_application, make_player, cleanup_player, settle

def mouse(kind, target, global_pos, button, buttons):
    local=target.mapFromGlobal(global_pos)
    return QMouseEvent(kind,QPointF(local),QPointF(global_pos),button,buttons,Qt.KeyboardModifier.NoModifier)

def drag(target,delta,filter):
    start=target.mapToGlobal(QPoint(12,12))
    left=Qt.MouseButton.LeftButton
    none=Qt.MouseButton.NoButton
    assert filter.eventFilter(target,mouse(QEvent.Type.MouseButtonPress,target,start,left,left))
    assert filter.eventFilter(target,mouse(QEvent.Type.MouseMove,target,start+delta,none,left))
    assert filter.eventFilter(target,mouse(QEvent.Type.MouseButtonRelease,target,start+delta,left,none))

def test_pointer_auto_hide_and_motion_reveal(monkeypatch):
    app=QApplication.instance()
    w=QWidget();w.resize(360,220)
    b=QPushButton("Back",w);b.resize(100,40)
    pointer=tv_pointer.install_back_reveal(w,b)
    pointer.idle_ms=100
    w.show();w.activateWindow()
    try:
        QTest.qWait(20)
        assert b.isVisible()
        QTest.qWait(140)
        assert not b.isVisible(),"stationary back overlay remained visible"
        here=w.mapToGlobal(QPoint(150,80))
        class Cursor:
            pos=staticmethod(lambda:here)
        monkeypatch.setattr(tv_pointer,"QCursor",Cursor)
        monkeypatch.setattr(tv_pointer.QApplication,"widgetAt",lambda p:w)
        pointer.last=here-QPoint(2,0)
        pointer.poll()
        assert b.isVisible()
        QTest.qWait(140)
        assert not b.isVisible()
        pointer.poll()
        assert not b.isVisible(),"stationary pointer resurrected overlay"
        w.hide()
        assert not pointer.timer.isActive()
    finally:w.close();w.deleteLater()

def test_home_and_catalog_real_header_drag():
    m=load_application();qt_application(m)
    p=make_player(m)
    try:
        p.resize(800,600);p.move(40,40);settle(150)
        for home in (True,False):
            if home:
                p._show_home_menu();header=p._home_menu_widget._tv_header
            else:
                p._navigate_from_home("tv");header=p.title_bar
            p.showNormal();p.resize(800,600);p.move(40,40);settle(150)
            assert header.isVisible()
            f=header._tv_drag
            f.native_move=False # simulate failed native operation
            old=p.pos()
            drag(header,QPoint(95,65),f)
            assert p.pos()==old+QPoint(95,65),(home,old,p.pos())
            p.showMaximized();settle(100)
            drag(header,QPoint(110,55),f)
            assert not p.isMaximized() and not p.isFullScreen()
            assert p.width()<p.screen().availableGeometry().width() or p.minimumWidth()>=p.screen().availableGeometry().width()
    finally:cleanup_player(p)

def test_receive_rate_is_not_frame_quality_and_survives_local_rewind():
    fs=QWidget();d=QWidget(fs);d._fs=fs
    fs._player_ref=SimpleNamespace(config_data={})
    chart=tv_transport.SignalChart(d)
    h=chart.history
    stats=SimpleNamespace(displayed_pictures=10,lost_pictures=0,read_bytes=1000,demux_read_bytes=1000)
    h.observe(("ch","tcp://127.0.0.1:100"),stats,1.,(("capture","session"),1000,"capture"))
    for t,count in [(2.,126000),(3.,376000),(4.,376000),(5.,438500)]:
        stats.displayed_pictures+=25
        stats.read_bytes+=500000
        stats.demux_read_bytes+=500000
        h.observe(("ch","tcp://127.0.0.1:100"),stats,t,(("capture","session"),count,"capture"))
    assert list(h.samples)[1:]==[100.,100.,100.,100.]
    assert [v for _,v in h.rate_samples]==[None,1000.,2000.,0.,500.]
    h.observe(("ch","tcp://127.0.0.1:200"),stats,6.,(("capture","session"),563500,"capture"))
    assert len(h.rate_samples)==6 and h.kbps==1000
    assert list(h.samples)==[None]
    chart.resize(220,32)
    image=chart.grab().toImage()
    # The turquoise area uses pixels below the line, not just a single stroke.
    filled=sum(1 for y in range(5,27) for x in range(6,140)
        if (lambda c:c.green()>c.red()+20 and c.green()>c.blue())(image.pixelColor(x,y)))
    assert filled>30,filled
    h.observe(("new","tcp://127.0.0.1:300"),stats,7.,(("capture","new"),1000,"capture"))
    assert list(h.rate_samples)==[(7.,None)]
    h.reset()
    assert not h.rate_samples
    fs.deleteLater()
