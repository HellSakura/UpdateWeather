from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QKeySequence, QShortcut, QIcon, QImage, QPixmap, QPalette
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QPushButton,
    QListWidget, QListWidgetItem, QLineEdit, QSpinBox, QMenu, QFileDialog, QDialog, QDialogButtonBox,
    QInputDialog, QMessageBox,
)

from .canvas import Canvas, bitmap, move_group
from .renderer import (ASSETS, CATALOG, SAMPLE, WIDTH, HEIGHT, layer, classic, constrain,
                       render_display, picture, FONTS, resize)
from .storage import (load_layout, load_layout_library, new_layout, save)
from .style import Choice, Switch, icon, set_symbol
from .renderer import date_header, day_night
from .dynamic import (DATES, METRICS, MODES, FORMATS, PANELS, RULES, clock_now,
                      requires_weather, shown, today_data, expand)
from PySide6.QtWidgets import QSlider, QTimeEdit, QScrollArea
from PySide6.QtCore import QTime


def label(text, style="hint"):
    result = QLabel(text)
    result.setObjectName(style)
    return result


def button(text, action=None, symbol=None, tip=None, style=""):
    b = QPushButton(text)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.TabFocus)
    if symbol:
        set_symbol(b, symbol)
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    if action:
        b.clicked.connect(lambda: action())
    return b


def panel(parent, vertical=False, padding=0, spacing=8, width=0, name="paper"):
    widget = QWidget()
    widget.setObjectName(name)
    if width:
        widget.setFixedWidth(width)
    layout = (QVBoxLayout if vertical else QHBoxLayout)(widget)
    layout.setContentsMargins(*((padding,)*4 if isinstance(padding, int) else padding))
    layout.setSpacing(spacing)
    parent.addWidget(widget)
    return layout


def rule(layout):
    line = QFrame()
    line.setObjectName("rule")
    line.setFixedHeight(1)
    layout.addWidget(line)


def name(item):
    if item["kind"] == "panel":
        return PANELS[item["panel"]]
    return item.get("text") or CATALOG[item["kind"]][0]


def needs_weather(items):
    return any(i["visible"] and requires_weather(i) for i in items)


class Editor(QWidget):
    saved = Signal()
    settings_requested = Signal()
    weather_settings_requested = Signal()
    refresh_requested = Signal()
    push_requested = Signal()
    timer_requested = Signal()
    hide_requested = Signal()
    quit_requested = Signal()

    def __init__(self, root):
        super().__init__()
        self.setObjectName("shell")
        self.setWindowTitle("Weather Desk")
        self.resize(1120, 842)
        self.setMinimumSize(880, 680)
        self.path = root / "layout.json"
        self.library_path = root / "layouts.json"
        self.items = classic()
        self.library = None
        error = ""
        if self.library_path.exists():
            try:
                self.library = load_layout_library(self.library_path)
                active = next(item for item in self.library["layouts"] if item["id"] == self.library["active"])
                self.items = deepcopy(active["items"])
            except (OSError, ValueError, TypeError, KeyError, RecursionError, StopIteration):
                error = "自定义布局读取失败，已尝试打开最近保存的布局。"
        if self.library is None and self.path.exists():
            try:
                self.items = load_layout(self.path)
            except (OSError, ValueError, TypeError, KeyError, RecursionError):
                error = "布局读取失败，已打开默认模板。保存会覆盖旧文件。"
        if self.library is None:
            self.library = {"active": "default", "layouts": [new_layout("我的布局", self.items, "default")]}
        self.active_layout_id = self.library["active"]
        self.committed = deepcopy(self.items)
        self.index = next((i for i, obj in enumerate(self.items) if obj["kind"] == "day_icon"), len(self.items)-1)
        self.undo_stack, self.redo_stack = [], []
        self.weather = None
        self.pending = None
        self.simulated = None
        self.build()
        self.shortcuts()
        self.sync()
        self.status.setText(error or "拖动图层移动，拖动四角缩放")

    def update_theme(self):
        for control in self.findChildren(QPushButton):
            symbol = control.property("iconSymbol")
            if symbol:
                set_symbol(control, symbol)
        for row in range(self.layers.count()):
            self.update_layer_icon(self.layers.item(row))

    def update_layer_icon(self, entry):
        # Recolor only the sidebar, without rendering or changing the display image.
        mask = entry.data(Qt.UserRole)
        if mask is None:
            entry.setIcon(icon("hidden"))
            return
        image = QImage(mask.size(), QImage.Format_ARGB32_Premultiplied)
        image.fill(self.layers.palette().color(QPalette.Text))
        image.setAlphaChannel(mask)
        image.setDevicePixelRatio(2)
        entry.setIcon(QIcon(QPixmap.fromImage(image)))

    def build(self):
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(1)
        top = panel(box, padding=(20, 13, 20, 13))
        logo = QLabel()
        logo.setPixmap(QIcon(str(ASSETS / "desk.png")).pixmap(34, 34))
        top.addWidget(logo)
        top.addWidget(label("Weather Desk", "title"))
        templates = button("模板 ▾")
        presets = QMenu(templates)
        presets.addAction("昼夜 · Day && Night", lambda: self.replace(day_night()))
        presets.addAction("经典天气", lambda: self.replace(classic()))
        presets.addAction("空白画布", lambda: self.replace([]))
        upgrade = presets.addAction("仅替换日期四宫格", self.replace_date_header)
        presets.aboutToShow.connect(lambda: upgrade.setVisible(bool(self.date_grid())))
        templates.setMenu(presets)
        top.addWidget(templates)
        self.layout_button = button("我的布局 ▾")
        self.layout_button.setMaximumWidth(190)
        self.layout_button.setToolTip("切换已保存的画布，可按地点或使用场景命名")
        self.layout_menu = QMenu(self.layout_button)
        self.layout_menu.aboutToShow.connect(self.populate_layout_menu)
        self.layout_button.setMenu(self.layout_menu)
        top.addWidget(self.layout_button)
        top.addSpacing(16)
        self.back = button("", self.undo, "undo", "撤销", "flat")
        self.forward = button("", self.redo, "redo", "重做", "flat")
        top.addWidget(self.back)
        top.addWidget(self.forward)
        top.addStretch()
        self.dirty = label("")
        top.addWidget(self.dirty)
        top.addWidget(button("保存布局", self.commit, "save"))
        self.send_button = button("推送到屏幕", self.push_requested.emit, "send", style="accent")
        top.addWidget(self.send_button)
        top.addWidget(button("", self.settings_requested.emit, "settings", "应用设置", "flat"))
        more = button("", symbol="more", tip="文件和应用", style="flat")
        menu = QMenu(more)
        self.full_refresh = menu.addAction("强制全屏刷新")
        self.full_refresh.setVisible(False)
        for title, action in [("导入布局…", self.open_file), ("导出布局…", self.export), ("导出黑白 PNG…", lambda: self.export(True)),
                              ("收起窗口", self.hide_requested.emit), ("退出 Weather Desk", self.quit_requested.emit)]:
            menu.addAction(title, action)
        more.setMenu(menu)
        top.addWidget(more)
        body = panel(box, spacing=1, name="shell")
        box.setStretch(1, 1)
        left = panel(body, True, (12, 16, 12, 12), width=224)
        head = panel(left, padding=(6, 0, 0, 2))
        self.layer_count = label("图层", "heading")
        head.addWidget(self.layer_count)
        head.addStretch()
        plus = button("添加", symbol="add")
        library = QMenu(plus)
        for title, kinds in (("", ("text","image","line","clock","panel")),
                             ("日期", ("year_month","year","month","day","week","date","weekday")),
                             ("天气", ("primary_icon","secondary_icon","day_icon","night_icon","day_text","night_text")),
                             ("温湿度", ("feels_like","humidity","current_temp","temp_min","temp_max","current_label")),
                             ("装饰", ("wave","wave2"))):
            submenu = library.addMenu(title) if title else library
            for k in kinds:
                submenu.addAction(CATALOG[k][0], lambda checked=False, t=k: self.add(t))
        plus.setMenu(library)
        head.addWidget(plus)
        self.layers = QListWidget()
        self.layers.setIconSize(QSize(32, 24))
        self.layers.setSpacing(1)
        self.layers.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.layers.setTextElideMode(Qt.ElideRight)
        self.layers.currentRowChanged.connect(self.row_selected)
        left.addWidget(self.layers, 1)
        rule(left)
        actions = panel(left, spacing=4)
        self.actions = []
        for sym, tip, fn in (("up", "上移一层", lambda: self.reorder(1)),
                             ("down", "下移一层", lambda: self.reorder(-1)),
                             ("copy", "复制图层", self.duplicate), ("delete", "删除图层", self.remove)):
            b = button("", fn, sym, tip, "flat")
            actions.addWidget(b)
            self.actions.append(b)
        middle = panel(body, True, spacing=0)
        body.setStretch(1, 1)
        bar = panel(middle, padding=(14, 9, 12, 9))
        bar.addWidget(label("128 × 296 px"))
        bar.addStretch()
        self.mode_choice = Choice("昼夜切换规则")
        self.mode_choice.setToolTip("整张画布的昼夜切换规则")
        for key, title in MODES.items():
            self.mode_choice.addItem(title, key)
        self.mode_choice.activated.connect(self.set_mode)
        bar.addWidget(self.mode_choice)
        self.mode = label("示例天气", "sample")
        bar.addWidget(self.mode)
        grid = button("", symbol="grid", tip="切换 8 像素网格", style="flat")
        grid.setCheckable(True)
        grid.toggled.connect(self.grid_changed)
        bar.addWidget(grid)
        self.canvas = Canvas()
        middle.addWidget(self.canvas, 1)
        self.canvas.selected.connect(self.select)
        self.canvas.began.connect(self.begin_drag)
        self.canvas.moved.connect(self.refresh_geometry)
        self.canvas.finished.connect(self.end_drag)
        timeline = panel(middle, padding=(14,6,14,6))
        self.when = label("实时")
        self.when.setMinimumWidth(81)
        timeline.addWidget(self.when)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0,1439)
        self.slider.setAccessibleName("预览时间")
        self.slider.valueChanged.connect(self.preview_at)
        timeline.addWidget(self.slider,1)
        self.live_button = button("回到现在", lambda: self.preview_at(None))
        timeline.addWidget(self.live_button)

        scroll = QScrollArea()
        scroll.setFixedWidth(252)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body.addWidget(scroll)
        container = QWidget()
        container.setObjectName("paper")
        scroll.setWidget(container)
        right = QVBoxLayout(container)
        right.setContentsMargins(15,18,15,14)
        right.setSpacing(9)
        right.addWidget(label("图层属性", "heading"))
        self.title = label("")
        right.addWidget(self.title)
        self.properties = panel(right, True, spacing=8)
        self.variant = Choice("显示格式")
        self.variant.activated.connect(self.set_variant)
        self.properties.addWidget(self.variant)
        self.text = QLineEdit()
        self.text.setPlaceholderText("输入文字")
        self.text.setMaxLength(64)
        self.text.textEdited.connect(lambda value: self.change(text=value))
        self.properties.addWidget(self.text)
        self.insert_token = button("插入动态字段  ▾")
        tokens = QMenu(self.insert_token)
        for title, fields in (("日期和时间",DATES), ("天气和城市", METRICS)):
            group = tokens.addMenu(title)
            for token, caption in fields.items():
                group.addAction(caption, lambda checked=False, t=token: self.text.insert("{"+t+"}"))
        self.insert_token.setMenu(tokens)
        self.properties.addWidget(self.insert_token)
        self.font_choice = Choice("像素字体")
        for key, (title, _, px) in FONTS.items():
            self.font_choice.addItem(f"{title}   {px} px", key)
        self.font_choice.activated.connect(lambda n: self.change(font=self.font_choice.itemData(n)))
        self.properties.addWidget(self.font_choice)
        fields = QGridLayout()
        self.properties.addLayout(fields)
        self.fields = {}
        for n, (key, prefix) in enumerate(zip("xywh", ("X", "Y", "宽", "高"))):
            spin = QSpinBox()
            spin.setPrefix(prefix + "   ")
            spin.setButtonSymbols(QSpinBox.NoButtons)
            spin.setKeyboardTracking(False)
            spin.valueChanged.connect(lambda v, k=key: self.change(**{k:v}))
            fields.addWidget(spin, n//2, n%2)
            self.fields[key] = spin
        self.lock = Switch("锁定宽高比")
        self.lock.setToolTip("按当前比例缩放，拖动四角或输入宽高均生效")
        self.lock.clicked.connect(self.set_lock)
        self.properties.addWidget(self.lock)
        alignment = panel(self.properties)
        for pos, sym, tip in [(0,"left","靠左"), (1,"center","水平居中"), (2,"right","靠右")]:
            alignment.addWidget(button("", lambda p=pos: self.change(x=(WIDTH-self.current["w"])*p//2), sym, tip))
        options = panel(self.properties)
        self.visible_check = Switch("显示")
        self.invert_check = Switch("反色")
        self.visible_check.clicked.connect(lambda value: self.change(visible=value))
        self.invert_check.clicked.connect(lambda value: self.change(invert=value))
        options.addWidget(self.visible_check)
        options.addWidget(self.invert_check)
        self.rule_choice = Choice("显示条件")
        for key, title in RULES.items():
            self.rule_choice.addItem(title,key)
        self.rule_choice.activated.connect(lambda n:self.change(rule=self.rule_choice.itemData(n)))
        self.properties.addWidget(self.rule_choice)
        hours = panel(self.properties)
        self.times = {}
        for key in ("start","end"):
            edit = QTimeEdit()
            edit.setButtonSymbols(QTimeEdit.NoButtons)
            edit.setAccessibleName("开始时间" if key == "start" else "结束时间")
            edit.setAlignment(Qt.AlignCenter)
            edit.setDisplayFormat("HH:mm")
            edit.timeChanged.connect(lambda v,k=key:self.change(**{k:v.hour()*60+v.minute()}))
            self.times[key] = edit
            hours.addWidget(edit)
        self.hours = hours.parentWidget()
        self.group_button = button("移动编组", self.edit_group)
        self.properties.addWidget(self.group_button)
        right.addStretch()
        rule(right)
        service = panel(right)
        service.addWidget(label("天气与设备", "heading"))
        service.addStretch()
        service.addWidget(button("设置", self.weather_settings_requested.emit, "setup", style="flat"))
        self.source = label("尚未获取实况")
        self.source.setWordWrap(True)
        right.addWidget(self.source)
        right.addWidget(button("获取天气", self.refresh_requested.emit, "refresh"))
        rule(right)
        self.auto_info = label("")
        self.auto_info.setWordWrap(True)
        right.addWidget(self.auto_info)
        self.auto_button = button("开启定时推送", self.timer_requested.emit, "play")
        right.addWidget(self.auto_button)
        footer = panel(box, padding=(17, 5, 17, 5))
        self.status = label("")
        self.status.setMinimumWidth(0)
        footer.addWidget(self.status, 1)
        footer.addWidget(button("后台运行", self.hide_requested.emit, "panel", style="flat"))

    def preview_at(self, minute):
        self.simulated = minute
        self.sync()

    def frame_time(self):
        now = clock_now(self.weather)
        if self.simulated is not None:
            return now.replace(hour=self.simulated//60,minute=self.simulated%60,second=0)
        return now

    def set_mode(self, index):
        before = self.snapshot()
        for obj in self.items:
            obj["mode"] = self.mode_choice.itemData(index)
        self.changed(before)

    def set_variant(self, index):
        field = "panel" if self.current["kind"] == "panel" else "format"
        self.change(**{field:self.variant.itemData(index)})

    def edit_group(self):
        groups = [""] + sorted({i["group"] for i in self.items if i["group"]})
        dialog = QDialog(self)
        dialog.setWindowTitle("移动编组")
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        layout.addWidget(label("同名图层一起移动，留空可解除编组"))
        group = Choice("编组名称")
        group.setEditable(True)
        group.lineEdit().setMaxLength(32)
        group.addItems(groups)
        group.setCurrentText(self.current["group"])
        layout.addWidget(group)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("确定")
        buttons.button(QDialogButtonBox.Ok).setObjectName("accent")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            self.change(group=group.currentText().strip()[:32])
        dialog.deleteLater()

    def shortcuts(self):
        for key, action in (("Ctrl+S", self.commit), ("Ctrl+D", self.duplicate),
                            ("Ctrl+Z", self.undo), ("Ctrl+Shift+Z", self.redo),
                            ("Ctrl+Y", self.redo), ("Ctrl+O", self.open_file)):
            QShortcut(QKeySequence(key), self, activated=action)
        for widget in (self.layers, self.canvas):
            for key, axis, delta in (("Left","x",-1), ("Right","x",1), ("Up","y",-1), ("Down","y",1)):
                for prefix, step in (("",1), ("Shift+",10)):
                    shortcut = QShortcut(QKeySequence(prefix+key), widget)
                    shortcut.setContext(Qt.WidgetShortcut)
                    shortcut.activated.connect(lambda a=axis, d=delta*step: self.nudge(a,d))
            for key in ("Backspace", "Delete"):
                shortcut = QShortcut(QKeySequence(key), widget)
                shortcut.setContext(Qt.WidgetShortcut)
                shortcut.activated.connect(self.remove)

    def grid_changed(self, enabled):
        self.canvas.grid = enabled
        self.canvas.update()

    @property
    def current(self):
        return self.items[self.index] if self.index >= 0 else None

    def snapshot(self):
        return deepcopy(self.items), self.index

    def changed(self, before):
        if before[0] != self.items:
            self.undo_stack.append(before)
            self.undo_stack = self.undo_stack[-80:]
            self.redo_stack.clear()
        self.sync()

    def begin_drag(self):
        self.pending = self.snapshot()

    def end_drag(self):
        if self.pending:
            self.changed(self.pending)
            self.pending = None

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.snapshot())
            self.items, self.index = self.undo_stack.pop()
            self.sync()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.snapshot())
            self.items, self.index = self.redo_stack.pop()
            self.sync()

    def replace(self, items):
        before = self.snapshot()
        self.items, self.index = items, len(items)-1
        self.changed(before)

    def date_grid(self):
        indices = [i for i, item in enumerate(self.items) if item["group"] == "日期"]
        if sorted(self.items[i]["kind"] for i in indices) == ["day", "month", "week", "year"]:
            return indices
        return []

    def replace_date_header(self):
        indices = self.date_grid()
        if not indices:
            return
        before = self.snapshot()
        header = date_header()
        for item in header:
            item["mode"] = self.items[0]["mode"]
        self.index = indices[0]
        self.items = [item for i, item in enumerate(self.items) if i not in indices]
        self.items[self.index:self.index] = header
        self.changed(before)

    def add(self, kind):
        if kind == "image":
            path = QFileDialog.getOpenFileName(self, "选择图片", "", "图片 (*.jpg *.png *.bmp *.jpeg *.webp)")[0]
            if not path:
                return
            try:
                obj = picture(path)
            except Exception:
                self.status.setText("无法打开图片，请选择较小的 PNG 或 JPEG 文件")
                return
        else:
            obj = layer(kind)
        self.insert(obj)
        if kind == "text":
            self.text.setFocus()
            self.text.selectAll()

    def insert(self, obj):
        if self.items:
            obj["mode"] = self.items[0]["mode"]
        if len(self.items) >= 100:
            self.status.setText("画布最多容纳 100 个图层")
            return
        self.replace(self.items+[obj])

    def duplicate(self):
        if self.current:
            item = self.current.copy()
            item["x"] += 4
            item["y"] += 4
            self.insert(constrain(item))

    def remove(self):
        if self.current:
            before = self.snapshot()
            self.items.pop(self.index)
            self.index = min(self.index, len(self.items)-1)
            self.changed(before)

    def reorder(self, delta):
        to = self.index + delta
        if self.current and 0 <= to < len(self.items):
            before = self.snapshot()
            self.items.insert(to, self.items.pop(self.index))
            self.index = to
            self.changed(before)

    def nudge(self, axis, delta):
        if self.current:
            self.change(**{axis:self.current[axis]+delta})

    def set_lock(self, enabled):
        if self.current:
            self.change(aspect=[self.current["w"], self.current["h"]] if enabled else None)

    def change(self, **values):
        if self.current:
            before = self.snapshot()
            if self.current["group"] and ("x" in values or "y" in values):
                move_group(self.items, self.index, values.pop("x", self.current["x"]), values.pop("y", self.current["y"]))
            if "w" in values or "h" in values:
                resize(self.current, values.pop("w", None), values.pop("h", None))
            self.current.update(values)
            constrain(self.current)
            self.changed(before)

    def row_selected(self, row):
        if row >= 0:
            self.select(len(self.items)-1-row)

    def select(self, index):
        self.index = index
        self.sync(False)

    def sync(self, rebuild=True):
        if hasattr(self, "layout_button"):
            self.layout_button.setText(f"{self.active_layout_name()} ▾")
        self.canvas.items, self.canvas.index = self.items, self.index
        now = self.frame_time()
        data = today_data(self.weather or SAMPLE, now)
        self.canvas.active = [shown(i,data,now) for i in self.items]
        self.mode_choice.setEnabled(bool(self.items))
        self.mode_choice.setCurrentIndex(self.mode_choice.findData(self.items[0]["mode"] if self.items else "fixed"))
        self.slider.blockSignals(True)
        self.slider.setValue(now.hour*60+now.minute)
        self.slider.blockSignals(False)
        self.live_button.setEnabled(self.simulated is not None)
        self.send_button.setEnabled(self.simulated is None)
        self.full_refresh.setEnabled(self.simulated is None)
        self.send_button.setToolTip("回到现在后即可推送" if self.simulated is not None else "")
        self.when.setText(("预览  " if self.simulated is not None else "实时  ")+now.strftime("%H:%M"))
        self.layers.blockSignals(True)
        if rebuild:
            self.layers.clear()
            for i, active in zip(reversed(self.items), reversed(self.canvas.active)):
                title = expand(name(i),data,now,i["mode"]) if i["kind"]=="text" else name(i)
                entry = QListWidgetItem(title)
                if active:
                    thumb = render_display([i], self.weather or SAMPLE, now).crop(
                        (i["x"], i["y"], i["x"]+i["w"], i["y"]+i["h"]))
                    mask = bitmap(thumb)
                    # Preserve at least one logical pixel on either axis at 2×.
                    size = mask.size().scaled(60, 44, Qt.KeepAspectRatio).expandedTo(QSize(2, 2))
                    mask = mask.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                    mask.invertPixels()
                    entry.setData(Qt.UserRole, mask)
                self.update_layer_icon(entry)
                entry.setToolTip(name(i))
                self.layers.addItem(entry)
        self.layers.setCurrentRow(len(self.items)-1-self.index if self.current else -1)
        self.layers.blockSignals(False)
        self.layer_count.setText(f"图层  {len(self.items)}")
        self.title.setText(CATALOG[self.current["kind"]][0] if self.current else "点击图层或添加组件")
        self.properties.parentWidget().setEnabled(bool(self.current))
        current = self.current or {}
        self.variant.clear()
        if "panel" in current:
            for key,title in PANELS.items():
                self.variant.addItem(title,key)
            self.variant.setCurrentIndex(self.variant.findData(current["panel"]))
        elif "format" in current:
            for fmt in FORMATS[current["kind"]]:
                self.variant.addItem(expand(fmt,data,now,current["mode"]),fmt)
            self.variant.setCurrentIndex(self.variant.findData(current["format"]))
        self.variant.setVisible(bool(self.variant.count()))
        editing = "text" in current and current.get("panel","memo") == "memo"
        self.text.setVisible(editing)
        self.insert_token.setVisible(editing)
        self.rule_choice.setCurrentIndex(self.rule_choice.findData(current.get("rule","always")))
        self.hours.setVisible(current.get("rule")=="hours")
        for key, edit in self.times.items():
            edit.blockSignals(True)
            edit.setTime(QTime(*divmod(current.get(key,0),60)))
            edit.blockSignals(False)
        self.group_button.setText("编组 · "+current["group"][:9] if current.get("group") else "设置移动编组")
        self.font_choice.setVisible(bool(self.current and "font" in self.current))
        self.lock.setChecked(bool(self.current and self.current["aspect"]))
        if self.current and "font" in self.current:
            self.font_choice.setCurrentIndex(self.font_choice.findData(self.current["font"]))
        if self.current:
            if self.text.text() != self.current.get("text",""):
                self.text.setText(self.current.get("text",""))
            self.visible_check.setChecked(self.current["visible"])
            self.invert_check.setChecked(self.current["invert"])
        for b in self.actions:
            b.setEnabled(bool(self.current))
        self.actions[0].setEnabled(0 <= self.index < len(self.items)-1)
        self.actions[1].setEnabled(self.index > 0)
        self.back.setEnabled(bool(self.undo_stack))
        self.forward.setEnabled(bool(self.redo_stack))
        self.dirty.setText("未保存" if self.items != self.committed else "")
        self.mode.setVisible(not self.weather and needs_weather(self.items))
        self.refresh_geometry()

    def refresh_geometry(self):
        if self.current:
            limits = {"x":WIDTH-self.current["w"], "y":HEIGHT-self.current["h"], "w":WIDTH, "h":HEIGHT}
            for k, field in self.fields.items():
                field.blockSignals(True)
                field.setRange(int(k in "wh"), limits[k])
                field.setValue(self.current[k])
                field.blockSignals(False)
        self.preview = render_display(self.items, self.weather or SAMPLE, self.frame_time())
        self.canvas.image = bitmap(self.preview)
        self.canvas.update()

    def commit(self):
        layouts = deepcopy(self.library)
        active = next((item for item in layouts["layouts"] if item["id"] == self.active_layout_id), None)
        if active is None:
            self.status.setText("当前布局不存在，请重新选择布局")
            return False
        active["items"] = deepcopy(self.items)
        layouts["active"] = self.active_layout_id
        try:
            save(self.path, self.items)
            save(self.library_path, layouts)
        except OSError:
            self.status.setText("保存失败，请检查应用数据目录写入权限")
            return False
        self.library = layouts
        self.committed = deepcopy(self.items)
        self.dirty.clear()
        self.status.setText(f"「{self.active_layout_name()}」已保存")
        self.saved.emit()
        return True

    def active_layout(self):
        return next((item for item in self.library["layouts"] if item["id"] == self.active_layout_id), self.library["layouts"][0])

    def active_layout_name(self):
        return self.active_layout()["name"]

    def populate_layout_menu(self):
        self.layout_menu.clear()
        for entry in self.library["layouts"]:
            action = self.layout_menu.addAction(entry["name"])
            action.setCheckable(True)
            action.setChecked(entry["id"] == self.active_layout_id)
            action.triggered.connect(lambda checked=False, layout_id=entry["id"]: self.switch_layout(layout_id))
        self.layout_menu.addSeparator()
        self.layout_menu.addAction("另存为新布局…", self.save_as_layout)
        self.layout_menu.addAction("复制当前布局…", self.duplicate_layout)
        self.layout_menu.addAction("重命名当前布局…", self.rename_layout)
        delete = self.layout_menu.addAction("删除当前布局…", self.delete_layout)
        delete.setEnabled(len(self.library["layouts"]) > 1)

    def confirm_layout_change(self):
        if self.items == self.committed:
            return True
        choice = QMessageBox.question(
            self, "当前布局尚未保存", "切换前要保存当前布局吗？",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if choice == QMessageBox.Save:
            return self.commit()
        return choice == QMessageBox.Discard

    def switch_layout(self, layout_id):
        if layout_id == self.active_layout_id or not self.confirm_layout_change():
            return
        entry = next((item for item in self.library["layouts"] if item["id"] == layout_id), None)
        if entry is None:
            return
        self.active_layout_id = layout_id
        self.library["active"] = layout_id
        self.items = deepcopy(entry["items"])
        self.committed = deepcopy(self.items)
        self.index = next((i for i, obj in enumerate(self.items) if obj["kind"] == "day_icon"), len(self.items)-1)
        self.undo_stack.clear()
        self.redo_stack.clear()
        message = f"已切换到「{entry['name']}」"
        try:
            save(self.library_path, self.library)
            save(self.path, self.items)
        except OSError:
            message = "已切换，但当前布局记录保存失败，请检查应用数据目录权限"
        self.sync()
        self.status.setText(message)
        self.saved.emit()

    def ask_layout_name(self, title, initial="", exclude_id=None):
        value, accepted = QInputDialog.getText(self, title, "布局名称（可按地点或场景命名）", text=initial)
        value = value.strip()
        if not accepted or not value:
            return None
        if len(value) > 40:
            self.status.setText("布局名称最多 40 个字符")
            return None
        if any(item["id"] != exclude_id and item["name"].casefold() == value.casefold()
               for item in self.library["layouts"]):
            self.status.setText("已有同名布局，请换一个名称")
            return None
        return value

    def save_as_layout(self):
        if len(self.library["layouts"]) >= 50:
            self.status.setText("最多可保存 50 个布局")
            return
        title = self.ask_layout_name("另存为新布局")
        if title is None:
            return
        entry = new_layout(title, self.items)
        self.library["layouts"].append(entry)
        self.active_layout_id = entry["id"]
        self.library["active"] = entry["id"]
        self.commit()
        self.sync()

    def duplicate_layout(self):
        title = self.ask_layout_name("复制当前布局", self.active_layout_name() + " 副本")
        if title is None:
            return
        self.save_as_named_layout(title)

    def save_as_named_layout(self, title):
        if len(self.library["layouts"]) >= 50:
            self.status.setText("最多可保存 50 个布局")
            return
        entry = new_layout(title, self.items)
        self.library["layouts"].append(entry)
        self.active_layout_id = entry["id"]
        self.library["active"] = entry["id"]
        self.commit()
        self.sync()

    def rename_layout(self):
        entry = self.active_layout()
        title = self.ask_layout_name("重命名布局", entry["name"], entry["id"])
        if title is None:
            return
        entry["name"] = title
        try:
            save(self.library_path, self.library)
        except OSError:
            self.status.setText("名称保存失败，请检查应用数据目录写入权限")
            return
        self.sync()
        self.status.setText(f"布局已重命名为「{title}」")

    def delete_layout(self):
        if len(self.library["layouts"]) <= 1:
            return
        if not self.confirm_layout_change():
            return
        entry = self.active_layout()
        choice = QMessageBox.question(self, "删除布局", f"确定删除「{entry['name']}」吗？")
        if choice != QMessageBox.Yes:
            return
        self.library["layouts"] = [item for item in self.library["layouts"] if item["id"] != self.active_layout_id]
        replacement = self.library["layouts"][0]
        self.active_layout_id = replacement["id"]
        self.library["active"] = replacement["id"]
        self.items = deepcopy(replacement["items"])
        self.committed = deepcopy(self.items)
        self.index = len(self.items)-1
        self.undo_stack.clear()
        self.redo_stack.clear()
        message = f"已删除「{entry['name']}」"
        try:
            save(self.library_path, self.library)
            save(self.path, self.items)
        except OSError:
            message = "已删除，但布局记录保存失败，请检查应用数据目录权限"
        self.sync()
        self.status.setText(message)
        self.saved.emit()

    def open_file(self):
        path = QFileDialog.getOpenFileName(self, "导入布局", "", "Weather Desk (*.json)")[0]
        if path:
            try:
                self.replace(load_layout(Path(path)))
            except (OSError, ValueError, TypeError, KeyError, RecursionError):
                self.status.setText("无法读取此布局，请选择有效的 Weather Desk 文件")

    def export(self, png=False):
        ext = "png" if png else "json"
        path = QFileDialog.getSaveFileName(self, "导出", "WeatherDesk."+ext, f"*.{ext}")[0]
        if path:
            try:
                if png:
                    self.preview.save(path, "PNG")
                else:
                    save(Path(path), self.items)
                self.status.setText("导出成功")
            except OSError:
                self.status.setText("导出失败，请检查目标文件夹权限")
