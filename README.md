<p align="center"><img src="img/desk.png" width="88" alt="Weather Desk"></p>

<h1 align="center">Weather Desk</h1>

<p align="center">适用于瀚文 HW-75 <strong>128 × 296 黑白墨水屏</strong>的桌面卡片编辑器与推送工具。</p>

<p align="center">
  <a href="https://github.com/HellSakura/UpdateWeather/releases/latest"><img alt="最新发行版" src="https://img.shields.io/github/v/release/HellSakura/UpdateWeather?style=flat-square&amp;logo=github"></a>
  <a href="https://github.com/HellSakura/UpdateWeather/actions/workflows/main.yml"><img alt="main 开发版构建状态" src="https://img.shields.io/github/actions/workflow/status/HellSakura/UpdateWeather/main.yml?branch=main&amp;style=flat-square&amp;logo=githubactions&amp;logoColor=white"></a>
  <a href="https://github.com/HellSakura/UpdateWeather/releases"><img alt="历代发行版累计下载量" src="https://img.shields.io/github/downloads/HellSakura/UpdateWeather/total?style=flat-square&amp;color=3857da"></a>
  <a href="https://www.python.org/"><img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&amp;logo=python&amp;logoColor=white"></a>
</p>

<p align="center">
  <a href="https://github.com/HellSakura/UpdateWeather/releases">下载发行版</a> ·
  <a href="#快速上手">快速上手</a> ·
  <a href="docs/roadmap.md">后续计划</a>
</p>

![昼夜模板的三种信息栏，依次为三日预报、月历和备忘](docs/periods.png)

## 安装

前往 [Releases](https://github.com/HellSakura/UpdateWeather/releases) 下载对应平台的 `WeatherDesk-` 压缩包（桌面版已内置运行环境，无需单独安装 Python）：

| 系统平台 | 文件名后缀 | 运行方式 |
| --- | --- | --- |
| Windows (x64) | `windows-x64.zip` | 完整解压后运行 `WeatherDesk/WeatherDesk.exe` |
| macOS (Apple Silicon) | `macos-arm64.zip` | 解压后将 `WeatherDesk.app` 拖入「应用程序」 |
| macOS (Intel) | `macos-x64.zip` | 解压后将 `WeatherDesk.app` 拖入「应用程序」 |

> **说明**：macOS 版本暂未经过 Apple 开发者签名与公证，首次打开如遇系统拦截，请在「系统设置 → 隐私与安全性」中允许运行。
>
> **文件校验**：对比同一发行版下的 `SHA256SUMS.txt` 校验完整性：
> - macOS：`shasum -a 256 文件名.zip`
> - Windows PowerShell：`Get-FileHash 文件名.zip`

## 快速上手

![编辑器与图层属性](docs/editor.png)

1. **新建画布**：选择内置的「经典天气」模板，或通过顶部「模板 → 空白画布」从零开始。点击左上角「添加」插入文字、图片、日期、时钟或天气组件。
2. **定位与缩放**：拖动图层调整位置，拖拽四角控制点进行缩放。靠近画布中线时默认触发吸附，按住 `Alt`（macOS 为 `Option`）可临时禁用吸附；使用方向键可按 `1 px` 微调，配合 `Shift` 键可按 `10 px` 步进。
3. **属性与渲染**：在右侧面板设置精确坐标、尺寸、水平对齐、宽高比锁定、显示条件及反色效果。
4. **图层层级**：左侧图层列表按**自上而下**的优先级渲染。文字和天气图标默认透明背景，图片或开启反色的区域会遮挡下方图层。
5. **保存多个布局**：顶部布局菜单可另存、复制、重命名、删除并快速切换多份画布。切换时会提示如何处理未保存的修改，定时推送始终使用当前选中布局的已保存版本。
6. **导入与导出**：点击右上角「…」菜单，可导出原始分辨率（128 × 296）黑白 PNG，或导出包含内嵌图像数据的 `.json` 布局文件用于备份与分享（导出文件不包含任何 API 密钥或私钥信息）。

### 昼夜模板

![昼夜模板](docs/day-night.png)

通过「模板 → 昼夜」加载动态模板，拖动底部滑块可预览全天不同时段的界面状态（手动推送前请点击「回到现在」恢复实时状态，定时推送不受预览滑块影响）。

- **昼夜切换策略**：在画布上方选择「固定 06–18 时」「日出日落」或「预报 07–19 时」。若天气接口返回了目标城市时区，程序将按当地时间为准；选择「日出日落」但缺少日出日落数据时，自动回退至固定时段切换。

  | 时段 | 大图标数据源 | 小图标数据源 |
  | --- | --- | --- |
  | 凌晨 | 当前实况 | 今早预报 |
  | 白天 | 今天白天 | 今晚预报 |
  | 夜间 | 今晚预报 | 明早预报 |

- **高级排版功能**：
  - **移动编组**：在「设置移动编组」中为多个图层指定相同组名即可联动拖拽；清空组名解除编组。
  - **底部信息栏**：支持切换从当天起算的三日预报、像素月历或自定义备忘（备忘文本随布局一并导出）。
  - **动态字段**：在自定义文字或备忘中点击「插入动态字段」，支持变量占位符（如 `{city} {weather} {temp_now}°`）。
  - **显示条件**：支持按昼夜、星期、特定时段或天气状况控制图层显隐。时段区间为左闭右开 `[起, 止)` 且支持跨午夜，起止时间一致代表全天显示。

### 字体渲染规则

内置 [缝合像素 (Fusion Pixel)](https://github.com/TakWolf/fusion-pixel-font) 10 px 与 [方舟像素 (Ark Pixel)](https://github.com/TakWolf/ark-pixel-font) 12 px 两套字体。渲染时若当前字体存在缺字，且另一套字体能完整覆盖整段文本，程序将自动回退至另一套字体。

## 配置天气与推送

![天气与后台设置](docs/settings.png)

若卡片仅包含日期、时钟、静态文字或图片，可直接连接设备推送。如需接入实时天气与预报，请先参考[和风天气认证指南](https://dev.qweather.com/docs/configuration/authentication/)生成 Ed25519 密钥对并创建凭据。

1. 打开「天气与设备 → 设置」，填入专属 **API Host**、**开发者 ID**、**项目 ID** 与 **JWT 凭据 ID**。
2. 选择与已上传公钥配对的 **Ed25519 私钥文件**（仅支持未加密的 `.pem` 格式）。
3. 在「位置」栏填写城市名称、城市 ID 或 `经度,纬度` 坐标。保存后点击「获取天气」确认匹配结果；若存在重名城市，建议改用城市 ID 或经纬度。

> **鉴权与查询机制**：程序在本地动态签发有效期 5 分钟的 JWT。输入城市名或 ID 时，将通过 GeoAPI 检索首个匹配地点的经纬度后再拉取实况与逐日预报；直接填写经纬度坐标可跳过地理编码查询。

### 推送模式说明

| 推送模式 | 生效布局 | 触发时机与刷新逻辑 |
| --- | --- | --- |
| **推送到屏幕** | 当前画布（含未保存修改） | 点击后立即下发（注：画布中的示例天气仅作排版预览） |
| **定时推送** | 最近一次保存的布局 | 默认每 30 分钟刷新（可设 `1`–`1440` 分钟），首次推送于一个周期后执行 |

- **条件触发刷新**：后台每 1 分钟轮询一次时段与显示条件，当条件状态发生变更时会触发额外刷新并重置定时周期。
- **异常处理**：网络请求失败、接口报错或当前无任何可见图层时，设备屏幕将保持原有画面不变。
- **登录时启动**：在「设置 → 通用」启用后，系统登录时 Weather Desk 会在后台启动，可从菜单栏或系统托盘重新打开编辑器。支持 Windows 和 macOS。
- **快捷面板**　单击 macOS 菜单栏或 Windows 系统托盘中的 Weather Desk 图标，即可预览墨水屏画面、切换布局、刷新天气、立即推送或启停定时推送。
- **界面外观**　在「设置 → 通用 → 外观」、快捷面板或托盘图标的右键菜单中选择「跟随系统」「浅色」或「深色」。应用会记住选择，墨水屏预览始终保持黑白。
- **智能局部刷新**：在「设置 → 通用 → 墨水屏」手动启用，仅适用于安装 `hw75_dynamic@B-zmk` 的 HW-75 B 版扩展。首次连接和大面积变化使用全屏刷新，其余只发送变化区域；连续 20 次局刷后，下次有变化时全刷。可在「… → 强制全屏刷新」立即重置残影。该选项默认关闭，A 版请保持关闭。

### 本地数据目录

Weather Desk 将外观偏好保存在系统设置中，其他设置保存在 `settings.json`，当前布局兼容保存在 `layout.json`，多布局列表与各自内容保存在 `layouts.json`。只有设置文件记录私钥路径，导出的布局不包含私钥路径或令牌。

- **Windows** `%APPDATA%\WeatherDesk`
- **macOS** `~/Library/Application Support/WeatherDesk`

从 [UpdateWeather 1.x 归档版](https://github.com/HellSakura/UpdateWeather/tree/archive/main-2026-12-15) 迁移时，可在首次保存设置前将旧版 `config.ini` 放入上述目录。启动时若尚无 `settings.json`，应用会读取位置和 API Host，忽略旧 API Key。天气服务需重新配置 JWT 凭据。

## 本地开发与构建

环境要求 **Python 3.11**。在项目根目录创建并激活虚拟环境后安装依赖：

```sh
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

python -m pip install -r requirements.txt
python main.py
```

- **图标生成**：应用图标与菜单栏图标的 SVG 源文件位于 `design/` 目录（[weather-desk.svg](design/weather-desk.svg)、[menu.svg](design/menu.svg)），修改后可执行 `python design/build_icons.py` 重新生成图标资源及[深浅背景预览图](docs/logo.png)。

## 开源许可

本项目基于 [MIT License](LICENSE) 开源。随发行版分发的字体文件分别遵循 [Fusion Pixel 许可](img/Fusion-Pixel-LICENSE-OFL.txt) 与 [Ark Pixel 许可](img/Ark-Pixel-OFL.txt)。
