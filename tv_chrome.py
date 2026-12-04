"""Small vector painters for native playback overlays.

State, timers, native-window flags and playback callbacks remain in SmartIPTV.
Only the painter is shared with the TV presentation system here.
"""
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen


def draw_symbol(painter, rect, text, pixel_size, color, ui):
    """Draw recognized application symbols; leave arbitrary text to its caller."""
    if ui is None:
        return False
    key, caption = ui.icon_for_text(text)
    if not key or caption:
        return False
    target = QRectF(rect)
    side = max(1.0, min(float(pixel_size), target.width() * .8, target.height() * .8))
    icon_rect = QRectF(target.center().x() - side / 2,
                      target.center().y() - side / 2, side, side)
    tint = QColor(color) if color is not None else QColor("#e8f0ff")
    painter.save()
    painter.setOpacity(painter.opacity() * tint.alphaF())
    ui.icon(key, tint.name(), max(32, int(side * 2))).paint(
        painter, icon_rect.toAlignedRect(), Qt.AlignmentFlag.AlignCenter)
    painter.restore()
    return True


def paint_hud(widget, ui):
    """Opaque TV-glass feedback remains readable on bright and dark video."""
    p = QPainter(widget)
    try:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(widget.rect()).adjusted(.7, .7, -.7, -.7)
        gradient = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
        gradient.setColorAt(0, QColor(25, 38, 63, 250))
        gradient.setColorAt(1, QColor(16, 24, 43, 248))
        p.setPen(QPen(QColor(119, 146, 193, 180), 1.2))
        p.setBrush(gradient)
        radius = 24 if widget._mode == "playpause" else 16
        p.drawRoundedRect(bounds, radius, radius)
        key = getattr(widget, "_icon_key", "info")
        if widget._mode == "playpause":
            side = 38
            r = QRectF((widget.width() - side) / 2,
                       (widget.height() - side) / 2, side, side)
            ui.icon(key, "#e9f1ff", 96).paint(p, r.toAlignedRect())
            return
        ui.icon(key, "#bbd2ff", 64).paint(p, QRectF(15, 13, 27, 27).toAlignedRect())
        font = QFont("Segoe UI")
        font.setPixelSize(16)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(QColor("#edf3ff"))
        text_bounds = QRectF(53, 10, max(1, widget.width() - 69), 31)
        text = p.fontMetrics().elidedText(widget._text, Qt.TextElideMode.ElideRight,
                                        int(text_bounds.width()))
        p.drawText(text_bounds, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
        if widget._mode == "volume":
            track = QRectF(16, widget.height() - 20, widget.width() - 32, 5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#394a68"))
            p.drawRoundedRect(track, 2.5, 2.5)
            fraction = max(0.0, min(200.0, widget._vol)) / 200.0
            if fraction:
                fill = QRectF(track)
                fill.setWidth(track.width() * fraction)
                accent = QLinearGradient(track.topLeft(), track.topRight())
                accent.setColorAt(0, QColor("#8abfff"))
                accent.setColorAt(1, QColor("#b5a7ff"))
                p.setBrush(accent)
                p.drawRoundedRect(fill, 2.5, 2.5)
    finally:
        p.end()
