"""Compact TV playback dock, sharing the player's existing playback controls.

No player or native video widget is created or reparented here.  The dock owns
presentation, keyboard focus and the lifetime of its optional tools popup only.
"""
from __future__ import annotations

from collections import deque
import time
import math

from tv_controls import FIELD_ART, MENU_ART

from PyQt6.QtCore import QPointF, pyqtSignal, QEvent, QObject, QPoint, QRect, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QAbstractButton, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QSizePolicy, QSlider, QTabWidget, QVBoxLayout,
    QWidget, QToolTip,
)


DOCK_HEIGHT = 138
MIN_DOCK_WIDTH = 420

BUTTON_QSS = """
QPushButton, QToolButton {
    color:#e7edff; background:rgba(48,63,94,105); border:1px solid transparent;
    border-radius:11px; padding:0; font-size:13px; font-weight:600;
}
QPushButton:hover, QToolButton:hover {background:#334563; border-color:#607ca9;}
QPushButton:focus, QToolButton:focus {background:#344f79; border:2px solid #afc8ff;}
QPushButton:pressed, QToolButton:pressed {background:#4b669b;}
QPushButton:checked, QToolButton:checked {background:#3e518e; border-color:#a6bfff;}
QPushButton:disabled, QToolButton:disabled {color:#687792; background:#1b263b;}
QPushButton[tvSubtitleFileState="loaded"] {background:#20443a; border-color:#6da88e;}
QPushButton[tvSubtitleFileState="error"] {background:#4f2b36; border-color:#b77e8e;}
"""
SLIDER_QSS = """
QSlider {background:transparent; border:none; min-height:26px;}
QSlider::groove:horizontal {height:4px; background:#34425f; border-radius:2px;}
QSlider::sub-page:horizontal {background:#a5baff; border-radius:2px;}
QSlider::handle:horizontal {background:#edf3ff; border:1px solid #a7bcf2;
    width:12px; height:12px; margin:-5px 0; border-radius:7px;}
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus {background:#b4d7ff;}
"""
LABEL_QSS = "QLabel {color:#aebdd8;background:transparent;border:none;font-size:12px;}"
PANEL_QSS = """
QFrame#tvPlaybackTools {background:#111c32; border:1px solid #455b82; border-radius:16px;}
QFrame#tvToolTile {background:#1b2942; border:1px solid #2d405f; border-radius:10px;}
QFrame#tvToolTile:hover {background:#223650; border-color:#617ba7;}
QTabWidget, QTabWidget::pane, QTabBar, QStackedWidget {border:none; background:#111c32;}
QTabBar {outline:0;}
QTabBar::tab {color:#aebfdf;background:#1a2740;border:none;border-radius:8px;
    padding:9px 16px;margin:0 4px 8px 0;font-size:13px;font-weight:600;}
QTabBar::tab:selected {color:#f1f5ff;background:#3a4b7f;}
QTabBar::tab:focus {border:1px solid #b6ccff;}
QScrollArea, QScrollArea>QWidget, QWidget#tvToolsBody {border:none;background:#111c32;}
QScrollBar:vertical {background:transparent;width:7px;}
QScrollBar::handle:vertical {background:#536688;border-radius:3px;min-height:28px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
""" + LABEL_QSS + BUTTON_QSS + SLIDER_QSS
MENU_QSS = """
QMenu {background:#162139;color:#e7eeff;border:1px solid #536a92;border-radius:10px;
    padding:7px;font-size:13px;}
QMenu::item {padding:8px 26px 8px 13px;border-radius:6px;}
QMenu::item:selected {background:#3a527d;}
QMenu::item:disabled {color:#73829c;}
QMenu::separator {height:1px;background:#344563;margin:6px 9px;}
""" + MENU_ART


def _text(c, en, fa):
    player = getattr(c._fs, "_player_ref", None)
    config = getattr(player, "config_data", {})
    lang = config.get("settings", {}).get("app_language", config.get("app_language", "en"))
    return fa if str(lang).lower().startswith("fa") else en


def _managed(widget):
    widget.setProperty("tvTransportManaged", True)
    return widget


def _release_size(widget, min_width=0, min_height=0):
    widget.setMinimumSize(min_width, min_height)
    widget.setMaximumSize(16777215, 16777215)


def _label(text, parent=None, large=False):
    label = _managed(QLabel(text, parent))
    label.setStyleSheet(LABEL_QSS if not large else
        "QLabel {color:#f1f5ff;background:transparent;border:none;font-size:19px;font-weight:650;}")
    label.setWordWrap(True)
    return label


def _button(ns, c, key, en, fa, callback):
    button = _managed(QPushButton())
    caption = _text(c, en, fa)
    button.setIcon(ns["icon"](key, "#dce7ff", 48))
    button.setIconSize(QSize(21, 21))
    button.setToolTip(caption)
    button.setAccessibleName(caption)
    button.setStyleSheet(BUTTON_QSS)
    button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    button.clicked.connect(callback)
    return button


class SignalHistory(QObject):
    """Sample deltas from the current VLC input, shared by both presentations."""
    changed = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.samples = deque(maxlen=24)
        self.rate_samples = deque(maxlen=120)
        self.rate_source = None
        self.rate_previous = None
        self.rate_kind = 'receive'
        self.source = None
        self.previous = None
        self.quality = None
        self.kbps = None
        self.last_sample = None

    def reset(self):
        if self.source is None and not self.samples:
            return
        self.source = self.previous = self.last_sample = None
        self.quality = self.kbps = None
        self.samples.clear()
        self.rate_samples.clear()
        self.rate_source = self.rate_previous = None
        self.changed.emit()

    def _observe_rate(self, source, received, now, kind):
        if source != self.rate_source:
            self.rate_source=source
            self.rate_previous=None
            self.rate_samples.clear()
            self.kbps=None
        self.rate_kind=kind
        if self.rate_samples and 0<=now-self.rate_samples[-1][0]<.75:
            return
        self.kbps=None
        if received is not None:
            if self.rate_previous is not None:
                last, previous=self.rate_previous
                if now>last and received>=previous:
                    self.kbps=(received-previous)*8/(now-last)/1000
                elif received<previous:
                    self.rate_samples.clear()
            self.rate_previous=(now,received)
        else:
            self.rate_previous=None
        self.rate_samples.append((now,self.kbps))
        while self.rate_samples and self.rate_samples[0][0]<now-60:
            self.rate_samples.popleft()

    def observe(self, source, stats, now, traffic=None):
        if source != self.source:
            self.previous = None
            self.samples.clear()
            self.source = source
            self.last_sample = None
        if self.last_sample is not None and 0 <= now - self.last_sample < .75:
            return False
        self.last_sample = now
        self.quality = None
        received=None
        if stats is None:
            self.previous = None
        else:
            displayed = stats.displayed_pictures
            lost = stats.lost_pictures
            received = max(stats.read_bytes, stats.demux_read_bytes)
            if self.previous is not None:
                last_time, last_displayed, last_lost, last_bytes = self.previous
                delivered, dropped = displayed-last_displayed, lost-last_lost
                if delivered < 0 or dropped < 0 or received < last_bytes:
                    self.samples.clear()
                elif now > last_time and delivered+dropped:
                    self.quality=100*delivered/(delivered+dropped)
            self.previous=(now,displayed,lost,received)
        if traffic is None:
            kind="receive" if str(source[1]).lower().startswith(("http:","https:","rtsp:","rtmp:","udp:","rtp:")) else "media"
            traffic=(source,received,kind)
        self._observe_rate(traffic[0],traffic[1],now,traffic[2])
        self.samples.append(self.quality)
        self.changed.emit()
        return True

def observe_dock_signal(c,source,stats,now):
    ref=getattr(c._fs,"_player_ref",None)
    rec=getattr(ref,"ts_recorder",None)
    traffic=None
    if rec is not None and getattr(ref,"_ts_playback_url",""):
        capture=rec.traffic_snapshot()
        traffic=(("capture",capture[0]),capture[1],"capture") if capture else (("capture",source[0]),None,"capture")
    return c._tv_signal.history.observe(source,stats,now,traffic)

def sample_playback_signal(c, vlc_module, force=False):
    """Both transport timers sample the active VLC media independently of visibility."""
    chart = getattr(c, "_tv_signal", None)
    if chart is None:
        return
    history = chart.history
    mp = getattr(c, "_mp", None)
    if mp is None:
        return
    # The window clears its active media before dispatching asynchronous stop.
    # Never sample a stale media-player handle from an invisible legacy dock.
    if hasattr(c._fs, "_mp") and c._fs._mp is not mp:
        if c._fs._mp is None:
            history.reset()
        return
    if vlc_module is None:
        return
    now = time.monotonic()
    channel = c._ch.get("url")
    if (not force and history.source and history.source[0] == channel and
            history.last_sample is not None and 0 <= now-history.last_sample < .75):
        return
    mrl = ""
    stats = None
    try:
        media = c._mp.get_media()
        if media:
            mrl = media.get_mrl() or ""
            if isinstance(mrl, bytes):
                mrl = mrl.decode("utf-8", errors="replace")
            counters = vlc_module.MediaStats()
            if media.get_stats(counters):
                stats = counters
    except (AttributeError, OSError, RuntimeError, TypeError):
        pass
    observe_dock_signal(c,(channel,mrl),stats,now)


def suppress_hover_tooltip(obj):
    """Scope only to playback dock descendants and their popup menus."""
    while obj is not None:
        if isinstance(obj, QWidget):
            if obj.property("tvNoHoverTips") or type(obj).__name__ in ("_FloatingControlBar", "_MiniControlBar", "PlaybackTools"):
                return True
        obj = obj.parent() if hasattr(obj, "parent") else None
    return False


class NoHoverTips(QObject):
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.ToolTip and suppress_hover_tooltip(obj):
            QToolTip.hideText()
            legacy = getattr(QApplication.instance(), "_tv_global_tip_filter", None)
            if legacy is not None and legacy._tip is not None:
                try:
                    legacy._tip.hide()
                except RuntimeError:
                    legacy._tip = None
            event.accept()
            return True
        return False


def install_no_hover_tips(c):
    c.setProperty("tvNoHoverTips", True)
    app = QApplication.instance()
    if app is not None and not getattr(app, "_tv_no_hover_tips", None):
        app._tv_no_hover_tips = NoHoverTips(app)
        app.installEventFilter(app._tv_no_hover_tips)


class SignalChart(QWidget):
    def __init__(self, c):
        super().__init__(c)
        _managed(self)
        self.dock=c
        self.history = getattr(c._fs, "_tv_signal_history", None)
        if self.history is None:
            self.history = SignalHistory(c._fs)
            c._fs._tv_signal_history = self.history
        self.caption = _text(c, "Quality", "کیفیت")
        self.description = _text(c, "Stream quality · video frames displayed / displayed and dropped",
                                 "کیفیت پخش · سهم فریم‌های نمایش‌داده‌شده از فریم‌های نمایش‌داده‌شده و افت‌کرده")
        self.setAccessibleName(_text(c, "Stream quality", "کیفیت سیگنال"))
        self.history.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.caption = _text(self.dock, "Quality", "کیفیت")
        sample = self.history.quality
        self.value = "—" if sample is None else f"{sample:.0f}%"
        rate = self.history.kbps
        details = self.description + " · " + self.value
        if rate is not None:
            details += f" · {rate/1000:.2f} Mb/s"
        self.setAccessibleDescription(details)
        self.setToolTip(details)
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(.5,.5,-.5,-.5)
        p.setBrush(QColor("#122139"));p.setPen(QColor("#415d80"));p.drawRoundedRect(r,8,8)
        w,h=self.width(),self.height()
        font=self.font();font.setPixelSize(10);p.setFont(font)
        rate=self.history.kbps
        header=(f"{rate/1000:.2f} Mb/s" if rate is not None and rate>=1000
                else f"{rate:.0f} kb/s" if rate is not None else "— Mb/s")
        kind={"capture":"TS","receive":"RX","media":"MEDIA"}.get(self.history.rate_kind,"RX")
        top=kind+" · "+self.value
        font.setPixelSize(11);font.setBold(True);p.setFont(font)
        rate_width=p.fontMetrics().horizontalAdvance(header)
        font.setPixelSize(10);font.setBold(False);p.setFont(font)
        width=max(49,rate_width+10,p.fontMetrics().horizontalAdvance(top)+10)
        plot=QRectF(6,5,max(8,w-width-12),max(6,h-10))
        p.setPen(QColor("#9eb6d1"))
        p.drawText(QRectF(w-width,1,width-5,12),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,top)
        font.setPixelSize(11);font.setBold(True);p.setFont(font)
        p.setPen(QColor("#8ee9dc"))
        p.drawText(QRectF(w-width,12,width-4,h-12),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,header)
        samples=list(self.history.rate_samples)
        peak=max((v for _,v in samples if v is not None),default=0.)
        # Rounded dynamic scale; a steady stream still produces a filled area.
        exp=10**math.floor(math.log10(max(1000.,peak)))
        ceiling=next(x*exp for x in (1,2,5,10) if x*exp>=max(1000.,peak))
        p.save();p.setClipRect(plot.adjusted(-1,-1,1,1))
        p.setPen(QPen(QColor("#354b66"),.7,Qt.PenStyle.DotLine))
        for fraction in (0.,.5,1.):
            y=plot.top()+plot.height()*fraction
            p.drawLine(QPointF(plot.left(),y),QPointF(plot.right(),y))
        if samples:
            end=samples[-1][0]
            span=max(8.,min(60.,end-samples[0][0]))
            # New measurements occupy the true elapsed duration, and stale
            # measurements leave the 60-second rolling history. No synthetic noise.
            groups=[];group=[]
            for stamp,value in samples:
                if value is None:
                    if group:groups.append(group);group=[]
                    continue
                x=plot.right()-(end-stamp)*plot.width()/span
                y=plot.bottom()-plot.height()*max(0.,min(1.,value/ceiling))
                group.append(QPointF(x,y))
            if group:groups.append(group)
            grad=QLinearGradient(0,plot.top(),0,plot.bottom())
            grad.setColorAt(0,QColor(70,206,191,235));grad.setColorAt(1,QColor(49,159,166,135))
            for points in groups:
                if len(points)>1:
                    area=QPainterPath(points[0])
                    for point in points[1:]:area.lineTo(point)
                    area.lineTo(points[-1].x(),plot.bottom());area.lineTo(points[0].x(),plot.bottom());area.closeSubpath()
                    p.fillPath(area,grad)
                    trace=QPainterPath(points[0])
                    for point in points[1:]:trace.lineTo(point)
                    p.setPen(QPen(QColor("#84eadb"),1.4));p.drawPath(trace)
                    bar_width=max(1.,min(4.,plot.width()/max(1.,span)*.55))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(119,232,218,130))
                    for point in points:
                        if plot.bottom()-point.y()>.4:
                            p.drawRect(QRectF(point.x()-bar_width/2,point.y(),bar_width,plot.bottom()-point.y()))
                else:
                    point=points[0];p.setPen(Qt.PenStyle.NoPen);p.setBrush(grad)
                    p.drawRect(QRectF(point.x()-1.5,point.y(),3,max(1,plot.bottom()-point.y())))
            p.setPen(QColor("#8fb4cd"))
            font.setPixelSize(8);font.setBold(False);p.setFont(font)
            p.drawText(QRectF(plot.left()+1,plot.top(),plot.width()-2,10),
                       Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignTop,f"{ceiling/1000:g} M")
        p.restore();p.end()


class TimeshiftButton(QPushButton):
    """On demand rewind shortcut with actual position, expiry and failure feedback."""
    def __init__(self, c, ns):
        super().__init__(c)
        self.dock = c
        _managed(self)
        self.title = _text(c, "Timeshift", "تایم‌شیفت")
        self.setIcon(ns["icon"]("history", "#bee1fa", 40))
        self.setIconSize(QSize(17, 17))
        self.setStyleSheet(BUTTON_QSS + "QPushButton{border-radius:9px;}")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(self.title)
        self.clicked.connect(self.rewind)
        self.set_status({"state":"off", "behind":0, "buffered":0, "error":""})

    def rewind(self):
        ref = self.dock._ts_ref()
        if ref is not None:
            ref.timeshift_back(30)

    def set_status(self, status):
        c = self.dock
        state = status["state"]
        behind = int(status["behind"])
        retained = int(status["buffered"])
        delay = f"−{behind // 60:02d}:{behind % 60:02d}"
        if state in ("paused", "delayed"):
            caption = delay
        elif state == "buffering":
            caption = _text(c, "Buffering…", "بافرگیری…")
        elif state == "error":
            caption = _text(c, "Unavailable", "خطا")
        else:
            caption = self.title
        description = _text(c, "Rewind 30 s", "۳۰ ثانیه عقب") + " · "
        description += _text(c, "Buffer", "بافر") + f" {retained // 60:02d}:{retained % 60:02d}"
        if state in ("paused", "delayed"):
            mode = _text(c, "Paused", "مکث") if state == "paused" else _text(c, "Behind live", "فاصله از پخش زنده")
            description += f" · {mode} {delay}"
        if state == "off":
            description = _text(c, "Start the live buffer", "شروع بافر پخش زنده")
        elif state == "error":
            description = str(status["error"] or caption) + " · " + _text(c, "Retry", "تلاش دوباره")
        if self.text() != caption:
            self.setText(caption)
        if self.toolTip() != description:
            self.setToolTip(description)
            self.setAccessibleDescription(description)


def caption_control(c, ns, button):
    if button is None:
        button = QPushButton(c)
        button.setEnabled(False)
    else:
        button.setParent(c)
    _managed(button)
    button.setProperty("tvLiveCaptionControl", True)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    button.setAccessibleName(_text(c, "Live subtitles", "زیرنویس زنده"))
    button.setToolTip(button.accessibleName() if button.isEnabled() else
                      _text(c, "Live subtitles unavailable", "زیرنویس زنده در دسترس نیست"))
    button.setIcon(ns["icon"]("cc", "#e3eaff", 48))
    button.setIconSize(QSize(20, 20))
    button.setStyleSheet(BUTTON_QSS + "QPushButton{border-radius:9px;}")
    button.show()
    return button


def set_subtitle_file_status(button, state):
    if (button.property("tvSubtitleFileState") or "") != state:
        button.setProperty("tvSubtitleFileState", state)
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()


def live_edge_button(c, ns, button):
    _managed(button)
    caption = _text(c, "Live", "زنده")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setText(caption)
    button.setIcon(ns["icon"]("live", "#84e8bd", 36))
    button.setIconSize(QSize(13, 13))
    button.setToolTip(_text(c, "Return to live", "بازگشت به پخش زنده"))
    button.setAccessibleName(button.toolTip())
    button.setStyleSheet(BUTTON_QSS + "QPushButton{color:#c7f9e2;background:#193a35;border:1px solid #355951;border-radius:9px;}")
    return button


class ActionTile(QFrame):
    """The actual backend-bound button plus a readable, clickable caption."""
    def __init__(self, button, caption, parent=None):
        super().__init__(parent)
        _managed(self)
        self.setObjectName("tvToolTile")
        self.button = button
        self.setFocusProxy(button)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 5, 9, 5)
        row.setSpacing(8)
        _managed(button)
        button.setParent(self)
        button.setFixedSize(38, 38)
        button.setIconSize(QSize(20, 20))
        button.setStyleSheet(BUTTON_QSS)
        button.setAccessibleName(caption)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        row.addWidget(button)
        label = _label(caption)
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        label.setMinimumWidth(0)
        row.addWidget(label, 1)
        button.show()
        self.setMinimumHeight(50)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.button.click()
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class PlaybackTools(QFrame):
    """Screen-clamped popup. Qt owns popup focus, Escape and outside dismissal."""
    def __init__(self, c, ns):
        super().__init__(c, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        _managed(self)
        self.c = c
        self.ns = ns
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft
            if _text(c, "en", "fa") == "fa" else Qt.LayoutDirection.LeftToRight)
        self.setObjectName("tvPlaybackTools")
        self.setStyleSheet(PANEL_QSS)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumSize(320, 260)
        self.actions = {}
        self.tiles = []
        root = QVBoxLayout(self)
        root.setContentsMargins(15, 14, 15, 14)
        root.setSpacing(10)
        header = QHBoxLayout()
        header.addWidget(_label(_text(c, "Playback tools", "ابزارهای پخش"), large=True), 1)
        close = _button(ns, c, "close", "Close", "بستن", self.hide)
        close.setFixedSize(32, 32)
        header.addWidget(close)
        root.addLayout(header)
        self.tabs = _managed(QTabWidget())
        self.tabs.setDocumentMode(True)
        _managed(self.tabs.tabBar())
        self.tabs.tabBar().setDrawBase(False)
        root.addWidget(self.tabs, 1)
        self._controls_page()
        self._picture_page()
        self._details_page()

    def _page(self, en, fa):
        scroll = _managed(QScrollArea())
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = _managed(QWidget())
        body.setObjectName("tvToolsBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(2, 2, 4, 4)
        layout.setSpacing(11)
        scroll.setWidget(body)
        self.tabs.addTab(scroll, _text(self.c, en, fa))
        return layout

    def _action(self, key, button, en, fa, grid, index):
        if button is None:
            return index
        caption = _text(self.c, en, fa)
        self.actions[key] = button
        tile = ActionTile(button, caption)
        self.tiles.append(tile)
        grid.addWidget(tile, index // 2, index % 2)
        return index + 1

    def _controls_page(self):
        c, ns = self.c, self.ns
        page = self._page("Controls", "کنترل‌ها")
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        page.addLayout(grid)
        index = 0
        for attr, en, fa in (
            ("_bsub", "Subtitles", "زیرنویس"),
            ("_baudio", "Audio track", "صدای پخش"),
            ("_brec", "Record / stop", "شروع / توقف ضبط"),
            ("_basp", "Aspect ratio", "نسبت تصویر"),
            ("_bpip", "Picture in picture", "تصویر در تصویر"),
            ("_bautoplay", "Play next automatically", "پخش خودکار بعدی"),
            ("_bshot", "Screenshot", "عکس از تصویر"),
            ("_bsleep", "Sleep timer", "زمان خاموشی"),
            ("_bdl", "Download", "دانلود"),
            ("_bcast", "Cast to TV", "ارسال به تلویزیون"),
        ):
            index = self._action(attr, getattr(c, attr, None), en, fa, grid, index)
        player = getattr(c._fs, "_player_ref", None)
        if player is not None:
            callbacks = (
                ("guide", "TV guide", "راهنمای برنامه", "open_epg_dialog"),
                ("multiview", "MultiView", "نمایش چند کانال", "open_multiview_dialog"),
                ("audio", "Equalizer", "اکولایزر", "open_equalizer_dialog"),
                ("settings", "Settings", "تنظیمات", "open_full_settings"),
            )
            for key, en, fa, name in callbacks:
                callback = getattr(player, name, None)
                if callable(callback):
                    def open_window(checked=False, cb=callback):
                        self.hide()
                        cb()
                    b = _button(ns, c, key, en, fa, open_window)
                    index = self._action(key, b, en, fa, grid, index)
            favorite = _button(ns, c, "fav", "Favorite", "علاقه‌مندی",
                lambda: ns["_favorite_current"](player))
            index = self._action("favorite", favorite, "Favorite", "علاقه‌مندی", grid, index)
        network = getattr(c, "_bai_proxy_bar", None)
        if network is not None:
            network.setIcon(ns["icon"]("web"))
            network.setText("")
            self._action("_bai_proxy_bar", network, "Subtitle network", "شبکهٔ زیرنویس", grid, index)
        mode = getattr(c, "_bai_mode_bar", None)
        if isinstance(mode, QComboBox):
            page.addWidget(_label(_text(c, "Subtitle mode", "حالت زیرنویس")))
            _managed(mode)
            _release_size(mode, 120, 38)
            mode.setStyleSheet("QComboBox{background:#1d2c49;color:#e5edff;border:1px solid #536a92;border-radius:8px;padding:8px 12px;font-size:13px;}"
                "QComboBox QAbstractItemView{background:#1d2c49;color:#edf2ff;selection-background-color:#445e94;border:1px solid #647caa;}" + FIELD_ART)
            mode.setAccessibleName(_text(c, "Subtitle mode", "حالت زیرنویس"))
            blocked = mode.blockSignals(True)
            for i in range(mode.count()):
                key, caption = ns["icon_for_text"](mode.itemText(i))
                if key:
                    mode.setItemIcon(i, ns["icon"](key))
                    mode.setItemText(i, caption)
            mode.blockSignals(blocked)
            page.addWidget(mode)
            mode.show()
            self.actions["_bai_mode_bar"] = mode
        page.addSpacing(2)
        page.addWidget(_label(_text(c, "Playback speed", "سرعت پخش")))
        self._slider_row(page, c._sl_speed, c._lspeed, "Playback speed", "سرعت پخش")
        page.addStretch(1)

    def _slider_row(self, page, slider, value, en, fa):
        row = QHBoxLayout()
        row.setSpacing(12)
        _managed(slider)
        _release_size(slider, 80, 28)
        slider.setStyleSheet(SLIDER_QSS)
        slider.setOrientation(Qt.Orientation.Horizontal)
        slider.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        slider.setAccessibleName(_text(self.c, en, fa))
        slider.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        row.addWidget(slider, 1)
        _managed(value)
        _release_size(value, 45, 28)
        value.setStyleSheet(LABEL_QSS)
        value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(value)
        page.addLayout(row)
        slider.show()
        value.show()

    def _picture_page(self):
        c, ns = self.c, self.ns
        page = self._page("Picture", "تصویر")
        for slider_name, value_name, en, fa in (
            ("_sl_br", "_lbr", "Brightness", "روشنایی"),
            ("_sl_ct", "_lct", "Contrast", "کنتراست"),
            ("_sl_sat", "_lsat", "Saturation", "اشباع رنگ"),
            ("_sl_hue", "_lhue", "Hue", "رنگ"),
            ("_sl_gam", "_lgam", "Gamma", "گاما"),
        ):
            page.addWidget(_label(_text(c, en, fa)))
            self._slider_row(page, getattr(c, slider_name), getattr(c, value_name), en, fa)
        reset = _button(ns, c, "refresh", "Reset picture", "بازنشانی تصویر", c._reset_img)
        reset.setText(_text(c, "Reset picture", "بازنشانی تصویر"))
        reset.setMinimumHeight(38)
        page.addWidget(reset)
        self.actions["reset_picture"] = reset
        player = getattr(c._fs, "_player_ref", None)
        if player is not None and callable(getattr(player, "open_video_filters_dialog", None)):
            def open_filters():
                self.hide()
                player.open_video_filters_dialog()
            filters = _button(ns, c, "sliders", "All video settings", "همهٔ تنظیمات تصویر", open_filters)
            filters.setText(_text(c, "All video settings", "همهٔ تنظیمات تصویر"))
            filters.setMinimumHeight(38)
            page.addWidget(filters)
            self.actions["filters"] = filters
        page.addStretch(1)

    def _details_page(self):
        c = self.c
        page = self._page("Details", "اطلاعات")
        for attr, en, fa in (
            ("_clock_lbl", "Local time", "ساعت"),
            ("_lbl_vinfo", "Video and audio", "تصویر و صدا"),
            ("_lbl_vinfo_arm", "Stream details", "جزئیات پخش"),
            ("_net_speed_badge", "Transfer rate", "نرخ دریافت"),
        ):
            widget = getattr(c, attr, None)
            if widget is None:
                continue
            page.addWidget(_label(_text(c, en, fa)))
            _managed(widget)
            _release_size(widget, 0, 30)
            if isinstance(widget, QLabel):
                widget.setStyleSheet(LABEL_QSS)
                widget.setWordWrap(True)
                widget.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            page.addWidget(widget)
            widget.show()
        page.addWidget(_label(_text(c, "Stream address", "آدرس پخش")))
        url = c._lbl_url
        _managed(url)
        _release_size(url, 0, 42)
        url.setStyleSheet(LABEL_QSS)
        url.setWordWrap(True)
        url.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        url.setCursor(Qt.CursorShape.IBeamCursor)
        # The old label copied on every mouse press. The dedicated copy action
        # below lets this detail field support ordinary text selection.
        if "mousePressEvent" in url.__dict__:
            del url.mousePressEvent
        page.addWidget(url)
        copy = _button(self.ns, c, "copy", "Copy stream address", "کپی آدرس پخش", c._copy_url)
        copy.setText(_text(c, "Copy stream address", "کپی آدرس پخش"))
        copy.setMinimumHeight(38)
        page.addWidget(copy)
        self.actions["copy_url"] = copy
        page.addStretch(1)

    def open_at_dock(self):
        c = self.c
        c._lbl_url.setText(getattr(c, "_lbl_url_full", "") or c._ch.get("url", ""))
        player = getattr(c._fs, "_player_ref", None)
        index = getattr(player, "_pb_speed_idx", None)
        if isinstance(index, int) and 0 <= index < len(c._SPEED_STEPS):
            blocked = c._sl_speed.blockSignals(True)
            c._sl_speed.setValue(index)
            c._sl_speed.blockSignals(blocked)
            c._lspeed.setText(f"{c._SPEED_STEPS[index]:.2g}×")
        screen = c.screen() or QApplication.primaryScreen()
        bounds = screen.availableGeometry()
        width = min(520, max(320, bounds.width() - 24))
        height = min(590, max(260, bounds.height() - 24))
        self.resize(width, height)
        anchor = c.mapToGlobal(QPoint(c.width(), 0))
        x = max(bounds.left() + 8, min(anchor.x() - width, bounds.right() - width - 7))
        y = anchor.y() - height - 10
        if y < bounds.top() + 8:
            y = min(c.mapToGlobal(QPoint(0, c.height())).y() + 10, bounds.bottom() - height - 7)
        y = max(bounds.top() + 8, y)
        self.move(x, y)
        self.show()
        self.raise_()
        self.tabs.tabBar().setFocus(Qt.FocusReason.PopupFocusReason)
        c._hide_t.stop()

    def hideEvent(self, event):
        super().hideEvent(event)
        if self.c.isVisible():
            self.c._hide_t.start()


class DockInteraction(QObject):
    """Keep keyboard/popup interactions alive without adding a polling timer."""
    def __init__(self, c):
        super().__init__(c)
        self.c = c
        self.keyboard_active = False
        self.channel_key = (c._ch.get("url"), c._ch.get("type"))
        self._watched = []
        for w in [c] + c.findChildren(QWidget):
            if w.property("tvTransportManaged"):
                w.installEventFilter(self)
                self._watched.append(w)

    def sync_state(self):
        c = self.c
        player = getattr(c._fs, "_player_ref", None)
        c._tv_recording.setVisible(bool(getattr(player, "is_recording", False)))
        key = (c._ch.get("url"), c._ch.get("type"))
        if key != self.channel_key:
            self.channel_key = key
            c._tv_timeshift.set_status({"state":"off", "buffered":0, "behind":0, "error":""})
            c._tv_tools_popup.hide()
            c._tv_layout_size = None
            reflow_transport(c)

    def auto_hide(self):
        c = self.c
        focus = QApplication.focusWidget()
        focus_inside = focus is not None and (focus is c or c.isAncestorOf(focus))
        quality=getattr(getattr(c._fs,"_player_ref",None),"_tv_quality",None)
        menu_open=bool(quality and quality.menu and quality.menu.isVisible()) or bool(getattr(c,"_tv_language_menu",None) and c._tv_language_menu.isVisible())
        if menu_open or c._tv_tools_popup.isVisible() or (self.keyboard_active and focus_inside):
            c._hide_t.stop()
            return
        c.hide()

    def _move_focus(self, origin, key):
        scope = self.c._tv_tools_popup if self.c._tv_tools_popup.isVisible() else self.c
        choices = [w for w in scope.findChildren(QWidget)
            if w.isVisibleTo(scope) and w.isEnabled() and
            w.focusPolicy() != Qt.FocusPolicy.NoFocus and w is not origin and
            (isinstance(w, (QAbstractButton, QSlider)) or w is self.c._seek)]
        if not choices:
            return False
        p = origin.mapToGlobal(origin.rect().center())
        ranked = []
        for w in choices:
            q = w.mapToGlobal(w.rect().center())
            dx, dy = q.x() - p.x(), q.y() - p.y()
            primary, secondary = ((dx, dy) if key == Qt.Key.Key_Right else
                (-dx, dy) if key == Qt.Key.Key_Left else
                (dy, dx) if key == Qt.Key.Key_Down else (-dy, dx))
            if primary > 3:
                ranked.append((primary + abs(secondary) * 3, w))
        if not ranked:
            return False
        target = min(ranked, key=lambda x: x[0])[1]
        target.setFocus(Qt.FocusReason.OtherFocusReason)
        parent = target.parentWidget()
        while parent is not None and parent is not scope:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(target, 14, 14)
                break
            parent = parent.parentWidget()
        return True

    def eventFilter(self, obj, event):
        c, kind = self.c, event.type()
        if obj is c and kind in (QEvent.Type.Hide, QEvent.Type.Close):
            c._tv_tools_popup.hide()
            self.keyboard_active = False
        elif kind == QEvent.Type.MouseButtonPress:
            self.keyboard_active = False
            c._hide_t.stop()
        elif obj is c._seek and kind in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            focused = kind == QEvent.Type.FocusIn
            c._seek_container.setStyleSheet(
                "QWidget#tvTimeline{background:rgba(82,110,171,45);border:1px solid #9db9fb;border-radius:6px;}"
                if focused else "QWidget#tvTimeline{background:transparent;border:none;}")
        elif kind == QEvent.Type.KeyPress:
            self.keyboard_active = True
            c._hide_t.stop()
            key = event.key()
            if key == Qt.Key.Key_Escape:
                if c._tv_tools_popup.isVisible():
                    c._tv_tools_popup.hide()
                    c._tv_more.setFocus(Qt.FocusReason.OtherFocusReason)
                else:
                    c.hide()
                return True
            if key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
                if obj is c._seek and key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
                    c._seek_d(-5000 if key == Qt.Key.Key_Left else 5000)
                    return True
                if isinstance(obj, QSlider) and key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
                    return False
                if isinstance(obj, (QAbstractButton, QSlider)) or obj is c._seek:
                    return self._move_focus(obj, key)
        return super().eventFilter(obj, event)



def install_quality_language(c,ns):
    from tv_caption_sync import open_language_menu
    from types import SimpleNamespace
    def quality():
        player=getattr(c._fs,"_player_ref",None)
        controller=getattr(player,"_tv_quality",None)
        if controller is not None:controller.open(c._tv_quality,ns)
    def languages():
        hybrid=getattr(c._fs,"_hybrid_sub",None)
        if hybrid is not None and hasattr(hybrid,"get_translation_languages"):
            open_language_menu(hybrid,c._tv_caption_lang,SimpleNamespace(**ns),c)
    c._tv_quality=_button(ns,c,"tv","Stream quality","کیفیت پخش",quality)
    c._tv_quality.setParent(c);c._tv_quality.setText("Auto")
    c._tv_quality.setIconSize(QSize(14,14))
    c._tv_caption_lang=_button(ns,c,"language","Caption translation language","زبان ترجمه",languages)
    c._tv_caption_lang.setParent(c);c._tv_caption_lang.setIconSize(QSize(14,14))
    c._tv_caption_lang.setText("FA")
    for button in (c._tv_quality,c._tv_caption_lang):
        button.setStyleSheet(BUTTON_QSS+"QPushButton{font-size:11px;}")
    c._tv_feature_timer=QTimer(c)
    c._tv_feature_timer.setInterval(250)
    c._tv_feature_timer.timeout.connect(lambda:sync_quality_language(c))
    c._tv_feature_timer.start()
    sync_quality_language(c)

def sync_quality_language(c):
    player=getattr(c._fs,"_player_ref",None)
    controller=getattr(player,"_tv_quality",None)
    hybrid=getattr(c._fs,"_hybrid_sub",None)
    live=c._ch.get("type")=="live"
    if c._tv_quality.isHidden()==live:c._tv_quality.setVisible(live)
    c._tv_quality.setEnabled(controller is not None)
    if controller is not None:
        value=controller.label()
        if c._tv_quality.text()!=value:
            c._tv_quality.setText(value)
            c._tv_quality.setAccessibleName("Stream quality: "+value)
    if hybrid is not None and hasattr(hybrid,"get_translation_target"):
        text=hybrid.get_translation_target().upper() if hybrid.get_translation_enabled() else "SRC"
        if c._tv_caption_lang.text()!=text:
            c._tv_caption_lang.setText(text)
            c._tv_caption_lang.setAccessibleName("Caption language: "+text)
        c._tv_caption_lang.setEnabled(True)
    else:c._tv_caption_lang.setEnabled(False)

def modernize_transport(c, ns):
    if getattr(c, "_tv_transport_done", False):
        return
    _managed(c)
    install_no_hover_tips(c)
    # Detach the obsolete silhouette's layout.  Keep it alive because old
    # compatibility methods still hold its layouts and widget references.
    outer = c.layout()
    if outer is not None:
        while outer.count():
            item = outer.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
        outer.setContentsMargins(0, 0, 0, 0)
    # The new geometry is deliberate, not proportional to the old 860px shape.
    c._scalables = []
    c._tv_transport_done = True
    c._tv_reflowing = False
    c._tv_layout_size = None
    c.setObjectName("tvPlaybackDock")
    c.setStyleSheet("QWidget#tvPlaybackDock {background:transparent;}" + LABEL_QSS + SLIDER_QSS)
    c._MENU_SS = MENU_QSS
    for attr in ("_logo", "_htitle", "_seek_container", "_transport_container", "_blive"):
        w = getattr(c, attr)
        _managed(w)
        w.setParent(c)
        w.show()
    for attr in ("_logo", "_htitle"):
        w = getattr(c, attr)
        w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        w.setGraphicsEffect(None)
    c._logo.setFixedSize(34, 34)
    c._tv_recording = _managed(QLabel(c))
    c._tv_recording.setFixedSize(15, 15)
    c._tv_recording.setPixmap(ns["icon"]("record", "#ff718e", 32).pixmap(15, 15))
    c._tv_recording.setToolTip(_text(c, "Recording in progress", "در حال ضبط"))
    c._tv_recording.setAccessibleName(c._tv_recording.toolTip())
    c._tv_recording.hide()
    c._htitle.setStyleSheet("QLabel{color:#f1f5ff;background:transparent;border:none;font-size:16px;font-weight:650;}")
    live_edge_button(c, ns, c._blive).setFixedSize(64, 28)
    c._tv_signal = SignalChart(c)
    c._tv_signal.show()
    c._tv_captions = caption_control(c, ns, getattr(c, "_bai_sub_bar", None))
    install_quality_language(c,ns)
    c._tv_timeshift = TimeshiftButton(c, ns)
    c._ts_badge.hide()
    # Remove auxiliary indicators/buttons from the playback row. They are
    # rehosted in the popup below rather than shrunk to unreadable targets.
    transport = c._transport_container.layout()
    while transport.count():
        item = transport.takeAt(0)
        if item.widget() is not None:
            item.widget().hide()
    transport.setContentsMargins(0, 0, 0, 0)
    transport.setSpacing(5)
    c._transport_container.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    for attr in ("_bp", "_bb", "_bplay", "_bf", "_bn"):
        b = getattr(c, attr)
        _managed(b)
        b.setFixedSize(38, 38)
        b.setIconSize(QSize(21, 21))
        b.setStyleSheet(BUTTON_QSS)
        b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        b.setAccessibleName(b.toolTip() or _text(c, "Play / pause", "پخش / مکث"))
        transport.addWidget(b)
        b.show()
    c._bplay.setStyleSheet(BUTTON_QSS + "QPushButton{background:#5065a2;border-color:#7489c4;border-radius:13px;}QPushButton:hover{background:#657cbd;}")
    c._seek_container.layout().setContentsMargins(0, 0, 0, 0)
    c._seek_container.layout().setSpacing(10)
    c._seek_container.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    c._seek_container.setObjectName("tvTimeline")
    c._seek_container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    for attr in ("_lpos", "_ltot"):
        w = _managed(getattr(c, attr))
        w.setFixedWidth(54)
        w.setStyleSheet("QLabel{color:#b4c5e1;background:transparent;border:none;font-size:11px;font-family:'Consolas','Courier New',monospace;}")
    _managed(c._seek)
    c._seek.setAccessibleName(_text(c, "Playback timeline", "خط زمان پخش"))
    c._seek.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    c._tv_volume = _managed(QWidget(c))
    c._tv_volume.setObjectName("tvVolume")
    c._tv_volume.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    c._tv_volume.setStyleSheet("QWidget#tvVolume{background:#151f35;border:none;border-radius:8px;}")
    c._tv_volume.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    volume = QHBoxLayout(c._tv_volume)
    volume.setContentsMargins(0, 0, 0, 0)
    volume.setSpacing(5)
    for w in (c._lv, c._vol_sl, c._vol_lbl):
        _managed(w)
        w.setParent(c._tv_volume)
        w.show()
        volume.addWidget(w, 1 if w is c._vol_sl else 0)
    c._lv.setFixedWidth(22)
    c._lv.setAlignment(Qt.AlignmentFlag.AlignCenter)
    c._lv.setStyleSheet(LABEL_QSS)
    c._vol_lbl.setFixedWidth(38)
    c._vol_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    c._vol_lbl.setStyleSheet(LABEL_QSS)
    _release_size(c._vol_sl, 35, 28)
    c._vol_sl.setOrientation(Qt.Orientation.Horizontal)
    c._vol_sl.setStyleSheet(SLIDER_QSS)
    c._vol_sl.setAccessibleName(_text(c, "Volume", "صدا"))
    c._vol_sl.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    c._tv_volume.show()
    c._tv_tools_popup = PlaybackTools(c, ns)
    c._tv_more = _button(ns, c, "more", "More playback tools", "ابزارهای بیشتر پخش", lambda: toggle_tools(c))
    c._tv_more.setParent(c)
    c._tv_more.setFixedSize(38, 38)
    c._tv_more.show()
    player = getattr(c._fs, "_player_ref", None)
    c._tv_channels = _button(ns, c, "tv", "Channels", "کانال‌ها",
        lambda: player.toggle_osd() if player is not None else None)
    c._tv_channels.setParent(c)
    c._tv_channels.setFixedSize(38, 38)
    c._tv_channels.show()
    for attr in ("_btn_col_w", "_vol_col_w", "_img_panel", "_vtitle_w"):
        getattr(c, attr).hide()
    c._tv_interaction = DockInteraction(c)
    try:
        c._hide_t.timeout.disconnect(c._do_hide)
    except (TypeError, RuntimeError):
        pass
    c._hide_t.timeout.connect(c._tv_interaction.auto_hide)
    c._tick_t.timeout.connect(c._tv_interaction.sync_state)
    c.setMinimumWidth(MIN_DOCK_WIDTH)
    c.setFixedHeight(DOCK_HEIGHT)
    # Only horizontal resizing is useful for a three-row dock.
    for name, grip in getattr(c, "_edge_grips", {}).items():
        if name in ("top", "bottom"):
            grip.hide()
    c.resize(max(MIN_DOCK_WIDTH, c.width()), DOCK_HEIGHT)
    reflow_transport(c)


def toggle_tools(c):
    if c._tv_tools_popup.isVisible():
        c._tv_tools_popup.hide()
    else:
        c._tv_tools_popup.open_at_dock()


def reflow_transport(c):
    if not getattr(c, "_tv_transport_done", False) or not hasattr(c, "_tv_more"):
        return
    key = (c.width(), c.height(), c._ch.get("type") == "live")
    if getattr(c, "_tv_reflowing", False) or key == getattr(c, "_tv_layout_size", None):
        return
    c._tv_reflowing = True
    try:
        width, height, live = key
        pad = 16
        inner = max(1, width - 2 * pad)
        c._logo.move(pad, 13)
        c._tv_recording.move(pad + 24, 10)
        cc_width = 106 if width >= 800 else 36
        quality_width=72 if live else 0
        lang_width=48
        signal_width = min(220, max(100, inner // 4))
        cc_x = width - pad - cc_width
        c._tv_captions.setFixedSize(cc_width, 32)
        c._tv_captions.setText(c._tv_captions.accessibleName() if width >= 800 else "")
        c._tv_captions.move(cc_x, 12)
        lang_x=cc_x-lang_width-5
        c._tv_caption_lang.setGeometry(lang_x,12,lang_width,32)
        quality_x=lang_x-quality_width-(5 if live else 0)
        c._tv_quality.setGeometry(quality_x,12,quality_width,32)
        c._tv_quality.setVisible(live)
        signal_x=quality_x-signal_width-5
        c._tv_signal.setGeometry(signal_x,12,signal_width,32)
        c._htitle.setGeometry(pad+44,13,max(1,signal_x-pad-50),32)
        c._tv_timeshift.setVisible(live)
        c._blive.setVisible(live)
        ts_width = 122 if width >= 650 else 104
        c._tv_timeshift.setGeometry(pad, 49, ts_width, 28)
        c._blive.move(width - pad - c._blive.width(), 49)
        timeline_x = pad + ts_width + 8 if live else pad
        timeline_end = c._blive.x() - 8 if live else width - pad
        c._seek_container.setGeometry(timeline_x, 50, timeline_end - timeline_x, 27)
        for timer_label in (c._lpos, c._ltot):
            timer_label.setFixedWidth(38 if width < 600 else 54)
        size = 38 if width >= 480 else 34
        group_width = size * 5 + 20
        for name in ("_bp", "_bb", "_bplay", "_bf", "_bn"):
            b = getattr(c, name)
            if b.width() != size:
                b.setFixedSize(size, size)
        y = 85
        c._tv_more.move(width - pad - 38, y)
        c._tv_channels.move(pad, y)
        volume_width = min(172, max(80, width - 2 * pad - group_width - 110))
        volume_x = width - pad - 48 - volume_width
        primary_x = max(pad + 50, min((width - group_width) // 2, volume_x - group_width - 12))
        c._transport_container.setGeometry(primary_x, y, group_width, 38)
        c._tv_volume.setGeometry(volume_x, y, volume_width, 38)
        c._vol_lbl.setVisible(width >= 520)
        if hasattr(c, "_apply_htitle_elide"):
            c._apply_htitle_elide()
        c._tv_layout_size = key
    finally:
        c._tv_reflowing = False


def transport_bg(width, height):
    pixmap = QPixmap(max(1, width), max(1, height))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(1, 1, max(1, width - 2), max(1, height - 2))
    gradient = QLinearGradient(0, 0, width, height)
    gradient.setColorAt(0, QColor(22, 33, 54, 248))
    gradient.setColorAt(1, QColor(16, 23, 42, 250))
    painter.setPen(QPen(QColor(84, 105, 143, 185), 1))
    painter.setBrush(gradient)
    painter.drawRoundedRect(r, 18, 18)
    painter.setPen(QPen(QColor(105, 130, 195, 38), 1))
    painter.drawLine(QPoint(17, 79), QPoint(max(18, width - 17), 79))
    painter.end()
    return pixmap


def set_mini_channel(c):
    live = c._ch.get("type") == "live"
    c._blive.setVisible(live)
    c._tv_timeshift.setVisible(live)
    c._tv_timeshift.set_status({"state":"off", "buffered":0, "behind":0, "error":""})


def install_mini_dock(c, ns):
    # Keep all window actions in their original order and attach a second row
    # below them. It shares the fullscreen sampler and subtitle controller.
    _managed(c)
    install_no_hover_tips(c)
    c.setFixedHeight(88)
    c.resize(max(440, c.width()), 88)
    bg = c._bg
    old = bg.layout()
    row = QWidget(bg)
    row.setObjectName("tvMiniPrimary")
    row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    row.setStyleSheet("QWidget#tvMiniPrimary{background:#151f35;border:none;border-radius:8px;}")
    row.setLayout(old)
    shell = QVBoxLayout(bg)
    shell.setContentsMargins(9, 3, 9, 5)
    shell.setSpacing(2)
    old.setContentsMargins(0, 0, 0, 0)
    old.setSpacing(4)
    shell.addWidget(row, 1)
    tools = QHBoxLayout()
    tools.setContentsMargins(0, 0, 0, 0)
    tools.setSpacing(5)
    tools.setDirection(QHBoxLayout.Direction.LeftToRight)
    c._tv_signal = SignalChart(c)
    c._tv_signal.setMinimumSize(96, 28)
    tools.addWidget(c._tv_signal, 1)
    hybrid = getattr(c._fs, "_hybrid_sub", None)
    button = hybrid.make_toggle_button(c) if hybrid is not None else None
    c._tv_captions = caption_control(c, ns, button)
    c._tv_captions.setText("")
    c._tv_captions.setFixedSize(36, 28)
    tools.addWidget(c._tv_captions)
    install_quality_language(c,ns)
    c._tv_quality.setFixedSize(66,28)
    c._tv_caption_lang.setFixedSize(45,28)
    tools.addWidget(c._tv_quality)
    tools.addWidget(c._tv_caption_lang)
    c._tv_timeshift = TimeshiftButton(c, ns)
    c._tv_timeshift.setFixedSize(86, 28)
    tools.addWidget(c._tv_timeshift)
    def go_live():
        ref = c._ts_ref()
        if ref is not None:
            ref.return_to_live()
    c._blive = live_edge_button(c, ns, QPushButton(c))
    c._blive.setFixedSize(55, 28)
    c._blive.clicked.connect(go_live)
    tools.addWidget(c._blive)
    shell.addLayout(tools)
    set_mini_channel(c)
    bg.setGeometry(c.rect())


def install(namespace):
    """Bind after smart_tv_ui and its shared vector/surface helpers exist."""
    original_mini = namespace.setdefault("_base_mini_bar_style", namespace["style_mini_bar"])

    def style_mini(c):
        if hasattr(c, "_tv_signal"):
            return
        original_mini(c)
        install_mini_dock(c, namespace)

    namespace["style_mini_bar"] = style_mini
    namespace["sample_playback_signal"] = sample_playback_signal
    namespace["set_subtitle_file_status"] = set_subtitle_file_status
    namespace["set_mini_channel"] = set_mini_channel
    namespace["modernize_transport"] = lambda c: modernize_transport(c, namespace)
    namespace["reflow_transport"] = reflow_transport
    namespace["transport_bg"] = transport_bg
    namespace["GLYPHS"].setdefault("🔴", "record")
