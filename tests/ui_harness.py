"""Isolated UI fixtures using real application classes and Qt widgets.

No saved accounts, model downloads, GPU registry edits, background playback,
remote services or application-wide exception hooks are used by the fixtures.
Only startup side effects are removed; dialog and player implementations are
compiled unchanged from the working source.
"""
import ast
import atexit
import logging
import os
from pathlib import Path
import sys
import tempfile
import types

ROOT = Path(__file__).resolve().parents[1]
if os.name == "nt" and os.environ.get("PYTHON_VLC_LIB_PATH"):
    _vlc_dll_directory = os.add_dll_directory(str(Path(os.environ["PYTHON_VLC_LIB_PATH"]).parent))


def _cleanup_fixture(temp):
    # Windows refuses to delete a still-open log file. Close only handlers
    # belonging to this isolated fixture before TemporaryDirectory finalizes.
    root = Path(temp.name).resolve()
    loggers = [logging.getLogger(), *logging.Logger.manager.loggerDict.values()]
    for logger in loggers:
        if not isinstance(logger, logging.Logger):
            continue
        for handler in list(logger.handlers):
            if isinstance(handler, logging.FileHandler) and Path(handler.baseFilename).resolve().is_relative_to(root):
                logger.removeHandler(handler)
                handler.close()
    temp.cleanup()


def load_application():
    previous = sys.modules.get("smartiptv_ui_fixture")
    if previous is not None:
        return previous
    temp = tempfile.TemporaryDirectory(prefix="smartiptv-ui-")
    atexit.register(_cleanup_fixture, temp)
    os.environ["APPDATA"] = temp.name
    os.environ["LOCALAPPDATA"] = temp.name
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_OPENGL", "software")
    # This process runs only trusted about:blank fixtures; never remote pages.
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu"
    path = ROOT / "SmartIPTV.py"
    source = ast.parse(path.read_text(encoding="utf-8"))
    skipped = {"_force_rtx_gpu", "_setup_crash_reporter", "_setup_sblock_extension"}
    body = []
    for node in source.body:
        if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name) and node.value.func.id in skipped):
            continue
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "_AUDIO_PACKAGES_OK" for t in node.targets):
            node.value = ast.Constant(True)
        body.append(node)
    source.body = body
    module = types.ModuleType("smartiptv_ui_fixture")
    module.__file__ = str(path)
    module._fixture_temp = temp
    sys.modules[module.__name__] = module
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    exec(compile(ast.fix_missing_locations(source), str(path), "exec"), module.__dict__)
    module._prewarm_whisper_model = lambda: None
    module._prewarm_seamless_model = lambda: None
    module._win_taskbar_hide = lambda *a, **k: None
    module._win_taskbar_show = lambda *a, **k: None
    module.ParazitPlayer._setup_tray = lambda self: None
    module.RECORD_DIR = str(Path(temp.name) / "recordings")
    module.DOWNLOADS_DIR = str(Path(temp.name) / "downloads")
    return module


def qt_application(module):
    app = module.QApplication.instance() or module.QApplication(["SmartIPTV-fixture"])
    if not getattr(app, "_tv_fixture_setup", False):
        module._tv_ui.setup_application(app)
        app.setQuitOnLastWindowClosed(False)
        app._tv_fixture_setup = True
        app._tv_fixture_skin = module._tv_ui.LegacySkin(app)
        app.installEventFilter(app._tv_fixture_skin)
    module.global_image_cache = module.ImageCache()
    return app


def settle(milliseconds=40):
    from PyQt6.QtTest import QTest
    QTest.qWait(milliseconds)


def make_player(module, *, native_playback=False):
    app = module.QApplication.instance()
    if getattr(app, "_tv_fixture_skin", None) is not None:
        app.removeEventFilter(app._tv_fixture_skin)
    # UI fixtures need a real media-player object, without platform-specific
    # Windows video outputs or optional live555 plugins. Playback integration
    # tests use their own actual media pipelines separately.
    native_vlc = module.vlc
    class UIOnlyVLC:
        def __getattr__(self, name):
            return getattr(native_vlc, name)
        def Instance(self, *args, **kwargs):
            return native_vlc.Instance("--intf=dummy", "--vout=dummy", "--aout=dummy", "--quiet")
    if not native_playback:
        module.vlc = UIOnlyVLC()
    try:
        player = module.ParazitPlayer()
    finally:
        module.vlc = native_vlc
    player._release_startup_hide_lock()
    player._skip_fs_on_show = True
    player.showNormal()
    settle(80)
    return player


def fixture_channels(count=48, kind="live"):
    groups = ("News", "Cinema", "Documentaries", "Sports", "Culture", "Music")
    names = ("World News", "Cinema One", "Planet", "Arena", "Culture", "Studio")
    return [{"name": f"{names[i % 6]} {i + 1:02d}", "url": f"fixture://{kind}/{i}",
             "logo": "", "group": groups[i % 6], "category": groups[i % 6],
             "type": kind, "tvg_id": f"fixture-{i}"} for i in range(count)]


def cleanup_player(player):
    from PyQt6.QtCore import QTimer
    for timer in player.findChildren(QTimer):
        timer.stop()
    if hasattr(player, "_fs_win"):
        for timer in player._fs_win.findChildren(QTimer):
            timer.stop()
        player._fs_win.hide()
    player.ts_recorder.stop()
    player.media_player.stop()
    if hasattr(player,"_taskbar_policy"):player._taskbar_policy.close()
    import tv_browser
    tv_browser.dispose_player(player)
    player.hide()
