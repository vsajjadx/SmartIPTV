"""SmartIPTV TV icon system v4. Original 24-unit optical grid, two-tone silhouettes.
Each glyph is drawn for its command; no font, external file or platform icon."""
from xml.sax.saxutils import escape

def p(d, solid=False):
    return '<path d="'+d+'"'+(' fill="currentColor" stroke="none"' if solid else '')+'/>'

def r(x,y,w,h,rx=2, tone=False):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"'+(' fill="currentColor" fill-opacity=".19"' if tone else '')+'/>'

def c(x,y,rad,solid=False):
    return f'<circle cx="{x}" cy="{y}" r="{rad}"'+(' fill="currentColor" stroke="none"' if solid else '')+'/>'

def tone(d):
    return '<path d="'+d+'" fill="currentColor" fill-opacity=".19"/>'

# Command-specific silhouettes. Only the brand uses its own gradient palette.
GLYPHS = {
 "home": tone("M3 10.5 12 3 21 10.5V20H15V14H9V20H3Z")+p("M2 11 12 2.5 22 11"),
 "tv": r(2.5,4,19,14,3,True)+p("M8 21H16M12 18V21M6 9a5 5 0 0 1 5 5M6 12a2 2 0 0 1 2 2")+c(6,14.4,1,True),
 "vod": r(3,8.5,18,12.5,2,True)+p("M3 8.5 2 5 19 2l1.5 4-17.5 3M7 4.2l3 3m4-4.1 3 3")+p("M10 11.5v6.8l6-3.4Z",True),
 "series": p("M6 2.5h12M4 5.5h16")+r(2.5,8,19,13.5,3,True)+p("M7 12h10M7 16h6"),
 "guide": r(3,4,18,17,3,True)+p("M3 9h18M8 2.5v4M16 2.5v4M7 13h4m2 0h4m-10 4h4m2 0h4"),
 "fav": tone("M12 21 3.9 13A5.2 5.2 0 0 1 12 6.7 5.2 5.2 0 0 1 20.1 13Z")+p("m6 11 2 2"),
 "accounts": r(3,3,18,18,3,True)+c(9,9,2.4)+p("M5.5 17v-1a3.5 3.5 0 0 1 7 0v1M15 8h3m-3 4h3m-3 4h3"),
 "storage": r(3,5,18,14,3,True)+p("M3 13h18M7 16h5")+c(17,16,1.3,True),
 "web": r(2.5,3.5,19,17,3,True)+p("M3 8h18")+c(6,5.8,.85,True)+c(9,5.8,.85,True)+p("M12 11 16.5 17 12 15 7.5 17Z",True),
 "history": p("M4 8a9 9 0 1 1-1 7M4 3v5h5")+c(12,12,5)+p("M12 9v3l2.5 1.5"),
 "record": c(12,12,9)+c(12,12,5,True),
 "settings": tone("m9 2.5 6 0 .7 3 2.7 1.5 2.8-.9 2 3.5-2.2 2.1v2.6l2.2 2.1-2 3.5-2.8-.9-2.7 1.5-.7 3H9l-.7-3-2.7-1.5-2.8.9-2-3.5L3 14.3v-2.6L.8 9.6l2-3.5 2.8.9 2.7-1.5Z")+c(12,13,3.6),
 "search": c(10,10,6.6)+p("m15 15 6 6")+c(10,10,3),
 "back": p("M9 5 2.5 12 9 19M3 12h12a5 5 0 0 1 5 5v2"),
 "play": p("M7 4.2Q6 3.6 6 5v14q0 1.4 1 0.8L20 13q1.5-1 0-2Z",True),
 "link": p("m9 15 6-6M10 8l3.5-3.5a4.5 4.5 0 0 1 6.4 6.4L16 14m-2 2-3.5 3.5a4.5 4.5 0 0 1-6.4-6.4L8 9"),
 "close": p("m5 5 14 14m0-14L5 19"),
 "minimize": p("M5 18h14"),
 "maximize": r(4,4,16,16,2)+p("M4 8h16"),
 "restore": p("M8 6V3h13v13h-3")+r(3,8,13,13,2,True),
 "menu": p("M4 6h16M4 12h11M4 18h16")+c(19,12,1.7,True),
 "more": c(5,12,1.8,True)+c(12,12,1.8,True)+c(19,12,1.8,True),
 "pause": p("M5.5 4h5v16h-5Zm8 0h5v16h-5Z",True),
 "stop": '<rect x="5" y="5" width="14" height="14" rx="3" fill="currentColor" stroke="none"/>',
 "prev": p("M4 4h2.5v16H4Zm15 0L7 12l12 8Z",True),
 "next": p("M17.5 4H20v16h-2.5ZM5 4l12 8-12 8Z",True),
 "rewind": p("M11 5 1.7 12 11 19Zm10 0-9.3 7 9.3 7Z",True),
 "forward": p("M3 5v14l9.3-7Zm10 0v14l9.3-7Z",True),
 "volume": tone("M2.5 9H7l5-5v16l-5-5H2.5Z")+p("M15 8a5.5 5.5 0 0 1 0 8m3-11a9 9 0 0 1 0 14"),
 "mute": tone("M2.5 9H7l5-5v16l-5-5H2.5Z")+p("m16 9 5 6m0-6-5 6"),
 "audio": p("M5 15V8m4 10V5m4 16V3m4 15V6m4 9V9"),
 "cc": r(2.5,5,19,14,3,True)+p("M11 9.5H8.5a2.5 2.5 0 0 0 0 5H11m7-5h-2.5a2.5 2.5 0 0 0 0 5H18"),
 "ai": tone("M11 2.5 13.5 9 20 11.5 13.5 14 11 21 8.5 14 2 11.5 8.5 9Z")+p("M20 2v5m-2.5-2.5h5"),
 "cast": p("M2.5 9V4.5H21V19h-7M3 13a8 8 0 0 1 8 8M3 17a4 4 0 0 1 4 4")+c(3,21,1.5,True),
 "pip": r(2.5,4,19,16,2,True)+r(11,11,8,6,1,True)+p("m5 7 4 4m-4 0V7h4"),
 "multiview": r(2.5,3,19,18,2,True)+p("M12 3v18M3 12h18"),
 "download": p("M12 2.5V15m-4-4 4 4 4-4")+tone("M3 16v5h18v-5"),
 "upload": p("M12 15V2.5m-4 4 4-4 4 4")+tone("M3 16v5h18v-5"),
 "refresh": p("M20 8A8.5 8.5 0 1 0 19 18M20 3v5h-5"),
 "repeat": p("M3 9V5h15m-3-3 3 3-3 3M21 15v4H6m3 3-3-3 3-3"),
 "plus": p("M12 4v16M4 12h16"),
 "trash": p("M3 6h18M8 6V3h8v3")+tone("M5 6h14l-1 15H6Z")+p("M9 10v7m6-7v7"),
 "save": tone("M3.5 3h13L21 7.5V21H3.5Z")+r(7,3,8,6,1)+r(7,14,10,7,1),
 "check": p("m4 12 5 5 11-11"),
 "edit": tone("m3 17 13.5-13.5L21 8 7.5 21H3Z")+p("m14 6 4 4M3 21h18"),
 "key": c(8,8,5.5)+p("m12 12 9 9m-4-4 3-3m-6 0 2-2"),
 "lock": r(4,10,16,11,3,True)+p("M8 10V7a4 4 0 0 1 8 0v3M12 14v3"),
 "eye": tone("M2 12Q12-2 22 12 12 26 2 12Z")+c(12,12,3.3),
 "shield": tone("m12 2.5 9 4V12c0 4-5 8.3-9 10-4-1.7-9-6-9-10V6.5Z")+p("m7.5 12 3 3 6-6"),
 "network": p("M2.5 7.5a15 15 0 0 1 19 0m-16 4a10 10 0 0 1 13 0m-10 4a5 5 0 0 1 7 0")+c(12,19,1.6,True),
 "signal": '<g fill="currentColor" stroke="none"><rect x="3" y="16" width="3.2" height="5" rx="1"/><rect x="8" y="12" width="3.2" height="9" rx="1"/><rect x="13" y="7.5" width="3.2" height="13.5" rx="1"/><rect x="18" y="3" width="3.2" height="18" rx="1"/></g>',
 "image": r(2.5,4,19,16,3,True)+c(8,9,2)+p("m3 17 5-4 4 3 5-6 4 5"),
 "brightness": c(12,12,4.2)+p("M12 2.5v3m0 13v3M2.5 12h3m13 0h3m-16-6.5 2 2m9 9 2 2m0-13-2 2m-9 9-2 2"),
 "contrast": c(12,12,9)+p("M12 3a9 9 0 0 1 0 18Z",True),
 "sliders": p("M4 6h16M4 12h16M4 18h16")+r(7,3.5,3,5,1.5,True)+r(14,9.5,3,5,1.5,True)+r(9,15.5,3,5,1.5,True),
 "aspect": r(2.5,5,19,14,2,True)+p("M6 12V8h4m8 4v4h-4"),
 "fullscreen": p("M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6"),
 "camera": tone("M3 7h4l2-3h6l2 3h4v13H3Z")+c(12,13,4)+c(18,9.5,.9,True),
 "sleep": tone("M20.5 16A9.1 9.1 0 0 1 8 3.5 9.2 9.2 0 1 0 20.5 16Z")+p("M17 3v5m-2.5-2.5h5"),
 "timer": c(12,14,7.8)+p("M9 2h6m-3 0v4m5 1.5 2-2M12 9v5l3 2"),
 "info": c(12,12,9)+p("M12 11v6")+c(12,7,1.25,True),
 "chart": p("M3 3v18h18M6 15l4-5 4 3 6-7")+c(6,15,1,True)+c(10,10,1,True)+c(14,13,1,True)+c(20,6,1,True),
 "cloud": tone("M7 19a4.5 4.5 0 0 1-.7-9A6 6 0 0 1 18 9.3 4.8 4.8 0 0 1 18 19Z"),
 "language": r(2.5,3,19,18,3,True)+p("M5.5 7.5h9M10 5.5v2m-4 2.5c1.5 3 3.5 4 6.5 5m.5-5c-1 3-3.5 5-7 6m8 2.5 3-7 3 7m-5-2h4"),
 "sports": c(12,12,9)+tone("m12 7 5 3.5-2 5.5H9l-2-5.5Z")+p("M12 7V3m5 7.5 4-2m-6 7.5 3 4m-9-4-3 4m1-9.5-4-2"),
 "news": r(3,3.5,18,17,2,True)+r(6,7,5,5,1)+p("M14 7h4m-4 4h4M6 15h12m-12 3h8"),
 "kids": c(12,12,9)+c(8.5,10,1.3,True)+c(15.5,10,1.3,True)+p("M8 14q4 5 8 0"),
 "nature": tone("M4 20C2 8 11 3 21 3c0 10-5 18-17 17Z")+p("M4 20 16 8m-7 7 1-6m3 2 6 1"),
 "movie": r(3,4,18,16,2,True)+p("M7 4v16m10-16v16M3 8h4m-4 4h4m-4 4h4m10-8h4m-4 4h4m-4 4h4")+p("M10 9v6l5-3Z",True),
 "playlist": p("M4 5h16M4 10h13M4 15h9M4 20h8")+p("M16 14v8l6-4Z",True),
 "folder": tone("M2.5 6V4.5h7l3 3h9v13h-19Z")+p("M2.5 8.5h19"),
 "left": p("m15.5 4.5-8 7.5 8 7.5"),
 "right": p("m8.5 4.5 8 7.5-8 7.5"),
 "up": p("m4.5 15.5 7.5-8 7.5 8"),
 "down": p("m4.5 8.5 7.5 8 7.5-8"),
 "logout": p("M11 3H4v18h7M9 12h12m-5-5 5 5-5 5"),
 "speed": p("M3.5 19a9.5 9.5 0 1 1 17 0M12 13l5-5M6 15l-1-1m7-9v2m7 8 1-1")+c(12,13,2,True),
 "warning": tone("M12 3 22 21H2Z")+p("M12 9v5")+c(12,17.4,1.2,True),
 "loading": p("M12 3a9 9 0 1 1-9 9M12 3v3m-9 6h3"),
 "live": c(12,12,3.5,True)+p("M6 6a8.5 8.5 0 0 0 0 12M18 6a8.5 8.5 0 0 1 0 12M3 3a12 12 0 0 0 0 18M21 3a12 12 0 0 1 0 18"),
 "resize": p("M3 10V3h7m4 18h7v-7M3 3l7 7m11 11-7-7"),
 "bookmark": tone("M6 3h12v18l-6-4-6 4Z"),
 "merge": p("M3 4h3q5 0 6 5l1 2q2 5 5 5h3m-4-4 4 4-4 4M3 20h3q4 0 6-5l1-2q2-5 5-5h3m-4-4 4 4-4 4"),
 "package": tone("m3 7 9-4 9 4v10l-9 4-9-4Z")+p("m3 7 9 4 9-4m-9 4v10M7 5l9 4"),
 "wrench": tone("M15 3a5 5 0 0 0-5.5 6L3 16a3 3 0 0 0 4 4l7-7a5 5 0 0 0 6-6l-4 3-3-3Z")+c(5.5,18,.9,True),
 "mic": r(9,2.5,6,12,3,True)+p("M5 10v2a7 7 0 0 0 14 0v-2m-7 9v3m-4 0h8M9 7h3m-3 4h3"),
 "trophy": tone("M7 3h10v7a5 5 0 0 1-10 0Z")+p("M7 5H3v3q0 5 5 5m9-8h4v3q0 5-5 5m-4 2v5m-5 1h10"),
 "swap": p("M3 7h18l-4-4m4 4-4 4M21 17H3l4-4m-4 4 4 4"),
 "snap": r(3,4,18,16,2,True)+p("M12 4v16")+r(5,6,5,12,1,True),
 "flash": p("M13 1.5 3 14h7l-1 8.5L21 10h-8Z",True),
 "test": tone("M9 3h6m-5 0v7L4 20h16l-6-10V3")+p("M7 15h10")+c(12,17,1,True),
 "help": c(12,12,9)+p("M8.8 8.5a3.4 3.4 0 1 1 5.5 2.5q-2.3 1.5-2.3 3")+c(12,17.3,1.2,True),
 "save_all": tone("M2.5 3h12L18 6.5V18H2.5Z")+p("M6 3v5h8V3M6 18v-5h8v5M19 8h2.5v13H6"),
 "more_vertical": c(12,5,1.8,True)+c(12,12,1.8,True)+c(12,19,1.8,True),
 "minus": p("M4 12h16"),
 "error": c(12,12,9)+p("m8 8 8 8m0-8-8 8"),
 "desktop": r(2.5,3,19,14,2,True)+p("M12 17v4M7 21h10"),
 "drive": r(3,4,18,16,3,True)+p("M3 13h18M6 17h4")+c(16.5,16.5,1.3,True),
 "disc": c(12,12,9)+c(12,12,2.5)+p("m6.5 6.5 3 3m5 5 3 3"),
 "folder_open": p("M3 8V5h7l3 3h7v4")+tone("M3 9h7l2 3h10l-3 9H3Z"),
 "folder_add": tone("M3 5h7l3 3h8v13H3Z")+p("M12 11v7m-3.5-3.5h7"),
 "file": tone("M5 3h9l5 5v13H5Z")+p("M14 3v5h5M8 12h8m-8 4h6"),
 "list": p("M8 5h13M8 12h13M8 19h13")+c(4,5,1.5,True)+c(4,12,1.5,True)+c(4,19,1.5,True),
 "queue": p("M3 5h18M3 10h15M3 15h10M3 20h9")+p("M16 13v8l6-4Z",True),
 "sort": p("M7 4v16m-4-4 4 4 4-4m3-11h7m-7 5h5m-5 5h3"),
 "filter": tone("M3 4h18l-7 9v7l-4 2v-9Z"),
 "copy": p("M16 5V3H3v13h2")+r(8,8,13,13,2,True),
 "clipboard": r(5,5,14,16,2,True)+r(9,2,6,5,1)+p("M8 12h8m-8 4h8"),
 "external": p("M13 3h8v8m0-8L10 14M21 14v7H3V3h7"),
 "keyboard": r(2,5,20,14,3,True)+p("M5.5 9h1m3 0h1m3 0h1m3 0h1M5.5 12h1m3 0h1m3 0h1m3 0h1M7 16h10"),
 "connect": tone("M6 9h12v3a6 6 0 0 1-6 6 6 6 0 0 1-6-6Z")+p("M8 3v6m8-6v6m-4 9v3"),
 "disconnect": p("M8 3v5m8-5v6M6 9h12v3a6 6 0 0 1-6 6v3M2 2l20 20"),
 "secure": r(4,10,16,11,3,True)+p("M8 10V7a4 4 0 0 1 8 0v3m-7 6 2 2 4-4"),
 "bookmark_add": tone("M6 3h12v18l-6-4-6 4Z")+p("M12 6v6m-3-3h6"),
 "check_circle": c(12,12,9)+p("m7 12 3 3 7-7"),
 "folder_media": tone("M3 5h7l3 3h8v13H3Z")+p("M10 11v7l6-3.5Z",True),
 "scan": p("M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5M4 12h16"),
 "clock": c(12,12,9)+p("M12 6v6l4 2"),
 "headphones": p("M4 13v-2a8 8 0 0 1 16 0v2")+r(3,12,4,8,1,True)+r(17,12,4,8,1,True),
 "subtitles": r(2.5,4,19,16,3,True)+p("M6 13h4m3 0h5M6 16h12"),
 "chevron_double": p("m5 5 7 7-7 7m7-14 7 7-7 7"),
 "action": r(3,3,18,18,5,True)+c(7,12,1.3,True)+c(12,12,1.3,True)+c(17,12,1.3,True),
 "grip": c(11,19,1.3,True)+c(15,15,1.3,True)+c(19,11,1.3,True)+c(19,19,1.3,True),
 "dot": c(12,12,5,True),
 "mixed": p("M5 12h14"),
 "hide": tone("M2 12Q12-2 22 12 12 26 2 12Z")+p("M3 3l18 18"),
 "power": p("M12 2v9M7 5a8.5 8.5 0 1 0 10 0"),
 "shield_off": tone("m12 2.5 9 4V12c0 4-5 8.3-9 10-4-1.7-9-6-9-10V6.5Z")+p("M3 3l18 18"),
}
BRAND = '''<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
<defs><linearGradient id="a" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#77e4e6"/><stop offset="1" stop-color="#a8a2ff"/></linearGradient></defs>
<rect x="5" y="5" width="246" height="246" rx="58" fill="#121d35"/>
<rect x="35" y="43" width="186" height="145" rx="31" fill="#253854" stroke="url(#a)" stroke-width="12"/>
<path d="M92 80v71l64-35.5z" fill="url(#a)" stroke-linejoin="round"/>
<circle cx="185" cy="71" r="8" fill="#80f3ca"/><path d="M92 213h72m-36-25v25" fill="none" stroke="#9bbdff" stroke-width="11" stroke-linecap="round"/>
</svg>'''

def svg(key, color="#dfe7ff"):
    safe = escape(str(color), {'"':'&quot;'})
    body = GLYPHS.get(key, GLYPHS["action"]).replace("currentColor", safe)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
            '<g fill="none" stroke="'+safe+'" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">'
            +body+'</g></svg>')
