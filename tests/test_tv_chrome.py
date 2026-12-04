"""Actual VPN control and custom painters, isolated from network/startup work."""
import ast
from pathlib import Path
import sys

import pytest
from PyQt6.QtCore import QPoint, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QWidget

import smart_tv_ui as tv
from tv_chrome import draw_symbol


@pytest.fixture(scope="module")
def ui():
    app = QApplication.instance() or QApplication([])
    tv.setup_application(app)
    path = Path(__file__).resolve().parents[1] / "SmartIPTV.py"
    source = ast.parse(path.read_text(encoding="utf-8-sig"))
    names = {"_VpnToggleBtn", "_ResizeGrip", "HUDOverlay", "_SpeedGraphWidget", "_BandwidthChart"}
    body = [node for node in source.body if
        (isinstance(node, ast.ClassDef) and node.name in names) or
        (isinstance(node, ast.FunctionDef) and node.name == "_draw_emoji_centered")]
    settings = {"enabled": False}
    namespace = {"_tv_ui": tv, "load_proxy_settings": lambda: settings}
    exec("from PyQt6.QtCore import *\nfrom PyQt6.QtGui import *\nfrom PyQt6.QtWidgets import *", namespace)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), namespace)
    errors = []
    previous = sys.excepthook
    sys.excepthook = lambda *exc: errors.append(exc)
    yield app, namespace, settings
    sys.excepthook = previous
    assert not errors, [str(exc[1]) for exc in errors]


def test_vpn_icon_tracks_both_states_without_duplicate_emoji(ui):
    app, ns, settings = ui
    button = ns["_VpnToggleBtn"]()
    button.resize(40, 36)
    button.show()
    app.processEvents()
    off_key = button.icon().cacheKey()
    off = button.grab().toImage()
    assert button.text() == "" and not button.icon().isNull()
    assert button.property("vpnEnabled") is False
    assert "خاموش" in button.accessibleName()
    settings["enabled"] = True
    button._refresh()
    app.processEvents()
    assert button.icon().cacheKey() != off_key
    assert button.text() == ""
    assert button.property("vpnEnabled") is True
    assert "روشن" in button.accessibleName()
    assert button.grab().toImage() != off
    settings["enabled"] = False
    button._refresh()
    assert button.icon().cacheKey() == off_key
    button.hide()


@pytest.mark.parametrize("kind", ["volume", "mute", "seek", "aspect", "pause", "play"])
def test_hud_has_readable_backdrop_and_preserves_native_overlay_flags(ui, kind):
    app, ns, settings = ui
    parent = QWidget()
    parent.resize(800, 600)
    parent.show()
    hud = ns["HUDOverlay"](parent)
    if kind == "volume": hud.show_volume(125)
    elif kind == "mute": hud.show_volume(0)
    elif kind == "seek": hud.show_seek(-5000, 4_123_000)
    elif kind == "aspect": hud.show_aspect("16:9")
    elif kind == "pause": hud.show_playpause(True)
    else: hud.show_playpause(False)
    assert hud.timer.isActive()
    hud.ai.stop()
    hud.ao.stop()
    hud.timer.stop()
    hud.setWindowOpacity(1)
    app.processEvents()
    image = hud.grab().toImage()
    background = image.pixelColor(10, image.height() // 2)
    assert background.alpha() >= 230
    assert background.lightness() < 90
    assert hud.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert hud.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert hud.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    if kind in ("play", "pause"):
        parent.resize(900, 700)
        hud.update_pos()
        expected = parent.mapToGlobal(QPoint((parent.width()-hud.width())//2,
                                             (parent.height()-hud.height())//2))
        assert hud.pos() == expected
    if kind == "seek":
        assert "01:08:43" in hud._text
    hud.hide()
    parent.hide()


def test_known_symbols_use_vectors_and_unknown_user_text_remains_drawable(ui):
    app, ns, settings = ui
    image = QImage(120, 60, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setOpacity(.7)
    assert draw_symbol(painter, QRectF(0, 0, 50, 50), "▶", 30, QColor("#ffffff"), tv)
    assert painter.opacity() == pytest.approx(.7)
    assert not draw_symbol(painter, QRectF(50, 0, 70, 50), "Studio", 25, None, tv)
    ns["_draw_emoji_centered"](painter, QRectF(50, 0, 70, 50), "Studio", 25)
    painter.end()
    assert any(image.pixelColor(x, y).alpha() > 0 for x in range(60, 110) for y in range(10, 40))


def test_vector_resize_grip_keeps_drag_behavior(ui):
    app, ns, settings = ui
    panel = QWidget()
    panel.resize(240, 180)
    panel.setMinimumSize(120, 90)
    panel.show()
    grip = ns["_ResizeGrip"](panel)
    grip.move(220, 160)
    grip.show()
    app.processEvents()
    assert grip.text() == ""
    assert not grip.pixmap().isNull()
    QTest.mousePress(grip, Qt.MouseButton.LeftButton, pos=QPoint(8, 8))
    QTest.mouseMove(grip, QPoint(38, 28))
    QTest.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=QPoint(38, 28))
    assert panel.width() >= 260 and panel.height() >= 190
    assert not grip._dragging
    panel.hide()


class _Tracker:
    def __init__(self, values): self.values = values
    def get_channel_samples(self, channel): return list(enumerate(self.values))


@pytest.mark.parametrize("values", [[], [100, 800, 300, 1200, 900]])
def test_bandwidth_chart_uses_light_labels_on_dark_surface(ui, values):
    app, ns, settings = ui
    chart = ns["_BandwidthChart"](_Tracker(values))
    chart.resize(520, 200)
    chart.show()
    app.processEvents()
    image = chart.grab().toImage()
    assert image.pixelColor(510, 190).lightness() < 90
    left, right = (0, 55) if values else (100, 420)
    bright = sum(image.pixelColor(x, y).lightness() > 150
                 for x in range(left, right) for y in range(10, 190))
    assert bright > 20
    chart.hide()


def test_speed_graph_retains_bounded_history_and_renders_with_vector_label(ui):
    app, ns, settings = ui
    graph = ns["_SpeedGraphWidget"]()
    graph.resize(240, 30)
    for i in range(40): graph.push_kbps(100 + i * 75)
    assert len(graph._samples) == graph._MAX_SAMPLES
    assert "⚡" not in graph._label
    graph.show()
    app.processEvents()
    image = graph.grab().toImage()
    assert not image.isNull()
    assert any(image.pixelColor(x, y).lightness() > 150
               for x in range(184, 238) for y in range(4, 26))
    graph.hide()
