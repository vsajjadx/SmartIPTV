"""Shared, headless Qt environment for regression tests."""
import os
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_OPENGL", "software")
if os.name == "nt" and os.environ.get("PYTHON_VLC_LIB_PATH"):
    _vlc_dll_directory = os.add_dll_directory(str(Path(os.environ["PYTHON_VLC_LIB_PATH"]).parent))

try:
    from PyQt6.QtCore import QCoreApplication, Qt
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
except ImportError:
    pass


def pytest_sessionstart(session):
    # Chromium's CommandLine requires argv[0]; a QApplication([]) from an
    # earlier Qt fixture aborts the process on the first WebEngine navigation.
    global _session_app
    try:
        from PyQt6.QtWebEngineWidgets import QWebEngineView
    except ImportError:
        pass
    from PyQt6.QtWidgets import QApplication
    _session_app = QApplication.instance() or QApplication(["SmartIPTV-tests"])
    _session_app.setQuitOnLastWindowClosed(False)


def pytest_sessionfinish(session, exitstatus):
    """Destroy fixture windows and their app style while Python's SIP wrappers are live."""
    import gc
    import sys
    if "PyQt6.QtWidgets" not in sys.modules:
        return
    from PyQt6 import sip
    from PyQt6.QtCore import QEvent
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        return
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    gc.collect()
    for window in app.topLevelWidgets():
        if window.parent() is None:
            window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    sip.delete(app)
