# Changelog

## SmartIPTV 1.3.0 — Complete TV surfaces and live rewind

### Interface

- Added explicit TV surface profiles for all 35 owned dialogs and retained all
  15 sections of the searchable settings window, with original controls and
  signal connections preserved.
- Added readable opaque home/dialog backgrounds, consistent vector control
  icons, native Qt indicators, window chrome and playback feedback overlays.
- Replaced local media folder presentation with TV cards and improved home
  scaling, category rails, search and programme-guide focus behavior.
- Fixed directional navigation across sidebar, categories, channel grid and
  local movie/series panes; focused home controls scroll into view.
- Replaced the crowded floating controls with a compact playback dock and
  grouped tools popup. Original subtitle, audio, recording, picture, download,
  casting and other action bindings remain connected.

### Channel-grid stability

- Fixed a stale batch callback that could re-enable painting while a newer
  catalog render was incomplete. Update suppression now belongs to the active
  render and is released on completion, empty results or errors.
- Removed unnecessary catalog-triggered global repaints and made grid sizing
  idempotent. Resize no longer changes every row's model data.
- In a 5,000-channel Qt fixture with an overlapping render, viewport paints
  dropped from 42 paints exposing partial grids to 2 completed-grid paints. Twenty-five
  identical sizing calls dropped from 25 paints to zero. These are fixture
  observations, not a performance guarantee for every platform or playlist.

### Live pause and rewind

- Replaced the growing-file buffer with an FFmpeg segment recorder and an
  explicit playback controller. One provider capture supplies local playback,
  pause, rewind and return to LIVE.
- Use recorded segment timestamps and retained keyframes for position and
  seeking; keep a default 30-minute / 2 GiB bounded media window.
- Added bounded startup/stall handling, generation-safe cleanup, cancellation
  of stale seek/channel callbacks and visible direct-playback fallback.
- Fixed Windows cleanup when an FFmpeg launcher owns a separate writer process.
  Stop the owned process tree, interrupt local readers, and remove only that
  session's files before marking cleanup complete. Retry transient file locks
  without reporting an unfinished session as closed.
- Documented keyframe granularity, retention expiration, codec/subtitle limits
  and transient disk-budget overshoot in [docs/TIMESHIFT.md](docs/TIMESHIFT.md).

### Validation and distribution status

- Local Linux regression checks passed with real Qt, FFmpeg and native libVLC.
  Tests use synthetic channels/media and isolated configuration directories.
- Visual coverage includes 35 dialog profiles and 15 settings pages; home,
  live/VOD/series catalogs, local media and guide were reviewed at 800, 1300
  and 1920 px window widths.
- Linux and Windows GitHub Actions jobs completed successfully in
  [run 47255015471](https://github.com/vsajjadx/SmartIPTV/actions/runs/47255015471)
  with 84 tests and 28 subtests passed on each platform, plus 35 dialog captures
  and 15 settings pages without callback errors. The Windows JUnit report has
  112 cases with zero failures, errors or skips.
- A new Windows bundle has not been built or validated in this iteration.
  Installed-copy replacement awaits the offline target PC. Provider services, AI/CUDA, casting,
  VPN connectivity and every recording scenario are not claimed as fully
  end-to-end tested. Offscreen Qt/native-media checks do not verify the Windows
  desktop video compositor.

## SmartIPTV 1.2.0 — TV Glass expansion

### Changes

- Consistent TV-first navigation across home, live television, movies, series and local library.
- Adaptive category rails, distinct catalogue cards, favorites and viewing history, with existing content artwork and vector fallbacks.
- New proportional EPG timeline, day navigation, program details, schedule and tune actions; normalized XMLTV timestamps.
- Reworked full-screen playback dock, mini-player, channel search overlay and current/next program information.
- All 15 settings sections rehosted in a searchable settings shell; existing controls and configuration preserved.
- Coordinated styling for auxiliary dialogs, browser chrome, menus, tables and overlays.
- Original eight-size Windows ICO, matching tray/window branding, and 92 SVG control symbols.
- Existing VLC engine, playlists, user data and model cache retained.

### Validation scope

Source compilation and isolated Qt smoke checks passed on Windows. These covered the real player constructor, three home sizes, focus/Enter navigation, live/VOD/series lists, search, local media navigation, all 15 settings sections, EPG, full/mini player controls, and 23 auxiliary dialogs using fixtures. Live network playback, AI translation, recording, casting and timeshift have not been comprehensively revalidated end-to-end. Secondary dialog styling is coordinated; this is not a rewrite of every underlying dialog implementation.

### Distribution

The incremental Windows package requires the exact supported SmartIPTV 1.1.0 base executable and matching runtime hashes. It is not a standalone installer. No user credentials, channel lists, media or model caches are included. See BUILD.md for source build instructions and dependency redistribution terms.
