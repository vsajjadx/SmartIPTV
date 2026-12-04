"""TV-styled messages, text entry and subtitle colour selection."""
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QRegularExpressionValidator
from PyQt6.QtCore import QRegularExpression
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget,
)

_STYLE = """
QDialog#tvPrompt { background:transparent; }
QFrame#surface { background:#141f36; border:1px solid #536685; border-radius:20px; }
QLabel { background:transparent; border:none; color:#edf3ff; }
QLabel#heading { font-size:21px; font-weight:700; }
QLabel#message { font-size:15px; color:#d4def1; }
QLabel#preview { border-radius:10px; }
QScrollArea, QScrollArea > QWidget > QWidget { border:0; background:transparent; }
QLineEdit { background:#0c1527; color:#f2f6ff; border:1px solid #526888;
            padding:9px 12px; border-radius:9px; font-size:15px; }
QLineEdit:focus { border:2px solid #9bc7ff; }
QPushButton { color:#f3f6ff; background:#233451; border:1px solid #4a6287;
              border-radius:9px; padding:6px 14px; font-weight:600; }
QPushButton#primary { background:#414f9f; border-color:#7b8fd0; }
QPushButton:hover { background:#374f75; }
QPushButton:focus { border:2px solid #c4dcff; }
QPushButton:disabled { color:#8490ab; background:#26304a; border-color:#35425d; }
QPushButton#dismiss { padding:0; background:#1e2d48; }
QSlider::groove:horizontal { height:6px; background:#36455b; border-radius:3px; }
QSlider::sub-page:horizontal { background:#91b7f8; border-radius:3px; }
QSlider::handle:horizontal { background:#e8f2ff; border:1px solid #8baee4;
                             width:17px; margin:-6px 0; border-radius:8px; }
"""


def _widget_parent(parent):
    while parent is not None and not isinstance(parent, QWidget):
        parent = parent.parent()
    return parent or QApplication.activeWindow()


class Prompt(QDialog):
    def __init__(self, parent, title, symbol):
        from smart_tv_ui import brand_icon, clean_chrome_text, icon
        from tv_surfaces import _fa

        super().__init__(_widget_parent(parent), Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setProperty("tvSurfaceManaged", True)
        self.setObjectName("tvPrompt")
        self.setWindowIcon(brand_icon())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.fa = _fa(self)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self.fa else Qt.LayoutDirection.LeftToRight)
        title = clean_chrome_text(title)
        self.setWindowTitle(title)
        self.setStyleSheet(_STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        surface = QFrame()
        surface.setObjectName("surface")
        outer.addWidget(surface)
        layout = QVBoxLayout(surface)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(15)
        header = QHBoxLayout()
        badge = QLabel()
        badge.setPixmap(icon(symbol, "#a2c3ff", 64).pixmap(30, 30))
        heading = QLabel(title)
        heading.setTextFormat(Qt.TextFormat.PlainText)
        heading.setObjectName("heading")
        heading.setWordWrap(True)
        close = QPushButton()
        close.setObjectName("dismiss")
        close.setIcon(icon("close"))
        close.setFixedSize(38, 38)
        close.setAutoDefault(False)
        close.setAccessibleName(self.words("Close", "بستن"))
        close.setToolTip(close.accessibleName())
        close.clicked.connect(self.reject)
        header.addWidget(badge)
        header.addWidget(heading, 1)
        header.addWidget(close)
        layout.addLayout(header)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        layout.addLayout(self.body)
        self.actions = QHBoxLayout()
        self.actions.addStretch()
        layout.addLayout(self.actions)
        screen = self.screen().availableGeometry()
        self.setFixedWidth(min(520, max(240, screen.width() - 24)))
        self.setMaximumHeight(max(200, screen.height() - 24))

    def words(self, en, fa):
        return fa if self.fa else en

    def action(self, label, symbol, callback, *, primary=False, default=False):
        from smart_tv_ui import icon
        button = QPushButton(label)
        button.setAccessibleName(label)
        if primary:
            button.setObjectName("primary")
        button.setIcon(icon(symbol))
        button.setIconSize(QSize(19, 19))
        button.setMinimumHeight(40)
        button.setAutoDefault(False)
        button.setDefault(default)
        button.clicked.connect(callback)
        self.actions.addWidget(button)
        if default:
            button.setFocus()
        return button

    def message(self, text):
        body = QLabel(str(text))
        body.setObjectName("message")
        body.setTextFormat(Qt.TextFormat.PlainText)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.setWordWrap(True)
        body.ensurePolished()
        available_width = self.width() - 64
        natural_height = max(body.fontMetrics().height() + 5, body.heightForWidth(available_width))
        limit = max(80, self.maximumHeight() - 150)
        if natural_height <= limit:
            self.body.addWidget(body)
            return
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedHeight(limit)
        scroll.setWidget(body)
        self.body.addWidget(scroll)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 55:
            handle = self.windowHandle()
            if handle and handle.startSystemMove():
                event.accept()
                return
        super().mousePressEvent(event)


def _notice(parent, title, message, symbol):
    dialog = Prompt(parent, title, symbol)
    dialog.message(message)
    dialog.action(dialog.words("OK", "تأیید"), "check", dialog.accept, primary=True, default=True)
    dialog.exec()
    return QMessageBox.StandardButton.Ok


def information(parent, title, message):
    return _notice(parent, title, message, "info")


def warning(parent, title, message):
    return _notice(parent, title, message, "warning")


def critical(parent, title, message):
    return _notice(parent, title, message, "error")


def question(parent, title, message, buttons=QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
             default=QMessageBox.StandardButton.No):
    dialog = Prompt(parent, title, "help")
    dialog.message(message)
    if buttons & QMessageBox.StandardButton.No:
        dialog.action(dialog.words("No", "خیر"), "close", dialog.reject, default=default == QMessageBox.StandardButton.No)
    if buttons & QMessageBox.StandardButton.Yes:
        dialog.action(dialog.words("Yes", "بله"), "check", dialog.accept, primary=True,
                      default=default == QMessageBox.StandardButton.Yes)
    return QMessageBox.StandardButton.Yes if dialog.exec() else QMessageBox.StandardButton.No


class ColourPrompt(Prompt):
    """Presets, RGB and hex all edit the same colour; Cancel never applies a preview."""
    PRESETS = ("#ffffff", "#0a0a14", "#bec9da", "#ffe174", "#ff8a9d", "#bf9cff", "#82b9ff", "#5ee1cd")

    def __init__(self, initial, parent, title):
        super().__init__(parent, title, "sliders")
        self.colour = QColor(initial) if QColor(initial).isValid() else QColor("#ffffff")
        self.preview = QLabel()
        self.preview.setObjectName("preview")
        self.preview.setFixedHeight(38)
        self.body.addWidget(self.preview)
        presets = QHBoxLayout()
        presets.setSpacing(5)
        for value in self.PRESETS:
            key = QPushButton()
            key.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            key.setAutoDefault(False)
            key.setFixedHeight(33)
            key.setAccessibleName(value)
            key.setToolTip(value)
            key.setStyleSheet("QPushButton{background:" + value + ";border:1px solid #718099;border-radius:8px;padding:0;}"
                              "QPushButton:focus,QPushButton:hover{border:3px solid #668ae8;}")
            key.clicked.connect(lambda checked=False, v=value: self.set_colour(QColor(v)))
            presets.addWidget(key)
        self.body.addLayout(presets)
        rgb = QGridLayout()
        self.sliders = []
        for i, channel in enumerate((self.words("Red","قرمز"), self.words("Green","سبز"), self.words("Blue","آبی"))):
            rgb.addWidget(QLabel(channel), i, 0)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 255)
            slider.setAccessibleName(channel)
            slider.setMinimumHeight(26)
            slider.valueChanged.connect(self.from_sliders)
            self.sliders.append(slider)
            rgb.addWidget(slider, i, 1)
        self.body.addLayout(rgb)
        self.hex = QLineEdit()
        self.hex.setAccessibleName(self.words("Hex colour", "کد رنگ"))
        self.hex.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.hex.setValidator(QRegularExpressionValidator(QRegularExpression(r"#[0-9A-Fa-f]{6}"), self.hex))
        self.hex.setMaxLength(7)
        self.hex.textEdited.connect(self.from_hex)
        self.body.addWidget(self.hex)
        self.action(self.words("Cancel", "لغو"), "close", self.reject)
        self.ok = self.action(self.words("Apply colour", "اعمال رنگ"), "check", self.accept, primary=True, default=True)
        self.set_colour(self.colour)

    def set_colour(self, colour):
        self.colour = QColor(colour)
        for slider, value in zip(self.sliders, self.colour.getRgb()[:3]):
            old = slider.blockSignals(True)
            slider.setValue(value)
            slider.blockSignals(old)
        value = self.colour.name()
        self.preview.setStyleSheet("background:" + value + ";border:1px solid #667a98;border-radius:10px;")
        self.preview.setAccessibleName(value)
        self.hex.setText(value)
        self.ok.setEnabled(True)

    def from_sliders(self):
        self.set_colour(QColor(*(slider.value() for slider in self.sliders)))

    def from_hex(self, text):
        if self.hex.hasAcceptableInput():
            self.set_colour(QColor(text))
        else:
            self.ok.setEnabled(False)


def colour(initial, parent, title):
    dialog = ColourPrompt(initial, parent, title)
    return QColor(dialog.colour) if dialog.exec() == QDialog.DialogCode.Accepted else QColor()
