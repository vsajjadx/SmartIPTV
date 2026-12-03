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
            scroll=getattr(self.home,"_tv_scroll",None)
            if scroll and scroll.isAncestorOf(best):scroll.ensureWidgetVisible(best,20,20)
        return True

class GridKeys(QObject):
    def eventFilter(self,obj,e):
        if e.type()==QEvent.Type.KeyPress and e.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Select):
            if isinstance(obj,QListWidget) and obj.currentItem():
                obj.itemClicked.emit(obj.currentItem());return True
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
