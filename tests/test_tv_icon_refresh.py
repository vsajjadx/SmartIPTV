"""Regression coverage for the v1.4.1 TV icon refresh and signal presentation."""
from pathlib import Path
from types import SimpleNamespace
import pytest
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QHelpEvent, QIcon, QPixmap, QColor
from PyQt6.QtWidgets import QApplication, QMenu, QPushButton, QStyle, QToolButton, QWidget
import smart_tv_ui as tv
import tv_iconography as art
import tv_transport as transport
from tv_surfaces import _semantic_icon, NATIVE_ICONS


@pytest.fixture
def app():
    a=QApplication.instance() or QApplication([])
    tv.setup_application(a)
    return a


def test_all_theme_icons_and_native_standard_pixmaps(app):
    assert set(tv.ICONS)==set(art.GLYPHS)
    assert len(art.GLYPHS)>=121
    for key in art.GLYPHS:
        for size in (16,24,48):
            icon=tv.icon(key,size=size)
            assert tv.is_theme_icon(icon), key
            image=icon.pixmap(size,size).toImage()
            assert not image.isNull()
            assert any(image.pixelColor(x,y).alpha()>0 for x in range(size) for y in range(size)), key
    for standard in QStyle.StandardPixmap:
        if standard.name=="SP_CustomBase":continue
        assert standard.name in NATIVE_ICONS
        assert tv.is_theme_icon(app.style().standardIcon(standard)),standard.name
    assert _semantic_icon(tv.__dict__,"\U0001f4fa Add to Multi-View")[0]=="multiview"
    assert _semantic_icon(tv.__dict__,"Exit")[0]=="power"
    assert _semantic_icon(tv.__dict__,"Live subtitles")[0]=="cc"
    assert tv.icon("tv").pixmap(32,32).toImage()!=tv.icon("series").pixmap(32,32).toImage()


def test_hover_events_suppressed_only_for_docks(app):
    dock=QWidget()
    child=QPushButton("Play",dock)
    child.setToolTip("old explanation")
    menu=QMenu(child)
    outside=QPushButton()
    transport.install_no_hover_tips(dock)
    for widget in (dock,child,menu):
        event=QHelpEvent(QEvent.Type.ToolTip,QPoint(3,3),QPoint(3,3))
        assert app._tv_no_hover_tips.eventFilter(widget,event)
        assert event.isAccepted()
    event=QHelpEvent(QEvent.Type.ToolTip,QPoint(3,3),QPoint(3,3))
    assert not app._tv_no_hover_tips.eventFilter(outside,event)
    assert child.toolTip()=="old explanation" # not displayed; legacy command metadata
    dock.deleteLater(); outside.deleteLater()


def test_sampling_is_shared_throttled_and_retune_discards_stale_data(app, monkeypatch):
    fs=QWidget()
    fs._player_ref=SimpleNamespace(config_data={"settings":{"app_language":"fa"}})
    a=QWidget(fs);a._fs=fs
    b=QWidget(fs);b._fs=fs
    a._tv_signal=transport.SignalChart(a); b._tv_signal=transport.SignalChart(b)
    a._ch=b._ch={"url":"fixture://channel"}
    stats=dict(displayed_pictures=10,lost_pictures=0,read_bytes=1000,demux_read_bytes=1000)
    calls=[]
    class Media:
        def get_mrl(self):return "fixture://video"
        def get_stats(self,s):
            vars(s).update(stats);calls.append(1);return True
    mp=SimpleNamespace(get_media=Media)
    fs._mp=a._mp=b._mp=mp
    now=[10.]
    monkeypatch.setattr(transport.time,"monotonic",lambda:now[0])
    vlc=SimpleNamespace(MediaStats=SimpleNamespace)
    transport.sample_playback_signal(a,vlc)
    assert a._tv_signal.value=="\u2014"
    now[0]+=1.
    stats.update(displayed_pictures=28,lost_pictures=2,read_bytes=126000)
    transport.sample_playback_signal(b,vlc)
    transport.sample_playback_signal(a,vlc)
    assert len(calls)==2
    assert a._tv_signal.value==b._tv_signal.value=="90%"
    assert a._tv_signal.history.kbps==1000
    now[0]+=1.
    transport.sample_playback_signal(a,vlc)
    assert a._tv_signal.value=="\u2014"
    assert list(a._tv_signal.history.samples)==[None,90.,None]
    for width in (112,138,220):
        a._tv_signal.resize(width,32)
        a._tv_signal.show()
        assert a._tv_signal.grab().width()==width
    a._ch=b._ch={"url":"fixture://new"}
    transport.sample_playback_signal(a,vlc)
    assert list(a._tv_signal.history.samples)==[None]
    fs._mp=None
    transport.sample_playback_signal(a,vlc)
    assert list(a._tv_signal.history.samples)==[]
    fs.deleteLater()


def test_home_ignores_saved_local_chrome_icons_and_keeps_original_file(app,tmp_path):
    from ui_harness import load_application, qt_application, make_player, cleanup_player, settle
    module=load_application();qt_application(module)
    player=make_player(module)
    path=tmp_path/"old-icon.png"
    pix=QPixmap(48,48);pix.fill(QColor("#ff00ff"));pix.save(str(path))
    try:
        state=player.config_data.setdefault("ui_state",{})
        state["tile_icons"]={"tv":str(path)}
        state["search_icon_path"]=str(path)
        # Reconstruct the actual home menu from the persisted legacy state.
        home=module.HomeMenuWidget(player)
        home.resize(1200,700);home.show();settle(150)
        assert "tile_icons" not in state and "search_icon_path" not in state
        assert path.exists()
        assert tv.is_theme_icon(home._tile_btns["tv"].icon())
        assert tv.is_theme_icon(home._search_icon_btn.icon())
        assert home._tile_btns["tv"].contextMenuPolicy()!=Qt.ContextMenuPolicy.CustomContextMenu
        assert home._search_icon_btn.contextMenuPolicy()!=Qt.ContextMenuPolicy.CustomContextMenu
        assert home._tile_btns["tv"].icon().pixmap(48,48).toImage()!=pix.toImage()
        home.close();home.deleteLater()
    finally:cleanup_player(player)


def test_foreign_button_icon_replaced_by_semantic_art(app):
    skin=tv.LegacySkin(app);app.installEventFilter(skin)
    parent=QWidget();button=QToolButton(parent)
    old=QPixmap(24,24);old.fill(QColor("#fa00fa"))
    button.setText("Search");button.setIcon(QIcon(old))
    try:
        parent.show();button.show();app.processEvents()
        assert tv.is_theme_icon(button.icon())
        assert button.icon().cacheKey()==tv.icon("search").cacheKey()
    finally:
        app.removeEventFilter(skin)
        parent.close();parent.deleteLater()


def test_file_picker_locations_use_one_semantic_icon(app, tmp_path, monkeypatch):
    from ui_harness import load_application, qt_application, settle
    m=load_application();qt_application(m)
    locations=[("Home",str(tmp_path),"home"),("Documents",str(tmp_path),"file"),("Local Disk (C:)",str(tmp_path),"drive"),("Network Drive",str(tmp_path),"network")]
    monkeypatch.setattr(m,"_afd_quick_locations",lambda:locations)
    dialog=m.AppFileDialog(start_dir=str(tmp_path));dialog.show();settle(110)
    try:
        for i,(label,path,key) in enumerate(locations):
            item=dialog.sidebar.item(i)
            assert item.text()==label
            assert item.icon().cacheKey()==tv.icon(key).cacheKey()
            assert item.data(Qt.ItemDataRole.UserRole)==path
        assert dialog.btn_up.icon().cacheKey()==tv.icon("up").cacheKey()
    finally:dialog.close();dialog.deleteLater()
