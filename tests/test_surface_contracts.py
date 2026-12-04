"""Regression tests for the TV Glass surface system.

These tests use fixture data only. They never start VLC, open a network stream,
change system settings, or read the real application's user data.
"""
import ast
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "SmartIPTV.py"
UI = ROOT / "smart_tv_ui.py"
SURFACES = ROOT / "tv_surfaces.py"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

def parse(path):
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

def literal_mapping(tree, name):
    node = next(n for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == name for t in n.targets))
    return node.value

class SurfaceCoverageTests(unittest.TestCase):
    def test_source_compiles(self):
        for path in (MAIN, UI, SURFACES):
            compile(path.read_text(encoding="utf-8"), str(path), "exec")

    def test_every_dialog_has_profile(self):
        classes = {
            n.name
            for path in (MAIN, UI)
            for n in parse(path).body if isinstance(n, ast.ClassDef)
            and any(isinstance(b, ast.Name) and b.id == "QDialog" for b in n.bases)
        }
        profiles = {ast.literal_eval(k) for k in literal_mapping(parse(SURFACES), "PROFILES").keys}
        self.assertEqual(classes - profiles, set(), "New dialog lacks TV profile")
        self.assertEqual(profiles - classes, set(), "Stale dialog profile")
        self.assertGreaterEqual(len(classes), 35)

    def test_native_icon_keys_exist(self):
        ui_tree = parse(UI)
        keys = set(ast.literal_eval(k) for k in literal_mapping(ui_tree, "ICONS").keys)
        for node in ui_tree.body:
            call = node.value if isinstance(node, ast.Expr) else None
            if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                and isinstance(call.func.value, ast.Name) and call.func.value.id == "ICONS"
                and call.func.attr == "update" and call.args and isinstance(call.args[0], ast.Dict)):
                keys.update(ast.literal_eval(k) for k in call.args[0].keys)
        surface_tree = parse(SURFACES)
        keys.update(ast.literal_eval(k) for k in literal_mapping(surface_tree, "EXTRA_ICONS").keys)
        native = ast.literal_eval(literal_mapping(surface_tree, "NATIVE_ICONS"))
        profile_keys = {ast.literal_eval(v.args[4]) for v in literal_mapping(surface_tree, "PROFILES").values}
        self.assertEqual((set(native.values()) | profile_keys) - keys, set())
        self.assertGreaterEqual(len(keys), 100)

try:
    from PyQt6 import QtWidgets as W
    from PyQt6.QtCore import Qt, QSize
    from PyQt6.QtGui import QIcon, QFont, QColor
    from PyQt6.QtTest import QTest
    import smart_tv_ui as ui
    import tv_surfaces
    QT_AVAILABLE = True
except ImportError as exc:
    if os.environ.get("SMARTIPTV_REQUIRE_QT") == "1":
        raise
    QT_AVAILABLE = False

@unittest.skipUnless(QT_AVAILABLE, "PyQt6 is not installed")
class QtSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)
        ui.setup_application(cls.app)
        cls.skin = ui.LegacySkin(cls.app)
        cls.app.installEventFilter(cls.skin)
        cls.tmp = tempfile.TemporaryDirectory()
        ns = dict(vars(W))
        ns.update(Qt=Qt, QSize=QSize, QIcon=QIcon, QFont=QFont, QColor=QColor,
                  _tv_ui=ui, ACCENT="#82baff", STYLES=ui.SURFACE,
                  CONFIG_FILE=str(Path(cls.tmp.name)/"fixture.json"),
                  json=json, os=os, Path=Path)
        nodes = [n for n in parse(MAIN).body if isinstance(n, ast.ClassDef)
                 and n.name in {"SiteEditDialog", "ChannelEditDialog", "AccountManagerDialog"}]
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(MAIN), "exec"), ns)
        cls.classes = ns

    @classmethod
    def tearDownClass(cls):
        cls.app.removeEventFilter(cls.skin)
        cls.tmp.cleanup()

    def show(self, widget):
        widget.show()
        self.app.processEvents()
        QTest.qWait(30)
        self.app.processEvents()
        self.addCleanup(widget.close)
        self.assertTrue(widget.property("tvV3Ready"))
        self.assertFalse(widget.property("tvV3Failed"))
        self.assertTrue(widget.isVisible())
        self.assertFalse(widget.grab().isNull())

    def test_real_site_edit_preserves_fields_and_accept_action(self):
        d = self.classes["SiteEditDialog"](None, {"label":"Fixture", "url":"https://example.invalid"})
        inp_label, inp_url = d.inp_label, d.inp_url
        self.show(d)
        self.assertIs(d.inp_label, inp_label)
        self.assertIs(d.inp_url, inp_url)
        self.assertTrue(d._tv_v3_scroll.isWidgetType())
        d.inp_label.setText("Renamed")
        d.inp_url.setText("example.invalid")
        save = next(w for w in d.findChildren(W.QPushButton) if "save" in w.text().lower())
        save.click()
        self.assertEqual(d.result(), W.QDialog.DialogCode.Accepted)
        self.assertEqual(d.get_result()["label"], "Renamed")
        self.assertEqual(d.get_result()["url"], "https://example.invalid")

    def test_real_channel_edit_preserves_payload(self):
        fixture = {"name":"Fixture", "url":"https://example.invalid/stream", "logo":""}
        d = self.classes["ChannelEditDialog"](None, fixture)
        self.show(d)
        self.assertEqual(d.get_result(), fixture)
        d.inp_name.setText("Changed channel")
        self.assertEqual(d.get_result()["name"], "Changed channel")

    def test_real_account_master_detail_preserves_item_and_form(self):
        cfg={"accounts":[{"name":"Fixture", "url":"https://example.invalid", "type":"xtream",
                          "user":"sample", "pass":"placeholder"}], "active":0}
        d=self.classes["AccountManagerDialog"](None, cfg)
        original=d.al
        self.show(d)
        self.assertIs(d.al, original)
        self.assertEqual(d.al.count(), 1)
        self.assertEqual(d.al.item(0).data(Qt.ItemDataRole.UserRole),0)
        self.assertEqual(d.al.parentWidget().objectName(),"tvListRail")
        d.load_acc(d.al.item(0))
        self.assertEqual(d.inp_user.text(),"sample")
        self.assertEqual(d.inp_pass.echoMode(),W.QLineEdit.EchoMode.Password)
        d.rad_m3u.setChecked(True)
        self.app.processEvents()
        self.assertTrue(d.inp_user.isHidden())
        self.assertTrue(d.inp_pass.isHidden())
        d.rad_xtream.setChecked(True)
        self.app.processEvents()
        self.assertFalse(d.inp_user.isHidden())
        self.assertFalse(d.inp_pass.isHidden())

    def test_all_structural_profiles_on_fixture_controls(self):
        for cls_name, profile in tv_surfaces.PROFILES.items():
            if profile.mode == "existing":
                continue
            with self.subTest(dialog=cls_name):
                d = type(cls_name, (W.QDialog,), {})(None)
                lay=W.QVBoxLayout(d)
                title=W.QHBoxLayout()
                title.addWidget(W.QLabel("Fixture title"))
                close=ui.TVPushButton("✕")
                close.setFixedSize(28,28); close.clicked.connect(d.reject)
                title.addWidget(close);lay.addLayout(title)
                inp=W.QLineEdit("fixture");lay.addWidget(inp)
                buttons=W.QHBoxLayout();ok=ui.TVPushButton("✔ Save")
                cancel=ui.TVPushButton("Cancel")
                ok.clicked.connect(d.accept);cancel.clicked.connect(d.reject)
                buttons.addWidget(ok);buttons.addWidget(cancel);lay.addLayout(buttons)
                self.show(d)
                self.assertEqual(inp.text(),"fixture")
                self.assertIsNotNone(d._tv_v3_scroll)
                self.assertTrue(d._tv_v3_scroll.isAncestorOf(inp))
                self.assertFalse(d._tv_v3_scroll.isAncestorOf(ok))
                ok.click()
                self.assertEqual(d.result(),W.QDialog.DialogCode.Accepted)

    def test_native_icons_and_dynamic_button_state(self):
        for name in tv_surfaces.NATIVE_ICONS:
            pix=getattr(W.QStyle.StandardPixmap,name,None)
            if pix is not None:
                self.assertFalse(self.app.style().standardIcon(pix).isNull(),name)
        b=ui.TVPushButton("▶")
        b.setProperty("tvUseSemanticIcon",True)
        b.resize(80,40);b.show()
        self.addCleanup(b.close)
        self.app.processEvents()
        first=b.grab().toImage()
        b.setText("⏸")
        self.app.processEvents()
        second=b.grab().toImage()
        self.assertEqual(b.text(),"⏸")
        self.assertNotEqual(first,second)

if __name__ == "__main__":
    unittest.main()
