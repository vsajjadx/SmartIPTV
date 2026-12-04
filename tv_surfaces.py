"""TV Glass: adaptive auxiliary surfaces and vector chrome.

The original player owns data, signals, commands, validation and native video.
This layer owns the presentation of those controls. Never replace a media
surface or a user's channel logo, nor change an item's underlying text/data.
"""
from dataclasses import dataclass
import tv_controls
import re
import logging
import weakref
from PyQt6 import sip
from PyQt6.QtCore import Qt, QObject, QEvent, QTimer, QSize, QRect, QRectF, QPointF
from PyQt6.QtGui import QIcon, QPainter, QColor, QPen, QPalette, QFont, QLinearGradient, QFontMetrics
from PyQt6.QtWidgets import (
    QApplication, QWidget, QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFormLayout, QFrame, QLabel, QLineEdit, QTextEdit, QPlainTextEdit,
    QAbstractButton, QPushButton, QToolButton, QCheckBox, QRadioButton,
    QComboBox, QAbstractSpinBox, QListWidget, QTreeWidget, QTableWidget,
    QAbstractItemView, QStyledItemDelegate, QStyle, QStyleFactory, QProxyStyle,
    QStyleOption, QStyleOptionViewItem, QStyleOptionButton, QStyleOptionToolButton, QStylePainter, QScrollArea, QSplitter, QTabWidget, QGroupBox,
    QProgressBar, QSlider, QMenu, QMessageBox, QFileDialog, QInputDialog,
    QDialogButtonBox, QSizePolicy, QSizeGrip
)

@dataclass(frozen=True)
class Surface:
    title: str
    fa: str
    desc: str
    fa_desc: str
    icon: str
    width: int
    height: int
    mode: str = "form"

# Deliberately explicit: new application-owned dialogs must receive a profile.
PROFILES = {
 "AccountManagerDialog": Surface("Playlists & accounts","حساب‌ها و فهرست پخش","Manage sources, credentials and your active playlist.","منابع، حساب‌ها و فهرست پخش فعال را مدیریت کنید.","accounts",840,600,"master"),
 "PasswordManagerDialog": Surface("Saved credentials","اطلاعات ورود","Manage saved website sign-ins.","اطلاعات ورود ذخیره‌شده را مدیریت کنید.","key",790,610,"master"),
 "FolderManagerDialog": Surface("Media folders","پوشه‌های رسانه","Choose folders for your local library.","پوشه‌های کتابخانه محلی را انتخاب کنید.","folder",720,520,"list"),
 "MultiM3UMergeDialog": Surface("Merge playlists","ترکیب فهرست‌های پخش","Combine and prioritize your media sources.","منابع رسانه را ترکیب و اولویت‌بندی کنید.","merge",810,690,"list"),
 "SiteEditDialog": Surface("Website","وب‌سایت","Edit the website name and address.","نام و نشانی وب‌سایت را ویرایش کنید.","web",630,430,"form"),
 "ChannelEditDialog": Surface("Channel details","اطلاعات شبکه","Edit the stream, display name and artwork.","نام، نشانی پخش و تصویر شبکه را ویرایش کنید.","tv",650,460,"form"),
 "ScheduleDialog": Surface("Scheduled recordings","ضبط زمان‌بندی‌شده","Create and manage recording jobs.","برنامه‌های ضبط را ایجاد و مدیریت کنید.","timer",800,690,"list"),
 "WatchHistoryDialog": Surface("Viewing history","تاریخچه تماشا","Return to a channel or programme you watched.","به شبکه یا برنامه قبلی برگردید.","history",800,590,"list"),
 "StatsDialog": Surface("Viewing statistics","آمار تماشا","Review viewing activity and favorite channels.","فعالیت تماشا و شبکه‌های محبوب را مرور کنید.","chart",750,640,"list"),
 "BandwidthStatsDialog": Surface("Network usage","مصرف شبکه","Monitor bandwidth and traffic over time.","پهنای باند و ترافیک را بررسی کنید.","signal",870,660,"list"),
 "EPGChannelDialog": Surface("Programme information","اطلاعات برنامه","See the current and upcoming programmes.","برنامه‌های فعلی و بعدی را مشاهده کنید.","guide",790,560,"list"),
 "EPGTimelineDialog": Surface("Programme guide","راهنمای برنامه‌ها","Browse the television schedule.","جدول پخش شبکه‌ها را مرور کنید.","guide",1050,680,"existing"),
 "GuideDialog": Surface("Programme guide","راهنمای برنامه‌ها","Browse, watch or schedule programmes.","برنامه‌ها را مرور، تماشا یا ضبط کنید.","guide",1150,760,"existing"),
 "CatchupDialog": Surface("Catch-up TV","بازپخش تلویزیون","Choose an available past programme.","یک برنامه قبلی موجود را انتخاب کنید.","rewind",800,560,"list"),
 "DownloadManagerDialog": Surface("Downloads","دانلودها","Monitor and manage media downloads.","دانلودهای رسانه را بررسی و مدیریت کنید.","download",810,550,"list"),
 "SubtitleSearchDialog": Surface("Find subtitles","جستجوی زیرنویس","Search for matching subtitles and load a result.","زیرنویس مناسب را پیدا و بارگذاری کنید.","cc",800,600,"list"),
 "SubtitleNetworkDialog": Surface("Subtitle connection","اتصال زیرنویس","Configure the subtitle service connection.","اتصال سرویس زیرنویس را تنظیم کنید.","network",760,620,"form"),
 "SubtitleSettingsDialog": Surface("Live subtitles & translation","زیرنویس زنده و ترجمه","Manage the recognition engine, language and appearance.","موتور تشخیص، زبان و ظاهر زیرنویس را تنظیم کنید.","ai",900,780,"existing"),
 "SettingsDialog": Surface("Playback preferences","تنظیمات پخش","Configure playback and recording preferences.","پخش و ضبط را تنظیم کنید.","sliders",760,650,"form"),
 "FullSettingsWindow": Surface("Settings","تنظیمات","Control the SmartIPTV experience.","امکانات SmartIPTV را مدیریت کنید.","settings",1200,820,"existing"),
 "ThemeDialog": Surface("Appearance","ظاهر برنامه","Choose the look and feel of your television interface.","ظاهر رابط تلویزیونی را انتخاب کنید.","image",710,530,"list"),
 "ProxySettingsDialog": Surface("Network & VPN","شبکه و VPN","Manage connection profiles and test connectivity.","پروفایل‌های اتصال را مدیریت و آزمایش کنید.","shield",990,810,"existing"),
 "_SubscriptionManagerDialog": Surface("VPN subscriptions","اشتراک‌های VPN","Manage subscription sources and updates.","منابع اشتراک و به‌روزرسانی‌ها را مدیریت کنید.","link",830,610,"list"),
 "CastDialog": Surface("Cast to a device","پخش روی دستگاه دیگر","Find a compatible receiver on your network.","گیرنده سازگار را در شبکه پیدا کنید.","cast",740,570,"list"),
 "AudioEqualizerDialog": Surface("Audio equalizer","اکولایزر صدا","Adjust the sound profile and individual bands.","پروفایل صدا و باندهای فرکانسی را تنظیم کنید.","audio",840,580,"form"),
 "VideoFilterDialog": Surface("Picture settings","تنظیمات تصویر","Fine-tune brightness, contrast and video filters.","روشنایی، کنتراست و فیلترهای تصویر را تنظیم کنید.","brightness",740,600,"form"),
 "ParentalPinDialog": Surface("Protected content","محتوای محافظت‌شده","Enter your PIN to continue.","برای ادامه رمز والدین را وارد کنید.","lock",480,440,"compact"),
 "ParentalControlDialog": Surface("Parental controls","کنترل والدین","Manage restricted categories and PIN protection.","دسته‌های محدود و رمز والدین را مدیریت کنید.","lock",780,680,"list"),
 "CloudBackupDialog": Surface("Backup & restore","پشتیبان‌گیری و بازیابی","Export or restore the existing application data.","داده‌های برنامه را پشتیبان‌گیری یا بازیابی کنید.","cloud",750,570,"form"),
 "FFmpegSetupDialog": Surface("Media tools","ابزارهای رسانه","Configure the required FFmpeg component.","ابزار موردنیاز FFmpeg را تنظیم کنید.","package",700,400,"compact"),
 "_PiPManagerDialog": Surface("Picture-in-picture","تصویر در تصویر","Manage floating channels and their layout.","شبکه‌های شناور و چیدمان آن‌ها را مدیریت کنید.","pip",880,680,"existing"),
 "AppFileDialog": Surface("Browse files","مرور فایل‌ها","Select a file or folder from your device.","فایل یا پوشه‌ای از دستگاه انتخاب کنید.","folder",1000,660,"existing"),
 "StyledTextInputDialog": Surface("Enter information","ورود اطلاعات","Enter or edit the requested value.","مقدار موردنظر را وارد یا ویرایش کنید.","edit",550,340,"compact"),
 "_VpnMsgDialog": Surface("VPN connection","اتصال VPN","Review the connection status.","وضعیت اتصال را بررسی کنید.","shield",560,350,"compact"),
 "_ConfirmDialog": Surface("Confirm action","تأیید عملیات","Review the action before continuing.","پیش از ادامه، عملیات را بررسی کنید.","warning",520,330,"compact"),
}

# Native Qt symbols and application icons use one line-weight and color system.
NATIVE_ICONS = {
 "SP_TitleBarMenuButton":"tv","SP_DialogSaveAllButton":"save_all",
 "SP_ToolBarHorizontalExtensionButton":"chevron_double","SP_ToolBarVerticalExtensionButton":"more_vertical",
 "SP_TabCloseButton":"close","SP_TitleBarMinButton":"minimize","SP_TitleBarMaxButton":"maximize",
 "SP_TitleBarCloseButton":"close","SP_TitleBarNormalButton":"restore",
 "SP_TitleBarShadeButton":"up","SP_TitleBarUnshadeButton":"down",
 "SP_TitleBarContextHelpButton":"help","SP_DockWidgetCloseButton":"close",
 "SP_MessageBoxInformation":"info","SP_MessageBoxWarning":"warning",
 "SP_MessageBoxCritical":"error","SP_MessageBoxQuestion":"help",
 "SP_DesktopIcon":"desktop","SP_ComputerIcon":"desktop","SP_TrashIcon":"trash",
 "SP_DriveFDIcon":"drive","SP_DriveHDIcon":"drive","SP_DriveCDIcon":"disc",
 "SP_DriveDVDIcon":"disc","SP_DriveNetIcon":"network",
 "SP_DirOpenIcon":"folder_open","SP_DirClosedIcon":"folder",
 "SP_DirHomeIcon":"home","SP_DirIcon":"folder","SP_FileIcon":"file",
 "SP_FileLinkIcon":"link","SP_DirLinkIcon":"link","SP_DirLinkOpenIcon":"folder_open",
 "SP_FileDialogStart":"home","SP_FileDialogEnd":"folder",
 "SP_FileDialogToParent":"up","SP_FileDialogNewFolder":"folder_add",
 "SP_FileDialogDetailedView":"list","SP_FileDialogInfoView":"info",
 "SP_FileDialogContentsView":"list","SP_FileDialogListView":"list",
 "SP_FileDialogBack":"back","SP_DialogOkButton":"check","SP_DialogCancelButton":"close",
 "SP_DialogHelpButton":"help","SP_DialogOpenButton":"folder_open",
 "SP_DialogSaveButton":"save","SP_DialogCloseButton":"close",
 "SP_DialogApplyButton":"check","SP_DialogResetButton":"refresh",
 "SP_DialogDiscardButton":"trash","SP_DialogYesButton":"check",
 "SP_DialogNoButton":"close","SP_ArrowUp":"up","SP_ArrowDown":"down",
 "SP_ArrowLeft":"left","SP_ArrowRight":"right","SP_ArrowBack":"back",
 "SP_ArrowForward":"right","SP_BrowserReload":"refresh","SP_BrowserStop":"stop",
 "SP_MediaPlay":"play","SP_MediaStop":"stop","SP_MediaPause":"pause",
 "SP_MediaSkipForward":"next","SP_MediaSkipBackward":"prev",
 "SP_MediaSeekForward":"forward","SP_MediaSeekBackward":"rewind",
 "SP_MediaVolume":"volume","SP_MediaVolumeMuted":"mute",
 "SP_LineEditClearButton":"close","SP_DialogYesToAllButton":"check",
 "SP_DialogNoToAllButton":"close","SP_DialogAbortButton":"stop",
 "SP_DialogRetryButton":"refresh","SP_DialogIgnoreButton":"right",
 "SP_RestoreDefaultsButton":"refresh","SP_DialogRestoreDefaultsButton":"refresh",
 "SP_VistaShield":"shield","SP_CommandLink":"right",
}
EXTRA_ICONS = {
 "save_all": '<path d="M3 4h12l3 3v12H3zm16 5h2v13H7v-2M6 4v6h8V4M6 19v-6h8v6"/>',
 "more_vertical": '<circle cx="12" cy="4" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="12" cy="20" r="1.5"/>',
 "minus": '<path d="M5 12h14"/>',
 "error": '<circle cx="12" cy="12" r="9"/><path d="m8 8 8 8m0-8-8 8"/>',
 "desktop": '<rect x="3" y="3" width="18" height="14" rx="2"/><path d="M12 17v4M7 21h10"/>',
 "drive": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M3 14h18m-5 2.5h2"/>',
 "disc": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2"/><path d="m6 7 3 3m6 5 3 3"/>',
 "folder_open": '<path d="M3 7V5h7l3 3h7v3M3 8h7l2 3h10l-3 9H3z"/>',
 "folder_add": '<path d="M3 5h7l3 3h8v12H3zm9 7v5m-2.5-2.5h5"/>',
 "file": '<path d="M6 3h8l4 4v14H6zm8 0v5h4M9 12h6m-6 4h6"/>',
 "list": '<path d="M8 5h13M8 12h13M8 19h13"/><circle cx="3" cy="5" r="1"/><circle cx="3" cy="12" r="1"/><circle cx="3" cy="19" r="1"/>',
 "queue": '<path d="M3 5h18M3 10h14M3 15h10m3-1v8l6-4z"/>',
 "sort": '<path d="M7 4v16m-4-4 4 4 4-4m3-11h7m-7 5h5m-5 5h3"/>',
 "filter": '<path d="M3 4h18l-7 8v7l-4 2v-9z"/>',
 "copy": '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 5V3H3v13h2"/>',
 "clipboard": '<rect x="5" y="5" width="14" height="16" rx="2"/><rect x="9" y="2" width="6" height="5" rx="1"/><path d="M8 12h8m-8 4h8"/>',
 "external": '<path d="M12 3h9v9m0-9L10 14m11-1v8H3V3h8"/>',
 "keyboard": '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M5 9h2m2 0h2m2 0h2m2 0h2M5 12h2m2 0h2m2 0h2m2 0h2M7 16h10"/>',
 "connect": '<path d="M8 3v6m8-6v6M6 9h12v3a6 6 0 0 1-6 6v3m-6-9H4m14 0h2"/>',
 "disconnect": '<path d="M8 3v6m8-6v6M6 9h12v3a6 6 0 0 1-6 6v3M3 3l18 18"/>',
 "secure": '<rect x="5" y="10" width="14" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-7 6 2 2 4-4"/>',
 "bookmark_add": '<path d="M6 3h12v18l-6-4-6 4zM12 6v6m-3-3h6"/>',
 "check_circle": '<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>',
 "folder_media": '<path d="M3 5h7l3 3h8v12H3zM10 11v6l5-3z"/>',
 "scan": '<path d="M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5M4 12h16"/>',
 "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
 "headphones": '<path d="M4 13v-2a8 8 0 0 1 16 0v2M4 13h3v7H4zm13 0h3v7h-3z"/>',
 "subtitles": '<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M5 13h6m3 0h5M5 16h14"/>',
 "chevron_double": '<path d="m5 5 6 7-6 7m8-14 6 7-6 7"/>',
}

# Styling applies to app-owned chrome, not web pages, channel art or subtitle previews.
SURFACE_QSS = """
QDialog[tvSurfaceV3="true"] {background:#0e172c;color:#f1f3ff;border:1px solid #495d86;border-radius:20px;}
QWidget#tvDialogBody {background:transparent;border:none;}
QFrame#tvDialogHeader {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #253a60,stop:.7 #202a49,stop:1 #191f38);
  border:1px solid #4d5e8b;border-radius:15px;}
QFrame#tvCard,QWidget#tvFormPanel {background:#17283e;border:1px solid #2e445f;border-radius:14px;}
QFrame#tvListRail {background:#121c32;border:1px solid #35496c;border-radius:14px;}
QFrame#tvActionBar {background:#162339;border:0;border-top:1px solid #385071;border-radius:9px;}
QLabel {background:transparent;border:none;color:#edf2ff;}
QGroupBox {background:#17223c;color:#d9e4ff;font-size:15px;font-weight:600;border:1px solid #3c5077;border-radius:14px;margin-top:16px;padding:15px 11px 11px;}
QGroupBox::title {subcontrol-origin:margin;left:15px;padding:0 7px;}
QTabWidget::pane {background:#15213a;border:1px solid #3d527b;border-radius:12px;top:-1px;}
QTabBar::tab {background:#202d4d;color:#c5d2f3;border:1px solid #34476e;border-radius:9px;padding:10px 15px;margin:3px;}
QTabBar::tab:selected {background:#4058a0;border-color:#94b1ff;color:#ffffff;}
QScrollArea {background:transparent;border:none;}
QScrollBar:vertical {background:#152039;width:9px;border-radius:4px;}
QScrollBar::handle:vertical {background:#5b70a1;border-radius:4px;min-height:32px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar:horizontal {background:#152039;height:9px;border-radius:4px;}
QScrollBar::handle:horizontal {background:#5b70a1;border-radius:4px;min-width:32px;}
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {width:0;}
QScrollBar::add-page,QScrollBar::sub-page {background:transparent;}
QToolTip {background:#243554;color:#f6f7ff;border:1px solid #8296c6;border-radius:8px;padding:8px;}
"""
FIELD_QSS = """
QLineEdit,QTextEdit,QPlainTextEdit,QSpinBox,QDoubleSpinBox,QDateEdit,QTimeEdit,QDateTimeEdit,QComboBox {
 background:#111c33;color:#f0f3ff;border:1px solid #485d88;border-radius:10px;
 padding:8px 11px;selection-background-color:#5574bd;selection-color:#ffffff;
}
QLineEdit:hover,QComboBox:hover,QAbstractSpinBox:hover {border-color:#7793ce;}
QLineEdit:focus,QTextEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QAbstractSpinBox:focus {border:2px solid #9db8ff;background:#172744;}
QLineEdit:disabled,QComboBox:disabled,QAbstractSpinBox:disabled {background:#1b263b;color:#8290af;border-color:#34425f;}
QComboBox::drop-down {width:27px;border:0;}
QComboBox QAbstractItemView {background:#182745;color:#ecf1ff;selection-background-color:#455fa5;selection-color:white;border:1px solid #6378ad;padding:4px;}
"""
CONTROL_QSS = """
QPushButton,QToolButton {background:#263653;color:#f2f5ff;border:1px solid #4d6289;border-radius:10px;padding:7px 12px;font-weight:600;}
QPushButton:hover,QToolButton:hover {background:#354a79;border-color:#8bb6ff;}
QPushButton:focus,QToolButton:focus {background:#354d83;border:2px solid #b1caff;}
QPushButton:pressed,QToolButton:pressed {background:#4b4c91;}
QPushButton:checked,QToolButton:checked {background:#3a549b;border-color:#a1bbff;}
QPushButton:disabled,QToolButton:disabled {background:#1d263b;color:#8490ab;border-color:#354260;}
QPushButton[tvIntent="primary"],QToolButton[tvIntent="primary"] {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #386cd0,stop:1 #7251b9);border:1px solid #91baff;color:#fff;}
QPushButton[tvIntent="primary"]:hover,QToolButton[tvIntent="primary"]:hover {background:#5277c6;border-color:#c5dbff;}
QPushButton[tvIntent="primary"]:focus,QToolButton[tvIntent="primary"]:focus {border:2px solid #e8eaff;}
QPushButton[tvIntent="danger"],QToolButton[tvIntent="danger"] {background:#4b2943;border:1px solid #a75c7b;color:#ffdce6;}
QPushButton[tvIntent="danger"]:hover,QToolButton[tvIntent="danger"]:hover {background:#6d344d;border-color:#f59ab6;}
QPushButton[tvIntent="quiet"],QToolButton[tvIntent="quiet"] {background:#202b45;color:#d6e0f9;}
QPushButton:disabled,QToolButton:disabled {background:#1d263b;color:#8490ab;border-color:#354260;}
"""
LIST_QSS = """
QListWidget,QTreeWidget,QTableWidget,QListView,QTreeView,QTableView {
 background:#111b30;color:#eef3ff;border:1px solid #3d5076;border-radius:12px;outline:none;
 selection-background-color:#384f8b;selection-color:#fff;alternate-background-color:#18243e;
}
QListWidget::item,QTreeWidget::item,QListView::item {padding:8px 10px;border:1px solid transparent;border-radius:8px;}
QListWidget::item:hover,QTreeWidget::item:hover,QListView::item:hover {background:#24395d;border-color:#5375ab;}
QListWidget::item:selected,QTreeWidget::item:selected,QListView::item:selected {background:#384f8b;border:1px solid #8eaff5;color:white;}
QHeaderView::section {background:#263754;color:#e3eaff;padding:9px 10px;border:0;border-bottom:1px solid #4e6389;font-weight:600;}
QTableView {gridline-color:#2b3c5a;}
"""
CHECK_QSS = "QCheckBox,QRadioButton{color:#e6edff;spacing:9px;padding:4px 0;}QCheckBox:disabled,QRadioButton:disabled{color:#8794b1;}"
SLIDER_QSS = """
QSlider::groove:horizontal{background:#324565;height:7px;border-radius:3px;}
QSlider::sub-page:horizontal{background:#829dff;border-radius:3px;}
QSlider::handle:horizontal{background:#e8edff;border:1px solid #91aaff;width:17px;margin:-5px 0;border-radius:8px;}
QSlider::groove:vertical{background:#324565;width:7px;border-radius:3px;}
QSlider::add-page:vertical{background:#829dff;border-radius:3px;}
QSlider::handle:vertical{background:#e8edff;border:1px solid #91aaff;height:17px;margin:0 -5px;border-radius:8px;}
QProgressBar{background:#26344f;border:1px solid #465c83;color:#f3f5ff;text-align:center;border-radius:7px;}
QProgressBar::chunk{background:#7897fa;border-radius:6px;}
"""
MENU_QSS = """
QMenu{background:#15213a;color:#edf2ff;border:1px solid #6379a8;border-radius:12px;padding:6px;}
QMenu::item{padding:9px 22px 9px 10px;border-radius:8px;margin:2px;}
QMenu::item:selected{background:#3d548c;color:#fff;}QMenu::separator{height:1px;background:#3c5075;margin:5px 8px;}
QMenu::item:disabled{color:#8896b3;}
"""
FIELD_QSS += tv_controls.FIELD_ART
CHECK_QSS += tv_controls.CHOICE_ART
LIST_QSS += tv_controls.VIEW_ART
MENU_QSS += tv_controls.MENU_ART

NO_TOUCH = {"SubtitleOverlay","VideoWidget","_VideoWallpaperWindow","_FullscreenVideoWindow",
            "QWebEngineView","QWebEnginePage"}
CHROME_TYPES = {"TVOSDMenu","FullscreenInfoBar","_FloatingControlBar","_MiniControlBar","_MiniOSDBar",
 "_QuickSearchBar","_WinControlPill","_SignalInfoOverlay","ChannelInfoOverlay","ChannelPreviewCard",
 "BrowserTab","BrowserPanel","PiPSingleWindow","MultiViewWindow","MiniPlayerWindow","CloudBackupPanel",
 "_ResizableSearchPanel","_GlassTip","ToastOSD","HUDOverlay","SBlockPopup","_PiPChannelPicker"}
FIELD_TYPES = (QLineEdit,QTextEdit,QPlainTextEdit,QComboBox,QAbstractSpinBox)
PRIMARY_WORDS = ("apply","connect","save","watch","play","download & load","export","import","select folder","open file",
 "ذخیره","اعمال","اتصال","تماشا","پخش","تأیید","انتخاب","دانلود")
DANGER_WORDS = ("delete","remove","clear all","disconnect","abort","حذف","پاک کردن","قطع اتصال")
QUIET_WORDS = ("cancel","close","back","لغو","بستن","بازگشت")
def _alive(ref):
    obj=ref()
    return obj if obj is not None and not sip.isdeleted(obj) else None

def _fa(root):
    p=root
    for _ in range(8):
        if p is None:break
        for owner in (p, getattr(p, "_player_ref", None)):
            cfg=getattr(owner,"config_data",None)
            if isinstance(cfg,dict):
                return str(cfg.get("settings",{}).get("app_language","en")).lower().split("-")[0] in ("fa","persian")
        p=p.parentWidget() if isinstance(p,QWidget) else None
    return QApplication.instance().layoutDirection()==Qt.LayoutDirection.RightToLeft

def _says(root,en,fa):return fa if _fa(root) else en

def _plain_label(text,size=13,color="#c8d6f1",weight=500):
    w=QLabel(text);w.setWordWrap(True)
    w.setStyleSheet(f"QLabel{{font-size:{size}px;font-weight:{weight};color:{color};background:transparent;border:none;}}")
    return w

def _frame(name):
    w=QFrame();w.setObjectName(name);w.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
    return w

class SurfaceBackdrop(QWidget):
    """Paint a real, opaque dialog surface below the original content layout."""
    def __init__(self,root):
        super().__init__(root)
        self.setObjectName("tvSurfaceBackdrop")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents,True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        root.installEventFilter(self)
        self.setGeometry(root.rect());self.show();self.lower()

    def eventFilter(self,obj,event):
        if event.type() in (QEvent.Type.Resize,QEvent.Type.Show):
            self.setGeometry(obj.rect());self.lower()
        return False

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient=QLinearGradient(0,0,self.width(),self.height())
        gradient.setColorAt(0,QColor("#112039"))
        gradient.setColorAt(.55,QColor("#10192e"))
        gradient.setColorAt(1,QColor("#1b1933"))
        p.setBrush(gradient);p.setPen(QPen(QColor("#495d86"),1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),20,20)
        p.end()

class SymbolLabelPainter(QObject):
    """Use vector app symbols without changing a label's data or translations."""
    def __init__(self,ns,label):
        super().__init__(label);self.ns=ns

    def eventFilter(self,w,event):
        if event.type()!=QEvent.Type.Paint:return False
        text=w.text()
        if not text or "<" in text:return False
        if w.pixmap() is not None and not w.pixmap().isNull():return False
        if w.textInteractionFlags() & (Qt.TextInteractionFlag.TextSelectableByMouse|Qt.TextInteractionFlag.TextSelectableByKeyboard):return False
        key,display=self.ns["icon_for_text"](text)
        if not key or display==text:return False
        rect=w.contentsRect().adjusted(w.margin(),w.margin(),-w.margin(),-w.margin())
        if rect.width()<12 or rect.height()<12:return False
        p=QPainter(w);option=QStyleOption();option.initFrom(w)
        w.style().drawPrimitive(QStyle.PrimitiveElement.PE_Widget,option,p,w)
        p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setFont(w.font())
        size=min(28,max(13,QFontMetrics(w.font()).height()),rect.height())
        tint="#ffcd83" if key=="warning" else "#bed1f5"
        if not display:
            target=QRect(rect.center().x()-size//2,rect.center().y()-size//2,size,size)
            self.ns["icon"](key,tint,64).paint(p,target)
        else:
            rtl=w.layoutDirection()==Qt.LayoutDirection.RightToLeft
            width=min(rect.width(),QFontMetrics(w.font()).horizontalAdvance(display)+size+7)
            align=w.alignment()
            x=rect.right()-width+1 if align & Qt.AlignmentFlag.AlignRight else rect.center().x()-width//2 if align & Qt.AlignmentFlag.AlignHCenter else rect.left()
            ix=x+width-size if rtl else x
            self.ns["icon"](key,tint,64).paint(p,QRect(ix,rect.top() if w.wordWrap() else rect.center().y()-size//2,size,size))
            target=QRect(x if rtl else x+size+7,rect.top(),max(1,width-size-7),rect.height())
            flags=int((Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft)|Qt.AlignmentFlag.AlignVCenter)
            if w.wordWrap():flags|=int(Qt.TextFlag.TextWordWrap)
            p.setPen(w.palette().color(QPalette.ColorRole.WindowText));p.drawText(target,flags,display)
        p.end();return True

def _button_intent(text):
    t=str(text or "").casefold()
    if any(w in t for w in DANGER_WORDS):return "danger"
    if any(w in t for w in QUIET_WORDS):return "quiet"
    if any(w in t for w in PRIMARY_WORDS) or t.strip() in ("ok","yes"):return "primary"
    return "secondary"

def _trim_chrome(ns,text):
    key,display=ns["icon_for_text"](text)
    return display if key and display else str(text or "")

def _semantic_icon(ns,text,tip=""):
    # Exact leading glyphs and explicit button tooltips take precedence.
    key,display=ns["icon_for_text"](text,tip)
    s=(str(text)+" "+str(tip)).casefold()
    # Specific intent has priority over generic leading pictograms.
    precise=(("multi-view","multiview"),("multiview","multiview"),
             ("remove from favorites","fav"),("add to favorites","fav"),
             ("subtitle file","subtitles"),("live subtitles","cc"),
             ("quit","power"),("exit","power"),("timeshift","history"),
             ("hide channel","hide"),("show channel","eye"),
             ("\u0686\u0646\u062f\u0646\u0645\u0627\u06cc\u06cc","multiview"),
             ("\u067e\u0646\u0647\u0627\u0646 \u06a9\u0631\u062f\u0646 \u06a9\u0627\u0646\u0627\u0644","hide"),
             ("\u062e\u0631\u0648\u062c","power"))
    for word,k in precise:
        if word in s:return k,display if key else str(text or "")
    if key:return key,display
    exact=(("copy","copy"),("paste","clipboard"),("sort","sort"),("filter","filter"),
           ("scan","scan"),("disconnect","disconnect"),("connect","connect"),
           ("select folder","folder_open"),("new folder","folder_add"),("open file","file"),
           ("keyboard","keyboard"),("playlist","playlist"),("confirm","check_circle"),
           ("انتخاب پوشه","folder_open"),("کپی","copy"),("اتصال","connect"),
           ("پخش","play"),("ضبط","record"),("حذف","trash"),("ذخیره","save"))
    for word,k in exact:
        if word in s and k in ns["ICONS"]:return k,str(text or "")
    return ns["key_for_label"](str(text or ""))

def _parent_excluded(w,root=None):
    p=w
    while p is not None:
        if p.property("tvTransportManaged") or p.property("tvSurfaceManaged"):return True
        if type(p).__name__ in NO_TOUCH:return True
        if p is root:return False
        p=p.parentWidget()
    return False

def _polish_button(ns,w,compact=False):
    if not isinstance(w,(QPushButton,QToolButton)):return
    raw=w.text() if hasattr(w,"text") else ""
    tip=w.toolTip()
    if type(w).__name__=="_VpnToggleBtn":
        w.setAccessibleName(tip or "VPN")
        return
    key,display=_semantic_icon(ns,raw,tip)
    # TVPushButton/TVToolButton render legacy state text in paintEvent.
    # Do not freeze their changing play/pause, volume or recording icons.
    dynamic=isinstance(w,(ns["TVPushButton"],ns["TVToolButton"]))
    if dynamic:w.setProperty("tvUseSemanticIcon",True)
    existing=w.icon()
    foreign=not existing.isNull() and not ns["is_theme_icon"](existing)
    if foreign or (existing.isNull() and key and not dynamic):
        # Re-evaluate the command, not the artwork of a legacy or platform icon.
        w.setIcon(ns["icon"](key or "action"));w.setIconSize(QSize(20,20))
        if key and display!=raw and not dynamic:w.setText(display)
    if not w.accessibleName():
        w.setAccessibleName(display or tip or (key.replace("_"," ").title() if key else raw))
    intent=_button_intent(display or raw or tip)
    w.setProperty("tvIntent",intent)
    # Color controls have their own visual data; never cover a swatch.
    if any(v in (raw+" "+tip+" "+w.objectName()).casefold() for v in ("color", "colour", "swatch", "رنگ")) and not compact:return
    if not w.property("tvV3Styled"):
        w.setProperty("tvV3Styled",True)
        # Do not overwrite custom color swatches, icon-only transport buttons
        # or deliberately styled recording / mute state controls.
        if not compact and (display if key else raw):
            if w.maximumHeight()>=38:w.setMinimumHeight(max(w.minimumHeight(),38))
            # Legacy fixed widths were measured before vector icons/padding.
            # Release only undersized text buttons; icon targets stay compact.
            needed=QFontMetrics(w.font()).horizontalAdvance(display or raw)+32+(24 if key or not w.icon().isNull() else 0)
            if w.maximumWidth()<min(needed,260):
                w.setMaximumWidth(16777215);w.setMinimumWidth(min(needed,260))
            w.setStyleSheet(CONTROL_QSS)
            w.setCursor(Qt.CursorShape.PointingHandCursor)
        elif not compact and w.maximumWidth()>=30:
            w.setStyleSheet(CONTROL_QSS+"QPushButton,QToolButton{padding:3px;}")
    if w.focusPolicy()!=Qt.FocusPolicy.NoFocus:
        w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

def _field_style(w):
    # Native spin/combo editors are painted by their containing control.
    if isinstance(w,QLineEdit) and isinstance(w.parentWidget(),(QAbstractSpinBox,QComboBox)):return
    # Preserve validators, echo modes, input masks, ranges and user values.
    if not w.property("tvV3Field"):
        w.setProperty("tvV3Field",True);w.setStyleSheet(FIELD_QSS)
        if isinstance(w,(QLineEdit,QComboBox,QAbstractSpinBox)):
            if w.maximumHeight()>=36:w.setMinimumHeight(max(36,w.minimumHeight()))
        if isinstance(w,QLineEdit) and not w.accessibleName():
            w.setAccessibleName(w.placeholderText() or w.objectName())
        if isinstance(w,QComboBox) and w.view():
            w.view().setStyleSheet(LIST_QSS)

class VectorListDelegate(QStyledItemDelegate):
    """Display-only decorations; do not mutate source item titles or UserRole."""
    def __init__(self,ns,key,parent):
        super().__init__(parent);self.ns=ns;self.key=key
    def initStyleOption(self,opt,index):
        super().initStyleOption(opt,index)
        k,display=self.ns["icon_for_text"](opt.text)
        if k and display:opt.text=display
        if opt.icon.isNull():
            opt.icon=self.ns["icon"](k or self.key,"#b8ccf8")
            opt.features|=QStyleOptionViewItem.ViewItemFeature.HasDecoration
            opt.decorationSize=QSize(23,23)
    def sizeHint(self,option,index):
        hint=super().sizeHint(option,index);hint.setHeight(max(42,hint.height()));return hint

class CaptionSync(QObject):
    def __init__(self,field,caption):
        super().__init__(field);self.caption=weakref.ref(caption)
    def eventFilter(self,obj,event):
        if event.type() in (QEvent.Type.Show,QEvent.Type.Hide,QEvent.Type.ShowToParent,QEvent.Type.HideToParent):
            cap=_alive(self.caption)
            if cap is not None:cap.setVisible(not obj.isHidden())
        return False

def _caption_for(ns,root,w,caption):
    cap=_plain_label(caption,12,"#b7c9ed",600)
    cap.setBuddy(w);cap.setVisible(not w.isHidden())
    f=CaptionSync(w,cap);w.installEventFilter(f);w._tv_caption_sync=f
    w.setAccessibleName(caption)
    return cap

def _find_layout(widget,control):
    def rec(lay):
        if lay is None:return None
        for i in range(lay.count()):
            it=lay.itemAt(i)
            if it.widget() is control:return lay,i
            sub=it.layout() or (it.widget().layout() if it.widget() is not None else None)
            v=rec(sub)
            if v:return v
        return None
    return rec(widget.layout())

def _form_caption(ns,root,attr,en,fa):
    field=getattr(root,attr,None)
    if not isinstance(field,FIELD_TYPES) or field.property("tvCaption"):return
    found=_find_layout(root,field)
    if not found:return
    lay,i=found
    if not isinstance(lay,QVBoxLayout):return
    previous=lay.itemAt(i-1).widget() if i>0 else None
    if isinstance(previous,QLabel) and previous.text().strip() and not isinstance(previous,ns["TVLabel"]):
        previous.setStyleSheet("QLabel{font-size:12px;font-weight:600;color:#b7c9ed;background:transparent;border:none;}")
        previous.setBuddy(field);field.setAccessibleName(previous.text())
        field.setProperty("tvCaption",True);return
    cap=_caption_for(ns,root,field,_says(root,en,fa));lay.insertWidget(i,cap)
    field.setProperty("tvCaption",True)

def _title_header(ns,root,profile,close_button=None):
    head=_frame("tvDialogHeader");row=QHBoxLayout(head);row.setContentsMargins(15,13,15,13);row.setSpacing(12)
    ico=QLabel();ico.setPixmap(ns["icon"](profile.icon,"#c1d9ff",72).pixmap(34,34));ico.setFixedSize(40,40)
    ico.setAlignment(Qt.AlignmentFlag.AlignCenter);row.addWidget(ico)
    col=QVBoxLayout();col.setSpacing(3)
    title=_plain_label(_says(root,profile.title,profile.fa),22,"#f4f6ff",700)
    # Dynamic, caller-specific prompts remain in the original content.
    col.addWidget(title);col.addWidget(_plain_label(_says(root,profile.desc,profile.fa_desc),13,"#b4c5ea",400))
    row.addLayout(col,1)
    if close_button is None:
        close_button=QToolButton();close_button.setIcon(ns["icon"]("close"));close_button.setIconSize(QSize(21,21))
        close_button.setToolTip(_says(root,"Close","بستن"));close_button.clicked.connect(root.reject)
    close_button.setFixedSize(39,39);close_button.setStyleSheet(CONTROL_QSS+"QPushButton,QToolButton{padding:3px;}")
    close_button.setAccessibleName(_says(root,"Close","بستن"));row.addWidget(close_button)
    return head

def _container_layout(root):
    """Anchor old manually positioned panel widgets to the dialog's layout."""
    lay=root.layout()
    if lay is None:
        direct=root.findChildren(QWidget,options=Qt.FindChildOption.FindDirectChildrenOnly)
        panels=[w for w in direct if isinstance(w.layout(),QVBoxLayout)]
        if len(panels)!=1:return None,None
        panel=panels[0]
        outer=QVBoxLayout(root);outer.setContentsMargins(0,0,0,0);outer.setSpacing(0)
        outer.addWidget(panel)
        return panel,panel.layout()
    if lay.count()==1:
        w=lay.itemAt(0).widget()
        if w is not None and isinstance(w.layout(),QVBoxLayout):
            return w,w.layout()
    if isinstance(lay,QVBoxLayout):return root,lay
    return None,None

def _legacy_header(lay,ns):
    """Identify a real title+close header, not a row containing content."""
    if not lay.count():return None,None,None
    it=lay.itemAt(0);w=it.widget()
    l=it.layout() or (w.layout() if w is not None else None)
    if not isinstance(l,QHBoxLayout):return None,None,None
    labels=[];buttons=[]
    for i in range(l.count()):
        child=l.itemAt(i).widget()
        if isinstance(child,QLabel):labels.append(child)
        if isinstance(child,(QPushButton,QToolButton)):buttons.append(child)
    if not labels:return None,None,None
    close=None
    for b in buttons:
        k,_=ns["icon_for_text"](b.text(),b.toolTip())
        if k=="close" and b.maximumWidth()<=55:close=b;break
    if close is None:return None,None,None
    return l,labels[0],close

def _new_header(ns,root,lay,profile):
    original,title,close=_legacy_header(lay,ns)
    if original is not None:
        # Keep existing header layout and its extra actions (e.g. Clear All).
        # Keep the original label text: some titles include the selected channel.
        title.setAccessibleName(_says(root,profile.title,profile.fa))
        title.setText(_trim_chrome(ns,title.text()))
        title.setStyleSheet("QLabel{font-size:21px;font-weight:700;color:#f4f6ff;background:transparent;border:none;}")
        ico=QLabel();ico.setPixmap(ns["icon"](profile.icon,"#c1d9ff",64).pixmap(30,30))
        ico.setFixedSize(36,36);original.insertWidget(0,ico)
        original.setSpacing(10);original.setContentsMargins(4,4,4,4)
        close.setFixedSize(38,38);close.setStyleSheet(CONTROL_QSS+"QPushButton,QToolButton{padding:3px;}")
        description=_plain_label(_says(root,profile.desc,profile.fa_desc),13,"#b4c5ea",400)
        lay.insertWidget(1,description);description.show()
    else:
        header=_title_header(ns,root,profile)
        lay.insertWidget(0,header);header.show()
    root.setWindowIcon(ns["brand_icon"]())

def _move_item(item,dst,stretch=0):
    """Transfer a layout item without replacing its widget or connected signals."""
    alignment=item.alignment()
    w=item.widget();nested=item.layout()
    if w is not None:
        hidden=w.isHidden()
        dst.addWidget(w,stretch,alignment)
        w.setVisible(not hidden)
    elif nested is not None:
        nested.setParent(None)
        dst.addLayout(nested,stretch)
        if alignment:dst.setAlignment(nested,alignment)
    elif item.spacerItem() is not None:
        dst.addItem(item)
        if stretch:dst.setStretch(dst.count()-1,stretch)

def _rehost_shell(ns,root,lay,profile):
    """Rebuild the outer composition: a stable header, scrolling body, footer."""
    if not isinstance(lay,QVBoxLayout) or lay.count()<2:return
    items=[]
    while lay.count():
        stretch=lay.stretch(0)
        items.append((lay.takeAt(0),stretch))
    first=items.pop(0)[0]
    first_widget=first.widget()
    if isinstance(first_widget,QFrame) and first_widget.objectName()=="tvDialogHeader":
        header=first_widget;hv=header.layout()
    else:
        header=_frame("tvDialogHeader")
        hv=QVBoxLayout(header);hv.setContentsMargins(12,9,12,10);hv.setSpacing(5)
        _move_item(first,hv)
    if items:
        w=items[0][0].widget()
        if isinstance(w,QLabel) and w.text() in (profile.desc,profile.fa_desc):
            _move_item(items.pop(0)[0],hv)
    lay.addWidget(header);header.show()
    footer=[]
    if items:
        widget=items[-1][0].widget()
        last=items[-1][0].layout()
        if isinstance(widget,(QPushButton,QToolButton)):
            while items and isinstance(items[-1][0].widget(),(QPushButton,QToolButton)):
                footer.insert(0,items.pop())
        elif isinstance(last,QHBoxLayout):
            buttons=[last.itemAt(i).widget() for i in range(last.count()) if last.itemAt(i).widget()]
            if buttons and all(isinstance(w,(QPushButton,QToolButton)) for w in buttons):
                footer=[items.pop()]
    scroll=QScrollArea();scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body=QWidget();body.setObjectName("tvDialogBody")
    bl=QVBoxLayout(body);bl.setContentsMargins(2,2,9,3);bl.setSpacing(12)
    for it,stretch in items:_move_item(it,bl,stretch)
    if not any(stretch for _,stretch in items):bl.addStretch(1)
    scroll.setWidget(body);lay.addWidget(scroll,1)
    body.show();scroll.show()
    if footer:
        frame=_frame("tvActionBar");fl=QHBoxLayout(frame);fl.setContentsMargins(11,7,11,7)
        for item,stretch in footer:_move_item(item,fl,stretch)
        lay.addWidget(frame);frame.show()
    # These are newly created containers, not user-hidden controls. Showing
    # them explicitly avoids a queued layout/show race when dialogs are opened
    # in succession (the body could otherwise stay completely invisible).
    lay.invalidate();lay.activate()
    root._tv_v3_scroll=scroll
    root._tv_v3_header=header

def _adaptive_size(root,profile):
    screen=root.screen() or QApplication.primaryScreen()
    if screen is None:return
    area=screen.availableGeometry()
    maxw=max(300,area.width()-24);maxh=max(240,area.height()-36)
    # Respect small monitors, even where an old dialog had a fixed-size panel.
    targetw=min(maxw,max(root.width(),profile.width));targeth=min(maxh,max(root.height(),profile.height))
    minimumw=min(targetw, max(360,min(profile.width,620)))
    minimumh=min(targeth, max(240,min(profile.height,430)))
    root.setMinimumSize(0,0);root.setMaximumSize(maxw,maxh)
    root.setMinimumSize(minimumw,minimumh);root.resize(targetw,targeth)

def _rehost_list(ns,root,control,profile):
    found=_find_layout(root,control)
    if not found:return
    lay,index=found
    if not isinstance(lay,QHBoxLayout):return
    # Master/detail rail retains the original QListWidget instance and signals.
    rail=_frame("tvListRail");vl=QVBoxLayout(rail);vl.setContentsMargins(11,12,11,11);vl.setSpacing(8)
    vl.addWidget(_plain_label(_says(root,"Saved items","موارد ذخیره‌شده"),15,"#e1eaff",650))
    lay.removeWidget(control);control.setParent(rail)
    control.setMinimumWidth(140);control.setMaximumWidth(16777215)
    rail.setMinimumWidth(175);rail.setMaximumWidth(275)
    vl.addWidget(control,1);control.show()
    empty=_plain_label(_says(root,"No saved items yet","هنوز موردی ذخیره نشده است"),13,"#a4b7df",400)
    empty.setAlignment(Qt.AlignmentFlag.AlignCenter);vl.addWidget(empty)
    # The model can emit rowsRemoved/modelReset while its view is being
    # destroyed. Do not retain or dereference deleted C++ widget wrappers.
    control_ref=weakref.ref(control);empty_ref=weakref.ref(empty)
    def state(*_):
        view=_alive(control_ref);label=_alive(empty_ref)
        if view is not None and label is not None:
            label.setVisible(view.count()==0)
    model=control.model();model.rowsInserted.connect(state);model.rowsRemoved.connect(state);model.modelReset.connect(state);state()
    lay.insertWidget(index,rail,0)
    lay.setStretch(index,0)
    for i in range(lay.count()):
        if i!=index:lay.setStretch(i,1)
    lay.setSpacing(16)

def _master_detail(ns,root,profile):
    control=getattr(root,"al",None)
    if control is None:control=getattr(root,"lst",None)
    if isinstance(control,QListWidget):_rehost_list(ns,root,control,profile)
    fields={
      "AccountManagerDialog":[("inp_name","Account name","نام حساب"),("inp_url","Server / playlist address","نشانی سرور / فهرست"),("inp_user","Username","نام کاربری"),("inp_pass","Password","رمز عبور")],
      "PasswordManagerDialog":[("inp_site","Website","وب‌سایت"),("inp_user","Username or email","نام کاربری یا ایمیل"),("inp_pass","Password","رمز عبور")],
    }
    for attr,en,fa in fields.get(type(root).__name__,[]):_form_caption(ns,root,attr,en,fa)

def _polish_list(ns,w,key):
    if not isinstance(w,QListWidget):return
    if not w.property("tvListV3"):
        w.setProperty("tvListV3",True)
        # Do not replace custom catalog, folder-art or content-specific delegates.
        delegate=w.itemDelegate()
        if type(delegate) is QStyledItemDelegate:
            w.setItemDelegate(VectorListDelegate(ns,key,w));w.setIconSize(QSize(24,24))
        w.setStyleSheet(LIST_QSS);w.setAlternatingRowColors(True)
        w.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        w.setTextElideMode(Qt.TextElideMode.ElideRight)

def _walk_layout(lay,root):
    if lay is None:return
    if isinstance(lay,(QVBoxLayout,QHBoxLayout,QGridLayout,QFormLayout)):
        # Keep tightly packed nested rows compact, increase spacing for forms.
        if lay.spacing()<7:lay.setSpacing(8)
    for i in range(lay.count()):
        it=lay.itemAt(i);w=it.widget()
        if it.layout() is not None:_walk_layout(it.layout(),root)
        elif w is not None and not _parent_excluded(w,root) and not isinstance(w,(QAbstractItemView,QAbstractSpinBox,QComboBox,QLineEdit,QTextEdit,QPlainTextEdit)):
            _walk_layout(w.layout(),root)

class CheckControlPainter(QObject):
    """Keep the real checkbox, but bypass obsolete ancestor indicator QSS.

    Qt's stylesheet engine draws a custom indicator before QProxyStyle gets
    control. Older parent sheets used ``image:none`` and hid the selected
    mark. Paint the native label and our vector indicator independently;
    state, hit testing, exclusivity, accessibility and signals remain native.
    """
    def eventFilter(self,w,event):
        if event.type()!=QEvent.Type.Paint:return False
        app=QApplication.instance()
        style=getattr(app,"_tv_style_v3",None)
        if style is None:return False
        option=QStyleOptionButton();w.initStyleOption(option)
        radio=isinstance(w,QRadioButton)
        contents=QStyle.SubElement.SE_RadioButtonContents if radio else QStyle.SubElement.SE_CheckBoxContents
        indicator=QStyle.SubElement.SE_RadioButtonIndicator if radio else QStyle.SubElement.SE_CheckBoxIndicator
        label=QStyle.ControlElement.CE_RadioButtonLabel if radio else QStyle.ControlElement.CE_CheckBoxLabel
        primitive=QStyle.PrimitiveElement.PE_IndicatorRadioButton if radio else QStyle.PrimitiveElement.PE_IndicatorCheckBox
        painter=QStylePainter(w)
        background=QStyleOption();background.initFrom(w)
        painter.drawPrimitive(QStyle.PrimitiveElement.PE_Widget,background)
        text_option=QStyleOptionButton(option)
        text_option.rect=w.style().subElementRect(contents,option,w)
        painter.drawControl(label,text_option)
        indicator_option=QStyleOptionButton(option)
        indicator_option.rect=w.style().subElementRect(indicator,option,w)
        style.drawPrimitive(primitive,indicator_option,painter,w)
        if w.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#b1caff"),1,Qt.PenStyle.DashLine))
            painter.drawRoundedRect(QRectF(w.rect()).adjusted(1,1,-1,-1),5,5)
        painter.end()
        return True

def _polish_check(w):
    w.setStyleSheet(CHECK_QSS)
    if not getattr(w,"_tv_check_painter",None):
        w._tv_check_painter=CheckControlPainter(w)
        w.installEventFilter(w._tv_check_painter)

def _backup_rows(root):
    for check in getattr(root,"_checkboxes",{}).values():
        _polish_check(check)
        check.setStyleSheet(CHECK_QSS+"QCheckBox{font-size:13px;padding:5px 0;}")
        container=check.parentWidget()
        if container is not None:
            container.setObjectName("tvBackupFiles")
            container.setStyleSheet("QWidget#tvBackupFiles{background:#16233c;border:1px solid #344d73;border-radius:12px;}")

def _surface_controls(ns,root,profile):
    for w in root.findChildren(QWidget):
        if _parent_excluded(w,root):continue
        if isinstance(w,(QPushButton,QToolButton)):
            _polish_button(ns,w,compact=False)
        elif isinstance(w,FIELD_TYPES):_field_style(w)
        elif isinstance(w,(QCheckBox,QRadioButton)):
            _polish_check(w)
            key,display=ns["icon_for_text"](w.text())
            if key and display and display!=w.text():
                w.setText(display);w.setIcon(ns["icon"](key));w.setIconSize(QSize(18,18))
        elif isinstance(w,QListWidget):_polish_list(ns,w,profile.icon)
        elif isinstance(w,(QTableWidget,QTreeWidget)):w.setStyleSheet(LIST_QSS)
        elif isinstance(w,(QSlider,QProgressBar)):
            # Exclude custom progress/seek widgets, only use native control skin.
            if type(w) in (QSlider,QProgressBar):w.setStyleSheet(SLIDER_QSS)
        elif isinstance(w,QGroupBox):w.setStyleSheet(SURFACE_QSS)
        elif type(w) is QLabel:
            # Remove the old broad QWidget selector's rectangular border from labels.
            s=w.styleSheet()
            if "border:" not in s and "background:" not in s:
                if not w.text().startswith("<"):w.setStyleSheet(s+";background:transparent;border:none;")
            if not getattr(w,"_tv_symbol_painter",None):
                w._tv_symbol_painter=SymbolLabelPainter(ns,w);w.installEventFilter(w._tv_symbol_painter)
    _walk_layout(root.layout(),root)

def _rebuild_form_rows(ns,root,profile):
    # Explicit captions in dialogs where fields originally relied on placeholders.
    fields={
      "ChannelEditDialog":[("inp_name","Display name","نام نمایشی"),("inp_url","Stream URL","نشانی پخش"),("inp_logo","Logo URL (optional)","نشانی لوگو (اختیاری)")],
      "SiteEditDialog":[("inp_label","Website name","نام وب‌سایت"),("inp_url","Website address","نشانی وب‌سایت")],
      "ScheduleDialog":[("inp_name","Programme or channel","برنامه یا شبکه"),("inp_url","Stream URL","نشانی پخش"),("inp_dt","Start time","زمان شروع"),("spin_dur","Duration (minutes)","مدت (دقیقه)")],
      "MultiM3UMergeDialog":[("inp_name","Playlist name","نام فهرست پخش"),("inp_url","URL or local M3U file","نشانی یا فایل M3U")],
      "ParentalPinDialog":[("inp_pin","PIN","رمز والدین")],
    }
    for attr,en,fa in fields.get(type(root).__name__,[]):_form_caption(ns,root,attr,en,fa)
    # Preserve all original actions and group boxes, but make the bottom action
    # row a distinct surface when it contains only actions and spacers.
    _,lay=_container_layout(root)
    if lay is None or lay.count()<2:return
    it=lay.itemAt(lay.count()-1);actions=it.layout()
    if not isinstance(actions,QHBoxLayout):return
    controls=[actions.itemAt(i).widget() for i in range(actions.count()) if actions.itemAt(i).widget()]
    if len(controls)<2 or not all(isinstance(w,(QPushButton,QToolButton)) for w in controls):return
    # Add a separating surface above actions without rebuilding the layout,
    # retaining the original button objects and signal connections.
    sep=QFrame();sep.setFrameShape(QFrame.Shape.HLine)
    sep.setStyleSheet("QFrame{background:#344a73;border:none;max-height:1px;}")
    lay.insertWidget(lay.count()-1,sep)
    actions.setContentsMargins(2,7,2,2);actions.setSpacing(10)

def _settings_sections(ns,root):
    stack=getattr(root,"stack",None)
    if stack is None:return
    for i in range(stack.count()):
        page=stack.widget(i)
        if page is None:continue
        # Replace the obsolete light-page cascade, including its checkbox
        # indicators, rather than layering incompatible selectors over it.
        page.setStyleSheet(SURFACE_QSS+FIELD_QSS+CONTROL_QSS+CHECK_QSS+LIST_QSS+SLIDER_QSS)
        if isinstance(page,QScrollArea):
            page.setWidgetResizable(True)
            inner=page.widget()
            if inner is not None and inner.layout() is not None:
                inner.layout().setContentsMargins(12,9,13,12);inner.layout().setSpacing(13)
        for group in page.findChildren(QGroupBox):
            group.setStyleSheet(SURFACE_QSS)
            if group.layout():group.layout().setSpacing(10)
    _settings_general_geometry(ns,root)

def _settings_general_geometry(ns,root):
    """Let Qt measure the actual symbols on the compact playback settings page."""
    page=root.stack.widget(0)
    inner=page.widget() if isinstance(page,QScrollArea) else page
    layout=inner.layout() if inner is not None else None
    if layout is None:return
    for label in inner.findChildren(QLabel):
        key,display=ns["icon_for_text"](label.text())
        index=layout.indexOf(label)
        if key!="warning" or not label.wordWrap() or index<0:continue
        # A painted icon consumes more room than the original emoji's advance.
        # Keep the original label, but give its text a real layout cell so
        # QLabel's height-for-width calculation matches what is displayed.
        layout.removeWidget(label)
        row=QWidget(inner);line=QHBoxLayout(row)
        line.setContentsMargins(0,0,0,0);line.setSpacing(7)
        label.ensurePolished()
        size=max(16,label.fontMetrics().height())
        symbol=QLabel(row);symbol.setPixmap(ns["icon"]("warning","#ffcd83",64).pixmap(size,size))
        symbol.setFixedSize(size,size)
        line.addWidget(symbol,0,Qt.AlignmentFlag.AlignTop)
        label.setText(display);label.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignTop)
        line.addWidget(label,1);layout.insertWidget(index,row)
        row.show();symbol.show();label.show()
    renderer=getattr(root,"_vo_combo",None)
    for index in range(layout.count()):
        row=layout.itemAt(index).layout()
        if not isinstance(row,QHBoxLayout) or row.indexOf(renderer)<0:continue
        caption=next((row.itemAt(j).widget() for j in range(row.count())
                      if isinstance(row.itemAt(j).widget(),QLabel)),None)
        if caption is None:break
        # Wider Linux fallback fonts make the original caption + dropdown
        # exceed the 800px dialog. Native form wrapping uses the current font
        # and available width, and returns to one row when the window grows.
        layout.takeAt(index)
        while row.count():row.takeAt(0)
        row.setParent(None);row.deleteLater()
        form=QFormLayout()
        form.setContentsMargins(0,0,0,0)
        form.setHorizontalSpacing(13);form.setVerticalSpacing(7)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
        form.addRow(caption,renderer);layout.insertLayout(index,form)
        break
    status=getattr(root,"_lbl_ff",None)
    if status is not None:
        status.ensurePolished()
        metrics=status.fontMetrics();key,display=ns["icon_for_text"](status.text())
        # The existing ready callback changes the same label's state. Reserve
        # its vector symbol without replacing that label or its dynamic text.
        if key:
            symbol=min(28,max(13,metrics.height()))
            status.setMinimumWidth(metrics.horizontalAdvance(display)+symbol+9)
    button=getattr(root,"_btn_ff",None)
    if button is not None:
        key,display=ns["icon_for_text"](button.text())
        if key:
            button.setIcon(ns["icon"](key));button.setIconSize(QSize(20,20))
            # This caption contains a literal ampersand, not a mnemonic.
            button.setText(display.replace("&","&&"))

class WindowHeaderControls(QObject):
    """Use the system move operation and an accessible grip on frameless windows."""

    def __init__(self, root, header=None):
        super().__init__(root)
        self.root = root
        self.header = header
        self.grip = QSizeGrip(root)
        self.grip.setAccessibleName(_says(root, "Resize window", "تغییر اندازه پنجره"))
        self.grip.setFixedSize(16, 16)
        self.grip.setToolTip(self.grip.accessibleName())
        # QWidget children propagate unused mouse events. Interactive header
        # controls keep their own click/focus handling.
        root.installEventFilter(self)
        if header is not None:
            header.installEventFilter(self)
        self.position_grip()

    def position_grip(self):
        root = self.root
        rtl = root.layoutDirection() == Qt.LayoutDirection.RightToLeft
        self.grip.move(1 if rtl else root.width() - self.grip.width() - 1,
                       root.height() - self.grip.height() - 1)
        self.grip.setVisible(not (root.isMaximized() or root.isFullScreen()))
        self.grip.raise_()

    def eventFilter(self, obj, event):
        kind = event.type()
        if obj is self.root and kind in (QEvent.Type.Resize, QEvent.Type.WindowStateChange,
                                        QEvent.Type.LayoutDirectionChange):
            self.position_grip()
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            if event.button() != Qt.MouseButton.LeftButton:
                return False
            if self.header is not None:
                if obj is not self.header:
                    return False
            elif event.position().y() > 65:
                return False
            if kind == QEvent.Type.MouseButtonDblClick:
                self.root.showNormal() if self.root.isMaximized() else self.root.showMaximized()
                return True
            handle = self.root.windowHandle()
            if handle:
                return handle.startSystemMove()
        return False


def _existing_dialog_layout(ns,root):
    if type(root).__name__=="GuideDialog":
        root._tv_header_controls = WindowHeaderControls(root)
    if type(root).__name__=="ProxySettingsDialog":
        panel=root.findChild(QWidget,"proxy_bg")
        if panel is not None:
            panel.setStyleSheet("QWidget#proxy_bg{background:transparent;border:none;}")
            lay=panel.layout()
            if lay:
                lay.setContentsMargins(16,16,16,16);lay.setSpacing(12)
                header=lay.itemAt(0).widget() if lay.count() else None
                if header is not None:
                    header.setMinimumHeight(60)
                    header.setStyleSheet("QWidget{background:#202d4d;border:1px solid #495e88;border-radius:13px;}QLabel{background:transparent;border:none;color:#f1f5ff;}")
    if type(root).__name__=="SubtitleSettingsDialog":
        background=getattr(root,"_bg",None)
        if background is not None:background.setStyleSheet("background:transparent;border:none;")

def redesign_dialog(ns,root,profile):
    if root.property("tvV3Ready"):return
    root.setProperty("tvV3Ready",True);root.setProperty("tvSurfaceV3",True)
    # Translucent custom QDialog subclasses do not automatically paint their
    # QSS background. Explicit styled painting gives the body an opaque base
    # while retaining the rounded transparent corners.
    root.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
    root._tv_v3_backdrop=SurfaceBackdrop(root)
    root.setWindowIcon(ns["brand_icon"]())
    panel,lay=_container_layout(root)
    # Preserve the already-rebuilt settings, guide and special scroll shells.
    if profile.mode!="existing" and lay is not None:
        if panel is not root:
            panel.setObjectName("tvDialogBody")
            panel.setStyleSheet("QWidget#tvDialogBody{background:transparent;border:none;}")
        lay.setContentsMargins(21,20,21,19);lay.setSpacing(12)
        _new_header(ns,root,lay,profile)
        if profile.mode=="master":_master_detail(ns,root,profile)
        _rebuild_form_rows(ns,root,profile)
        _rehost_shell(ns,root,lay,profile)
        _adaptive_size(root,profile)
    elif profile.mode=="existing":
        if type(root).__name__=="FullSettingsWindow":_settings_sections(ns,root)
        _existing_dialog_layout(ns,root)
        # These existing custom shells have resize handlers and native content.
        # Do not replace or reparent their layout.
        if type(root).__name__ in ("ProxySettingsDialog","SubtitleSettingsDialog","AppFileDialog"):
            _adaptive_size(root,profile)
    root.setStyleSheet(SURFACE_QSS+FIELD_QSS+CONTROL_QSS+CHECK_QSS+LIST_QSS+SLIDER_QSS)
    _surface_controls(ns,root,profile)
    if type(root).__name__=="CloudBackupDialog":_backup_rows(root)
    root._tv_v3_backdrop.lower()
    if panel is not None and panel is not root:panel.raise_();panel.show()
    root.update()

def _style_special(ns,root):
    name=type(root).__name__
    if root.property("tvSpecialV3"):return
    root.setProperty("tvSpecialV3",True)
    if name=="BrowserTab":
        bar=getattr(root,"_nav_bar",None);lay=getattr(root,"_nl",None)
        if bar is not None and lay is not None:
            bar.setStyleSheet("QWidget{background:#182641;border:none;border-radius:9px;}")
            bar.setMinimumHeight(48);lay.setContentsMargins(8,5,8,5);lay.setSpacing(7)
            for i in range(lay.count()):
                w=lay.itemAt(i).widget()
                if isinstance(w,(QPushButton,QToolButton)):
                    if w.maximumWidth()<=40:
                        w.setFixedSize(36,36);w.setStyleSheet(CONTROL_QSS+"QPushButton,QToolButton{padding:3px;}")
                    _polish_button(ns,w,compact=True)
            edit=getattr(root,"url_bar",None)
            if edit is not None:_field_style(edit)
    elif name=="PiPSingleWindow":
        header=getattr(root,"_hdr",None)
        if header is not None:
            header.setStyleSheet("QWidget{background:#192741;border:none;}QLabel{color:#eaf1ff;background:transparent;}")
            if header.layout():header.layout().setContentsMargins(10,4,8,4);header.layout().setSpacing(6)
        root.setWindowIcon(ns["brand_icon"]())
    elif name in ("MiniPlayerWindow","CloudBackupPanel","SBlockPopup","_PiPChannelPicker"):
        root.setWindowIcon(ns["brand_icon"]())
        if root.layout() and name not in ("MiniPlayerWindow",):root.layout().setSpacing(9)
        if name=="CloudBackupPanel":
            root.setStyleSheet(SURFACE_QSS+CONTROL_QSS+CHECK_QSS)
            _backup_rows(root)
    # Full/mini playback bars and live-video overlays already have custom
    # geometry. Style their chrome without changing native video bounds.
    for w in root.findChildren(QWidget):
        if _parent_excluded(w,root):continue
        if isinstance(w,(QPushButton,QToolButton)):_polish_button(ns,w,compact=True)
        elif isinstance(w,QLineEdit):_field_style(w)

def install(ns):
    """Integrate after the existing TV Glass module has defined its UI classes."""
    ns["ICONS"].update(EXTRA_ICONS)
    ns["icon"].cache_clear()
    base=ns["LegacySkin"]
    setup=ns["setup_application"]
    old_button=ns["TVPushButton"].paintEvent
    old_tool=ns["TVToolButton"].paintEvent

    def button_paint(w,event):
        if not w.property("tvUseSemanticIcon") or not w.icon().isNull():
            return old_button(w,event)
        k,display=_semantic_icon(ns,w.text(),w.toolTip())
        if not k:return old_button(w,event)
        opt=QStyleOptionButton();w.initStyleOption(opt);opt.text=display
        size=max(9,min(22,w.width()-7,w.height()-6))
        opt.icon=ns["icon"](k,"#e4edff",max(32,size*2));opt.iconSize=QSize(size,size)
        p=QStylePainter(w);p.drawControl(QStyle.ControlElement.CE_PushButton,opt);p.end()

    def tool_paint(w,event):
        if not w.property("tvUseSemanticIcon") or not w.icon().isNull():
            return old_tool(w,event)
        k,display=_semantic_icon(ns,w.text(),w.toolTip())
        if not k:return old_tool(w,event)
        opt=QStyleOptionToolButton();w.initStyleOption(opt);opt.text=display
        size=max(9,min(22,w.width()-7,w.height()-6))
        opt.icon=ns["icon"](k,"#e4edff",max(32,size*2));opt.iconSize=QSize(size,size)
        if not display:opt.toolButtonStyle=Qt.ToolButtonStyle.ToolButtonIconOnly
        p=QStylePainter(w);p.drawComplexControl(QStyle.ComplexControl.CC_ToolButton,opt);p.end()
    ns["TVPushButton"].paintEvent=button_paint
    ns["TVToolButton"].paintEvent=tool_paint

    class TVStyle(QProxyStyle):
        def __init__(self):
            super().__init__(QStyleFactory.create("Fusion"))
        def standardIcon(self,standardIcon,option=None,widget=None):
            name = standardIcon.name
            if name == "SP_CustomBase":
                return QIcon()
            key = NATIVE_ICONS.get(name, "file")
            direction = option.direction if option is not None else QApplication.layoutDirection()
            if direction == Qt.LayoutDirection.RightToLeft:
                if name in ("SP_ArrowBack", "SP_FileDialogBack"):
                    key = "right"
                elif name == "SP_ArrowForward":
                    key = "left"
            tint = {"warning":"#ffbf80", "error":"#ff8ba6"}.get(key, "#c4d6ff")
            return ns["icon"](key, tint)
        def standardPixmap(self,standardPixmap,option=None,widget=None):
            return self.standardIcon(standardPixmap, option, widget).pixmap(24, 24)

        def styleHint(self, hint, option=None, widget=None, returnData=None):
            if hint == QStyle.StyleHint.SH_ComboBox_Popup:
                return 0
            return super().styleHint(hint, option, widget, returnData)

        def drawControl(self, element, option, painter, widget=None):
            if element == QStyle.ControlElement.CE_ShapedFrame and isinstance(widget, QFrame):
                if widget.frameShape() == QFrame.Shape.NoFrame:
                    return
                tv_controls.paint_primitive(QStyle.PrimitiveElement.PE_Frame, option, painter, widget, ns["icon"])
                return
            super().drawControl(element, option, painter, widget)

        def drawPrimitive(self,element,opt,painter,widget=None):
            if tv_controls.paint_primitive(element, opt, painter, widget, ns["icon"]):
                return
            names=("PE_IndicatorCheckBox","PE_IndicatorRadioButton","PE_IndicatorItemViewItemCheck")
            if getattr(element,"name","") in names:
                painter.save();painter.setRenderHint(QPainter.RenderHint.Antialiasing,True)
                r=QRectF(opt.rect).adjusted(1.5,1.5,-1.5,-1.5)
                checked=bool(opt.state & QStyle.StateFlag.State_On)
                mixed=bool(opt.state & QStyle.StateFlag.State_NoChange)
                enabled=bool(opt.state & QStyle.StateFlag.State_Enabled)
                radio=getattr(element,"name","")=="PE_IndicatorRadioButton"
                painter.setPen(QPen(QColor("#9eb8ff" if enabled else "#57627d"),1.4))
                painter.setBrush(QColor("#536fc0" if (checked or mixed) and enabled else "#1d2c49"))
                if radio:painter.drawEllipse(r)
                else:painter.drawRoundedRect(r,4,4)
                if checked or mixed:
                    if radio:
                        painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(QColor("#eaf1ff"));painter.drawEllipse(r.adjusted(4,4,-4,-4))
                    else:
                        painter.setPen(QPen(QColor("#fff"),1.8,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
                        if mixed:painter.drawLine(QPointF(r.left()+3,r.center().y()),QPointF(r.right()-3,r.center().y()))
                        else:
                            painter.drawLine(QPointF(r.left()+3,r.center().y()),QPointF(r.center().x()-1,r.bottom()-4))
                            painter.drawLine(QPointF(r.center().x()-1,r.bottom()-4),QPointF(r.right()-3,r.top()+4))
                painter.restore();return
            return super().drawPrimitive(element,opt,painter,widget)

    class SurfaceSkin(base):
        def __init__(self,parent=None):
            super().__init__(parent)
            self._scheduled=set()
        def _schedule(self,w,action):
            if id(w) in self._scheduled:return
            key=id(w);self._scheduled.add(key);ref=weakref.ref(w)
            def run():
                self._scheduled.discard(key)
                obj=_alive(ref)
                if obj is None or not obj.isVisible():return
                try:action(obj)
                except Exception:
                    obj.setProperty("tvV3Failed",True)
                    logging.getLogger(__name__).exception("TV surface redesign failed for %s",type(obj).__name__)
            QTimer.singleShot(0,run)
        def eventFilter(self,obj,event):
            if event.type()!=QEvent.Type.Show or not isinstance(obj,QWidget):
                return False
            if isinstance(obj,(QPushButton,QToolButton)):
                current=obj.icon()
                if not current.isNull() and not ns["is_theme_icon"](current):
                    k,display=_semantic_icon(ns,obj.text(),obj.toolTip() or obj.accessibleName())
                    obj.setIcon(ns["icon"](k or "action"))
            if obj.property("tvSurfaceManaged"):
                return False
            result=super().eventFilter(obj,event)
            name=type(obj).__name__
            if name in PROFILES and not obj.property("tvV3Ready"):
                self._schedule(obj,lambda w:redesign_dialog(ns,w,PROFILES[type(w).__name__]))
            elif name in CHROME_TYPES and not obj.property("tvSpecialV3"):
                self._schedule(obj,lambda w:_style_special(ns,w))
            elif isinstance(obj,(QMessageBox,QInputDialog,QFileDialog,QDialogButtonBox)):
                obj.setStyleSheet(SURFACE_QSS+FIELD_QSS+CONTROL_QSS+LIST_QSS)
                if isinstance(obj,QDialog):obj.setWindowIcon(ns["brand_icon"]())
            elif isinstance(obj,QMenu):
                if obj.styleSheet()!=MENU_QSS:
                    obj.setStyleSheet(MENU_QSS)
                for a in obj.actions():
                    if a.isSeparator():continue
                    k,display=_semantic_icon(ns,a.text(),a.toolTip())
                    if k:
                        a.setIcon(ns["icon"](k))
                        if display and display!=a.text():a.setText(display)
                    elif not a.icon().isNull() and not ns["is_theme_icon"](a.icon()):
                        a.setIcon(ns["icon"]("action"))
            return result
    def setup_application(app):
        if not getattr(app,"_tv_style_v3",None):
            tv_controls.register_assets()
            app._tv_style_v3=TVStyle()
            app.setStyle(app._tv_style_v3)
            app.setStyleSheet(app.styleSheet() + tv_controls.BASE_CHROME + tv_controls.FIELD_ART
                              + tv_controls.CHOICE_ART + tv_controls.VIEW_ART + MENU_QSS + SLIDER_QSS)
        setup(app)
        app.setWindowIcon(ns["brand_icon"]())
    ns["LegacySkin"]=SurfaceSkin
    ns["setup_application"]=setup_application
    ns["TVStyle"]=TVStyle
    ns["SURFACE_PROFILES"]=PROFILES
