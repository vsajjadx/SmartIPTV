import threading
import time
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory

from timeshift import Segment, PlaybackRequest, _stream_segments


class _FakeSession:
    def __init__(self, root, cache_ms=10000, max_seconds=120):
        self.owner = SimpleNamespace(max_seconds=max_seconds)
        self.cache_ms = cache_ms
        self.condition = threading.Condition(threading.RLock())
        self.stop_event = threading.Event()
        self.finished = False
        self.segments = []
        self.error = ""

    def add(self, number, start, end, payload):
        p = Path(self.root) / f"part-{number:09d}.ts"
        p.write_bytes(payload)
        self.segments.append(Segment(number, p, start, end, len(payload)))
        self.condition.notify_all()


class _StopAfterFirstSegment:
    def __init__(self, session):
        self.session = session
        self.data = bytearray()

    def settimeout(self, _): pass

    def send(self, chunk):
        self.data.extend(chunk)
        self.session.stop_event.set()
        return len(chunk)


def _session(root, cache_ms=10000, max_seconds=120):
    s = _FakeSession(root, cache_ms, max_seconds)
    s.root = root
    return s


def test_live_stream_starts_at_buffered_position_not_newest_segment():
    with TemporaryDirectory() as d:
        s = _session(d)
        with s.condition:
            s.add(0, 0, 5, b"old")
            s.add(1, 5, 10, b"buffer-start")
            s.add(2, 10, 15, b"live-edge")
        request = PlaybackRequest("tcp://127.0.0.1:1234", "token", None)
        conn = _StopAfterFirstSegment(s)
        _stream_segments(s, request, conn)
        assert bytes(conn.data) == b"buffer-start"
        assert request.start == 5


def test_live_stream_waits_until_minimum_prebuffer_is_available():
    with TemporaryDirectory() as d:
        s = _session(d)
        with s.condition:
            s.add(0, 0, 5, b"first")
        request = PlaybackRequest("tcp://127.0.0.1:1234", "token", None)
        conn = _StopAfterFirstSegment(s)
        worker = threading.Thread(target=_stream_segments, args=(s, request, conn))
        worker.start()
        time.sleep(0.35)
        assert bytes(conn.data) == b""
        with s.condition:
            s.add(1, 5, 10, b"second")
            s.add(2, 10, 15, b"third")
            s.condition.notify_all()
        worker.join(timeout=2)
        assert not worker.is_alive()
        assert bytes(conn.data) == b"second"
        assert request.start == 5


def test_live_prebuffer_respects_small_retention_window():
    with TemporaryDirectory() as d:
        s = _session(d, cache_ms=10000, max_seconds=4)
        with s.condition:
            s.add(0, 0, 2, b"first")
            s.add(1, 2, 4, b"second")
        request = PlaybackRequest("tcp://127.0.0.1:1234", "token", None)
        conn = _StopAfterFirstSegment(s)
        _stream_segments(s, request, conn)
        assert bytes(conn.data) == b"first"
