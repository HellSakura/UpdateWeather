from PySide6.QtCore import Qt, QPointF, QEvent, QObject, QVariantAnimation, QEasingCurve, QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QCheckBox, QComboBox, QListView, QMenu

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


def icon(key, color="#344158"):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[key]}" stroke="{color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" fill="none"/></svg>'
    pix = QPixmap(48, 48)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pix)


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
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            if not self.isEnabled():
                p.setOpacity(.48)
            p.setPen(Qt.NoPen)
            if self.hasFocus():
                p.setBrush(QColor("#acbeff"))
                p.drawRoundedRect(0, 0, 40, 26, 13, 13)
            p.setBrush(QColor("#3857da" if self.isChecked() else "#b7c1d2"))
            p.drawRoundedRect(3, 3, 34, 20, 10, 10)
            p.setBrush(Qt.white)
            p.drawEllipse(QPointF(13 + 14 * position, 13), 7.5, 7.5)
            p.setPen(QColor("#1f293d"))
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
        color = "#52637e"
        if not self.isEnabled():
            color = "#abb5c7"
        elif opened or self.hasFocus() or self.underMouse():
            color = "#3857da"
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(QColor(color), 1.65, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.translate(self.width() - 16, self.height() / 2)
            if opened:
                painter.rotate(180)
            painter.drawPolyline([QPointF(-4, -2), QPointF(0, 2), QPointF(4, -2)])


STYLE = """
QWidget {color:#1f293d; font-size:13px}
QWidget#paper, QDialog, QListWidget {background:white}
QWidget#shell {background:#e0e4eb}
QLabel#title {font-size:19px; font-weight:700; letter-spacing:-0.5px}
QLabel#heading {font-size:15px; font-weight:600}
QLabel#hint {color:#657087; font-size:12px}
QLabel#sample {color:#975609; background:#fff2d9; padding:4px 9px; border-radius:8px; font-size:12px}
QPushButton {border:1px solid #dce1ea; border-radius:8px; background:white; padding:6px 10px; min-height:19px}
QPushButton#flat {border:none; padding:6px}
QPushButton:hover, QPushButton#flat:hover, QPushButton:checked {background:#eaf0ff; color:#304fc8}
QPushButton:pressed {background:#d6dfff}
QPushButton:disabled {color:#a6aec0}
QPushButton#accent {background:#3857da; color:white; border:none; padding:8px 16px; font-weight:600}
QPushButton#accent:hover {background:#2546c9}
QLineEdit,QSpinBox,QTimeEdit,QComboBox {min-height:24px; border:1px solid #e2e6ee; border-radius:8px; background:#f5f7fa; padding:4px 7px}
QPushButton:focus, QLineEdit:focus, QSpinBox:focus, QTimeEdit:focus, QListWidget:focus {border:1px solid #5976fa}
QDialog#preferences {background:#f3f5fa}
QFrame#card {background:white; border:1px solid #e2e6ee; border-radius:16px}
QPushButton#step {font-size:18px; padding:0; color:#3857da}
QPushButton#step:disabled {color:#a6aec0}
QPushButton#preset {min-height:18px; padding:4px 6px; font-size:12px}
QPushButton#preset:checked {background:#e7edff; color:#2949c9; border-color:#bccafa}
QComboBox {padding:4px 29px 4px 10px; border-radius:8px; combobox-popup:0}
QComboBox:hover {background:#eef3ff; border-color:#bccaf2}
QComboBox:focus, QComboBox:on {background:#fff; border-color:#5976fa}
QComboBox:disabled {background:#f7f8fb; color:#929db1; border-color:#e9edf4}
QComboBox::drop-down {width:0; border:none; background:transparent}
QComboBox::down-arrow {image:none; width:0; height:0}
QFrame#choicePopup {border:none; background:transparent}
QComboBox QListView {background:white; border:1px solid #dce2ef; border-radius:12px; padding:5px; outline:none}
QComboBox QListView::item {height:32px; padding:0 7px; border-radius:6px}
QComboBox QListView::item:hover {background:#f1f5ff}
QComboBox QListView::item:selected {background:#e7edff; color:#2a46bb}
QListWidget {border:1px solid transparent; outline:none}
QListWidget::item {border-radius:6px;padding:3px 6px;height:32px}
QListWidget::item:hover {background:#f4f6fb}
QListWidget::item:selected {background:#e7edff; color:#2a46bb}
QMenu {background:white; border:1px solid #dce2ef; border-radius:12px; padding:5px}
QMenu::item {padding:8px 24px 8px 14px; border-radius:6px}
QMenu::item:selected {background:#e7edff; color:#2a46bb}
QMenu::separator {height:1px;background:#e4e8ef;margin:4px 9px}
QFrame#rule {height:1px;background:#e4e8ef}
QScrollBar:vertical {background:transparent; width:10px; margin:3px 1px}
QScrollBar::handle:vertical {background:#ced6e4; border-radius:4px; min-height:26px}
QScrollBar::handle:vertical:hover {background:#aab7cf}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QSlider::groove:horizontal {background:#e3e9f4; height:6px; border-radius:3px}
QSlider::sub-page:horizontal {background:#5874e5; border-radius:3px}
QSlider::handle:horizontal {background:white; border:2px solid #4766e3; width:12px; margin:-5px 0; border-radius:8px}
QSlider::handle:horizontal:focus {background:#dfe7ff}
QPushButton::menu-indicator {image:none;width:0}
QToolTip {background:#172139;color:white;padding:5px}
"""
