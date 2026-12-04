# Live pause and rewind

## Runtime behavior

Live channels use one FFmpeg capture input when **Live Rewind / Timeshift** is
enabled. The player reads the captured media locally. Pausing, rewinding,
returning to LIVE, opening a preview of the same channel, and the optional
subtitle synchronization reader reuse that capture; they do not open another
provider input. HLS itself can still prefetch a subsequent media segment over
HTTP as part of the same capture session.

The setting defaults to enabled when absent. An explicitly saved `false` is
preserved. Pressing pause or rewind when automatic buffering is disabled starts
the buffer on demand. Content from before capture began cannot be recovered.
FFmpeg is located by the existing application helper (bundled copy, PATH, or
the application's installed FFmpeg directory). Missing FFmpeg or a capture
failure is reported and normal direct playback remains available.

## Recording and playback

`timeshift.py` is independent of Qt and VLC. FFmpeg remuxes video, audio tracks,
and available subtitles into keyframe-aligned MPEG-TS segments. The segment CSV
provides actual media timestamps. Wall time and average bitrate are never used
as a substitute for recorded duration or seek position.

The requested segment duration is two seconds. A source with a longer GOP can
produce longer segments, so startup and seeking depend on that channel's
keyframe spacing. Seeking starts at the preceding retained keyframe; it is not
frame-accurate seeking. Stream copy preserves the source video quality and
avoids continuous video re-encoding.

VLC reads a local `tcp://127.0.0.1` endpoint. A new endpoint selects a recorded
keyframe when seeking, then continues with subsequently completed segments.
The endpoint avoids ambient HTTP proxies and does not pretend a growing file
has a fixed or enormous length. A separate capability-protected loopback HTTP
endpoint is available to decoder tests and diagnostics; it has no fabricated
Content-Length or Range support.

`timeshift_player.py` manages the playback state and UI integration. Position is
the resolved absolute segment start plus VLC's elapsed playback time, translated
into the current retained window. A paused position remains absolute while the
window advances. If a long pause outlives retention, resuming starts at the
oldest retained keyframe and explains the adjustment.

## Bounds and cleanup

The default retained window is 30 minutes, with a 2 GiB media-file budget.
Old completed segments are removed for both duration and size limits. The active
writer and files still locked by Windows readers are included in the physical
disk check. A stream without a usable keyframe is stopped at the segment size
or startup limit; a stopped input is detected by the progress watchdog. The
physical check runs every 100 ms, so the disk limit can be exceeded by data
written between two checks before capture is terminated.

Every channel gets a new directory and playback generation. Old cleanup only
removes its own directory. Provider capture starts after the previous VLC input
is stopped, and a previous recorder is closed before the next recorder opens
its source. GUI callbacks do not wait for FFmpeg, socket shutdown, or VLC stop;
those operations use worker threads. Late seeks and late error callbacks cannot
restore a previous channel.

Windows capture cleanup stops the **owned process tree**, including an FFmpeg
child launched by a package-manager shim. It uses the spawned PID with
`taskkill /T /F` before the launcher exits; terminating only that launcher can
leave the real writer holding segment files open. On POSIX, capture starts in
its own session and cleanup signals its owned process group.

Accepted reader sockets are registered before their worker threads can open a
segment. Stop interrupts those sockets, closes local listeners, and waits for
the writer and readers to release their handles before deleting that session's
directory. The session's closed event is set only after its files are gone.
Transient Windows file-sharing failures are retried; unresolved writers,
readers or locked files leave the session unclosed with a cleanup error.
Replacement capture waits for predecessor sessions to close and reports a
bounded failure instead of opening an overlapping provider input.

## Format limits

The buffer targets MPEG-TS-compatible IPTV video/audio and broadcast subtitles.
Embedded video captions are preserved with the copied video stream. HLS WebVTT
discovery and the application's subtitle overlay still use the original channel
URL. Arbitrary Matroska text subtitle tracks such as ASS/SubRip may be remuxed
as private MPEG-TS data that VLC cannot select; direct file/VOD playback continues
to use the original media and is unaffected. Unsupported codec/mux combinations
fall back to direct playback with a visible error instead of reporting a fake
working buffer.

## Verification

`tests/test_timeshift.py` uses generated video and two audio tracks, a local HLS
provider with an injected HTTP 503, real FFmpeg/ffprobe, and native libVLC. It
checks duration, keyframe selection, actual decode, HTTP retries, retained audio
languages, pause while capture advances, rewind, forward, return to LIVE,
time/size eviction, stale cleanup, missing FFmpeg, and failed input.

`tests/test_timeshift_controller.py` checks media-time mapping, long-pause
expiration, last-request-wins seeking, stop/channel-switch cancellation, and
that returning to LIVE reuses the recorder. Native libVLC tests skip explicitly
when the runtime is not installed; this is not counted as playback verification.

The merged release source passed 85 tests and 28 subtests on both Windows and
Linux. [CI results](https://github.com/vsajjadx/SmartIPTV/actions/runs/47258799223)

A Windows packaging check loaded the release recorder and VLC bindings
directly from the executable's embedded archive. Generated H.264/AAC and
MPEG-2/MP2 streams exercised pause, rewind, forward, return to LIVE and
session cleanup with the packaged VLC runtime and FFmpeg under Qt. A native
Windows display check also confirmed visible frames across all four checked
playback phases using DirectDraw and automatic decoder selection.
[Build details](../BUILD.md#ci-and-release-status)

FFmpeg segment reference:
https://ffmpeg.org/ffmpeg-formats.html#segment_002c-stream_005fsegment_002c-ssegment

VLC 3 media-player time and pause API:
https://videolan.videolan.me/vlc-3.0/group__libvlc__media__player.html
