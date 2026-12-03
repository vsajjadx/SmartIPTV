# SmartIPTV 1.2.0 — TV Glass expansion

## Changes
- Consistent TV-first navigation across home, live television, movies, series and local library.
- Adaptive category rails, distinct catalogue cards, favorites and viewing history, with existing content artwork and vector fallbacks.
- New proportional EPG timeline, day navigation, program details, schedule and tune actions; normalized XMLTV timestamps.
- Reworked full-screen playback dock, mini-player, channel search overlay and current/next program information.
- All 15 settings sections rehosted in a searchable settings shell; existing controls and configuration preserved.
- Coordinated styling for auxiliary dialogs, browser chrome, menus, tables and overlays.
- Original eight-size Windows ICO, matching tray/window branding, and 92 SVG control symbols.
- Existing VLC engine, playlists, user data and model cache retained.

## Validation scope
Source compilation and isolated Qt smoke checks passed on Windows. These covered the real player constructor, three home sizes, focus/Enter navigation, live/VOD/series lists, search, local media navigation, all 15 settings sections, EPG, full/mini player controls, and 23 auxiliary dialogs using fixtures. Live network playback, AI translation, recording, casting and timeshift have not been comprehensively revalidated end-to-end. Secondary dialog styling is coordinated; this is not a rewrite of every underlying dialog implementation.

## Distribution
The incremental Windows package requires the exact supported SmartIPTV 1.1.0 base executable and matching runtime hashes. It is not a standalone installer. No user credentials, channel lists, media or model caches are included. See BUILD.md for source build instructions and dependency redistribution terms.
