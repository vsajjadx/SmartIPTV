"""Live caption clock, editable target languages, and buffered synchronization."""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import tempfile
import time

from PyQt6.QtCore import QObject, QTimer, Qt
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QComboBox, QMenu

DEFAULT_LANGUAGES = ("fa", "en", "ar", "de", "fr", "es", "tr", "ru", "zh", "ja")
LANG_NAMES = {
    "fa":"فارسی","en":"English","ar":"العربية","ru":"Русский","fr":"Français","de":"Deutsch",
    "es":"Español","it":"Italiano","pt":"Português","tr":"Türkçe","zh":"中文 (简体)",
    "ja":"日本語","ko":"한국어","hi":"हिन्दी","ur":"اردو","nl":"Nederlands",
    "pl":"Polski","uk":"Українська","sv":"Svenska","el":"Ελληνικά","he":"עברית",
    "id":"Indonesia","vi":"Tiếng Việt","th":"ไทย","cs":"Čeština","ro":"Română",
    "hu":"Magyar","fi":"Suomi","da":"Dansk","no":"Norsk","sk":"Slovenčina",
    "bg":"Български","hr":"Hrvatski","sr":"Српски","az":"Azərbaycanca","ku":"کوردی",
    "ps":"پښتو","sw":"Kiswahili","bn":"বাংলা","ta":"தமிழ்","pa":"ਪੰਜਾਬੀ",
    "am":"አማርኛ","ka":"ქართული","hy":"Հայերեն",
}


def language_label(code):
    return f"{LANG_NAMES.get(code, code)} ({code.upper()})"


def normalize_languages(codes, supported, target=None):
    if not isinstance(codes, (tuple, list)):
        codes = DEFAULT_LANGUAGES
    result = []
    for value in codes:
        c = str(value).lower()
        if c in supported and c not in result:
            result.append(c)
    if not result:
        result = [c for c in DEFAULT_LANGUAGES if c in supported]
    if target in supported and target not in result:
        result.append(target)
    return result or [next(iter(supported))]


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def load_languages(path, supported, target):
    try:
        codes = json.loads(Path(path).read_text(encoding="utf-8")).get("languages")
    except (OSError, ValueError, TypeError, AttributeError):
        codes = None
    return normalize_languages(codes, supported, target)


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


class CaptionTimeline:
    """Relative audio-clock intervals and an ordered completed-chunk frontier."""
    def __init__(self):
        self.cues = []
        self.frontier = 0.

    def add(self, text, offset, duration):
        if offset is None:
            return
        try:
            start, length = float(offset), float(duration or 0)
        except (ValueError, TypeError):
            return
        if not math.isfinite(start + length) or start < 0:
            return
        if not text:
            self.frontier = max(self.frontier, start)
        elif length > 0:
            self.cues.append(Cue(start, start + length, text))
            self.cues.sort(key=lambda c: (c.start, c.end))

    def prune(self, earliest):
        self.cues = [c for c in self.cues if c.end > earliest]

    def at(self, position):
        for cue in reversed(self.cues):
            if cue.start <= position < cue.end:
                return cue
        return None


class SyncClock(QObject):
    """Caption lookahead based on the actual recorder and VLC playhead.

    It consumes a second local reader, not a second connection to the provider.
    If the recognition/translation pipeline cannot stay ahead, wait briefly;
    a bounded timeout falls back visibly rather than freezing forever.
    """
    def __init__(self, hybrid):
        super().__init__(hybrid)
        self.h = hybrid
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.tick)
        self.timeline = CaptionTimeline()
        self.state = "idle"
        self.request = self.raw = None
        self.held = False
        self.held_at = self.started = 0.
        self.shown = None
        self.priming_paused = False
        self.prime_position=None
        self.lags = []
        self.session = None

    def begin(self):
        self.stop()
        self.state = "priming"
        self.started = time.monotonic()
        self.h._sync_active = True
        self.h._raw_epoch = self.started
        self.timer.start()

    def release_pause(self):
        ref = self.h._player_ref
        if self.held and ref is not None and getattr(ref, "_ts_request", None) is self.request and getattr(ref, "_ts_paused_at", None) is None:
            try:
                self.h._mp.set_pause(0)
            except Exception:
                pass
        self.held = False

    def stop(self):
        self.timer.stop()
        self.release_pause()
        self.state = "idle"
        self.request = self.raw = None
        self.prime_position=None
        self.shown = None
        self.timeline = CaptionTimeline()
        self.lags = []
        self.session = None
        self.h.overlay.clear_text()

    def clear(self):
        if self.shown is not None:
            self.h.overlay.clear_text()
            self.shown = None

    def fail(self, message):
        self.release_pause()
        self.timer.stop()
        self.state = "idle"
        self.clear()
        self.h._sync_clock_failed(message)

    def add(self, text, offset, duration):
        if self.state == "idle":
            return
        self.timeline.add(text, offset, duration)
        if not text and self.raw is not None and self.raw.start is not None:
            ref = self.h._player_ref
            if ref is not None:
                lag = max(0., ref.ts_recorder.window().end - self.raw.start - self.timeline.frontier)
                self.lags.append(lag)
                self.lags = self.lags[-20:]

    def _render(self, position):
        cue = self.timeline.at(position)
        if cue == self.shown:
            return
        self.shown = cue
        if cue is None:
            self.h.overlay.clear_text()
        else:
            self.h.overlay.show_text(cue.text)
            # Do not let the generic five-second overlay timer clear a timed cue.
            self.h.overlay._hide_timer.stop()

    def _state(self):
        try:
            return str(self.h._mp.get_state()).rsplit(".", 1)[-1]
        except Exception:
            return "Error"

    def _hold(self, ref, request):
        if self.held or getattr(ref, "_ts_paused_at", None) is not None:
            return
        if self._state() == "Playing":
            self.h._mp.set_pause(1)
            self.held = True
            self.held_at = time.monotonic()
            self.request = request

    def live_target(self):
        ref=self.h._player_ref
        if self.state!="playing" or self.raw is None or self.raw.start is None or ref is None:return None
        window=ref.ts_recorder.window()
        margin=max(2.5,min(30.,float(self.h._sync_delay)))
        if self.h._auto_delay_enabled and self.lags:margin=max(2.5,min(30.,max(self.lags)+1.4))
        absolute=min(window.end-margin,self.raw.start+self.timeline.frontier-1.0)
        return max(0.,absolute-window.start)

    def tick(self):
        h = self.h
        ref = h._player_ref
        if not h._enabled or h._mp is None or ref is None or not h._is_live:
            self.stop()
            return
        if self.state == "idle":
            return
        now = time.monotonic()
        window = ref.ts_recorder.window()
        if window.error:
            self.fail("Live caption synchronization: buffer unavailable.")
            return
        request = getattr(ref, "_ts_request", None)
        if self.state == "priming":
            if now - self.started > 60:
                self.fail("Live captions could not prepare audio/translation in time.")
                return
            if not window.count or request is None or request.start is None or getattr(ref, "_ts_seeking", False):
                return
            if self.raw is None:
                absolute = ref._ts_playback_absolute()
                self.priming_paused = getattr(ref, "_ts_paused_at", None) is not None
                self.prime_position=max(window.start,min(window.end,absolute))
                # Decode a short context before the currently displayed position;
                # enabling CC in the middle of a sentence should not clip words.
                relative = max(0., min(window.duration, self.prime_position - window.start - 2.))
                self.raw = ref.ts_recorder.playback_request(relative)
                h._raw_buffer_request = self.raw
                snapshot = ref.ts_recorder.traffic_snapshot()
                self.session = snapshot[0] if snapshot else None
                self.request = request
                self._hold(ref, request)
                h._start_clock_capture(self.raw.url)
            if self.request is not request:
                # The viewer deliberately sought while priming. Do not reopen
                # an old generation's location over that user choice.
                self.timer.stop()
                h._start_pipeline()
                return
            if self.raw.start is None:
                return
            if self.raw.start < window.start:
                self.fail("Caption origin expired from the live buffer.")
                return
            needed = max(3., min(30., float(h._sync_delay)))
            if h._auto_delay_enabled and self.lags:
                needed = max(3., min(30., max(self.lags) + 1.4))
            prime=self.prime_position if self.prime_position is not None else self.raw.start
            if window.end-prime < needed or self.timeline.frontier < max(1.6,prime-self.raw.start+1.6):
                return
            self.held = False
            play = ref.ts_recorder.playback_request(max(0., prime - window.start))
            self.request = play
            self.state = "playing"
            ref._ts_open_request(play, delayed=True, paused=self.priming_paused)
            h.overlay.clear_text()
            return

        snapshot = ref.ts_recorder.traffic_snapshot()
        if not snapshot or snapshot[0] != self.session:
            self.fail("Live source changed; caption synchronization stopped.")
            return
        if request is None or request.start is None or getattr(ref, "_ts_seeking", False):
            self.clear()
            return
        if request is not self.request:
            self.request = request
            self.held = False
            self.clear()
        origin = self.raw.start
        position = ref._ts_playback_absolute() - origin
        if position < -.20:
            # The user selected content older than the current caption reader.
            self.timer.stop()
            h._start_pipeline()
            return
        self.timeline.prune(window.start - origin)
        self._render(position)
        if getattr(ref, "_ts_paused_at", None) is not None:
            self.held = False
            return
        if self._state() in ("Error", "Ended", "Stopped"):
            self.clear()
            return
        ahead = self.timeline.frontier - position
        if self.held:
            if self._state()=="Playing":
                self.held=False
            elif ahead >= .85:
                self.release_pause()
            elif now - self.held_at > 20:
                self.fail("Caption processor stalled; resumed unsynchronized playback.")
        elif ahead <= .14:
            self._hold(ref, request)


class LanguageEditor(QDialog):
    def __init__(self, hybrid, ui, parent=None):
        super().__init__(parent)
        self.hybrid = hybrid
        self.setWindowTitle("Caption languages / زبان‌های ترجمه")
        self.setWindowIcon(ui.brand_icon())
        self.resize(560, 480)
        self.setStyleSheet("QDialog{background:#142139;color:#edf2ff;}QLabel{color:#eaf1ff;}"+ui.BTN)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18,18,18,18)
        title = QLabel("زبان‌های قابل انتخاب زیرنویس زنده")
        title.setStyleSheet("font-size:21px;font-weight:650;color:#edf2ff;")
        layout.addWidget(title)
        note = QLabel("زبان‌های موجود در منوی پخش را اضافه یا حذف کنید. ترجمه نیازمند موتور نصب‌شده و پشتیبانی از زبان مقصد است.")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.list = QListWidget()
        self.list.setStyleSheet(ui.GRID)
        layout.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.available = QComboBox()
        self.available.setStyleSheet("QComboBox{background:#20324d;color:#eef3ff;padding:8px;border:1px solid #6f8db6;border-radius:8px;}QComboBox QAbstractItemView{background:#182742;color:white;}")
        row.addWidget(self.available, 1)
        plus = QPushButton("افزودن")
        plus.setIcon(ui.icon("plus"))
        plus.clicked.connect(self.add)
        row.addWidget(plus)
        remove = QPushButton("حذف")
        remove.setIcon(ui.icon("trash"))
        remove.clicked.connect(self.remove)
        row.addWidget(remove)
        layout.addLayout(row)
        foot = QHBoxLayout()
        foot.addStretch()
        cancel = QPushButton("لغو")
        cancel.clicked.connect(self.reject)
        foot.addWidget(cancel)
        save = QPushButton("ذخیره")
        save.setIcon(ui.icon("check"))
        save.clicked.connect(self.accept)
        foot.addWidget(save)
        layout.addLayout(foot)
        self.codes = list(hybrid.get_translation_languages())
        self.refresh()

    def refresh(self):
        self.list.clear()
        for code in self.codes:
            item = QListWidgetItem(language_label(code))
            item.setData(Qt.ItemDataRole.UserRole, code)
            self.list.addItem(item)
        self.available.clear()
        for code in sorted(self.hybrid.supported_translation_languages(), key=language_label):
            if code not in self.codes:
                self.available.addItem(language_label(code), code)

    def add(self):
        code = self.available.currentData()
        if code and code not in self.codes:
            self.codes.append(code)
            self.refresh()

    def remove(self):
        row = self.list.currentRow()
        if row >= 0 and len(self.codes) > 1:
            self.codes.pop(row)
            self.refresh()

    def accept(self):
        self.hybrid.set_translation_languages(self.codes)
        super().accept()


def populate_combo(combo, hybrid):
    current = hybrid.get_translation_target()
    combo.blockSignals(True)
    combo.clear()
    for code in hybrid.get_translation_languages():
        combo.addItem(language_label(code), code)
    combo.setCurrentIndex(max(0, combo.findData(current)))
    combo.blockSignals(False)


def open_language_menu(hybrid, button, ui, dock):
    menu = QMenu(button)
    menu.setStyleSheet("QMenu{background:#172440;color:#eaf1ff;border:1px solid #576e9d;border-radius:12px;padding:7px;}QMenu::item{padding:10px 24px;}QMenu::item:selected{background:#405b8b;}")
    for code in hybrid.get_translation_languages():
        action = menu.addAction(ui.icon("language"), language_label(code))
        action.setCheckable(True)
        action.setChecked(code == hybrid.get_translation_target() and hybrid.get_translation_enabled())
        action.triggered.connect(lambda checked=False, c=code: hybrid.select_translation_language(c))
    action = menu.addAction("Original speech / زبان اصلی")
    action.setCheckable(True)
    action.setChecked(not hybrid.get_translation_enabled())
    action.triggered.connect(lambda: hybrid.set_translation_enabled(False))
    menu.addSeparator()
    menu.addAction(ui.icon("settings"), "Manage languages / مدیریت زبان‌ها", lambda: LanguageEditor(hybrid,ui,dock).exec())
    dock._tv_language_menu = menu
    menu.popup(button.mapToGlobal(button.rect().topLeft()))
