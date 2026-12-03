# Local Windows build

The supplied PyInstaller spec is an onedir build. Keep SmartIPTV.exe
and its _internal folder together. Do not copy just the intermediate
EXE from build/SmartIPTV_cuda.

1. Install 64-bit Python and VLC. Create a fresh virtual environment.
2. Install requirements.txt and optional AI packages compatible with your
   selected Python version and GPU. CUDA packages used in the original
   build include nvidia-cublas-cu12, nvidia-cudnn-cu12 and
   nvidia-cuda-runtime-cu12. Use official packages; not all AI backends were
   present on the inspected development host.
3. Stage libvlc.dll, libvlccore.dll and the VLC plugins directory under
   vlc_runtime/ using your installed 64-bit VLC. This folder is ignored.
4. Install PyInstaller in the same environment, then build:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller SmartIPTV_cuda.spec --clean --noconfirm
```

The expected result is dist/SmartIPTV/SmartIPTV.exe with its runtime.
The existing build.bat is the original interactive CUDA-oriented build
helper. A complete new Windows bundle has not yet been built or tested
from this initial source release.

## Source checks

```powershell
python -m py_compile SmartIPTV.py check_cuda.py
python -m unittest discover -s tests -v
```

The tests inspect/extract the relevant source functions without importing
the full application (which has startup behavior involving Windows system
settings and optional dependency installation).
