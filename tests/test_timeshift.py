"""Timeshift regression tests using real generated media and real decoders.

No provider, user playlist, account, model download or physical display is used.
Run with FFmpeg on PATH and, for the player integration, libVLC installed.
"""
import json
import http.server
from pathlib import Path
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request

import pytest

from timeshift import SegmentedTimeShiftRecorder


FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def wait_for(predicate, timeout=8, message="condition not reached"):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError(message)


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    if not FFMPEG:
        pytest.skip("FFmpeg is required for the media integration tests")
    source = tmp_path_factory.mktemp("ts-source") / "fixture.ts"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=25",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                    "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000",
                    "-map", "0:v", "-map", "1:a", "-map", "2:a",
                    "-t", "24", "-c:v", "libx264", "-preset", "ultrafast",
                    "-g", "25", "-keyint_min", "25", "-sc_threshold", "0",
                    "-c:a", "aac", "-metadata:s:a:0", "language=eng",
                    "-metadata:s:a:1", "language=fas", str(source)], check=True, timeout=20)
    return source


@pytest.fixture
def recorder(tmp_path):
    value = SegmentedTimeShiftRecorder(tmp_path / "buffer", lambda: FFMPEG,
                                       max_seconds=6, segment_seconds=1)
    yield value
    value.close()
    assert not list(value.root.glob("session-*")), "session files leaked after close"


def test_missing_ffmpeg_is_an_explicit_failure(tmp_path):
    value = SegmentedTimeShiftRecorder(tmp_path, lambda: "")
    try:
        assert value.start("fixture://never-opened") == ""
        assert not value.is_active
        assert value.get_buffered_seconds() == 0
        assert "FFmpeg" in value.last_error
    finally:
        value.close()


def test_buffer_duration_is_media_not_wall_clock_and_start_is_deferred(recorder, video):
    url = recorder.prepare(video)
    session = recorder._session
    time.sleep(0.2)
    assert session.process is None, "prepare opened a second provider input before VLC stopped"
    assert recorder.get_buffered_seconds() == 0, "elapsed wall time was presented as recorded media"
    assert recorder.start_prepared(url)
    wait_for(lambda: session.finished)
    window = recorder.window()
    assert not window.error
    assert 5.9 <= window.duration <= 6.01
    assert window.start > 17
    assert window.count == 6
    assert window.bytes == sum(p.stat().st_size for p in session.directory.glob("part-*.ts"))
    assert len(list(session.directory.glob("part-*.ts"))) == 6


def test_seek_uses_recorded_keyframes_and_http_has_no_fake_length(recorder, video, tmp_path):
    recorder.start(video)
    wait_for(lambda: recorder._session.finished)
    window = recorder.window()
    request = recorder.playback_request(1.7)
    http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with http.open(request.http_url, timeout=5) as response:
        assert response.headers.get("Content-Length") is None
        assert response.headers.get("Accept-Ranges") == "none"
        data = response.read()
    assert window.start + 0.9 <= request.start <= window.start + 1.1
    assert len(data) % 188 == 0
    output = tmp_path / "seek.ts"
    output.write_bytes(data)
    if FFPROBE:
        result = subprocess.run([FFPROBE, "-v", "error", "-show_entries",
                                 "format=start_time,duration", "-of", "json", str(output)],
                                check=True, capture_output=True, text=True, timeout=10)
        info = json.loads(result.stdout)["format"]
        assert abs(float(info["start_time"]) - request.start) < 0.1
        assert 4.9 <= float(info["duration"]) <= 5.1
    # Decode the returned payload, not just its metadata.
    result = subprocess.run([FFMPEG, "-v", "error", "-i", str(output), "-f", "null", "-"],
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr


def test_stale_session_cleanup_cannot_delete_new_channel(recorder, video):
    first_url = recorder.start(video, realtime=True)
    old = recorder._session
    wait_for(lambda: old.process is not None)
    recorder.stop()
    second_url = recorder.start(video)
    current = recorder._session
    assert first_url != second_url
    wait_for(lambda: current.finished)
    assert old.closed.wait(2)
    assert old.process.poll() is not None
    assert not old.directory.exists(), "a stopped writer still owns the previous channel's files"
    assert current.directory.exists()
    assert recorder.get_buffered_seconds() > 5
    assert recorder.start_prepared(first_url) is False
    assert not recorder.owns_url(first_url)
    assert recorder.owns_url(second_url)


def test_failure_never_reports_a_playable_buffer(recorder, tmp_path):
    recorder.start(tmp_path / "does-not-exist.ts")
    wait_for(lambda: recorder._session.finished)
    assert not recorder.is_active
    assert recorder.get_buffered_seconds() == 0
    assert "could not capture" in recorder.last_error


def test_disk_budget_evicts_segments_even_when_time_window_is_long(recorder, video):
    recorder.max_seconds = 120
    recorder.max_bytes = 1024 * 1024
    recorder.start(video)
    wait_for(lambda: recorder._session.finished)
    assert not recorder.last_error
    files = list(recorder._session.directory.glob("part-*.ts"))
    assert sum(p.stat().st_size for p in files) <= recorder.max_bytes
    assert recorder.get_buffered_seconds() < 24
    assert recorder.window().start > 0


def test_nonfinite_seek_is_rejected(recorder, video):
    recorder.prepare(video)
    for value in (float("nan"), float("inf"), -float("inf")):
        with pytest.raises(ValueError):
            recorder.playback_request(value)


def test_http_hls_reconnect_and_multiple_audio_tracks_share_one_input(recorder, video, tmp_path):
    hls = tmp_path / "provider"
    hls.mkdir()
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(video), "-map", "0",
                    "-c", "copy", "-f", "hls", "-hls_time", "1", "-hls_list_size", "0",
                    "-hls_segment_filename", str(hls / "part-%03d.ts"), str(hls / "live.m3u8")],
                   check=True, timeout=15)
    counters = {"active": 0, "peak": 0, "retry": False, "paths": []}
    lock = threading.Lock()

    class Provider(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(hls), **kwargs)

        def log_message(self, *_):
            pass

        def do_GET(self):
            with lock:
                counters["active"] += 1
                counters["peak"] = max(counters["peak"], counters["active"])
                counters["paths"].append(self.path)
            try:
                # Exercise actual FFmpeg HTTP retry options, not a mock.
                if self.path == "/live.m3u8" and not counters["retry"]:
                    counters["retry"] = True
                    self.send_response(503)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                super().do_GET()
            finally:
                with lock:
                    counters["active"] -= 1

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        source = f"http://127.0.0.1:{server.server_port}/live.m3u8"
        initial = recorder.start(source)
        session = recorder._session
        wait_for(lambda: session.finished, timeout=12, message=recorder.last_error)
        assert not recorder.last_error
        assert counters["retry"]
        assert counters["paths"].count("/live.m3u8") >= 2
        assert 5.9 <= recorder.get_buffered_seconds() <= 6.05
        pid = session.process.pid
        origin_requests = len(counters["paths"])
        request = recorder.playback_request(0)
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with client.open(request.http_url, timeout=5) as response:
            data = response.read()
        recorder.playback_request(2)
        recorder.playback_request(None)
        assert recorder._session.process.pid == pid
        assert len(counters["paths"]) == origin_requests, "a playback seek opened another provider input"
        assert recorder.owns_url(initial)
        assert counters["peak"] <= 2  # FFmpeg may prefetch one next HLS segment.
        output = tmp_path / "hls-buffer.ts"
        output.write_bytes(data)
        if FFPROBE:
            result = subprocess.run([FFPROBE, "-v", "error", "-show_streams", "-of", "json", str(output)],
                                    capture_output=True, text=True, check=True, timeout=10)
            tracks = json.loads(result.stdout)["streams"]
            audio = [t for t in tracks if t["codec_type"] == "audio"]
            assert len(audio) == 2
            assert {t.get("tags", {}).get("language") for t in audio} == {"eng", "fas"}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_live_vlc_pause_rewind_forward_live_and_retention(recorder, video):
    vlc = pytest.importorskip("vlc")
    try:
        instance = vlc.Instance("--intf=dummy", "--vout=dummy", "--aout=dummy",
                                "--no-video-title-show", "--quiet")
    except (OSError, NameError):
        pytest.skip("Native libVLC is not installed")
    assert instance is not None
    player = instance.media_player_new()
    try:
        initial = recorder.start(video, realtime=True)
        wait_for(lambda: recorder.get_buffered_seconds() >= 3, timeout=10)

        def play(request):
            player.stop()
            media = instance.media_new(request.url)
            media.add_option(":network-caching=150")
            media.add_option(":demux=ts")
            player.set_media(media)
            assert player.play() == 0
            wait_for(lambda: player.get_state() == vlc.State.Playing, timeout=5)
            wait_for(lambda: player.get_time() > 200, timeout=5)
            assert request.start is not None
            return request.start

        live = recorder.playback_request(None)
        start = play(live)
        assert player.can_pause(), "local live stream cannot be paused"
        assert not player.is_seekable(), "the test must exercise application-managed seeking"
        player.set_pause(1)
        wait_for(lambda: player.get_state() == vlc.State.Paused)
        paused_time = player.get_time()
        edge = recorder.window().end
        wait_for(lambda: recorder.window().end >= edge + 1.5, timeout=5)
        assert abs(player.get_time() - paused_time) <= 100

        rewind = recorder.playback_request(0)
        rewind_start = play(rewind)
        assert rewind_start < start + 1.1
        forward = recorder.playback_request(recorder.get_buffered_seconds() - 2)
        forward_start = play(forward)
        assert forward_start > rewind_start
        back_live = recorder.playback_request(None)
        live_start = play(back_live)
        assert live_start >= forward_start
        window = recorder.window()
        assert window.start > 0, "real live recording did not roll its retention window"
        assert window.duration <= 6.05
        assert len(list(recorder._session.directory.glob("part-*.ts"))) <= 7  # includes the active writer
        assert recorder.owns_url(initial)
        assert not recorder.last_error
    finally:
        player.stop()
        player.release()
        instance.release()

