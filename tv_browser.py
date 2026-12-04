"""Living-room browser shell around the existing WebEngine sessions.

Only presentation and explicit navigation are implemented here. Cookies,
WebEngine permissions, stream detection, credentials and user site storage
remain owned by BrowserTab / ParazitPlayer.
"""
from urllib.parse import urlencode, urlsplit
from PyQt6.QtCore import Qt, QEvent, QObject, QUrl, QSize, QTimer, QCoreApplication
from PyQt6 import sip
from PyQt6.QtWidgets import (QApplication, QWidget, QFrame, QVBoxLayout, QHBoxLayout,
    QGridLayout, QScrollArea, QStackedWidget, QLineEdit, QLabel, QPushButton,
    QToolButton, QMenu, QSizePolicy, QAbstractButton, QDialog)
import re

BUTTON = """
QPushButton,QToolButton {background:#223451;color:#eef3ff;border:1px solid #405578;
border-radius:11px;padding:7px 12px;font-size:14px;font-weight:600;}
QPushButton:hover,QToolButton:hover {background:#344a75;border-color:#789dce;}
QPushButton:focus,QToolButton:focus {background:#435a91;border:2px solid #c1d9ff;}
QPushButton:pressed,QToolButton:pressed{background:#50639e;}
QPushButton:checked,QToolButton:checked{background:#3a5186;border-color:#9bbaff;}
QPushButton:disabled,QToolButton:disabled{background:#1b263b;color:#7e8ba6;border-color:#293851;}
"""
FIELD = """QLineEdit{background:#101b31;color:#f2f5ff;border:1px solid #546c9c;
border-radius:14px;padding:10px 14px;font-size:16px;selection-background-color:#5676be;}
QLineEdit:focus{border:2px solid #a2c2ff;}"""
SHELL = """
BrowserTab {background:#111b30;}
QWidget#tvBrowserChrome {background:#172440;border:1px solid #364b6d;border-radius:17px;}
QFrame#tvBrowserHeader {background:#1a2845;border:1px solid #40567c;border-radius:12px;}
QWidget#tvBrowserStart {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #14233e,stop:.55 #191d3d,stop:1 #241c3d);}
QFrame#tvBrowserHero {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #203554,stop:1 #292747);
border:1px solid #586b9b;border-radius:20px;}
QLabel{background:transparent;color:#eaf1ff;border:none;}
QScrollArea{background:transparent;border:none;}
QScrollArea>QWidget>QWidget{background:transparent;}
QScrollBar:vertical{background:#182640;width:8px;}
QScrollBar:horizontal{background:#182640;height:8px;}
QScrollBar::handle{background:#647ba7;border-radius:4px;}
QScrollBar::add-line,QScrollBar::sub-line{width:0;height:0;}
""" + BUTTON + FIELD
MENU = """QMenu{background:#17243f;color:#eef3ff;border:1px solid #6079a6;border-radius:12px;padding:6px;}
QMenu::item{padding:10px 20px 10px 12px;border-radius:8px;}
QMenu::item:selected{background:#405b8b;}
QMenu::item:disabled{color:#8190ac;}"""

def tr(player,en,fa):
    return fa if str(player.config_data.get("settings",{}).get("app_language","en")).lower().startswith("fa") else en

def address(value):
    """Explicit Enter/Go accepts an address, local path, or a search phrase."""
    text=str(value or "").strip()
    if not text:
        return QUrl()
    # Host names, IPs, localhost, user-entered schemes and existing paths stay
    # local navigation. Search only human text / a bare non-host word.
    if (re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:",text)
            or text.startswith(("/", "\\"))
            or re.match(r"^(localhost|[0-9.]+)([:/]|$)",text,re.I)
            or (" " not in text and "." in text)):
        return QUrl.fromUserInput(text)
    return QUrl("https://duckduckgo.com/?"+urlencode({"q":text}))

def caption(text,size=14,color="#becce6",weight=500):
    w=QLabel(text);w.setWordWrap(True)
    w.setStyleSheet(f"QLabel{{font-size:{size}px;font-weight:{weight};color:{color};background:transparent;border:none;}}")
    return w

def button(ui, text, key, callback, *, width=None, height=42):
    b=QPushButton(text);b.setIcon(ui.icon(key));b.setIconSize(QSize(22,22))
    b.setAccessibleName(text or key);b.setToolTip(text or key)
    b.setStyleSheet(BUTTON);b.setMinimumHeight(height)
    b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if width is not None:b.setFixedWidth(width)
    b.clicked.connect(lambda checked=False: callback())
    return b

class RemoteFocus(QObject):
    def __init__(self, owner):
        super().__init__(owner);self.owner=owner
    def watch(self,w):
        w.installEventFilter(self)
    def eventFilter(self,obj,e):
        if e.type()!=QEvent.Type.KeyPress or not isinstance(obj,QAbstractButton):return False
        key=e.key()
        if key in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Select):
            obj.click();return True
        dirs={Qt.Key.Key_Left:(-1,0),Qt.Key.Key_Right:(1,0),Qt.Key.Key_Up:(0,-1),Qt.Key.Key_Down:(0,1)}
        if key not in dirs:return False
        sx,sy=dirs[key];c=obj.mapToGlobal(obj.rect().center());candidates=[]
        for w in self.owner.findChildren(QAbstractButton):
            if w is obj or not w.isVisibleTo(self.owner) or not w.isEnabled():continue
            if w.focusPolicy()==Qt.FocusPolicy.NoFocus:continue
            if not (w.property("tvBrowserButton") or w.property("tvBrowserCard")):continue
            d=w.mapToGlobal(w.rect().center())-c
            primary=d.x()*sx+d.y()*sy
            lateral=abs(d.y() if sx else d.x())
            if primary>3:candidates.append((primary+2.7*lateral,w))
        if candidates:
            selected=min(candidates,key=lambda x:x[0])[1]
            selected.setFocus(Qt.FocusReason.TabFocusReason)
            p=selected.parentWidget()
            while p is not None and p is not self.owner:
                if isinstance(p,QScrollArea):
                    p.ensureWidgetVisible(selected,10,10);break
                p=p.parentWidget()
            return True
        return False

class AddressKeyboard(QDialog):
    def __init__(self,tab,ui,edit):
        super().__init__(tab)
        self.setWindowTitle(tr(tab._player,"On-screen keyboard","صفحه‌کلید تلویزیون"))
        self.setWindowIcon(ui.brand_icon());self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Dialog|Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet("QDialog{background:#182640;border:1px solid #758fbd;border-radius:19px;}"+BUTTON+FIELD)
        self.edit=edit
        body=QVBoxLayout(self);body.setContentsMargins(18,18,18,18);body.setSpacing(10)
        body.addWidget(caption(self.windowTitle(),22,"#eff5ff",650))
        self.input=QLineEdit(edit.text());self.input.setMinimumHeight(48);body.addWidget(self.input)
        self.input.returnPressed.connect(self.accept)
        self.grid=QGridLayout();self.grid.setSpacing(5);body.addLayout(self.grid)
        self.fa=False;self.upper=False;self._ui=ui
        footer=QHBoxLayout();body.addLayout(footer)
        footer.addWidget(button(ui,"FA / EN","language",self.switch))
        footer.addWidget(button(ui,"Shift","up",self.shift))
        footer.addWidget(button(ui,"Space","keyboard",lambda:self.input.insert(" ")),1)
        footer.addWidget(button(ui,tr(tab._player,"Backspace","پاک کردن"),"back",self.input.backspace))
        footer.addWidget(button(ui,tr(tab._player,"Clear","حذف متن"),"trash",self.input.clear))
        footer.addWidget(button(ui,tr(tab._player,"Cancel","لغو"),"close",self.reject))
        footer.addWidget(button(ui,tr(tab._player,"Go","برو"),"right",self.accept))
        self.keys=RemoteFocus(self)
        for b in self.findChildren(QPushButton):b.setProperty("tvBrowserButton",True);self.keys.watch(b)
        self.rebuild()
        self.resize(min(900,tab.screen().availableGeometry().width()-24),420)
    def rebuild(self):
        while self.grid.count():
            w=self.grid.takeAt(0).widget()
            if w is not None:w.hide();w.deleteLater()
        rows=("1234567890","qwertyuiop","asdfghjkl","zxcvbnm./:-@_") if not self.fa else (
            "1234567890","ضصثقفغعهخحج","شسیبلاتنمکگ","ظطزرژدئو./")
        for y,row in enumerate(rows):
            for x,ch in enumerate(row):
                value=ch.upper() if self.upper else ch
                b=QPushButton(value);b.setMinimumSize(40,40);b.setStyleSheet(BUTTON)
                b.setProperty("tvBrowserButton",True);b.setAccessibleName(value)
                b.clicked.connect(lambda checked=False,v=value:self.input.insert(v))
                self.keys.watch(b);self.grid.addWidget(b,y,x)
    def switch(self):self.fa=not self.fa;self.rebuild()
    def shift(self):self.upper=not self.upper;self.rebuild()
    def accept(self):
        self.edit.setText(self.input.text())
        super().accept()

class TVStartPage(QWidget):
    def __init__(self,tab,ui):
        super().__init__(tab);self.tab=tab;self.ui=ui
        self.setObjectName("tvBrowserStart")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
        root=QVBoxLayout(self);root.setContentsMargins(22,20,22,20)
        scroll=QScrollArea();scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);root.addWidget(scroll)
        body=QWidget();layout=QVBoxLayout(body);layout.setContentsMargins(0,0,8,0);layout.setSpacing(18)
        hero=QFrame();hero.setObjectName("tvBrowserHero")
        hl=QVBoxLayout(hero);hl.setContentsMargins(25,24,25,24);hl.setSpacing(12)
        top=QHBoxLayout()
        ico=QLabel();ico.setPixmap(ui.icon("web","#9cbfff",96).pixmap(60,60));ico.setFixedSize(66,66)
        top.addWidget(ico)
        words=QVBoxLayout()
        words.addWidget(caption(tr(tab._player,"TV Browser","مرورگر تلویزیون"),32,"#f3f5ff",750))
        words.addWidget(caption(tr(tab._player,"Browse the web from your television.","وب‌گردی با رابط تلویزیونی."),15))
        top.addLayout(words,1);hl.addLayout(top)
        controls=QHBoxLayout();self.entry=QLineEdit();self.entry.setStyleSheet(FIELD);self.entry.setMinimumHeight(50)
        self.entry.setPlaceholderText(tr(tab._player,"Search the web or enter an address","جستجو در وب یا ورود نشانی"))
        self.entry.returnPressed.connect(self.go);controls.addWidget(self.entry,1)
        controls.addWidget(button(ui,"","keyboard",lambda:AddressKeyboard(tab,ui,self.entry).exec(),width=48,height=50))
        controls.addWidget(button(ui,tr(tab._player,"Go","برو"),"right",self.go,height=50))
        hl.addLayout(controls);layout.addWidget(hero)
        head=QHBoxLayout();head.addWidget(caption(tr(tab._player,"Saved websites","وب‌سایت‌های ذخیره‌شده"),22,"#f0f3ff",650));head.addStretch(1)
        head.addWidget(button(ui,tr(tab._player,"Add website","افزودن سایت"),"plus",tab._player._add_browser_site))
        layout.addLayout(head)
        self.cards=QGridLayout();self.cards.setSpacing(12);layout.addLayout(self.cards)
        self.empty=caption(tr(tab._player,"Save websites for quick access. You can also browse directly using the address above.","برای دسترسی سریع سایت اضافه کنید؛ بدون افزودن سایت هم می‌توانید مرور کنید."))
        layout.addWidget(self.empty)
        layout.addStretch(1);scroll.setWidget(body)
        self._sites=[];self._columns=0
        self.refresh([])
        for b in self.findChildren(QAbstractButton):
            b.setProperty("tvBrowserButton",True)
            tab._tv_browser_focus.watch(b)
    def go(self):
        value=self.entry.text().strip()
        if value:
            self.tab.url_bar.setText(value)
            self.tab._navigate_address()
    def refresh(self,sites):
        self._sites=list(sites);self._columns=0
        self.reflow()
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,"cards"):self.reflow()
    def reflow(self):
        columns=max(1,min(5,(self.width()-65)//205))
        if columns==self._columns:return
        self._columns=columns
        while self.cards.count():
            w=self.cards.takeAt(0).widget()
            if w is not None:w.hide();w.deleteLater()
        for i,site in enumerate(self._sites):
            title=str(site.get("label") or site.get("url") or "Website")
            b=QToolButton();b.setText(title)
            b.setIcon(self.ui.icon("web",["#9cbfff","#9fe6d5","#c9b0ff","#f6c08a"][i%4],96))
            b.setIconSize(QSize(42,42));b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setMinimumHeight(108);b.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
            b.setStyleSheet(BUTTON+"QToolButton{background:#223252;border-radius:16px;font-size:15px;}")
            b.setAccessibleName(title);b.setToolTip(title);b.setProperty("tvBrowserCard",True)
            b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            b.clicked.connect(lambda checked=False,index=i:self.tab._player._open_browser_site(index))
            self.tab._tv_browser_focus.watch(b);self.cards.addWidget(b,i//columns,i%columns)
        for i in range(columns):self.cards.setColumnStretch(i,1)
        self.empty.setVisible(not self._sites)

def polish(tab,ui,buttons):
    """Rebuild the chrome; retain every original button and its connection."""
    tab.setProperty("tvSurfaceManaged",True)
    tab.setStyleSheet(SHELL)
    tab._tv_browser_focus=RemoteFocus(tab)
    tab._tv_browser_buttons=buttons
    tab._tv_reader=False
    nav=tab._nav_bar;nav.setObjectName("tvBrowserChrome")
    nav.setFixedHeight(64)
    nav.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
    nav.setStyleSheet("QWidget#tvBrowserChrome{background:#172440;border:1px solid #40567c;border-radius:14px;}")
    nl=tab._nl
    while nl.count():
        item=nl.takeAt(0)
        if item.widget() is not None:item.widget().hide()
    nl.setContentsMargins(10,8,10,8);nl.setSpacing(6)
    def use(attr,key,accessible,visible=True):
        w=buttons[attr]
        w.setText("");w.setIcon(ui.icon(key));w.setIconSize(QSize(22,22));w.setFixedSize(44,44)
        w.setStyleSheet(BUTTON+"QPushButton{padding:0;}")
        w.setAccessibleName(accessible);w.setToolTip(accessible)
        w.setFocusPolicy(Qt.FocusPolicy.StrongFocus);w.setProperty("tvBrowserButton",True)
        tab._tv_browser_focus.watch(w)
        if visible:nl.addWidget(w);w.show()
        return w
    loc=lambda en,fa:tr(tab._player,en,fa)
    home=button(ui,"","home",lambda:tab._player._open_browser_home(),width=44,height=44)
    home.setAccessibleName(loc("Browser home","خانه مرورگر"));nl.addWidget(home)
    use("back","back",loc("Previous page","صفحه قبل"))
    use("forward","right",loc("Next page","صفحه بعد"))
    use("refresh","refresh",loc("Reload page","بارگذاری مجدد"))
    use("stop","stop",loc("Stop loading","توقف بارگذاری"))
    tab.url_bar.setMinimumWidth(90);tab.url_bar.setMinimumHeight(44);tab.url_bar.setStyleSheet(FIELD)
    tab.url_bar.setPlaceholderText(loc("Address or search","نشانی یا جستجو"));nl.addWidget(tab.url_bar,1);tab.url_bar.show()
    kb=button(ui,"","keyboard",lambda:AddressKeyboard(tab,ui,tab.url_bar).exec(),width=44,height=44)
    kb.setAccessibleName(loc("On-screen keyboard","صفحه‌کلید"));nl.addWidget(kb)
    go=button(ui,"","right",tab._navigate_address,width=44,height=44);go.setAccessibleName(loc("Go","برو"));nl.addWidget(go)
    for attr,key,label in (("home","home",loc("Saved site home","خانه سایت")),("hard","refresh",loc("Reload without cache","بارگذاری بدون کش")),("credentials","key",loc("Saved credentials","اطلاعات ورود")),("tv","tv",loc("Live TV","تلویزیون")),("fullscreen","fullscreen",loc("Theatre mode","حالت سینمایی")),("sblock","shield",loc("Ad blocker","مسدودکننده تبلیغات")),("play","play",loc("Play in VLC","پخش با VLC"))):
        use(attr,key,label,False)
    # Controls with backend state remain the original objects. The menu opens
    # real commands instead of duplicating their implementation.
    play=buttons["play"];play.setFixedSize(46,44);play.setStyleSheet(BUTTON+"QPushButton{background:#315c67;padding:0;}")
    nl.addWidget(play);play.show()
    more=QPushButton();more.setIcon(ui.icon("more"));more.setIconSize(QSize(24,24));more.setFixedSize(44,44);more.setStyleSheet(BUTTON)
    more.setAccessibleName(loc("Browser tools","ابزارهای مرورگر"));nl.addWidget(more)
    tab._tv_more_button=more
    def open_menu():
        menu=QMenu(more);menu.setStyleSheet(MENU)
        for attr,key in (("home","home"),("hard","refresh"),("credentials","key"),("sblock","shield"),("fullscreen","fullscreen"),("tv","tv")):
            w=buttons[attr];action=menu.addAction(ui.icon(key),w.accessibleName())
            action.setEnabled(w.isEnabled());action.triggered.connect(w.click)
        menu.addSeparator()
        for title,key,cb in (
            (loc("Bookmark current page","ذخیره صفحه فعلی"),"bookmark_add",lambda:tab._player._add_browser_site(tab.view.url().toString(),tab.view.title(),True)),
            (loc("Zoom in","بزرگ‌نمایی"),"plus",lambda:tab.view.setZoomFactor(min(2.5,tab.view.zoomFactor()+.15))),
            (loc("Zoom out","کوچک‌نمایی"),"minus",lambda:tab.view.setZoomFactor(max(.5,tab.view.zoomFactor()-.15))),
            (loc("Reset zoom","اندازه اصلی"),"restore",lambda:tab.view.setZoomFactor(1.0))):
            a=menu.addAction(ui.icon(key),title);a.triggered.connect(cb)
        menu.exec(more.mapToGlobal(more.rect().bottomLeft()))
    more.clicked.connect(open_menu)
    for b in (home,kb,go,more):b.setProperty("tvBrowserButton",True);tab._tv_browser_focus.watch(b)
    strip=tab._site_strip_scroll;strip.setFixedHeight(57);strip.setStyleSheet("QScrollArea{background:#15223b;border:none;border-radius:12px;}")
    tab._site_strip_layout.setContentsMargins(5,5,5,5);tab._site_strip_layout.setSpacing(8)
    tab._load_progress.setFixedHeight(3)
    tab._load_progress.setStyleSheet("QProgressBar{border:0;background:#203253;}QProgressBar::chunk{background:#85b2ff;}")
    tab._fail_bar.setStyleSheet("QWidget{background:#402b43;border-radius:10px;color:#ffdddd;}")
    lay=tab.layout();lay.setContentsMargins(10,9,10,10);lay.setSpacing(6)
    lay.removeWidget(tab.view)
    pages=QStackedWidget(tab);tab._tv_browser_pages=pages
    pages.addWidget(tab.view)
    tab._tv_start=TVStartPage(tab,ui);pages.addWidget(tab._tv_start)
    lay.addWidget(pages,1)
    if getattr(tab,"_site_key","")=="__tv_start__":
        show_start(tab)
    else:pages.setCurrentWidget(tab.view)
    tab._fs_exit_btn.setStyleSheet(BUTTON)
    tab._fs_exit_btn.setText(loc("Exit theatre mode","خروج از حالت سینمایی"))
    def exit_view():
        if getattr(tab,"_video_native_fs",False):
            tab.view.page().runJavaScript("if(document.fullscreenElement) document.exitFullscreen()")
            if tab._player.isFullScreen():tab._player.toggle_fullscreen()
        else:toggle_reader(tab,False)
    try:tab._fs_exit_btn.clicked.disconnect()
    except (TypeError,RuntimeError):pass
    tab._fs_exit_btn.clicked.connect(exit_view)
    tab._fs_exit_btn.adjustSize()
    tab._tv_browser_focus.watch(tab._fs_exit_btn)
    tab._fs_exit_btn.setProperty("tvBrowserButton",True)
    try:buttons["fullscreen"].clicked.disconnect()
    except (TypeError,RuntimeError):pass
    buttons["fullscreen"].clicked.connect(lambda:toggle_reader(tab,not tab._tv_reader))

def show_start(tab):
    tab._tv_browser_pages.setCurrentWidget(tab._tv_start)
    tab._site_strip_scroll.hide()
    tab._wd.stop()
    tab._fail_bar.hide()
    tab._load_progress.hide()
    tab._tv_start.entry.setFocus(Qt.FocusReason.OtherFocusReason)

def show_page(tab):
    if hasattr(tab,"_tv_browser_pages"):
        tab._tv_browser_pages.setCurrentWidget(tab.view)
        tab._site_strip_scroll.setVisible(not tab._tv_reader and not getattr(tab,"_video_native_fs",False))

def toggle_reader(tab,on):
    tab._tv_reader=bool(on)
    if on:show_page(tab)
    tab._nav_bar.setVisible(not on)
    tab._site_strip_scroll.setVisible(not on and tab._tv_browser_pages.currentWidget() is tab.view)
    tab._fs_exit_btn.setVisible(on)
    if on:
        tab._reposition_fs_button()
        tab._fs_exit_btn.raise_()
    else:tab._fs_exit_btn.hide()

def refresh_sites(tab,sites):
    if hasattr(tab,"_tv_start"):tab._tv_start.refresh(sites)
    for card in getattr(tab,"_strip_cards",[]):
        active=card._card_idx<len(sites) and sites[card._card_idx].get("key")==tab._site_key
        card.setStyleSheet("QWidget{background:"+("#334a78" if active else "#202f4d")+
            ";border:1px solid "+("#8daff4" if active else "#435a7a")+";border-radius:12px;}")
        card._default_ss=card.styleSheet()
        card.setMinimumHeight(42)
        for b in card.findChildren(QAbstractButton):
            b.setMinimumHeight(36);b.setStyleSheet(BUTTON+"QPushButton{background:transparent;border:none;padding:4px 10px;}")
            b.setProperty("tvBrowserButton",True);tab._tv_browser_focus.watch(b)
    for i in range(tab._site_strip_layout.count()):
        w=tab._site_strip_layout.itemAt(i).widget()
        if isinstance(w,QPushButton):
            w.setText(tr(tab._player,"Add website","افزودن سایت"));w.setIcon(tab._tv_start.ui.icon("plus"))
            w.setMinimumHeight(39);w.setStyleSheet(BUTTON)
            w.setProperty("tvBrowserButton",True);tab._tv_browser_focus.watch(w)

def dispose(tab):
    """Stop a single WebEngine session, releasing its page before its profile."""
    if getattr(tab,"_tv_disposed",False):
        return
    tab._tv_disposed=True
    for name in ("_wd","_load_progress_fade"):
        obj=getattr(tab,name,None)
        if obj is not None:obj.stop()
    try:
        tab.reset_stream_detection(arm=False)
        popup=getattr(tab,"_sblock_popup",None)
        if popup is not None:popup.hide()
        view=getattr(tab,"view",None)
        profile=getattr(tab,"_profile",None)
        if profile is not None and not sip.isdeleted(profile):
            profile.setUrlRequestInterceptor(None)
        if view is not None and not sip.isdeleted(view):
            view.stop()
            page=view.page()
            # Prevent asynchronous browser callbacks during shutdown.
            for signal in (view.urlChanged,view.loadStarted,view.loadProgress,view.loadFinished):
                try:signal.disconnect()
                except (TypeError,RuntimeError):pass
            sip.delete(view)
            if page is not None and not sip.isdeleted(page):sip.delete(page)
        if profile is not None and not sip.isdeleted(profile):sip.delete(profile)
    except RuntimeError:
        pass

def dispose_player(player):
    for tab in [*getattr(player,"_browser_panels",[]),getattr(player,"_browser_start",None)]:
        if tab is not None and hasattr(tab,"_profile"):
            dispose(tab)
    player._browser_start=None
    player._browser_panels=[]
