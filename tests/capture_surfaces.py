"""Render the real settings pages and every owned dialog with isolated data.

Run with the project's Qt/VLC runtime:
    python tests/capture_surfaces.py --output .artifacts/surfaces
The JSON report fails if an owned dialog is omitted or a Qt callback raises.
"""
import argparse
import json
from pathlib import Path
import sys
import traceback
from ui_harness import load_application, qt_application, make_player, fixture_channels, cleanup_player, settle


def capture(output):
    m=load_application();app=qt_application(m);p=make_player(m)
    output.mkdir(parents=True,exist_ok=True)
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QScrollArea, QWidget, QAbstractButton
    from tv_surfaces import PROFILES
    ch=fixture_channels(1)[0]
    p.all_data={kind:fixture_channels(24,kind) for kind in ("live","vod","series")}
    # Discovery and downloads have independent integration tests; this visual
    # inventory does not access the user's LAN or a provider.
    m.CastDialog._scan=lambda self:self._on_found([])
    p._fs_win._hybrid_sub._enabled=False
    factories={
        "AccountManagerDialog":lambda:m.AccountManagerDialog(p,p.config_data),
        "PasswordManagerDialog":lambda:m.PasswordManagerDialog(p),
        "FolderManagerDialog":lambda:m.FolderManagerDialog(p),
        "MultiM3UMergeDialog":lambda:m.MultiM3UMergeDialog(p),
        "SiteEditDialog":lambda:m.SiteEditDialog(p,{"label":"My TV","url":"https://example.invalid"}),
        "ChannelEditDialog":lambda:m.ChannelEditDialog(p,ch),
        "ScheduleDialog":lambda:m.ScheduleDialog(p,ch),
        "WatchHistoryDialog":lambda:m.WatchHistoryDialog(p),
        "StatsDialog":lambda:m.StatsDialog(p.watch_stats,p.epg_manager,ch["name"],p),
        "BandwidthStatsDialog":lambda:m.BandwidthStatsDialog(p.bw_tracker,p),
        "EPGChannelDialog":lambda:m.EPGChannelDialog(p.epg_manager,ch["name"],p),
        "EPGTimelineDialog":lambda:m.EPGTimelineDialog(p.epg_manager,p.all_data["live"],parent=p),
        "GuideDialog":lambda:m._tv_ui.GuideDialog(p,p.all_data["live"],lambda channel:None),
        "CatchupDialog":lambda:m.CatchupDialog({},ch,p),
        "DownloadManagerDialog":lambda:m.DownloadManagerDialog(p),
        "SubtitleSearchDialog":lambda:m.SubtitleSearchDialog("",p,p.config_data),
        "SubtitleNetworkDialog":lambda:m.SubtitleNetworkDialog(p),
        "SubtitleSettingsDialog":lambda:m.SubtitleSettingsDialog(p._fs_win._hybrid_sub,p,show_engine_section=True),
        "SettingsDialog":lambda:m.SettingsDialog(p,p.config_data),
        "FullSettingsWindow":lambda:m.FullSettingsWindow(p,p),
        "ThemeDialog":lambda:m.ThemeDialog(p),
        "ProxySettingsDialog":lambda:m.ProxySettingsDialog(p),
        "_SubscriptionManagerDialog":lambda:m._SubscriptionManagerDialog(p,[]),
        "CastDialog":lambda:m.CastDialog(ch["url"],p),
        "AudioEqualizerDialog":lambda:m.AudioEqualizerDialog(p.media_player,p),
        "VideoFilterDialog":lambda:m.VideoFilterDialog(p.media_player,p.config_data,p),
        "ParentalPinDialog":lambda:m.ParentalPinDialog(parent=p),
        "ParentalControlDialog":lambda:m.ParentalControlDialog(p.config_data,p.all_data,p),
        "CloudBackupDialog":lambda:m.CloudBackupDialog(p),
        "FFmpegSetupDialog":lambda:m.FFmpegSetupDialog(p,"Media playback tools"),
        "_PiPManagerDialog":lambda:m._PiPManagerDialog([],p.all_data,[],p),
        "AppFileDialog":lambda:m.AppFileDialog(p,start_dir=m._fixture_temp.name),
        "StyledTextInputDialog":lambda:m.StyledTextInputDialog(p,"Rename","Display name","Name"),
        "_VpnMsgDialog":lambda:m._VpnMsgDialog(p,"info","Connection status","Your connection settings are ready to review."),
        "_ConfirmDialog":lambda:m._ConfirmDialog(p,"Confirm action","Apply these changes?"),
    }
    assert set(factories)==set(PROFILES),(set(PROFILES)-set(factories))
    errors=[];previous=sys.excepthook
    sys.excepthook=lambda *exc:errors.append("".join(traceback.format_exception(*exc)))
    results=[];dialogs=[]
    try:
        for name,factory in factories.items():
            try:
                dialog=factory();dialogs.append(dialog);dialog.show();settle(110)
                assert dialog.property("tvV3Ready"),"surface was not applied"
                assert not dialog.property("tvV3Failed"),"surface raised an exception"
                header=getattr(dialog,"_tv_v3_header",None)
                if header is not None:
                    assert header.isVisible() and not header.visibleRegion().isEmpty(),"rehosted header is hidden"
                    assert dialog._tv_v3_scroll.isVisible(),"rehosted body is hidden"
                assert any(button.isVisible() and not button.visibleRegion().isEmpty()
                           for button in dialog.findChildren(QAbstractButton)),"no visible dialog actions"
                filename=name.lstrip("_")+".png"
                assert dialog.grab().save(str(output/filename))
                row={"surface":name,"size":[dialog.width(),dialog.height()],"image":filename,"status":"passed"}
                if name=="FullSettingsWindow":
                    for i in range(dialog.stack.count()):
                        dialog.nav.setCurrentRow(i);settle(65)
                        dialog.grab().save(str(output/f"settings-{i:02d}.png"))
                    row["settings_pages"]=dialog.stack.count()
                results.append(row);dialog.hide()
                for timer in dialog.findChildren(QTimer):timer.stop()
            except Exception:
                results.append({"surface":name,"status":"failed","error":traceback.format_exc()})
        settle(400)
    finally:
        sys.excepthook=previous
        cleanup_player(p)
    report={"surfaces":results,"callback_errors":errors,
            "scope":"Real Qt surfaces and original widget bindings, isolated fixtures; no remote playback, AI inference or network services."}
    (output/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    failures=[r for r in results if r["status"]!="passed"]
    print(json.dumps({"surfaces":len(results),"passed":len(results)-len(failures),"failures":failures,"callback_errors":errors},ensure_ascii=False,indent=2))
    if failures or errors:raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,default=Path(".artifacts/surfaces"))
    capture(parser.parse_args().output)
