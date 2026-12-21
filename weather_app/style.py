from functools import lru_cache
from string import Template

from PySide6.QtCore import Qt, QPointF, QEvent, QObject, QVariantAnimation, QEasingCurve, QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPalette
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QListView, QMenu

from .renderer import ASSETS


# Lucide 800d7ece06c5849706e449a2de95437cdc769bf8, bundled with its license.
ICONS = {
    "undo": "undo-2", "redo": "redo-2", "add": "plus",
    "up": "chevron-up", "down": "chevron-down", "copy": "copy", "delete": "trash",
    "send": "upload", "save": "save", "setup": "sliders-horizontal",
    "left": "align-start-vertical", "center": "align-center-vertical", "right": "align-end-vertical",
    "grid": "grid-2x2", "refresh": "refresh-cw", "more": "ellipsis", "panel": "panel-top-close",
    "play": "play", "pause": "pause", "power": "power", "hidden": "eye-off",
    "settings": "settings", "display": "monitor", "weather": "cloud-sun",
    "sun": "sun", "moon": "moon", "system": "monitor",
}


@lru_cache(maxsize=96)
def _icon_pixmap(key, color):
    path = ASSETS / "icons" / "lucide" / (ICONS[key] + ".svg")
    svg = path.read_bytes().replace(b"currentColor", color.encode("ascii"))
    renderer = QSvgRenderer(svg)
    if not renderer.isValid():
        raise ValueError(f"无法加载图标 {path.name}")
    pix = QPixmap(48, 48)
    pix.fill(Qt.transparent)
    with QPainter(pix) as painter:
        renderer.render(painter)
    return pix


def icon(key, color=None, *, selected=None):
    if color is None:
        color = QApplication.palette().color(QPalette.ButtonText).name()
    result = QIcon(_icon_pixmap(key, color))
    if selected:
        result.addPixmap(_icon_pixmap(key, selected), QIcon.Selected)
    return result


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
QDialog#quickPanel {background:transparent}
QFrame#quickSurface {background:$panel_tint; border:1px solid $border; border-radius:18px}
QFrame#quickSurface[glass="true"] {background:$glass_tint; border-color:$glass_edge}
QLabel#quickTitle {font-size:18px; font-weight:700}
QLabel#quickSubtitle {color:$muted; font-size:11px}
QFrame#quickCard {background:$card; border:1px solid $border; border-radius:14px}
QLabel#quickCardTitle {font-size:15px; font-weight:600}
QLabel#quickCardText {font-size:13px}
QLabel#quickTemperature {font-size:30px; font-weight:700; color:$accent_text}
QLabel#quickHint {color:$muted; font-size:11px}
QLabel#quickMetric {font-size:14px; font-weight:600}
QFrame#quickTile {background:$surface; border:1px solid $border; border-radius:11px}
QFrame#quickSurface[glass="true"] QFrame#quickCard,
QFrame#quickSurface[glass="true"] QFrame#quickTile {background:$glass_card; border-color:$glass_edge}
QLabel#quickPreview {background:white; border:1px solid $border; border-radius:8px}
QPushButton#quickLayout {text-align:left; border:1px solid $border; border-radius:9px; background:$surface; padding:5px 9px}
QPushButton#quickAction {border:1px solid $border; border-radius:9px; background:$surface; padding:7px 9px; min-height:20px}
QPushButton#quickAction:hover, QPushButton#quickLayout:hover {background:$hover}
QPushButton#quickWideAction {border:1px solid $border; border-radius:9px; background:$surface; padding:7px 9px; min-height:20px}
QPushButton#quickWideAction:hover {background:$hover}
QFrame#quickInlineRow {background:$surface; border:1px solid $border; border-radius:12px}
QLabel#quickInlineLabel {font-size:13px; font-weight:600}
QFrame#quickSegment {background:$input; border:1px solid $border; border-radius:10px}
QPushButton#quickSegmentButton {border:none; border-radius:8px; background:transparent; padding:5px 8px; min-height:20px}
QPushButton#quickSegmentButton:hover {background:$hover}
QPushButton#quickSegmentButton:checked {background:$selected; color:$accent_text}
QFrame#settingsSegment {background:$input; border:1px solid $border; border-radius:10px}
QPushButton#settingsSegmentButton {border:1px solid transparent; border-radius:8px; background:transparent; padding:7px 10px; min-height:20px}
QPushButton#settingsSegmentButton:hover {background:$hover}
QPushButton#settingsSegmentButton:checked {background:$selected; color:$accent_text}
QWidget#settingsSidebar {background:$paper; border-right:1px solid $border}
QWidget#settingsContent {background:$dialog}
QLabel#settingsPageTitle {font-size:23px; font-weight:700}
QListWidget#settingsNavigation {background:transparent; border:none; padding:2px 0; outline:none}
QListWidget#settingsNavigation::item {padding:5px 10px; height:30px; border-radius:9px}
QListWidget#settingsNavigation::item:selected {background:$selected; color:$accent_text; font-weight:600}
QListWidget#settingsNavigation::item:hover:!selected {background:$hover}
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
        "panel_tint": "#f2f3f5fa", "glass_tint": "#48f3f5fa",
        "glass_card": "#adffffff", "glass_edge": "#80ffffff",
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
        "panel_tint": "#f21b212c", "glass_tint": "#601b212c",
        "glass_card": "#99252d39", "glass_edge": "#28ffffff",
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
