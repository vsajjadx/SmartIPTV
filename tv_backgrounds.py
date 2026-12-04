"""SmartIPTV's self-contained 50-piece television background collection.

All artwork is original procedural vector artwork. No file browser, remote
wallpaper, media decoder, external window, audio stream or download is needed.
The same renderer produces the previews and the actual backgrounds.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
import random
import time

from PyQt6.QtCore import Qt, QObject, QEvent, QTimer, QSize, QRectF, QPointF
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QLinearGradient, QRadialGradient, QImage, QPixmap
from PyQt6.QtWidgets import (QApplication,QWidget,QDialog,QLabel,QFrame,QVBoxLayout,QHBoxLayout,
    QGridLayout,QScrollArea,QPushButton,QToolButton,QButtonGroup,QSizePolicy,QAbstractButton)

TAU=math.tau
W=1600.
H=900.
DEFAULT_ID="midnight-glass"

@dataclass(frozen=True)
class Wallpaper:
    id:str
    en:str
    fa:str
    family:str
    palette:tuple[str,str,str,str]
    seed:int
    animated:bool=False
    period:float=18.

# The entries are curated, not arbitrary colors randomized at startup.
# Each has a fixed composition, palette and deterministic seed.
def art(id,en,fa,family,base,shade,accent,light,seed,moving=False,period=18.):
    return Wallpaper(id,en,fa,family,(base,shade,accent,light),seed,moving,period)

CATALOG=(
 art("oled-waves","OLED Black Waves","موج‌های مشکی OLED","ribbon","#070b13","#101a29","#286a86","#7ba6bb",1),
 art("midnight-glass","Midnight Glass","شیشهٔ نیمه‌شب","glass","#0b1429","#201a39","#4662a9","#a29be5",2),
 art("soft-blue-glow","Soft Blue Glow","تابش آبی ملایم","nebula","#081523","#112441","#19639b","#64aada",3),
 art("purple-lines","Purple Ambient Lines","خطوط بنفش محیطی","contour","#100b1f","#231c3d","#6047a3","#b194d5",4),
 art("deep-space","Deep Space Panel","پنل فضای عمیق","orbital","#050a17","#15233b","#3a629b","#8aaad7",5),
 art("graphite-flow","Graphite Flow","جریان گرافیتی","prism","#0b1018","#1f2732","#465c76","#9aaebf",6),
 art("studio-grid","Studio Light Grid","شبکهٔ نور استودیو","grid","#071725","#172638","#236a80","#68b5c2",7),
 art("signal-spectrum","Signal Spectrum","طیف سیگنال","spectrum","#0b1427","#1c203c","#3a6799","#64cbd1",8),
 art("media-pulse","Media Pulse","نبض رسانه","horizon","#0a1525","#182942","#2f7196","#91b7e5",9),
 art("broadcast-ring","Neon Broadcast Ring","حلقهٔ پخش نئونی","eclipse","#100e21","#27203c","#8a4b9e","#db9cba",10),
 art("tv-matrix","TV Control Matrix","ماتریس کنترل تلویزیون","grid","#071216","#16302b","#276b5b","#82bfb0",11),
 art("channel-waves","Digital Channel Waves","موج شبکه‌های دیجیتال","ribbon","#0c1327","#252349","#546bb8","#a0b7fa",12),
 art("home-theater","Home Theater Glow","نور سینمای خانگی","studio","#100d19","#27202c","#935a71","#d5a58d",13),
 art("cinema-curtain","Cinema Curtain Blur","پردهٔ سینمایی","prism","#180b16","#351c2b","#84455c","#cf9088",14),
 art("lounge-night","Living Room Night","نشیمن شبانه","bokeh","#0a101d","#202b42","#667ea2","#d7bb96",15),
 art("smart-lounge","Smart TV Lounge","نشیمن تلویزیون هوشمند","studio","#101421","#243346","#558296","#9ed0d1",16),
 art("ambient-lounge","Ambient Lounge","نور محیطی نشیمن","bokeh","#14111d","#30223b","#8e5e92","#d4b0d1",17),
 art("wall-reflection","Dark Wall Reflection","بازتاب دیوار تاریک","tunnel","#070d15","#202633","#536c8a","#9bb7ce",18),
 art("glass-horizon","Glass Horizon","افق شیشه‌ای","horizon","#0c172d","#1e2b43","#497cbb","#9bc9ec",19),
 art("blue-ribbon","Blue Ribbon","روبان آبی","ribbon","#07162b","#15274d","#326cb8","#8bbdff",20),
 art("neon-layers","Neon Layers","لایه‌های نئونی","glass","#120b28","#282047","#8156b5","#c6a9ec",21),
 art("infinity-panel","Infinity Panel","پنل بی‌نهایت","tunnel","#0a0c20","#1d1c3d","#4f66a8","#abade6",22),
 art("cyber-mist","Soft Cyber Mist","مه سایبری ملایم","nebula","#071b23","#12343a","#397d7f","#8dd2c6",23),
 art("aurora-ui","Aurora","شفق قطبی","aurora","#091626","#182b3d","#288c88","#8dd8b9",24),
 art("gold-oled","Gold Accent Black","مشکی با نور طلایی","eclipse","#100e12","#251f22","#a27d48","#e2bf7c",25),
 art("silver-plasma","Silver Plasma","پلاسمای نقره‌ای","contour","#10141c","#25303e","#758ea3","#bacbd7",26),
 art("sapphire-bloom","Sapphire Bloom","شکوفهٔ یاقوت آبی","orbital","#090f28","#18254a","#365cab","#90a8ed",27),
 art("emerald-pulse","Emerald Pulse","نبض زمردی","aurora","#08171d","#12382e","#36846a","#8bd3a9",28),
 art("red-night","Red Night Signal","سیگنال سرخ شب","spectrum","#180d19","#321c2a","#9b4b62","#d99b9a",29),
 art("alpine-studio","Alpine Studio","افق کوهستانی","mountains","#081422","#192c47","#4b7298","#a1c8dc",30),
 art("breathing-blue","Breathing Blue","تنفس نور آبی","nebula","#081323","#152844","#3278bd","#80c2f6",31,True,16),
 art("flowing-glass","Flowing Glass","شیشهٔ روان","glass","#0b1429","#211b3c","#4f70b3","#b6a4ed",32,True,22),
 art("slow-signal","Slow Signal Pulse","نبض آرام سیگنال","orbital","#081824","#173543","#378e9c","#9ce2d2",33,True,20),
 art("oled-sweep","OLED Light Sweep","عبور نور OLED","horizon","#060a13","#172539","#3e688a","#91b3da",34,True,18),
 art("ambient-particles","Ambient Particles","ذرات محیطی","bokeh","#101122","#282640","#706ca3","#c6b8eb",35,True,24),
 art("tv-spectrum-motion","TV Signal Spectrum","طیف متحرک تلویزیون","spectrum","#091c29","#143743","#2c8a94","#86d8d0",36,True,14),
 art("streaming-bars","Streaming Bars","نوارهای پخش","grid","#0e152c","#212744","#5f70be","#a9b9fb",37,True,20),
 art("equalizer-loop","Neon Equalizer","اکولایزر نئونی","spectrum","#130d24","#30213f","#925ea7","#e0a7d0",38,True,17),
 art("channel-wave-loop","Channel Wave Loop","موج متحرک شبکه","ribbon","#0a1528","#192a48","#3677bb","#98caf7",39,True,21),
 art("broadcast-orbit","Broadcast Orbital","مدار پخش","orbital","#0b1021","#251e42","#7355b6","#c0a3f3",40,True,24),
 art("cinema-sweep","Cinema Light Sweep","عبور نور سینما","studio","#150b15","#302030","#a36b7f","#e3b29c",41,True,23),
 art("lounge-glow","Lounge Ambient Glow","تابش آرام نشیمن","studio","#091822","#21333b","#428f91","#add9c8",42,True,27),
 art("bokeh-drift","Soft Bokeh Drift","بوکهٔ شناور","bokeh","#11101b","#29253b","#82719f","#d9bf9f",43,True,28),
 art("holographic-fog","Holographic Fog","مه هولوگرافیک","nebula","#0a152b","#2b2247","#6759b2","#a4d1f1",44,True,26),
 art("aurora-loop","Slow Aurora","شفق متحرک آرام","aurora","#081624","#173240","#388d86","#9be0c3",45,True,24),
 art("dark-plasma","Dark Plasma","پلاسمای تاریک","contour","#11101d","#26233b","#6655a7","#aea1d7",46,True,20),
 art("purple-flow","Purple Ribbon Flow","روبان بنفش روان","ribbon","#120d27","#2b2044","#825bb9","#cea9e7",47,True,22),
 art("blue-tunnel","Blue Tunnel Glow","تونل آبی","tunnel","#071226","#172d4a","#346da7","#8bc2ef",48,True,25),
 art("panel-energy","Smart Panel Energy","انرژی پنل هوشمند","prism","#0c1722","#20343e","#4b8f94","#a3cfd2",49,True,24),
 art("ultra-glass","Ultra Glass Loop","شیشهٔ پویا","eclipse","#100e25","#272541","#6f78b9","#a9c5e7",50,True,30),
)
BY_ID={s.id:s for s in CATALOG}
assert len(BY_ID)==50 and sum(s.animated for s in CATALOG)==20

def normalize(config):
    """Discard only obsolete UI path keys. Never open/delete the original files."""
    old=config.get("tv_background")
    old=old if isinstance(old,dict) else {}
    selected=old.get("id",DEFAULT_ID)
    if not isinstance(selected,str) or (selected!="none" and selected not in BY_ID):
        selected=DEFAULT_ID
    result={"id":selected,"motion":bool(old.get("motion",True))}
    changed=old!=result
    for key in ("home_wallpaper","home_video_wallpaper"):
        if key in config:
            del config[key];changed=True
    config["tv_background"]=result
    return result,changed

def color(value,alpha=255):
    c=QColor(value);c.setAlpha(max(0,min(255,int(alpha))));return c

def mix(a,b,t):
    x=QColor(a);y=QColor(b);t=max(0.,min(1.,t))
    return QColor.fromRgbF(x.redF()*(1-t)+y.redF()*t,x.greenF()*(1-t)+y.greenF()*t,x.blueF()*(1-t)+y.blueF()*t)

def glow(p,x,y,r,tint,alpha):
    g=QRadialGradient(QPointF(x,y),max(1.,r))
    g.setColorAt(0,color(tint,alpha));g.setColorAt(.42,color(tint,alpha*.45));g.setColorAt(1,color(tint,0))
    p.fillRect(QRectF(x-r,y-r,2*r,2*r),g)

def line(p,path,tint,width=1.5,alpha=120):
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(color(tint,alpha),width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
    p.drawPath(path)

def wave(y,amp,phase,skew=0.,freq=1.):
    path=QPainterPath(QPointF(-120,y+amp*math.sin(phase)))
    for i in range(1,38):
        x=-120+(W+240)*i/37
        t=i/37
        yy=y+amp*math.sin(t*TAU*freq+phase)+.35*amp*math.cos(t*TAU*1.7-phase)+skew*(t-.5)
        path.lineTo(x,yy)
    return path

def scene(p,s,phase=0.):
    """Paint a normalized 16:9 canvas. Animation phase is periodic."""
    base,shade,accent,light=s.palette
    rng=random.Random(s.seed)
    p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
    p.setPen(Qt.PenStyle.NoPen)
    g=QLinearGradient(0,0,W,H)
    g.setColorAt(0,QColor(base));g.setColorAt(.65,QColor(shade));g.setColorAt(1,mix(base,shade,.7))
    p.fillRect(QRectF(0,0,W,H),g)
    ox=1100+rng.uniform(-170,140)+70*math.sin(phase)
    oy=270+rng.uniform(-120,120)+45*math.cos(phase)
    glow(p,ox,oy,790,accent,86)
    f=s.family
    if f=="ribbon":
        for i in range(6):
            y=370+i*95
            pa=wave(y,75+i*7,phase*.0+phase+i*.29+s.seed*.23,150 if s.seed%2 else -135,.72)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(color(accent,15),75-i*6));p.drawPath(pa)
            line(p,pa,light,2.4 if i==2 else 1.1,145 if i==2 else 62)
            line(p,wave(y+11,75+i*7,phase+i*.29+s.seed*.23,150 if s.seed%2 else -135,.72),accent,5,85)
    elif f=="glass":
        for i in range(6):
            x=510+i*230+35*math.sin(phase+i*.7)
            y=190+(i%3)*110+32*math.cos(phase+i)
            p.save();p.translate(x,y);p.rotate((-22 if s.seed%2 else 25)+5*math.sin(phase+i))
            rect=QRectF(-130,-290,290,790)
            g=QLinearGradient(rect.topLeft(),rect.bottomRight())
            g.setColorAt(0,color(light,8));g.setColorAt(.45,color(accent,48));g.setColorAt(1,color(base,75))
            p.setBrush(g);p.setPen(QPen(color(light,78),1.6));p.drawRoundedRect(rect,44,44)
            p.setPen(QPen(color(light,43),1));p.drawLine(QPointF(-105,-250),QPointF(130,-250))
            p.restore()
    elif f=="nebula":
        for i in range(7):
            x=780+rng.uniform(-400,750)+65*math.sin(phase+i)
            y=rng.uniform(-120,H+100)+65*math.cos(phase+i*.8)
            glow(p,x,y,rng.uniform(200,510),light if i%3==0 else accent,58 if i%3 else 32)
        for i in range(50):
            x=rng.uniform(0,W);y=rng.uniform(0,H)
            a=18+32*(.5+.5*math.sin(phase+i))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(color(light,a));r=rng.uniform(.8,2.4);p.drawEllipse(QPointF(x,y),r,r)
    elif f=="contour":
        for i in range(19):
            path=wave(205+i*37,62+1.6*i,phase+i*.115+s.seed*.1,180,.82)
            line(p,path,light if i%5==0 else accent,1.9 if i%5==0 else 1.,125 if i%5==0 else 67)
    elif f=="orbital":
        p.save();p.translate(ox+50,oy+185);p.rotate(-24+8*math.sin(phase))
        for i in range(6):
            r=95+i*75
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(color(light if i%2 else accent,74),1.8))
            p.drawEllipse(QRectF(-r,-r*.63,r*2,r*1.26))
            t=phase+i*.95+s.seed*.3
            x=r*math.cos(t);y=r*.63*math.sin(t)
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(color(light,150));p.drawEllipse(QPointF(x,y),4.5,4.5)
            glow(p,x,y,23,light,63)
        p.restore()
    elif f=="prism":
        for i in range(7):
            x=320+i*245+48*math.sin(phase+i*.48);y=rng.uniform(100,480)
            path=QPainterPath(QPointF(x-210,H+80))
            path.lineTo(x+95,-100);path.lineTo(x+300,-100);path.lineTo(x+70,H+80);path.closeSubpath()
            g=QLinearGradient(x-150,y,x+220,y+480)
            g.setColorAt(0,color(accent,22));g.setColorAt(.58,color(light,61));g.setColorAt(1,color(base,22))
            p.fillPath(path,g);line(p,path,light,1.2,45)
    elif f=="grid":
        # Perspective broadcast matrix, concentrated in the lower-right.
        van=QPointF(1000+120*math.sin(phase),310)
        p.setPen(QPen(color(accent,94),1.2))
        for x in range(-1300,3000,165):
            p.drawLine(van,QPointF(x,H+30))
        for i in range(1,13):
            y=van.y()+((i/12)**1.85)*(H-van.y())
            p.drawLine(QPointF(0,y),QPointF(W,y))
        for i in range(18):
            x=180+rng.uniform(0,1340);y=350+rng.uniform(0,480)
            a=20+60*(.5+.5*math.sin(phase+i*.7))
            p.setBrush(color(light,a));p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(x,y,10,10),2,2)
    elif f=="spectrum":
        for i in range(52):
            x=250+i*25
            center=math.exp(-((i-32)/16)**2)
            v=(.33+.67*math.sin(i*.29+s.seed*.2+phase)**2)
            height=16+center*v*(200+90*math.cos(i*.13+phase)**2)
            y=690-height
            r=QRectF(x,y,15,height)
            g=QLinearGradient(r.topLeft(),r.bottomLeft())
            g.setColorAt(0,color(light,130));g.setColorAt(.48,color(accent,112));g.setColorAt(1,color(accent,8))
            p.setBrush(g);p.setPen(Qt.PenStyle.NoPen);p.drawRoundedRect(r,7,7)
        p.setPen(QPen(color(light,55),1));p.drawLine(QPointF(235,690),QPointF(1570,690))
    elif f=="horizon":
        y=505+28*math.sin(phase)
        for i in range(6):
            yy=y+i*29
            p.setPen(QPen(color(accent,15+i*4),18 if i==0 else 1.))
            p.drawLine(QPointF(0,yy),QPointF(W,yy))
        glow(p,1110+250*math.sin(phase),y,460,light,100)
        path=QPainterPath(QPointF(0,y+95));path.cubicTo(450,y-170,1090,y+140,W,y-55)
        line(p,path,light,2.5,95)
        for i in range(9):
            x=500+i*135
            p.setPen(QPen(color(light,31),1));p.drawLine(QPointF(x,y+100),QPointF(x+220,H))
    elif f=="eclipse":
        cx=1120+70*math.sin(phase);cy=390+40*math.cos(phase);r=215+15*math.sin(phase)
        glow(p,cx,cy,r*2.7,accent,102)
        for i in range(9):
            rr=r+i*29
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(color(light,120 if i==0 else 28),3 if i==0 else 1.))
            p.drawEllipse(QPointF(cx,cy),rr,rr)
        g=QLinearGradient(cx-r,cy-r,cx+r,cy+r)
        g.setColorAt(0,mix(base,shade,.7));g.setColorAt(1,QColor(base))
        p.setBrush(g);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(cx,cy),r-4,r-4)
        for i in range(3):
            t=phase+i*TAU/3+.7;rr=r+29*(i+1)
            p.setBrush(color(light,165));p.drawEllipse(QPointF(cx+rr*math.cos(t),cy+rr*math.sin(t)),4,4)
    elif f=="studio":
        # A luminous TV silhouette and subdued lounge wall/floor lighting.
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(18):
            x=i*96
            p.setBrush(color(accent,13 if i%2 else 8));p.drawRect(QRectF(x,0,72,660))
        x=875;y=195
        glow(p,x+250,y+155,620,accent,135)
        screen=QRectF(x,y,590,340)
        g=QLinearGradient(screen.topLeft(),screen.bottomRight())
        g.setColorAt(0,QColor(shade));g.setColorAt(.64,mix(shade,accent,.55));g.setColorAt(1,QColor(base))
        p.setBrush(g);p.setPen(QPen(color(light,123),5));p.drawRoundedRect(screen,27,27)
        p.save();p.setClipRect(screen.adjusted(8,8,-8,-8))
        for j in range(4):
            path=wave(y+95+j*65,48,phase+j*.31,90,.9)
            line(p,path,light,2,70)
        p.restore()
        p.setPen(QPen(color(light,77),5));p.drawLine(QPointF(x+295,y+340),QPointF(x+295,y+382))
        p.drawLine(QPointF(x+230,y+382),QPointF(x+360,y+382))
        g=QLinearGradient(0,650,0,900);g.setColorAt(0,color(accent,32));g.setColorAt(1,color(base,220))
        p.fillRect(QRectF(0,650,W,250),g)
    elif f=="bokeh":
        for i in range(23):
            x=rng.uniform(500,1710)+55*math.sin(phase+i*.9);y=rng.uniform(-50,950)+43*math.cos(phase+i*.7)
            r=rng.uniform(19,115)
            glow(p,x,y,r,light if i%3==0 else accent,60 if i%3 else 90)
            if i%4==0:
                p.setPen(QPen(color(light,44),1.4));p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(QPointF(x,y),r*.57,r*.57)
    elif f=="tunnel":
        for i in range(12,0,-1):
            t=i/12
            size=220+t*1380
            x=1100+55*math.sin(phase+t*2);y=430+35*math.cos(phase+t*2)
            rect=QRectF(x-size*.56,y-size*.31,size*1.12,size*.62)
            p.setPen(QPen(color(light if i%3==0 else accent,45+25*(1-t)),2.3 if i%3==0 else 1.))
            p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(rect,30+t*80,30+t*80)
    elif f=="aurora":
        for i in range(6):
            pa=wave(220+i*70,110-i*6,phase+i*.25+s.seed*.15,-180,.62)
            p.setPen(QPen(color(accent,22),115-i*10));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(pa)
            p.setPen(QPen(color(light,24),36-i*4));p.drawPath(pa)
            line(p,pa,light,1.4,48)
        for i in range(30):
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(color(light,40+rng.randrange(35)))
            p.drawEllipse(QPointF(rng.uniform(0,W),rng.uniform(0,340)),1.2,1.2)
    elif f=="mountains":
        for j in range(4):
            path=QPainterPath(QPointF(0,H))
            path.lineTo(0,610+j*72)
            for i in range(1,13):
                x=i*W/12
                y=545+j*75-rng.uniform(0,130)*(1-j*.15)
                path.lineTo(x,y)
            path.lineTo(W,H);path.closeSubpath()
            p.fillPath(path,mix(base,accent,.25-j*.045))
            line(p,path,light,1.2,48-j*8)
        glow(p,1260,205,160,light,43)
    # TV readability: a dark left rail and a subtle vignette without obscuring
    # the artwork. No hardcoded words or platform branding inside the image.
    shade_left=QLinearGradient(0,0,W,0)
    shade_left.setColorAt(0,color(base,130));shade_left.setColorAt(.45,color(base,45));shade_left.setColorAt(1,color(base,5))
    p.fillRect(QRectF(0,0,W,H),shade_left)
    vignette=QRadialGradient(QPointF(W*.55,H*.47),W*.78)
    vignette.setColorAt(0,QColor(3,8,18,0));vignette.setColorAt(.65,QColor(3,8,18,0));vignette.setColorAt(1,QColor(2,5,12,120))
    p.fillRect(QRectF(0,0,W,H),vignette)

def render(id,width=960,height=540,seconds=0.):
    width=max(16,int(width));height=max(9,int(height))
    image=QImage(width,height,QImage.Format.Format_RGB32)
    image.fill(QColor("#0d1729"))
    s=BY_ID.get(id)
    if s is None:return image
    p=QPainter(image)
    scale=max(width/W,height/H)
    p.translate((width-W*scale)/2,(height-H*scale)/2);p.scale(scale,scale)
    phase=TAU*(seconds%s.period)/s.period if s.animated else 0.
    scene(p,s,phase)
    p.end()
    return image

def paint_image(p,rect,img):
    r=QRectF(rect)
    if img is None or img.isNull():
        p.fillRect(r,QColor("#0d1729"));return
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,True)
    ratio=r.width()/max(1.,r.height());ir=img.width()/max(1.,img.height())
    if ratio>ir:
        h=img.width()/ratio;source=QRectF(0,(img.height()-h)/2,img.width(),h)
    else:
        w=img.height()*ratio;source=QRectF((img.width()-w)/2,0,w,img.height())
    p.drawImage(r,img,source)

class BackgroundPage(QWidget):
    """The catalog surface, with actual painting instead of a QSS wallpaper."""
    def __init__(self,player):
        super().__init__(player);self.player=player
        self.setAutoFillBackground(False)
    def paintEvent(self,event):
        p=QPainter(self)
        controller=getattr(self.player,"_tv_background",None)
        if self.player.isFullScreen():
            p.fillRect(self.rect(),QColor("#080d17"))
        else:paint_image(p,self.rect(),controller.image if controller is not None else None)
        p.end()

class BackgroundController(QObject):
    def __init__(self,player):
        super().__init__(player);self.player=player
        self.options,self.migrated=normalize(player.config_data)
        self.image=None;self.elapsed=0.;self.last=None;self.frames=0;self.closed=False
        self.timer=QTimer(self);self.timer.setInterval(50);self.timer.timeout.connect(self.tick)
        self.watch=QTimer(self);self.watch.setInterval(250);self.watch.timeout.connect(self.sync)
        player._root_stack.currentChanged.connect(self.sync)
        QApplication.instance().installEventFilter(self)
        QApplication.instance().aboutToQuit.connect(self.close)
        self.rebuild();self.sync()
    def target(self):
        return self.player._root_stack.currentWidget()
    def motion_selected(self):
        s=BY_ID.get(self.options["id"])
        return bool(s and s.animated and self.options["motion"])
    def permitted(self):
        p=self.player
        if self.closed or not p.isVisible() or p.isMinimized() or p.isFullScreen():return False
        modal=QApplication.activeModalWidget()
        if modal is not None and modal.isVisible():return False
        for name in ("_fs_win","_mini_player"):
            w=getattr(p,name,None)
            if w is not None and w.isVisible():return False
        if any(w is not None and w.isVisible() for w in getattr(p,"_pip_windows",[])):return False
        for w in QApplication.topLevelWidgets():
            if w.isVisible() and type(w).__name__ in ("MultiViewWindow","PiPSingleWindow"):return False
        # Avoid animating behind an active web view or actual media presentation.
        stack=getattr(p,"right_stack",None)
        if p._root_stack.currentIndex()==1 and stack is not None:
            current=stack.currentWidget()
            if current is not None and type(current).__name__ in ("BrowserTab","BrowserPanel"):return False
        return True
    def rebuild(self):
        size=(960,540) if self.motion_selected() else (1920,1080)
        self.image=render(self.options["id"],*size,self.elapsed)
        self.frames+=1
        target=self.target()
        if target is not None:target.update()
    def set(self,id,motion=True):
        if id!="none" and id not in BY_ID:raise ValueError("Unknown built-in background")
        self.options={"id":id,"motion":bool(motion)}
        self.player.config_data["tv_background"]=dict(self.options)
        self.elapsed=0.;self.last=None
        self.rebuild();self.sync()
    def sync(self,*_):
        if self.closed:return
        selected=self.motion_selected()
        visible=self.player.isVisible() and not self.player.isMinimized()
        if selected and visible and not self.watch.isActive():self.watch.start()
        elif (not selected or not visible) and self.watch.isActive():self.watch.stop()
        run=selected and self.permitted()
        if run and not self.timer.isActive():
            self.last=time.monotonic();self.timer.start()
        elif not run and self.timer.isActive():
            self.timer.stop();self.last=None
    def tick(self):
        if not self.motion_selected() or not self.permitted():
            self.sync();return
        now=time.monotonic()
        self.elapsed+=min(.25,max(0.,now-(self.last or now)))
        self.last=now
        self.image=render(self.options["id"],960,540,self.elapsed)
        self.frames+=1
        target=self.target()
        if target is not None:target.update()
    def eventFilter(self,obj,event):
        if not self.closed and event.type() in (QEvent.Type.Show,QEvent.Type.Hide,QEvent.Type.WindowStateChange,QEvent.Type.Close):
            if obj is self.player or (isinstance(obj,QWidget) and obj.isWindow()):
                QTimer.singleShot(0,self.sync)
        return False
    def close(self):
        if self.closed:return
        self.closed=True;self.timer.stop();self.watch.stop()
        app=QApplication.instance()
        if app is not None:app.removeEventFilter(self)

class Preview(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.id=DEFAULT_ID;self.motion=True;self.elapsed=0.;self.last=None;self.image=None
        self.setMinimumSize(225,126);self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.timer=QTimer(self);self.timer.setInterval(50);self.timer.timeout.connect(self.tick)
    def select(self,id,motion=True):
        self.id=id;self.motion=motion;self.elapsed=0.;self.last=time.monotonic()
        self.image=render(id,640,360)
        self.update();self.sync()
    def sync(self):
        s=BY_ID.get(self.id)
        if self.isVisible() and self.motion and s is not None and s.animated:
            self.last=time.monotonic()
            if not self.timer.isActive():self.timer.start()
        else:self.timer.stop()
    def tick(self):
        now=time.monotonic();self.elapsed+=min(.25,max(0.,now-(self.last or now)));self.last=now
        self.image=render(self.id,640,360,self.elapsed);self.update()
    def showEvent(self,e):super().showEvent(e);self.sync()
    def hideEvent(self,e):self.timer.stop();super().hideEvent(e)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        path=QPainterPath();path.addRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),13,13)
        p.setClipPath(path);paint_image(p,self.rect(),self.image);p.setClipping(False)
        p.setPen(QPen(QColor("#657fa8"),1));p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path);p.end()

STYLE="""
QDialog{background:#111c32;color:#edf3ff;border:1px solid #536a98;border-radius:20px;}
QLabel{background:transparent;color:#eaf1ff;border:none;}
QFrame#wallPreview{background:#17243d;border:1px solid #465e85;border-radius:16px;}
QScrollArea{background:transparent;border:none;}QScrollArea>QWidget>QWidget{background:transparent;}
QScrollBar:vertical{background:#192741;width:8px;}QScrollBar::handle:vertical{background:#627ba9;border-radius:4px;min-height:32px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QPushButton,QToolButton{background:#263853;color:#eef3ff;border:1px solid #4e658c;border-radius:10px;padding:8px;font-size:13px;font-weight:600;}
QPushButton:hover,QToolButton:hover{background:#354a72;border-color:#90b3ec;}
QPushButton:focus,QToolButton:focus{border:2px solid #c5d9ff;background:#354d7c;}
QPushButton:checked,QToolButton:checked{background:#344f86;border:2px solid #a6c4ff;}
QPushButton:disabled,QToolButton:disabled{background:#19263c;color:#7587a7;border-color:#344760;}
QPushButton:checked:disabled{background:#19263c;color:#7587a7;border-color:#344760;}
QPushButton#wallApply{background:#4b6dc0;color:white;border:1px solid #a0bbff;}
"""
def label(text,size=14,tint="#c0d0e9",weight=500):
    w=QLabel(text);w.setWordWrap(True)
    w.setStyleSheet(f"QLabel{{font-size:{size}px;font-weight:{weight};color:{tint};background:transparent;}}")
    return w

class WallpaperCard(QAbstractButton):
    """Artwork is a thumbnail, not a platform/tool-button icon."""
    def __init__(self,spec,thumbnail,fa,parent=None):
        super().__init__(parent)
        self.spec=spec;self.thumbnail=thumbnail;self.fa=fa
        self.title=spec.fa if fa else spec.en
        self.setProperty("tvSurfaceManaged",True)
        self.setCheckable(True);self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(150,124)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
        self.setAccessibleName(self.title+(" · متحرک" if fa and spec.animated else " · Animated" if spec.animated else ""))
        self.setToolTip(self.accessibleName())
    def sizeHint(self):return QSize(168,124)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        r=QRectF(self.rect()).adjusted(1.5,1.5,-1.5,-1.5)
        active=self.isChecked() or self.hasFocus()
        border="#bfd7ff" if self.hasFocus() else "#8caeff" if active else "#546e99" if self.underMouse() else "#3d5074"
        p.setPen(QPen(QColor(border),2.3 if active else 1))
        p.setBrush(QColor("#263d68" if active else "#1d2b45"));p.drawRoundedRect(r,11,11)
        thumb=QRectF(7,7,self.width()-14,82)
        clip=QPainterPath();clip.addRoundedRect(thumb,7,7)
        p.save();p.setClipPath(clip);paint_image(p,thumb,self.thumbnail.toImage());p.restore()
        font=p.font();font.setPixelSize(12);font.setBold(True);p.setFont(font)
        p.setPen(QColor("#eef3ff"))
        text=p.fontMetrics().elidedText(self.title,Qt.TextElideMode.ElideRight,self.width()-16)
        p.drawText(QRectF(8,92,self.width()-16,27),Qt.AlignmentFlag.AlignCenter,text)
        if self.spec.animated:
            badge=QRectF(thumb.right()-46,thumb.top()+5,40,17)
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor("#275d68"));p.drawRoundedRect(badge,5,5)
            font.setPixelSize(9);p.setFont(font);p.setPen(QColor("#c4ffea"))
            p.drawText(badge,Qt.AlignmentFlag.AlignCenter,"پویا" if self.fa else "LIVE")
        p.end()

class Gallery(QDialog):
    def __init__(self,player,ui,parent=None):
        super().__init__(parent or player)
        self.player=player;self.ui=ui;self.controller=player._tv_background
        self.fa=ui.lang_text(player,"en","fa")=="fa"
        self.tr=lambda en,fa:fa if self.fa else en
        self.setWindowTitle(self.tr("TV background library","کتابخانهٔ پس‌زمینه"))
        self.setWindowIcon(ui.brand_icon());self.setWindowFlags(Qt.WindowType.Dialog|Qt.WindowType.FramelessWindowHint)
        self.setProperty("tvSurfaceManaged",True);self.setModal(True);self.setStyleSheet(STYLE)
        self.selected=self.controller.options["id"];self.motion=self.controller.options["motion"]
        self.filter="all";self.cards=[];self.thumbs={}
        lay=QVBoxLayout(self);lay.setContentsMargins(21,19,21,19);lay.setSpacing(12)
        top=QHBoxLayout();title=QVBoxLayout();title.setSpacing(4)
        title.addWidget(label(self.windowTitle(),26,"#f1f5ff",700))
        title.addWidget(label(self.tr("50 built-in designs · 30 still · 20 animated","۵۰ طرح داخلی · ۳۰ ثابت · ۲۰ متحرک"),14))
        top.addLayout(title,1)
        close=QPushButton();close.setIcon(ui.icon("close"));close.setFixedSize(40,40);close.setAccessibleName(self.tr("Close","بستن"));close.clicked.connect(self.reject);top.addWidget(close);lay.addLayout(top)
        controls=QHBoxLayout();self.filters=QButtonGroup(self);self.filters.setExclusive(True);self.filter_buttons={}
        for key,en,fa in (("all","All · 50","همه · ۵۰"),("still","Still · 30","ثابت · ۳۰"),("motion","Animated · 20","متحرک · ۲۰")):
            b=QPushButton(self.tr(en,fa));b.setCheckable(True);b.setMinimumHeight(39);self.filters.addButton(b)
            self.filter_buttons[key]=b;b.setChecked(key==self.filter);b.clicked.connect(lambda checked=False,k=key:self.set_filter(k));controls.addWidget(b)
        controls.addStretch(1);lay.addLayout(controls)
        body=QHBoxLayout();body.setSpacing(15);lay.addLayout(body,1)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setMinimumWidth(280)
        host=QWidget();self.grid=QGridLayout(host);self.grid.setContentsMargins(0,0,7,0);self.grid.setSpacing(9)
        self.scroll.setWidget(host);body.addWidget(self.scroll,3)
        panel=QFrame();panel.setObjectName("wallPreview");pv=QVBoxLayout(panel);pv.setContentsMargins(15,15,15,15);pv.setSpacing(10)
        panel.setMinimumWidth(290);body.addWidget(panel,2)
        pv.addWidget(label(self.tr("Preview","پیش‌نمایش"),17,"#e8efff",650))
        self.preview=Preview(panel);pv.addWidget(self.preview,1)
        self.heading=label("",19,"#eff3ff",700);pv.addWidget(self.heading)
        self.meta=label("",13);pv.addWidget(self.meta)
        self.toggle=QPushButton(self.tr("Animate background","اجرای انیمیشن"));self.toggle.setIcon(ui.icon("play"))
        self.toggle.setCheckable(True);self.toggle.setChecked(self.motion)
        self.toggle.toggled.connect(self.toggle_motion);pv.addWidget(self.toggle)
        self.clear=QPushButton(self.tr("No background","بدون تصویر زمینه"));self.clear.setIcon(ui.icon("close"));self.clear.clicked.connect(lambda:self.choose("none"));pv.addWidget(self.clear)
        self.default=QPushButton(self.tr("Default","طرح پیش‌فرض"));self.default.setIcon(ui.icon("restore"));self.default.clicked.connect(lambda:self.choose(DEFAULT_ID));pv.addWidget(self.default)
        foot=QHBoxLayout();self.status=label("",13,"#afc6ed");foot.addWidget(self.status,1)
        cancel=QPushButton(self.tr("Cancel","لغو"));cancel.setMinimumHeight(43);cancel.clicked.connect(self.reject);foot.addWidget(cancel)
        apply=QPushButton(self.tr("Apply","اعمال"));apply.setObjectName("wallApply");apply.setIcon(ui.icon("check"));apply.setMinimumHeight(43);apply.clicked.connect(self.accept);foot.addWidget(apply);lay.addLayout(foot)
        self.group=QButtonGroup(self);self.group.setExclusive(True)
        self._columns=0
        screen=player.screen().availableGeometry()
        self.resize(min(1180,max(620,screen.width()-30)),min(760,max(440,screen.height()-35)))
        self.scroll.viewport().installEventFilter(self)
        self.reflow(force=True);self.choose(self.selected)
    def showEvent(self,event):
        super().showEvent(event)
        QTimer.singleShot(0,self.focus_current)
    def focus_current(self):
        if not self.isVisible():return
        for key,card in self.cards:
            if key==self.selected:
                card.setFocus(Qt.FocusReason.OtherFocusReason)
                self.scroll.ensureWidgetVisible(card,8,8)
                return
    def set_filter(self,value):
        if value not in self.filter_buttons:return
        self.filter=value;self.filter_buttons[value].setChecked(True)
        self.reflow(force=True)
    def reflow(self,force=False):
        cols=max(1,min(4,self.scroll.viewport().width()//174))
        if not force and cols==self._columns:return
        self._columns=cols
        self.scroll.setUpdatesEnabled(False)
        try:
            while self.grid.count():
                it=self.grid.takeAt(0)
                if it.widget():
                    self.group.removeButton(it.widget());it.widget().hide();it.widget().deleteLater()
            self.cards=[]
            choices=[s for s in CATALOG if self.filter=="all" or s.animated==(self.filter=="motion")]
            for i,s in enumerate(choices):
                if s.id not in self.thumbs:self.thumbs[s.id]=QPixmap.fromImage(render(s.id,320,180,2.5))
                b=WallpaperCard(s,self.thumbs[s.id],self.fa)
                b.setChecked(s.id==self.selected)
                b.clicked.connect(lambda checked=False,id=s.id:self.choose(id));b.installEventFilter(self)
                self.group.addButton(b);self.cards.append((s.id,b));self.grid.addWidget(b,i//cols,i%cols)
            for i in range(4):self.grid.setColumnStretch(i,1 if i<cols else 0)
            self.grid.setRowStretch((len(choices)+cols-1)//cols,1)
        finally:self.scroll.setUpdatesEnabled(True)
    def eventFilter(self,obj,event):
        if obj is self.scroll.viewport() and event.type()==QEvent.Type.Resize:
            QTimer.singleShot(0,self.reflow)
        if isinstance(obj,WallpaperCard) and event.type()==QEvent.Type.KeyPress:
            keys={Qt.Key.Key_Left:-1,Qt.Key.Key_Right:1,Qt.Key.Key_Up:-self._columns,Qt.Key.Key_Down:self._columns}
            if event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Select):obj.click();return True
            if event.key() in keys:
                index=next((i for i,(_,b) in enumerate(self.cards) if b is obj),-1)
                target=index+keys[event.key()]
                if 0<=target<len(self.cards):
                    b=self.cards[target][1];b.setFocus();self.scroll.ensureWidgetVisible(b)
                return True
        return super().eventFilter(obj,event)
    def choose(self,id):
        self.selected=id
        s=BY_ID.get(id)
        self.preview.select(id,self.motion)
        self.heading.setText((s.fa if self.fa else s.en) if s else self.tr("Plain dark","زمینهٔ سادهٔ تیره"))
        self.meta.setText(self.tr("Animated • seamless loop","متحرک • چرخهٔ پیوسته") if s and s.animated else self.tr("Still • no animation load","ثابت • بدون بار انیمیشن"))
        self.toggle.setEnabled(bool(s and s.animated))
        self.toggle.setText(self.tr("Animation on","انیمیشن روشن") if self.motion and s and s.animated else
                            self.tr("Animation off","انیمیشن خاموش") if s and s.animated else
                            self.tr("Still background","پس‌زمینه ثابت"))
        for key,b in self.cards:b.setChecked(key==id)
        active=self.controller.options["id"]==id
        self.status.setText(self.tr("Currently applied","در حال استفاده") if active else self.tr("Preview only • Apply to save","فقط پیش‌نمایش • برای ذخیره اعمال کنید"))
    def toggle_motion(self,checked):
        self.motion=bool(checked);self.choose(self.selected)
    def accept(self):
        before=dict(self.controller.options)
        self.controller.set(self.selected,self.motion)
        try:self.player.save_ui_state()
        except OSError as exc:
            self.controller.set(before["id"],before["motion"])
            self.status.setText(self.tr("Could not save: ","ذخیره انجام نشد: ")+str(exc))
            return
        self.preview.timer.stop()
        super().accept()
    def reject(self):
        self.preview.timer.stop();super().reject()

def open_gallery(player,ui,parent=None):
    dialog=Gallery(player,ui,parent)
    try:return dialog.exec()
    finally:dialog.deleteLater()
