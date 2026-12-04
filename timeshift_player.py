"""Qt player integration for the timestamp-indexed timeshift service.

The recorder owns the provider input; the existing serialized VLC worker owns
media switches. Every delayed callback checks the current operation generation.
"""
from __future__ import annotations

import math
import time
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QApplication, QLabel


class TimeShiftPlaybackMixin:
    _TS_SAFE_MARGIN = 0.75

    def _ts_stop(self):
        self._ts_operation = getattr(self, "_ts_operation", 0) + 1
        self._ts_playback_url = ""
        self._ts_request = None
        self._ts_paused_at = None
        self._ts_pending_pause = False
        self._ts_pending_rewind = None
        self._ts_seeking = False
        self._ts_input_started = False
        self._ts_error = ""
        self.is_timeshifting = False
        self.ts_live_url = ""
        timer = getattr(self, "_ts_edge_timer", None)
        if timer is not None:
            timer.stop()
        self._ts_hide_freeze_frame()
        self.ts_recorder.stop()

    def _start_ts_if_live(self, channel):
        self._ts_stop()
        live = channel.get("type", "live") == "live"
        self.ts_live_url = channel.get("url", "") if live else ""
        if live and (channel.get("_quality_pinned",False) or self.config_data.get("settings", {}).get("ts_auto_record", True)):
            self._ts_prepare_route()
        self.video_slider.setEnabled(not live)
        if hasattr(self, "fs_bar"):
            for button in self.fs_bar.ts_group:
                button.setVisible(live)
            self.fs_bar.badge_live.setVisible(live)

    def _ts_prepare_route(self):
        settings = self.config_data.get("settings", {})
        self._ts_playback_url = self.ts_recorder.prepare(
            self.ts_live_url, cache_ms=settings.get("cache", 5000))
        self._ts_request = self.ts_recorder.request_for_url(self._ts_playback_url)
        self._ts_seeking = bool(self._ts_playback_url)
        self._ts_input_started = False
        self._ts_wait_started = time.monotonic()
        self._ts_error = "" if self._ts_playback_url else self.ts_recorder.last_error
        if self._ts_playback_url:
            self._ts_start_edge_monitor()
        return bool(self._ts_playback_url)

    def _ts_start_prepared(self, source):
        """Called in the existing VLC worker, *after* stopping the old input."""
        if not self.ts_recorder.owns_url(source):
            if not self.ts_recorder.wait_stopped():
                raise RuntimeError("The previous channel is still closing")
            return False
        return self.ts_recorder.start_prepared(source)

    def _ts_mark_input_started(self, source):
        # Called by the serialized native worker after play() accepted this
        # input, so an Error from the previous channel cannot fail a new one.
        if source == getattr(self, "_ts_playback_url", ""):
            self._ts_input_started = True

    def _ts_ensure_recording(self):
        if self.ts_recorder.is_active or self.ts_recorder.get_buffered_seconds() > 0:
            return True
        if not self.ts_live_url:
            return False
        if not self._ts_prepare_route():
            self.status_lbl.setText(self.ts_recorder.last_error)
            return False
        self._ts_open_request(self._ts_request, delayed=False)
        self.status_lbl.setText("در حال آماده‌سازی بافر زنده…")
        return False

    def _ts_playback_absolute(self):
        paused = getattr(self, "_ts_paused_at", None)
        if paused is not None:
            return paused
        request = getattr(self, "_ts_request", None)
        if request is None or request.start is None:
            return self.ts_recorder.window().end
        try:
            elapsed = max(0, self.media_player.get_time()) / 1000.0
        except Exception:
            elapsed = 0.0
        return request.start + elapsed

    def timeshift_position_seconds(self, window=None):
        window = self.ts_recorder.window() if window is None else window
        if not window.count:
            return 0.0
        request = getattr(self, "_ts_request", None)
        if request is None:
            return 0.0
        if request.start is None:
            # No decoder clock yet. Show the real requested origin, not a
            # fabricated live-edge playhead.
            absolute = request.target if request.target is not None else window.start
        else:
            absolute = self._ts_playback_absolute()
        return max(0.0, min(window.duration, absolute - window.start))

    def timeshift_status(self):
        window = self.ts_recorder.window()
        position = self.timeshift_position_seconds(window)
        error = window.error or getattr(self, "_ts_error", "")
        if error:
            state = "error"
        elif not window.active and not window.count:
            state = "off"
        elif not window.count or getattr(self, "_ts_seeking", False):
            state = "buffering"
        elif getattr(self, "_ts_paused_at", None) is not None:
            state = "paused"
        elif self.is_timeshifting:
            state = "delayed"
        else:
            state = "live"
        return {"state": state, "buffered": window.duration, "position": position,
                "behind": max(0.0, window.duration - position), "error": error,
                "window_start": window.start, "window_end": window.end,
                "seekable": bool(window.count and window.duration > 0),
                "rewind_pending": getattr(self, "_ts_pending_rewind", None) is not None}

    def _ts_target_sec(self, seconds_back):
        return max(0.0, self.timeshift_position_seconds() - max(0.0, float(seconds_back)))

    def _ts_open_request(self, request, delayed=True, paused=False):
        self._ts_operation = getattr(self, "_ts_operation", 0) + 1
        operation = self._ts_operation
        self._ts_request = request
        self._ts_error = ""
        self._ts_playback_url = request.url
        self._ts_seeking = True
        self._ts_input_started = False
        self._ts_wait_started = time.monotonic()
        self._ts_paused_at = None
        self._ts_pending_pause = paused
        self.is_timeshifting = delayed or paused
        self._reconnect_session = getattr(self, "_reconnect_session", 0) + 1
        self._reconnect_pending = False
        self._ts_show_freeze_frame()
        media = self.instance.media_new(request.url)
        media.add_option(":network-caching=300")
        media.add_option(":demux=ts")
        # Native TCP loopback is independent of system/VLC HTTP proxies.

        def action():
            if operation != self._ts_operation:
                return
            self.media_player.stop()
            if operation != self._ts_operation:
                return
            self._ts_start_prepared(request.url)
            self.media_player.set_media(media)
            if self.media_player.play() == -1:
                raise RuntimeError("The local buffer could not be played")
            self._ts_mark_input_started(request.url)

        def done(ok, error):
            if operation != self._ts_operation:
                return
            if not ok:
                self._ts_fail_to_direct("بازپخش بافر آغاز نشد؛ پخش مستقیم ادامه پیدا می‌کند.")

        self._fs_win.run_vlc_action(action, done)
        self.video_slider.setEnabled(True)
        if hasattr(self, "fs_bar"):
            self.fs_bar.badge_live.setVisible(not self.is_timeshifting)
        self._ts_start_edge_monitor()

    def _ts_open_buffer(self, target_sec):
        # Compatibility for the optional subtitle synchronizer.
        self.timeshift_seek_to(target_sec)

    def timeshift_back(self, seconds_back):
        if not self.ts_live_url:
            return False
        seconds_back = float(seconds_back)
        if not math.isfinite(seconds_back) or seconds_back <= 0:
            return False
        recording = self._ts_ensure_recording()
        if not recording and not self._ts_playback_url:
            return False
        window = self.ts_recorder.window()
        request = getattr(self, "_ts_request", None)
        if not window.count or request is None or request.start is None:
            # A click during the first partial segment is not lost. Apply it
            # as soon as the first playable media and decoder origin exist.
            self._ts_pending_rewind = seconds_back
            self.status_lbl.setText("Preparing the first seekable live segment…")
            return True
        self._ts_pending_rewind = None
        return self.timeshift_seek_to(self._ts_target_sec(seconds_back))

    def timeshift_seek_to(self, seconds):
        if not self._ts_ensure_recording():
            return False
        value = float(seconds)
        if not math.isfinite(value):
            return False
        window = self.ts_recorder.window()
        if window.duration <= 0:
            self.status_lbl.setText("Preparing the first seekable live segment…")
            return False
        self._ts_pending_rewind = None
        # The earliest keyframe remains selectable even in a subsecond window.
        if value > 0 and value >= window.duration - self._TS_SAFE_MARGIN:
            self.return_to_live()
            return True
        paused = getattr(self, "_ts_paused_at", None) is not None
        request = self.ts_recorder.playback_request(max(0.0, value))
        self._ts_open_request(request, delayed=True, paused=paused)
        self.status_lbl.setText("Playing the retained live buffer")
        return True

    def timeshift_forward(self, seconds_fwd):
        if self.is_timeshifting:
            self.timeshift_seek_to(self.timeshift_position_seconds() + max(0.0, float(seconds_fwd)))

    def return_to_live(self):
        self._ts_pending_rewind = None
        if not self.ts_live_url:
            return
        if self.ts_recorder.get_buffered_seconds() > 0:
            hybrid=getattr(getattr(self,"_fs_win",None),"_hybrid_sub",None)
            clock=getattr(hybrid,"_caption_clock",None)
            target=clock.live_target() if clock is not None else None
            if target is not None:
                self._ts_open_request(self.ts_recorder.playback_request(target),delayed=True)
                self.status_lbl.setText("Live captions: synchronized live position")
                return
            self._ts_open_request(self.ts_recorder.playback_request(None), delayed=False)
            self.status_lbl.setText("پخش زنده")
        elif not self.ts_recorder.is_active:
            self._ts_fail_to_direct("")

    def timeshift_toggle_pause(self):
        """Return True when the current live channel was handled here."""
        if not self.ts_live_url:
            return False
        if getattr(self, "_ts_pending_pause", False):
            self._ts_pending_pause = False
            request = getattr(self, "_ts_request", None)
            self.is_timeshifting = request is not None and request.target is not None
            return True
        if not self.ts_recorder.is_active and self.ts_recorder.get_buffered_seconds() <= 0:
            if self._ts_ensure_recording():
                return True
            if self._ts_playback_url:
                self._ts_pending_pause = True
                self.is_timeshifting = True
            return bool(self._ts_playback_url)
        paused = getattr(self, "_ts_paused_at", None)
        if paused is not None:
            window = self.ts_recorder.window()
            expired = paused < window.start
            self._ts_open_request(self.ts_recorder.playback_request(max(0.0, paused - window.start)),
                                  delayed=True)
            if expired:
                self.status_lbl.setText("بخش متوقف‌شده از محدودهٔ بافر خارج شد؛ از قدیمی‌ترین بخش موجود ادامه می‌یابد.")
        else:
            request = getattr(self, "_ts_request", None)
            if request is None or request.start is None:
                self._ts_pending_pause = True
            else:
                self._ts_paused_at = self._ts_playback_absolute()
                self.media_player.set_pause(1)
            self.is_timeshifting = True
            self.status_lbl.setText("پخش متوقف است؛ بافر زنده ادامه دارد.")
        return True

    def _ts_start_edge_monitor(self):
        if getattr(self, "_ts_edge_timer", None) is None:
            self._ts_edge_timer = QTimer(self)
            self._ts_edge_timer.timeout.connect(self._ts_check_edge)
        self._ts_edge_timer.start(250)

    def _ts_check_edge(self):
        request = getattr(self, "_ts_request", None)
        if request is None:
            return
        window = self.ts_recorder.window()
        if window.error:
            self._ts_fail_to_direct(window.error)
            return
        try:
            state = str(self.media_player.get_state()).rsplit(".", 1)[-1]
        except Exception:
            return
        if state == "Error" and (getattr(self, "_ts_input_started", False)
                                  or not getattr(self, "_ts_seeking", False)):
            self._ts_fail_to_direct("خطای بازپخش بافر؛ پخش مستقیم ادامه پیدا می‌کند.")
            return
        if state == "Playing" and request.start is not None:
            self._ts_seeking = False
            self._ts_hide_freeze_frame()
            pending = getattr(self, "_ts_pending_rewind", None)
            if pending is not None and window.count:
                self._ts_pending_rewind = None
                self.timeshift_back(pending)
                return
            if getattr(self, "_ts_pending_pause", False):
                self._ts_pending_pause = False
                self._ts_paused_at = self._ts_playback_absolute()
                self.media_player.set_pause(1)
                self.is_timeshifting = True
        elif getattr(self, "_ts_seeking", False):
            if time.monotonic() - self._ts_wait_started > self.ts_recorder.startup_timeout + 5:
                self._ts_fail_to_direct("زمان انتظار بافر تمام شد؛ پخش مستقیم ادامه پیدا می‌کند.")
            return
        if getattr(self, "_ts_paused_at", None) is not None:
            return
        if state in ("Ended", "Stopped") and window.active and window.count:
            # Reader fell behind retention (or a transient local connection
            # closed). Resume from the correct retained keyframe.
            self._ts_open_request(self.ts_recorder.playback_request(
                self.timeshift_position_seconds()), delayed=self.is_timeshifting)
        elif state == "Ended" and not window.active:
            self._ts_fail_to_direct("دریافت بافر پایان یافت؛ اتصال مستقیم به کانال برقرار می‌شود.")
        elif self.is_timeshifting and not getattr(self, "_ts_pending_pause", False):
            behind = window.end - self._ts_playback_absolute()
            if behind <= self._TS_SAFE_MARGIN:
                self.is_timeshifting = False

    def _ts_fail_to_direct(self, reason):
        source = self.ts_live_url
        self._ts_stop()
        self.ts_live_url = source
        self._ts_error = reason
        if source:
            self._switch_media(source)
        if reason:
            self.status_lbl.setText(reason)

    def _switch_media(self, source, start_sec=0.0):
        self._ts_operation = getattr(self, "_ts_operation", 0) + 1
        operation = self._ts_operation
        media = self.instance.media_new(source)
        if start_sec > 0:
            media.add_option(f":start-time={start_sec:.3f}")

        def action():
            if operation != self._ts_operation:
                return
            self.media_player.stop()
            if operation != self._ts_operation:
                return
            if not self.ts_recorder.wait_stopped():
                raise RuntimeError("The previous live buffer is still closing")
            if operation != self._ts_operation:
                return
            self.media_player.set_media(media)
            if self.media_player.play() == -1:
                raise RuntimeError("Live playback could not start")

        def done(ok, error):
            if operation == self._ts_operation and not ok:
                self.status_lbl.setText("خطا در اتصال به کانال زنده")

        self._fs_win.run_vlc_action(action, done)

    def _ts_show_freeze_frame(self):
        self._ts_hide_freeze_frame()
        try:
            fs = getattr(self, "_fs_win", None)
            video = getattr(fs, "_video", None) or self.video_widget
            screen = video.screen() or QApplication.primaryScreen()
            pixmap = screen.grabWindow(int(video.winId()))
            if pixmap.isNull():
                return
            overlay = QLabel(fs if fs is not None else video)
            overlay.setPixmap(pixmap.scaled(video.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))
            overlay.setGeometry(video.geometry() if fs is not None else video.rect())
            overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            overlay.show()
            overlay.raise_()
            self._ts_freeze_overlay = overlay
        except Exception:
            self._ts_freeze_overlay = None

    def _ts_hide_freeze_frame(self):
        overlay = getattr(self, "_ts_freeze_overlay", None)
        if overlay is not None:
            try:
                overlay.hide()
                overlay.deleteLater()
            except RuntimeError:
                pass
        self._ts_freeze_overlay = None
