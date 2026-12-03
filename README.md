# SmartIPTV

A Windows IPTV and media player implemented in Python with PyQt6 and VLC.
The 1.0.1 source includes playlist/account management, EPG, live and local
media playback, timeshift, recording, picture-in-picture, watch history,
video filters, an embedded browser, and optional AI live subtitles and
translation. These are features present in the source, not a claim that
every feature has been tested in this release.

## Windows development

Use 64-bit Python and install a matching 64-bit VLC from
https://www.videolan.org/vlc/. From this directory:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe SmartIPTV.py
```

This application starts in the Windows notification area. Open it from its
tray icon. Provide your own authorized M3U/Xtream or other playback sources.
No IPTV subscription, channels, credentials, or media is provided.

Optional AI dependencies are listed in requirements-ai.txt. Install the
appropriate NVIDIA CUDA runtime and compatible model dependencies only
if required. Models and downloads remain outside Git. Model and dependency
licenses apply. For TMDB poster lookup, supply your own API key through
the TMDB_API_KEY environment variable (or the explicit API key parameter).
Do not commit keys or playlist URLs.

## Build locally

The original SmartIPTV_cuda.spec, build.bat and check_cuda.py are included.
See BUILD.md for a clean environment and build prerequisites. The source
release does not include a runnable EXE. The previous dist directory on
the development machine was empty; a temporary executable without its
runtime is not a distributable package.

## Validation and release scope

The initial source publication removes the embedded TMDB key, restores
certificate validation for TMDB requests, and starts with an empty list
of default browser sites. It leaves the original development folder
unchanged. Syntax checks and isolated regression tests are included.
Full GUI, video playback, CUDA, and AI model functionality have not been
revalidated for this release.

## Licensing

No new application license is granted by this source publication.
PyQt6, Qt, VLC, CUDA libraries, AI models and other dependencies have
their own terms. Review applicable licenses and redistribution obligations
before distributing a bundled executable. No third-party runtime or model
weights are included in the repository or release archive.
