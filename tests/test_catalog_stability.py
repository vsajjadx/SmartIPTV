"""Exercise the production catalog renderer without starting playback or networks.

The legacy application has process-wide startup side effects, so these tests load
its actual catalog methods via AST and attach them to a small, real Qt window.
They cover overlapping asynchronous renders, not a second implementation of the
renderer. Run with ``python -m unittest discover -s tests``.
"""
import ast
import os
from pathlib import Path
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QEvent, QObject, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QListWidget, QListWidgetItem, QWidget

import smart_tv_ui as tv


class _NoNetworkImages:
    def request_image(self, *args, **kwargs):
        pass


def _production_renderer():
    path = Path(__file__).resolve().parents[1] / "SmartIPTV.py"
    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    player = next(n for n in tree.body
                  if isinstance(n, ast.ClassDef) and n.name == "ParazitPlayer")
    methods = {"render_list", "_render_list_body", "_size_list_items", "_finish_list_render"}
    body = [n for n in player.body if
            (isinstance(n, ast.FunctionDef) and n.name in methods) or
            (isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id.startswith("_GRID_")
                for t in n.targets))]
    cls = ast.ClassDef(name="CatalogRenderer", bases=[], keywords=[],
                       body=body, decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[]))
    namespace = dict(globals(), _tv_ui=tv, ALL_CAT="ALL", FAV_CAT="Favorites",
                     _CHANNEL_BLACKLIST=set(), global_image_cache=_NoNetworkImages(),
                     _get_channel_fallback_emoji=lambda ch: "tv",
                     _fuzzy_match=lambda text, name: text in name.lower(),
                     _force_repaint_top_levels=lambda: None)
    exec(compile(module, str(path), "exec"), namespace)
    return namespace["CatalogRenderer"]


class _PaintProbe(QObject):
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.painted_counts = []

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Paint:
            self.painted_counts.append(self.view.count())
        return False


class CatalogFixture(QWidget, _production_renderer()):
    def __init__(self, count=5000):
        super().__init__()
        self.resize(700, 500)
        self.config_data = {"settings": {"app_language": "en"}}
        self.favorites = []
        self._fav_strips = {}
        self.nav_state = {"live": {"level": "items", "cat": "ALL"}}
        self.all_data = {"live": [
            {"name": f"Channel {i:05d}", "type": "live", "category": "Test",
             "url": f"fixture://channel/{i}"} for i in range(count)
        ]}
        self.lw = QListWidget(self)
        self.lists = {"live": self.lw}
        self.lw.setViewMode(QListWidget.ViewMode.IconMode)
        self.lw.setFlow(QListWidget.Flow.LeftToRight)
        self.lw.setWrapping(True)
        self.lw.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.lw.setUniformItemSizes(True)
        self.lw.setItemDelegate(tv.CatalogDelegate(self, "live", self.lw))
        self.lw.setStyleSheet("QListWidget{background:#121d36;border:0;}")
        self.keys = tv.GridKeys(self)
        self.lw.installEventFilter(self.keys)
        QHBoxLayout(self).addWidget(self.lw)
        self.paint_probe = _PaintProbe(self.lw)
        self.lw.viewport().installEventFilter(self.paint_probe)
        self.model_changes = []
        self.resets = []
        self.lw.model().dataChanged.connect(lambda *a: self.model_changes.append(a))
        self.lw.model().modelReset.connect(lambda: self.resets.append(True))

        # Match the real player's resize hook, including its delayed callbacks.
        def resize(event):
            QListWidget.resizeEvent(self.lw, event)
            QTimer.singleShot(10, lambda: self._size_list_items("live"))
        self.lw.resizeEvent = resize

    def _refresh_fav_strip(self):
        pass


class CatalogStabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.player = CatalogFixture()
        self.player.show()
        QTest.qWait(25)

    def tearDown(self):
        # Invalidates queued batches before deleting the fixture's Qt objects.
        self.player.nav_state["live"]["level"] = "cats"
        QTest.qWait(35)
        self.player.close()
        self.player.deleteLater()
        self.app.processEvents()

    def wait_until(self, predicate, timeout=4):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(predicate(), "Qt catalog operation did not settle")

    def render_all(self):
        self.player.render_list("live")
        self.wait_until(lambda: self.player.lw.count() == 5000 and
                        self.player.lw.updatesEnabled())
        QTest.qWait(120)

    def test_cancelled_batch_cannot_expose_replacement_grid(self):
        p = self.player
        p.render_list("live")
        QTest.qWait(20)
        p.render_list("live")
        p.paint_probe.painted_counts.clear()
        QTest.qWait(60)  # The cancelled generation's next callback has run.
        self.assertLess(p.lw.count(), 5000)
        self.assertFalse(p.lw.updatesEnabled(),
                         "a stale batch enabled paints during the replacement render")
        self.wait_until(lambda: p.lw.count() == 5000 and p.lw.updatesEnabled())
        QTest.qWait(120)
        partial_paints = [n for n in p.paint_probe.painted_counts if 0 < n < 5000]
        self.assertEqual(partial_paints, [],
                         "partially appended grids must not flash on screen")
        self.assertLessEqual(len(p.paint_probe.painted_counts), 5)

    def test_new_category_cancels_old_rows_and_remains_interactive(self):
        p = self.player
        p.render_list("live")
        QTest.qWait(20)
        p.nav_state["live"]["level"] = "cats"
        p.render_list("live")
        QTest.qWait(100)
        self.assertTrue(p.lw.updatesEnabled())
        self.assertEqual(p.lw.count(), 2)  # ALL and Test.
        p.lw.setCurrentRow(1)
        clicks = []
        p.lw.itemClicked.connect(lambda item: clicks.append(item.text().strip()))
        QTest.keyClick(p.lw, Qt.Key.Key_Return)
        self.assertEqual(clicks, ["Test"])

    def test_unchanged_sizing_does_not_relayout_or_reset_selection(self):
        self.render_all()
        p = self.player
        p.lw.setCurrentRow(480)
        p.lw.scrollToItem(p.lw.currentItem())
        p.lw.setFocus()
        QTest.qWait(50)
        pos = p.lw.verticalScrollBar().value()
        p.paint_probe.painted_counts.clear()
        p.model_changes.clear()
        p.resets.clear()
        for _ in range(25):
            tv.size_catalog(p, "live")
            QTest.qWait(3)
        QTest.qWait(50)
        self.assertEqual(p.model_changes, [])
        self.assertEqual(p.resets, [])
        self.assertEqual(p.lw.currentRow(), 480)
        self.assertEqual(p.lw.verticalScrollBar().value(), pos)
        self.assertTrue(p.lw.hasFocus())
        self.assertLessEqual(len(p.paint_probe.painted_counts), 1,
                             "unchanged geometry must not repaint the whole catalog")

    def test_resize_does_not_emit_a_model_change_for_every_channel(self):
        self.render_all()
        p = self.player
        p.model_changes.clear()
        p.resize(950, 500)
        QTest.qWait(180)
        self.assertEqual(p.lw.count(), 5000)
        self.assertEqual(p.model_changes, [],
                         "uniform tile dimensions belong to the delegate, not 5,000 rows")

    def test_empty_search_releases_render_and_keeps_keyboard_focus(self):
        p = self.player
        p.lw.setFocus()
        p.render_list("live", "no such channel")
        QTest.qWait(30)
        self.assertEqual(p.lw.count(), 0)
        self.assertTrue(p.lw.updatesEnabled())
        self.assertTrue(p.lw.hasFocus())

    def test_failed_render_releases_paint_suppression(self):
        p = self.player
        with patch.object(tv, "catalog_fallback", side_effect=ValueError("fixture failure")):
            with self.assertRaisesRegex(ValueError, "fixture failure"):
                p.render_list("live")
        self.assertTrue(p.lw.updatesEnabled(), "failed loads must not freeze the catalog")
        p.render_list("live", "00000")
        QTest.qWait(30)
        self.assertEqual(p.lw.count(), 1)
        self.assertTrue(p.lw.updatesEnabled())


if __name__ == "__main__":
    unittest.main()
