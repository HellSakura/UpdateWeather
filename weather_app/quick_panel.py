import logging
import sys
from datetime import datetime

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QDialog, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout,
    QLabel, QMenu, QPushButton, QVBoxLayout, QButtonGroup,
)

from .canvas import bitmap
from .editor import button, label
from .renderer import ASSETS
from .style import set_symbol

if sys.platform == "darwin":
    try:
        import AppKit
        import objc
    except ImportError:
        AppKit = None
        objc = None
else:
    AppKit = None
    objc = None


PANEL_MARGIN = 10
BACKDROP_ID = "WeatherDeskQuickBackdrop"


def install_backdrop(panel):
    """Place AppKit's live material behind Qt, leaving Qt in charge of hit testing."""
    if (sys.platform != "darwin" or QApplication.platformName() != "cocoa"
            or AppKit is None or objc is None):
        return False
    try:
        # On Cocoa winId() is the NSView, not an NSWindow. Its parent owns the effect.
        view = objc.objc_object(c_void_p=int(panel.winId()))
        parent = view.superview()
        if parent is None:
            return False
        if any(child.identifier() == BACKDROP_ID for child in parent.subviews()):
            return True
        frame = AppKit.NSInsetRect(view.frame(), PANEL_MARGIN, PANEL_MARGIN)
        effect = AppKit.NSVisualEffectView.alloc().initWithFrame_(frame)
        effect.setIdentifier_(BACKDROP_ID)
        effect.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
        effect.setMaterial_(AppKit.NSVisualEffectMaterialMenu)
        effect.setBlendingMode_(AppKit.NSVisualEffectBlendingModeBehindWindow)
        effect.setState_(AppKit.NSVisualEffectStateActive)
        effect.setWantsLayer_(True)
        effect.layer().setCornerRadius_(18)
        effect.layer().setMasksToBounds_(True)
        parent.addSubview_positioned_relativeTo_(effect, AppKit.NSWindowBelow, view)
        return True
    except Exception:
        logging.exception("无法启用 macOS 菜单材质，使用半透明背景")
        return False


class QuickPanel(QDialog):
    """A compact menu-bar dashboard for the background-running desk."""

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.setObjectName("quickPanel")
        self.setWindowTitle("Weather Desk")
        flags = Qt.Popup | Qt.FramelessWindowHint
        native_shadow = QApplication.platformName() == "cocoa"
        if not native_shadow:
            flags |= Qt.NoDropShadowWindowHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(382)

        self.surface = QFrame()
        self.surface.setObjectName("quickSurface")
        if not native_shadow:
            shadow = QGraphicsDropShadowEffect(self.surface)
            shadow.setBlurRadius(28)
            shadow.setOffset(0, 7)
            shadow.setColor(QColor(0, 0, 0, 80))
            self.surface.setGraphicsEffect(shadow)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN)
        outer.addWidget(self.surface)
        root = QVBoxLayout(self.surface)
        root.setContentsMargins(16, 15, 16, 14)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(9)
        logo = QLabel()
        logo.setPixmap(QIcon(str(ASSETS / "desk.png")).pixmap(34, 34))
        header.addWidget(logo)
        heading = QVBoxLayout()
        heading.setSpacing(0)
        heading.addWidget(label("Weather Desk", "quickTitle"))
        heading.addWidget(label("HW-75 墨水屏助手", "quickSubtitle"))
        header.addLayout(heading, 1)
        self.settings_button = button("", self.open_settings, "settings", "打开应用设置", "flat")
        self.settings_button.setFixedSize(34, 34)
        header.addWidget(self.settings_button)
        root.addLayout(header)

        weather_card = QFrame()
        weather_card.setObjectName("quickCard")
        weather_row = QHBoxLayout(weather_card)
        weather_row.setContentsMargins(14, 12, 12, 12)
        weather_row.setSpacing(12)
        weather_info = QVBoxLayout()
        weather_info.setSpacing(1)
        self.city = label("尚未配置位置", "quickCardTitle")
        self.condition = label("尚未获取实况", "quickCardText")
        self.updated = label("天气数据将在获取后显示", "quickHint")
        weather_info.addWidget(self.city)
        weather_info.addWidget(self.condition)
        weather_info.addSpacing(4)
        weather_info.addWidget(self.updated)
        weather_row.addLayout(weather_info, 1)
        self.temperature = label("—", "quickTemperature")
        weather_row.addWidget(self.temperature)
        root.addWidget(weather_card)

        self.preview = QLabel()
        self.preview.setObjectName("quickPreview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setFixedSize(78, 174)
        self.preview.setToolTip("当前墨水屏画面预览")
        self.preview.mousePressEvent = lambda event: self.open_editor()
        preview_row = QHBoxLayout()
        preview_row.setContentsMargins(0, 0, 0, 0)
        preview_row.setSpacing(12)
        preview_row.addWidget(self.preview)
        status_grid = QGridLayout()
        status_grid.setContentsMargins(0, 0, 0, 0)
        status_grid.setHorizontalSpacing(8)
        status_grid.setVerticalSpacing(8)
        self.device_value = self.metric_tile(status_grid, 0, 0, "设备状态")
        self.push_value = self.metric_tile(status_grid, 0, 1, "定时推送")
        self.layout_value = self.metric_tile(status_grid, 1, 0, "当前布局")
        self.interval_value = self.metric_tile(status_grid, 1, 1, "推送间隔")
        preview_row.addLayout(status_grid, 1)
        root.addLayout(preview_row)

        layout_frame = QFrame()
        layout_frame.setObjectName("quickInlineRow")
        layout_row = QHBoxLayout(layout_frame)
        layout_row.setContentsMargins(12, 7, 12, 7)
        layout_row.setSpacing(10)
        layout_row.addWidget(label("当前布局", "quickInlineLabel"))
        self.layout_button = QPushButton()
        self.layout_button.setObjectName("quickLayout")
        self.layout_button.setCursor(Qt.PointingHandCursor)
        self.layout_button.setMinimumHeight(30)
        set_symbol(self.layout_button, "grid")
        menu = QMenu(self.layout_button)
        menu.aboutToShow.connect(self.populate_layout_menu)
        self.layout_button.setMenu(menu)
        layout_row.addWidget(self.layout_button, 1)
        root.addWidget(layout_frame)

        appearance_frame = QFrame()
        appearance_frame.setObjectName("quickInlineRow")
        appearance_row = QHBoxLayout(appearance_frame)
        appearance_row.setContentsMargins(12, 6, 8, 6)
        appearance_row.setSpacing(10)
        appearance_row.addWidget(label("外观", "quickInlineLabel"))
        segment = QFrame()
        segment.setObjectName("quickSegment")
        segment_row = QHBoxLayout(segment)
        segment_row.setContentsMargins(3, 3, 3, 3)
        segment_row.setSpacing(2)
        self.appearance_group = QButtonGroup(self)
        self.appearance_group.setExclusive(True)
        self.appearance_buttons = {}
        for mode, title, symbol in (("system", "系统", "system"),
                                    ("light", "浅色", "sun"),
                                    ("dark", "深色", "moon")):
            control = button(title, lambda mode=mode: self.set_theme_mode(mode), symbol,
                             f"使用{title}外观", "quickSegmentButton")
            control.setCheckable(True)
            self.appearance_group.addButton(control)
            self.appearance_buttons[mode] = control
            segment_row.addWidget(control)
        appearance_row.addWidget(segment, 1)
        root.addWidget(appearance_frame)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.refresh_button = button("刷新天气", self.refresh_weather, "refresh", style="quickAction")
        self.push_button = button("推送到屏幕", self.push_image, "send", style="accent")
        actions.addWidget(self.refresh_button, 1)
        actions.addWidget(self.push_button, 1)
        root.addLayout(actions)

        self.timer_button = button("", self.toggle_timer, style="quickWideAction")
        root.addWidget(self.timer_button)

        separator = QFrame()
        separator.setObjectName("rule")
        separator.setFixedHeight(1)
        root.addWidget(separator)

        footer = QHBoxLayout()
        footer.setSpacing(4)
        open_button = button("打开编辑器", self.open_editor, "panel", style="flat")
        quit_button = button("退出", self.quit_app, "power", style="flat")
        footer.addWidget(open_button)
        footer.addStretch()
        footer.addWidget(quit_button)
        root.addLayout(footer)

        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        # Closing a Qt popup can destroy the underlying Cocoa window.
        glass = install_backdrop(self)
        if glass != self.surface.property("glass"):
            self.surface.setProperty("glass", glass)
            for frame in [self.surface, *self.surface.findChildren(QFrame)]:
                frame.style().unpolish(frame)
                frame.style().polish(frame)

    def metric_tile(self, grid, row, column, title):
        tile = QFrame()
        tile.setObjectName("quickTile")
        layout = QVBoxLayout(tile)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(1)
        layout.addWidget(label(title, "quickHint"))
        value = label("—", "quickMetric")
        layout.addWidget(value)
        grid.addWidget(tile, row, column)
        return value

    def refresh(self):
        desk = self.desk
        data = desk.weather
        if data:
            self.city.setText(data.get("city") or desk.config.get("location") or "当前位置")
            self.condition.setText(data.get("text_now") or "天气已更新")
            self.temperature.setText(f"{data.get('temp_now', '—')}°")
            self.updated.setText(f"{datetime.now():%H:%M} 更新")
        else:
            self.city.setText(desk.config.get("location") or "尚未配置位置")
            self.condition.setText("尚未获取实况")
            self.temperature.setText("—")
            self.updated.setText("天气数据将在获取后显示")

        image = bitmap(desk.preview).scaled(58, 148, Qt.KeepAspectRatio, Qt.FastTransformation)
        self.preview.setPixmap(QPixmap.fromImage(image))
        self.device_value.setText(getattr(desk, "last_device_status", "未检测"))
        self.push_value.setText("已开启" if desk.timer.isActive() else "已暂停")
        self.layout_value.setText(desk.active_layout_name())
        self.interval_value.setText(f"每 {desk.config['minutes']} 分钟")
        self.layout_button.setText(desk.active_layout_name())
        mode = getattr(QApplication.instance(), "_appearance_mode", "system")
        if mode in self.appearance_buttons:
            self.appearance_buttons[mode].setChecked(True)
        active = desk.timer.isActive()
        self.timer_button.setText("暂停定时推送" if active else "开启定时推送")
        set_symbol(self.timer_button, "pause" if active else "play")
        self.refresh_button.setEnabled(not desk.busy)
        self.push_button.setEnabled(not desk.busy and desk.simulated is None)

    def set_theme_mode(self, mode):
        self.desk.set_theme_mode(mode)

    def update_theme(self):
        for control in self.findChildren(QPushButton):
            symbol = control.property("iconSymbol")
            if symbol:
                set_symbol(control, symbol)
        self.refresh()

    def populate_layout_menu(self):
        menu = self.layout_button.menu()
        menu.clear()
        for entry in self.desk.library["layouts"]:
            action = menu.addAction(entry["name"])
            action.setCheckable(True)
            action.setChecked(entry["id"] == self.desk.active_layout_id)
            action.triggered.connect(
                lambda checked=False, layout_id=entry["id"]: self.switch_layout(layout_id)
            )
        menu.addSeparator()
        menu.addAction("打开编辑器管理布局", self.open_editor)

    def open_settings(self):
        self.close()
        self.desk.configure("general")

    def open_editor(self):
        self.close()
        self.desk.restore()

    def quit_app(self):
        self.close()
        self.desk.quit_app()

    def refresh_weather(self):
        self.close()
        self.desk.refresh_requested.emit()

    def push_image(self):
        self.close()
        self.desk.push_requested.emit()

    def toggle_timer(self):
        self.desk.timer_requested.emit()
        self.refresh()

    def switch_layout(self, layout_id):
        self.desk.switch_layout(layout_id)
        self.refresh()

    def place_near_tray(self):
        tray = self.desk.tray
        if tray is not None:
            geometry = tray.geometry()
        else:
            geometry = self.desk.geometry()
        screen = QApplication.screenAt(geometry.center()) if geometry.isValid() else None
        screen = screen or self.screen() or self.desk.screen()
        if screen is None:
            return
        available = screen.availableGeometry()
        if geometry.isValid():
            center = geometry.center()
            x = center.x() - self.width() // 2
            below = geometry.bottom() + 8
            above = geometry.top() - self.height() - 8
            y = below if below + self.height() <= available.bottom() else above
        else:
            x = available.right() - self.width() - 18
            y = available.top() + 18
        x = max(available.left() + 8, min(x, available.right() - self.width() - 8))
        y = max(available.top() + 8, min(y, available.bottom() - self.height() - 8))
        self.move(QPoint(x, y))
