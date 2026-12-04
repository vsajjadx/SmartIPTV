"""Original controls for the TV shell, including Qt-created popup children."""
from pathlib import Path

from PyQt6.QtCore import QDir, Qt, QRectF, QPointF
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QAbstractButton, QFrame, QStyle, QStyleOptionHeader


def register_assets():
    """PyInstaller stages this directory beside the packaged Python modules."""
    asset_dir = str(Path(__file__).resolve().with_name("tv_assets"))
    QDir.setSearchPaths("tvdesign", [asset_dir])


# Give QSS-owned subcontrols real artwork. Once a stylesheet defines a
# subcontrol, QProxyStyle no longer receives the corresponding paint call.
FIELD_ART = """
QComboBox::drop-down, QDateTimeEdit::drop-down {
    width:27px; border:none; background:transparent;
}
QComboBox::down-arrow, QDateTimeEdit::down-arrow {
    image:url(tvdesign:down.svg); width:15px; height:15px;
}
QComboBox::down-arrow:disabled, QDateTimeEdit::down-arrow:disabled {
    image:url(tvdesign:down-disabled.svg);
}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
    width:19px; border:0; background:#273955;
}
QAbstractSpinBox::up-button { border-top-right-radius:7px; }
QAbstractSpinBox::down-button { border-bottom-right-radius:7px; }
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover { background:#38527c; }
QAbstractSpinBox::up-arrow { image:url(tvdesign:up.svg); width:12px; height:12px; }
QAbstractSpinBox::down-arrow { image:url(tvdesign:down.svg); width:12px; height:12px; }
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {
    image:url(tvdesign:up-disabled.svg);
}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {
    image:url(tvdesign:down-disabled.svg);
}
QComboBox QLineEdit, QAbstractSpinBox QLineEdit {
    background:transparent; border:0; padding:0;
}
"""

CHOICE_ART = """
QCheckBox::indicator, QRadioButton::indicator, QAbstractItemView::indicator {
    width:17px; height:17px; border:1px solid #7288a9; border-radius:5px; background:#16243b;
}
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked {
    background:#4469ae; border-color:#b8d6ff; image:url(tvdesign:check.svg);
}
QCheckBox::indicator:indeterminate, QAbstractItemView::indicator:indeterminate {
    background:#4469ae; border-color:#b8d6ff; image:url(tvdesign:mixed.svg);
}
QRadioButton::indicator {border-radius:9px;}
QRadioButton::indicator:checked {
    background:#4469ae; border-color:#b8d6ff; image:url(tvdesign:dot.svg);
}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled, QAbstractItemView::indicator:disabled {
    border-color:#52607b; background:#28354b;
}
"""

MENU_ART = """
QToolButton::menu-indicator, QPushButton::menu-indicator {image:url(tvdesign:down.svg);width:12px;height:12px;}
QMenu::right-arrow { image:url(tvdesign:right.svg); width:14px; height:14px; }
QMenu::left-arrow { image:url(tvdesign:left.svg); width:14px; height:14px; }
QMenu::indicator { width:15px; height:15px; }
QMenu::indicator:non-exclusive:checked { image:url(tvdesign:check.svg); }
QMenu::indicator:exclusive:checked { image:url(tvdesign:dot.svg); }
QMenu::scroller { height:18px; background:#1d2c47; }
QMenuBar {background:#131f34; color:#e3edff; border:0; padding:2px;}
QMenuBar::item {background:transparent; padding:6px 10px;}
QMenuBar::item:selected {background:#324a78; border-radius:5px;}
"""

VIEW_ART = """
QHeaderView::section { background:#20324e; color:#e1ecff; border:0; border-bottom:1px solid #456183; padding:6px 9px; }
QHeaderView::up-arrow { image:url(tvdesign:up.svg); width:13px; height:13px; }
QHeaderView::down-arrow { image:url(tvdesign:down.svg); width:13px; height:13px; }
QTableCornerButton::section { background:#20324e; border:0; }
QAbstractScrollArea::corner { background:transparent; border:0; }
QTreeView::branch { background:transparent; border:0; }
QTreeView::branch:has-children:closed { image:url(tvdesign:right.svg); }
QTreeView[layoutDirection="RightToLeft"]::branch:has-children:closed { image:url(tvdesign:left.svg); }
QTreeView::branch:has-children:open { image:url(tvdesign:down.svg); }
QTabBar::close-button { image:url(tvdesign:close.svg); width:14px; height:14px; }
QSizeGrip { image:url(tvdesign:grip.svg); width:14px; height:14px; }
QSplitter::handle { background:#2b4160; }
QSplitter::handle:hover { background:#8caee2; }
QToolBar, QStatusBar { background:#111d32; color:#dae8ff; border:0; }
QToolBar::separator { background:#3b5276; width:1px; height:1px; margin:5px; }
QCalendarWidget QWidget#qt_calendar_navigationbar { background:#1c2d49; }
QCalendarWidget QToolButton { background:#263a59; color:#e1eaff; border-radius:6px; padding:4px 7px; }
QCalendarWidget QAbstractItemView { background:#132138; color:#e5f0ff; selection-background-color:#4469ae; }
"""

# Keep this application-level layer neutral in size. Per-screen controls
# provide their own spacing; these are the defaults for transient Qt widgets.
BASE_CHROME = """
QPushButton, QToolButton {
    background:#243550; color:#e8f1ff; border:1px solid #40587a; border-radius:8px; outline:0;
}
QPushButton:hover, QToolButton:hover { background:#32496d; border-color:#82a7db; }
QPushButton:checked, QToolButton:checked { background:#375886; border-color:#a2c7ff; }
QPushButton:focus, QToolButton:focus { border:1px solid #b7d4ff; }
QPushButton:pressed, QToolButton:pressed { background:#36547b; }
QPushButton:disabled, QToolButton:disabled { background:#1a273d; color:#8592aa; border-color:#33425a; }
QTabWidget::pane, QToolBox { background:#15233b; border:1px solid #344e70; border-radius:10px; }
QTabBar::tab, QToolBox::tab { background:#1f304a; color:#c5d6f0; padding:6px 10px; border:0; }
QTabBar::tab:selected, QToolBox::tab:selected { background:#2e466c; color:#f0f5ff; border-bottom:2px solid #8ebcfa; }
QScrollBar:vertical { background:#142038; width:10px; border:0; border-radius:5px; }
QScrollBar:horizontal { background:#142038; height:10px; border:0; border-radius:5px; }
QScrollBar::handle { background:#536b91; border:0; border-radius:4px; }
QScrollBar::handle:hover, QScrollBar::handle:pressed { background:#8ba9d3; }
QScrollBar::handle:vertical { min-height:28px; margin:1px; }
QScrollBar::handle:horizontal { min-width:28px; margin:1px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; border:0; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; border:0; }
QScrollBar::add-page, QScrollBar::sub-page { background:transparent; }
QLineEdit, QComboBox, QAbstractSpinBox, QTextEdit, QPlainTextEdit {
    color:#e7efff; background:#101d31; border:1px solid #465e80; border-radius:7px;
    selection-color:white; selection-background-color:#466eae;
}
QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border:1px solid #a2c8fc;
}
QComboBox QAbstractItemView { background:#16243a; color:#e8f0ff; border:1px solid #526d95; }
QToolTip { background:#1f304d; color:#edf5ff; border:1px solid #58769e; padding:6px 9px; }
"""

ARROWS = {
    "PE_IndicatorArrowUp": "up", "PE_IndicatorArrowDown": "down",
    "PE_IndicatorArrowLeft": "left", "PE_IndicatorArrowRight": "right",
    "PE_IndicatorSpinUp": "up", "PE_IndicatorSpinDown": "down",
    "PE_IndicatorSpinPlus": "plus", "PE_IndicatorSpinMinus": "minus",
    "PE_IndicatorTabClose": "close", "PE_IndicatorButtonDropDown": "down",
    "PE_IndicatorMenuCheckMark": "check",
}

PANEL_COLORS = {
    "PE_Frame": None, "PE_FrameWindow": "#101a2d", "PE_FrameDockWidget": "#17243b",
    "PE_FrameGroupBox": "#15223a", "PE_FrameTabWidget": "#15223a",
    "PE_FrameMenu": "#15233a", "PE_PanelMenu": "#15233a",
    "PE_FrameLineEdit": "#111e33", "PE_PanelLineEdit": "#111e33",
    "PE_PanelTipLabel": "#1c2d49", "PE_PanelMenuBar": "#16233a",
    "PE_PanelToolBar": "#142138", "PE_PanelStatusBar": "#142138",
    "PE_FrameStatusBarItem": None, "PE_PanelScrollAreaCorner": "#15233a",
    "PE_FrameDefaultButton": None, "PE_FrameFocusRect": None,
}


def paint_primitive(element, option, painter, widget, icon):
    """Paint stock bevels and glyphs requested outside the stylesheet engine."""
    name = element.name
    if name == "PE_FrameFocusRect" and isinstance(widget, QAbstractButton):
        # These buttons draw their focus perimeter in QSS. A second focus
        # frame from Fusion lands inside that boundary, on top of the icon.
        owner = widget
        while owner is not None:
            if ":focus" in owner.styleSheet():
                return True
            owner = owner.parentWidget()
    glyph = ARROWS.get(name)
    state = option.state
    if name == "PE_IndicatorBranch":
        if not state & QStyle.StateFlag.State_Children:
            return True
        glyph = "down" if state & QStyle.StateFlag.State_Open else "right"
        if glyph == "right" and option.direction == Qt.LayoutDirection.RightToLeft:
            glyph = "left"
    elif name == "PE_IndicatorHeaderArrow":
        if not isinstance(option, QStyleOptionHeader):
            return True
        glyph = "up" if option.sortIndicator == QStyleOptionHeader.SortIndicator.SortUp else "down"
    if glyph:
        rect = option.rect
        size = min(17, rect.width(), rect.height())
        if size > 0:
            enabled = state & QStyle.StateFlag.State_Enabled
            color = "#d8e7ff" if enabled else "#718099"
            icon(glyph, color, 32).paint(painter, rect.center().x() - size // 2,
                                         rect.center().y() - size // 2, size, size)
        return True
    if name not in PANEL_COLORS:
        return False
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    rect = QRectF(option.rect).adjusted(.75, .75, -.75, -.75)
    focused = name == "PE_FrameFocusRect" or state & QStyle.StateFlag.State_HasFocus
    border = "#9bc5ff" if focused else "#405777"
    painter.setPen(QPen(QColor(border), 1.5 if focused else 1))
    if isinstance(widget, QFrame) and widget.frameShape() in (QFrame.Shape.HLine, QFrame.Shape.VLine):
        center = rect.center()
        if widget.frameShape() == QFrame.Shape.HLine:
            painter.drawLine(QPointF(rect.left(), center.y()), QPointF(rect.right(), center.y()))
        else:
            painter.drawLine(QPointF(center.x(), rect.top()), QPointF(center.x(), rect.bottom()))
    else:
        fill = PANEL_COLORS[name]
        painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 6, 6)
    painter.restore()
    return True
