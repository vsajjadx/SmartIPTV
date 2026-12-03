# SmartIPTV 1.1.0 — TV Glass

## Changes
- Television-style home screen, navy/purple glass surfaces, icon tiles and a persistent navigation rail.
- Favorites and recent viewing cards use actual user data; no sample channels or credentials are shipped.
- Keyboard directional focus and Enter activation on home tiles and content lists.
- Direct access to Live TV, Movies, Series, Library, playlist management, web browser, EPG and settings.
- Existing VLC playback, recordings, timeshift, subtitles, proxy and account configuration are retained.
- Source code is organized with the television presentation layer in smart_tv_ui.py.

## Validation scope
The 1.0.1 regression suite passed. Isolated Qt smoke tests of the real player constructor, home layout at 1920x1080, 1300x750 and 800x550, navigation, global search, directional focus, settings and EPG passed using fixture data. Live network playback, AI translation, recording and timeshift have not been comprehensively revalidated.

No IPTV credentials, third-party channels, playlists or AI model caches are included.
The Windows onedir application requires its _internal runtime next to SmartIPTV.exe. Build prerequisites and redistribution caveats are described in BUILD.md and README.md.
