"""Capture actual Windows UI and the complete 50-piece collection."""
import json,statistics,time
from pathlib import Path
from PyQt6.QtCore import QCoreApplication,QEvent,QRectF
from PyQt6.QtGui import QImage,QPainter,QColor,QFont
from PyQt6.QtWidgets import QApplication
from ui_harness import load_application,qt_application,make_player,cleanup_player,settle
import tv_backgrounds as bg

OUT=Path(__file__).resolve().parents[1]/"native-v170-evidence"
OUT.mkdir(exist_ok=True)
def main():
    global app,m,p
    m=load_application();app=qt_application(m);p=make_player(m)
    report={}
    try:
        p.resize(1250,730);p.showNormal();settle(200)
        c=p._tv_background
        # Compose contact sheets directly from the same internal artwork renderer.
        for mode,animated in (("still",False),("animated",True)):
            specs=[s for s in bg.CATALOG if s.animated==animated]
            sheet=QImage(1500,220*((len(specs)+4)//5),QImage.Format.Format_RGB32)
            sheet.fill(QColor("#111b31"))
            pen=QPainter(sheet);font=QFont("Segoe UI",13);pen.setFont(font)
            for i,s in enumerate(specs):
                x=(i%5)*300+8;y=(i//5)*220+9
                img=bg.render(s.id,284,160,3.8)
                pen.drawImage(x,y,img)
                pen.setPen(QColor("#eaf1ff"));pen.drawText(x+4,y+184,s.en)
            pen.end()
            assert sheet.save(str(OUT/(mode+"-collection.png")))
        for key in ("midnight-glass","home-theater","aurora-ui"):
            c.set(key);settle(100)
            assert p.grab().save(str(OUT/("home-"+key+".png")))
        p._navigate_from_home("tv");settle(150)
        c.set("broadcast-ring");settle(100)
        one=p.grab().toImage()
        c.set("emerald-pulse");settle(100)
        two=p.grab().toImage()
        assert one!=two,"catalog background hidden by opaque stylesheet"
        assert two.save(str(OUT/"catalog-emerald.png"))
        p._show_home_menu();settle(150)
        c.set("purple-flow");settle(200)
        before=c.frames;settle(700);assert c.frames>before
        d=bg.Gallery(p,m._tv_ui);d.show();settle(300)
        assert not c.timer.isActive() and len(d.cards)==50
        assert d.grab().save(str(OUT/"gallery-all.png"))
        d.set_filter("motion");d.choose("aurora-loop");settle(220)
        assert d.preview.timer.isActive() and len(d.cards)==20
        assert d.grab().save(str(OUT/"gallery-motion.png"))
        d.reject();settle(150);assert c.timer.isActive()
        d.deleteLater()
        p.config_data["settings"]["app_language"]="fa"
        d=bg.Gallery(p,m._tv_ui);d.show();settle(250);d.set_filter("still");d.choose("gold-oled");settle(150)
        assert d.grab().save(str(OUT/"gallery-persian.png"))
        d.reject();d.deleteLater();settle(100)
        c.set("none")
        latencies=[]
        for s in bg.CATALOG:
            if not s.animated:continue
            for i in range(5):
                t=time.perf_counter();bg.render(s.id,960,540,i*1.3);latencies.append((time.perf_counter()-t)*1000)
        report={"still_count":30,"animated_count":20,"collection_count":50,
                "render_ms_median":round(statistics.median(latencies),3),
                "render_ms_max":round(max(latencies),3),"render_samples":len(latencies),
                "native_platform":app.platformName(),"preview_only":True,"catalog_changes":True,
                "animation_paused_in_dialog":True,"passed":True}
        (OUT/"report.json").write_text(json.dumps(report,indent=2))
        print(json.dumps(report),flush=True)
    finally:
        p._tv_background.close()
        cleanup_player(p)
    return report
if __name__=="__main__":
    main()
    import gc
    from PyQt6 import sip
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete);gc.collect()
    for window in app.topLevelWidgets():
        if window.parent() is None:window.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    sip.delete(app)
