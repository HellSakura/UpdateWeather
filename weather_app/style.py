from string import Template

from PySide6.QtCore import Qt, QPointF, QEvent, QObject, QVariantAnimation, QEasingCurve, QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPalette
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QListView, QMenu

PATHS = {
    "undo": "M9 5L4 10l5 5M4 10h10a6 6 0 0 1 0 12",
    "redo": "M15 5l5 5-5 5M20 10H10a6 6 0 0 0 0 12",
    "add": "M12 4v16M4 12h16",
    "up": "M5 15l7-7 7 7", "down": "M5 9l7 7 7-7",
    "copy": "M8 8h12v13H8zM4 16H3V3h12v1",
    "delete": "M3 6h18M6 6l1 15h10l1-15M10 10v7M14 10v7M9 5V3h6v2",
    "send": "M4 15v5h16v-5M12 3v13M6 9l6-6 6 6",
    "save": "M3 3h14l4 4v14H3zM7 3v6h9V3M7 21v-8h10v8",
    "setup": "M3 7h6m5 0h7M3 17h10m5 0h3M9 5h5v4H9zM13 15h5v4h-5z",
    "left": "M4 3v18M8 7h13M8 15h8", "right": "M20 3v18M3 7h13M8 15h8",
    "center": "M12 3v18M3 7h18M6 15h12",
    "grid": "M4 4h16v16H4zM12 4v16M4 12h16",
    "refresh": "M20 10a8 8 0 1 0 0 5M20 4v6h-6",
    "more": "M4 12h1m6 0h1m6 0h1",
    "panel": "M6 2h12v20H6zM10 18h4",
    "play": "M6 4l13 8-13 8z", "pause": "M8 4v16M16 4v16",
    "eye": "M2 12Q12 -2 22 12Q12 26 2 12M9 12a3 3 0 1 1 6 0a3 3 0 1 1-6 0",
    "hidden": "M3 3l18 18M3 12Q5 9 7 8M11 5Q17 5 21 12M3 12Q10 22 16 17",
}


def icon(key, color=None):
    if color is None:
        color = QApplication.palette().color(QPalette.ButtonText).name()
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[key]}" stroke="{color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" fill="none"/></svg>'
    pix = QPixmap(48, 48)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pix)


def set_symbol(button, key):
    button.setProperty("iconSymbol", key)
    button.setIcon(icon(key, "white" if button.objectName() == "accent" else None))


def transparent_popup(window):
    # A rounded child alone leaves opaque corners on the native popup window.
    window.setWindowFlag(Qt.FramelessWindowHint, True)
    window.setAttribute(Qt.WA_TranslucentBackground)
    window.setAutoFillBackground(False)


class MenuStyle(QObject):
    """Include submenus and context menus created by Qt's text controls."""

    def eventFilter(self, obj, event):
        if isinstance(obj, QMenu) and event.type() == QEvent.Polish:
            transparent_popup(obj)
        return False


class Switch(QCheckBox):
    def __init__(self, title):
        super().__init__(title)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(26)
        self.motion = QVariantAnimation(self)
        self.motion.setDuration(140)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(lambda _: self.update())
        self.toggled.connect(self.slide)

    def slide(self, checked):
        start = self.motion.currentValue() if self.motion.state() == QVariantAnimation.Running else float(not checked)
        self.motion.stop()
        self.motion.setStartValue(start)
        self.motion.setEndValue(float(checked))
        self.motion.start()

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 50, 26)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        position = float(self.isChecked())
        if self.motion.state() == QVariantAnimation.Running:
            position = self.motion.currentValue()
        palette = self.palette()
        accent = palette.color(QPalette.Accent)
        track = palette.color(QPalette.Mid)
        text = palette.color(QPalette.WindowText)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            if not self.isEnabled():
                p.setOpacity(.48)
            p.setPen(Qt.NoPen)
            if self.hasFocus():
                focus = QColor(accent)
                focus.setAlpha(72)
                p.setBrush(focus)
                p.drawRoundedRect(0, 0, 40, 26, 13, 13)
            p.setBrush(accent if self.isChecked() else track)
            p.drawRoundedRect(3, 3, 34, 20, 10, 10)
            p.setBrush(Qt.white)
            p.drawEllipse(QPointF(13 + 14 * position, 13), 7.5, 7.5)
            p.setPen(text)
            p.drawText(self.rect().adjusted(45, 0, 0, 0), Qt.AlignVCenter, self.text())


class Choice(QComboBox):
    """Keep Qt's selection and keyboard handling with a single, flat control."""

    def __init__(self, name):
        super().__init__()
        self.setAccessibleName(name)
        self.setCursor(Qt.PointingHandCursor)
        self.setView(QListView())
        transparent_popup(self.view().window())
        self.view().window().setObjectName("choicePopup")
        self.view().viewport().setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        opened = self.view().isVisible()
        if not self.isEnabled():
            color = self.palette().color(QPalette.Mid)
        elif opened or self.hasFocus() or self.underMouse():
            color = self.palette().color(QPalette.Accent)
        else:
            color = self.palette().color(QPalette.Text)
            color.setAlpha(180)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(color, 1.65, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.translate(self.width() - 16, self.height() / 2)
            if opened:
                painter.rotate(180)
            painter.drawPolyline([QPointF(-4, -2), QPointF(0, 2), QPointF(4, -2)])


STYLE_TEMPLATE = Template("""
QWidget {color:$text; font-size:13px}
QWidget#paper, QDialog, QListWidget {background:$paper}
QWidget#shell {background:$divider}
QLabel#title {font-size:19px; font-weight:700; letter-spacing:-0.5px}
QLabel#heading {font-size:15px; font-weight:600}
QLabel#hint {color:$muted; font-size:12px}
QLabel#sample {color:$sample_text; background:$sample_bg; padding:4px 9px; border-radius:8px; font-size:12px}
QPushButton {border:1px solid $border; border-radius:8px; background:$surface; padding:6px 10px; min-height:19px}
QPushButton#flat {border:none; background:transparent; padding:6px}
QPushButton:hover, QPushButton#flat:hover, QPushButton:checked {background:$hover; color:$accent_text}
QPushButton:pressed {background:$pressed}
QPushButton:disabled, QMenu::item:disabled {color:$disabled}
QPushButton#accent {background:$accent; color:white; border:none; padding:8px 16px; font-weight:600}
QPushButton#accent:hover {background:$accent_hover}
QPushButton#accent:disabled {background:$input_disabled; color:$disabled}
QLineEdit,QSpinBox,QTimeEdit,QComboBox {min-height:24px; border:1px solid $border; border-radius:8px; background:$input; padding:4px 7px}
QPushButton:focus, QLineEdit:focus, QSpinBox:focus, QTimeEdit:focus, QListWidget:focus {border:1px solid $focus}
QDialog#preferences {background:$dialog}
QTabWidget::pane {border:none; top:-1px}
QTabBar::tab {background:transparent; color:$muted; padding:9px 16px; margin-right:5px;
              border-radius:10px; min-width:75px}
QTabBar::tab:selected {background:$surface; color:$accent_text}
QTabBar::tab:hover:!selected {background:$hover}
QScrollArea {background:transparent}
QWidget#settingsScrollContents {background:transparent}
QFrame#card {background:$card; border:1px solid $border; border-radius:16px}
QPushButton#step {font-size:18px; padding:0; color:$accent_text}
QPushButton#step:disabled {color:$disabled}
QPushButton#preset {min-height:18px; padding:4px 6px; font-size:12px}
QPushButton#preset:checked {background:$selected; color:$accent_text; border-color:$selected_border}
QComboBox {padding:4px 29px 4px 10px; border-radius:8px; combobox-popup:0}
QComboBox:hover {background:$hover; border-color:$selected_border}
QComboBox:focus, QComboBox:on {background:$surface; border-color:$focus}
QComboBox:disabled {background:$input_disabled; color:$disabled; border-color:$border}
QComboBox::drop-down {width:0; border:none; background:transparent}
QComboBox::down-arrow {image:none; width:0; height:0}
QFrame#choicePopup {border:none; background:transparent}
QComboBox QListView {background:$paper; border:1px solid $border; border-radius:12px; padding:5px; outline:none}
QComboBox QListView::item {height:32px; padding:0 7px; border-radius:6px}
QComboBox QListView::item:hover {background:$hover}
QComboBox QListView::item:selected {background:$selected; color:$accent_text}
QListWidget {border:1px solid transparent; outline:none}
QListWidget::item {border-radius:6px;padding:3px 6px;height:32px}
QListWidget::item:hover {background:$hover}
QListWidget::item:selected {background:$selected; color:$accent_text}
QMenu {background:$paper; border:1px solid $border; border-radius:12px; padding:5px}
QMenu::item {padding:8px 24px 8px 14px; border-radius:6px}
QMenu::item:selected {background:$selected; color:$accent_text}
QMenu::separator {height:1px;background:$rule;margin:4px 9px}
QFrame#rule {height:1px;background:$rule}
QScrollBar:vertical {background:transparent; width:10px; margin:3px 1px}
QScrollBar::handle:vertical {background:$scroll_handle; border-radius:4px; min-height:26px}
QScrollBar::handle:vertical:hover {background:$scroll_hover}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QSlider::groove:horizontal {background:$slider_track; height:6px; border-radius:3px}
QSlider::sub-page:horizontal {background:$slider_fill; border-radius:3px}
QSlider::handle:horizontal {background:$surface; border:2px solid $slider_fill; width:12px; margin:-5px 0; border-radius:8px}
QSlider::handle:horizontal:focus {background:$slider_focus}
QPushButton::menu-indicator {image:none;width:0}
QToolTip {background:$tooltip;color:white;padding:5px}
""")


THEMES = {
    "light": {
        "text": "#1f293d", "muted": "#657087", "disabled": "#a6aec0",
        "divider": "#e0e4eb", "paper": "white", "surface": "white", "card": "white",
        "workspace": "#edf0f4", "dots": "#d7dbe3", "switch_off": "#b7c1d2",
        "icon": "#344158", "control": "#3857da",
        "dialog": "#f3f5fa", "input": "#f5f7fa", "input_disabled": "#f7f8fb",
        "border": "#e2e6ee", "hover": "#eaf0ff", "pressed": "#d6dfff",
        "accent": "#3857da", "accent_hover": "#2546c9", "accent_text": "#304fc8",
        "focus": "#5976fa", "selected": "#e7edff", "selected_border": "#bccafa",
        "rule": "#e4e8ef", "scroll_handle": "#ced6e4", "scroll_hover": "#aab7cf",
        "slider_track": "#e3e9f4", "slider_fill": "#5874e5", "slider_focus": "#dfe7ff",
        "tooltip": "#172139", "sample_text": "#975609", "sample_bg": "#fff2d9",
    },
    "dark": {
        "text": "#e5eaf2", "muted": "#a4afc1", "disabled": "#6f7a8e",
        "divider": "#161b24", "paper": "#202632", "surface": "#252d39", "card": "#222a36",
        "workspace": "#181d27", "dots": "#2b3443", "switch_off": "#56647a",
        "icon": "#d6deed", "control": "#829aff",
        "dialog": "#1b212c", "input": "#252d39", "input_disabled": "#202632",
        "border": "#3a4352", "hover": "#303a4b", "pressed": "#38465d",
        "accent": "#4663da", "accent_hover": "#506ae1", "accent_text": "#bdcaff",
        "focus": "#829aff", "selected": "#303d58", "selected_border": "#536788",
        "rule": "#394252", "scroll_handle": "#4b576b", "scroll_hover": "#65748a",
        "slider_track": "#3b4658", "slider_fill": "#7690f4", "slider_focus": "#394966",
        "tooltip": "#0e131b", "sample_text": "#f0cc83", "sample_bg": "#423821",
    },
}


def set_appearance(app, scheme):
    theme = THEMES["dark" if scheme == Qt.ColorScheme.Dark else "light"]
    palette = app.style().standardPalette()
    for role, key in (
        (QPalette.Window, "workspace"), (QPalette.AlternateBase, "dots"),
        (QPalette.Base, "paper"), (QPalette.Button, "surface"),
        (QPalette.Text, "text"), (QPalette.WindowText, "text"),
        (QPalette.ButtonText, "icon"), (QPalette.PlaceholderText, "muted"),
        (QPalette.Mid, "switch_off"), (QPalette.Accent, "control"),
        (QPalette.Highlight, "accent"), (QPalette.Link, "accent_text"),
        (QPalette.ToolTipBase, "tooltip"),
    ):
        palette.setColor(role, QColor(theme[key]))
    palette.setColor(QPalette.HighlightedText, Qt.white)
    palette.setColor(QPalette.ToolTipText, Qt.white)
    app.setPalette(palette)
    app.setStyleSheet(STYLE_TEMPLATE.substitute(theme))
