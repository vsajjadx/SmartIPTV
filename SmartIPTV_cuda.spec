# -*- mode: python ; coding: utf-8 -*-
#
# SmartIPTV — PyInstaller spec with proper CUDA/cuDNN DLL bundling
#
# HOW TO BUILD:
#   1. pip install nvidia-cublas-cu12 nvidia-cudnn-cu12 nvidia-cuda-runtime-cu12
#   2. Run build.bat (it stages the VLC runtime files this spec needs into
#      vlc_runtime\ automatically) — or run: pyinstaller SmartIPTV_cuda.spec
#
# ─────────────────────────────────────────────────────────────────────────────

import os, sys
from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)

# SPECPATH is injected by PyInstaller at spec-exec time = folder containing
# this .spec file. Used to find vlc_runtime/, sblock_ext/, sblock_domains.txt,
# which all have to sit next to the .spec/.py for this to work.
_HERE = SPECPATH

# ── جمع‌آوری DLL‌های CUDA از پکیج‌های nvidia-* ─────────────────────────────
# این مهم‌ترین بخش است — بدون این، DLL‌ها داخل EXE نیستند

_cuda_binaries = []

# nvidia-cublas-cu12
try:
    _cuda_binaries += collect_dynamic_libs('nvidia.cublas')
    print("[spec] ✅ collected nvidia.cublas DLLs")
except Exception as e:
    print(f"[spec] ⚠️ nvidia.cublas not found: {e}")

# nvidia-cudnn-cu12
try:
    _cuda_binaries += collect_dynamic_libs('nvidia.cudnn')
    print("[spec] ✅ collected nvidia.cudnn DLLs")
except Exception as e:
    print(f"[spec] ⚠️ nvidia.cudnn not found: {e}")

# nvidia-cuda-runtime-cu12
try:
    _cuda_binaries += collect_dynamic_libs('nvidia.cuda_runtime')
    print("[spec] ✅ collected nvidia.cuda_runtime DLLs")
except Exception as e:
    print(f"[spec] ⚠️ nvidia.cuda_runtime not found: {e}")

# nvidia-cuda-nvrtc-cu12
try:
    _cuda_binaries += collect_dynamic_libs('nvidia.cuda_nvrtc')
    print("[spec] ✅ collected nvidia.cuda_nvrtc DLLs")
except Exception as e:
    print(f"[spec] ⚠️ nvidia.cuda_nvrtc not found: {e}")

# ctranslate2 — موتور inference که faster-whisper ازش استفاده می‌کنه
try:
    _cuda_binaries += collect_dynamic_libs('ctranslate2')
    print("[spec] ✅ collected ctranslate2 DLLs")
except Exception as e:
    print(f"[spec] ⚠️ ctranslate2 binaries: {e}")

# torch — SmartIPTV.py imports torch directly (torch.cuda.is_available(),
# cudnn.benchmark, set_device(0)...) so its CUDA/cuDNN DLLs need bundling too.
try:
    _cuda_binaries += collect_dynamic_libs('torch')
    print("[spec] ✅ collected torch DLLs")
except Exception as e:
    print(f"[spec] ⚠️ torch binaries: {e}")

# ── VLC runtime (libvlc.dll / libvlccore.dll / plugins) ────────────────────
# SmartIPTV.py's frozen-bootstrap (see _vlc_dll/_vlc_core/_vlc_plugins in the
# .py) looks for these three things sitting right next to the EXE. They are
# NOT Python packages — python-vlc is just ctypes bindings, it ships no DLLs
# of its own — so they must be staged locally before building. build.bat does
# this automatically into .\vlc_runtime\ by copying from a system VLC install;
# you can also do it by hand.
_vlc_stage = os.path.join(_HERE, 'vlc_runtime')
_vlc_binaries = []
_vlc_datas = []

_vlc_dll = os.path.join(_vlc_stage, 'libvlc.dll')
if os.path.isfile(_vlc_dll):
    _vlc_binaries.append((_vlc_dll, '.'))
    print("[spec] ✅ libvlc.dll staged from vlc_runtime\\")
else:
    print("[spec] ❌ vlc_runtime\\libvlc.dll NOT FOUND — run build.bat "
          "(or copy it manually) before building, or video playback will "
          "be broken in the EXE")

_vlc_core = os.path.join(_vlc_stage, 'libvlccore.dll')
if os.path.isfile(_vlc_core):
    _vlc_binaries.append((_vlc_core, '.'))
    print("[spec] ✅ libvlccore.dll staged from vlc_runtime\\")
else:
    print("[spec] ❌ vlc_runtime\\libvlccore.dll NOT FOUND")

_vlc_plugins = os.path.join(_vlc_stage, 'plugins')
if os.path.isdir(_vlc_plugins):
    _vlc_datas.append((_vlc_plugins, 'plugins'))
    print("[spec] ✅ VLC plugins\\ staged from vlc_runtime\\")
else:
    print("[spec] ❌ vlc_runtime\\plugins\\ NOT FOUND")

# ── SBlock extension (optional ad-block feature) ───────────────────────────
# _setup_sblock_extension() / _load_sblock_domains() in SmartIPTV.py look for
# these next to the EXE. Both are optional — the app just silently skips
# ad-blocking if they're missing — so we only bundle them if present.
_sblock_datas = []

_sblock_ext_dir = os.path.join(_HERE, 'sblock_ext')
if os.path.isdir(_sblock_ext_dir):
    _sblock_datas.append((_sblock_ext_dir, 'sblock_ext'))
    print("[spec] ✅ sblock_ext\\ found — ad-block extension will be bundled")
else:
    print("[spec] ⚠️ sblock_ext\\ not found — ad-block extension skipped (optional)")

_sblock_domains_file = os.path.join(_HERE, 'sblock_domains.txt')
if os.path.isfile(_sblock_domains_file):
    _sblock_datas.append((_sblock_domains_file, '.'))
    print("[spec] ✅ sblock_domains.txt found — will be bundled")
else:
    print("[spec] ⚠️ sblock_domains.txt not found — ad-block domain list skipped (optional)")

# ── فایل‌های داده‌ای ────────────────────────────────────────────────────────
_datas = [(os.path.join(_HERE, 'tv_assets'), 'tv_assets')]

try:
    _datas += collect_data_files('faster_whisper')
    print("[spec] ✅ collected faster_whisper data")
except Exception as e:
    print(f"[spec] ⚠️ faster_whisper data: {e}")

try:
    _datas += collect_data_files('ctranslate2')
    print("[spec] ✅ collected ctranslate2 data")
except Exception as e:
    print(f"[spec] ⚠️ ctranslate2 data: {e}")

try:
    _datas += collect_data_files('transformers')
    print("[spec] ✅ collected transformers data")
except Exception as e:
    print(f"[spec] ⚠️ transformers data: {e}")

try:
    _datas += collect_data_files('tokenizers')
    print("[spec] ✅ collected tokenizers data")
except Exception as e:
    print(f"[spec] ⚠️ tokenizers data: {e}")

try:
    _datas += collect_data_files('huggingface_hub')
    print("[spec] ✅ collected huggingface_hub data")
except Exception as e:
    print(f"[spec] ⚠️ huggingface_hub data: {e}")

_datas += _vlc_datas + _sblock_datas

# ── Hidden imports ───────────────────────────────────────────────────────────
_hiddenimports = [
    # ── HTTP / networking (SmartIPTV.py: import requests, urllib3) ──────────
    'requests',
    'requests.adapters',
    'requests.auth',
    'requests.cookies',
    'requests.exceptions',
    'requests.models',
    'requests.sessions',
    'requests.structures',
    'requests.utils',
    'urllib3',
    'urllib3.connection',
    'urllib3.connectionpool',
    'urllib3.contrib',
    'urllib3.contrib.socks',
    'urllib3.exceptions',
    'urllib3.poolmanager',
    'urllib3.response',
    'urllib3.util',
    'urllib3.util.retry',
    'urllib3.util.ssl_',
    'urllib3.util.timeout',
    'certifi',
    'charset_normalizer',
    'idna',
    # ── faster-whisper / ctranslate2 ─────────────────────────────────────────
    'faster_whisper',
    'faster_whisper.transcribe',
    'faster_whisper.audio',
    'faster_whisper.feature_extractor',
    'faster_whisper.tokenizer',
    'faster_whisper.vad',
    'ctranslate2',
    # ── NLLB translation ─────────────────────────────────────────────────────
    'transformers',
    'transformers.models.m2m_100',
    'transformers.models.nllb',
    'tokenizers',
    'sentencepiece',
    'huggingface_hub',
    'huggingface_hub.file_download',
    # ── audio ────────────────────────────────────────────────────────────────
    'soundcard',
    'sounddevice',
    '_sounddevice_data',
    # ── numeric ──────────────────────────────────────────────────────────────
    'numpy',
    'numpy.core._multiarray_umath',
    # ── GPU ──────────────────────────────────────────────────────────────────
    'torch',
    # ── video playback ───────────────────────────────────────────────────────
    'vlc',
    # ── Qt ───────────────────────────────────────────────────────────────────
    'PyQt6.QtWebEngineWidgets',
    'PyQt6.QtWebEngineCore',
    'PyQt6.QtNetwork',
    # ── stdlib ───────────────────────────────────────────────────────────────
    'asyncio',
    'logging',
    'fnmatch',
    'socket',
    'hashlib',
    'platform',
    'subprocess',
    'tempfile',
    'threading',
    'traceback',
    'concurrent.futures',
    'concurrent.futures.thread',
    'queue',
    'collections',
    'collections.deque',
    'typing',
    'http.server',
    'socketserver',
    'urllib.parse',
]

# submodules
try:
    _hiddenimports += collect_submodules('requests')
    print("[spec] ✅ collected requests submodules")
except Exception:
    pass
try:
    _hiddenimports += collect_submodules('urllib3')
    print("[spec] ✅ collected urllib3 submodules")
except Exception:
    pass
try:
    _hiddenimports += collect_submodules('ctranslate2')
except Exception:
    pass
try:
    _hiddenimports += collect_submodules('faster_whisper')
except Exception:
    pass

# ── Analysis ─────────────────────────────────────────────────────────────────
a = Analysis(
    ['SmartIPTV.py'],
    pathex=[],
    binaries=_cuda_binaries + _vlc_binaries,
    datas=_datas,
    hiddenimports=_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib', 'PIL', 'IPython', 'notebook',
        'scipy', 'sklearn', 'pandas',
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

# ── آیکون (اختیاری) ─────────────────────────────────────────────────────────
# اگر icon.ico کنار spec نباشد، بدون آیکون build می‌شود.
_icon_path = os.path.join(_HERE, 'icon.ico')
_icon = _icon_path if os.path.isfile(_icon_path) else None
if _icon:
    print(f"[spec] ✅ icon.ico found: {_icon}")
else:
    print("[spec] ⚠️ icon.ico not found — building without custom icon")

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SmartIPTV',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX رو خاموش نگه‌دارید — با DLL‌های CUDA مشکل ایجاد می‌کنه
    console=False,      # پنجره console نشون نده
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=_icon,         # None = آیکون پیش‌فرض PyInstaller
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='SmartIPTV',
)
