"""Shutdown must release child writers and local readers before deleting files."""
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

import timeshift
from timeshift import Segment, SegmentedTimeShiftRecorder


def wait_for(predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.02)
    raise AssertionError("shutdown condition was not reached")


def test_close_terminates_wrapper_child_before_removing_session(tmp_path, monkeypatch):
    """Chocolatey shims wait for a separate process that owns the output files."""
    child_script = tmp_path / "writer.py"
    child_script.write_text(
        "import json, os, socket, sys, time\n"
        "from pathlib import Path\n"
        "server = socket.socket()\n"
        "server.bind(('127.0.0.1', 0))\n"
        "server.listen()\n"
        "server.settimeout(0.1)\n"
        "with open(sys.argv[1], 'wb') as output:\n"
        "    report = Path(sys.argv[2])\n"
        "    pending = report.with_suffix('.tmp')\n"
        "    pending.write_text(json.dumps({'pid': os.getpid(), "
        "'port': server.getsockname()[1]}))\n"
        "    pending.replace(report)\n"
        "    deadline = time.monotonic() + 30\n"
        "    while time.monotonic() < deadline:\n"
        "        output.write(b'active writer\\n')\n"
        "        output.flush()\n"
        "        try:\n"
        "            client, _ = server.accept()\n"
        "            client.sendall(b'alive')\n"
        "            client.close()\n"
        "        except socket.timeout:\n"
        "            pass\n",
        encoding="utf-8",
    )
    wrapper_script = tmp_path / "shim.py"
    wrapper_script.write_text(
        "import subprocess, sys\n"
        "raise SystemExit(subprocess.Popen([sys.executable] + sys.argv[1:]).wait())\n",
        encoding="utf-8",
    )
    report = tmp_path / "writer.json"
    recorder = SegmentedTimeShiftRecorder(tmp_path / "buffer", lambda: sys.executable)
    monkeypatch.setattr(recorder, "_command", lambda session: [
        sys.executable, str(wrapper_script), str(child_script),
        str(session.directory / "locked.bin"), str(report),
    ])
    child = None

    def writer_is_running():
        try:
            with socket.create_connection(("127.0.0.1", child["port"]), timeout=0.3) as client:
                return client.recv(5) == b"alive"
        except OSError:
            return False

    try:
        recorder.start("fixture://wrapper")
        session = recorder._session
        wait_for(report.exists)
        child = json.loads(report.read_text(encoding="utf-8"))
        assert writer_is_running()
        begun = time.monotonic()
        recorder.close()
        assert time.monotonic() - begun < 5, "shutdown lost its bounded wait"
        assert not writer_is_running(), "the executable shim exited but its writer survived"
        assert session.process.poll() is not None
        assert session.closed.is_set()
        assert not session.directory.exists()
        assert not list(recorder.root.glob("session-*"))
    finally:
        # A failing regression must not leave the intentionally long-lived child.
        if child and writer_is_running():
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(child["pid"]), "/T", "/F"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=3)
            else:
                try:
                    os.kill(child["pid"], signal.SIGKILL)
                except ProcessLookupError:
                    pass
        recorder.close()


def test_windows_tree_kill_precedes_parent_exit_and_is_serialized(monkeypatch):
    state = {"parent": True, "child": True, "calls": []}
    entered, release = threading.Event(), threading.Event()

    class Shim:
        pid = 123456

        def poll(self):
            return None if state["parent"] else 1

        def wait(self, timeout):
            assert not state["parent"] and not state["child"]
            return 1

        def terminate(self):
            raise AssertionError("terminating the shim first would orphan its child")

        kill = terminate

    def tree_kill(command, **kwargs):
        assert state["parent"] and state["child"], "parent/child linkage was lost"
        assert command[1:] == ["/PID", "123456", "/T", "/F"]
        assert command[0].lower().endswith("taskkill.exe")
        assert kwargs["timeout"] <= 3
        state["calls"].append(command)
        entered.set()
        assert release.wait(1)
        state["child"] = state["parent"] = False
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(timeshift, "_WINDOWS", True)
    monkeypatch.setattr(timeshift.subprocess, "run", tree_kill)
    session = SimpleNamespace(process=Shim(), termination_lock=threading.Lock())
    results = []
    first = threading.Thread(target=lambda: results.append(
        SegmentedTimeShiftRecorder._terminate_capture(session)))
    second = threading.Thread(target=lambda: results.append(
        SegmentedTimeShiftRecorder._terminate_capture(session)))
    first.start()
    try:
        assert entered.wait(1)
        second.start()
    finally:
        release.set()
        first.join(2)
        if second.ident:
            second.join(2)
    assert results == [True, True]
    assert len(state["calls"]) == 1


@pytest.mark.parametrize("result", ["resume", "stall", "cancel"])
def test_partial_media_writes_keep_the_offset_and_deadline(monkeypatch, result):
    """A timeout gives no byte count; retry only the remainder from earlier sends."""
    stop = threading.Event()
    sent = bytearray()
    now = 0
    monkeypatch.setattr(timeshift, "time", SimpleNamespace(monotonic=lambda: now))

    class SlowSocket:
        def settimeout(self, timeout):
            assert 0 < timeout <= 0.1
            self.timeout = timeout

        def send(self, remaining):
            nonlocal now
            if not sent or (result == "resume" and now >= 0.25):
                sent.extend(remaining[:3])
                return min(3, len(remaining))
            now += self.timeout
            if result == "cancel":
                stop.set()
            raise socket.timeout()

    chunk = b"a complete transport packet"
    assert timeshift._send_chunk(SlowSocket(), chunk, stop) == (result == "resume")
    assert sent == (chunk if result == "resume" else chunk[:3])
    if result == "stall":
        assert now == pytest.approx(3)
    if result == "cancel":
        assert now <= 0.1


@pytest.mark.parametrize("protocol", ["tcp", "http"])
def test_close_releases_blocked_local_reader_before_removing_files(tmp_path, monkeypatch, protocol):
    recorder = SegmentedTimeShiftRecorder(tmp_path / "buffer", lambda: sys.executable)
    recorder.prepare("fixture://local-reader")
    session = recorder._session
    source = session.directory / "part-000000000.ts"
    source.write_bytes(b"x" * (8 * 1024 * 1024))
    session.segments = [Segment(0, source, 0, 1, source.stat().st_size)]
    session.finished = True
    opened, released = threading.Event(), threading.Event()
    original_open = Path.open

    class Reader:
        def __init__(self, value):
            self.value = value

        def __enter__(self):
            self.value.__enter__()
            opened.set()
            return self

        def read(self, size):
            return self.value.read(size)

        def __exit__(self, *args):
            try:
                return self.value.__exit__(*args)
            finally:
                released.set()

    def track_open(path, *args, **kwargs):
        value = original_open(path, *args, **kwargs)
        return Reader(value) if path == source and args == ("rb",) else value

    monkeypatch.setattr(Path, "open", track_open)
    request = recorder.playback_request(0)
    address = urlsplit(request.url if protocol == "tcp" else request.http_url)
    client = socket.socket()
    client.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    client.settimeout(1)
    try:
        client.connect((address.hostname, address.port))
        if protocol == "http":
            client.sendall(f"GET {address.path} HTTP/1.0\r\nHost: localhost\r\n\r\n".encode("ascii"))
        assert opened.wait(2)
        assert not released.is_set(), "reader fixture did not hold an open segment"
        assert recorder.close()
        assert released.is_set(), "cleanup completed while a reader still held the file"
        assert not session.clients
        assert session.closed.is_set()
        assert not session.directory.exists()
    finally:
        client.close()
        recorder.close()


def test_locked_directory_is_not_reported_closed_and_channel_stop_retries(tmp_path, monkeypatch):
    recorder = SegmentedTimeShiftRecorder(tmp_path / "buffer", lambda: sys.executable)
    recorder.prepare("fixture://locked-directory")
    session = recorder._session
    (session.directory / "locked.bin").write_bytes(b"held by an external scanner")
    original_remove = timeshift.shutil.rmtree

    def locked(path, *args, **kwargs):
        if Path(path) == session.directory:
            raise PermissionError("simulated Windows sharing violation")
        return original_remove(path, *args, **kwargs)

    try:
        with monkeypatch.context() as patch:
            patch.setattr(timeshift.shutil, "rmtree", locked)
            recorder.stop()
            wait_for(lambda: session.cleanup_error)
            assert not session.closed.is_set()
            assert not recorder.wait_stopped(timeout=0.01)
            assert session in recorder._closing
            assert session.directory.exists()
        recorder.stop()  # normal channel transitions also retry, without blocking Qt
        assert session.closed.wait(2)
        assert session.closed.is_set()
        assert not session.directory.exists()
    finally:
        recorder.close()
