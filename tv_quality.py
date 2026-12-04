"""Manual HLS rendition selection, without changing channel identity."""
from __future__ import annotations

from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
import secrets
import threading
import time
from urllib.parse import urljoin, urlsplit

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QMenu

MAX_MASTER = 512 * 1024
_ATTR = re.compile(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)')
_URI = re.compile(r'\bURI="([^"]*)"')


def attributes(line):
    return {k: v.strip('"') for k, v in _ATTR.findall(line.partition(":")[2])}


def absolute_uri(base, uri):
    result = urljoin(base, uri)
    if urlsplit(result).scheme.lower() not in ("http", "https"):
        raise ValueError("Unsupported HLS URI scheme")
    return result


@dataclass(frozen=True)
class Variant:
    uri: str
    tag: str
    width: int
    height: int
    bandwidth: int
    fps: float
    index: int

    @property
    def short(self):
        return f"{self.height}p" if self.height else f"V{self.index+1}"

    @property
    def label(self):
        parts = [self.short]
        if self.fps > 0:
            parts.append(f"{self.fps:g} fps")
        if self.bandwidth > 0:
            parts.append(f"{self.bandwidth / 1e6:.2f} Mbps")
        return " · ".join(parts)


@dataclass(frozen=True)
class Master:
    base: str
    header: tuple
    media: tuple
    variants: tuple

    def pinned(self, variant):
        if variant not in self.variants:
            raise ValueError("Unknown variant")
        def rewrite(line):
            return _URI.sub(lambda m: 'URI="' + absolute_uri(self.base, m.group(1)) + '"', line)
        a = attributes(variant.tag)
        groups = {a[k] for k in ("AUDIO", "VIDEO", "SUBTITLES", "CLOSED-CAPTIONS") if k in a}
        media = [rewrite(line) for line in self.media if attributes(line).get("GROUP-ID") in groups]
        return "\n".join(["#EXTM3U", *map(rewrite, self.header), *media, variant.tag, variant.uri, ""])


def parse_master(text, base):
    lines = [x.strip() for x in text.lstrip("\ufeff").splitlines() if x.strip()]
    if not lines or lines[0] != "#EXTM3U":
        return Master(base, (), (), ())
    header, media, variants = [], [], []
    pending = None
    for line in lines[1:]:
        if line.startswith("#EXT-X-STREAM-INF:"):
            pending = line
        elif line.startswith("#EXT-X-MEDIA:"):
            media.append(line)
        elif line.startswith(("#EXT-X-VERSION:", "#EXT-X-INDEPENDENT-SEGMENTS", "#EXT-X-START:", "#EXT-X-SESSION-KEY:", "#EXT-X-DEFINE:")):
            header.append(line)
        elif pending and not line.startswith("#"):
            a = attributes(pending)
            try:
                w, h = map(int, a.get("RESOLUTION", "0x0").lower().split("x"))
            except ValueError:
                w = h = 0
            try:
                bandwidth = int(a.get("AVERAGE-BANDWIDTH") or a.get("BANDWIDTH") or 0)
            except ValueError:
                bandwidth = 0
            try:
                fps = float(a.get("FRAME-RATE", 0))
            except ValueError:
                fps = 0.
            try:
                uri = absolute_uri(base, line)
            except ValueError:
                pending = None
                continue
            variants.append(Variant(uri, pending, w, h, bandwidth, fps, len(variants)))
            pending = None
    return Master(base, tuple(header), tuple(media), tuple(sorted(variants, key=lambda v: (v.height, v.bandwidth, v.fps), reverse=True)))


def fetch_master(url, proxy=None):
    if urlsplit(url).scheme.lower() not in ("http", "https"):
        return Master(url, (), (), ())
    import requests
    local=urlsplit(url).hostname in ("127.0.0.1","localhost","::1")
    proxies = {"http": proxy, "https": proxy} if proxy and not local else None
    with requests.get(url, proxies=proxies, stream=True, timeout=(4, 6),
                      headers={"Accept": "application/vnd.apple.mpegurl, application/x-mpegURL, */*"}) as r:
        r.raise_for_status()
        data = bytearray()
        deadline=time.monotonic()+12
        for block in r.iter_content(chunk_size=4096):
            if time.monotonic()>deadline:raise TimeoutError("Master playlist probe timed out")
            data.extend(block)
            if len(data) >= 16 and not bytes(data).lstrip(b"\xef\xbb\xbf\r\n ").startswith(b"#EXTM3U"):
                return Master(url, (), (), ())
            if len(data) > MAX_MASTER:
                raise ValueError("Playlist too large")
        return parse_master(data.decode("utf-8-sig", "replace"), r.url)


class PinnedMaster:
    """Only serve the chosen playlist, never act as a generic HTTP proxy."""
    def __init__(self):
        self.items = {}
        self.lock = threading.Lock()
        owner = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_GET(self):
                with owner.lock:
                    body = owner.items.get(self.path)
                if body is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.apple.mpegurl")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    self.wfile.write(body)
                except OSError:
                    pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .1}, daemon=True).start()

    def add(self, master, variant):
        path = "/" + secrets.token_urlsafe(24) + "/master.m3u8"
        with self.lock:
            self.items[path] = master.pinned(variant).encode("utf-8")
            while len(self.items) > 8:
                del self.items[next(iter(self.items))]
        return f"http://127.0.0.1:{self.server.server_port}{path}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        with self.lock:
            self.items.clear()


class QualityController(QObject):
    ready = pyqtSignal(int, object, str)
    def __init__(self, player, proxy):
        super().__init__(player)
        self.player = player
        self.proxy = proxy
        self.generation = 0
        self.selected = {}
        self.pinned = None
        self.menu = None
        self.context = None
        self.ready.connect(self._receive)

    def current(self):
        return (getattr(self.player, "current_playing_channel", None) or {}).get("url", "")

    def label(self):
        item = self.selected.get(self.current())
        return item[0].short if item else "Auto"

    def route(self, channel):
        url = channel.get("url", "")
        return self.selected.get(url, (None, url))[1]

    def choose(self, source, master, variant):
        if source != self.current():
            return False
        p = self.player
        if getattr(p, "is_recording", False):
            p.status_lbl.setText("Stop recording before changing stream quality.")
            return False
        current = self.selected.get(source)
        if (current[0] if current else None) == variant:
            return True
        if variant is None:
            self.selected.pop(source, None)
        else:
            if self.pinned is None:
                self.pinned = PinnedMaster()
            route = self.pinned.add(master, variant)
            # Avoid retaining old subscription URLs or stale master paths.
            self.selected.clear()
            self.selected[source] = (variant, route)
        index=getattr(p,"current_index",-1)
        items=getattr(p,"current_items",None)
        if items is not None and not (0<=index<len(items) and items[index].get("url")==source):
            p.play_channel_direct(p.current_playing_channel,_quality_change=True)
        else:
            p.play_index(index, _skip_resume_save=True, _quality_change=True)
        return True

    def open(self, button, icons):
        source = self.current()
        if not source:
            return
        self.generation += 1
        generation = self.generation
        if self.menu is not None:
            self.menu.close()
        menu = QMenu(button)
        menu.setStyleSheet("QMenu{background:#172440;color:#eaf1ff;border:1px solid #576e9d;border-radius:12px;padding:7px;}QMenu::item{padding:10px 24px;}QMenu::item:selected{background:#405b8b;}QMenu::item:disabled{color:#8190ac;}")
        self.menu = menu
        self.context = (source, icons, menu)
        menu.addAction("Reading available qualities…").setEnabled(False)
        menu.popup(button.mapToGlobal(button.rect().topLeft()))
        try:
            proxy = self.proxy()
        except Exception:
            proxy = None
        def probe():
            try:
                master, error = fetch_master(source, proxy), ""
            except Exception:
                master, error = None, "Could not read the master playlist."
            self.ready.emit(generation, master, error)
        threading.Thread(target=probe, daemon=True, name="hls-quality-probe").start()

    def _receive(self, generation, master, error):
        if generation != self.generation or self.context is None:
            return
        source, icons, menu = self.context
        if source != self.current() or not menu.isVisible():
            return
        menu.clear()
        selected = self.selected.get(source)
        auto = menu.addAction(icons["icon"]("settings"), "Auto — provider default")
        auto.setCheckable(True)
        auto.setChecked(selected is None)
        auto.triggered.connect(lambda: self.choose(source, master, None))
        if master and master.variants:
            for variant in master.variants:
                action = menu.addAction(icons["icon"]("tv"), variant.label)
                action.setCheckable(True)
                action.setChecked(bool(selected and selected[0].uri == variant.uri))
                action.triggered.connect(lambda checked=False, v=variant: self.choose(source, master, v))
        else:
            menu.addSeparator()
            menu.addAction(error or "This source exposes no selectable HLS qualities.").setEnabled(False)

    def close(self):
        self.generation += 1
        if self.menu:
            self.menu.close()
        if self.pinned:
            self.pinned.close()
            self.pinned = None
        self.selected.clear()
