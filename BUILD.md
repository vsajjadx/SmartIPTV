# Build and validate SmartIPTV 1.3.0

## Windows application runtime

Use 64-bit Python and a matching 64-bit VLC installation. The existing pinned
`requirements.txt` describes the inspected Python 3.14 Windows runtime;
`requirements-ai.txt` contains the optional speech/translation stack. Keep the
application and optional AI environments compatible with your Python/CUDA
versions.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe SmartIPTV.py
```

The application starts in the Windows notification area. Open its tray icon to
show the main window. The Python `python-vlc` package supplies bindings, not the
native VLC runtime.

FFmpeg is needed for live buffering and media processing. The existing
application helper checks its bundled/installed location and PATH. The
PyInstaller spec does not automatically download FFmpeg or AI model weights.
See [timeshift requirements and limits](docs/TIMESHIFT.md).

## Package with PyInstaller

The supplied `SmartIPTV_cuda.spec` is an **onedir** build. Keep the whole
`dist/SmartIPTV` directory together, including `SmartIPTV.exe` and `_internal`.
The intermediate executable in `build/SmartIPTV_cuda` is not a distributable
standalone application.

1. Prepare the Windows application environment above. Install optional AI
   packages only when required. The existing CUDA-oriented build can collect
   `nvidia-cublas-cu12`, `nvidia-cudnn-cu12`, `nvidia-cuda-runtime-cu12`,
   CTranslate2 and Torch libraries when present.
2. Stage `libvlc.dll`, `libvlccore.dll` and the complete VLC `plugins` directory
   under `vlc_runtime/`, next to the spec. Use the same architecture as Python.
   This staging folder is ignored by Git.
3. Build from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller SmartIPTV_cuda.spec --clean --noconfirm
```

The expected application is `dist/SmartIPTV/SmartIPTV.exe`. The existing
interactive `build.bat` can stage VLC from a system installation and run the
CUDA-oriented packaging flow. Inspect the spec output for missing native
libraries before treating a package as ready for playback.

Dependency and model licenses apply to redistribution. The repository does not
include native VLC/CUDA runtimes, user data or model weights.

## Regression test environment

The test harness uses Python 3.12 with real Qt 6.11. It loads the real application
classes with isolated temporary configuration and removes startup actions such
as GPU registry changes, model prewarming and tray creation. UI fixtures avoid
external services; media integration tests use locally generated media.

For a fresh test-only environment on Windows:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install PyQt6==6.11.0 PyQt6-WebEngine==6.11.0 python-vlc==3.0.21203 requests==2.34.2 numpy Pillow pytest
$env:QT_QPA_PLATFORM = "offscreen"
$env:QT_OPENGL = "software"
$env:PYTHON_VLC_LIB_PATH = "C:\Program Files\VideoLAN\VLC\libvlc.dll"
$env:VLC_PLUGIN_PATH = "C:\Program Files\VideoLAN\VLC\plugins"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tests/capture_surfaces.py --output .artifacts/surfaces
```

Adjust the VLC paths to the installed runtime. Put `ffmpeg` and `ffprobe` on
PATH for the real-media tests. If an application `.venv` already exists, use a
separate test environment or add the test dependencies to it instead of
recreating that environment.

Linux equivalents, after installing FFmpeg/ffprobe, native libVLC with its base
plugins, and the platform libraries required by Qt:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install PyQt6==6.11.0 PyQt6-WebEngine==6.11.0 python-vlc==3.0.21203 requests==2.34.2 numpy Pillow pytest
QT_QPA_PLATFORM=offscreen QT_OPENGL=software .venv/bin/python -m pytest -q
QT_QPA_PLATFORM=offscreen QT_OPENGL=software .venv/bin/python tests/capture_surfaces.py --output .artifacts/surfaces
```

A system libVLC installation normally needs no path overrides on Linux. For a
private runtime, set `PYTHON_VLC_LIB_PATH`, `VLC_PLUGIN_PATH` and the native
library search path to that runtime before starting Python. A skipped native
VLC or FFmpeg test is not evidence that playback passed.

The capture command writes one screenshot per owned dialog, all 15 settings
pages, and `report.json`. It checks profile coverage, visible actions and
rehosted content, and reports Qt callback errors. Inspect the images as well as
the report; structure assertions do not replace visual review.

## CI and release status

[`.github/workflows/tv-validation.yml`](.github/workflows/tv-validation.yml)
defines Linux and Windows jobs for module compilation, `pytest`, and the same
surface captures. Both jobs in
[run 47255015471](https://github.com/vsajjadx/SmartIPTV/actions/runs/47255015471)
completed successfully:

| Runner | Regression result | Test duration | Interface evidence |
| --- | --- | --- | --- |
| Windows | 84 tests and 28 subtests passed | 96.30 s | 35 dialog profiles and 15 settings pages; no callback errors |
| Linux | 84 tests and 28 subtests passed | 35.84 s | 35 dialog profiles and 15 settings pages; no callback errors |

The downloaded Windows evidence contains 112 JUnit cases with zero failures,
errors or skips, and 50 screenshots. Local Linux real-Qt and real-media checks
have also passed.

The timeshift cleanup handles FFmpeg executables reached through Windows
package-manager shims: it stops the spawned process tree and interrupts local
reader sockets before removing session files. A session is marked closed only
after its owned files are removed. See [cleanup details](docs/TIMESHIFT.md).

A new Windows onedir package has not been built or validated in this iteration.
Replacing the user's installed copy requires access to the target PC, which
was offline during this work. The tests do not
establish end-to-end operation of subscription providers, native Windows desktop
video composition, AI/CUDA, LAN casting or VPN services. Offscreen native-runtime
tests are separate from desktop compositor testing. Release notes should record
the eventual Windows build and installation results separately.
