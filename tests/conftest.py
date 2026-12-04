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
