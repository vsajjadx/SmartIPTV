"""Mouse return from the actual VLC playback window to its originating TV tile."""
import subprocess
import sys
import time
import wave

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from ui_harness import cleanup_player, fixture_channels, load_application, make_player, qt_application, settle


def assert_native_pointer_target(button):
    """Use physical client coordinates, including on scaled Windows monitors."""
    import ctypes
    from ctypes import wintypes

    win = ctypes.WinDLL("user32", use_last_error=True)
    hwnd = int(button.winId())
    rect = wintypes.RECT()
    win.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    win.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    win.WindowFromPoint.argtypes = [wintypes.POINT]
    win.WindowFromPoint.restype = wintypes.HWND
    assert win.GetClientRect(hwnd, ctypes.byref(rect))
    point = wintypes.POINT(rect.right // 2, rect.bottom // 2)
    assert win.ClientToScreen(hwnd, ctypes.byref(point))
    assert win.WindowFromPoint(point) == hwnd, "Native video obscures the Back button"


@pytest.mark.parametrize("mode", ["fullscreen", "restored", "mini"])
def test_pointer_returns_to_same_channel_and_scroll_when_dock_is_hidden(mode, tmp_path):
    module = load_application()
    app = qt_application(module)
    desktop = sys.platform == "win32" and app.platformName() == "windows"
    player = make_player(module, native_playback=desktop)
    fs = player._fs_win
    try:
        player.config_data["settings"].update(ts_auto_record=False, app_language="fa")
        player.resize(1240, 720)
        player._navigate_from_home("tv")
        channels = fixture_channels(120)
        for channel in channels:
            channel["category"] = "Fixture"
        if desktop:
            clip = tmp_path / "channel.ts"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=320x180:rate=25", "-t", "30", "-c:v", "libx264",
                            "-preset", "ultrafast", "-f", "mpegts", str(clip)], check=True, timeout=25)
        else:
            clip = tmp_path / "channel.wav"
            with wave.open(str(clip), "wb") as out:
                out.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
                out.writeframes(b"\x00\x00" * 8000 * 30)
        channels[78]["url"] = str(clip)
        player.all_data["live"] = channels
        player.nav_state["live"].update(level="items", cat="Fixture")
        player.render_list("live")
        settle(200)
        view = player.lists["live"]
        item = next(view.item(i) for i in range(view.count())
                    if view.item(i).data(Qt.ItemDataRole.UserRole).get("item", {}).get("url") == str(clip))
        view.scrollToItem(item, view.ScrollHint.PositionAtCenter)
        settle(80)
        point = view.visualItemRect(item).center()
        assert view.viewport().rect().contains(point)
        scroll = view.verticalScrollBar().value()
        assert scroll > 0
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
        settle(650)
        assert fs.isVisible() and not player.isVisible(), player.status_lbl.text()
        assert player.current_playing_channel["url"] == str(clip)

        if mode == "restored":
            fs._toggle_max_restore()
            settle(450)
            assert not fs._is_effectively_fullscreen()

        fs._active_ctrl.hide()
        fs._wctrl.hide()
        button = fs._back_button
        assert button.isVisible() and button.height() >= 44
        assert button.accessibleName() == "بازگشت به کانال‌ها"
        assert button.testAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        assert fs.childAt(button.geometry().center()) is button
        if desktop:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                if player.media_player.has_vout() and player.media_player.get_time() > 200:
                    break
                settle(50)
            else:
                pytest.fail("The native renderer did not present the test video")
            assert_native_pointer_target(button)

        if mode == "mini":
            player.toggle_mini_player()
            settle(50)
            mini = player._mini_player
            assert mini.isVisible()
            button = mini._back_button

        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        settle(130)
        assert not fs.isVisible()
        assert player.current_playing_channel is None
        assert player.isVisible() and view.isVisible()
        assert player.nav_state["live"]["cat"] == "Fixture"
        assert view.currentItem() == item
        assert view.verticalScrollBar().value() == scroll
        assert view.hasFocus()
        if mode == "mini":
            assert not mini.isVisible()
        # A delayed OSD click callback cannot open a top-level menu over the catalog.
        fs._maybe_toggle_osd_single_click()
        assert not player.osd_menu.isVisible()
    finally:
        if fs.isVisible():
            fs.stop()
        pending_stop = fs._vlc_stop_event
        if pending_stop is not None:
            pending_stop.wait(2)
        cleanup_player(player)
