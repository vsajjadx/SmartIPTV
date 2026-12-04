"""Home feature for the user's actual live TV and media library."""
from PyQt6 import sip
from PyQt6.QtCore import QPointF, QRectF, Qt, QSize
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget


class FeatureArt(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.art = None
        self.symbol = "tv"
        self.setMinimumWidth(64)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event):
        from smart_tv_ui import icon

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath()
        clip.addRoundedRect(bounds, 14, 14)
        p.setClipPath(clip)
        w, h = bounds.width(), bounds.height()
        sky = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
        sky.setColorAt(0, QColor("#253756"))
        sky.setColorAt(.60, QColor("#65518a"))
        sky.setColorAt(1, QColor("#d38d9c"))
        p.fillRect(bounds, sky)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#edc6b2"))
        diameter = min(w * .45, h * .85)
        p.drawEllipse(QRectF(w * .66, -diameter * .33, diameter, diameter))
        for height, fill in ((.52, "#524d78"), (.64, "#393c64"), (.77, "#262e50")):
            ridge = QPainterPath(QPointF(-2, h * height))
            ridge.cubicTo(w * .19, h * (height - .40), w * .37, h * (height + .38), w * .59, h * height)
            ridge.cubicTo(w * .85, h * (height - .38), w, h * (height - .07), w + 2, h * (height - .12))
            ridge.lineTo(w + 2, h + 2)
            ridge.lineTo(-2, h + 2)
            ridge.closeSubpath()
            p.fillPath(ridge, QColor(fill))

        # Logos retain their aspect ratio and a quiet background for legibility.
        side = max(34, int(min(w * .44, h * .62, 110)))
        tile = QRectF(bounds.center().x() - side / 2, bounds.center().y() - side / 2, side, side)
        p.setPen(QPen(QColor(231, 238, 255, 100), 1))
        p.setBrush(QColor(13, 23, 43, 215))
        p.drawRoundedRect(tile, 17, 17)
        area = tile.adjusted(side * .17, side * .17, -side * .17, -side * .17).toRect()
        if self.art is not None and not self.art.isNull():
            size = self.art.size().scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
            target = QRectF(0, 0, size.width(), size.height())
            target.moveCenter(tile.center())
            p.drawPixmap(target, self.art, QRectF(self.art.rect()))
        else:
            icon(self.symbol, "#dae9ff", 128).paint(p, area)
        p.end()


class HomeFeature(QWidget):
    def __init__(self, home, request_image):
        from smart_tv_ui import button, label, lang_text

        super().__init__(home)
        self.home = home
        self.request_image = request_image
        self.entry = None
        self.image_key = None
        self.schedule_key = None
        self.presentation = None
        self.programme = ""
        self.setObjectName("tvHomeFeature")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet("QWidget#tvHomeFeature{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,"
                           "stop:0 #1b2c46,stop:1 #24213e);border:1px solid #46597d;border-radius:18px;}")
        row = QHBoxLayout(self)
        row.setContentsMargins(15, 13, 15, 13)
        row.setSpacing(18)
        body = QVBoxLayout()
        body.setContentsMargins(4, 2, 4, 2)
        body.setSpacing(4)
        self.kind = label("", 13, "#b4cbf1", 650)
        self.title = label("", 28, "#f4f6ff", 700)
        self.detail = label("", 15, "#c2cee3")
        for field in (self.kind, self.title, self.detail):
            field.setTextFormat(Qt.TextFormat.PlainText)
            field.setWordWrap(True)
            body.addWidget(field)
        body.addStretch(1)
        self.play = button(lang_text(home._player, "Watch", "تماشا"), self.activate, "play", 40)
        self.play.setStyleSheet("QPushButton{background:#cbdcff;color:#12213b;font-size:15px;font-weight:700;"
                                "border:2px solid #cbdcff;border-radius:10px;padding:7px 17px;}"
                                "QPushButton:hover,QPushButton:focus{background:white;border-color:#81bbff;}"
                                "QPushButton:pressed{background:#a7c8f5;}")
        self.play.setIconSize(QSize(18, 18))
        home._tv_keys.watch(self.play)
        body.addWidget(self.play, 0, Qt.AlignmentFlag.AlignLeading)
        row.addLayout(body, 6)
        self.art = FeatureArt()
        row.addWidget(self.art, 5)
        if lang_text(home._player, "en", "fa") == "fa":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    def activate(self):
        from smart_tv_ui import guarded_play
        if self.entry:
            guarded_play(self.home, self.entry)
        else:
            self.home._player.open_account_manager()

    def refresh(self):
        from datetime import datetime
        from smart_tv_ui import icon, lang_text, name

        player = self.home._player
        data = getattr(player, "all_data", None) or {}
        pc = player.config_data.get("parental_control", {})
        locked = set(pc.get("locked_cats", ())) - set(getattr(player, "_pc_unlocked_cats", ())) if pc.get("enabled") else set()
        entry = None
        kind = "live"
        for kind in ("live", "vod", "series"):
            entry = next((item for item in (data.get(kind) or ()) if isinstance(item, dict)
                          and (item.get("sid") is not None if kind == "series" else item.get("url"))
                          and item.get("category", "") not in locked), None)
            if entry is not None:
                break
        self.entry = dict(entry, type=entry.get("type") or kind) if entry else None
        symbol = {"live": "tv", "vod": "movie", "series": "series"}[kind] if entry else "tv"
        key = (symbol, entry.get("logo", "") if entry else "", (entry.get("url") or entry.get("sid")) if entry else "")
        if self.image_key != key:
            self.image_key = key
            self.art.symbol = symbol
            self.art.art = None
            self.art.update()
            if key[1]:
                def loaded(pixmap):
                    if not sip.isdeleted(self) and self.image_key == key and pixmap is not None and not pixmap.isNull():
                        self.art.art = pixmap
                        self.art.update()
                self.request_image(key[1], loaded, (256, 180))
        title = str(entry.get("name") or name(player, "tv")) if entry else name(player, "tv")
        manager = getattr(player, "epg_manager", None)
        stamp = (datetime.now().strftime("%Y%m%d%H%M"), key, title, id(getattr(manager, "_data", None)))
        if self.schedule_key != stamp:
            self.schedule_key = stamp
            current = manager.get_current_program(title) if manager and entry and kind == "live" else {}
            self.programme = (current or {}).get("title", "")
        if entry:
            caption = name(player, {"live": "tv", "vod": "vod", "series": "series"}[kind])
            detail = str(self.programme or entry.get("category") or "")
            action = lang_text(player, *{"live": ("Watch channel", "تماشای کانال"),
                                         "vod": ("Play movie", "پخش فیلم"),
                                         "series": ("Open series", "مشاهدهٔ قسمت‌ها")}[kind])
        else:
            caption = ""
            detail = lang_text(player, "Add a playlist to watch your channels here.", "برای تماشای کانال‌ها یک فهرست پخش اضافه کنید.")
            action = lang_text(player, "Add playlist", "افزودن فهرست پخش")
        presentation = (title, caption, detail, action, bool(entry))
        if presentation == self.presentation:
            return
        self.presentation = presentation
        self.title.setText(title)
        self.title.setToolTip(title)
        self.kind.setVisible(bool(caption))
        self.kind.setText(caption)
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))
        self.play.setText(action)
        self.play.setAccessibleName(action + (" · " + title if entry else ""))
        self.play.setIcon(icon("play" if entry else "plus", "#17263e"))
