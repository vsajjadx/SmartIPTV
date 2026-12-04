"""State/lifecycle regressions that do not need a display or provider account."""
from types import SimpleNamespace
import ast
from contextlib import nullcontext
from pathlib import Path
import sys
import time

from timeshift import BufferWindow, PlaybackRequest
from timeshift_player import TimeShiftPlaybackMixin


class Label:
    def __init__(self):
        self.text = ""
    def setText(self, text):
        self.text = text


class Recorder:
    startup_timeout = 30
    last_error = ""
    is_active = True

    def __init__(self):
        self.current = BufferWindow(10, 20, 5, 1000, True)
        self.requests = []
        self.prepared = 0
        self.started = 0

    def window(self):
        return self.current

    def get_buffered_seconds(self):
        return self.current.duration

    def playback_request(self, seconds=None):
        start = self.current.end - 2 if seconds is None else self.current.start + max(0, seconds)
        request = PlaybackRequest("tcp://127.0.0.1:" + str(1234 + len(self.requests)),
                                  str(len(self.requests)), None if seconds is None else start, start)
        self.requests.append(request)
        return request

    def stop(self):
        self.is_active = False
        self.current = BufferWindow()

    def prepare(self, url, cache_ms=5000):
        self.prepared += 1
        self.is_active = True
        self.current = BufferWindow(active=True)
        return self.playback_request(None).url

    def request_for_url(self, url):
        return next((r for r in self.requests if r.url == url), None)

    def owns_url(self, url):
        return self.request_for_url(url) is not None

    def start_prepared(self, url):
        self.started += 1
        return self.owns_url(url)

    def wait_stopped(self):
        return True


class Player:
    def __init__(self):
        self.time = 5000
        self.state = "State.Playing"
        self.inputs = []
    def get_time(self):
        return self.time
    def get_state(self):
        return self.state
    def set_pause(self, paused):
        self.state = "State.Paused" if paused else "State.Playing"
    def stop(self):
        self.state = "State.Stopped"
    def set_media(self, media):
        self.inputs.append(media.url)
    def play(self):
        self.time = 0
        self.state = "State.Playing"
        return 0


class Harness(TimeShiftPlaybackMixin):
    def __init__(self):
        self.ts_recorder = Recorder()
        self.media_player = Player()
        self.config_data = {"settings": {}}
        self.instance = SimpleNamespace(media_new=lambda url: SimpleNamespace(
            url=url, add_option=lambda option: None))
        self.jobs = []
        self._fs_win = SimpleNamespace(run_vlc_action=lambda fn, cb: self.jobs.append((fn, cb)))
        self.status_lbl = Label()
        self.video_slider = SimpleNamespace(setEnabled=lambda enabled: None)
        self.ts_live_url = "fixture://channel"
        self.is_timeshifting = True
        self._ts_operation = 1
        self._ts_request = PlaybackRequest("tcp://127.0.0.1:1233", "initial", 10, 10)
        self._ts_playback_url = self._ts_request.url
        self._ts_paused_at = None
    def _ts_show_freeze_frame(self):
        pass
    def _ts_hide_freeze_frame(self):
        pass
    def _ts_start_edge_monitor(self):
        pass


def test_position_uses_request_origin_and_moves_with_retention():
    ui = Harness()
    assert ui.timeshift_position_seconds() == 5
    ui.ts_recorder.current = BufferWindow(12, 22, 5, 1000, True)
    assert ui.timeshift_position_seconds() == 3
    assert ui.timeshift_status()["behind"] == 7


def test_live_pause_keeps_absolute_position_and_expired_resume_clamps():
    ui = Harness()
    ui.is_timeshifting = False
    assert ui.timeshift_toggle_pause()
    assert ui._ts_paused_at == 15
    assert ui.media_player.state == "State.Paused"
    ui.ts_recorder.current = BufferWindow(17, 27, 5, 1000, True)
    assert ui.timeshift_status()["state"] == "paused"
    assert ui.timeshift_position_seconds() == 0
    assert ui.timeshift_toggle_pause()
    assert ui.ts_recorder.requests[-1].target == 17
    assert ui._ts_paused_at is None
    assert "قدیمی‌ترین" in ui.status_lbl.text


def test_late_seek_cannot_restore_previous_channel():
    ui = Harness()
    ui.timeshift_back(2)
    action, done = ui.jobs[-1]
    ui._ts_stop()
    ui.ts_live_url = "fixture://new-channel"
    action()
    done(False, "stale failure")
    assert ui.media_player.inputs == []
    assert ui.ts_live_url == "fixture://new-channel"
    assert not ui.is_timeshifting


def test_repeated_seek_is_last_request_wins_and_return_live_reuses_capture():
    ui = Harness()
    ui.timeshift_seek_to(1)
    first = ui.jobs[-1]
    ui.timeshift_seek_to(5)
    second = ui.jobs[-1]
    first[0]()
    assert ui.media_player.inputs == []
    second[0]()
    assert ui.media_player.inputs == [ui.ts_recorder.requests[-1].url]
    before = ui.ts_recorder.prepared
    ui.return_to_live()
    assert not ui.is_timeshifting
    assert ui.ts_recorder.prepared == before
    assert ui.ts_recorder.requests[-1].target is None
    assert ui.ts_recorder.requests[-1].start == 18


def test_changing_to_vod_clears_pause_capture_and_delayed_operations():
    ui = Harness()
    ui._ts_paused_at = 15
    ui._start_ts_if_live({"type": "vod", "url": "fixture://film"})
    assert ui.ts_live_url == ""
    assert ui._ts_playback_url == ""
    assert ui._ts_request is None
    assert ui._ts_paused_at is None
    assert not ui.ts_recorder.is_active
    assert not ui.timeshift_toggle_pause()


def test_buffer_failure_remains_visible_after_direct_fallback():
    ui = Harness()
    ui._ts_fail_to_direct("Fixture capture failure")
    assert ui.timeshift_status()["state"] == "error"
    assert ui.timeshift_status()["error"] == "Fixture capture failure"
    assert not ui.ts_recorder.is_active
    assert ui.ts_live_url == "fixture://channel"
    ui.jobs[-1][0]()
    assert ui.media_player.inputs == ["fixture://channel"]


def test_pause_during_startup_can_be_cancelled_before_the_first_frame():
    ui = Harness()
    ui._ts_pending_pause = True
    ui._ts_request.start = None
    ui._ts_request.target = None  # actual initial live request, not a delayed seek
    assert ui.timeshift_toggle_pause()
    assert not ui._ts_pending_pause
    assert not ui.is_timeshifting


def test_cancelling_pause_during_delayed_seek_keeps_delayed_position():
    ui = Harness()
    ui._ts_paused_at = 15
    ui.timeshift_seek_to(1)
    assert ui._ts_pending_pause
    assert ui._ts_request.target == 11
    ui.timeshift_toggle_pause()
    assert not ui._ts_pending_pause
    assert ui.is_timeshifting


def _production_watchdogs(scheduled, workers):
    path = Path(__file__).resolve().parents[1] / "SmartIPTV.py"
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    player = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "ParazitPlayer")
    methods = [node for node in player.body if isinstance(node, ast.FunctionDef)
               and node.name in ("_check_stream", "_do_reconnect")]
    states = SimpleNamespace(**{name: f"State.{name}" for name in ("Error", "Ended", "Stopped", "Playing")})
    namespace = {"time": time, "sys": sys, "vlc": SimpleNamespace(State=states),
                 "QTimer": SimpleNamespace(singleShot=lambda *args: scheduled.append(args)),
                 "threading": SimpleNamespace(Thread=lambda **kwargs: SimpleNamespace(
                     start=lambda: workers.append(kwargs["target"])))}
    exec(compile(ast.Module(body=methods, type_ignores=[]), str(path), "exec"), namespace)
    return namespace["_check_stream"], namespace["_do_reconnect"]


def test_legacy_reconnect_cannot_bypass_an_active_live_buffer():
    ui = Harness()
    ui.is_timeshifting = False  # LIVE still uses the local capture route
    ui.media_player.state = "State.Error"
    ui.current_playing_channel = {"type": "live", "url": ui.ts_live_url}
    ui._reconnect_session = 7
    ui.volume = 100
    ui.toast = SimpleNamespace(show_msg=lambda *args: None)
    scheduled, workers = [], []
    check, reconnect = _production_watchdogs(scheduled, workers)
    check(ui)
    assert scheduled == [], "legacy timer bypassed the buffer owner"
    reconnect(ui, ui.ts_live_url, ui._reconnect_session)
    assert workers == [], "legacy reconnect opened a second provider input"


def test_decoder_startup_error_closes_capture_before_direct_fallback():
    ui = Harness()
    ui.is_timeshifting = False
    ui._ts_seeking = True
    ui._ts_input_started = True
    ui._ts_wait_started = time.monotonic()
    ui.media_player.state = "State.Error"
    ui._ts_check_edge()
    assert not ui.ts_recorder.is_active
    assert ui._ts_request is None
    assert ui.timeshift_status()["state"] == "error"
    assert len(ui.jobs) == 1
    ui.jobs[0][0]()
    assert ui.media_player.inputs == [ui.ts_live_url]


def test_queued_legacy_worker_checks_buffer_ownership_again():
    ui = Harness()
    ui.is_timeshifting = False
    ui._ts_playback_url = ""
    ui.media_player.state = "State.Error"
    ui.current_playing_channel = {"type": "live", "url": ui.ts_live_url}
    ui._reconnect_session = 7
    ui.volume = 100
    ui._fs_win._vlc_op_lock = nullcontext()
    scheduled, workers = [], []
    _, reconnect = _production_watchdogs(scheduled, workers)
    reconnect(ui, ui.ts_live_url, 7)
    assert len(workers) == 1
    ui._ts_playback_url = "tcp://127.0.0.1:2345"
    workers[0]()
    assert ui.media_player.inputs == []
    assert scheduled == []


def test_previous_input_error_cannot_fail_a_buffer_before_native_start():
    ui = Harness()
    ui._ts_seeking = True
    ui._ts_input_started = False
    ui._ts_wait_started = time.monotonic()
    ui._ts_request.start = None
    ui.media_player.state = "State.Error"
    ui._ts_mark_input_started("tcp://127.0.0.1:old")
    ui._ts_check_edge()
    assert ui.ts_recorder.is_active
    assert ui.jobs == []
    ui._ts_mark_input_started(ui._ts_playback_url)
    ui._ts_check_edge()
    assert not ui.ts_recorder.is_active
    assert len(ui.jobs) == 1

