# Changelog

## SmartIPTV 1.7.1 — Live audio continuity

- Fixed live TimeShift playback starting at the newest completed transport-stream segment, which left no playback runway while FFmpeg waited for the next source keyframe.
- Live playback now waits for a minimum 10-second prebuffer and begins from the buffered position rather than the live edge.
- Raised the VLC cache for local TimeShift TCP playback to at least 10 seconds, preventing the audio queue from draining between completed TS segments.
- Removed the display-refresh-derived VLC clock-jitter override and retained VLC native clock tolerance.
- Kept DirectSound and forced signed 16-bit PCM for improved Windows audio-driver compatibility.
- Added regression coverage for prebuffer selection, waiting behavior, cache sizing and VLC audio clock/output policy.

## SmartIPTV 1.4.0 — TV playback and mouse navigation

- Added a persistent, mouse-accessible Back control above the VLC video surface.
  Return to the original channel, category and scroll position from fullscreen,
  windowed playback or the mini-player.
- Added frame-delivery history, measured bitrate when available, live subtitle
  controls and direct timeshift actions to both floating player docks. The chart
  resets on a channel change. Missing decoder statistics leave it unpopulated.
- Replaced stock widget artwork, menu indicators, window controls and remaining
  message, confirmation and colour dialogs with original TV artwork and frames.
- Updated the app and tray icon and home screen. The featured channel uses
  playlist artwork and current programme information when available. The home
  screen also supports movie-only and series-only accounts and parental locks.
- Fixed a Windows shutdown race with a slow local TCP/HTTP timeshift reader.
  Recorder cleanup finishes promptly while writes preserve partial-send offsets.
- Added coverage for native Windows pointer hit-testing, compact and wide
  controls, caption and timeshift actions, modal responses and subtitle colours.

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
- Windows and Linux each passed 85 tests and 28 subtests on the merged
  1.3.0 source. [CI results](https://github.com/vsajjadx/SmartIPTV/actions/runs/47258799223)
- The [Windows x64 update](https://github.com/vsajjadx/SmartIPTV/releases/tag/v1.3.0)
  was installed over the supported 1.2.0 executable and runtime.
  The packaged executable started and exited cleanly. Tests of its embedded
  recorder and bundled VLC runtime covered pause, rewind, forward, return to
  LIVE and cleanup with H.264 and MPEG-2 streams. [Build details](BUILD.md#ci-and-release-status)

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
