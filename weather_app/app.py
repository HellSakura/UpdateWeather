import configparser
import sys
import threading
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QEvent, QObject, QTimer, Signal, Qt, QSize
from PySide6.QtGui import QActionGroup, QIcon, QPalette
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QMenu,
    QMessageBox, QSpinBox, QSystemTrayIcon, QFileDialog, QHBoxLayout, QPushButton, QFrame, QVBoxLayout,
    QButtonGroup,
    QScrollArea, QWidget, QListWidget, QListWidgetItem, QStackedWidget, QLabel,
)

from .device import MAX_PARTIALS, RefreshState, send_image
from .editor import Editor, button, label, needs_weather
from .renderer import ASSETS, render_display
from .storage import WEATHER_FIELDS, clean_settings, data_root, settings, save
from .style import MenuStyle, Switch, icon, set_appearance, set_symbol
from .weather import fetch_weather
from .dynamic import clock_now, schedule_key
from .startup import set_startup
from .quick_panel import QuickPanel


def interval_controls(minutes):
    row = QHBoxLayout()
    row.setSpacing(6)
    minutes.setButtonSymbols(QSpinBox.NoButtons)
    minutes.setAccessibleName("推送间隔")
    minutes.setAlignment(Qt.AlignCenter)
    minus, plus = QPushButton("−"), QPushButton("+")
    for step, title, action in ((minus, "减少一分钟", minutes.stepDown),
                                (plus, "增加一分钟", minutes.stepUp)):
        step.setObjectName("step")
        step.setAccessibleName(title)
        step.setAutoDefault(False)
        step.setFixedSize(34, 34)
        step.setAutoRepeat(True)
        step.setCursor(Qt.PointingHandCursor)
        step.clicked.connect(action)
    row.addWidget(minus)
    row.addWidget(minutes, 1)
    row.addWidget(plus)
    row.addSpacing(8)
    presets = {}
    for value in (5, 15, 30, 60):
        chip = QPushButton(str(value))
        chip.setObjectName("preset")
        chip.setAccessibleName(f"{value} 分钟")
        chip.setToolTip(f"每 {value} 分钟推送")
        chip.setCheckable(True)
        chip.setAutoDefault(False)
        chip.setCursor(Qt.PointingHandCursor)
        presets[value] = chip
        row.addWidget(chip)

    def sync(value):
        minus.setEnabled(value > minutes.minimum())
        plus.setEnabled(value < minutes.maximum())
        for n, chip in presets.items():
            chip.setChecked(n == value)

    minutes.valueChanged.connect(sync)
    def select(value):
        minutes.setValue(value)
        sync(minutes.value())

    for value, chip in presets.items():
        chip.clicked.connect(lambda _, n=value: select(n))
    sync(minutes.value())
    return row


class SettingsNavigation(QListWidget):
    categories = (("general", "通用", "settings"),
                  ("device", "墨水屏", "display"),
                  ("weather", "天气与推送", "weather"))

    def __init__(self):
        super().__init__()
        self.setObjectName("settingsNavigation")
        self.setIconSize(QSize(18, 18))
        self.setSpacing(2)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.viewport().setCursor(Qt.PointingHandCursor)
        for key, title, _ in self.categories:
            item = QListWidgetItem(title, self)
            item.setData(Qt.UserRole, key)
        self.refresh_icons()

    def refresh_icons(self):
        palette = QApplication.palette()
        normal = palette.color(QPalette.PlaceholderText).name()
        selected = palette.color(QPalette.Link).name()
        for row in range(self.count()):
            self.item(row).setIcon(icon(self.categories[row][2], normal, selected=selected))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.PaletteChange:
            self.refresh_icons()


class Desk(Editor):
    completed = Signal(object)

    def __init__(self, root, tray=True):
        super().__init__(root)
        self.config_path = root / "settings.json"
        try:
            self.config = settings(root)
        except (ValueError, OSError, configparser.Error):
            self.config = clean_settings({})
            self.status.setText("无法读取天气设置，请重新配置")
        self.busy = False
        self.quitting = False
        self.refresh_state = RefreshState() if self.config["partial_refresh"] else None
        self.full_refresh.setVisible(self.refresh_state is not None)
        self.full_refresh.triggered.connect(lambda: self.run_job("push", force_full=True))
        self.cancel = threading.Event()
        self.tray = None
        self.quick_panel = None
        self.timer_action = None
        self.appearance_menu = None
        self.appearance_actions = {}
        self.last_device_status = "未检测"
        self.timer = QTimer(self)
        self.boundary = None
        self.timer.timeout.connect(self.background)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.minute = datetime.now().strftime("%Y%m%d%H%M")
        self.clock.start(1000)
        self.completed.connect(self.done, Qt.QueuedConnection)
        self.settings_requested.connect(lambda: self.configure("general"))
        self.weather_settings_requested.connect(lambda: self.configure("weather"))
        self.push_requested.connect(lambda: self.run_job("push"))
        self.refresh_requested.connect(lambda: self.run_job("weather"))
        self.timer_requested.connect(self.toggle)
        self.hide_requested.connect(self.hide_window)
        self.quit_requested.connect(self.quit_app)
        self.saved.connect(self.layout_saved)
        self.update_timer_label()
        if tray and QSystemTrayIcon.isSystemTrayAvailable():
            tray_icon = self.windowIcon()
            if sys.platform == "darwin":
                tray_icon = QIcon(str(ASSETS / "desk-menu.png"))
                tray_icon.setIsMask(True)
            self.tray = QSystemTrayIcon(tray_icon, self)
            # Cocoa opens an attached menu on a primary click, so the menu is
            # shown manually for secondary clicks on macOS.
            self.menu = QMenu(self)
            self.menu.addAction("打开编辑器", self.restore)
            self.timer_action = self.menu.addAction("开启定时推送", self.toggle)
            self.appearance_menu = self.menu.addMenu("外观")
            appearance_group = QActionGroup(self.appearance_menu)
            appearance_group.setExclusive(True)
            for mode, title in (("system", "跟随系统"), ("light", "浅色"), ("dark", "深色")):
                action = self.appearance_menu.addAction(title)
                action.setCheckable(True)
                action.triggered.connect(lambda checked=False, mode=mode: self.set_theme_mode(mode))
                appearance_group.addAction(action)
                self.appearance_actions[mode] = action
            self.update_appearance_menu()
            self.menu.addSeparator()
            self.menu.addAction("退出 Weather Desk", self.quit_app)
            if sys.platform != "darwin":
                self.tray.setContextMenu(self.menu)
            self.tray.setToolTip("Weather Desk")
            self.tray.activated.connect(self.activate_tray)
            self.tray.show()

    def tick(self):
        minute = datetime.now().strftime("%Y%m%d%H%M")
        if minute != self.minute:
            self.minute = minute
            if self.isVisible() and self.simulated is None:
                self.sync()
            if self.timer.isActive() and not self.busy:
                key = schedule_key(self.committed, self.weather, clock_now(self.weather))
                if self.boundary is not None and self.boundary != key:
                    self.timer.start()
                    self.background()
                self.boundary = key

    def restore(self):
        if self.quick_panel:
            self.quick_panel.close()
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.sync()
        self.tick()

    def activate_tray(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.restore()
        elif reason == QSystemTrayIcon.Context and sys.platform == "darwin":
            geometry = self.tray.geometry()
            self.menu.popup(geometry.bottomLeft())
        elif reason == QSystemTrayIcon.Trigger:
            self.show_quick_panel()

    def show_quick_panel(self):
        if self.quick_panel and self.quick_panel.isVisible():
            self.quick_panel.close()
            return
        if self.quick_panel is None:
            self.quick_panel = QuickPanel(self)
        else:
            self.quick_panel.refresh()
        self.quick_panel.adjustSize()
        self.quick_panel.place_near_tray()
        self.quick_panel.show()
        self.quick_panel.raise_()
        if sys.platform != "darwin":
            self.quick_panel.activateWindow()

    def hide_window(self):
        if self.tray and self.tray.isVisible():
            self.hide()
        else:
            self.showMinimized()

    def closeEvent(self, event):
        if self.quitting:
            event.accept()
        else:
            event.ignore()
            self.hide_window()

    def quit_app(self):
        if self.quick_panel:
            self.quick_panel.close()
        if self.items != self.committed:
            self.restore()
            reply = QMessageBox.question(self, "退出 Weather Desk", "退出前保存布局吗？",
                                         QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if reply == QMessageBox.Cancel or (reply == QMessageBox.Save and not self.commit()):
                return
        self.quitting = True
        self.timer.stop()
        self.cancel.set()
        if self.tray:
            self.tray.hide()
        if self.busy:
            self.status.setText("正在结束当前任务…")
        else:
            QApplication.quit()

    def configure(self, section="general"):
        dialog = QDialog(self)
        dialog.setWindowTitle("Weather Desk 设置")
        dialog.setObjectName("preferences")
        dialog.setMinimumSize(760, 560)
        dialog.resize(860, 640)
        layout = QHBoxLayout(dialog)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("settingsSidebar")
        sidebar.setFixedWidth(198)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 20, 12, 14)
        side.setSpacing(12)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon(str(ASSETS / "desk.png")).pixmap(34, 34))
        brand.addWidget(logo)
        brand.addWidget(label("Weather Desk", "title"))
        brand.addStretch()
        side.addLayout(brand)
        side.addSpacing(6)
        navigation = SettingsNavigation()
        side.addWidget(navigation, 1)

        content = QWidget()
        content.setObjectName("settingsContent")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 21, 24, 16)
        content_layout.setSpacing(14)
        stack = QStackedWidget()
        content_layout.addWidget(stack, 1)
        layout.addWidget(sidebar)
        layout.addWidget(content, 1)

        pages = {}
        def page(key, title, subtitle):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.viewport().setAutoFillBackground(False)
            contents = QWidget()
            contents.setObjectName("settingsScrollContents")
            column = QVBoxLayout(contents)
            column.setContentsMargins(2, 5, 10, 12)
            column.setSpacing(14)
            column.addWidget(label(title, "settingsPageTitle"))
            description = label(subtitle, "hint")
            description.setWordWrap(True)
            column.addWidget(description)
            scroll.setWidget(contents)
            pages[key] = stack.count()
            stack.addWidget(scroll)
            return column

        general = page("general", "通用", "管理 Weather Desk 的启动与后台行为。")
        device = page("device", "墨水屏", "设置画面发送和屏幕刷新方式。")
        weather = page("weather", "天气与推送", "配置和风天气服务，以及自动推送频率。")

        def card(parent, title):
            frame = QFrame()
            frame.setObjectName("card")
            parent.addWidget(frame)
            rows = QFormLayout(frame)
            rows.setContentsMargins(18, 15, 18, 15)
            rows.setSpacing(10)
            rows.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            rows.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            rows.addRow(label(title, "heading"))
            return rows

        fields = {}
        preferences = card(general, "启动与后台")
        launch = Switch("登录时启动 Weather Desk")
        launch.setObjectName("launchAtLogin")
        launch.setAccessibleDescription("启用后，登录系统时启动应用并收起编辑器窗口")
        launch.setEnabled(sys.platform in ("win32", "darwin"))
        if not launch.isEnabled():
            launch.setToolTip("登录启动目前支持 Windows 和 macOS")
        launch.setChecked(self.config["launch_at_login"])
        preferences.addRow(launch)
        preferences.addRow(label("启动后可从菜单栏或系统托盘重新打开编辑器。", "hint"))

        appearance = card(general, "外观")
        appearance_hint = label("选择 Weather Desk 的界面明暗模式。", "hint")
        appearance_hint.setWordWrap(True)
        appearance.addRow(appearance_hint)
        appearance_segment = QFrame()
        appearance_segment.setObjectName("settingsSegment")
        appearance_row = QHBoxLayout(appearance_segment)
        appearance_row.setContentsMargins(4, 4, 4, 4)
        appearance_row.setSpacing(4)
        appearance_group = QButtonGroup(dialog)
        appearance_group.setExclusive(True)
        pending_mode = {"value": getattr(QApplication.instance(), "_appearance_mode", "system")}
        appearance_buttons = {}
        for mode, title, symbol in (("system", "跟随系统", "system"),
                                    ("light", "浅色", "sun"),
                                    ("dark", "深色", "moon")):
            control = button(title, lambda mode=mode: pending_mode.update(value=mode),
                             symbol, f"使用{title}外观", "settingsSegmentButton")
            control.setCheckable(True)
            control.setChecked(mode == pending_mode["value"])
            appearance_group.addButton(control)
            appearance_buttons[mode] = control
            appearance_row.addWidget(control, 1)
        appearance.addRow(appearance_segment)
        general.addStretch(1)

        display = card(device, "屏幕刷新")
        partial = Switch("智能局部刷新")
        partial.setObjectName("partialRefresh")
        partial.setChecked(self.config["partial_refresh"])
        partial.setAccessibleDescription("仅适用于 HW-75 B 版扩展，其他版本请保持关闭")
        display.addRow(partial)
        display.addRow(label("仅适用于 B 版扩展（hw75_dynamic@B-zmk）。", "hint"))
        hint = label(f"首帧全刷，之后只刷新变化区域。连续局刷 {MAX_PARTIALS} 次后，下次有变化时全刷。"
                     "如有残影，可在「…」菜单中选择「强制全屏刷新」。", "hint")
        hint.setWordWrap(True)
        display.addRow(hint)
        device.addStretch(1)

        form = card(weather, "和风天气 · JWT 认证")
        for k, title, placeholder in (("api_host","API Host","和风天气控制台的专属域名"),
                                      ("developer_id","开发者 ID","控制台设置中以 Q 开头的 ID"),
                                      ("project_id","项目 ID","凭据所属的项目"),
                                      ("credential_id","凭据 ID","与公钥配对的 JWT 凭据"),
                                      ("location","位置","城市名、城市代码或经度,纬度")):
            field = QLineEdit(self.config[k])
            field.setPlaceholderText(placeholder)
            form.addRow(title, field)
            fields[k] = field
        row = QHBoxLayout()
        path = fields["private_key_path"] = QLineEdit(self.config["private_key_path"])
        path.setPlaceholderText("选择本机 Ed25519 私钥文件")
        choose = QPushButton("选择…")

        def browse():
            filename = QFileDialog.getOpenFileName(dialog, "选择 Ed25519 私钥", path.text(),
                                                   "PEM (*.pem);;所有文件 (*)")[0]
            if filename:
                path.setText(filename)

        choose.clicked.connect(browse)
        row.addWidget(path)
        row.addWidget(choose)
        form.addRow("私钥文件", row)
        form.addRow(label("只保存私钥路径，每次获取天气时在本机签名。"))
        delivery = card(weather, "定时推送")
        minutes = QSpinBox()
        minutes.setRange(1, 1440)
        minutes.setSuffix(" 分钟")
        minutes.setValue(self.config["minutes"])
        delivery.addRow("推送间隔", interval_controls(minutes))
        weather.addStretch(1)

        page_buttons = QHBoxLayout()
        page_buttons.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Save).setObjectName("accent")
        buttons.button(QDialogButtonBox.Save).setDefault(True)
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        page_buttons.addWidget(buttons)
        content_layout.addLayout(page_buttons)
        navigation.currentRowChanged.connect(stack.setCurrentIndex)
        navigation.setCurrentRow(pages.get(section, 0))
        dialog.finished.connect(dialog.deleteLater)
        if dialog.exec():
            config = {k:v.text().strip() for k,v in fields.items()}
            config["minutes"] = minutes.value()
            config["launch_at_login"] = launch.isChecked()
            config["partial_refresh"] = partial.isChecked()
            set_theme_mode(QApplication.instance(), pending_mode["value"])
            startup_changed = config["launch_at_login"] != self.config["launch_at_login"]
            try:
                if startup_changed:
                    set_startup(config["launch_at_login"])
                save(self.config_path, config)
            except OSError:
                if startup_changed:
                    try:
                        set_startup(self.config["launch_at_login"])
                    except OSError:
                        pass
                self.status.setText("无法保存设置，请检查文件权限")
                return
            self.cancel.set()
            if config["partial_refresh"] != self.config["partial_refresh"]:
                self.refresh_state = RefreshState() if config["partial_refresh"] else None
                self.full_refresh.setVisible(self.refresh_state is not None)
            if any(config[k] != self.config[k] for k in WEATHER_FIELDS):
                self.weather = None
                self.source.setText("尚未获取实况")
            self.config = config
            self.sync()
            self.layout_saved()
            self.update_timer_label()
            self.status.setText("设置已保存")

    def set_theme_mode(self, mode):
        set_theme_mode(QApplication.instance(), mode)

    def update_appearance_menu(self):
        mode = getattr(QApplication.instance(), "_appearance_mode", "system")
        for key, action in self.appearance_actions.items():
            action.setChecked(key == mode)

    def ready(self):
        return all(self.config[k] for k in WEATHER_FIELDS)

    def update_timer_label(self):
        active = self.timer.isActive()
        title = "停止定时推送" if active else "开启定时推送"
        self.auto_button.setText(title)
        set_symbol(self.auto_button, "pause" if active else "play")
        if self.timer_action:
            self.timer_action.setText(title)
        self.auto_info.setText(("运行中" if active else "已暂停") + f" · 每 {self.config['minutes']} 分钟\n定时推送使用已保存的布局")
        self.timer.setInterval(self.config["minutes"] * 60000)
        if self.quick_panel and self.quick_panel.isVisible():
            self.quick_panel.refresh()

    def layout_saved(self):
        self.boundary = schedule_key(self.committed, self.weather, clock_now(self.weather))
        if self.timer.isActive():
            self.cancel.set()
            if not any(i["visible"] for i in self.committed) or (needs_weather(self.committed) and not self.ready()):
                self.timer.stop()
                self.update_timer_label()

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
            self.cancel.set()
            self.status.setText("已停止定时推送")
        else:
            if not any(i["visible"] for i in self.committed):
                self.restore()
                self.status.setText("请先保存包含可见图层的布局")
                return
            if needs_weather(self.committed) and not self.ready():
                self.restore()
                self.status.setText("请先设置天气服务，再开启定时推送")
                self.configure("weather")
                return
            self.boundary = schedule_key(self.committed, self.weather, clock_now(self.weather))
            self.timer.start()
            self.status.setText("定时推送已开启，时段变化时也会刷新")
        self.update_timer_label()

    def background(self):
        if self.timer.isActive() and not self.busy:
            self.run_job("auto")

    def run_job(self, action, *, force_full=False):
        if action == "push" and self.simulated is not None:
            self.status.setText("请先回到现在，再推送画面")
            return
        if self.busy or self.quitting:
            self.status.setText("正在处理上一次请求")
            return
        items = deepcopy(self.committed if action == "auto" else self.items)
        if action != "weather" and not any(i["visible"] for i in items):
            self.status.setText("请先添加可见图层")
            return
        if action == "push" and needs_weather(items) and not self.weather:
            self.status.setText("当前为示例天气，请先获取实况再推送")
            return
        fetch = action == "weather" or (action == "auto" and needs_weather(items))
        if fetch and not self.ready():
            self.status.setText("请先配置天气服务")
            if action != "auto":
                self.configure("weather")
            return
        self.busy = True
        self.cancel = cancel = threading.Event()
        config = self.config.copy()
        refresh_state = self.refresh_state
        frame = self.preview.copy() if action == "push" else None
        self.status.setText("正在获取天气…" if fetch else "正在推送画面…")

        def work():
            result = None
            message = "天气已更新" if action == "weather" else "推送已取消"
            try:
                if fetch:
                    result = fetch_weather(config)
                if action != "weather" and not cancel.is_set():
                    output = frame if frame is not None else render_display(items, result)
                    if output.getextrema() == (255, 255):
                        raise ValueError("当前时段画面为空，已跳过推送")
                    if not cancel.is_set():
                        message = send_image(output, state=refresh_state, force_full=force_full)
            except (ValueError, RuntimeError) as error:
                message = str(error)
            except Exception:
                message = "任务失败，请检查 USB 连接、系统权限及网络"
            self.completed.emit((result, message))

        threading.Thread(target=work, daemon=True).start()

    def done(self, job):
        self.busy = False
        if self.quitting:
            QApplication.quit()
            return
        if self.cancel.is_set():
            return
        data, message = job
        if data:
            self.weather = data
            self.boundary = schedule_key(self.committed, data, clock_now(data))
            self.source.setText(f"{data['city']}  {data['text_now']}  {data['temp_now']} °C   ·   {datetime.now():%H:%M} 更新")
            self.source.setToolTip(data["location_id"])
            self.sync()
        if message.startswith("已发送到") or "画面未变化" in message:
            self.last_device_status = "已连接"
        elif "未找到 HW-75" in message or "设备未响应" in message:
            self.last_device_status = "未连接"
        self.status.setText(message)
        if self.tray:
            self.tray.setToolTip("Weather Desk · " + message)
        if self.quick_panel and self.quick_panel.isVisible():
            self.quick_panel.refresh()


THEME_MODES = ("system", "light", "dark")


def theme_scheme(app):
    mode = getattr(app, "_appearance_mode", "system")
    if mode == "dark":
        return Qt.ColorScheme.Dark
    if mode == "light":
        return Qt.ColorScheme.Light
    return app.styleHints().colorScheme()


def apply_theme(app, scheme=None):
    if scheme is not None:
        # Explicit calls remain the compatibility API used by tests and plugins.
        # They represent a direct theme application and resume system tracking.
        app._appearance_mode = "system"
    set_appearance(app, scheme if scheme is not None else theme_scheme(app))
    for window in app.topLevelWidgets():
        if isinstance(window, Editor):
            window.update_theme()
        elif isinstance(window, QuickPanel):
            window.update_theme()


def set_theme_mode(app, mode):
    mode = mode if mode in THEME_MODES else "system"
    app._appearance_mode = mode
    QSettings("HellSakura", "WeatherDesk").setValue("appearance", mode)
    apply_theme(app)
    for window in app.topLevelWidgets():
        if isinstance(window, Desk):
            window.update_appearance_menu()


def application():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Weather Desk")
    app.setOrganizationName("HellSakura")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")

    stored = QSettings("HellSakura", "WeatherDesk").value("appearance", "system")
    app._appearance_mode = stored if stored in THEME_MODES else "system"
    hints = app.styleHints()
    apply_theme(app)
    if not hasattr(app, "_weatherdesk_theme_listener"):
        listener = lambda scheme: apply_theme(app, scheme) if app._appearance_mode == "system" else None
        hints.colorSchemeChanged.connect(listener, Qt.QueuedConnection)
        app._weatherdesk_theme_listener = listener
    if not hasattr(app, "menu_style"):
        app.menu_style = MenuStyle(app)
        app.installEventFilter(app.menu_style)
    # On macOS the application icon replaces the bundle's Dock icon at launch.
    if sys.platform == "darwin":
        logo = QIcon(str(ASSETS / "desk-dock.png"))
    else:
        logo = QIcon(str(ASSETS / "desk.png"))
        logo.addFile(str(ASSETS / "desk-small.png"))
    app.setWindowIcon(logo)
    return app


def main():
    app = application()
    if "--smoke-test" in sys.argv:
        with TemporaryDirectory() as path:
            window = Desk(Path(path), tray=False)
            window.show()
            from .renderer import day_night
            window.replace(day_night())
            window.preview_at(1100)
            app.processEvents()
            if window.preview.size != (128, 296) or window.grab().isNull():
                raise RuntimeError("无法显示画布")
            window.quitting = True
            window.close()
            return
    window = Desk(data_root())
    if "--background" not in sys.argv or not window.tray or not window.tray.isVisible():
        window.show()
    app.exec()
