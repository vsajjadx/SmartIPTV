"""Remote navigation must keep the focused control visible and aligned."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime, timedelta
import unittest

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QLineEdit, QListWidget, QPushButton, QScrollArea, QWidget,
)

import smart_tv_ui as tv


class _GuidePlayer(QWidget):
    def __init__(self):
        super().__init__()
        self.config_data = {"settings": {"app_language": "en"}}
        self.epg_manager = self

    def get_programs(self, name):
        start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        return [{"title": f"Programme {hour}", "desc": "Fixture programme",
                 "start": (start + timedelta(hours=hour)).strftime("%Y%m%d%H%M"),
                 "stop": (start + timedelta(hours=hour + 1)).strftime("%Y%m%d%H%M")}
                for hour in range(24)]


class TelevisionNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_arrow_focus_scrolls_nested_home_content_into_view(self):
        root = QWidget()
        root.resize(360, 180)
        scroll = QScrollArea()
        QHBoxLayout(root).addWidget(scroll)
        body = QWidget()
        body.setFixedSize(290, 700)
        scroll.setWidget(body)
        first = QPushButton("First", body)
        first.setGeometry(20, 10, 160, 40)
        next_button = QPushButton("Next", body)
        next_button.setGeometry(20, 320, 160, 40)
        navigation = tv.NavKeys(root)
        navigation.watch(first)
        navigation.watch(next_button)
        root.show()
        QTest.qWait(20)
        first.setFocus()
        QTest.keyClick(first, Qt.Key.Key_Down)
        QTest.qWait(20)
        self.assertTrue(next_button.hasFocus())
        self.assertGreater(scroll.verticalScrollBar().value(), 0)
        center = next_button.mapTo(scroll.viewport(), next_button.rect().center())
        self.assertTrue(scroll.viewport().rect().contains(center))
        root.close()
        root.deleteLater()

    def test_epg_arrows_scroll_channels_and_programmes_together(self):
        player = _GuidePlayer()
        channels = [{"name": f"Channel {i:02d}", "category": "Test",
                     "type": "live", "url": f"fixture://{i}"} for i in range(40)]
        dialog = tv.GuideDialog(player, channels, lambda ch: None)
        dialog.resize(780, 530)
        dialog.show()
        QTest.qWait(80)
        channel_buttons = sorted(dialog.ch_content.findChildren(QPushButton),
                                 key=lambda w: w.y())
        channel_buttons[0].setFocus()
        for i in range(10):
            QTest.keyClick(channel_buttons[i], Qt.Key.Key_Down)
        QTest.qWait(30)
        self.assertTrue(channel_buttons[10].hasFocus())
        self.assertGreater(dialog.ch_scroll.verticalScrollBar().value(), 0)
        self.assertEqual(dialog.ch_scroll.verticalScrollBar().value(),
                         dialog.timeline.verticalScrollBar().value())
        QTest.keyClick(channel_buttons[10], Qt.Key.Key_Return)
        self.assertEqual(dialog.selected, channels[10])
        self.assertTrue(dialog.watch.isEnabled())
        self.assertTrue(dialog.record.isEnabled())
        dialog.close()
        dialog.deleteLater()
        player.deleteLater()

    def test_sidebar_arrows_enter_categories_and_grid_without_losing_selection(self):
        player = QWidget()
        player.resize(850, 300)
        layout = QHBoxLayout(player)
        nav = QPushButton("Live TV")
        nav.setCheckable(True)
        nav.setChecked(True)
        cats = QListWidget()
        cats.addItems(["ALL", "News"])
        grid = QListWidget()
        grid.addItems(["Channel one", "Channel two"])
        search = QLineEdit()
        player._tv_library_nav = {"tv": nav}
        player._tv_cat_list = cats
        player.lists = {"live": grid}
        player.searches = {"live": search}
        player.get_current_tid = lambda: "live"
        for control in (nav, cats, grid):layout.addWidget(control)
        navigation = tv.LibraryKeys(player)
        for control in (nav, cats, grid):control.installEventFilter(navigation)
        player.show()
        QTest.qWait(20)
        nav.setFocus()
        QTest.keyClick(nav, Qt.Key.Key_Right)
        self.assertTrue(cats.hasFocus())
        self.assertEqual(cats.currentRow(), 0)
        QTest.keyClick(cats, Qt.Key.Key_Right)
        self.assertTrue(grid.hasFocus())
        self.assertEqual(grid.currentRow(), 0)
        QTest.keyClick(grid, Qt.Key.Key_Left)
        self.assertTrue(cats.hasFocus())
        QTest.keyClick(cats, Qt.Key.Key_Left)
        self.assertTrue(nav.hasFocus())
        self.assertEqual(grid.currentRow(), 0)
        player.close()
        player.deleteLater()

    def test_local_grid_reserves_qt_scrollbar_gutter_without_losing_a_column(self):
        player = _GuidePlayer()
        view = QListWidget()
        view.resize(803, 800)
        view.setViewMode(QListWidget.ViewMode.IconMode)
        view.setFlow(QListWidget.Flow.LeftToRight)
        view.setWrapping(True)
        view.setResizeMode(QListWidget.ResizeMode.Adjust)
        view.setUniformItemSizes(True)
        view.setItemDelegate(tv.LocalCatalogDelegate(player, view, "movie"))
        view.addItems([f"Folder {i}" for i in range(12)])
        view.show()
        QTest.qWait(20)
        tv.size_local_catalog(view)
        QTest.qWait(30)
        self.assertEqual(view.visualItemRect(view.item(0)).top(),
                         view.visualItemRect(view.item(3)).top())
        self.assertGreater(view.visualItemRect(view.item(4)).top(),
                           view.visualItemRect(view.item(0)).top())
        view.close()
        view.deleteLater()
        player.deleteLater()


if __name__ == "__main__":
    unittest.main()
