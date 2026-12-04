# SmartIPTV 1.5.1 — Pointer, throughput and window movement
- The native Back overlay in fullscreen and windowed playback, and the separate mini player, has its own three-second inactivity timer. Cursor motion over the player reveals it; a stationary pointer does not continually reopen it. The windowed video surface provides a movable title handle.
- The graph displays a rolling history of measured transfer rates rather than a nearly constant video-quality percentage. Video quality stays a separate readout. The chart uses real timestamps, a dynamic scale, filled areas and sample bars; unavailable measurements form gaps. For live timeshift, the rate measures FFmpeg's captured TS bytes, not VLC loopback replay or the entire PC's internet connection. It includes media mux overhead and is not an ISP line-speed benchmark. For direct playback the rate comes from VLC's media byte counters.
- TV home, catalog title bar, windowed playback handle and mini-player header support dragging. Native system movement is preferred, with a manual fallback; dragging a maximized main header restores it.

## Validation
- Windows full regression: 116 passed, 28 subtests passed (exit 0).
- Following the final chart-only visual adjustment: 24 targeted tests passed (exit 0).
- Real Windows mouse movement with owned-window verification: home (45,45) to (122,95); catalog (122,95) to (64,64); windowed video (640,284) to (568,239).
- Fullscreen and windowed Back overlay hidden after 3.3 seconds of inactivity, then visible after cursor motion. No motion did not reopen it.
- Native VLC/FFmpeg playback, one paced local HTTP H.264 connection, rewind requested 5.066 seconds after the first frame; rewind resumed from the earlier retained keyframe. The browser fixture and taskbar policy also passed. Final native probe exit code 0.
- The tests use generated streams and an isolated profile, not personal channels. Upstream keyframe cadence still limits live seeking. Native Windows Snap layout selection and all IPTV provider combinations were not exhaustively tested.

![Measured receive rate](images/receive-area-151.png)
![Playback controls](images/player-dock-151.png)
