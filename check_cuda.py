"""
check_cuda.py — تشخیص مشکلات CUDA برای SmartIPTV
اجرا کنید: python check_cuda.py
"""

import sys, os

print("=" * 60)
print("  SmartIPTV — CUDA Diagnostic Tool")
print("=" * 60)
print()

# ── Python ────────────────────────────────────────────────────────
print(f"Python : {sys.version}")
print(f"Frozen : {getattr(sys, 'frozen', False)}")
if hasattr(sys, '_MEIPASS'):
    print(f"_MEIPASS: {sys._MEIPASS}")
print()

# ── PyTorch / CUDA ────────────────────────────────────────────────
print("[1] PyTorch & CUDA")
try:
    import torch
    print(f"  torch          : {torch.__version__}")
    print(f"  cuda.is_available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"  GPU name       : {torch.cuda.get_device_name(0)}")
        print(f"  VRAM           : {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
    else:
        print("  ⚠️  CUDA در دسترس نیست — بررسی DLL‌ها در ادامه")
except ImportError:
    print("  ⚠️  torch نصب نیست")
print()

# ── DLL‌های nvidia-* ──────────────────────────────────────────────
print("[2] DLL‌های CUDA (nvidia-* packages)")
_dll_targets = {
    'cublas64_12.dll', 'cublaslt64_12.dll',
    'cudnn64_9.dll', 'cudnn_ops64_9.dll',
    'cudart64_12.dll',
}
_found_dlls = {}

import importlib.util
for pkg in ['nvidia.cublas', 'nvidia.cudnn', 'nvidia.cuda_runtime', 'nvidia.cuda_nvrtc']:
    try:
        spec = importlib.util.find_spec(pkg)
        if not spec or not spec.submodule_search_locations:
            print(f"  ✗ {pkg} — نصب نیست (pip install {pkg.replace('.', '-')}-cu12)")
            continue
        pkg_dir = list(spec.submodule_search_locations)[0]
        bin_dir = os.path.join(pkg_dir, 'bin')
        if os.path.isdir(bin_dir):
            dlls = [f for f in os.listdir(bin_dir) if f.lower().endswith('.dll')]
            for dll in dlls:
                _found_dlls[dll.lower()] = os.path.join(bin_dir, dll)
            print(f"  ✓ {pkg}")
            for dll in sorted(dlls):
                marker = "★" if dll.lower() in _dll_targets else " "
                print(f"    {marker} {dll}")
        else:
            print(f"  ⚠️  {pkg} نصب است ولی پوشه bin یافت نشد: {pkg_dir}")
    except Exception as e:
        print(f"  ✗ {pkg}: {e}")
print()

# ── DLL‌های ضروری ─────────────────────────────────────────────────
print("[3] بررسی DLL‌های ضروری")
missing = []
for dll in sorted(_dll_targets):
    if dll in _found_dlls:
        print(f"  ✓ {dll}")
    else:
        print(f"  ✗ {dll}  ← MISSING")
        missing.append(dll)
print()

# ── ctranslate2 ───────────────────────────────────────────────────
print("[4] ctranslate2")
try:
    import ctranslate2
    print(f"  ✓ ctranslate2 {ctranslate2.__version__}")
    ct2_dir = os.path.dirname(ctranslate2.__file__)
    dlls = [f for f in os.listdir(ct2_dir) if f.lower().endswith('.dll')]
    print(f"  محل: {ct2_dir}")
    for dll in sorted(dlls):
        print(f"    {dll}")
except ImportError as e:
    print(f"  ✗ {e}")
print()

# ── faster-whisper ────────────────────────────────────────────────
print("[5] faster-whisper")
try:
    import faster_whisper
    print(f"  ✓ faster_whisper {faster_whisper.__version__}")
except ImportError as e:
    print(f"  ✗ {e}")
print()

# ── os.add_dll_directory تست ─────────────────────────────────────
print("[6] اضافه‌کردن DLL directories به Windows loader")
if sys.platform == 'win32' and hasattr(os, 'add_dll_directory'):
    added = []
    for dll_path in _found_dlls.values():
        d = os.path.dirname(dll_path)
        if d not in added:
            try:
                os.add_dll_directory(d)
                added.append(d)
                print(f"  ✓ add_dll_directory: {d}")
            except Exception as e:
                print(f"  ✗ {d}: {e}")
else:
    print("  (فقط ویندوز)")
print()

# ── بارگذاری تست Whisper ──────────────────────────────────────────
print("[7] تست بارگذاری Whisper tiny روی CUDA")
try:
    from faster_whisper import WhisperModel
    import time
    t0 = time.time()
    print("  در حال بارگذاری whisper tiny روی cuda...")
    m = WhisperModel("tiny", device="cuda", compute_type="int8_float16")
    elapsed = time.time() - t0
    print(f"  ✅ بارگذاری موفق ({elapsed:.1f} ثانیه)")
    del m
except Exception as e:
    print(f"  ✗ بارگذاری ناموفق: {e}")
print()

# ── VLC runtime (libvlc.dll / libvlccore.dll / plugins) ────────────
# SmartIPTV.py's own frozen-bootstrap looks for these three items right next
# to the EXE (or next to this script when run as .py). Missing them is the
# #1 reason video playback works when run as .py but is silent/broken in the
# built .exe — mirrors the exact check SmartIPTV.py does at startup.
print("[8] VLC runtime (libvlc.dll / libvlccore.dll / plugins)")
_here = getattr(sys, '_MEIPASS', None) or os.path.dirname(os.path.abspath(__file__))
_vlc_dll = os.path.join(_here, 'libvlc.dll')
_vlc_core = os.path.join(_here, 'libvlccore.dll')
_vlc_plugins = os.path.join(_here, 'plugins')
_vlc_missing = []
for _label, _path, _is_dir in (
    ("libvlc.dll", _vlc_dll, False),
    ("libvlccore.dll", _vlc_core, False),
    ("plugins\\", _vlc_plugins, True),
):
    _ok = os.path.isdir(_path) if _is_dir else os.path.isfile(_path)
    print(f"  {'✓' if _ok else '✗'} {_label}  ← {_path}" + ("" if _ok else "  MISSING"))
    if not _ok:
        _vlc_missing.append(_label)
try:
    import vlc as _vlc_mod
    print(f"  ✓ python-vlc importable")
except ImportError as e:
    print(f"  ✗ python-vlc not installed: {e}")
print()

# ── SBlock ad-block extension (optional) ────────────────────────────
print("[9] SBlock ad-block assets (اختیاری)")
_sblock_ext = os.path.join(_here, 'sblock_ext')
_sblock_domains = os.path.join(_here, 'sblock_domains.txt')
print(f"  {'✓' if os.path.isdir(_sblock_ext) else '⚠'} sblock_ext\\  ← {_sblock_ext}" +
      ("" if os.path.isdir(_sblock_ext) else "  (not found — ad-block skipped, non-fatal)"))
print(f"  {'✓' if os.path.isfile(_sblock_domains) else '⚠'} sblock_domains.txt  ← {_sblock_domains}" +
      ("" if os.path.isfile(_sblock_domains) else "  (not found — ad-block skipped, non-fatal)"))
print()

# ── نتیجه ─────────────────────────────────────────────────────────
print("=" * 60)
if _vlc_missing:
    print("❌ فایل‌های VLC یافت نشدند:")
    for f in _vlc_missing:
        print(f"   - {f}")
    print("   راه‌حل: build.bat را اجرا کنید (VLC را از سیستم پیدا و کپی می‌کند)")
    print("   یا libvlc.dll / libvlccore.dll / plugins\\ را دستی کنار EXE بگذارید.")
    print()
if missing:
    print("❌ DLL‌های ضروری یافت نشد:")
    for dll in missing:
        print(f"   - {dll}")
    print()
    print("راه‌حل:")
    if 'cublas64_12.dll' in missing or 'cublaslt64_12.dll' in missing:
        print("  pip install nvidia-cublas-cu12")
    if 'cudnn64_9.dll' in missing or 'cudnn_ops64_9.dll' in missing:
        print("  pip install nvidia-cudnn-cu12")
    if 'cudart64_12.dll' in missing:
        print("  pip install nvidia-cuda-runtime-cu12")
else:
    print("✅ همه DLL‌های ضروری پیدا شدند")
    print("   اگه هنوز مشکل دارید، EXE رو با SmartIPTV_cuda.spec rebuild کنید")
print("=" * 60)
