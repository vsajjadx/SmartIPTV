"""Exercise home and prompt actions without provider accounts or interactive dialogs."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox, QPushButton, QScrollArea, QWidget

import smart_tv_ui as tv
import tv_prompts
from tv_feature import HomeFeature


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_home_uses_unlocked_content_and_keeps_current_art(app):
    host = QWidget()
    player = SimpleNamespace(
        config_data={"settings": {"app_language": "en"}, "parental_control": {"enabled": True, "locked_cats": ["Private"]}},
        all_data={}, open_account_manager=Mock(), _navigate_from_home=Mock(),
        _check_parental_lock=lambda category, action: action(), play_index=Mock(), open_series=Mock(),
        epg_manager=SimpleNamespace(get_current_program=lambda name: {"title": "Evening bulletin"}),
    )
    host._player = player
    host._tv_keys = tv.NavKeys(host)
    requests = []
    hero = HomeFeature(host, lambda url, callback, size: requests.append(callback))
    hero.refresh()
    hero.play.click()
    player.open_account_manager.assert_called_once()

    blocked = dict(type="live", name="Hidden", url="fixture://one", category="Private")
    allowed = dict(type="live", name="Reporter", url="fixture://two", category="News", logo="fixture://news")
    player.all_data = {"live": [blocked, allowed]}
    hero.refresh()
    assert hero.title.text() == "Reporter" and hero.detail.text() == "Evening bulletin"
    assert hero.play.text() == "Watch channel"
    hero.play.click()
    player.play_index.assert_called_once_with(1)

    # Real Xtream catalog series entries have an ID and cover, with no playback URL.
    series = dict(type="series", sid=11, name="Travel", category="Documentary", logo="fixture://travel")
    player.all_data = {"series": [series]}
    hero.refresh()
    hero.play.click()
    player.open_series.assert_called_once_with(series)
    assert hero.title.text() == "Travel"
    pixmap = QPixmap(50, 35)
    pixmap.fill(QColor("#66bbff"))
    requests[0](pixmap)
    assert hero.art.art is None
    requests[1](pixmap)
    assert hero.art.art is pixmap
    hero.refresh()
    assert len(requests) == 2


def test_confirmation_keyboard_close_and_mouse_responses(app):
    owner = QWidget()
    owner.config_data = {"settings": {"app_language": "fa"}}

    def act(key=None):
        dialog = app.activeModalWidget()
        if key is not None:
            QTest.keyClick(dialog, key)
        else:
            btn = dialog.findChild(QPushButton, "primary")
            QTest.mouseClick(btn, Qt.MouseButton.LeftButton)

    for key, expected in ((Qt.Key.Key_Return, QMessageBox.StandardButton.No),
                          (Qt.Key.Key_Escape, QMessageBox.StandardButton.No),
                          (None, QMessageBox.StandardButton.Yes)):
        QTimer.singleShot(25, lambda k=key: act(k))
        assert tv_prompts.question(owner, "حذف", "حذف شود؟") == expected
    dialog = tv_prompts.Prompt(owner, "گزارش", "info")
    dialog.message("Long test line\n" * 500)
    assert dialog.findChild(QScrollArea) is not None
    assert dialog.layoutDirection() == Qt.LayoutDirection.RightToLeft
    assert dialog.windowFlags() & Qt.WindowType.FramelessWindowHint


def test_subtitle_colour_presets_hex_sliders_and_cancel(app):
    dialog = tv_prompts.ColourPrompt(QColor("#452102"), None, "Subtitle colour")
    assert [s.value() for s in dialog.sliders] == [69, 33, 2]
    dialog.hex.setText("#123")
    dialog.from_hex(dialog.hex.text())
    assert not dialog.ok.isEnabled()
    dialog.hex.setText("#aabbcc")
    dialog.from_hex(dialog.hex.text())
    assert dialog.ok.isEnabled() and dialog.colour.name() == "#aabbcc"
    dialog.sliders[0].setValue(32)
    assert dialog.hex.text() == "#20bbcc"
    next(b for b in dialog.findChildren(QPushButton) if b.accessibleName() == "#5ee1cd").click()
    assert dialog.colour.name() == "#5ee1cd"
    QTimer.singleShot(20, lambda: app.activeModalWidget().reject())
    assert not tv_prompts.colour(QColor("#123456"), None, "Colour").isValid()
