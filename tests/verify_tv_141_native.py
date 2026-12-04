"""Windows native VLC + actual UI, with generated local video and isolated profile."""
import json
import subprocess
import tempfile
import time
from pathlib import Path
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QHelpEvent
from PyQt6.QtWidgets import QApplication, QPushButton, QToolButton, QAbstractButton
from PyQt6.QtTest import QTest
from ui_harness import load_application, qt_application, make_player, fixture_channels, cleanup_player, settle
import smart_tv_ui as tv

def foreign_icons(root):
    return [{"text":w.text(),"name":w.objectName(),"class":type(w).__name__}
            for w in root.findChildren(QAbstractButton)
            if isinstance(w,(QPushButton,QToolButton)) and w.isVisibleTo(root) and not w.icon().isNull() and not tv.is_theme_icon(w.icon())]

def main():
    out=Path(__file__).parent.parent/"native-v141-evidence"
    out.mkdir(exist_ok=True)
    m=load_application();app=qt_application(m)
    tip=m._GlobalToolTipFilter(app);app._tv_global_tip_filter=tip;app.installEventFilter(tip)
    p=make_player(m,native_playback=True); fs=p._fs_win
    data={}
    with tempfile.TemporaryDirectory() as directory:
        clip=Path(directory)/"channel.ts"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",
                        "testsrc2=size=480x270:rate=25","-t","45","-c:v","libx264","-preset",
                        "ultrafast","-f","mpegts",str(clip)],check=True,timeout=40)
        try:
            p.config_data["settings"].update(ts_auto_record=False,app_language="fa")
            p.resize(1240,720)
            home=p._home_menu_widget
            home.show();settle(300)
            assert home.grab().save(str(out/"home.png"))
            data["home_foreign_button_icons"]=foreign_icons(home)
            assert not data["home_foreign_button_icons"]
            p._navigate_from_home("tv")
            channels=fixture_channels(24)
            for channel in channels:channel["category"]="Fixture"
            channels[0]["url"]=str(clip)
            p.all_data["live"]=channels
            p.nav_state["live"].update(level="items",cat="Fixture")
            p.render_list("live");settle(200)
            view=p.lists["live"]
            item=next(view.item(i) for i in range(view.count())
                      if view.item(i).data(Qt.ItemDataRole.UserRole).get("item",{}).get("url")==str(clip))
            QTest.mouseClick(view.viewport(),Qt.MouseButton.LeftButton,pos=view.visualItemRect(item).center())
            settle(750)
            assert fs.isVisible()
            history=fs._ctrl._tv_signal.history
            assert fs._ctrl_mini._tv_signal.history is history
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                if p.media_player.has_vout() and history.quality is not None and len(history.samples)>=3:break
                settle(100)
            assert p.media_player.has_vout()
            assert history.quality is not None and 0<=history.quality<=100,(history.source,list(history.samples))
            data["vlc_quality"]=history.quality
            data["vlc_kbps"]=history.kbps
            data["quality_samples"]=list(history.samples)
            data["displayed_counter"]=history.previous[1]
            data["lost_counter"]=history.previous[2]
            assert history.previous[1]>0
            for name,bar in (("floating",fs._ctrl),("mini-dock",fs._ctrl_mini)):
                bar.show_bar();settle(180)
                assert bar._tv_signal.isVisibleTo(bar)
                assert bar._tv_signal.value.endswith("%")
                assert not foreign_icons(bar),foreign_icons(bar)
                for child in (bar._tv_signal,bar._tv_captions,bar._tv_timeshift,bar._bplay):
                    event=QHelpEvent(QEvent.Type.ToolTip,QPoint(3,3),child.mapToGlobal(QPoint(3,3)))
                    QApplication.sendEvent(child,event)
                    assert event.isAccepted()
                    assert tip._tip is None or not tip._tip.isVisible()
                assert bar.grab().save(str(out/(name+".png")))
                assert bar._tv_signal.grab().save(str(out/(name+"-chart.png")))
                bar.hide()
            fs._ctrl.show_bar()
            if fs._is_effectively_fullscreen():
                fs._toggle_max_restore();settle(450)
            bar=fs._active_ctrl
            bar.show_bar();settle(200)
            assert bar.grab().save(str(out/"windowed-dock.png"))
            data["native_tooltips_suppressed"]=True
            data["native_docks_checked"]=3
            data["native_platform"]=app.platformName()
            data["screen_dpr"]=app.primaryScreen().devicePixelRatio()
            print(json.dumps(data,ensure_ascii=True),flush=True)
            (out/"report.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
        finally:
            if fs.isVisible():fs.stop()
            if fs._vlc_stop_event is not None:fs._vlc_stop_event.wait(2)
            cleanup_player(p)
            app.removeEventFilter(tip)
            app.processEvents()
    return data

if __name__=="__main__":
    main()
