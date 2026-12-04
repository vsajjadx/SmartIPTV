"""SmartIPTV's television-first presentation layer. Playback remains in SmartIPTV.py."""
from datetime import datetime
import math
import os
import re
import weakref
from PyQt6.QtCore import Qt, QObject, QEvent, QTimer, QSize, QRectF, QPointF, QByteArray
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QLinearGradient, QRadialGradient, QPainterPath
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QToolButton, QLineEdit,
    QVBoxLayout, QHBoxLayout, QGridLayout, QScrollArea, QSizePolicy, QAbstractButton,
    QListWidget, QMessageBox, QApplication)

GRADIENT = """HomeMenuWidget {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 #0b142d,stop:0.36 #171848,stop:0.72 #101d3c,stop:1 #22153c);}"""
BTN = """QPushButton,QToolButton {background:rgba(38,49,82,175);color:#f3f5ff;
    border:1px solid rgba(151,173,255,75);border-radius:12px;padding:8px 12px;
    font:600 14px 'Segoe UI';}
    QPushButton:hover,QToolButton:hover {background:#354574;border-color:#76b9ff;}
    QPushButton:focus,QToolButton:focus {background:#343e7d;border:2px solid #b1c6ff;}
    QPushButton:pressed,QToolButton:pressed {background:#4b4b98;}
    QPushButton:checked,QToolButton:checked {background:#2c4894;border-color:#80bdff;}"""
SEARCH = """QLineEdit{background:#19243e;color:#f4f5ff;border:1px solid #506598;
    border-radius:12px;padding:9px 14px;font:15px 'Segoe UI';}
    QLineEdit:focus{border:2px solid #8fc5ff;}"""
GRID = """QListWidget{background:transparent;color:#f4f6ff;border:none;outline:none;padding:6px;}
    QListWidget::item{background:rgba(40,52,87,180);border:1px solid #39466b;
    border-radius:14px;padding:8px;margin:3px;color:#f4f6ff;}
    QListWidget::item:hover{background:#303e69;border-color:#76b9ff;}
    QListWidget::item:selected{background:#394783;border:2px solid #9faeff;color:white;}
    QListWidget::item:focus{border:2px solid #aebeff;}"""
PANEL = """QWidget#tvRail{background:rgba(26,38,72,200);border:1px solid #485584;
    border-radius:20px;} QWidget#tvHero{background:transparent;} QLabel{background:transparent;
    border:none;color:#f3f5ff;} QScrollArea{background:transparent;border:none;}
    QScrollArea>QWidget>QWidget{background:transparent;}
    QScrollBar:vertical{background:transparent;width:7px;}
    QScrollBar::handle:vertical{background:#536495;border-radius:3px;min-height:30px;}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}"""
ICONS = {
    "home": '<path d="M3 11 12 3l9 8v10h-6v-6H9v6H3z"/>',
    "tv": '<rect x="3" y="7" width="18" height="13" rx="3"/><path d="m8 3 4 4 4-4M9 23h6"/>',
    "vod": '<path d="M9 5v14l11-7z"/>',
    "series": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m8 2 4 3 4-3M8 22h8"/>',
    "guide": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18M8 14h2m4 0h2m-8 3h2m4 0h2"/>',
    "fav": '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1L12 21l7.8-7.6 1-1a5.5 5.5 0 0 0 0-7.8z"/>',
    "accounts": '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a7 7 0 0 1 7-7h2a7 7 0 0 1 7 7v2"/>',
    "storage": '<path d="M3 6h7l2 3h9v12H3z"/>',
    "web": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c6 6 6 12 0 18M12 3c-6 6-6 12 0 18"/>',
    "history": '<path d="M3 12a9 9 0 1 1 3 7M3 5v7h7M12 7v5l4 2"/>',
    "record": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4" fill="currentColor"/>',
    "settings": '<path d="M9 3h6l1 3 3 1 2 5-2 5-3 1-1 3H9l-1-3-3-1-2-5 2-5 3-1z"/><circle cx="12" cy="12" r="3"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
    "back": '<path d="m14 5-7 7 7 7M7 12h14"/>',
    "play": '<path d="M8 4v16l13-8z"/>',
    "link": '<path d="m10 14 4-4M8 16l-2 2a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0m4 0 2-2a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0"/>',
}
LABELS = {
    "home": ("Home","خانه"), "tv": ("Live TV","پخش زنده"), "vod": ("Movies","فیلم"),
    "series": ("Series","سریال"), "guide": ("TV Guide","راهنمای برنامه"),
    "fav": ("Favorites","علاقه‌مندی‌ها"), "accounts": ("Playlists","لیست پخش"),
    "storage": ("Library","فایل‌های محلی"), "web": ("Browser","مرورگر"),
    "history": ("Recently watched","اخیراً تماشا شده"), "record": ("Recordings","ضبط‌ها"),
    "settings": ("Settings","تنظیمات"), "search": ("Search","جستجو"),
    "back": ("Back","بازگشت"),
}
COLORS = {"tv":("#fa7ea6","#623581"),"vod":("#adabff","#35386e"),
          "series":("#79cfff","#194f7a"),"storage":("#67e0ce","#22565b"),
          "web":("#f4cd76","#5c4a49"),"guide":("#aab8ff","#424580"),
          "record":("#ff8695","#55304e"),"accounts":("#99c8ff","#314a75"),
          "fav":("#f4b0d7","#624067")}
def lang_text(player, en, fa):
    lang = player.config_data.get("settings",{}).get("app_language","en")
    return fa if str(lang).lower().split("-")[0] in ("fa","persian") else en

def name(player,key):
    return lang_text(player,*LABELS.get(key,(key,key)))

def icon(key,color="#dfe7ff",size=48):
    body = ICONS.get(key,ICONS["play"]).replace("currentColor",color)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
           '<g fill="none" stroke="'+color+'" stroke-width="1.7" stroke-linecap="round" '
           'stroke-linejoin="round">'+body+'</g></svg>')
    px=QPixmap(size,size); px.fill(Qt.GlobalColor.transparent)
    renderer=QSvgRenderer(QByteArray(svg.encode("utf-8")))
    p=QPainter(px); renderer.render(p); p.end()
    return QIcon(px)

def button(text, cb, key=None, size=34):
    b=QPushButton(text); b.setStyleSheet(BTN); b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setMinimumHeight(size); b.clicked.connect(lambda checked=False: cb())
    if key: b.setIcon(icon(key,size=32)); b.setIconSize(QSize(21,21))
    b.setAccessibleName(text); return b

def label(text, size=16, color="#eaf0ff", weight=500):
    w=QLabel(text); w.setStyleSheet(f"background:transparent;border:none;color:{color};font:{weight} {size}px 'Segoe UI';")
    return w

def clear(layout):
    while layout.count():
        it=layout.takeAt(0)
        if it.widget(): it.widget().hide(); it.widget().deleteLater()
        elif it.layout(): clear(it.layout())

class ScenicHero(QWidget):
    """Resolution-independent original landscape illustration; no downloaded mock assets."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setMinimumSize(180,130)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()); p.save()
        clip=QPainterPath(); clip.addRoundedRect(r.adjusted(1,1,-1,-1),17,17); p.setClipPath(clip)
        w,h=r.width(),r.height()
        grad=QLinearGradient(0,0,w,h); grad.setColorAt(0,QColor("#14274e"));grad.setColorAt(.55,QColor("#492c78"));grad.setColorAt(1,QColor("#121d43")); p.fillRect(r,grad)
        halo=QRadialGradient(QPointF(w*.61,h*.25),max(w*.55,h*.7));halo.setColorAt(0,QColor("#dc81dc"));halo.setColorAt(.28,QColor("#9a54c3"));halo.setColorAt(1,QColor(70,50,136,0));p.fillRect(r,halo)
        for pts, color in [
            ([(0,.8),(.13,.5),(.24,.62),(.4,.25),(.52,.49),(.64,.13),(.82,.56),(1,.31),(1,1),(0,1)],"#263963"),
            ([(0,.9),(.18,.65),(.33,.8),(.49,.51),(.62,.67),(.75,.35),(1,.76),(1,1),(0,1)],"#151d3d"),
            ([(.53,.39),(.64,.13),(.72,.36),(.65,.30),(.62,.34),(.60,.28)],"#d5d9fa"),
            ([(.33,.40),(.40,.25),(.47,.37),(.40,.34)],"#adbbdf"),
        ]:
            path=QPainterPath(QPointF(pts[0][0]*w,pts[0][1]*h))
            for x,y in pts[1:]: path.lineTo(x*w,y*h)
            path.closeSubpath();p.fillPath(path,QColor(color))
        p.restore()
        p.setPen(QColor(132,166,255,140));p.drawRoundedRect(r.adjusted(.5,.5,-.5,-.5),17,17)
        p.end()

class NavKeys(QObject):
    def __init__(self,home):
        super().__init__(home); self.home=home
    def watch(self,w):
        w.installEventFilter(self); return w
    def eventFilter(self,obj,e):
        if e.type()!=QEvent.Type.KeyPress: return False
        key=e.key()
        if key in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Select):
            if isinstance(obj,QAbstractButton): obj.click();return True
            return False
        directions={Qt.Key.Key_Left:(-1,0),Qt.Key.Key_Right:(1,0),Qt.Key.Key_Up:(0,-1),Qt.Key.Key_Down:(0,1)}
        if key not in directions:return False
        if not isinstance(obj,QAbstractButton):return False
        sx,sy=directions[key]; c=obj.mapToGlobal(obj.rect().center()); options=[]
        for other in self.home.findChildren(QAbstractButton):
            if other is obj or not other.isVisible() or not other.isEnabled() or other.focusPolicy()==Qt.FocusPolicy.NoFocus:continue
            d=other.mapToGlobal(other.rect().center())-c
            primary=d.x()*sx+d.y()*sy
            if primary<=8:continue
            lateral=abs(d.y() if sx else d.x())
            options.append((primary+2.6*lateral,other))
        if options:
            best=min(options,key=lambda x:x[0])[1]
            best.setFocus(Qt.FocusReason.TabFocusReason)
            # The navigation root can be the foreground shell, a dialog, or a
            # rail. Discover the actual scroll area instead of assuming it is
            # stored on that root (the home foreground never had _tv_scroll).
            ancestor=best.parentWidget()
            while ancestor is not None:
                if isinstance(ancestor,QScrollArea):
                    ancestor.ensureWidgetVisible(best,20,20)
                ancestor=ancestor.parentWidget()
        return True

class GridKeys(QObject):
    def eventFilter(self,obj,e):
        if e.type()==QEvent.Type.KeyPress and e.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Select):
            if isinstance(obj,QListWidget) and obj.currentItem():
                obj.itemClicked.emit(obj.currentItem());return True
        return False

class LibraryKeys(QObject):
    """Directional focus transitions between TV rails, search and item grids."""
    def __init__(self,player):
        super().__init__(player);self.player=player
    def _active_nav(self):
        buttons=getattr(self.player,"_tv_library_nav",{})
        return next((b for b in buttons.values() if b.isChecked()),buttons.get("tv"))
    def _content(self):
        p=self.player;stack=getattr(p,"left_stack",None)
        if stack is not None and stack.currentIndex()==2:return getattr(p,"_folder_list_movie",None)
        return p.lists.get(p.get_current_tid())
    @staticmethod
    def _focus(view):
        if view is None or not view.isVisible() or not view.isEnabled():return False
        view.setFocus(Qt.FocusReason.TabFocusReason)
        if isinstance(view,QListWidget):
            item=view.currentItem()
            if item is None or item.isHidden():
                for row in range(view.count()):
                    if not view.item(row).isHidden():view.setCurrentRow(row);break
            if view.currentItem() is not None:view.scrollToItem(view.currentItem())
        return True
    def eventFilter(self,obj,event):
        if event.type()!=QEvent.Type.KeyPress:return False
        key=event.key();p=self.player;cats=getattr(p,"_tv_cat_list",None)
        nav=getattr(p,"_tv_library_nav",{})
        if obj in nav.values() and key==Qt.Key.Key_Right:
            if cats is not None and cats.isVisible() and cats.count():return self._focus(cats)
            return self._focus(self._content())
        if obj is cats:
            if key==Qt.Key.Key_Right:return self._focus(self._content())
            if key==Qt.Key.Key_Left:return self._focus(self._active_nav())
        if isinstance(obj,QLineEdit) and key==Qt.Key.Key_Down:
            for tid,search in p.searches.items():
                if obj is search:return self._focus(p.lists.get(tid))
        if isinstance(obj,QListWidget) and obj is not cats:
            item=obj.currentItem()
            if item is None:
                if key==Qt.Key.Key_Left:
                    return self._focus(cats if cats is not None and cats.isVisible() else self._active_nav())
                if key==Qt.Key.Key_Up:
                    for tid,view in p.lists.items():
                        if obj is view:return self._focus(p.searches.get(tid))
                return False
            rect=obj.visualItemRect(item);grid=max(1,obj.gridSize().width())
            first_column=rect.left()<=obj.spacing()+4
            next_item=obj.item(obj.row(item)+1)
            last_column=next_item is None or obj.visualItemRect(next_item).top()!=rect.top()
            movie=getattr(p,"_folder_list_movie",None);series=getattr(p,"_folder_list_series",None)
            if obj is movie and key==Qt.Key.Key_Right and last_column:return self._focus(series)
            if obj is series and key==Qt.Key.Key_Left and first_column:return self._focus(movie)
            if key==Qt.Key.Key_Left and first_column:
                if obj in p.lists.values() and cats is not None and cats.isVisible():return self._focus(cats)
                return self._focus(self._active_nav())
            if key==Qt.Key.Key_Up and obj.row(item)<max(1,obj.viewport().width()//grid):
                for tid,view in p.lists.items():
                    if obj is view:return self._focus(p.searches.get(tid))
        return False

def guarded_play(home,ch):
    p=home._player
    if not isinstance(ch,dict) or not ch.get("url"):return
    typ=ch.get("type","live")
    mode={"live":"tv","vod":"vod","series":"series","episode":"series"}.get(typ,"vod")
    def play():
        p._navigate_from_home(mode)
        if typ=="series":
            p.open_series(ch)
        else:
            # Keep channel up/down within the active lineup when possible.
            items=(getattr(p,"all_data",{}).get("live" if typ=="live" else "vod",[]) if typ in ("live","vod") else [])
            idx=next((i for i,c in enumerate(items) if c.get("url")==ch.get("url")),-1)
            p.current_items=items if idx>=0 else [ch]
            p.play_index(idx if idx>=0 else 0)
    p._check_parental_lock(ch.get("category",""),play)

def tile_style(accent,bg):
    return f"""QToolButton{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {bg},stop:1 #182642);
        color:#f5f7ff;border:1px solid {accent};border-radius:18px;padding:9px;font:600 17px 'Segoe UI';}}
        QToolButton:hover{{background:{bg};border:2px solid {accent};}}
        QToolButton:focus{{background:{bg};border:3px solid #e6deff;}}
        QToolButton:pressed{{background:#39497e;}}"""

class RecentCard(QToolButton):
    def __init__(self,home,ch,request_image):
        super().__init__()
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        title=str(ch.get("name") or lang_text(home._player,"Untitled","بدون عنوان"))
        self.setText(title if len(title)<=26 else title[:24]+"…")
        self.setToolTip(title);self.setAccessibleName(title)
        key={"live":"tv","series":"series","episode":"series"}.get(ch.get("type"),"vod")
        accent,bg=COLORS[key]
        self.setIcon(icon(key,accent,72));self.setIconSize(QSize(110,66))
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed);self.setMinimumHeight(113)
        self.setStyleSheet(tile_style(accent,bg).replace("17px","13px").replace("18px","12px"))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus);home._tv_keys.watch(self)
        self.clicked.connect(lambda:guarded_play(home,ch))
        url=ch.get("logo","")
        if url:
            ref=weakref.ref(self)
            def loaded(px):
                obj=ref()
                if obj is not None and not px.isNull():
                    try:obj.setIcon(QIcon(px))
                    except RuntimeError:pass
            request_image(url,loaded,(210,110))

def allowed_entries(p, entries):
    pc=p.config_data.get("parental_control",{})
    locked=set(pc.get("locked_cats",[])) if pc.get("enabled") else set()
    unlocked=getattr(p,"_pc_unlocked_cats",set())
    return [ch for ch in entries if isinstance(ch,dict) and ch.get("url") and
            (ch.get("category","") not in locked or ch.get("category","") in unlocked)]

def refresh_home(home,force=False):
    if not hasattr(home,"_tv_history_layout") or (not force and not home.isVisible()):return
    p=home._player
    history=allowed_entries(p,home._tv_history())
    favorites=allowed_entries(p,getattr(p,"favorites",[]))
    history=history[:5];favorites=favorites[:5]
    key=(tuple((ch.get("url"),ch.get("name"),ch.get("logo"),ch.get("watched_at")) for ch in history),
         tuple((ch.get("url"),ch.get("name"),ch.get("logo")) for ch in favorites))
    if force or getattr(home,"_tv_data_key",None)!=key:
        home._tv_data_key=key
        for layout,items,empty in (
            (home._tv_history_layout,history,lang_text(p,"Your watch history will appear here.","تاریخچه تماشا اینجا نمایش داده می‌شود.")),
            (home._tv_fav_layout,favorites,lang_text(p,"Add your favorite channels from Live TV.","شبکه‌های محبوب را از بخش پخش زنده اضافه کنید."))):
            clear(layout)
            if items:
                for ch in items:layout.addWidget(RecentCard(home,ch,home._tv_request_image),1)
                for _ in range(5-len(items)):layout.addStretch(1)
            else:layout.addWidget(label(empty,14,"#aebbdc"))
    if hasattr(home,"_tv_status"):
        d=getattr(p,"all_data",{})
        home._tv_status.setText(lang_text(p,
            f"{len(d.get('live',[])):,} channels   ·   {len(d.get('vod',[])):,} movies   ·   {len(d.get('series',[])):,} series",
            f"{len(d.get('live',[])):,} شبکه   ·   {len(d.get('vod',[])):,} فیلم   ·   {len(d.get('series',[])):,} سریال"))
        home._tv_clock.setText(datetime.now().strftime("%H:%M"))

def resize_home(home):
    scale=max(.72,min(1.35,home.width()/1300))
    rail=getattr(home,"_tv_rail",None)
    if rail: rail.setFixedWidth(round(190*scale))
    if hasattr(home,"_tv_hero"):home._tv_hero.setMinimumHeight(round(155*scale))
    for mode,b in getattr(home,"_tile_btns",{}).items():
        b.setMinimumHeight(round(104*scale));b.setIconSize(QSize(round(42*scale),round(42*scale)))
        b.setText(name(home._player,mode))
        pix=getattr(home,"_tile_pixmaps",{}).get(mode)
        b.setIcon(QIcon(pix) if pix is not None and not pix.isNull() else icon(mode,COLORS[mode][0],96))
    scroll=getattr(home,"_tv_scroll",None)
    if scroll is not None:
        card_height=max(116,round(126*scale))
        for card in scroll.findChildren(PosterCard):
            if card.height()!=card_height:card.setFixedHeight(card_height)
    if hasattr(home,"_tv_tile_grid"):
        columns=3 if home.width()<980 else 5
        if getattr(home,"_tv_columns",None)!=columns:
            home._tv_columns=columns
            grid=home._tv_tile_grid
            for b in home._tile_btns.values():grid.removeWidget(b)
            for i,b in enumerate(home._tile_btns.values()):grid.addWidget(b,i//columns,i%columns)
            for i in range(5):grid.setColumnStretch(i,1 if i<columns else 0)

def apply_home(home, history, request_image, guide, recordings):
    """Rehost the existing search and window controls instead of rewriting their logic."""
    p=home._player; home._tv_design=True; home._tv_history=history;home._tv_request_image=request_image
    old_layout=home._fg.layout()
    old_rows=[]
    while old_layout.count():
        it=old_layout.takeAt(0)
        if it.widget():old_rows.append(it.widget());it.widget().hide()
    home._fg.setStyleSheet(PANEL)
    home._tv_keys=NavKeys(home._fg)
    header=QWidget(home._fg);hl=QHBoxLayout(header);hl.setContentsMargins(22,12,22,8);hl.setSpacing(7)
    brand=label("SmartIPTV",27,"#eef1ff",700);brand.setAccessibleName("SmartIPTV");hl.addWidget(brand)
    hl.addStretch(1)
    home._tv_clock=label(datetime.now().strftime("%H:%M"),23,"#e5eaff",600);hl.addWidget(home._tv_clock)
    for btn,txt,key in ((home._search_icon_btn,"","search"),(home._btn_hamburger,"⋯",None),
                       (home._btn_home_min,"−",None),(home._btn_home_max,"□",None),(home._btn_home_close,"×",None)):
        btn.setParent(header);btn.setText(txt);btn.setFixedSize(38,36);btn.setStyleSheet(BTN)
        if key:
            saved=home._player.config_data.get("ui_state",{}).get("search_icon_path","")
            if not saved or not os.path.isfile(saved):btn.setIcon(icon(key));btn.setIconSize(QSize(22,22))
        home._tv_keys.watch(btn);hl.addWidget(btn);btn.show()
    home._btn_home_vpn.setParent(header);hl.insertWidget(hl.count()-3,home._btn_home_vpn);home._btn_home_vpn.show()
    old_layout.addWidget(header)
    # These are kept directly under _fg: original search overlay geometry depends on that.
    for row in (home._search_bar_row,home._history_row):
        row.setParent(home._fg);old_layout.addWidget(row);row.hide()
    home._global_search_edit.setStyleSheet(SEARCH)
    home._global_search_edit.setPlaceholderText(lang_text(p,"Search channels, movies and series…","جستجوی شبکه، فیلم و سریال…"))
    home._search_results_panel.setStyleSheet("background:#131e38;border:1px solid #7188c4;border-radius:14px;")
    home._search_results_list.setStyleSheet(GRID)
    wrap=QWidget(home._fg);outer=QHBoxLayout(wrap);outer.setContentsMargins(20,0,20,18);outer.setSpacing(18)
    rail=QFrame();rail.setObjectName("tvRail");rail.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
    home._tv_rail=rail;rl=QVBoxLayout(rail);rl.setContentsMargins(10,12,10,12);rl.setSpacing(5)
    def nav(key,cb):
        b=button(name(p,key),cb,key,36);b.setMinimumHeight(36)
        b.setStyleSheet(BTN+"QPushButton{text-align:left;padding-left:9px;}")
        home._tv_keys.watch(b);rl.addWidget(b);return b
    home_btn=nav("home",lambda:home._tv_scroll.verticalScrollBar().setValue(0));home_btn.setCheckable(True);home_btn.setChecked(True)
    nav("tv",lambda:p._navigate_from_home("tv"))
    nav("vod",lambda:p._navigate_from_home("vod"))
    nav("series",lambda:p._navigate_from_home("series"))
    nav("guide",guide)
    nav("fav",lambda:home._tv_scroll.ensureWidgetVisible(home._tv_fav_section))
    nav("accounts",p.open_account_manager)
    nav("storage",lambda:p._navigate_from_home("storage"))
    nav("web",lambda:p._navigate_from_home("web"))
    nav("record",recordings)
    rl.addStretch(1);nav("settings",p.open_full_settings)
    outer.addWidget(rail)
    scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    home._tv_scroll=scroll
    body=QWidget();body.setStyleSheet("background:transparent;");content=QVBoxLayout(body);content.setContentsMargins(1,1,6,6);content.setSpacing(14)
    hero=QWidget();hero.setObjectName("tvHero");home._tv_hero=hero
    hero_l=QHBoxLayout(hero);hero_l.setContentsMargins(0,0,0,0);hero_l.setSpacing(18)
    art=ScenicHero();hero_l.addWidget(art,5)
    words=QWidget();wl=QVBoxLayout(words);wl.setContentsMargins(0,2,0,2);wl.setSpacing(8)
    title=label(lang_text(p,"Welcome to SmartIPTV","به SmartIPTV خوش آمدید"),28,"#f5f2ff",700);title.setWordWrap(True);wl.addWidget(title)
    descr=label(lang_text(p,"Your television, films and series in one place.","تماشای شبکه‌های زنده، فیلم‌ها و سریال‌ها در یک محیط."),15,"#bdc9e6");descr.setWordWrap(True);wl.addWidget(descr)
    home._tv_status=label("",13,"#9fbbeb");home._tv_status.setWordWrap(True);wl.addWidget(home._tv_status)
    watch=button(lang_text(p,"Watch live TV","تماشای زنده"),lambda:p._navigate_from_home("tv"),"play")
    watch.setStyleSheet(BTN+"QPushButton{background:#355fbd;border-color:#7bbfff;}");home._tv_keys.watch(watch);wl.addWidget(watch)
    hero_l.addWidget(words,5);content.addWidget(hero)
    grid=QGridLayout();grid.setContentsMargins(0,0,0,0);grid.setSpacing(11);home._tv_tile_grid=grid
    saved_pix=dict(home._tile_pixmaps);home._tile_btns={};home._tile_pixmaps=saved_pix
    for i,mode in enumerate(("tv","vod","series","storage","web")):
        b=QToolButton();b.setText(name(p,mode));b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed);b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor);b.setAccessibleName(name(p,mode))
        b.setStyleSheet(tile_style(*COLORS[mode]));b.clicked.connect(lambda checked=False,m=mode:p._navigate_from_home(m))
        b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        b.customContextMenuRequested.connect(lambda pos,m=mode,w=b:home._show_tile_context_menu(pos,w,m))
        home._tv_keys.watch(b);home._tile_btns[mode]=b;grid.addWidget(b,0,i)
    content.addLayout(grid)
    def section(key,action):
        box=QWidget();l=QVBoxLayout(box);l.setContentsMargins(0,0,0,0);l.setSpacing(7)
        row=QHBoxLayout();row.addWidget(label(name(p,key),21,"#eaf0ff",650));row.addStretch()
        if action:
            all_b=button(lang_text(p,"View all","مشاهده همه"),action,None,30);home._tv_keys.watch(all_b);row.addWidget(all_b)
        l.addLayout(row);cards=QHBoxLayout();cards.setSpacing(10);l.addLayout(cards);content.addWidget(box)
        return box,cards
    _,home._tv_history_layout=section("history",p.open_watch_history)
    home._tv_fav_section,home._tv_fav_layout=section("fav",None)
    content.addStretch(1);scroll.setWidget(body);outer.addWidget(scroll,1);old_layout.addWidget(wrap,1)
    # Keep retired legacy widgets alive but hidden; all active children were reparented.
    home._tv_legacy_rows=[w for w in old_rows if w not in (home._search_bar_row,home._history_row)]
    home._tv_refresh_timer=QTimer(home);home._tv_refresh_timer.setInterval(1800)
    home._tv_refresh_timer.timeout.connect(lambda:refresh_home(home));home._tv_refresh_timer.start()
    resize_home(home);refresh_home(home,True);QTimer.singleShot(0,home_btn.setFocus)
    home._search_results_panel.raise_()

def guide_for(player,dialog_cls):
    if not player.config_data.get("settings",{}).get("epg_url") and not getattr(player.epg_manager,"_data",{}):
        player.configure_epg();return
    if not getattr(player.epg_manager,"_data",{}):
        QMessageBox.information(player,"TV Guide",lang_text(player,"EPG data is not loaded. Refresh the XMLTV source in settings.","داده‌های EPG بارگذاری نشده‌اند؛ منبع XMLTV را به‌روزرسانی کنید."))
        return
    def play(ch):
        player._check_parental_lock(ch.get("category",""),lambda:player.play_channel_direct(ch))
    channels=allowed_entries(player,player.all_data.get("live",[]))
    dlg=dialog_cls(player.epg_manager,channels,play,player);dlg.exec()

def apply_library(player,central,guide):
    central.setStyleSheet("""QWidget#app_bg{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,
        stop:0 #111b35,stop:.55 #191b42,stop:1 #101b33);border:none;}""")
    bar=player.title_bar;bar.setStyleSheet("background:#172340;border-bottom:1px solid #3b4e79;");bar.setFixedHeight(58)
    layout=bar.layout()
    if layout:
        for i,(key,cb) in enumerate((
                ("home",player._show_home_menu),("tv",lambda:player._navigate_from_home("tv")),
                ("vod",lambda:player._navigate_from_home("vod")),("series",lambda:player._navigate_from_home("series")),
                ("storage",lambda:player._navigate_from_home("storage")),("guide",guide),
                ("settings",player.open_full_settings))):
            b=button("",cb,key,36);b.setToolTip(name(player,key));b.setAccessibleName(name(player,key))
            b.setFixedWidth(40);layout.insertWidget(i+1,b)
        bar.btn_back.setStyleSheet(BTN);bar.btn_back.setIcon(icon("back"));bar.btn_back.setText(name(player,"back"))
        for b in (bar.btn_min,bar.btn_max,bar.btn_close):b.setStyleSheet(BTN)
    player._tv_grid_keys=GridKeys(player)
    for tid,lw in player.lists.items():
        lw.setStyleSheet(GRID);lw.installEventFilter(player._tv_grid_keys)
        srch=player.searches[tid];srch.setStyleSheet(SEARCH);srch.setMinimumHeight(38)
    for attr in ("_folder_list_movie","_folder_list_series"):
        w=getattr(player,attr,None)
        if w is not None:w.installEventFilter(player._tv_grid_keys)
    for cb in player._country_filters.values():
        cb.setStyleSheet("QComboBox{background:#243657;color:#edf2ff;border:1px solid #5d74a4;border-radius:9px;padding:5px 9px;}QComboBox QAbstractItemView{background:#e8efff;color:#14213a;}")
    player._tv_skin=LegacySkin(player);QApplication.instance().installEventFilter(player._tv_skin)

# Explicitly retint known pale legacy surfaces without changing font sizes,
# geometry, event handlers, VLC native windows, or user-generated artwork.
_SURFACE_RGB={
    "248,251,255":"24,35,62","225,235,250":"19,28,52","235,243,255":"24,35,62",
    "238,244,253":"31,45,73","245,248,255":"29,40,69","255,255,255":"255,255,255"}
_DARK_FG={"#202020":"#eef2ff","#10151f":"#edf2ff","#14367D":"#b9d1ff",
          "#1A4FBF":"#b9d1ff","#0D3C9E":"#a8c9ff","#0a0e16":"#edf2ff"}
def darken_qss(style):
    if not style:return style
    def decl(match):
        prop,value=match.group(1),match.group(2)
        if prop.lower().startswith("background"):
            for src,dst in _SURFACE_RGB.items():
                if src!=dst:value=re.sub(r"(?<![\d])"+src.replace(",",r"\s*,\s*")+r"(?![\d])",dst,value)
            value=re.sub(r"#(?:FFFFFF|F1F5FC|E7EFFD|F8FBFF)\b","#19243f",value,flags=re.I)
            # Pale fills were often translucent white; preserve subtle white hover and borders.
            value=re.sub(r"rgba\(\s*255\s*,\s*255\s*,\s*255\s*,\s*(1[4-9]\d|2\d\d)\s*\)",lambda m:"rgba(29,43,73,"+m.group(1)+")",value)
        elif prop.lower() in ("color","selection-color"):
            for src,dst in _DARK_FG.items():value=re.sub(re.escape(src)+r"\b",dst,value,flags=re.I)
            value=re.sub(r"rgba\(\s*20\s*,\s*60\s*,\s*150\s*,\s*(\d+)\s*\)",lambda m:"rgba(181,205,255,"+m.group(1)+")",value)
        return prop+":"+value
    return re.sub(r"(?<![\w-])((?:background(?:-color)?|color|selection-color))\s*:\s*([^;}]+)",decl,style,flags=re.I)
class LegacySkin(QObject):
    _names={"FullSettingsWindow","SettingsDialog","EPGTimelineDialog","EPGChannelDialog",
      "TVOSDMenu","FullscreenInfoBar","_FullscreenVideoWindow","_FloatingControlBar",
      "WatchHistoryDialog","ScheduleDialog","AccountManagerDialog","MultiM3UMergeDialog",
      "SubtitleSettingsDialog","SubtitleNetworkDialog","ProxySettingsDialog","VideoFilterDialog",
      "AudioEqualizerDialog","MultiViewWindow","PiPSingleWindow","_PiPManagerDialog",
      "ParentalControlDialog","CastDialog","FolderManagerDialog","DownloadManagerDialog",
      "ChannelInfoOverlay","ChannelPreviewCard","CatchupDialog","StatsDialog","BandwidthStatsDialog"}
    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.Show and isinstance(obj,QWidget) and type(obj).__name__ in self._names:
            for w in (obj,*obj.findChildren(QWidget)):
                old=w.styleSheet()
                new=darken_qss(old)
                if old!=new:w.setStyleSheet(new)
        return False


# --- SmartIPTV TV Glass 2: shared visual system, catalog and secondary surfaces ---
from datetime import timedelta, timezone
from functools import lru_cache
import unicodedata
from PyQt6.QtCore import QRect, QBuffer, QIODevice, QPoint
from PyQt6.QtGui import QFont, QFontDatabase, QFontMetrics, QPalette, QPen, QImage, QAction
from PyQt6.QtWidgets import (QDialog, QMenu, QComboBox, QCheckBox, QRadioButton,
    QSlider, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit, QGroupBox,
    QTabWidget, QTableWidget, QTreeWidget, QProgressBar, QStyledItemDelegate, QStyle,
    QStyleOptionButton, QStylePainter, QListWidgetItem, QSplitter, QAbstractItemView,
    QStackedWidget, QStyleOption, QToolTip)

# Original screen/play mark, used consistently by the title bar, EXE, tray and windows.
BRAND_SVG = '''<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
<defs><linearGradient id="glass" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#70e7ff"/><stop offset=".48" stop-color="#667aff"/>
<stop offset="1" stop-color="#dc68ff"/></linearGradient>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#202b62"/><stop offset="1" stop-color="#0d1433"/></linearGradient></defs>
<rect x="7" y="7" width="242" height="242" rx="60" fill="url(#bg)" stroke="#4d518b" stroke-width="3"/>
<path d="M92 43l36 30 36-30" fill="none" stroke="url(#glass)" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
<rect x="40" y="72" width="176" height="125" rx="26" fill="#141b3e" stroke="url(#glass)" stroke-width="12"/>
<path d="M111 104l47 29-47 29z" fill="url(#glass)" stroke-linejoin="round"/>
<path d="M99 216h58" stroke="#8594ed" stroke-width="9" stroke-linecap="round"/>
<path d="M54 101a15 15 0 0 1 15-15h23" fill="none" stroke="#bcefff" stroke-opacity=".7" stroke-width="3" stroke-linecap="round"/>
</svg>'''
ICONS.update({
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    "minimize": '<path d="M5 12h14"/>',
    "maximize": '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    "restore": '<rect x="3" y="8" width="13" height="13" rx="2"/><path d="M8 5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "more": '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
    "pause": '<path d="M8 5v14M16 5v14" stroke-width="3"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "prev": '<path d="M5 5v14M19 5 8 12l11 7z"/>',
    "next": '<path d="M19 5v14M5 5l11 7-11 7z"/>',
    "rewind": '<path d="M11 5 2 12l9 7zm10 0-9 7 9 7z"/>',
    "forward": '<path d="m3 5 9 7-9 7zm10 0 9 7-9 7z"/>',
    "volume": '<path d="M3 9h4l5-4v14l-5-4H3zM15 8a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14"/>',
    "mute": '<path d="M3 9h4l5-4v14l-5-4H3zM16 9l5 6m0-6-5 6"/>',
    "audio": '<path d="M10 18V5l10-2v13M10 18a3 3 0 1 1-3-3h3m10 1a3 3 0 1 1-3-3h3"/>',
    "cc": '<rect x="2.5" y="5" width="19" height="14" rx="3"/><path d="M10 9H8a3 3 0 0 0 0 6h2m8-6h-2a3 3 0 0 0 0 6h2"/>',
    "ai": '<path d="M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4zM20 3v4m-2-2h4"/>',
    "cast": '<path d="M3 5h18v14h-7M3 19a1 1 0 0 0 1-1m-1-4a5 5 0 0 1 5 5m-5-9a9 9 0 0 1 9 9"/>',
    "pip": '<rect x="2" y="4" width="20" height="16" rx="2"/><rect x="12" y="12" width="7" height="5" rx="1"/>',
    "multiview": '<rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="8" rx="1.5"/><rect x="3" y="13" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/>',
    "download": '<path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/>',
    "upload": '<path d="M12 16V4m-5 5 5-5 5 5M4 16v5h16v-5"/>',
    "refresh": '<path d="M20 8A8 8 0 1 0 20 16M20 3v5h-5"/>',
    "repeat": '<path d="M4 10V7h14l-3-3m3 3-3 3M20 14v3H6l3 3m-3-3 3-3"/>',
    "plus": '<path d="M12 4v16M4 12h16"/>',
    "trash": '<path d="M3 6h18M9 6V3h6v3m4 0-1 15H6L5 6m5 4v7m4-7v7"/>',
    "save": '<path d="M4 3h13l4 4v14H3V3zm3 0v7h10V3M7 21v-7h10v7"/>',
    "check": '<path d="m4 12 5 5L20 6" stroke-width="2.5"/>',
    "edit": '<path d="M4 16 16 4l4 4L8 20H4zm10-10 4 4"/>',
    "key": '<circle cx="8" cy="8" r="5"/><path d="m12 12 9 9m-4-4 3-3m-6 0 3-3"/>',
    "lock": '<rect x="4" y="10" width="16" height="12" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3M12 15v3"/>',
    "eye": '<path d="M2 12c3-5 6-7 10-7s7 2 10 7c-3 5-6 7-10 7s-7-2-10-7z"/><circle cx="12" cy="12" r="3"/>',
    "shield": '<path d="m12 3 8 3v6c0 4-4 8-8 10-4-2-8-6-8-10V6z"/><path d="m8 12 3 3 5-6"/>',
    "network": '<path d="M3 8a14 14 0 0 1 18 0M6 12a9 9 0 0 1 12 0m-9 4a5 5 0 0 1 6 0"/><circle cx="12" cy="20" r="1"/>',
    "signal": '<path d="M4 20v-4m5 4v-8m5 8V8m5 12V3" stroke-width="2.7"/>',
    "image": '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="8" cy="9" r="2"/><path d="m3 18 6-5 4 3 4-6 4 5"/>',
    "brightness": '<circle cx="12" cy="12" r="4"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>',
    "contrast": '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/>',
    "sliders": '<path d="M5 3v18m7-18v18m7-18v18"/><circle cx="5" cy="8" r="2" fill="#202c50"/><circle cx="12" cy="15" r="2" fill="#202c50"/><circle cx="19" cy="7" r="2" fill="#202c50"/>',
    "aspect": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M6 11V8h4m8 5v3h-4"/>',
    "fullscreen": '<path d="M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6"/>',
    "camera": '<path d="M3 7h5l2-3h4l2 3h5v13H3z"/><circle cx="12" cy="13" r="4"/>',
    "sleep": '<path d="M20 15a9 9 0 0 1-11-11 9 9 0 1 0 11 11z"/>',
    "timer": '<circle cx="12" cy="14" r="8"/><path d="M12 8v6l4 2M9 2h6"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.1"/>',
    "chart": '<path d="M4 3v18h17M7 15l4-5 4 3 5-7"/>',
    "cloud": '<path d="M7 18h11a4 4 0 0 0 0-8h-1a6 6 0 0 0-11-2 5 5 0 0 0 1 10z"/>',
    "language": '<path d="M3 5h12M9 3v2M5 8c2 5 4 7 8 9M12 7c-1 4-4 8-9 11m11 3 4-10 4 10m-6-4h4"/>',
    "sports": '<circle cx="12" cy="12" r="9"/><path d="m12 8 4 3-1.5 5h-5L8 11zM12 8V3m4 8 4-2m-5.5 7 3 4m-8-4-3 4M8 11 4 9"/>',
    "news": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M6 8h5v5H6zm8 0h4m-4 4h4M6 16h12"/>',
    "kids": '<circle cx="12" cy="12" r="9"/><path d="M8 10v.2m8-.2v.2M7 14a5 5 0 0 0 10 0"/>',
    "nature": '<path d="M4 19C3 8 10 3 21 3c0 11-5 18-16 16m0 0 12-12"/>',
    "movie": '<rect x="3" y="7" width="18" height="14" rx="2"/><path d="m3 7 16-5 2 5M8 6l2 5m4-7 2 5M3 12h18"/>',
    "playlist": '<path d="M3 5h18M3 10h13M3 15h13M3 20h8m6-4v6l5-3z"/>',
    "folder": '<path d="M3 5h7l3 3h8v12H3z"/>',
    "left": '<path d="m15 5-7 7 7 7"/>',
    "right": '<path d="m9 5 7 7-7 7"/>',
    "up": '<path d="m5 15 7-7 7 7"/>',
    "down": '<path d="m5 9 7 7 7-7"/>',
    "logout": '<path d="M10 3H4v18h6m4-14 6 5-6 5m6-5H9"/>',
    "speed": '<path d="M3 17a9 9 0 1 1 18 0M12 13l5-5"/><circle cx="12" cy="13" r="2"/>',
})
def svg_pixmap(svg,size):
    px=QPixmap(size,size);px.fill(Qt.GlobalColor.transparent)
    renderer=QSvgRenderer(QByteArray(svg.encode("utf-8")))
    p=QPainter(px);p.setRenderHint(QPainter.RenderHint.Antialiasing);renderer.render(p);p.end()
    return px

@lru_cache(maxsize=384)
def icon(key,color="#dfe7ff",size=48):
    if key=="brand":return QIcon(svg_pixmap(BRAND_SVG,size))
    body=ICONS.get(key,ICONS["play"]).replace("currentColor",color)
    svg=('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
         '<g fill="none" stroke="'+color+'" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+body+'</g></svg>')
    return QIcon(svg_pixmap(svg,size))

def brand_icon():
    result=QIcon()
    for size in (16,20,24,32,48,64,128,256):result.addPixmap(svg_pixmap(BRAND_SVG,size))
    return result

def write_brand_ico(path):
    import struct
    sizes=(16,20,24,32,48,64,128,256)
    images=[]
    for size in sizes:
        buf=QBuffer();buf.open(QIODevice.OpenModeFlag.WriteOnly)
        assert svg_pixmap(BRAND_SVG,size).save(buf,"PNG")
        images.append(bytes(buf.data()))
    offset=6+16*len(sizes)
    entries=[]
    for size,data in zip(sizes,images):
        entries.append(struct.pack("<BBBBHHII",size%256,size%256,0,0,1,32,len(data),offset));offset+=len(data)
    with open(path,"wb") as f:f.write(struct.pack("<HHH",0,1,len(sizes))+b"".join(entries)+b"".join(images))

def install_fonts(app,force=False):
    # Use installed system fonts, not downloaded or bundled font files.
    font_dir=os.path.join(os.environ.get("WINDIR",r"C:\Windows"),"Fonts")
    if force or not QFontDatabase.families():
        for fn in ("segoeui.ttf","segoeuib.ttf","tahoma.ttf","tahomabd.ttf","seguisym.ttf"):
            p=os.path.join(font_dir,fn)
            if os.path.isfile(p):QFontDatabase.addApplicationFont(p)
    font=QFont();font.setFamilies(["Segoe UI","Tahoma","Segoe UI Symbol","Arial"])
    font.setPointSize(10);app.setFont(font)
    return font

GLASS_PAGE = """QWidget#tvShell,QWidget#app_bg {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 #0b1429,stop:0.46 #171b3f,stop:1 #22163b);border:none;}"""
GLASS_RAIL = """QFrame#tvRail{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #202b51,stop:1 #18213f);
    border:1px solid #485b8a;border-radius:20px;}"""
SURFACE = """QDialog{background:#121c35;color:#eef3ff;border:1px solid #536a9d;border-radius:20px;}
    QWidget#outer{background:#121c35;border:1px solid #526797;border-radius:20px;}
    QLabel{color:#eaf0ff;background:transparent;}
    QGroupBox{color:#c6d2f3;border:1px solid #35486e;border-radius:13px;margin-top:12px;padding:12px;}
    QGroupBox::title{subcontrol-origin:margin;left:13px;padding:0 6px;}
    QLineEdit,QTextEdit,QPlainTextEdit,QSpinBox,QDoubleSpinBox,QComboBox{background:#1b2846;color:#edf2ff;border:1px solid #52658c;border-radius:10px;padding:7px;}
    QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QTextEdit:focus{border:2px solid #9aafff;}
    QComboBox QAbstractItemView{background:#1c2948;color:#edf2ff;selection-background-color:#485ea1;border:1px solid #6178b1;}
    QCheckBox,QRadioButton{color:#e3eaff;spacing:9px;}
    QCheckBox::indicator,QRadioButton::indicator{background:#202d4d;border:1px solid #6378a7;width:17px;height:17px;}
    QCheckBox::indicator{border-radius:5px;} QRadioButton::indicator{border-radius:9px;}
    QCheckBox::indicator:checked,QRadioButton::indicator:checked{background:#738af0;border:2px solid #c5d4ff;}
    QTabWidget::pane{background:#131e37;border:1px solid #344565;border-radius:12px;}
    QTabBar::tab{background:#263453;color:#c5d2f5;border-radius:8px;padding:9px 14px;margin:3px;}
    QTabBar::tab:selected{background:#425ca2;color:white;}
    QTableWidget,QTreeWidget,QListWidget{background:#17233e;color:#eef2ff;border:1px solid #394d77;border-radius:12px;outline:none;selection-background-color:#435aa0;}
    QHeaderView::section{background:#263957;color:#d9e3ff;padding:7px;border:0;border-bottom:1px solid #54678f;}
    QProgressBar{background:#243251;color:#eef2ff;border:1px solid #46577c;border-radius:6px;text-align:center;}
    QProgressBar::chunk{background:#7897ff;border-radius:5px;}
    QSlider::groove:horizontal{background:#35486b;height:6px;border-radius:3px;}
    QSlider::sub-page:horizontal{background:#819bff;border-radius:3px;}
    QSlider::handle:horizontal{background:#e5eaff;border:1px solid #9aafff;width:15px;margin:-5px 0;border-radius:8px;}
    QScrollArea{background:transparent;border:none;} QScrollBar:vertical{background:transparent;width:8px;}
    QScrollBar::handle:vertical{background:#596d9e;border-radius:4px;min-height:28px;}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
    QScrollBar:horizontal{background:transparent;height:8px;}
    QScrollBar::handle:horizontal{background:#596d9e;border-radius:4px;min-width:28px;}
    QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal{width:0;}
    QToolTip{background:#263554;color:#f4f6ff;border:1px solid #788bb6;padding:8px;border-radius:8px;}"""
MENU_STYLE = """QMenu{background:#17233e;color:#edf2ff;border:1px solid #6175a6;border-radius:12px;padding:6px;}
    QMenu::item{padding:9px 18px 9px 9px;border-radius:8px;margin:2px;}
    QMenu::item:selected{background:#40588d;color:#fff;}QMenu::separator{height:1px;background:#3e5074;margin:4px 8px;}
    QMenu::item:disabled{color:#8794b2;}"""
BTN = """QPushButton,QToolButton {background:rgba(42,53,88,190);color:#f3f5ff;
    border:1px solid #526791;border-radius:10px;padding:7px 12px;font-weight:600;}
    QPushButton:hover,QToolButton:hover {background:#354779;border-color:#76b9ff;}
    QPushButton:focus,QToolButton:focus {background:#364d87;border:2px solid #bed3ff;}
    QPushButton:pressed,QToolButton:pressed {background:#4b4b98;}
    QPushButton:checked,QToolButton:checked {background:#334f93;border-color:#92baff;}
    QPushButton:disabled,QToolButton:disabled{background:#202943;color:#7a87a8;border-color:#354260;}"""
SEARCH = """QLineEdit{background:#1b2846;color:#f4f5ff;border:1px solid #506598;
    border-radius:12px;padding:9px 14px;font-size:15px;}
    QLineEdit:focus{border:2px solid #9db9ff;}"""
NAV_STYLE = """QListWidget{background:transparent;color:#e8edff;outline:none;border:none;padding:5px;}
    QListWidget::item{background:rgba(38,51,88,150);border:1px solid #35476d;border-radius:9px;
        min-height:35px;padding:7px 9px;margin:3px;}
    QListWidget::item:selected{background:#3a548f;border:1px solid #a6baff;color:#fff;}
    QListWidget::item:hover{background:#2e426f;border-color:#7292d2;}"""

# Convert only app chrome glyphs; never change the underlying text or action state.
GLYPHS = {
 "✕":"close","✖":"close","×":"close","❌":"close","—":"minimize","−":"minimize",
 "□":"maximize","⬜":"maximize","❐":"restore","🗗":"maximize","⛶":"fullscreen",
 "☰":"menu","⋯":"more","…":"more","▶":"play","►":"play","⏸":"pause","⏹":"stop",
 "⏺":"record","⏮":"prev","⏭":"next","⏪":"rewind","⏩":"forward","⏴":"back",
 "🔊":"volume","🔉":"volume","🔇":"mute","🎵":"audio","🎧":"audio","📐":"aspect",
 "CC":"cc","⧉":"pip","📷":"camera","📸":"camera","⏰":"timer","🌙":"sleep",
 "📡":"cast","⬇":"download","⬆":"upload","🔄":"refresh","↻":"refresh","⟳":"refresh",
 "↺":"refresh","↩":"back","🔁":"repeat","♻":"refresh","➕":"plus","＋":"plus","+":"plus",
 "🗑":"trash","💾":"save","✔":"check","✅":"check","✓":"check","✎":"edit","✏":"edit",
 "🔑":"key","🔒":"lock","🔓":"lock","👁":"eye","🛡":"shield","🔍":"search","🔎":"search",
 "📺":"tv","🎬":"movie","🎞":"movie","📽":"movie","📁":"folder","📂":"folder","🌐":"web",
 "📅":"guide","🗓":"guide","⚙":"settings","🏠":"home","🏡":"home","⭐":"fav","★":"fav",
 "♥":"fav","♡":"fav","❤":"fav","☀":"brightness","◐":"contrast","📊":"chart",
 "📈":"chart","☁":"cloud","🕒":"history","🕐":"history","⌛":"timer","💬":"cc",
 "🧠":"ai","🤖":"ai","✨":"ai","ℹ":"info","ⓘ":"info","👤":"accounts","👥":"accounts",
 "←":"back","→":"right","‹":"left","›":"right","▲":"up","▼":"down","↑":"up","↓":"down",
 "⚽":"sports","📰":"news","🐾":"nature","🌿":"nature","👶":"kids","🧒":"kids",
 "📋":"playlist","📜":"playlist","🔗":"link","🔌":"network","📶":"signal",
}
WORD_KEYS=(
 ("screenshot","camera"),("sleep timer","sleep"),("subtitle","cc"),("translation","ai"),
 ("fullscreen","fullscreen"),("aspect ratio","aspect"),("record","record"),("timeshift","history"),
 ("5 seconds back","rewind"),("5 seconds forward","forward"),("previous","prev"),("next","next"),
 ("audio","audio"),("volume","volume"),("cast","cast"),("picture in picture","pip"),("pip","pip"),
 ("equalizer","sliders"),("image settings","brightness"),("video filter","sliders"),("download","download"),
 ("playback speed","speed"),("auto-play","repeat"),("password","key"),("proxy","shield"),
 ("play in vlc","play"),("refresh","refresh"),("search","search"),("settings","settings"),
 ("minimize","minimize"),("maximize","maximize"),("restore","restore"),("close","close"),
 ("folder","folder"),("account","accounts"),("playlist","playlist"),("delete","trash"),
 ("save","save"),("edit","edit"),("browse","folder"),("add","plus"),("connect","check"),
 ("reset","refresh"),("backup","cloud"),("language","language"),("guide","guide"),
 ("favorite","fav"),("history","history"),("stats","chart"),
 ("زیرنویس","cc"),("ترجمه","ai"),("تنظیمات","settings"),("ذخیره","save"),
 ("حذف","trash"),("جستجو","search"),("دانلود","download"),("پوشه","folder"),
 ("ویرایش","edit"),("ضبط","record"),("زبان","language"),("بازگشت","back"),
 ("تایید","check"),("تأیید","check"),("افزودن","plus"),("بروزرسانی","refresh"),
)
def icon_for_text(text,tooltip=""):
    t=str(text or "").strip().replace("\ufe0f","").replace("\ufe0e","")
    if t in GLYPHS:return GLYPHS[t],""
    # Handle a leading pictographic character, but leave real content and numbers intact.
    for sym,key in sorted(GLYPHS.items(),key=lambda x:-len(x[0])):
        if len(t)>len(sym) and t.startswith(sym) and (t[len(sym)].isspace() or sym in ("▶","➕","💾","🔄","🗑","✅","♻","⬇","✎","✏","📂","📁","📡")):
            return key,t[len(sym):].strip()
    if not t or all(unicodedata.category(c).startswith(("S","P")) or c.isspace() for c in t):
        tip=str(tooltip or "").lower()
        for word,key in WORD_KEYS:
            if word in tip:return key,""
    return None,t

def key_for_label(text):
    key,display=icon_for_text(text)
    if key:return key,display
    t=display.casefold()
    for word,key in WORD_KEYS:
        if word in t:return key,display
    return None,display

class TVPushButton(QPushButton):
    """Vector presentation of legacy emoji buttons; text(), checked state and signals stay unchanged."""
    def paintEvent(self,event):
        if not self.icon().isNull():return super().paintEvent(event)
        key,display=icon_for_text(self.text(),self.toolTip())
        if not key:return super().paintEvent(event)
        opt=QStyleOptionButton();self.initStyleOption(opt)
        opt.text=display
        sz=max(10,min(22,self.width()-7,self.height()-6))
        opt.icon=icon(key,"#e3ebff",max(32,sz*2));opt.iconSize=QSize(sz,sz)
        p=QStylePainter(self);p.drawControl(QStyle.ControlElement.CE_PushButton,opt)
        p.end()

def fallback_vector(emoji,size):
    k,_=icon_for_text(emoji)
    return icon(k or "tv","#a9c5ff",max(24,int(size)))

def brand_label():
    w=QLabel();w.setPixmap(brand_icon().pixmap(38,38));w.setFixedSize(38,38)
    w.setStyleSheet("background:transparent;border:none;");w.setAccessibleName("SmartIPTV")
    return w

def chrome_button(key,cb,tip="",width=38):
    b=button("",cb,key,36);b.setToolTip(tip or key);b.setAccessibleName(tip or key)
    b.setFixedWidth(width);return b

def category_key(value):
    t=str(value or "").casefold()
    for words,key in [
      (("sport","football","soccer","ورزش"),"sports"),(("news","خبر"),"news"),
      (("kids","child","cartoon","کودک","انیمیشن"),"kids"),(("document","nature","مستند"),"nature"),
      (("music","موسیقی"),"audio"),(("movie","cinema","film","فیلم"),"movie"),
      (("series","سریال"),"series"),(("favorite","علاقه"),"fav")]:
        if any(s in t for s in words):return key
    return "playlist"

def _paint_panel(p,r,top="#293963",bottom="#182441",border="#506b9c",radius=14):
    g=QLinearGradient(r.topLeft(),r.bottomRight());g.setColorAt(0,QColor(top));g.setColorAt(1,QColor(bottom))
    p.setBrush(g);p.setPen(QPen(QColor(border),1.0));p.drawRoundedRect(r,radius,radius)

def paint_tv_backdrop(painter,rect):
    """An opaque base for Qt's translucent top-level TV shell.

    A QWidget subclass's base paintEvent does not draw its style-sheet
    background. Explicit painting also gives text a stable antialiased surface.
    Native wallpaper windows deliberately bypass this function in the caller.
    """
    rect=QRectF(rect)
    gradient=QLinearGradient(rect.topLeft(),rect.bottomRight())
    gradient.setColorAt(0,QColor("#0e1931"))
    gradient.setColorAt(.55,QColor("#171d3d"))
    gradient.setColorAt(1,QColor("#231936"))
    painter.fillRect(rect,gradient)
    glow=QRadialGradient(QPointF(rect.left()+rect.width()*.72,rect.top()+rect.height()*.18),max(1.,rect.width()*.65))
    glow.setColorAt(0,QColor(103,71,174,35));glow.setColorAt(1,QColor(41,32,79,0))
    painter.fillRect(rect,glow)

class PosterCard(QAbstractButton):
    def __init__(self,home,ch,request_image):
        super().__init__(home._tv_scroll.widget() if hasattr(home,"_tv_scroll") and home._tv_scroll.widget() else home)
        self.home=home;self.ch=ch;self.art=None
        self.title=str(ch.get("name") or lang_text(home._player,"Untitled","بدون عنوان"))
        self.kind={"live":"tv","series":"series","episode":"series"}.get(ch.get("type"),"vod")
        self.setToolTip(self.title);self.setAccessibleName(self.title)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus);self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed);self.setMinimumSize(94,116)
        self.setFixedHeight(max(116,round(126*max(.72,min(1.35,home.width()/1300)))))
        self.clicked.connect(lambda:guarded_play(home,ch))
        home._tv_keys.watch(self)
        url=ch.get("logo","")
        if url:
            ref=weakref.ref(self)
            def loaded(px):
                obj=ref()
                if obj is not None and not px.isNull():
                    try:obj.art=px;obj.update()
                    except RuntimeError:pass
            request_image(url,loaded,(380,214))
    def sizeHint(self):return QSize(185,126)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(self.rect()).adjusted(2,2,-2,-2)
        accent,bg=COLORS[self.kind]
        path=QPainterPath();path.addRoundedRect(r,13,13);p.setClipPath(path)
        g=QLinearGradient(r.topLeft(),r.bottomRight());g.setColorAt(0,QColor(bg));g.setColorAt(1,QColor("#162641"));p.fillRect(r,g)
        art_r=QRectF(r.left()+6,r.top()+4,r.width()-12,r.height()-36)
        if self.art and not self.art.isNull():
            # Channel logos keep aspect ratio; no cropping of supplied artwork.
            px=self.art.scaled(int(art_r.width()),int(art_r.height()),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(int(art_r.center().x()-px.width()/2),int(art_r.center().y()-px.height()/2),px)
        else:
            ic=icon(catalog_key(self.kind,self.ch),accent,96);sz=int(min(art_r.height()*.64,art_r.width()*.5))
            ic.paint(p,QRect(int(art_r.center().x()-sz/2),int(art_r.center().y()-sz/2),sz,sz))
        shade=QLinearGradient(0,r.bottom()-43,0,r.bottom());shade.setColorAt(0,QColor(11,17,34,40));shade.setColorAt(1,QColor(11,17,34,245));p.fillRect(QRectF(r.left(),r.bottom()-43,r.width(),43),shade)
        font=QFont(self.font());font.setPixelSize(16 if self.height()>=150 else 13);font.setWeight(QFont.Weight.DemiBold);p.setFont(font);p.setPen(QColor("#f3f6ff"))
        fm=QFontMetrics(font);p.drawText(QRectF(r.left()+9,r.bottom()-32,r.width()-18,20),int(Qt.AlignmentFlag.AlignVCenter|Qt.AlignmentFlag.AlignLeft),fm.elidedText(self.title,Qt.TextElideMode.ElideRight,int(r.width()-18)))
        pos=self.home._player.config_data.get("resume_data",{}).get(self.ch.get("url",""),0)
        if isinstance(pos,(int,float)) and pos>0 and self.kind!="tv":
            font.setPixelSize(10);p.setFont(font);p.setPen(QColor("#becaeb"))
            sec=int(pos//1000);p.drawText(QRectF(r.left()+9,r.bottom()-15,r.width()-18,12),int(Qt.AlignmentFlag.AlignLeft),f"{sec//60:02}:{sec%60:02}")
        p.setClipping(False);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor("#c1ceff" if self.hasFocus() else accent if self.underMouse() else "#52678f"),2.5 if self.hasFocus() else 1));p.drawRoundedRect(r,13,13);p.end()

RecentCard=PosterCard

class CatalogDelegate(QStyledItemDelegate):
    def __init__(self,player,tid,view):
        super().__init__(view);self.player=player;self.tid=tid
    def sizeHint(self,option,index):
        # All tiles in a catalog have one size. Keeping it on the view avoids
        # thousands of SizeHintRole/model-change notifications on each resize.
        size=getattr(self.parent(),"_tv_catalog_item_size",None)
        return QSize(size) if size is not None else super().sizeHint(option,index)
    def paint(self,p,option,index):
        data=index.data(Qt.ItemDataRole.UserRole)
        if not isinstance(data,dict):return super().paint(p,option,index)
        action=data.get("action","");ch=data.get("item") or {};category=action=="open_cat"
        selected=bool(option.state & QStyle.StateFlag.State_Selected);hover=bool(option.state & QStyle.StateFlag.State_MouseOver)
        p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(option.rect).adjusted(4,4,-4,-4)
        if r.width()<30 or r.height()<24:p.restore();return
        kind=category_key(data.get("val")) if category else ("tv" if self.tid=="live" else "movie" if self.tid=="vod" else "series")
        colors={"sports":("#d7a2ff","#3c2b64"),"news":("#81b8ff","#24446d"),"nature":("#73e5ce","#225259"),
                "kids":("#ffdd8f","#615042"),"audio":("#e7a5ed","#523064"),"fav":("#f7b2d8","#56345e")}
        accent,bg=colors.get(kind,COLORS.get(self.tid if self.tid!="live" else "tv",("#a1c5ff","#283c68")))
        _paint_panel(p,r,bg,"#172642","#d0dcff" if selected else accent if hover else "#42587d",13)
        title=str(ch.get("name") or data.get("val") or index.data(Qt.ItemDataRole.DisplayRole) or "").strip()
        title=clean_chrome_text(title) if category else title
        p.setPen(QColor("#f0f3ff"));font=QFont(option.font);font.setPixelSize(16 if category else 14);font.setWeight(QFont.Weight.DemiBold);p.setFont(font);fm=QFontMetrics(font)
        qicon=index.data(Qt.ItemDataRole.DecorationRole)
        if category or action in ("open_season","back") or not isinstance(qicon,QIcon) or qicon.isNull():
            qicon=icon("back" if action=="back" else kind,accent,96)
        if self.tid=="live" and not category:
            sz=min(52,int(r.height()-16))
            qicon.paint(p,QRect(int(r.left()+12),int(r.center().y()-sz/2),sz,sz))
            text_r=QRectF(r.left()+sz+23,r.top()+5,r.width()-sz-35,r.height()-10)
            p.drawText(text_r,int(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter),fm.elidedText(title,Qt.TextElideMode.ElideRight,max(1,int(text_r.width()))))
        else:
            height=int(r.height()-44)
            image_size=QSize(max(1,int(r.width()-18)),max(1,height))
            qicon.paint(p,QRect(int(r.left()+9),int(r.top()+7),image_size.width(),image_size.height()))
            text_r=QRectF(r.left()+7,r.bottom()-36,r.width()-14,29)
            p.drawText(text_r,int(Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignVCenter),fm.elidedText(title,Qt.TextElideMode.ElideRight,max(1,int(text_r.width()))))
        p.restore()

class LocalCatalogDelegate(QStyledItemDelegate):
    """TV cards over the existing local-file model and thumbnail roles."""
    def __init__(self,player,view,kind):
        super().__init__(view);self.player=player;self.kind=kind;self._thumbs={}
    def sizeHint(self,option,index):
        return QSize(getattr(self.parent(),"_tv_local_item_size",QSize(190,166)))
    def _thumbnail(self,path):
        if not path:return None
        px=self._thumbs.get(path)
        if px is None:
            px=QPixmap(path)
            if px.isNull():return None
            if len(self._thumbs)>=64:self._thumbs.pop(next(iter(self._thumbs)))
            self._thumbs[path]=px
        return px
    def paint(self,p,option,index):
        data=index.data(Qt.ItemDataRole.UserRole)
        if not isinstance(data,dict):
            # The original model also uses a text-only empty-folder row.
            p.save();p.setPen(QColor("#b9c9e8"));font=QFont(option.font);font.setPixelSize(14);p.setFont(font)
            p.drawText(option.rect.adjusted(10,8,-10,-8),int(Qt.AlignmentFlag.AlignCenter|Qt.TextFlag.TextWordWrap),clean_chrome_text(str(index.data() or "")))
            p.restore();return
        folder=bool(data.get("is_folder"));selected=bool(option.state & QStyle.StateFlag.State_Selected)
        hover=bool(option.state & QStyle.StateFlag.State_MouseOver)
        p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(option.rect).adjusted(4,4,-4,-4)
        _paint_panel(p,r,"#263956" if self.kind=="movie" else "#342d55","#18243f","#c1d3ff" if selected else "#90b8eb" if hover else "#445b80",13)
        art=QRectF(r.left()+6,r.top()+6,r.width()-12,max(24,r.height()-55))
        path=QPainterPath();path.addRoundedRect(art,9,9);p.save();p.setClipPath(path)
        px=self._thumbnail(index.data(int(Qt.ItemDataRole.UserRole)+10) or "") if folder else None
        qicon=index.data(Qt.ItemDataRole.DecorationRole)
        if px is None and not folder and isinstance(qicon,QIcon) and not qicon.isNull():
            px=qicon.pixmap(max(1,int(art.width()*2)),max(1,int(art.height()*2)))
        if px is not None:
            scaled=px.scaled(max(1,int(art.width())),max(1,int(art.height())),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(int(art.center().x()-scaled.width()/2),int(art.center().y()-scaled.height()/2),scaled)
        else:
            g=QLinearGradient(art.topLeft(),art.bottomRight());g.setColorAt(0,QColor("#30496c" if self.kind=="movie" else "#49406f"));g.setColorAt(1,QColor("#1b2944"));p.fillRect(art,g)
            sz=int(min(art.width(),art.height())*.58)
            icon("folder" if folder else self.kind,"#a5ccf7" if self.kind=="movie" else "#c2b9f4",96).paint(p,QRect(int(art.center().x()-sz/2),int(art.center().y()-sz/2),sz,sz))
        p.restore()
        font=QFont(option.font);font.setPixelSize(14);font.setWeight(QFont.Weight.DemiBold);p.setFont(font);p.setPen(QColor("#eef3ff"))
        title=str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        p.drawText(QRectF(r.left()+10,r.bottom()-42,r.width()-20,23),int(Qt.AlignmentFlag.AlignCenter),QFontMetrics(font).elidedText(title,Qt.TextElideMode.ElideMiddle,max(1,int(r.width()-20))))
        font.setPixelSize(11);font.setWeight(QFont.Weight.Normal);p.setFont(font);p.setPen(QColor("#9eb4d9"))
        detail=lang_text(self.player,"Folder","پوشه") if folder else lang_text(self.player,"Local video","ویدیوی محلی")
        p.drawText(QRectF(r.left()+10,r.bottom()-21,r.width()-20,15),int(Qt.AlignmentFlag.AlignCenter),detail)
        p.restore()

def _catalog_layout_width(view):
    # QListView reserves the *style's* scrollbar extent during icon layout even
    # when an AsNeeded scrollbar is currently hidden (prepareItemsLayout in Qt).
    # Its layout bounds can therefore be narrower than viewport().width().
    # Matching those bounds prevents an unexpected extra row/empty last column.
    width=view.maximumViewportSize().width()
    if view.verticalScrollBarPolicy()==Qt.ScrollBarPolicy.ScrollBarAsNeeded:
        style=view.style();bar=view.verticalScrollBar()
        if not style.pixelMetric(QStyle.PixelMetric.PM_ScrollView_ScrollBarOverlap,None,bar):
            width-=style.pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent,None,bar)
            if style.styleHint(QStyle.StyleHint.SH_ScrollView_FrameOnlyAroundContents,None,view):
                width-=2*style.pixelMetric(QStyle.PixelMetric.PM_DefaultFrameWidth,None,view)
    return min(view.viewport().width(),width)

def size_local_catalog(view):
    width=_catalog_layout_width(view)
    if width<40:return
    columns=max(1,min(4,width//195));gap=8
    item=QSize(max(80,(width-gap*(columns+1))//columns),166)
    grid=QSize(item.width()+gap,item.height()+gap)
    view._tv_local_item_size=item
    if view.spacing()!=gap:view.setSpacing(gap)
    if view.gridSize()!=grid:view.setGridSize(grid)

class LocalCatalogSizing(QObject):
    def __init__(self,view):
        super().__init__(view);self.view=view;self.timer=QTimer(self)
        self.timer.setSingleShot(True);self.timer.timeout.connect(lambda:size_local_catalog(view))
        view.viewport().installEventFilter(self);self.timer.start(0)
    def eventFilter(self,obj,event):
        if event.type() in (QEvent.Type.Resize,QEvent.Type.Show):self.timer.start(0)
        return False

def size_catalog(player,tid):
    lw=player.lists.get(tid)
    if lw is None:return
    vw=_catalog_layout_width(lw);state=player.nav_state.get(tid,{})
    if vw<60:return
    level=state.get("level","cats");sp=8
    if level=="cats":
        cols=max(2,min(6,vw//160));height=116
    elif tid=="live":
        cols=max(1,min(4,vw//225));height=80
    elif level=="items":
        cols=max(2,min(7,vw//148));height=200
    else:
        cols=max(2,min(5,vw//174));height=104
    iw=max(74,(vw-sp*(cols+1))//cols)
    item_size=QSize(iw,height);grid_size=QSize(iw+sp,height+sp)
    icon_size=QSize(110,145) if tid!="live" and level=="items" else QSize(76,76)
    size_changed=getattr(lw,"_tv_catalog_item_size",None)!=item_size
    lw._tv_catalog_item_size=item_size
    grid_changed=lw.gridSize()!=grid_size
    # setGridSize and explicit scheduleDelayedItemsLayout both schedule a full
    # repaint, even when called with unchanged dimensions. Resize callbacks can
    # be queued in bursts while Qt settles scrollbars; make those calls no-ops.
    if lw.spacing()!=sp:lw.setSpacing(sp)
    if lw.iconSize()!=icon_size:lw.setIconSize(icon_size)
    if grid_changed:lw.setGridSize(grid_size)
    if not isinstance(lw.itemDelegate(),CatalogDelegate):
        # Compatibility for callers using a custom delegate with per-row hints.
        for i in range(lw.count()):
            it=lw.item(i)
            if it is not None and it.sizeHint()!=item_size:it.setSizeHint(item_size)
    if size_changed and not grid_changed:lw.scheduleDelayedItemsLayout()
    refresh_library(player)

def _library_mode(p):
    idx=p.left_stack.currentIndex()
    if idx==2:return "storage"
    if idx==1 or (not p.left_panel.isVisible() and p.right_stack.currentIndex()>0):return "web"
    return {"live":"tv","vod":"vod","series":"series"}.get(p.get_current_tid(),"tv")

def refresh_library(p,force=False):
    if not hasattr(p,"_tv_cat_list"):return
    mode=_library_mode(p);tid={"tv":"live","vod":"vod","series":"series"}.get(mode)
    for k,b in p._tv_library_nav.items():
        b.setChecked(k==mode)
    p._tv_library_heading.setText(name(p,mode))
    state=p.nav_state.get(tid,{}) if tid else {}
    data=p.all_data.get(tid,[]) if tid else []
    crumb=str(state.get("cat") or "")
    counts=lang_text(p,f"{len(data):,} items","{:,.0f} مورد".format(len(data))) if tid else ""
    if state.get("level","cats")!="cats" and crumb:counts+="  /  "+clean_chrome_text(crumb)
    p._tv_library_meta.setText(counts)
    cat_panel=p._tv_cat_panel;cat_panel.setVisible(bool(tid) and p.width()>=1050)
    if not tid:return
    cats=p._tv_cat_list
    key=(tid,id(data),len(data),len(p.favorites))
    if force or key!=getattr(p,"_tv_cat_key",None):
        p._tv_cat_key=key;cats.blockSignals(True);cats.clear()
        labels=[p._tv_all_category]
        if tid=="live" and p.favorites:labels.append(p._tv_fav_category)
        labels+=list(dict.fromkeys(str(x.get("category") or "Other") for x in data if isinstance(x,dict)))
        for cat in dict.fromkeys(labels):
            item=QListWidgetItem(icon(category_key(cat)),clean_chrome_text(cat));item.setData(Qt.ItemDataRole.UserRole,cat);cats.addItem(item)
        cats.blockSignals(False)
    if cats.count():
        target=state.get("cat") if state.get("level")!="cats" else None
        current=cats.currentItem()
        if current is None or current.data(Qt.ItemDataRole.UserRole)!=target:
            cats.blockSignals(True);cats.setCurrentRow(-1)
            if target:
                for i in range(cats.count()):
                    if cats.item(i).data(Qt.ItemDataRole.UserRole)==target:cats.setCurrentRow(i);break
            cats.blockSignals(False)

def apply_library(player,central,guide,all_category="ALL",favorite_category="Favorites"):
    p=player;p._tv_all_category=all_category;p._tv_fav_category=favorite_category
    central.setStyleSheet(GLASS_PAGE)
    bar=p.title_bar;bar.setStyleSheet("background:#172341;border-bottom:1px solid #3c4e79;");bar.setFixedHeight(58)
    lay=bar.layout()
    if lay:
        while lay.count():
            it=lay.takeAt(0)
            if it.widget():it.widget().hide()
        lay.addWidget(brand_label());lay.addWidget(label("SmartIPTV",23,"#f1f3ff",700))
        bar.btn_back.setStyleSheet(BTN);bar.btn_back.setText(name(p,"back"));bar.btn_back.setIcon(icon("back"));lay.addWidget(bar.btn_back);bar.btn_back.show()
        lay.addStretch(1)
        menu=chrome_button("more",bar.show_menu,"Menu");bar._menu_source_btn=menu;lay.addWidget(menu)
        for b,key in ((bar.btn_vpn,"shield"),(bar.btn_min,"minimize"),(bar.btn_max,"maximize"),(bar.btn_close,"close")):
            b.setStyleSheet(BTN);b.setFixedSize(39,36);lay.addWidget(b);b.show()
            if key!="shield":b.setIcon(icon(key));b.setIconSize(QSize(20,20));b.setText("")
    mv=central.layout()
    fav=p._fav_strips.get("live",{}).get("outer")
    if fav:mv.removeWidget(fav)
    mv.removeWidget(p.splitter)
    shell=QWidget(central);shell.setObjectName("tvShell");shell.setStyleSheet(GLASS_PAGE+GLASS_RAIL+PANEL)
    root=QHBoxLayout(shell);root.setContentsMargins(17,14,17,17);root.setSpacing(16)
    rail=QFrame();rail.setObjectName("tvRail");rail.setAttribute(Qt.WidgetAttribute.WA_StyledBackground);rail.setFixedWidth(185)
    rl=QVBoxLayout(rail);rl.setContentsMargins(10,12,10,12);rl.setSpacing(6)
    p._tv_library_nav={};p._tv_library_keys=NavKeys(shell)
    def nav(k,cb):
        b=button(name(p,k),cb,k,39);b.setCheckable(k in ("tv","vod","series","storage","web"))
        b.setStyleSheet(BTN+"QPushButton{text-align:left;padding-left:9px;}");rl.addWidget(b)
        p._tv_library_nav[k]=b;p._tv_library_keys.watch(b);return b
    nav("home",p._show_home_menu)
    for mode in ("tv","vod","series","storage","web"):
        nav(mode,lambda m=mode:p._navigate_from_home(m))
    nav("guide",guide)
    nav("fav",lambda:_open_favorites(p))
    nav("history",p.open_watch_history)
    nav("record",lambda:_open_recordings(p))
    nav("accounts",p.open_account_manager)
    rl.addStretch(1);nav("settings",p.open_full_settings)
    root.addWidget(rail)
    area=QWidget();al=QVBoxLayout(area);al.setContentsMargins(0,0,0,0);al.setSpacing(11)
    header=QHBoxLayout();titlecol=QVBoxLayout();titlecol.setSpacing(3)
    p._tv_library_heading=label("",31,"#f3f4ff",700);p._tv_library_meta=label("",14,"#b7c8ec")
    titlecol.addWidget(p._tv_library_heading);titlecol.addWidget(p._tv_library_meta);header.addLayout(titlecol,1)
    for k,cb,tip in (("plus",p.open_account_manager,"Manage playlists"),("refresh",p.fetch_all,"Refresh playlist"),
                      ("guide",guide,"TV guide"),("settings",p.open_full_settings,"Settings")):
        b=chrome_button(k,cb,tip,42);header.addWidget(b);p._tv_library_keys.watch(b)
    al.addLayout(header)
    if fav:al.addWidget(fav)
    content=QHBoxLayout();content.setSpacing(11)
    cat_panel=QFrame();cat_panel.setObjectName("tvRail");cat_panel.setFixedWidth(195)
    cat_panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    cl=QVBoxLayout(cat_panel);cl.setContentsMargins(9,11,9,10);cl.setSpacing(6)
    cl.addWidget(label(lang_text(p,"Categories","دسته‌بندی‌ها"),18,"#e6edff",650))
    cats=QListWidget();cats.setStyleSheet(NAV_STYLE);cats.setIconSize(QSize(23,23));cl.addWidget(cats,1)
    p._tv_cat_list=cats;p._tv_cat_panel=cat_panel
    def on_cat(item):
        tid=p.get_current_tid();cat=item.data(Qt.ItemDataRole.UserRole)
        if not tid or not cat:return
        def enter():
            p.nav_state[tid]["level"]="items";p.nav_state[tid]["cat"]=cat
            p.searches[tid].clear();p.render_list(tid);refresh_library(p)
        p._check_parental_lock(cat,enter)
    cats.itemClicked.connect(on_cat);cats.itemActivated.connect(on_cat)
    content.addWidget(cat_panel);content.addWidget(p.splitter,1);al.addLayout(content,1)
    root.addWidget(area,1);mv.addWidget(shell,1)
    p._tv_library_shell=shell;p._tv_library_rail=rail
    p._tv_grid_keys=GridKeys(p)
    for tid,lw in p.lists.items():
        lw.setStyleSheet("QListWidget{background:transparent;color:#f1f4ff;border:none;outline:none;}")
        lw.setMouseTracking(True);lw.setItemDelegate(CatalogDelegate(p,tid,lw));lw.installEventFilter(p._tv_grid_keys)
        srch=p.searches[tid];srch.setStyleSheet(SEARCH);srch.setMinimumHeight(40)
        srch.setAccessibleName(lang_text(p,"Search content","جستجوی محتوا"))
        srch.setPlaceholderText(lang_text(p,"Search channels, movies or series…","جستجوی شبکه، فیلم یا سریال…"))
        srch.addAction(icon("search","#a9c1eb",32),QLineEdit.ActionPosition.LeadingPosition)
    for attr in ("_folder_list_movie","_folder_list_series"):
        w=getattr(p,attr,None)
        if w is not None:
            kind="movie" if attr.endswith("movie") else "series"
            w.setStyleSheet("QListWidget{background:transparent;color:#edf3ff;border:none;outline:none;}")
            w.setUniformItemSizes(True);w.setMouseTracking(True)
            w.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            w.setItemDelegate(LocalCatalogDelegate(p,w,kind));w.installEventFilter(p._tv_grid_keys)
            w._tv_local_sizer=LocalCatalogSizing(w)
            panel=w.parentWidget()
            if panel is not None and panel.layout() is not None:
                header=panel.layout().itemAt(0).widget()
                if header is not None and header.layout() is not None:
                    for title in header.findChildren(QLabel):
                        title.setText(lang_text(p,"Movies","فیلم‌ها") if kind=="movie" else name(p,"series"))
                        title.setStyleSheet("QLabel{font-size:16px;font-weight:600;color:#e7efff;background:transparent;border:none;}")
                    mark=QLabel();mark.setPixmap(icon(kind,"#bad2fb",36).pixmap(22,22));mark.setFixedSize(24,24)
                    mark.setStyleSheet("background:transparent;border:none;");header.layout().addWidget(mark)
            back=getattr(p,"_folder_back_"+kind,None)
            if back is not None:
                back.setText(name(p,"back"));back.setIcon(icon("back"));back.setIconSize(QSize(18,18))
                back.setFixedHeight(34);back.setStyleSheet(BTN+"QPushButton{padding:4px 7px;font-size:13px;}")
    for cb in p._country_filters.values():
        cb.setStyleSheet("QComboBox{background:#243657;color:#edf2ff;border:1px solid #5d74a4;border-radius:9px;padding:5px 9px;}QComboBox QAbstractItemView{background:#eef1fa;color:#14213a;}")
    p._tv_library_focus=LibraryKeys(p)
    for control in (*p._tv_library_nav.values(),cats,*p.lists.values(),*p.searches.values(),
                    getattr(p,"_folder_list_movie",None),getattr(p,"_folder_list_series",None)):
        if control is not None:control.installEventFilter(p._tv_library_focus)
    p._tv_skin=LegacySkin(p);QApplication.instance().installEventFilter(p._tv_skin)
    p.tabs.currentChanged.connect(lambda _:QTimer.singleShot(0,lambda:refresh_library(p)))
    p.left_stack.currentChanged.connect(lambda _:QTimer.singleShot(0,lambda:refresh_library(p)))
    p._root_stack.currentChanged.connect(lambda _:QTimer.singleShot(0,lambda:refresh_library(p)))
    p._tv_library_timer=QTimer(p);p._tv_library_timer.setInterval(1500)
    p._tv_library_timer.timeout.connect(lambda:refresh_library(p) if p._root_stack.currentIndex()==1 and p.isVisible() else None)
    p._tv_library_timer.start();QTimer.singleShot(0,lambda:refresh_library(p,True))

def _open_favorites(p):
    p._navigate_from_home("tv")
    def enter():
        p.nav_state["live"]["level"]="items";p.nav_state["live"]["cat"]=p._tv_fav_category
        p.searches["live"].clear();p.render_list("live");refresh_library(p)
    p._check_parental_lock(p._tv_fav_category,enter)

def _open_recordings(p):
    # Open the same existing recording folder via the application's main menu.
    import sys
    module=sys.modules.get(type(p).__module__)
    if module and hasattr(module,"open_folder") and hasattr(module,"RECORD_DIR"):
        module.open_folder(module.RECORD_DIR)
    else:p.open_schedule_dialog()

def _restyle_home(home,history,request_image,guide,recordings):
    # Use the first implementation's tested search and wallpaper integration.
    _first_apply_home(home,history,request_image,guide,recordings)
    p=home._player
    header=home._btn_home_min.parentWidget()
    if header and header.layout():header.layout().insertWidget(0,brand_label())
    for b,key in ((home._btn_hamburger,"more"),(home._btn_home_min,"minimize"),(home._btn_home_max,"maximize"),(home._btn_home_close,"close")):
        b.setText("");b.setIcon(icon(key));b.setIconSize(QSize(21,21));b.setToolTip(key.title())
    home._tv_rail.setStyleSheet(GLASS_RAIL)
    home._tv_hero.setMinimumHeight(185)
    # Brand-consistent buttons and a clear settings/guide structure.
    for b in home._tv_rail.findChildren(QAbstractButton):
        b.setMinimumHeight(37)
    home._tv_keys.watch(home._btn_home_vpn)
    home._search_results_list.installEventFilter(GridKeys(home._search_results_list))
    home._tv_refresh_timer.setInterval(1800)

_first_apply_home=apply_home
apply_home=_restyle_home

# Use a native QPainter hero with original layered TV and landscape artwork.
class ScenicHero(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.setMinimumSize(170,170);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r=QRectF(self.rect()).adjusted(1,1,-1,-1);w,h=r.width(),r.height()
        clip=QPainterPath();clip.addRoundedRect(r,20,20);p.setClipPath(clip)
        bg=QLinearGradient(r.topLeft(),r.bottomRight());bg.setColorAt(0,QColor("#17264e"));bg.setColorAt(.57,QColor("#3a2869"));bg.setColorAt(1,QColor("#111c3c"));p.fillRect(r,bg)
        glow=QRadialGradient(QPointF(w*.35,h*.48),max(w*.55,h));glow.setColorAt(0,QColor(129,76,216,160));glow.setColorAt(1,QColor(38,30,91,0));p.fillRect(r,glow)
        for j,(color,offset) in enumerate((("#7557bb",0),("#4789cb",16))):
            path=QPainterPath(QPointF(0,h*.84+offset));path.cubicTo(QPointF(w*.28,h*.10+offset),QPointF(w*.62,h*1.08+offset),QPointF(w,h*.18+offset))
            p.setPen(QPen(QColor(color),1.7));p.drawPath(path)
        screen=QRectF(w*.11,h*.11,w*.61,h*.70)
        p.setBrush(QColor("#0c142e"));p.setPen(QPen(QColor("#8198f3"),2));p.drawRoundedRect(screen,9,9)
        inner=screen.adjusted(6,6,-6,-6);p.save()
        sr=QPainterPath();sr.addRoundedRect(inner,4,4);p.setClipPath(sr)
        sky=QLinearGradient(inner.topLeft(),inner.bottomLeft());sky.setColorAt(0,QColor("#344986"));sky.setColorAt(.47,QColor("#d477c4"));sky.setColorAt(1,QColor("#233c66"));p.fillRect(inner,sky)
        def poly(points,col):
            pp=QPainterPath(QPointF(inner.left()+points[0][0]*inner.width(),inner.top()+points[0][1]*inner.height()))
            for x,y in points[1:]:pp.lineTo(inner.left()+x*inner.width(),inner.top()+y*inner.height())
            pp.closeSubpath();p.fillPath(pp,QColor(col))
        poly([(0,.8),(.2,.48),(.34,.62),(.56,.18),(.72,.53),(.86,.34),(1,.57),(1,1),(0,1)],"#303b6e")
        poly([(.44,.40),(.56,.18),(.68,.42),(.57,.34),(.51,.39)],"#e5d6ff")
        poly([(0,.9),(.23,.66),(.39,.89),(.67,.6),(.87,.75),(1,.61),(1,1),(0,1)],"#17284c")
        p.restore()
        p.setPen(QPen(QColor("#8499e3"),2.2));p.drawLine(QPointF(screen.center().x(),screen.bottom()),QPointF(screen.center().x(),screen.bottom()+8))
        p.drawLine(QPointF(screen.center().x()-25,screen.bottom()+8),QPointF(screen.center().x()+25,screen.bottom()+8))
        for i,k in enumerate(("movie","sports","nature")):
            card=QRectF(w*(.62+i*.102),h*(.40+i*.065),w*.15,h*.37)
            _paint_panel(p,card,("#4a4b86","#4e315f","#215565")[i],"#192642",("#a9b5fa","#e0a6e7","#7fdacd")[i],9)
            size=int(min(card.width(),card.height())*.52);icon(k,"#dbe6ff",64).paint(p,QRect(int(card.center().x()-size/2),int(card.center().y()-size/2),size,size))
        p.setClipping(False);p.setPen(QPen(QColor("#526ca1"),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(r,20,20);p.end()

SETTINGS_KEYS=("sliders","accounts","guide","shield","image","lock","key","folder","cc","ai","audio","brightness","cloud","language","info")
def apply_settings(dlg):
    if getattr(dlg,"_tv_settings_done",False):return
    dlg._tv_settings_done=True
    p=dlg.player;nav=dlg.nav;stack=dlg.stack
    outer=dlg.findChild(QWidget,"outer")
    if outer is None:return
    outer.setStyleSheet("QWidget#outer{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #111b35,stop:1 #21183c);border:1px solid #5d72a5;border-radius:20px;}")
    outer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    if dlg.layout() is None:
        layout=QVBoxLayout(dlg);layout.setContentsMargins(0,0,0,0);layout.addWidget(outer)
    body=nav.parentWidget();bl=body.layout() if body else None
    if bl is None:return
    bl.removeWidget(nav);bl.removeWidget(stack)
    for i in reversed(range(bl.count())):
        it=bl.takeAt(i)
        if it.widget():it.widget().hide()
    bl.setContentsMargins(15,13,15,12);bl.setSpacing(13)
    rail=QFrame();rail.setObjectName("tvRail");rail.setStyleSheet(GLASS_RAIL);rail.setFixedWidth(270)
    rl=QVBoxLayout(rail);rl.setContentsMargins(9,10,9,10);rl.setSpacing(7)
    rl.addWidget(label(lang_text(p,"Settings","تنظیمات"),22,"#eff3ff",700))
    search=QLineEdit();search.setPlaceholderText(lang_text(p,"Find a setting…","جستجوی تنظیمات…"));search.setStyleSheet(SEARCH);rl.addWidget(search)
    nav.setParent(rail);nav.setMinimumWidth(0);nav.setMaximumWidth(16777215);nav.setStyleSheet(NAV_STYLE);nav.setIconSize(QSize(24,24))
    for i in range(nav.count()):
        item=nav.item(i);item.setText(clean_chrome_text(item.text()));item.setToolTip(item.text());item.setIcon(icon(SETTINGS_KEYS[i] if i<len(SETTINGS_KEYS) else "settings"));item.setSizeHint(QSize(235,40))
    nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);nav.setTextElideMode(Qt.TextElideMode.ElideRight)
    rl.addWidget(nav,1);nav.show();bl.addWidget(rail)
    right=QWidget();r=QVBoxLayout(right);r.setContentsMargins(10,4,5,0);r.setSpacing(11)
    heading=label("",26,"#f4f5ff",700);heading.setWordWrap(True);r.addWidget(heading)
    sub=label(lang_text(p,"Configure SmartIPTV","مدیریت امکانات SmartIPTV"),13,"#afc2e9");r.addWidget(sub)
    stack.setParent(right);r.addWidget(stack,1);stack.show();bl.addWidget(right,1)
    def selected(row):
        if row>=0 and nav.item(row):heading.setText(nav.item(row).text())
    nav.currentRowChanged.connect(selected);selected(nav.currentRow())
    def search_settings(text):
        text=text.casefold().strip()
        for i in range(nav.count()):nav.item(i).setHidden(bool(text and text not in nav.item(i).text().casefold()))
    search.textChanged.connect(search_settings)
    dlg._tv_settings_search=search;dlg._tv_settings_heading=heading
    dlg._title_lbl.setText("SmartIPTV  /  "+lang_text(p,"Settings","تنظیمات"))
    dlg._title_lbl.setStyleSheet("font-size:19px;font-weight:650;color:#eff3ff;background:transparent;")
    screen=dlg.screen() or QApplication.primaryScreen()
    if screen:
        a=screen.availableGeometry();dlg.setMinimumSize(min(800,a.width()),min(500,a.height()))
        dlg.setMaximumSize(max(800,a.width()),max(500,a.height()));dlg.resize(min(1200,a.width()-20),min(800,a.height()-30))
    dlg.setStyleSheet(SURFACE+BTN+MENU_STYLE)

def xmltv_time(value):
    try:
        # Legacy EPG cache keeps 12 digits. Respect optional offsets when present.
        v=str(value).strip();dt=datetime.strptime(v[:12],"%Y%m%d%H%M")
        m=re.search(r"([+-])(\d{2})(\d{2})$",v)
        if m:
            offset=(int(m.group(2))*60+int(m.group(3)))*(1 if m.group(1)=="+" else -1)
            dt=dt.replace(tzinfo=timezone(timedelta(minutes=offset))).astimezone().replace(tzinfo=None)
        return dt
    except (ValueError,TypeError):return None

class GuideDialog(QDialog):
    """Full TV guide with proportional timeline, channel search, paging and real EPG metadata."""
    ROW_H=56;HOUR_W=168;PAGE=35
    def __init__(self,p,channels,play):
        super().__init__(p);self.p=p;self.channels=list(channels);self.play=play;self.day=0;self.page=0;self.selected=None
        self._tv_guide_keys=NavKeys(self)
        self.setWindowTitle(lang_text(p,"SmartIPTV · TV Guide","SmartIPTV · راهنمای برنامه‌ها"))
        self.setWindowIcon(brand_icon());self.setStyleSheet(SURFACE+BTN+MENU_STYLE)
        scr=p.screen() or QApplication.primaryScreen();a=scr.availableGeometry() if scr else QRect(0,0,1280,720)
        self.resize(min(1320,a.width()-30),min(820,a.height()-40));self.setMinimumSize(min(760,a.width()),min(480,a.height()))
        root=QVBoxLayout(self);root.setContentsMargins(18,16,18,16);root.setSpacing(11)
        h=QHBoxLayout();h.addWidget(brand_label());h.addWidget(label(lang_text(p,"TV Guide","راهنمای برنامه‌ها"),27,"#f0f3ff",700));h.addStretch(1)
        self.search=QLineEdit();self.search.setPlaceholderText(lang_text(p,"Find a channel","جستجوی شبکه"));self.search.setStyleSheet(SEARCH);self.search.setMaximumWidth(330);h.addWidget(self.search)
        h.addWidget(chrome_button("close",self.reject,"Close"));root.addLayout(h)
        days=QHBoxLayout();days.addWidget(chrome_button("left",lambda:self.change_day(-1),"Previous day"))
        self.day_label=label("",18,"#e5edff",650);days.addWidget(self.day_label)
        days.addWidget(chrome_button("right",lambda:self.change_day(1),"Next day"))
        days.addWidget(button(lang_text(p,"Today","امروز"),lambda:self.set_day(0),"guide"))
        days.addWidget(button(lang_text(p,"Now","اکنون"),self.scroll_now,"history"));days.addStretch(1)
        self.count=label("",13,"#b9c9eb");days.addWidget(self.count);days.addWidget(chrome_button("left",lambda:self.change_page(-1),"Previous channels"))
        days.addWidget(chrome_button("right",lambda:self.change_page(1),"Next channels"));root.addLayout(days)
        grid=QGridLayout();grid.setContentsMargins(0,0,0,0);grid.setSpacing(5)
        lab=label(lang_text(p,"Channels","شبکه‌ها"),16);lab.setMinimumHeight(34);grid.addWidget(lab,0,0)
        self.head=QScrollArea();self.head.setFixedHeight(40);self.head.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);self.head.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.head_content=QWidget();self.head.setWidget(self.head_content);grid.addWidget(self.head,0,1)
        self.ch_scroll=QScrollArea();self.ch_scroll.setFixedWidth(190);self.ch_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);self.ch_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.ch_content=QWidget();self.ch_scroll.setWidget(self.ch_content);grid.addWidget(self.ch_scroll,1,0)
        self.timeline=QScrollArea();self.timeline.setWidgetResizable(False);self.canvas=QWidget();self.timeline.setWidget(self.canvas);grid.addWidget(self.timeline,1,1)
        grid.setColumnStretch(1,1);grid.setRowStretch(1,1);root.addLayout(grid,1)
        self.timeline.horizontalScrollBar().valueChanged.connect(self.head.horizontalScrollBar().setValue)
        self.timeline.verticalScrollBar().valueChanged.connect(self.ch_scroll.verticalScrollBar().setValue)
        self.ch_scroll.verticalScrollBar().valueChanged.connect(self.timeline.verticalScrollBar().setValue)
        panel=QFrame();panel.setObjectName("tvRail");panel.setStyleSheet(GLASS_RAIL);pl=QVBoxLayout(panel);pl.setContentsMargins(15,11,15,11);pl.setSpacing(5)
        self.detail_title=label(lang_text(p,"Select a programme","یک برنامه انتخاب کنید"),19,"#f0f3ff",650);self.detail_title.setWordWrap(True);pl.addWidget(self.detail_title)
        self.detail=label("",13,"#c1d0ed");self.detail.setWordWrap(True);pl.addWidget(self.detail)
        actions=QHBoxLayout();self.watch=button(lang_text(p,"Watch channel","تماشای شبکه"),self.watch_selected,"play");self.watch.setEnabled(False);actions.addWidget(self.watch)
        self.record=button(lang_text(p,"Schedule recording","زمان‌بندی ضبط"),self.schedule_selected,"record");self.record.setEnabled(False);actions.addWidget(self.record)
        actions.addStretch(1);pl.addLayout(actions);root.addWidget(panel)
        self.search.textChanged.connect(lambda _:self.reset_search())
        self.draw()
        for control in self.findChildren(QAbstractButton):self._tv_guide_keys.watch(control)
        QTimer.singleShot(50,self.scroll_now)
    def set_day(self,n):self.day=max(-7,min(7,n));self.draw()
    def change_day(self,delta):self.set_day(self.day+delta)
    def change_page(self,delta):self.page=max(0,self.page+delta);self.draw()
    def reset_search(self):self.page=0;self.draw()
    def watch_selected(self):
        if self.selected:self.accept();self.play(self.selected)
    def schedule_selected(self):
        if self.selected:self.p.open_schedule_with_channel(self.selected)
    def select(self,ch,prog=None):
        self.selected=ch;self.watch.setEnabled(True);self.record.setEnabled(True)
        self.detail_title.setText(str((prog or {}).get("title") or ch.get("name","")))
        if prog:
            s=xmltv_time(prog.get("start"));e=xmltv_time(prog.get("stop"))
            tm=f"{s:%H:%M} – {e:%H:%M}" if s and e else ""
            self.detail.setText("  ·  ".join(x for x in (ch.get("name",""),tm,str(prog.get("desc",""))[:300]) if x))
        else:self.detail.setText(str(ch.get("category","")))
    def scroll_now(self):
        if self.day!=0:self.day=0;self.draw()
        now=datetime.now();self.timeline.horizontalScrollBar().setValue(max(0,int((now.hour+now.minute/60)*self.HOUR_W)-self.timeline.viewport().width()//3))
    def draw(self):
        for parent in (self.head_content,self.ch_content,self.canvas):
            for w in parent.findChildren(QWidget,options=Qt.FindChildOption.FindDirectChildrenOnly):w.hide();w.deleteLater()
        term=self.search.text().casefold().strip();filtered=[x for x in self.channels if not term or term in str(x.get("name","")).casefold()]
        pages=max(1,(len(filtered)+self.PAGE-1)//self.PAGE);self.page=min(self.page,pages-1)
        rows=filtered[self.page*self.PAGE:(self.page+1)*self.PAGE]
        day=(datetime.now()+timedelta(days=self.day)).replace(hour=0,minute=0,second=0,microsecond=0)
        self.day_label.setText(day.strftime("%Y-%m-%d"))
        self.count.setText(f"{len(filtered):,}  •  {self.page+1}/{pages}")
        width=24*self.HOUR_W;height=max(self.ROW_H,len(rows)*self.ROW_H)
        self.canvas.setFixedSize(width,height);self.head_content.setFixedSize(width,39);self.ch_content.setFixedSize(188,height)
        for h in range(24):
            l=label(f"{h:02}:00",14,"#c6d4fb",600);l.setParent(self.head_content);l.setGeometry(h*self.HOUR_W,0,self.HOUR_W-2,38);l.setAlignment(Qt.AlignmentFlag.AlignCenter);l.setStyleSheet("background:#253553;color:#d5e0ff;border-radius:7px;font-size:14px;");l.show()
        if not rows:
            l=label(lang_text(self.p,"No matching channels","شبکه‌ای یافت نشد"),17,"#b9c9e8");l.setParent(self.canvas);l.setGeometry(10,5,350,self.ROW_H);l.show()
        now=datetime.now()
        for i,ch in enumerate(rows):
            y=i*self.ROW_H;title=str(ch.get("name",""))
            b=button(title[:30],lambda c=ch:self.select(c),"tv",self.ROW_H-3);b.setParent(self.ch_content);b.setGeometry(1,y+1,185,self.ROW_H-3);b.setToolTip(title);self._tv_guide_keys.watch(b);b.show()
            base=QFrame(self.canvas);base.setGeometry(0,y,width,self.ROW_H-1);base.setStyleSheet("background:#1b2944;border-radius:5px;");base.show()
            for prog in self.p.epg_manager.get_programs(title):
                s=xmltv_time(prog.get("start"));e=xmltv_time(prog.get("stop"))
                if not s or not e or e<=day or s>=day+timedelta(days=1):continue
                start=max(0,(s-day).total_seconds()/3600);stop=min(24,(e-day).total_seconds()/3600)
                if stop<=start:continue
                x=int(start*self.HOUR_W);ww=max(4,int((stop-start)*self.HOUR_W)-2)
                current=s<=now<e
                txt=str(prog.get("title",""))
                b=button(txt,lambda c=ch,pr=prog:self.select(c,pr),None,self.ROW_H-5);b.setParent(self.canvas)
                b.setProperty("tvSurfaceManaged",True)
                b.setMinimumWidth(0);b.setGeometry(x+1,y+2,ww,self.ROW_H-5)
                b.setStyleSheet("QPushButton{background:"+("#405d9b" if current else "#283b60")+";color:#f1f4ff;border:1px solid "+("#9abaff" if current else "#40557f")+";border-radius:8px;padding:4px;text-align:left;font-size:13px;}QPushButton:hover,QPushButton:focus{background:#4d659b;border:2px solid #bacdff;}")
                b.setText(QFontMetrics(b.font()).elidedText(txt,Qt.TextElideMode.ElideRight,max(0,ww-12)));b.setToolTip(txt+f"\n{s:%H:%M} – {e:%H:%M}");self._tv_guide_keys.watch(b);b.show()
        if self.day==0:
            x=int((now.hour+now.minute/60)*self.HOUR_W);line=QFrame(self.canvas);line.setGeometry(x,0,2,height);line.setStyleSheet("background:#82d8ff;border:none;");line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents);line.show();line.raise_()
        self.timeline.verticalScrollBar().setValue(0)

def guide_for(player,dialog_cls=None):
    if not player.config_data.get("settings",{}).get("epg_url") and not getattr(player.epg_manager,"_data",{}):
        player.configure_epg();return
    channels=allowed_entries(player,player.all_data.get("live",[]))
    def play(ch):
        player._check_parental_lock(ch.get("category",""),lambda:player.play_channel_direct(ch))
    if not getattr(player.epg_manager,"_data",{}):
        QMessageBox.information(player,"TV Guide",lang_text(player,"EPG data is not loaded. Refresh the XMLTV source in settings.","داده‌های EPG بارگذاری نشده‌اند؛ منبع XMLTV را به‌روزرسانی کنید."))
        return
    GuideDialog(player,channels,play).exec()

def paint_glass(widget,event=None,radius=18):
    p=QPainter(widget);p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r=QRectF(widget.rect()).adjusted(.7,.7,-.7,-.7)
    grad=QLinearGradient(r.topLeft(),r.bottomRight());grad.setColorAt(0,QColor(27,39,72,248));grad.setColorAt(1,QColor(18,25,48,244))
    p.setBrush(grad);p.setPen(QPen(QColor("#7086bd"),1.2));p.drawRoundedRect(r,radius,radius);p.end()

def transport_bg(w,h):
    px=QPixmap(max(1,w),max(1,h));px.fill(Qt.GlobalColor.transparent)
    p=QPainter(px);p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r=QRectF(1,1,max(1,w-2),max(1,h-2));g=QLinearGradient(0,0,w,h);g.setColorAt(0,QColor(31,43,78,246));g.setColorAt(1,QColor(20,28,54,248))
    p.setPen(QPen(QColor("#607cb4"),1.5));p.setBrush(g);p.drawRoundedRect(r,18,18);p.end();return px

def _theme_color_values(style):
    # Preserve state semantics (red recording/error, green success, selection, alpha).
    if not style:return style
    surface_pairs={"248,251,255":"24,35,62","225,235,250":"19,28,52","235,243,255":"24,35,62",
      "238,244,253":"31,45,73","245,248,255":"29,40,69","210,228,252":"20,30,54","225,238,253":"28,39,70",
      "240,248,255":"29,41,69","250,250,250":"26,36,60","240,240,240":"29,39,67"}
    dark_fg={"#202020":"#eef2ff","#10151f":"#edf2ff","#14367D":"#b9d1ff","#1A4FBF":"#b9d1ff","#0D3C9E":"#a8c9ff",
             "#0a0e16":"#edf2ff","#111111":"#f1f3ff","#333333":"#dce4ff","#222222":"#e4ebff",
             "#444444":"#c7d4ee","#555555":"#c3d0eb","#666666":"#becbe5","#000000":"#eef2ff","#222":"#e3eaff","#333":"#d7e1fb"}
    def decl(match):
        prop,value=match.group(1),match.group(2);kind=prop.lower()
        if kind.startswith("background"):
            for src,dst in surface_pairs.items():
                value=re.sub(r"(?<![\d])"+src.replace(",",r"\s*,\s*")+r"(?![\d])",dst,value)
            value=re.sub(r"#(?:FFFFFF|F1F5FC|E7EFFD|F8FBFF|F5F5F5|FAFAFA|F0F0F0|EEEEEE|FFFFFF|FFF)\b","#1d2b48",value,flags=re.I)
            value=re.sub(r"rgba\(\s*255\s*,\s*255\s*,\s*255\s*,\s*(1[4-9]\d|2\d\d)\s*\)",lambda m:"rgba(31,44,74,"+m.group(1)+")",value)
        elif kind in ("color","selection-color"):
            for src,dst in dark_fg.items():value=re.sub(re.escape(src)+r"\b",dst,value,flags=re.I)
            value=re.sub(r"rgba\(\s*(?:80\s*,\s*90\s*,\s*120|40\s*,\s*50\s*,\s*80)\s*,\s*\d+\s*\)","#bbc9e7",value)
            value=re.sub(r"rgba\(\s*20\s*,\s*60\s*,\s*150\s*,\s*(\d+)\s*\)",lambda m:"rgba(181,205,255,"+m.group(1)+")",value)
            value=re.sub(r"rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*(1[2-9]\d|2\d\d)\s*\)",lambda m:"rgba(214,224,247,"+m.group(1)+")",value)
        elif "font" in kind:
            value=value.replace("Google Sans","Segoe UI")
        return prop+":"+value
    return re.sub(r"(?<![\w-])((?:background(?:-color)?|color|selection-color|font-family))\s*:\s*([^;}]+)",decl,style,flags=re.I)
darken_qss=_theme_color_values

class LegacySkin(QObject):
    """Uniform styling of every app-owned dialog/menu and all secondary chrome."""
    _names={"TVOSDMenu","FullscreenInfoBar","_FloatingControlBar","_MiniControlBar","_MiniOSDBar",
        "_QuickSearchBar","_WinControlPill","_SignalInfoOverlay","ChannelInfoOverlay","ChannelPreviewCard",
        "BrowserTab","BrowserPanel","PiPSingleWindow","MultiViewWindow","MiniPlayerWindow","CloudBackupPanel",
        "_ResizableSearchPanel","_GlassTip","ToastOSD","HUDOverlay","SBlockPopup","_VpnMsgDialog","_ConfirmDialog"}
    _exclude={"SubtitleOverlay","VideoWidget","_VideoWallpaperWindow","_FullscreenVideoWindow"}
    def __init__(self,parent=None):
        super().__init__(parent);self._busy=False
    def eventFilter(self,obj,event):
        if self._busy:return False
        if not isinstance(obj,QWidget):return False
        parent=obj
        while parent is not None:
            if parent.property("tvTransportManaged") or parent.property("tvSurfaceManaged"):return False
            parent=parent.parentWidget()
        et=event.type()
        if et==QEvent.Type.Show and (isinstance(obj,(QDialog,QMenu)) or type(obj).__name__ in self._names):
            self._busy=True
            try:self.apply(obj)
            finally:self._busy=False
        elif et==QEvent.Type.Show and isinstance(obj,(QAbstractButton,QLabel,QLineEdit,QComboBox,QScrollArea)):
            # Dynamic children (e.g. channel preview, menu actions, browser tabs).
            parent=obj
            while parent is not None:
                if type(parent).__name__ in self._exclude:break
                if isinstance(parent,(QDialog,QMenu)) or type(parent).__name__ in self._names:
                    self._busy=True
                    try:self.style_widget(obj)
                    finally:self._busy=False
                    break
                parent=parent.parentWidget()
        return False
    def style_widget(self,w):
        if type(w).__name__ in self._exclude:return
        parent=w
        while parent is not None:
            if parent.property("tvTransportManaged") or parent.property("tvSurfaceManaged"):return
            parent=parent.parentWidget()
        if w.objectName() in ("tvShell","tvRail"):return
        old=w.styleSheet();new=_theme_color_values(old)
        if old!=new:w.setStyleSheet(new)
        if isinstance(w,QMenu):
            w.setStyleSheet(MENU_STYLE)
            for act in w.actions():
                if not act.isSeparator() and act.icon().isNull():
                    k,_=key_for_label(act.text())
                    if k:act.setIcon(icon(k))
        elif isinstance(w,QAbstractButton):
            # Source buttons are TVPushButton and retain dynamic text. Native Qt
            # dialog buttons and new controls can use standard icon metadata.
            if not isinstance(w,TVPushButton) and w.icon().isNull():
                k,display=icon_for_text(w.text(),w.toolTip())
                if k:w.setIcon(icon(k));w.setIconSize(QSize(18,18))
            if not old and not w.objectName():w.setStyleSheet(BTN)
        elif isinstance(w,QDialog):
            if not w.windowIcon().isNull():pass
            else:w.setWindowIcon(brand_icon())
    def apply(self,root):
        if isinstance(root,QMenu):
            self.style_widget(root);return
        if isinstance(root,QDialog):
            old=root.styleSheet()
            if not root.property("tvSurface"):
                root.setProperty("tvSurface",True);root.setStyleSheet(SURFACE+BTN+_theme_color_values(old))
        self.style_widget(root)
        for w in root.findChildren(QWidget):
            # Never touch subtitle overlay styles, native video or embedded web contents.
            parent=w;excluded=False
            while parent is not None and parent is not root:
                if type(parent).__name__ in self._exclude:excluded=True;break
                parent=parent.parentWidget()
            if not excluded:self.style_widget(w)
        if type(root).__name__=="TVOSDMenu":
            for key,btn in getattr(root,"_type_btns",{}).items():btn.setIcon(icon(key));btn.setIconSize(QSize(19,19))
            for attr in ("cat_list","item_list"):
                w=getattr(root,attr,None)
                if w:w.setStyleSheet(NAV_STYLE)
        if isinstance(root,QDialog):root.setWindowIcon(brand_icon())

def setup_application(app):
    install_fonts(app)
    app.setWindowIcon(brand_icon())
    pal=app.palette()
    for role,color in ((QPalette.ColorRole.Window,"#15213c"),(QPalette.ColorRole.WindowText,"#edf2ff"),
                       (QPalette.ColorRole.Base,"#1a2845"),(QPalette.ColorRole.AlternateBase,"#223252"),
                       (QPalette.ColorRole.Text,"#eaf0ff"),(QPalette.ColorRole.Button,"#263659"),
                       (QPalette.ColorRole.ButtonText,"#f1f4ff"),(QPalette.ColorRole.Highlight,"#526ead"),
                       (QPalette.ColorRole.HighlightedText,"#ffffff"),(QPalette.ColorRole.ToolTipBase,"#243354"),
                       (QPalette.ColorRole.ToolTipText,"#f3f5ff")):
        pal.setColor(role,QColor(color))
    app.setPalette(pal)

def style_osd(osd):
    osd.setStyleSheet(SURFACE+BTN+NAV_STYLE)
    for w in (osd.cat_list,osd.item_list):w.setStyleSheet(NAV_STYLE)
    for key,b in osd._type_btns.items():b.setIcon(icon(key));b.setIconSize(QSize(20,20))
    osd.osd_close_btn.setToolTip("Close")

def player_dock_actions(ctrl):
    # Preserve the mature playback controller and expose every advanced function
    # through a compact, keyboard-operable quick-action strip.
    if getattr(ctrl,"_tv_actions",None):return
    fs=ctrl._fs;p=getattr(fs,"_player_ref",None)
    if not p:return
    w=QWidget(fs);w.setObjectName("tvPlayerActions");w.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    w.setStyleSheet("QWidget#tvPlayerActions{background:rgba(25,36,66,245);border:1px solid #657eb5;border-radius:15px;}"+BTN)
    l=QHBoxLayout(w);l.setContentsMargins(8,6,8,6);l.setSpacing(6)
    for key,cb,tip in (
        ("tv",p.toggle_osd,"Channels"),("guide",p.open_epg_dialog,"Now and next"),
        ("fav",lambda:_favorite_current(p),"Favorite"),("record",p.start_stop_recording,"Record"),
        ("history",lambda:p.return_to_live() if p.is_timeshifting else p.timeshift_back(30),"Timeshift / Live"),
        ("pip",p.toggle_pip,"Picture in picture"),("multiview",p.open_multiview_dialog,"MultiView"),
        ("cc",p.show_subtitle_menu,"Subtitles"),("sliders",p.open_video_filters_dialog,"Video settings"),
        ("audio",p.open_equalizer_dialog,"Audio settings"),("cast",p.open_cast_dialog,"Cast"),
        ("settings",p.open_full_settings,"Settings")):
        b=chrome_button(key,cb,tip,37);l.addWidget(b)
        # Keep overlays active while the mouse is using these controls.
        b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    w.adjustSize();w.hide();ctrl._tv_actions=w
    ctrl._tv_action_filter=DockActionFilter(ctrl);ctrl.installEventFilter(ctrl._tv_action_filter);w.installEventFilter(ctrl._tv_action_filter)
def _favorite_current(p):
    ch=p.current_playing_channel
    if not ch:return
    exists=any(x.get("url")==ch.get("url") for x in p.favorites)
    p.toggle_favorite(ch,not exists)

class DockActionFilter(QObject):
    def __init__(self,ctrl):super().__init__(ctrl);self.ctrl=ctrl
    def eventFilter(self,obj,e):
        c=self.ctrl;w=getattr(c,"_tv_actions",None)
        if not w:return False
        if obj is c and e.type() in (QEvent.Type.Show,QEvent.Type.Move,QEvent.Type.Resize):
            if c.isVisible():
                w.adjustSize();w.move(max(0,(c._fs.width()-w.width())//2),max(4,c.y()-w.height()-8));w.show();w.raise_()
        elif obj is c and e.type()==QEvent.Type.Hide:w.hide()
        elif obj is w and e.type()==QEvent.Type.Enter:c._hide_t.stop()
        elif obj is w and e.type()==QEvent.Type.Leave:c._hide_t.start()
        return False


# --- Native player chrome / secondary view adapters ---
def style_browser(tab):
    tab.setStyleSheet("BrowserTab{background:#121d36;}"+SURFACE+BTN)
    if hasattr(tab,"url_bar"):tab.url_bar.setStyleSheet(SEARCH);tab.url_bar.setMinimumHeight(36)
    nav=getattr(tab,"_nav_bar",None)
    if nav:
        nav.setStyleSheet("background:#1d2948;border:none;border-bottom:1px solid #465d90;")
        nav.setMinimumHeight(46)
    strip=getattr(tab,"_site_strip_scroll",None)
    if strip:strip.setStyleSheet("QScrollArea{background:#172340;border:none;}")
    if hasattr(tab,"_load_progress"):
        tab._load_progress.setStyleSheet("QProgressBar{border:0;background:#203253;}QProgressBar::chunk{background:#9e9fff;}")
    if hasattr(tab,"_fail_bar"):tab._fail_bar.setStyleSheet("background:#352945;border-bottom:1px solid #976c95;")

def style_osd(osd):
    if getattr(osd,"_tv_osd_done",False):return
    osd._tv_osd_done=True
    osd.setStyleSheet(SURFACE+BTN+NAV_STYLE)
    for w in (osd.cat_list,osd.item_list):w.setStyleSheet(NAV_STYLE)
    for key,b in osd._type_btns.items():b.setIcon(icon(key));b.setIconSize(QSize(20,20))
    osd.osd_close_btn.setToolTip("Close")
    bg=osd.layout().itemAt(0).widget()
    main=bg.layout() if bg else None
    if main:
        search=QLineEdit();search.setStyleSheet(SEARCH);search.setMinimumHeight(32)
        search.setPlaceholderText(lang_text(osd.player,"Find a channel or programme","جستجوی شبکه یا برنامه"))
        main.insertWidget(0,search)
        info=label("",13,"#bfd4ff");info.setWordWrap(True);info.setMaximumHeight(48)
        main.addWidget(info)
        osd._tv_osd_search=search;osd._tv_osd_epg=info
        def search_items(text):
            term=text.casefold().strip()
            for lw in (osd.cat_list,osd.item_list):
                for i in range(lw.count()):
                    item=lw.item(i);item.setHidden(bool(term and term not in item.text().casefold()) if lw is osd.item_list else False)
        search.textChanged.connect(search_items)

def update_osd_now(osd,ch):
    info=getattr(osd,"_tv_osd_epg",None)
    if info is None:return
    p=osd.player;manager=getattr(p,"epg_manager",None)
    if not manager or not ch:
        info.clear();return
    current=manager.get_current_program(ch.get("name","")) or {}
    nxt=manager.get_next_program(ch.get("name","")) or {}
    text=[]
    if current.get("title"):text.append(lang_text(p,"Now: ","اکنون: ")+current["title"])
    if nxt.get("title"):text.append(lang_text(p,"Next: ","بعدی: ")+nxt["title"])
    info.setText("   ·   ".join(text))

def normalize_xmltv_time(value):
    dt=xmltv_time(value)
    return dt.strftime("%Y%m%d%H%M") if dt else ""

def _move_controls(container,layout,widgets):
    for w in widgets:
        if w is None:continue
        w.setParent(container);layout.addWidget(w);w.show()

def modernize_transport(c):
    if getattr(c,"_tv_transport_done",False):return
    fs=c._fs;p=getattr(fs,"_player_ref",None)
    # Detach the original irregular geometry, while reusing the actual control
    # widgets/signals and the mature playback controller.
    outer=c.layout()
    if outer:
        while outer.count():
            it=outer.takeAt(0)
            if it.widget():it.widget().hide()
    c._tv_transport_done=True
    c._logo.setParent(c);c._logo.show()
    c._htitle.setParent(c);c._htitle.show()
    c._clock_lbl.setParent(c);c._clock_lbl.show()
    for attr in ("_seek_container","_transport_container","_img_panel"):
        getattr(c,attr).setParent(c);getattr(c,attr).show()
    # Rehost all actual advanced playback controls, not mock buttons.
    c._tv_tools=QWidget(c);tl=QHBoxLayout(c._tv_tools);tl.setContentsMargins(0,0,0,0);tl.setSpacing(5)
    items=[getattr(c,n,None) for n in ("_bsub","_basp","_brec","_baudio","_bpip","_bshot","_bsleep","_bdl","_bcast")]
    _move_controls(c._tv_tools,tl,items)
    if p:
        for key,cb,tip in (
            ("tv",p.toggle_osd,"Channels"),("guide",p.open_epg_dialog,"Now and next"),
            ("fav",lambda:_favorite_current(p),"Favorite"),("multiview",p.open_multiview_dialog,"MultiView"),
            ("sliders",p.open_video_filters_dialog,"Video settings"),("settings",p.open_full_settings,"Settings")):
            tl.addWidget(chrome_button(key,cb,tip,33))
    tl.addStretch(1);c._tv_tools.show()
    c._tv_volume=QWidget(c);vl=QHBoxLayout(c._tv_volume);vl.setContentsMargins(0,0,0,0);vl.setSpacing(5)
    c._vol_sl.setOrientation(Qt.Orientation.Horizontal)
    _move_controls(c._tv_volume,vl,[c._lv,c._vol_sl,c._vol_lbl]);c._tv_volume.show()
    c._vol_sl.setStyleSheet(SURFACE)
    c._tv_speed=QWidget(c);sl=QHBoxLayout(c._tv_speed);sl.setContentsMargins(0,0,0,0);sl.setSpacing(3)
    _move_controls(c._tv_speed,sl,[c._sl_speed,c._lspeed]);c._tv_speed.show()
    c._tv_speed.setToolTip("Playback speed")
    c._vtitle_w.setParent(c);c._vtitle_w.show()
    c._lbl_vinfo.setParent(c);c._lbl_vinfo_arm.setParent(c)
    c._lbl_url.setParent(c)
    c._btn_col_w.hide();c._vol_col_w.hide()
    # New minimum height makes the 4 rows legible; keep persisted width and position.
    c.setMinimumHeight(180 if c._fixed_scale is None else 145)
    c.resize(max(c.width(),720 if c._fixed_scale is None else 560),max(c.height(),c.minimumHeight()))
    reflow_transport(c)

def reflow_transport(c):
    if not getattr(c,"_tv_transport_done",False) or not hasattr(c,"_tv_speed"):return
    W,H=c.width(),c.height()
    if W<100 or H<100:return
    if getattr(c,"_tv_reflowing",False):return
    pad=10;inner=W-2*pad
    head_h=44;seek_h=25;tr_h=34;tool_h=35
    img_h=max(24,H-head_h-seek_h-tr_h-tool_h-15)
    logo=38;c._logo.setFixedSize(logo,logo);c._logo.move(pad,8)
    c._htitle.setGeometry(pad+logo+10,5,max(60,W-logo-190),26)
    c._htitle.setStyleSheet("color:#f4f6ff;font-size:16px;font-weight:650;background:transparent;")
    c._clock_lbl.setGeometry(W-122,6,108,26)
    c._clock_lbl.setStyleSheet("color:#d8e6ff;font-size:15px;font-weight:600;background:transparent;")
    c._vtitle_w.setGeometry(pad+logo+10,29,max(60,int(W*.48)-logo),18)
    c._lbl_vinfo.setGeometry(max(70,int(W*.52)),29,max(70,int(W*.24)),17)
    c._lbl_vinfo_arm.setGeometry(max(70,int(W*.77)),29,max(50,int(W*.21)),17)
    c._lbl_url.setGeometry(pad+logo+10,29,max(60,int(W*.47)-logo),17)
    # URL is still available through the existing copy action; metadata remains visible.
    c._seek_container.setGeometry(pad,head_h,inner,seek_h)
    y=head_h+seek_h
    vol_w=min(190,max(100,int(W*.23)));speed_w=min(110,max(70,int(W*.14)))
    c._transport_container.setGeometry(pad,y,max(100,inner-vol_w-speed_w-8),tr_h)
    c._tv_volume.setGeometry(W-pad-vol_w-speed_w,y,vol_w,tr_h)
    c._vol_sl.setOrientation(Qt.Orientation.Horizontal);c._vol_sl.setFixedWidth(max(34,vol_w-75));c._vol_sl.setStyleSheet(SURFACE)
    c._tv_speed.setGeometry(W-pad-speed_w,y,speed_w,tr_h)
    c._sl_speed.setFixedWidth(max(26,speed_w-37))
    y+=tr_h
    c._tv_tools.setGeometry(pad,y,inner,tool_h)
    # Resize controls consistently to fit the available toolbar width.
    n=sum(1 for i in range(c._tv_tools.layout().count()) if c._tv_tools.layout().itemAt(i).widget())
    dim=max(19,min(42,(inner-(n-1)*5)//max(1,n)))
    for b in c._tv_tools.findChildren(QAbstractButton):
        b.setFixedSize(dim,29);b.setIconSize(QSize(max(13,dim-9),max(13,dim-9)))
    y+=tool_h
    c._img_panel.setGeometry(pad,y,inner,max(23,min(img_h,H-y-5)))
    c._logo.raise_();c._htitle.raise_();c._clock_lbl.raise_()
    for x in (c._seek_container,c._transport_container,c._tv_volume,c._tv_speed,c._tv_tools,c._img_panel):x.raise_()

def rect_grips(c):
    if not hasattr(c,"_edge_grips"):return
    W,H,E=c.width(),c.height(),c._GRIP_TH;half=E//2;g=c._edge_grips
    for key,rect in {"left":(0,E,E,max(1,H-2*E)),"right":(W-E,E,E,max(1,H-2*E)),
        "top":(E,0,max(1,W-2*E),E),"bottom":(E,H-E,max(1,W-2*E),E),
        "top-left":(0,0,E,E),"top-right":(W-E,0,E,E),
        "bottom-left":(0,H-E,E,E),"bottom-right":(W-E,H-E,E,E)}.items():
        if key in g:g[key].setGeometry(*rect);g[key].raise_()

def style_mini_bar(c):
    c.setFixedHeight(47);c.resize(max(420,c.width()),47)
    c.setStyleSheet("QWidget#_miniBarBg{background:rgba(25,36,64,245);border:1px solid #657eb4;border-radius:13px;}"
        "QPushButton{background:#293a5d;color:#eef3ff;border:1px solid #49618c;border-radius:7px;padding:2px;}"
        "QPushButton:hover,QPushButton:focus{background:#455f99;border-color:#acc3ff;}"
        "QLabel{color:#e1eaff;background:transparent;border:none;font-size:12px;}")
    for n in ("_bplay","_bvol","_bshot","_bsleep","_bmax","_bclose"):
        w=getattr(c,n,None)
        if w:w.setFixedWidth(29);w.setMinimumHeight(28)
    if hasattr(c,"_vol_sl"):c._vol_sl.setFixedWidth(72)
    if hasattr(c,"_bg"):c._bg.setGeometry(c.rect())

# Styles applied by dynamically scaled legacy button callbacks are converted at
# assignment, so the theme cannot revert on resizing or playback-state changes.
def _tv_button_set_style(self,style):
    QPushButton.setStyleSheet(self,_theme_color_values(style))
TVPushButton.setStyleSheet=_tv_button_set_style


# Final icon pass: preserve source widget text/logic; render app chrome as SVG.
ICONS.update({
 "warning": '<path d="M12 3 2 21h20zM12 9v5m0 3v.1"/>',
 "loading": '<path d="M12 3a9 9 0 1 1-9 9" stroke-dasharray="4 2"/>',
 "live": '<circle cx="12" cy="12" r="4" fill="currentColor"/><circle cx="12" cy="12" r="8"/>',
 "resize": '<path d="M3 9V3h6m6 18h6v-6M3 3l18 18"/>',
 "bookmark": '<path d="M6 3h12v18l-6-4-6 4z"/>',
 "merge": '<path d="M4 5h4l4 7 4 7h4m-16 0h4l4-7 4-7h4m-3-3 3 3-3 3m0 8 3 3-3 3"/>',
 "package": '<path d="m3 7 9-5 9 5v10l-9 5-9-5zm0 0 9 5 9-5m-9 5v10M7 4.8l9 5"/>',
 "wrench": '<path d="M14 4a5 5 0 0 0-5 6L3 16a3 3 0 0 0 4 4l6-6a5 5 0 0 0 6-5l-4 3-3-3z"/>',
 "mic": '<rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2m-7 9v3m-4 0h8"/>',
 "trophy": '<path d="M7 3h10v7a5 5 0 0 1-10 0zm0 2H3v3a5 5 0 0 0 4 5m10-8h4v3a5 5 0 0 1-4 5m-5 2v5m-4 0h8"/>',
 "swap": '<path d="M3 7h18l-4-4m4 4-4 4M21 17H3l4-4m-4 4 4 4"/>',
 "snap": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/>',
 "flash": '<path d="m13 2-9 12h7l-1 8 10-13h-7z"/>',
 "test": '<path d="M9 3h6m-5 0v7l-6 10h16l-6-10V3M7 16h10"/>',
 "help": '<circle cx="12" cy="12" r="9"/><path d="M9 8a3 3 0 1 1 4 3c-1 1-1 1-1 3m0 3v.1"/>',
})
GLYPHS.update({
 "⚠":"warning","⏳":"loading","●":"live","⦿":"live","↔":"resize","↕":"resize",
 "🔖":"bookmark","🔀":"merge","📦":"package","🔧":"wrench","🎙":"mic","🎛":"sliders",
 "🎥":"movie","🎨":"image","🏆":"trophy","📉":"chart","📥":"download","⇄":"swap",
 "⏱":"timer","◀":"back","⛔":"stop","⬅":"back","🔙":"back","🧪":"test","🖼":"image",
 "▭":"restore","◧":"snap","◨":"snap","➖":"minimize","⟵":"back","⟶":"right",
 "🖥":"tv","🗖":"maximize","⚡":"flash","❓":"help",
})
_old_icon_for_text=icon_for_text
def icon_for_text(text,tooltip=""):
    t=str(text or "").strip().replace("\ufe0f","").replace("\ufe0e","")
    if t.startswith("🌐Sub"):return "web",t[1:].strip()
    return _old_icon_for_text(text,tooltip)

def clean_chrome_text(text):
    k,display=icon_for_text(text)
    return display if k and display else str(text or "")

def catalog_key(kind,ch):
    if kind in ("vod","movie"):return "movie"
    if kind in ("series","episode"):return "series"
    k=category_key(" ".join(str(ch.get(x,"")) for x in ("category","group","name")))
    return "tv" if k=="playlist" else k

def catalog_fallback(tid,ch,size):
    return icon(catalog_key(tid,ch),"#b9d1ff",max(24,int(size)))

from PyQt6.QtWidgets import QStyleOptionToolButton
class TVToolButton(QToolButton):
    def paintEvent(self,event):
        if not self.icon().isNull():return super().paintEvent(event)
        key,display=icon_for_text(self.text(),self.toolTip())
        if not key:return super().paintEvent(event)
        opt=QStyleOptionToolButton();self.initStyleOption(opt)
        opt.text=display
        sz=max(10,min(22,self.width()-7,self.height()-6))
        opt.icon=icon(key,"#e3ebff",max(32,sz*2));opt.iconSize=QSize(sz,sz)
        if not display:opt.toolButtonStyle=Qt.ToolButtonStyle.ToolButtonIconOnly
        p=QStylePainter(self);p.drawComplexControl(QStyle.ComplexControl.CC_ToolButton,opt);p.end()

class TVLabel(QLabel):
    def paintEvent(self,event):
        t=self.text()
        if not t or "<" in t or (self.pixmap() is not None and not self.pixmap().isNull()):
            return super().paintEvent(event)
        key,display=icon_for_text(t)
        if not key or t.strip() in ("+","-","—","–","CC"):return super().paintEvent(event)
        if self.textInteractionFlags() & (Qt.TextInteractionFlag.TextSelectableByMouse|Qt.TextInteractionFlag.TextSelectableByKeyboard):
            return super().paintEvent(event)
        r=self.contentsRect().adjusted(self.margin(),self.margin(),-self.margin(),-self.margin())
        if r.width()<12 or r.height()<12:return super().paintEvent(event)
        f=self.font();fm=QFontMetrics(f);sz=max(12,min(32,r.height()-2,max(13,fm.height())))
        p=QPainter(self);opt=QStyleOption();opt.initFrom(self)
        self.style().drawPrimitive(QStyle.PrimitiveElement.PE_Widget,opt,p,self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setFont(f)
        color="#ffcb72" if key=="warning" else "#ff6d8c" if key=="live" else "#c4d9ff"
        align=self.alignment()
        if not display:
            icon(key,color,max(32,sz*2)).paint(p,QRect(r.center().x()-sz//2,r.center().y()-sz//2,sz,sz))
        else:
            width=min(r.width(),sz+6+fm.horizontalAdvance(display))
            x=r.x() if align & Qt.AlignmentFlag.AlignLeft else r.right()-width+1 if align & Qt.AlignmentFlag.AlignRight else r.center().x()-width//2
            y=r.y() if self.wordWrap() else r.center().y()-sz//2
            icon(key,color,max(32,sz*2)).paint(p,QRect(x,y,sz,sz))
            textrect=QRect(x+sz+6,r.y(),max(1,r.right()-x-sz-5),r.height())
            p.setPen(self.palette().color(QPalette.ColorRole.WindowText))
            flags=int(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
            if self.wordWrap():flags|=int(Qt.TextFlag.TextWordWrap)
            p.drawText(textrect,flags,display)
        p.end()

_old_style_widget=LegacySkin.style_widget
def _polished_style_widget(self,w):
    _old_style_widget(self,w)
    if isinstance(w,QMenu):
        for act in w.actions():
            if act.isSeparator():continue
            k,display=icon_for_text(act.text())
            if k and display:
                act.setIcon(icon(k));act.setText(display)
LegacySkin.style_widget=_polished_style_widget

# TV Glass 3: adaptive auxiliary surfaces and native vector chrome.
from tv_surfaces import install as _install_tv_surfaces
_install_tv_surfaces(globals())
from tv_transport import install as _install_tv_transport
_install_tv_transport(globals())
del _install_tv_transport
