"""Render shared TV controls and exercise the real secondary-dialog entry points."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QLabel, QLineEdit, QListWidget, QPushButton, QSpinBox,
    QStyle, QStyleOptionComboBox, QStyleOptionFocusRect, QStyleOptionSpinBox, QVBoxLayout, QWidget,
)
from ui_harness import load_application, qt_application, settle


@pytest.fixture(scope="module")
def ui():
    module = load_application()
    return module, qt_application(module)


def test_all_standard_artwork_uses_the_tv_icon_library(ui):
    from tv_surfaces import NATIVE_ICONS

    module, app = ui
    style = app.style()
    for standard in QStyle.StandardPixmap:
        if standard == QStyle.StandardPixmap.SP_CustomBase:
            continue
        key = NATIVE_ICONS[standard.name]
        assert key in module._tv_ui.ICONS
        tint = {"warning": "#ffbf80", "error": "#ff8ba6"}.get(key, "#c4d6ff")
        expected = module._tv_ui.icon(key, tint).pixmap(24, 24).toImage()
        assert style.standardIcon(standard).pixmap(24, 24).toImage() == expected, standard.name


def test_themed_button_has_one_focus_ring_and_bare_button_keeps_an_indicator(ui):
    _, app = ui
    button = QPushButton()
    option = QStyleOptionFocusRect()
    option.initFrom(button)
    option.state |= QStyle.StateFlag.State_HasFocus
    for stylesheet, should_paint in [
        ("QPushButton:focus{border:2px solid white;}", False),
        ("", True),
    ]:
        button.setStyleSheet(stylesheet)
        image = QImage(46, 32, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        option.rect = image.rect()
        painter = QPainter(image)
        app._tv_style_v3.drawPrimitive(QStyle.PrimitiveElement.PE_FrameFocusRect, option, painter, button)
        painter.end()
        assert any(image.pixelColor(x, y).alpha() for x in range(46) for y in range(32)) == should_paint


def test_combobox_and_spin_arrows_are_visible_and_clickable(ui):
    from tv_surfaces import FIELD_QSS

    outer = QWidget()
    layout = QVBoxLayout(outer)
    combo = QComboBox()
    spin = QSpinBox()
    combo.addItems(["one", "two"])
    spin.setRange(0, 3)
    for field in (combo, spin):
        field.setStyleSheet(FIELD_QSS)
        field.setFixedSize(175, 42)
        layout.addWidget(field)
    outer.show()
    settle()
    try:
        for field, option, complex_control, subcontrol in (
            (spin, QStyleOptionSpinBox(), QStyle.ComplexControl.CC_SpinBox, QStyle.SubControl.SC_SpinBoxUp),
            (combo, QStyleOptionComboBox(), QStyle.ComplexControl.CC_ComboBox, QStyle.SubControl.SC_ComboBoxArrow),
        ):
            field.initStyleOption(option)
            arrow = field.style().subControlRect(complex_control, option, subcontrol, field)
            # Look inside the button so outer focus rings cannot count as art.
            art = field.grab(arrow.adjusted(3, 2, -3, -2)).toImage()
            pixels = [art.pixelColor(x, y) for x in range(art.width()) for y in range(art.height())]
            assert sum(c.red() > 140 and c.green() > 160 and c.blue() > 195 for c in pixels) >= 3
            QTest.mouseClick(field, Qt.MouseButton.LeftButton, pos=arrow.center())
        assert spin.value() == 1
        assert combo.view().isVisible()
        combo.hidePopup()
    finally:
        outer.close()


def test_sleep_presets_work_from_fullscreen_and_follow_persian(ui, monkeypatch):
    module, app = ui
    window = QWidget()
    window._player_ref = SimpleNamespace(config_data={"settings": {"app_language": "fa"}})
    selected = []
    controls = SimpleNamespace(_fs=window, _set_sleep=selected.append)

    def choose(dialog):
        assert dialog.windowFlags() & Qt.WindowType.FramelessWindowHint
        assert dialog.layoutDirection() == Qt.LayoutDirection.RightToLeft
        button = next(b for b in dialog.findChildren(QPushButton) if b.text() == "۳۰ دقیقه" or b.text() == "30 دقیقه")
        button.click()
        assert dialog.result() == QDialog.DialogCode.Accepted

    monkeypatch.setattr(module._tv_prompts.Prompt, "exec", choose)
    module._FloatingControlBar._show_sleep_dialog(controls)
    assert selected == [30]


def test_subtitle_key_cancel_and_save_preserve_password_semantics(ui, monkeypatch, tmp_path):
    module, app = ui
    player = QWidget()
    player.config_data = {"settings": {"os_api_key": "previous"}}
    player.toast = Mock()
    filename = tmp_path / "fixture.json"
    monkeypatch.setattr(module, "CONFIG_FILE", str(filename))

    def cancel(dialog):
        field = dialog.findChild(QLineEdit)
        assert field.echoMode() == QLineEdit.EchoMode.Password and field.text() == "previous"
        field.setText("abandoned")
        dialog.reject()

    monkeypatch.setattr(module._tv_prompts.Prompt, "exec", cancel)
    module.ParazitPlayer.open_os_api_key_dialog(player)
    assert player.config_data["settings"]["os_api_key"] == "previous"
    assert not filename.exists()

    def save(dialog):
        dialog.findChild(QLineEdit).setText("replaced")
        dialog.findChild(QPushButton, "primary").click()

    monkeypatch.setattr(module._tv_prompts.Prompt, "exec", save)
    module.ParazitPlayer.open_os_api_key_dialog(player)
    assert player.config_data["settings"]["os_api_key"] == "replaced"
    assert filename.exists()


def test_multiview_picker_has_one_action_row_and_plays_filtered_selection(ui, monkeypatch):
    module, app = ui
    window = QWidget()
    window.config_data = {}
    window.all_data = {"live": [{"name": "First", "url": "fixture-one"},
                               {"name": "Second", "url": "fixture-two"}]}
    cell = {"player": Mock(), "instance": Mock(), "label": QLabel()}

    def select(dialog):
        assert dialog.windowFlags() & Qt.WindowType.FramelessWindowHint
        watch = dialog.findChild(QPushButton, "primary")
        assert [dlg_button.text() for dlg_button in dialog.findChildren(QPushButton)
                if dlg_button.text()] == ["Cancel", "Watch channel"]
        search = dialog.findChild(QLineEdit)
        listing = dialog.findChild(QListWidget)
        search.setText("absent")
        assert not watch.isEnabled()
        search.setText("SECOND")
        assert listing.count() == 1 and watch.isEnabled()
        watch.click()
        return dialog.result()

    monkeypatch.setattr(module._tv_prompts.Prompt, "exec", select)
    module.MultiViewWindow._pick_channel(window, 0, cell)
    cell["instance"].media_new.assert_called_once_with("fixture-two")
    cell["player"].play.assert_called_once()
    assert cell["label"].text() == "Second"
