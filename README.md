# SmartIPTV 1.3.0 — TV Glass

A Windows IPTV and media player built with Python, PyQt6 and VLC. Version 1.3.0
extends the TV interface across the application, fixes channel-grid repainting,
introduces a compact playback dock, and replaces the live pause/rewind engine.
Existing playlist, account and configuration formats are retained.

![SmartIPTV TV home](docs/images/home.png)

## What's new

- **A consistent TV interface:** home, live channels, movies, series, local
  media, favorites, viewing history and the programme guide share readable
  surfaces, vector icons and visible keyboard focus. The redesign includes
  explicit profiles for all 35 owned dialogs and all 15 settings sections.
- **Stable channel grids:** an obsolete asynchronous render can no longer
  expose a replacement grid halfway through loading. Repeated sizing preserves
  selection, focus and scroll position without rewriting every item.
- **A smaller playback dock:** channel transport, play/pause, seeking, volume
  and LIVE remain close at hand. Additional playback, subtitle, picture and
  information controls are grouped in a keyboard-accessible tools popup.
- **Rebuilt live pause and rewind:** one FFmpeg provider input feeds local
  playback and buffering. Retention uses recorded media timestamps, with a
  default 30-minute / 2 GiB window and visible fallback to direct playback on
  capture failure. Seeking follows retained keyframes. Cleanup closes the owned
  FFmpeg process tree and local readers before removing session files.

![Live channel library](docs/images/channels.png)

See [the redesign and coverage notes](docs/TV_GLASS_REDESIGN.md),
[timeshift behavior and limits](docs/TIMESHIFT.md), and
[the changelog](CHANGELOG.md).

## Windows development

Use 64-bit Python and install a matching 64-bit
[VLC runtime](https://www.videolan.org/vlc/). The pinned application requirements
were recorded from a Python 3.14 Windows environment. From this directory:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe SmartIPTV.py
```

This application starts in the Windows notification area. Open it from its
tray icon. Provide your own authorized M3U/Xtream or other playback sources.
No IPTV subscription, channels, credentials, or media is provided.

FFmpeg is required for live buffering and the media-processing features. The
application can locate its installed copy, a bundled copy, or an executable on
PATH. See [BUILD.md](BUILD.md) for runtime and test setup.

Optional AI dependencies are listed in `requirements-ai.txt`. Install the
appropriate NVIDIA CUDA runtime and compatible model dependencies only
if required. Models and downloads remain outside Git. Model and dependency
licenses apply. For TMDB poster lookup, supply your own API key through
the TMDB_API_KEY environment variable (or the explicit API key parameter).
Do not commit keys or playlist URLs.

## Playback and settings

![Compact playback dock](docs/images/player-dock.png)

The source also includes recording, downloads, picture-in-picture, an embedded
browser, audio/video adjustments, casting, parental controls, backup/restore,
and optional AI live subtitles and translation. Availability depends on the
configured source, service and installed runtime.

![Application settings](docs/images/settings.png)

## Build and test

The existing `SmartIPTV_cuda.spec`, `build.bat` and `check_cuda.py` are retained.
Follow [BUILD.md](BUILD.md) for Windows packaging, `pytest`, and reproducible
dialog/settings captures. The Windows onedir build requires `SmartIPTV.exe`
and its `_internal` folder together.

## Validation and release scope

Local Linux checks passed using real Qt widgets and generated/local media with
FFmpeg and native libVLC. They cover rendering, navigation, original control
bindings, catalog cancellation, playback-state transitions and timeshift media
behavior. UI captures use isolated fixture data; they do not use saved accounts
or contact external services.

Windows and Linux each passed **85 tests and 28 subtests** on the merged
release source. Both runners captured all 35 dialog profiles and 15 settings
pages without callback errors. [CI results](https://github.com/vsajjadx/SmartIPTV/actions/runs/47258799223)

The [Windows x64 update](https://github.com/vsajjadx/SmartIPTV/releases/tag/v1.3.0)
was installed over the supported 1.2.0 executable and runtime.
The packaged executable started in the notification area and exited cleanly. Tests of its
embedded timeshift code with native VLC and FFmpeg covered pause, rewind,
forward, return to LIVE and cleanup with H.264 and MPEG-2 fixtures.
[Build and validation details](BUILD.md#ci-and-release-status)

## Licensing

No new application license is granted by this source publication.
PyQt6, Qt, VLC, CUDA libraries, AI models and other dependencies have
their own terms. Review applicable licenses and redistribution obligations
before distributing a bundled executable. No third-party runtime or model
weights are included in the source archive.
