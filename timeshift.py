"""Bounded, timestamp-indexed live TV buffer.

One FFmpeg input feeds completed MPEG-TS segments. VLC only reads the local
TCP endpoint, so watching and recording do not consume two provider sessions.
Seeking selects a real keyframe segment; it never estimates byte offsets from
wall-clock time or advertises imaginary file lengths to the media player.

FFmpeg's segment CSV records *media* start/end timestamps. See
https://ffmpeg.org/ffmpeg-formats.html#segment_002c-stream_005fsegment_002c-ssegment
"""
from __future__ import annotations

import atexit
import csv
import datetime
import math
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import BaseRequestHandler, ThreadingTCPServer
from urllib.parse import urlsplit


_WINDOWS = os.name == "nt"


@dataclass(frozen=True)
class Segment:
    number: int
    path: Path
    start: float
    end: float
    size: int


@dataclass(frozen=True)
class BufferWindow:
    start: float = 0.0
    end: float = 0.0
    count: int = 0
    bytes: int = 0
    active: bool = False
    error: str = ""

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass
class PlaybackRequest:
    url: str
    token: str
    target: float | None  # absolute media time; None means the newest segment
    start: float | None = None  # resolved when the first local reader connects
    http_url: str = ""


class _Session:
    def __init__(self, owner, source, cache_ms, realtime):
        self.owner = owner
        self.source = source
        self.cache_ms = cache_ms
        self.realtime = realtime
        self.token = secrets.token_urlsafe(24)
        self.directory = owner.root / ("session-" + secrets.token_hex(12))
        self.directory.mkdir(parents=True)
        self.index = self.directory / "segments.csv"
        self.condition = threading.Condition(threading.RLock())
        self.stop_event = threading.Event()
        self.termination_lock = threading.Lock()
        self.cleanup_lock = threading.Lock()
        self.process = None
        self.worker = None
        self.cleanup_thread = None
        self.server = None
        self.server_thread = None
        self.segments = []
        self.requests = {}
        self.last_number = -1
        self.started = False
        self.finished = False
        self.error = ""
        self.closed = threading.Event()
        self.cleanup_error = ""
        self.clients = set()
        self.last_progress = time.monotonic()
        self.total_bytes = 0
        self.completed_bytes = 0
        self.captured_bytes = 0
        self.tcp_servers = []

    def window(self):
        with self.condition:
            items = self.segments
            return BufferWindow(items[0].start if items else 0.0,
                                items[-1].end if items else 0.0,
                                len(items), self.total_bytes,
                                not self.finished and not self.stop_event.is_set(),
                                self.error)

    def fail(self, message):
        with self.condition:
            self.error = message
            self.finished = True
            self.condition.notify_all()


class _TrackedReaders:
    """Register accepted sockets before a reader thread can open a segment."""
    def process_request(self, request, client_address):
        session = self.session
        with session.condition:
            if session.stop_event.is_set():
                self.shutdown_request(request)
                return
            session.clients.add(request)
            try:
                super().process_request(request, client_address)
            except Exception:
                session.clients.discard(request)
                session.condition.notify_all()
                raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self.session.condition:
                self.session.clients.discard(request)
                self.session.condition.notify_all()


class _BufferHTTPServer(_TrackedReaders, ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False


class _BufferTCPServer(_TrackedReaders, ThreadingTCPServer):
    daemon_threads = True
    block_on_close = False
    allow_reuse_address = True


class _BufferTCPHandler(BaseRequestHandler):
    def handle(self):
        _stream_segments(self.server.session, self.server.playback, self.request)


def _send_chunk(connection, chunk, stop_event):
    """Write one complete chunk, checking shutdown while a slow decoder is blocked."""
    remaining = memoryview(chunk)
    deadline = time.monotonic() + 3
    while remaining and not stop_event.is_set():
        time_left = deadline - time.monotonic()
        if time_left <= 0:
            return False
        # Winsock may keep a send asleep after shutdown from another thread.
        # Poll well within the reader cleanup deadline.
        connection.settimeout(min(0.1, time_left))
        try:
            sent = connection.send(remaining)
        except socket.timeout:
            continue
        if not sent:
            return False
        remaining = remaining[sent:]
    return not remaining


def _stream_segments(session, request, connection):
    """Feed complete segments continuously until EOF, eviction or cancellation."""
    cursor = None
    while not session.stop_event.is_set():
        with session.condition:
            available = session.segments
            if cursor is None and available:
                if request.target is None:
                    # Do not attach VLC to the live edge. FFmpeg publishes a
                    # completed TS segment only at the next source keyframe
                    # (often 5s apart), then this TCP reader sends that segment
                    # in a burst and waits. Starting at the newest segment
                    # leaves VLC with no runway and drains its audio queue.
                    # Wait for the configured prebuffer, then replay from the
                    # oldest segment that gives at least that much runway.
                    prebuffer = min(
                        max(10.0, max(0, session.cache_ms) / 1000.0),
                        max(0.0, session.owner.max_seconds),
                    )
                    buffered = max(0.0, available[-1].end - available[0].start)
                    if buffered < prebuffer and not session.finished:
                        session.condition.wait(0.2)
                        continue
                    target = available[-1].end - min(prebuffer, buffered)
                    segment = next((s for s in available if s.end > target), available[0])
                else:
                    segment = next((s for s in reversed(available)
                                    if s.start <= request.target), available[0])
                request.start = segment.start
                cursor = segment.number
            if cursor is not None and available and cursor < available[0].number:
                return
            segment = next((s for s in available if s.number == cursor), None)
            if segment is None:
                if session.finished:
                    return
                session.condition.wait(0.2)
                continue
            try:
                source = segment.path.open("rb")
            except OSError:
                return
        try:
            with source:
                while not session.stop_event.is_set():
                    chunk = source.read(64 * 1024)
                    if not chunk:
                        break
                    if not _send_chunk(connection, chunk, session.stop_event):
                        return
        except OSError:
            return
        cursor += 1


class _BufferHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_):
        pass  # URLs contain session capabilities; never log them.

    def do_HEAD(self):
        self._serve(False)

    def do_GET(self):
        self._serve(True)

    def _serve(self, body):
        session = self.server.session
        path = urlsplit(self.path).path
        prefix = "/" + session.token + "/"
        if not path.startswith(prefix) or not path.endswith(".ts"):
            self.send_error(404)
            return
        token = path[len(prefix):-3]
        with session.condition:
            request = session.requests.get(token)
        if request is None:
            self.send_error(404)
            return
        # Media players sometimes probe with Range. This endpoint is a live
        # stream: ignore Range, return 200 and never claim it is a fixed file.
        self.send_response(200)
        self.send_header("Content-Type", "video/mp2t")
        self.send_header("Accept-Ranges", "none")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        if not body:
            return
        self.wfile.flush()
        _stream_segments(session, request, self.connection)


class SegmentedTimeShiftRecorder:
    """Thread-safe recording service with nonblocking prepare/start/stop.

    ``prepare`` allocates an isolated local stream without opening the provider.
    The player must stop its old input before ``start_prepared`` is called.
    ``start`` is a convenience for callers that already own that transition.
    ``stop`` invalidates requests immediately and performs cleanup off-thread.
    """
    def __init__(self, root, ffmpeg_finder, proxy_provider=None,
                 max_seconds=1800, max_bytes=2 * 1024 ** 3,
                 segment_seconds=2.0, startup_timeout=30.0, stall_timeout=45.0):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.ffmpeg_finder = ffmpeg_finder
        self.proxy_provider = proxy_provider
        self.max_seconds = max(2.0, float(max_seconds))
        self.max_bytes = max(1024 * 1024, int(max_bytes))
        self.segment_seconds = max(0.5, float(segment_seconds))
        self.startup_timeout = max(2.0, float(startup_timeout))
        self.stall_timeout = max(2.0, float(stall_timeout))
        self._lock = threading.RLock()
        self._session = None
        self._closing = []
        self._last_error = ""
        self.start_time = None
        self.buffer_file = ""  # intentionally no growing file compatibility shim
        self.buffer_path = ""
        atexit.register(self.close)

    @property
    def is_active(self):
        session = self._session
        return bool(session and session.window().active)

    @property
    def last_error(self):
        session = self._session
        return session.error if session and session.error else self._last_error

    @property
    def using_http(self):
        return False  # VLC uses native TCP and cannot inherit an HTTP proxy.

    @property
    def http_url(self):
        request = self.request_for_url(self.buffer_path)
        return request.http_url if request else ""

    def window(self):
        session = self._session
        return session.window() if session else BufferWindow(error=self._last_error)

    def file_size(self):
        return self.window().bytes

    def traffic_snapshot(self):
        """Monotonic captured TS bytes, not total NIC speed or loopback replay."""
        session = self._session
        if session is None: return None
        with session.condition:
            return session.token, session.captured_bytes

    def get_buffered_seconds(self):
        return self.window().duration

    def prepare(self, url, cache_ms=5000, *, realtime=False):
        self.stop()
        executable = self.ffmpeg_finder()
        if not executable or not Path(executable).is_file():
            self._last_error = "FFmpeg is required for live rewind. Install it in Settings."
            return ""
        self._last_error = ""
        session = _Session(self, os.fspath(url), int(cache_ms), realtime)
        session.predecessors = list(self._closing)
        try:
            server = _BufferHTTPServer(("127.0.0.1", 0), _BufferHandler)
            server.session = session
            session.server = server
            session.executable = executable
            session.server_thread = threading.Thread(target=server.serve_forever,
                                                    kwargs={"poll_interval": 0.1},
                                                    daemon=True, name="timeshift-http")
            session.server_thread.start()
            with self._lock:
                self._session = session
            self.start_time = datetime.datetime.now()
            request = self.playback_request(None)
            self.buffer_path = request.url
            return request.url
        except Exception:
            self._last_error = "The local live-rewind service could not start."
            self._close_session(session)
            return ""

    def start(self, url, cache_ms=5000, *, realtime=False):
        local_url = self.prepare(url, cache_ms, realtime=realtime)
        if local_url:
            self.start_prepared(local_url)
        return local_url

    def start_prepared(self, local_url):
        session = self._session
        if not session or not self.owns_url(local_url):
            return False
        with session.condition:
            if session.started:
                return True
            if session.stop_event.is_set():
                return False
            session.started = True
            session.worker = threading.Thread(target=self._capture, args=(session,),
                                              daemon=True, name="timeshift-capture")
            session.worker.start()
        return True

    def owns_url(self, url):
        session = self._session
        if not session:
            return False
        with session.condition:
            return any(str(url) in (r.url, r.http_url) for r in session.requests.values())

    def playback_request(self, seconds=None):
        """Create a local play request at seconds relative to the retained window.

        Seek precision is the source keyframe spacing, normally ~2 seconds.
        The resolved absolute start is available on the returned request once
        VLC connects; its elapsed clock is relative to that keyframe segment.
        """
        session = self._session
        if session is None:
            raise RuntimeError("Live rewind is not recording")
        with session.condition:
            if session.stop_event.is_set():
                raise RuntimeError("Live rewind is closing")
            window = session.window()
            target = None
            if seconds is not None:
                value = float(seconds)
                if not math.isfinite(value):
                    raise ValueError("Seek position must be finite")
                target = window.start + min(max(value, 0.0), window.duration)
            token = secrets.token_urlsafe(18)
            server = _BufferTCPServer(("127.0.0.1", 0), _BufferTCPHandler)
            request = PlaybackRequest(f"tcp://127.0.0.1:{server.server_address[1]}", token, target,
                                      http_url=f"http://127.0.0.1:{session.server.server_port}/{session.token}/{token}.ts")
            server.session, server.playback = session, request
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1},
                                      daemon=True, name="timeshift-local-stream")
            thread.start()
            session.tcp_servers.append(server)
            session.requests[token] = request
            # Requests are capabilities, not files. Keep only a small recent
            # set; existing HTTP handlers already hold their own reference.
            while len(session.requests) > 24:
                del session.requests[next(iter(session.requests))]
                old_server = session.tcp_servers.pop(0)
                # shutdown waits for the accept loop, never an active decoder.
                threading.Thread(target=self._close_tcp, args=(old_server,),
                                 daemon=True, name="timeshift-close-listener").start()
            return request

    def request_for_url(self, url):
        session = self._session
        if not session or not self.owns_url(url):
            return None
        with session.condition:
            return next((r for r in session.requests.values() if url in (r.url, r.http_url)), None)

    @staticmethod
    def _close_tcp(server):
        server.shutdown()
        server.server_close()

    def _command(self, session):
        command = [session.executable, "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
        if session.realtime:
            command += ["-re"]
        scheme = urlsplit(session.source).scheme.lower()
        if scheme in ("http", "https"):
            command += ["-rw_timeout", "15000000", "-reconnect", "1",
                        "-reconnect_streamed", "1", "-reconnect_on_network_error", "1",
                        "-reconnect_on_http_error", "429,5xx", "-reconnect_delay_max", "4"]
            if self.proxy_provider:
                try:
                    proxy = self.proxy_provider()
                    if proxy:
                        command += ["-http_proxy", str(proxy)]
                except Exception:
                    pass
        elif scheme in ("rtsp", "rtsps"):
            command += ["-rtsp_transport", "tcp", "-rw_timeout", "15000000"]
        command += ["-fflags", "+genpts+discardcorrupt", "-i", session.source,
                    "-map", "0:v:0?", "-map", "0:a?", "-map", "0:s?", "-dn", "-c", "copy",
                    "-max_interleave_delta", "1000000", "-flush_packets", "1",
                    "-f", "segment", "-segment_format", "mpegts",
                    "-segment_time", str(self.segment_seconds),
                    "-segment_list", str(session.index), "-segment_list_type", "csv",
                    "-segment_list_size", "4096", "-reset_timestamps", "0",
                    "-segment_format_options", "mpegts_flags=+resend_headers:mpegts_copyts=1",
                    str(session.directory / "part-%09d.ts")]
        return command

    def _capture(self, session):
        try:
            # A rapid channel change must finish the previous upstream input
            # before opening another one (single-connection IPTV accounts).
            for previous in session.predecessors:
                if not previous.closed.wait(4.5):
                    session.fail("The previous channel is still closing. Please retry.")
                    return
            if session.stop_event.is_set():
                return
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if _WINDOWS else 0
            with session.condition:
                if session.stop_event.is_set():
                    return
                # stderr is deliberately not retained: it can contain a
                # provider URL with credentials, and unbounded logs fill disk.
                env=os.environ.copy()
                no_proxy=env.get("no_proxy",env.get("NO_PROXY",""))
                env["no_proxy"]=env["NO_PROXY"]=",".join(x for x in (no_proxy,"localhost","127.0.0.1","::1") if x)
                session.process = subprocess.Popen(self._command(session), stdin=subprocess.DEVNULL,
                                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                                   env=env,creationflags=flags, start_new_session=not _WINDOWS)
            begun = time.monotonic()
            while not session.stop_event.wait(0.1):
                self._read_index(session)
                if session.error:
                    break
                code = session.process.poll()
                if code is not None:
                    self._read_index(session)
                    if code or not session.segments:
                        session.fail(f"Live rewind could not capture this stream (FFmpeg exit {code}).")
                    else:
                        with session.condition:
                            session.finished = True
                            session.condition.notify_all()
                    return
                if not session.segments and time.monotonic() - begun > self.startup_timeout:
                    session.fail("No playable keyframe reached the live buffer. Playback can continue directly.")
                    break
                if session.segments and time.monotonic() - session.last_progress > self.stall_timeout:
                    session.fail("The live buffer stopped receiving media. Reconnect the channel.")
                    break
                if not self._limit_disk(session):
                    break
        except Exception:
            session.fail("FFmpeg could not start the live buffer. Check its installation and disk access.")
        finally:
            if not self._terminate_capture(session):
                session.fail("The live buffer process could not be closed. Reconnect after it exits.")

    @staticmethod
    def _terminate_capture(session):
        """Stop the owned writer tree, including executable package-manager shims.

        Windows Popen.terminate()/kill() only stop the parent. Chocolatey's
        FFmpeg shim waits for a separate writer that retains the segment file
        handles. Never kill that parent before taskkill /T has found its child.
        Both cleanup and the capture worker use this lock and the same path.
        """
        with session.termination_lock:
            process = session.process
            if process is None or process.poll() is not None:
                return True
            if _WINDOWS:
                taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                                        "System32", "taskkill.exe")
                try:
                    result = subprocess.run([taskkill, "/PID", str(process.pid), "/T", "/F"],
                                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL, timeout=2.5,
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    if result.returncode and process.poll() is None:
                        return False
                except (OSError, subprocess.SubprocessError):
                    return process.poll() is not None
            else:
                # The capture starts in its own session. Killing this group
                # cannot affect the player, and also covers POSIX wrappers.
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                except OSError:
                    return False
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError:
                    return False
            try:
                process.wait(timeout=1)
                return True
            except (OSError, subprocess.TimeoutExpired):
                return False

    def _read_index(self, session):
        try:
            with session.index.open(newline="", encoding="utf-8") as source:
                rows = list(csv.reader(source))
        except (OSError, csv.Error, UnicodeError):
            return
        with session.condition:
            for row in rows:
                if len(row) != 3:
                    continue  # atomic list rewrites may be observed mid-write
                try:
                    name = Path(row[0]).name
                    number = int(name.removeprefix("part-").removesuffix(".ts"))
                    if number <= session.last_number or name != f"part-{number:09d}.ts":
                        continue
                    start, end = float(row[1]), float(row[2])
                    if not math.isfinite(start + end) or end <= start:
                        continue
                    path = session.directory / name
                    size = path.stat().st_size
                    if size <= 0:
                        continue
                    session.segments.append(Segment(number, path, start, end, size))
                    session.completed_bytes += size
                    session.captured_bytes = max(session.captured_bytes, session.completed_bytes)
                    session.last_number = number
                    session.last_progress = time.monotonic()
                except (ValueError, OSError):
                    continue
            if not session.segments:
                return
            total = sum(s.size for s in session.segments)
            while len(session.segments) > 1:
                first, last = session.segments[0], session.segments[-1]
                if last.end - first.start <= self.max_seconds and total <= self.max_bytes:
                    break
                session.segments.pop(0)
                total -= first.size
                try:
                    first.path.unlink()
                except OSError:
                    pass  # Windows open readers: retry orphaned files below.
            keep = {s.path.name for s in session.segments}
            for path in session.directory.glob("part-*.ts"):
                try:
                    number = int(path.stem.removeprefix("part-"))
                    if number <= session.last_number and path.name not in keep:
                        path.unlink(missing_ok=True)
                except (OSError, ValueError):
                    pass
            session.total_bytes = total
            session.condition.notify_all()

    def _limit_disk(self, session):
        """Include the active writer and Windows-locked files in the disk cap."""
        with session.condition:
            sizes = {}
            for path in session.directory.glob("part-*.ts"):
                try:
                    sizes[path] = path.stat().st_size
                except OSError:
                    continue
            physical = sum(sizes.values())
            # The completed total never decreases when the retention window evicts.
            # Include bytes already written to the current unfinished TS segment.
            active = sum(size for path,size in sizes.items()
                         if int(path.stem.removeprefix('part-')) > session.last_number)
            session.captured_bytes = max(session.captured_bytes, session.completed_bytes + active)
            while physical > self.max_bytes and len(session.segments) > 1:
                oldest = session.segments.pop(0)
                try:
                    oldest.path.unlink()
                    physical -= sizes.pop(oldest.path, 0)
                except OSError:
                    pass
            session.total_bytes = sum(s.size for s in session.segments)
            session.condition.notify_all()
            if physical > self.max_bytes or (sizes and max(sizes.values()) > min(self.max_bytes, 256 * 1024 ** 2)):
                # Polling can overshoot by data written since the previous
                # 100ms sample; stop the producer instead of growing forever.
                session.fail("Live rewind reached its disk limit before a safe segment boundary.")
                return False
        return True

    def stop(self):
        with self._lock:
            session, self._session = self._session, None
            self.start_time = None
            self.buffer_path = ""
            self._closing = [s for s in self._closing if not s.closed.is_set()]
            if session:
                session.stop_event.set()
                with session.condition:
                    session.condition.notify_all()
                self._closing.append(session)
            for pending in self._closing:
                # Channel changes call stop(), so retry transient Windows
                # sharing violations here as well as during final close().
                if pending is session or pending.cleanup_error:
                    if pending.cleanup_thread and pending.cleanup_thread.is_alive():
                        continue
                    pending.cleanup_thread = threading.Thread(target=self._close_session,
                                                              args=(pending,), daemon=True,
                                                              name="timeshift-cleanup")
                    pending.cleanup_thread.start()

    def _close_session(self, session):
        with session.cleanup_lock:
            if session.closed.is_set():
                return
            session.cleanup_error = ""
            session.stop_event.set()
            with session.condition:
                clients = list(session.clients)
                session.condition.notify_all()
            # Interrupt socket reads and writes before removing files.
            # Windows cannot unlink a segment still open in a reader thread.
            for client in clients:
                try:
                    client.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            stopped = self._terminate_capture(session)
            if session.server:
                session.server.shutdown()
                session.server.server_close()
            for server in session.tcp_servers:
                self._close_tcp(server)
            if session.worker and session.worker is not threading.current_thread():
                session.worker.join(timeout=1)
            deadline = time.monotonic() + 1
            with session.condition:
                while session.clients and time.monotonic() < deadline:
                    session.condition.wait(max(0, deadline - time.monotonic()))
                readers_closed = not session.clients
            if (not stopped or not readers_closed or
                    (session.worker and session.worker.is_alive())):
                session.cleanup_error = "The live buffer still has an active writer or reader."
                return
            # Only this generation's directory is removed. The closed event
            # means handles AND files are gone, not merely that retries ended.
            for _ in range(10):
                try:
                    shutil.rmtree(session.directory)
                    session.closed.set()
                    return
                except FileNotFoundError:
                    session.closed.set()
                    return
                except OSError:
                    time.sleep(0.1)
            session.cleanup_error = "The live buffer files are still locked and could not be removed."

    def close(self):
        self.stop()
        return self.wait_stopped()

    def wait_stopped(self, timeout=4.5):
        """Worker-only synchronization before opening a direct provider input."""
        deadline = time.monotonic() + timeout
        return all(session.closed.wait(max(0.0, deadline - time.monotonic()))
                   for session in list(self._closing))

