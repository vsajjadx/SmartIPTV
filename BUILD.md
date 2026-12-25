# Build and validate SmartIPTV 1.7.1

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

## Native video and mouse checks

In a signed-in Windows desktop session, make FFmpeg and the matching VLC
runtime available, then run the pointer tests using the native Qt platform.

```powershell
$env:QT_QPA_PLATFORM = 'windows'
python -m pytest -q tests/test_playback_back.py
```

The tests open generated local video, check the window beneath the pointer
and click Back in fullscreen, restored playback and the mini-player.
The suite uses isolated preferences. Standard CI uses the offscreen Qt platform.

## Windows x64 release 1.7.1

This release fixes intermittent audio dropouts during live TimeShift playback. The local TCP reader now waits for a minimum 10-second prebuffer and starts at the buffered position; VLC receives at least 10 seconds of network cache for that stream. The general VLC instance retains its native clock-jitter tolerance. Windows output remains DirectSound with signed 16-bit PCM.

The release is a complete Windows x64 PyInstaller onedir package. Keep SmartIPTV.exe and the complete _internal directory together. User playlists, account credentials, settings, caches and AI model weights are not part of the package.

Regression tests cover the buffered live-stream start, prebuffer wait, retention-window edge case and VLC audio configuration. The Windows package is split into two ZIP parts; extract both into the same destination directory.

| Asset | Size | SHA-256 |
| --- | ---: | --- |
| SmartIPTV-1.7.1-Windows-x64-part1.zip | 1,763,741,915 bytes | a9ec6e5c05f779e733651fe391f7ea7a47637425b06d33d8d3efd115e72030f1 |
| SmartIPTV-1.7.1-Windows-x64-part2.zip | 1,763,760,418 bytes | 57319b53ab050558072dcf03a576030770fe0b5b670ebdeb4928a9b53e71f686 |

## Windows x64 release 1.4.0

The distribution uses Python 3.14, PyInstaller 6.21 and VLC 3.0.23. The build
uses the runtime source at `07e101665ad808dcfc02afc5725178603d239b71`.
The update applies to the supported 1.3.0 installation and verifies 4,666
runtime entries. It includes 13 changed files.

| Artifact | SHA-256 |
| --- | --- |
| Windows update ZIP (47,224,077 bytes) | `431e16b3125d4d68fda67a26c94c53cfdd48d3c4d4c4078f91521f3da41c5d2c` |
| SmartIPTV.exe | `b1c3a1fa3ed559c99f3259beee6c447d821107fd82b9348f5503a98942bd2709` |
| Required 1.3.0 SmartIPTV.exe | `66d17be3badf7573ea8282b520ab8944b9d9bdc550594bae1b5232896bacb764` |

On the target Windows desktop, real H.264 playback passed the native mouse
hit-test in all three viewing modes. Both docks exposed the signal chart,
live captions and timeshift. A mouse seek on the generated live fixture
moved playback 12.6 seconds behind live. The LIVE control returned it to zero.
The chart reported 35 displayed frames and zero dropped frames in one sample.
These observations depend on the input, renderer and retained buffer.

The packaged playback modules passed H.264 and MPEG-2 pause/rewind/forward/live
checks. DirectDraw displayed frames after each seek. The staged executable
started with an isolated profile and exited with code zero on a GUI-thread quit.
The production transcription worker recognized a local 3.9-second speech fixture
with the installed Whisper large-v3-turbo model on CUDA. This fixture covers
speech recognition and segment timing. External translation and provider
availability depend on the user's configuration.

## Historical 1.3.0 CI and release status

Windows and Linux each passed 85 tests and 28 subtests on the merged 1.3.0
source using Python 3.12. Both captured all 35 dialog profiles and 15
settings sections without callback errors. [CI results](https://github.com/vsajjadx/SmartIPTV/actions/runs/47258799223)

On the Windows build machine, Python 3.14 recorded the same passing results
in JUnit. The test-host process subsequently crashed during interpreter
shutdown.

The Windows x64 distribution was built with PyInstaller from commit
`aedc169baee8b9b45c831259f6a4a6c58881a72b`. Its incremental ZIP requires
the matching 1.2.0 executable and runtime. The installer checks base and payload
hashes and backs up replaced files. Installation over the supported 1.2.0 base
was verified. [Windows x64 update](https://github.com/vsajjadx/SmartIPTV/releases/tag/v1.3.0)

| Verified artifact | SHA-256 |
| --- | --- |
| Update ZIP (47,579,953 bytes) | `7954d0063dbe824150c1958e21d57c23d1e918e6c5caeb180a82442b22623e9f` |
| Installed 1.3.0 executable | `66d17be3badf7573ea8282b520ab8944b9d9bdc550594bae1b5232896bacb764` |

The packaged executable reached its tray event loop and exited with code zero
after a native Windows quit message. No new crash report appeared. A separate media check
loaded the recorder and VLC bindings from the executable's embedded archive.
Using the bundled VLC runtime and the installed FFmpeg, it exercised pause, rewind, forward,
return to LIVE and session cleanup for H.264/AAC and MPEG-2/MP2 test streams.
Under Qt, a native Windows window displayed video during all four checked
playback phases with DirectDraw and automatic decoder selection, then exited
with code zero. A standalone decoder harness without a Qt context crashed on
stop in D3D11 teardown. [Timeshift verification](docs/TIMESHIFT.md#verification)
