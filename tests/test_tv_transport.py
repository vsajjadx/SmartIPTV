"""Exercise the production floating bar with real Qt controls, without streams.

Only the four required production classes are compiled, avoiding application
startup (GPU registry writes, saved accounts, model/network work). The dock's
widget constructors and signal connections are unchanged from SmartIPTV.py.
"""
import ast
import datetime
import os
from pathlib import Path
import time
from typing import Optional
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QAbstractButton, QWidget

import smart_tv_ui as tv
import tv_transport


def _bar_class(name="_FloatingControlBar"):
    path = Path(__file__).resolve().parents[1] / "SmartIPTV.py"
    source = ast.parse(path.read_text(encoding="utf-8-sig"))
    names = {"_SpeedGraphWidget", "_VlcSeekBar", "_BarEdgeGrip", name}
    module = ast.Module(body=[node for node in source.body
        if isinstance(node, ast.ClassDef) and node.name in names], type_ignores=[])
    namespace = {"_tv_ui": tv, "__file__": str(path), "datetime": datetime,
                 "time": time, "CONFIG_FILE": os.devnull}
    exec("from PyQt6.QtCore import *\nfrom PyQt6.QtGui import *\nfrom PyQt6.QtWidgets import *", namespace)
    exec(compile(module, str(path), "exec"), namespace)
    return namespace[name]


def _hybrid_factories():
    """Keep the actual AI control types/data without starting AI workers."""
    path = Path(__file__).resolve().parents[1] / "SmartIPTV.py"
    source = ast.parse(path.read_text(encoding="utf-8-sig"))
    hybrid = next(node for node in source.body
        if isinstance(node, ast.ClassDef) and node.name == "HybridSubtitleSystem")
    methods = {"make_toggle_button", "_style_toggle_btn", "_sync_toggle_ui", "make_proxy_button", "make_mode_selector"}
    body = [node for node in hybrid.body if isinstance(node, ast.FunctionDef) and node.name in methods]
    cls = ast.ClassDef(name="Factories", bases=[], keywords=[], body=body, decorator_list=[])
    namespace = {"_tv_ui": tv, "Optional": Optional}
    exec("from PyQt6.QtWidgets import *", namespace)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), str(path), "exec"), namespace)
    obj = namespace["Factories"]()
    obj._enabled = False
    obj._mode = "auto"
    obj._toggle_btns = []
    obj._proxy_btns = []
    obj._mode_combos = []
    obj.events = []
    def toggle():
        obj.events.append("toggle")
        obj._enabled = not obj._enabled
        obj._sync_toggle_ui()
    obj.toggle_enabled = toggle
    obj._open_network_dialog = lambda: obj.events.append("network")
    obj.set_mode = lambda mode: obj.events.append(("mode", mode))
    return obj


class _Player:
    def __init__(self):
        self.config_data = {"app_language": "en", "ui_state": {}}
        self.calls = []
        self._pb_speed_idx = 2
        self.current_playing_channel = {"name": "Fixture", "url": "fixture://one"}
        self.favorites = []

    def play_prev(self): self.calls.append("previous")
    def play_next(self): self.calls.append("next")
    def start_stop_recording(self): self.calls.append("record")
    def toggle_pip(self): self.calls.append("pip")
    def download_current(self): self.calls.append("download")
    def open_cast_dialog(self): self.calls.append("cast")
    def toggle_osd(self): self.calls.append("channels")
    def open_epg_dialog(self): self.calls.append("guide")
    def open_multiview_dialog(self): self.calls.append("multiview")
    def open_equalizer_dialog(self): self.calls.append("equalizer")
    def open_full_settings(self): self.calls.append("settings")
    def open_video_filters_dialog(self): self.calls.append("filters")
    def toggle_favorite(self, channel, added): self.calls.append(("favorite", channel, added))
    def _apply_playback_speed(self): self.calls.append(("speed", self._pb_speed_idx))
    def _schedule_config_save(self): pass


class _Media:
    def __init__(self):
        self.time = 20_000
        self.playing = True
        self.adjustments = []

    def get_time(self): return self.time
    def set_time(self, value): self.time = value
    def get_length(self): return 100_000
    def is_playing(self): return self.playing
    def pause(self): self.playing = False
    def play(self): self.playing = True
    def audio_set_volume(self, value): pass
    def video_set_adjust_int(self, option, value): self.adjustments.append((option, value))
    def video_set_adjust_float(self, option, value): self.adjustments.append((option, value))


@pytest.fixture(scope="module")
def application():
    app = QApplication.instance() or QApplication([])
    tv.setup_application(app)
    tv_transport.install(tv.__dict__)
    app.setQuitOnLastWindowClosed(False)
    skin = tv.LegacySkin(app)
    app.installEventFilter(skin)
    yield app
    app.removeEventFilter(skin)


@pytest.fixture
def dock(application, request):
    fs = QWidget()
    fs.resize(1200, 800)
    fs._player_ref = _Player()
    setting = getattr(request, "param", False)
    if setting == "fa":
        fs._player_ref.config_data["settings"] = {"app_language": "fa"}
    fs._hybrid_sub = _hybrid_factories() if setting is True else None
    fs.show()
    bar = _bar_class()(fs)
    bar._mp = _Media()
    bar._ch = {"type": "vod", "name": "Evening programme", "url": "fixture://one"}
    bar._title.setText("Evening programme")
    bar._tv_interaction.sync_state()
    bar.move(50, 500)
    bar.show()
    QTest.qWait(20)
    yield bar
    for timer in fs.findChildren(QTimer):
        timer.stop()
    bar._tv_tools_popup.hide()
    fs.hide()
    fs.deleteLater()
    QApplication.processEvents()


@pytest.mark.parametrize("width", [420, 540, 860, 1280])
def test_primary_controls_fit_and_do_not_overlap_at_each_width(dock, width):
    dock.resize(width, tv_transport.DOCK_HEIGHT)
    tv_transport.reflow_transport(dock)
    QTest.qWait(10)
    assert dock.height() == 138
    row = [dock._tv_channels, dock._transport_container, dock._tv_volume, dock._tv_more]
    for widget in row + [dock._seek_container, dock._htitle]:
        assert dock.rect().contains(widget.geometry()), (width, widget.objectName(), widget.geometry())
    for a, b in zip(row, row[1:]):
        assert not a.geometry().intersects(b.geometry()), (width, a.geometry(), b.geometry())
    for name in ("_bp", "_bb", "_bplay", "_bf", "_bn"):
        button = getattr(dock, name)
        assert button.isVisibleTo(dock)
        assert button.width() >= 34
    assert not dock._img_panel.isVisibleTo(dock)


def test_backend_bound_actions_survive_rehosting(dock):
    popup = dock._tv_tools_popup
    assert set(popup.actions) >= {
        "_bsub", "_baudio", "_brec", "_basp", "_bpip", "_bautoplay", "_bshot",
        "_bsleep", "_bdl", "_bcast", "guide", "multiview", "audio", "settings",
        "favorite", "reset_picture", "filters", "copy_url",
    }
    for name in ("_bsub", "_baudio", "_brec", "_basp", "_bpip", "_bautoplay", "_bshot", "_bsleep", "_bdl", "_bcast"):
        assert popup.actions[name] is getattr(dock, name)
        assert popup.isAncestorOf(getattr(dock, name))
    dock._bp.click()
    dock._bn.click()
    dock._tv_channels.click()
    for name in ("_brec", "_bpip", "_bdl", "_bcast", "guide", "multiview", "audio", "settings", "filters", "favorite"):
        popup.actions[name].click()
    calls = dock._fs._player_ref.calls
    assert calls[:12] == ["previous", "next", "channels", "record", "pip", "download",
                         "cast", "guide", "multiview", "equalizer", "settings", "filters"]
    assert calls[12][0] == "favorite" and calls[12][2] is True


def test_picture_sliders_and_speed_keep_their_actual_signals(dock):
    popup = dock._tv_tools_popup
    for name in ("_sl_br", "_sl_ct", "_sl_sat", "_sl_hue", "_sl_gam", "_sl_speed"):
        assert popup.isAncestorOf(getattr(dock, name))
    dock._sl_br.setValue(115)
    assert dock._lbr.text() == "115"
    assert (2, 1.15) in dock._mp.adjustments
    dock._sl_speed.setValue(4)
    assert ("speed", 4) in dock._fs._player_ref.calls
    dock._fs._player_ref._pb_speed_idx = 1
    popup.open_at_dock()
    assert dock._sl_speed.value() == 1
    assert dock._lspeed.text() == "0.75×"


@pytest.mark.parametrize("dock", [True], indirect=True)
def test_ai_subtitle_buttons_and_actual_combobox_remain_operable(dock):
    popup = dock._tv_tools_popup
    hybrid = dock._fs._hybrid_sub
    assert popup.actions["_bai_mode_bar"] is dock._bai_mode_bar
    assert popup.isAncestorOf(dock._bai_mode_bar)
    dock._bai_sub_bar.click()
    dock._bai_proxy_bar.click()
    dock._bai_mode_bar.setCurrentIndex(2)
    assert hybrid.events == ["toggle", "network", ("mode", "extract")]
    assert dock._bai_mode_bar.currentData() == "extract"
    assert dock._bai_mode_bar.itemText(0) == "Auto"


@pytest.mark.parametrize("dock", ["fa"], indirect=True)
def test_persian_language_uses_persisted_settings_and_rtl_tools(dock):
    assert dock._tv_more.toolTip() == "ابزارهای بیشتر پخش"
    assert dock._tv_tools_popup.tabs.tabText(0) == "کنترل‌ها"
    assert dock._tv_tools_popup.layoutDirection() == Qt.LayoutDirection.RightToLeft
    assert dock._transport_container.layoutDirection() == Qt.LayoutDirection.LeftToRight


def test_popup_keeps_dock_alive_and_escape_returns_focus(dock):
    dock._tv_more.click()
    QTest.qWait(20)
    popup = dock._tv_tools_popup
    assert popup.isVisible()
    bounds = dock.screen().availableGeometry()
    assert bounds.contains(popup.frameGeometry())
    dock._hide_t.timeout.emit()
    assert dock.isVisible() and popup.isVisible()
    dock._bsub.setFocus()
    QTest.keyClick(dock._bsub, Qt.Key.Key_Escape)
    assert not popup.isVisible()
    assert dock.isVisible()
    assert dock._tv_more.hasFocus()


def test_keyboard_navigation_and_timeline_seek_are_real(dock):
    dock._bplay.setFocus()
    QTest.keyClick(dock._bplay, Qt.Key.Key_Right)
    assert dock._bf.hasFocus()
    dock._seek.setFocus()
    QTest.keyClick(dock._seek, Qt.Key.Key_Left)
    assert dock._mp.time == 15_000
    QTest.keyClick(dock._seek, Qt.Key.Key_Right)
    assert dock._mp.time == 20_000
    dock._hide_t.timeout.emit()
    assert dock.isVisible()


def test_popup_closes_when_parent_hides_or_channel_changes(dock):
    dock._tv_more.click()
    assert dock._tv_tools_popup.isVisible()
    dock._ch = {"type": "live", "url": "fixture://two"}
    dock._tv_interaction.sync_state()
    assert not dock._tv_tools_popup.isVisible()
    dock._tv_more.click()
    dock.hide()
    assert not dock._tv_tools_popup.isVisible()


def test_recording_indicator_represents_actual_recording_only(dock):
    assert not dock._tv_recording.isVisibleTo(dock)
    dock._fs._player_ref.is_recording = True
    dock._tv_interaction.sync_state()
    assert dock._tv_recording.isVisibleTo(dock)
    dock._fs._player_ref.is_recording = False
    dock._tv_interaction.sync_state()
    assert not dock._tv_recording.isVisibleTo(dock)


class _MutationProbe(QObject):
    def __init__(self):
        super().__init__()
        self.count = 0

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.StyleChange, QEvent.Type.Resize, QEvent.Type.Move):
            self.count += 1
        return False


def test_repeated_reflow_does_not_restyle_or_relayout_unchanged_controls(dock):
    probe = _MutationProbe()
    for widget in dock.findChildren(QWidget):
        widget.installEventFilter(probe)
    for _ in range(100):
        tv_transport.reflow_transport(dock)
    assert probe.count == 0


@pytest.mark.parametrize("dock", [True], indirect=True)
def test_actual_live_controls_on_both_docks_without_opening_tools(dock):
    fs = dock._fs
    mini = _bar_class("_MiniControlBar")(fs)
    player = fs._player_ref
    stream = {"type": "live", "name": "News", "url": "fixture://news"}
    player.ts_recorder = object()
    player.timeshift_back = lambda seconds: player.calls.append(("rewind", seconds))
    player.timeshift_forward = lambda seconds: player.calls.append(("forward", seconds))
    player.timeshift_seek_to = lambda seconds: player.calls.append(("seek", seconds))
    player.return_to_live = lambda: player.calls.append("live")
    player.timeshift_toggle_pause = lambda: player.calls.append("pause") or True
    player.timeshift_status = lambda: {"state": "delayed", "behind": 35, "buffered": 90,
                                       "position": 55, "error": ""}
    mini.set_player(dock._mp, None, stream, 100)
    dock._ch = stream
    dock._tv_interaction.sync_state()
    mini.show()
    for width in (420, 860):
        dock.resize(width, tv_transport.DOCK_HEIGHT)
        tv_transport.reflow_transport(dock)
        for bar in (dock, mini):
            bar._tick()
            assert bar._tv_timeshift.text() == "−00:35"
            assert "01:30" in bar._tv_timeshift.toolTip()
            controls = [bar._tv_captions, bar._tv_signal, bar._tv_timeshift, bar._blive, bar._seek]
            regions = []
            for widget in controls:
                assert widget.isVisibleTo(bar)
                rect = widget.rect().translated(widget.mapTo(bar, QPoint()))
                assert bar.rect().contains(rect) and rect.width() > 0
                assert all(not r.intersects(rect) for r in regions)
                regions.append(rect)
            assert bar._seek.width() >= 50
            assert not dock._tv_tools_popup.isVisible()
            checked = bar._tv_captions.isChecked()
            bar._tv_captions.click()
            assert dock._tv_captions.isChecked() == mini._tv_captions.isChecked() == (not checked)
            bar._tv_timeshift.click()
            bar._blive.click()
            bar._bplay.click()
            bar._seek.seek_to.emit(25500)
            assert player.calls[-4:] == [("rewind", 30), "live", "pause", ("seek", 25.5)]
    assert fs._hybrid_sub.events == ["toggle"] * 4
    dock._bb.click()
    dock._bf.click()
    assert player.calls[-2:] == [("rewind", 5), ("forward", 5)]
    mini.set_player(dock._mp, None, {"type":"vod"}, 100)
    assert mini._tv_timeshift.isHidden() and mini._blive.isHidden()
    assert mini._tv_captions.isVisibleTo(mini)


def test_signal_graph_uses_current_input_frame_deltas_and_resets_on_retune(dock, monkeypatch):
    fs = dock._fs
    mini = _bar_class("_MiniControlBar")(fs)
    assert mini._tv_signal.history is dock._tv_signal.history
    dock._refresh_signal.__globals__["vlc"] = SimpleNamespace(MediaStats=SimpleNamespace)
    counters = dict(read_bytes=4000, demux_read_bytes=3800, displayed_pictures=80, lost_pictures=20)
    class Media:
        def get_mrl(self):
            return b"fixture://media"
        def get_stats(self, stats):
            vars(stats).update(counters)
            return True
    dock._mp.get_media = Media
    # CI clocks can return the same tick for several immediate calls on Windows.
    # Drive the elapsed media sampling interval just as the production timer does.
    now = [100.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    dock._refresh_signal()
    assert dock._tv_signal.value == "—"
    now[0] += 1.0
    counters.update(read_bytes=129000, displayed_pictures=98, lost_pictures=22)
    dock._refresh_signal()
    assert dock._tv_signal.value == mini._tv_signal.value == "90%"
    assert "1.00 Mb/s" in mini._tv_signal.toolTip()
    now[0] += 1.0
    dock._refresh_signal()
    assert dock._tv_signal.value == "—"  # No frames arrived while paused.
    now[0] += 1.0
    dock._ch = {"type": "live", "url": "fixture://two"}
    dock._refresh_signal()
    assert list(dock._tv_signal.history.samples) == [None]
