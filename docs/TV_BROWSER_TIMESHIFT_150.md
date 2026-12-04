# SmartIPTV 1.5.0
- TV browser home, saved-site cards, search/address, Persian/English on-screen keyboard, remote navigation and theatre mode. Existing WebEngine sessions and cookies are retained.
- Windows taskbar ownership is restricted to fullscreen playback; windowed playback, normal browser, startup, tray restoration and wallpaper do not hide it.
- Rewind requests made before the first seekable segment are queued. Default capture chunks are 1 second, subject to source keyframes. A live timeline shows actual retained duration, decoder position and live edge; unbuffered space is not seekable.
- Automatic recording must be enabled to retain a channel from the start. If disabled, rewind starts recording but cannot reconstruct already missed content.

## Validation
Windows regression: 113 tests and 28 subtests passed (exit 0).
Native VLC/FFmpeg over a paced local HTTP provider: rewind clicked 5.063 s (H.264) and 5.064 s (MPEG-2) after the first visible frame. Retained durations were 10.021 s and 10.040 s. Both sought earlier keyframes, selected the earliest retained timestamp, returned to LIVE and restored the taskbar in windowed playback. Each used one upstream connection.
The real WebEngine fixture loaded a local HTML document and verified its DOM and rendered browser/theatre modes. The first combined native probe exposed a Windows access violation in test teardown. Retaining the Qt application and fixture references through explicit cleanup fixed the probe: the final combined browser/playback run completed all assertions and exited with code 0. These fixtures do not establish compatibility with every IPTV provider.

![Browser](images/tv-browser-150.png)
![Live buffer](images/live-timeline-150.png)
![Rewind](images/rewind-timeline-150.png)
