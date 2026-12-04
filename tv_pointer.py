"""Pointer-driven overlay lifetime and reliable frameless window dragging."""
from PyQt6.QtCore import Qt, QObject, QEvent, QTimer, QPoint, QRect
from PyQt6.QtGui import QCursor, QGuiApplication
from PyQt6.QtWidgets import QApplication, QWidget, QLabel, QSizePolicy

class PointerReveal(QObject):
    def __init__(self,window,button,handle=None,idle_ms=3000):
        super().__init__(window)
        self.window=window;self.button=button;self.handle=handle
        self.idle_ms=idle_ms
        self.last=QCursor.pos()
        self.timer=QTimer(self);self.timer.setInterval(80);self.timer.timeout.connect(self.poll)
        self.hide_timer=QTimer(self);self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.expire)
        window.installEventFilter(self)
        self.hide()
    def hide(self):
        self.hide_timer.stop()
        self.button.hide()
        if self.handle is not None:self.handle.hide()
    def reveal(self):
        if not self.window.isVisible() or self.window.isMinimized():return
        self.button.show();self.button.raise_()
        if self.handle is not None:
            self.place_handle()
            self.handle.setVisible(not self.window.isFullScreen())
            if self.handle.isVisible():self.handle.raise_()
        self.hide_timer.start(self.idle_ms)
    def place_handle(self):
        if self.handle is not None:
            self.handle.move(max(0,(self.window.width()-self.handle.width())//2),16)
    def expire(self):
        if self.button.isDown() or (self.handle is not None and
                getattr(getattr(self.handle,"_tv_drag",None),"active",False)):
            self.hide_timer.start(250);return
        self.hide()
    def poll(self):
        pos=QCursor.pos()
        moved=pos!=self.last
        self.last=pos
        if not self.window.isVisible() or self.window.isMinimized():
            self.hide();self.timer.stop();return
        if not self.window.rect().contains(self.window.mapFromGlobal(pos)):
            return
        if moved:
            target=QApplication.widgetAt(pos)
            if self.window.isActiveWindow() or (target is not None and target.window() is self.window):
                self.reveal()
    def eventFilter(self,obj,event):
        if obj is self.window:
            et=event.type()
            if et==QEvent.Type.Show:
                self.last=QCursor.pos()
                self.timer.start()
                self.reveal()
            elif et in (QEvent.Type.Hide,QEvent.Type.Close):
                self.timer.stop();self.hide()
            elif et==QEvent.Type.WindowStateChange:
                if self.window.isMinimized():self.timer.stop();self.hide()
                else:
                    self.timer.start()
                    if not self.button.isHidden():self.reveal()
            elif et==QEvent.Type.Resize:
                self.place_handle()
        return False

class WindowDrag(QObject):
    """Use Qt's native move where possible; preserve the anchor if it fails."""
    def __init__(self,header,window,allow_restore=True,native_move=True):
        super().__init__(header)
        self.header=header;self.window=window;self.allow_restore=allow_restore
        self.native_move=native_move
        self.active=False;self.moving=False;self.start=QPoint();self.offset=QPoint()
        for w in [header,*header.findChildren(QLabel)]:
            w.installEventFilter(self)
    def _maximized(self):
        w=self.window
        check=getattr(w,"_is_effectively_maximized",None)
        return bool(check() if callable(check) else w.isMaximized())
    def _restore(self,pos):
        w=self.window
        old=w.frameGeometry()
        fraction=max(.05,min(.95,self.offset.x()/max(1,old.width())))
        screen=QGuiApplication.screenAt(pos) or w.screen()
        avail=screen.availableGeometry()
        g=getattr(w,"_pre_max_geom",None) or getattr(w,"_last_normal_geom",None) or w.normalGeometry()
        if not g.isValid() or g.width()>=avail.width() or g.height()>=avail.height():
            g=QRect(0,0,int(avail.width()*.75),int(avail.height()*.75))
        width=max(w.minimumWidth(),min(g.width(),avail.width()))
        height=max(w.minimumHeight(),min(g.height(),avail.height()))
        self.offset=QPoint(int(width*fraction),min(40,max(8,self.offset.y())))
        if hasattr(w,"_restoring_programmatically"):w._restoring_programmatically=True
        if hasattr(w,"_main_fs_state"):w._main_fs_state=False
        w.showNormal()
        w.setGeometry(pos.x()-self.offset.x(),pos.y()-self.offset.y(),width,height)
        if hasattr(w,"_restoring_programmatically"):
            QTimer.singleShot(200,lambda:setattr(w,"_restoring_programmatically",False))
    def eventFilter(self,obj,event):
        w=self.window;et=event.type()
        if et==QEvent.Type.MouseButtonDblClick and event.button()==Qt.MouseButton.LeftButton:
            self.active=self.moving=False
            if self.allow_restore and not w.isFullScreen():
                title=getattr(w,"title_bar",None)
                if title is not None:title.toggle_max();return True
            return False
        if et==QEvent.Type.MouseButtonPress and event.button()==Qt.MouseButton.LeftButton:
            if w.isFullScreen() or (not self.allow_restore and self._maximized()):return False
            self.start=event.globalPosition().toPoint()
            self.offset=self.start-w.frameGeometry().topLeft()
            self.active=True;self.moving=False
            return True
        if et==QEvent.Type.MouseMove and self.active:
            if not event.buttons()&Qt.MouseButton.LeftButton:
                self.active=self.moving=False;return False
            pos=event.globalPosition().toPoint()
            if not self.moving:
                if (pos-self.start).manhattanLength()<QApplication.startDragDistance():return True
                self.moving=True
                if self._maximized() and self.allow_restore:self._restore(pos)
                wh=w.windowHandle()
                if self.native_move and wh is not None and wh.startSystemMove():
                    self.active=self.moving=False;return True
            w.move(pos-self.offset)
            return True
        if et==QEvent.Type.MouseButtonRelease and event.button()==Qt.MouseButton.LeftButton and self.active:
            self.active=self.moving=False
            return True
        return False

def install_drag(header,window,allow_restore=True):
    header._tv_drag=WindowDrag(header,window,allow_restore)
    return header._tv_drag

def install_back_reveal(window,button,handle=None):
    if button.parentWidget() is not window:
        policy=button.sizePolicy();policy.setRetainSizeWhenHidden(True);button.setSizePolicy(policy)
    window._tv_back_reveal=PointerReveal(window,button,handle)
    return window._tv_back_reveal
