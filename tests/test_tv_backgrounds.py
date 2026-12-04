"""Built-in background collection and runtime integration regression tests."""
import hashlib
from pathlib import Path
import time

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication,QWidget
from PyQt6.QtTest import QTest
import tv_backgrounds as bg
from ui_harness import load_application,qt_application,make_player,cleanup_player,settle

def fingerprint(image):
    bits=image.constBits();bits.setsize(image.sizeInBytes())
    return hashlib.sha256(bytes(bits)).hexdigest()

def test_catalog_is_50_distinct_rendered_artworks():
    assert len(bg.CATALOG)==50
    assert len(bg.BY_ID)==50
    assert sum(s.animated for s in bg.CATALOG)==20
    unique=set()
    for s in bg.CATALOG:
        first=bg.render(s.id,320,180,0)
        second=bg.render(s.id,320,180,s.period*.34)
        loop=bg.render(s.id,320,180,s.period)
        assert not first.isNull() and first.size()==second.size()
        h=fingerprint(first)
        assert h not in unique,s.id
        unique.add(h)
        assert fingerprint(loop)==h,s.id
        assert (fingerprint(second)!=h)==s.animated,s.id
        assert first.pixelColor(10,10).alpha()==255

def test_migration_never_opens_or_deletes_user_wallpaper(tmp_path):
    old=tmp_path/"personal-wallpaper.jpg";old.write_bytes(b"not an image")
    cfg={"home_wallpaper":str(old),"home_video_wallpaper":"Z:/unavailable/old.mp4","accounts":[{"label":"keep"}],"settings":{"volume":80}}
    options,changed=bg.normalize(cfg)
    assert changed and options=={"id":bg.DEFAULT_ID,"motion":True}
    assert old.read_bytes()==b"not an image"
    assert "home_wallpaper" not in cfg and "home_video_wallpaper" not in cfg
    assert cfg["accounts"]==[{"label":"keep"}] and cfg["settings"]["volume"]==80
    options,changed=bg.normalize(cfg)
    assert not changed
    cfg["tv_background"]={"id":"C:/anything.png","motion":False}
    assert bg.normalize(cfg)[0]=={"id":bg.DEFAULT_ID,"motion":False}

def test_gallery_filters_preview_cancel_and_persist(monkeypatch):
    m=load_application();qt_application(m)
    p=make_player(m)
    try:
        p.resize(1200,700);settle(150)
        c=p._tv_background
        c.set(bg.DEFAULT_ID)
        saved=[]
        monkeypatch.setattr(p,"save_ui_state",lambda:saved.append(dict(c.options)))
        d=bg.Gallery(p,m._tv_ui)
        d.show();settle(200)
        assert len(d.cards)==50
        d.set_filter("still");assert len(d.cards)==30
        d.set_filter("motion");assert len(d.cards)==20
        target=d.cards[0][0];d.choose(target);settle(100)
        assert d.preview.timer.isActive()
        assert c.options["id"]==bg.DEFAULT_ID and not c.timer.isActive()
        d.reject();settle(100)
        assert not d.preview.timer.isActive() and c.options["id"]==bg.DEFAULT_ID and not saved
        d.deleteLater()
        d=bg.Gallery(p,m._tv_ui)
        d.show();settle(100)
        d.choose(target);d.toggle.setChecked(False)
        d.accept();settle(100)
        assert c.options=={"id":target,"motion":False}
        assert saved==[c.options] and not c.timer.isActive()
        assert p.config_data["tv_background"]==c.options
        d.deleteLater()
    finally:cleanup_player(p)

def test_motion_pauses_in_player_and_tray_and_returns_to_catalog():
    m=load_application();qt_application(m)
    p=make_player(m)
    try:
        p.resize(1100,650);settle(100)
        c=p._tv_background;c.set("flowing-glass",True)
        settle(280)
        assert c.timer.isActive()
        f=c.frames;settle(200);assert c.frames>f
        p._navigate_from_home("tv");settle(120)
        assert isinstance(p._root_stack.currentWidget(),bg.BackgroundPage)
        f=c.frames;settle(200);assert c.frames>f
        p.hide();settle(250);f=c.frames
        assert not c.timer.isActive() and not c.watch.isActive()
        settle(200);assert c.frames==f
        p.showNormal();settle(250);assert c.timer.isActive()
        # A visible player window stops motion, even while main is visible.
        old=p._fs_win;probe=QWidget();p._fs_win=probe
        probe.show();settle(350);assert not c.timer.isActive()
        f=c.frames;settle(250);assert c.frames==f
        probe.hide();settle(350);assert c.timer.isActive()
        p._fs_win=old;probe.deleteLater()
        c.set("none");settle(100)
        assert not c.timer.isActive() and not c.watch.isActive()
        f=c.frames;settle(200);assert c.frames==f
    finally:cleanup_player(p)
