# TV Glass redesign — version 1.3.0

## Interface direction

SmartIPTV keeps its PyQt6 widgets, VLC playback integration and existing data
formats. The redesign adds a shared TV presentation and fixes interaction and
rendering behavior around those components. Original account fields, lists,
sliders, menus and action signals are retained when controls move into a new
layout.

The visual system uses an opaque dark blue/purple base, readable foregrounds,
consistent vector symbols, rounded panels and an obvious focus treatment. Home
and library layouts adapt to the window; long forms scroll while their main
actions remain reachable. Persian navigation and playback tools retain their
localized labels and appropriate layout direction.

![TV home](images/home.png)

## Coverage

| Area | Presentation and interaction work |
| --- | --- |
| Home | Opaque backdrop, responsive cards, visible focus, automatic scrolling to focused controls; existing wallpaper behavior retained. |
| Live, movies and series | Stable async grids, readable cards, artwork/vector fallbacks, search, category navigation and preserved selection/scroll. |
| Local media | TV folder/media cards, thumbnails, responsive columns, and directional movement between movie and series panes. |
| Favorites and history | Shared navigation and list presentation with existing content/actions. |
| Programme guide | Timeline, channel/programme selection, details, watch/schedule controls and synchronized keyboard scrolling. |
| Playback | Compact floating dock, grouped tools, timeline, volume, LIVE/buffer state and an actual-recording indicator. |
| Secondary UI | Dialog headers, form captions, lists, actions, checkbox/radio indicators, browser chrome, menus, playback feedback and window controls. |

![Channel library](images/channels.png)

### All 35 owned dialog profiles

`tv_surfaces.PROFILES` is the explicit inventory checked by the capture and
regression tests:

| Group | Dialogs |
| --- | --- |
| Sources and library | AccountManagerDialog, PasswordManagerDialog, FolderManagerDialog, MultiM3UMergeDialog, SiteEditDialog, ChannelEditDialog |
| Recording and activity | ScheduleDialog, WatchHistoryDialog, StatsDialog, BandwidthStatsDialog, DownloadManagerDialog |
| Programmes | EPGChannelDialog, EPGTimelineDialog, GuideDialog, CatchupDialog |
| Subtitles | SubtitleSearchDialog, SubtitleNetworkDialog, SubtitleSettingsDialog |
| Preferences and connection | SettingsDialog, FullSettingsWindow, ThemeDialog, ProxySettingsDialog, _SubscriptionManagerDialog |
| Playback tools | CastDialog, AudioEqualizerDialog, VideoFilterDialog, _PiPManagerDialog |
| Protection and maintenance | ParentalPinDialog, ParentalControlDialog, CloudBackupDialog, FFmpegSetupDialog |
| Shared interactions | AppFileDialog, StyledTextInputDialog, _VpnMsgDialog, _ConfirmDialog |

The searchable full settings shell contains 15 sections: video/decoder,
accounts/M3U, XMLTV EPG, proxy/VPN, wallpaper, parental controls, saved passwords,
media folders, subtitle API key, live subtitles, equalizer, video filters,
backup/restore, language and version. Profile/page coverage means those
interfaces are included; it does not mean every external service is tested.

![Settings](images/settings.png)

## Channel blinking: cause and measured fix

The old catalog renderer suppressed painting while adding batches, but an
obsolete callback could enable painting for a newer render. The replacement
grid then became visible after only its first batch, with repeated relayouts as
the remaining rows arrived. Per-item sizing updates and catalog-triggered
global repaint timers amplified the churn.

Each view now gives its active render an owner generation. Painting is disabled
before the old model is cleared. Stale callbacks return without changing the
new owner's update state. The current owner sizes the complete grid before
revealing it, and releases suppression after empty results or errors. Clicking
the old displayed frame cannot activate an incomplete replacement item.

Grid dimensions are cached at the delegate/view level. Unchanged dimensions do
not rewrite item data or request another layout. Width calculations account for
the scrollbar space that Qt reserves even when an automatic scrollbar is not
visible.

The fixture contained 5,000 channels and restarted rendering after 25 ms:

| Observation | Before | After |
| --- | --- | --- |
| Viewport paints while the replacement was built | 42, exposing partial content | 2, both showing all 5,000 rows |
| Repaints from 25 identical sizing calls | 25 | 0 |
| Item-data change notifications on resize | 5,000 | 0 |
| Selection, focus and scroll after repeated sizing | Not measured in the baseline | Preserved by regression checks |

The full real application shell also produced two completed-grid paints. These
are reproducible Qt fixture measurements; native Windows composition and
different providers/playlists may have different performance characteristics.

## Compact playback controls

![Playback dock](images/player-dock.png)

The main dock keeps transport, play/pause, timeline, volume and LIVE visible.
The tools popup groups secondary playback actions, picture controls and
information. It reuses original buttons, sliders and selectors, so their real
backend connections remain attached. Escape returns focus from the popup, and
an open popup keeps the dock from disappearing during interaction. Reflow is
idempotent and tested at widths from 420 to 1280 px.

## Live pause and rewind

`timeshift.py` records FFmpeg keyframe-aligned MPEG-TS segments;
`timeshift_player.py` coordinates playback state. Playback, pause, rewind and
return to LIVE reuse one provider capture, with local readers consuming the
recorded media. Retention defaults to 30 minutes and a 2 GiB media-file budget.
Position comes from recorded timestamps and player elapsed time, not an
estimate based on average bitrate or wall time.

The first playable segment and seek accuracy depend on the source's keyframes.
A pause can outlive retained content; resuming then moves to the oldest
available keyframe. Missing FFmpeg, stalled capture or unsupported remuxing is
reported, with direct playback available as the fallback. Windows cleanup now
stops the owned FFmpeg launcher/writer process tree and local readers before
removing that session's files; successful closure means those files are gone.
See
[TIMESHIFT.md](TIMESHIFT.md) for exact behavior, cleanup, transient disk-budget
overshoot and subtitle/codec limits.

## Verification and remaining scope

Local Linux checks passed with real Qt widgets, generated media, FFmpeg and
native libVLC. Catalog tests measure partial paints, cancellation, error
recovery and retained focus/scroll. Navigation tests exercise actual key
events. Dock tests exercise original action bindings and responsive layout.
Media tests cover capture, timestamp/keyframe selection, local decode, pause,
rewind, return to LIVE, retention, failures and cancellation.

The visual audit covers 35 dialogs and 15 settings pages. Home, live/VOD/series,
local media and guide were reviewed at 800, 1300 and 1920 px window widths.
Screenshots use synthetic fixtures, not a user's accounts or playlists. Run the
suite and regenerate surface evidence using [BUILD.md](../BUILD.md).

Both Linux and Windows validation jobs in
[run 47255015471](https://github.com/vsajjadx/SmartIPTV/actions/runs/47255015471)
passed 84 tests and 28 subtests each, plus all 35 dialog captures and 15 settings
pages without callback errors. The Windows artifact contains 112 JUnit cases
with zero failures, errors or skips, and 50 screenshots.

A new Windows bundle has not been built or validated in this iteration.
Installed-copy replacement awaits access to the offline target PC. The checks
do not establish full end-to-end operation of real IPTV providers, AI inference,
CUDA, casting devices, VPN services or every recording scenario. Native
offscreen Qt/libVLC tests do not verify the Windows desktop video compositor.
