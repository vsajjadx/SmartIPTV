"""Behavioral coverage for real auxiliary dialogs, not look-alike fixtures."""
import ast
from pathlib import Path
import sys
import pytest
from PyQt6 import sip
from PyQt6.QtCore import QCoreApplication, QEvent, QRect, Qt
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QFontInfo
from PyQt6.QtWidgets import QDialog, QPushButton, QLabel, QWidget, QStyle, QStyleOptionButton
from ui_harness import load_application, qt_application, settle


@pytest.fixture(scope="module")
def ui():
    module = load_application()
    app = qt_application(module)
    errors = []
    old_hook = sys.excepthook
    sys.excepthook = lambda *exc: errors.append(exc)
    yield module, app
    sys.excepthook = old_hook
    assert not errors, [str(e[1]) for e in errors]


def show_dialog(ui, name):
    module, app = ui
    dialog = getattr(module, name)()
    dialog.show()
    settle(80)
    assert dialog.property("tvV3Ready") is True
    assert not dialog.property("tvV3Failed")
    return dialog


def test_all_application_dialogs_have_an_explicit_surface_profile():
    from tv_surfaces import PROFILES
    tree = ast.parse((Path(__file__).parents[1] / "SmartIPTV.py").read_text(encoding="utf-8"))
    dialogs = {n.name for n in tree.body if isinstance(n, ast.ClassDef)
               and any(isinstance(base, ast.Name) and base.id == "QDialog" for base in n.bases)}
    assert dialogs <= set(PROFILES), f"Unreviewed dialog surfaces: {dialogs - set(PROFILES)}"


def test_dialog_content_has_an_opaque_readable_background(ui):
    dialog = show_dialog(ui, "AccountManagerDialog")
    try:
        img = dialog.grab().toImage()
        # A true TV surface must remain readable over a video or desktop.
        assert img.pixelColor(dialog.width() // 2, dialog.height() - 15).alpha() == 255
    finally:
        dialog.hide()


@pytest.mark.parametrize("name",["AccountManagerDialog","SiteEditDialog"])
def test_new_header_and_description_remain_visible_after_rehosting(ui,name):
    from tv_surfaces import PROFILES
    dialog = show_dialog(ui,name)
    try:
        labels = dialog._tv_v3_header.findChildren(QLabel)
        descriptions = [label for label in labels if label.text() == PROFILES[name].desc]
        assert descriptions and descriptions[0].isVisible()
    finally:
        dialog.hide()


def test_destroying_master_list_does_not_call_deleted_widgets(ui):
    dialog = show_dialog(ui, "AccountManagerDialog")
    errors = []
    old_hook = sys.excepthook
    sys.excepthook = lambda *exc: errors.append(exc)
    try:
        # Model reset/removal signals may be delivered during C++ destruction.
        dialog.al.addItem("Fixture account")
        sip.delete(dialog)
        settle()
        assert errors == [], [str(e[1]) for e in errors]
    finally:
        sys.excepthook = old_hook


def test_account_type_switch_keeps_captions_and_password_state(ui):
    dialog = show_dialog(ui, "AccountManagerDialog")
    try:
        dialog.inp_name.setText("Fixture account")
        dialog.inp_pass.setText("fixture password")
        password_mode = dialog.inp_pass.echoMode()
        dialog.rad_m3u.setChecked(True)
        settle()
        assert dialog.inp_user.isHidden() and dialog.inp_pass.isHidden()
        assert not dialog.btn_browse.isHidden()
        dialog.rad_xtream.setChecked(True)
        settle()
        assert not dialog.inp_user.isHidden() and not dialog.inp_pass.isHidden()
        assert dialog.inp_name.text() == "Fixture account"
        assert dialog.inp_pass.text() == "fixture password"
        assert dialog.inp_pass.echoMode() == password_mode
    finally:
        dialog.hide()


def test_transport_owned_controls_keep_their_visual_state(ui):
    module, app = ui
    root = QDialog()
    root.setProperty("tvTransportManaged", True)
    button = QPushButton("Record", root)
    expected = "QPushButton{background:#a72341;color:white;}"
    button.setStyleSheet(expected)
    root.show()
    settle()
    try:
        assert button.styleSheet() == expected
    finally:
        root.hide()


def test_color_swatch_preserves_selected_color(ui):
    import tv_surfaces
    module, _ = ui
    button = module._tv_ui.TVPushButton()
    button.setObjectName("subtitle_color_swatch")
    button.setStyleSheet("background:#d3427a;")
    expected = button.styleSheet()
    tv_surfaces._polish_button(vars(module._tv_ui), button)
    assert button.styleSheet() == expected


def test_proxy_shell_uses_the_same_dark_surface(ui):
    dialog = show_dialog(ui,"ProxySettingsDialog")
    try:
        panel = dialog.findChild(QWidget,"proxy_bg")
        image = panel.grab().toImage()
        color = image.pixelColor(5, min(100,image.height()-5))
        assert max(color.red(),color.green(),color.blue()) < 128
    finally:
        dialog.hide()


def test_backup_rows_have_readable_dark_background(ui):
    module,app = ui
    panel=module.CloudBackupPanel();panel.resize(650,570);panel.show();settle(80)
    try:
        checkbox=next(iter(panel._checkboxes.values()))
        image=checkbox.parentWidget().grab().toImage()
        color=image.pixelColor(5,5)
        assert max(color.red(),color.green(),color.blue()) < 128
    finally:
        panel.hide()


def test_checked_controls_show_a_mark_even_under_legacy_parent_styles(ui):
    module, app = ui
    from ui_harness import make_player, cleanup_player
    player = make_player(module)
    dialog = module.SettingsDialog(player, player.config_data)
    dialog.show(); settle(80)
    try:
        check = dialog.chk_hw
        check.setChecked(True); settle()
        option = QStyleOptionButton(); check.initStyleOption(option)
        region = check.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, check)
        image = check.grab().toImage()
        pixels = [image.pixelColor(x,y) for y in range(region.top()+3,region.bottom()-2)
                  for x in range(region.left()+3,region.right()-2)]
        # A visible white tick must distinguish a checked option from its fill.
        assert sum(c.red()>220 and c.green()>220 and c.blue()>220 for c in pixels) >= 5
    finally:
        dialog.hide(); cleanup_player(player)


def test_compact_settings_warning_and_media_tools_fit_their_controls(ui):
    from ui_harness import make_player, cleanup_player
    module, app = ui
    player = make_player(module)
    families = ("Google Sans", "Segoe UI", "Tahoma", "Arial", "Roboto")
    substitutions = {name: QFont.substitutes(name) for name in families}
    # DejaVu Sans is the Linux runner's wider fallback. Exercise it locally
    # when available as well as the platform's normal Windows/Linux fonts.
    variants = [False, True] if "DejaVu Sans" in QFontDatabase.families() else [False]
    dialog = None
    try:
        for fallback in variants:
            if fallback:
                for name in families:
                    QFont.removeSubstitutions(name)
                    QFont.insertSubstitution(name, "DejaVu Sans")
            dialog = module.FullSettingsWindow(player, player)
            dialog.show(); dialog.resize(800, 770); settle(100)
            page = dialog.stack.widget(0)
            warning = next(label for label in page.findChildren(QLabel)
                           if "High-Performance is only safe" in label.text())
            assert warning.isVisible() and not warning.visibleRegion().isEmpty()
            key, text = module._tv_ui.icon_for_text(warning.text())
            metrics = warning.fontMetrics()
            width = warning.contentsRect().width() - (min(28, max(13, metrics.height())) + 7 if key else 0)
            needed = metrics.boundingRect(QRect(0, 0, width, 1000), int(Qt.TextFlag.TextWordWrap), text).height()
            assert warning.height() >= needed, "wrapped warning is vertically clipped"
            status = dialog._lbl_ff
            key, text = module._tv_ui.icon_for_text(status.text())
            metrics = status.fontMetrics()
            needed = metrics.horizontalAdvance(text) + min(28, max(13, metrics.height())) + 7
            assert status.width() >= needed, "FFmpeg state is clipped by its vector symbol"
            button = dialog._btn_ff
            option = QStyleOptionButton(); button.initStyleOption(option)
            contents = button.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, button)
            key, text = module._tv_ui.icon_for_text(button.text())
            text = text.replace("&&", "&")
            icon_width = button.iconSize().width() if key or not button.icon().isNull() else 0
            assert contents.width() >= button.fontMetrics().horizontalAdvance(text) + icon_width + 4
            assert page.horizontalScrollBar().maximum() == 0
            caption = next(label for label in page.findChildren(QLabel)
                           if "Video Render Engine" in label.text())
            if fallback and QFontInfo(dialog._vo_combo.font()).family() == "DejaVu Sans":
                assert dialog._vo_combo.geometry().top() > caption.geometry().bottom()
            # The same control returns to a horizontal row on a larger screen.
            dialog.setMaximumWidth(1200); dialog.resize(1200, 770); settle(60)
            assert (caption.geometry().top() < dialog._vo_combo.geometry().bottom()
                    and caption.geometry().bottom() > dialog._vo_combo.geometry().top())
            assert page.horizontalScrollBar().maximum() == 0
            dialog.hide()
    finally:
        if dialog is not None:dialog.hide()
        for name, previous in substitutions.items():
            QFont.removeSubstitutions(name)
            QFont.insertSubstitutions(name, previous)
        cleanup_player(player)
