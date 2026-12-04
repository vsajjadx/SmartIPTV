"""Only fullscreen media presentation may own the Windows taskbar.

No desktop state changes on startup, for video wallpaper, for the browser's
normal browsing surface, or while the application is minimized/in the tray.
"""
from PyQt6.QtCore import QObject, QTimer, QEvent
from PyQt6.QtWidgets import QApplication


def browser_video_fullscreen(player):
    stack = getattr(player, "right_stack", None)
    if stack is None or not player.isVisible():
        return False
    tab = stack.currentWidget()
    return bool(tab is not None and tab.isVisible() and
                getattr(tab, "_video_native_fs", False))


def wants_hidden(player, owned=False):
    mini = getattr(player, "_mini_player", None)
    if mini is not None and mini.isVisible():
        return False
    fs = getattr(player, "_fs_win", None)
    if fs is not None and fs.isVisible() and not fs.isMinimized() and fs.isFullScreen():
        mp = getattr(fs, "_mp", None)
        if mp is not None:
            try:
                # A merely requested fullscreen window, error page, or empty
                # opening window must not claim the taskbar.
                state = str(mp.get_state()).rsplit(".", 1)[-1]
                if state in ("Playing", "Paused", "Buffering") and mp.has_vout():
                    return True
                # Once the player owns fullscreen, decoder restarts caused by
                # an in-session timeshift seek must not flash the taskbar.
                pending = bool(getattr(player, "_ts_seeking", False) or
                               getattr(fs, "_vlc_action_callbacks", {}))
                if owned and state not in ("Error","Ended") and (
                        state in ("Opening","Playing","Paused","Buffering") or pending):
                    return True
            except (AttributeError, RuntimeError, OSError):
                pass
    return bool(player.isFullScreen() and not player.isMinimized()
                and browser_video_fullscreen(player))


class TaskbarPolicy(QObject):
    def __init__(self, player, hide, show):
        super().__init__(player)
        self.player = player
        self.hide = hide
        self.show = show
        self.hidden = False
        self.closed = False
        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.sync)
        self.timer.start()
        player.installEventFilter(self)
        fs = getattr(player, "_fs_win", None)
        if fs is not None:
            fs.installEventFilter(self)
        QApplication.instance().aboutToQuit.connect(self.close)
        # Reclaim taskbar visibility left behind by a previous legacy build.
        show()

    def sync(self):
        if self.closed:
            return
        desired = wants_hidden(self.player, self.hidden)
        if desired != self.hidden:
            self.hidden = desired
            (self.hide if desired else self.show)()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide,
                            QEvent.Type.WindowStateChange, QEvent.Type.Close):
            QTimer.singleShot(0, self.sync)
        return False

    def close(self):
        if not self.closed:
            self.closed = True
            self.timer.stop()
            if self.hidden:
                self.show()
                self.hidden = False
