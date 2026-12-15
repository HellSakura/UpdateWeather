<p align="center"><img src="img/desk.png" width="88" alt="Weather Desk"></p>

<h1 align="center">Weather Desk</h1>

<p align="center">为瀚文 HW-75 的 <strong>128 × 296 黑白墨水屏</strong> 设计一张自己的桌面卡片。</p>

<p align="center">
  <a href="https://github.com/HellSakura/UpdateWeather/releases/latest"><img alt="最新发行版" src="https://img.shields.io/github/v/release/HellSakura/UpdateWeather?style=flat-square&amp;logo=github"></a>
  <a href="https://github.com/HellSakura/UpdateWeather/actions/workflows/main.yml"><img alt="GitHub Actions 构建状态" src="https://img.shields.io/github/actions/workflow/status/HellSakura/UpdateWeather/main.yml?style=flat-square&amp;logo=githubactions&amp;logoColor=white"></a>
  <a href="https://github.com/HellSakura/UpdateWeather/releases"><img alt="历代发行版累计下载量" src="https://img.shields.io/github/downloads/HellSakura/UpdateWeather/total?style=flat-square&amp;color=3857da"></a>
  <a href="https://www.python.org/"><img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&amp;logo=python&amp;logoColor=white"></a>
</p>

<p align="center">
  <a href="https://github.com/HellSakura/UpdateWeather/releases">下载发行版</a> ·
  <a href="#第一次使用">第一次使用</a> ·
  <a href="docs/roadmap.md">后续计划</a>
</p>

![昼夜模板的三种信息栏，依次为三日预报、月历和备忘](docs/periods.png)

## 下载与启动

在 [Releases](https://github.com/HellSakura/UpdateWeather/releases) 中找到以 `WeatherDesk-` 开头的压缩包，按下表选择适合电脑的版本。桌面版已包含运行环境，无需另装 Python。若只看到 `UpdateWeather.zip`，该版本使用的是早期脚本。

| 电脑 | 文件名后缀 | 启动方式 |
| --- | --- | --- |
| Windows x64 | `windows-x64.zip` | 完整解压后打开 `WeatherDesk/WeatherDesk.exe` |
| Mac · Apple 芯片 | `macos-arm64.zip` | 解压后将 `WeatherDesk.app` 移到「应用程序」 |
| Mac · Intel | `macos-x64.zip` | 解压后将 `WeatherDesk.app` 移到「应用程序」 |

macOS 版尚未经过 Apple 开发者发布签名和公证。校验下载文件时，在 macOS 终端运行 `shasum -a 256 文件名.zip`，或在 Windows PowerShell 运行 `Get-FileHash 文件名.zip`，将结果与同一发行版的 `SHA256SUMS.txt` 对照。

## 第一次使用

![编辑器与图层属性](docs/editor.png)

1. **选择起点。** 在经典天气模板上编辑，或从「模板」菜单选择「空白画布」。点击左上角的「添加」，插入文字、图片、日期、时钟或天气组件。
2. **调整位置。** 拖动图层移动，拖动四角缩放。靠近画布中线时会自动吸附，按住 Alt 或 Option 可暂时关闭吸附。方向键每次移动 1 像素，按住 Shift 每次移动 10 像素。
3. **微调属性。** 在右侧输入坐标和尺寸，设置水平对齐、宽高比锁定、显示条件和反色。
4. **整理图层。** 左侧列表中越靠上的图层，显示时越靠前。文字和天气图案的白底透明，图片和反色区域会覆盖下方内容。图层重叠时，可直接在列表中选中它们。
5. **保存布局。** 点击「保存布局」，下次启动和定时推送都会使用这份布局。
6. **导出作品。** 从右上角「…」菜单导出原尺寸黑白 PNG，或导出可继续编辑的 JSON。JSON 内嵌处理后的图片，不含天气密钥。

## 昼夜模板

打开「模板 → 昼夜」，拖动底部滑块预览一天中不同时间的画面。实况天气和湿度保留最近一次获取的数值。预览时可以导出 PNG，手动推送前请先点击「回到现在」。定时推送不受预览时间影响。

![昼夜模板](docs/day-night.png)

在画布上方选择「固定 06–18 时」「日出日落」或「预报 07–19 时」。天气数据提供城市时区时，应用按当地时间切换。选择「日出日落」但缺少日出或日落时间时，应用改用固定时段。

| 时段 | 大图标 | 小图标 |
| --- | --- | --- |
| 凌晨 | 当前实况 | 今早 |
| 白天 | 今天白天 | 今晚 |
| 夜间 | 今晚 | 明早 |

- **移动编组。** 在「设置移动编组」中为多个图层填写同一个组名，即可一起移动。清空组名可解除编组。
- **日期布局。** 若旧版「日期」编组仍包含年、月、日和星期四层，可选「模板 → 仅替换日期四宫格」，保留其他图层。
- **底部信息栏。** 可切换从今天开始的三日预报、像素月历或备忘。备忘内容随布局一起导出。
- **动态文字。** 在自定义文字或备忘里点「插入动态字段」，例如用 `{city} {weather} {temp_now}°` 显示城市、天气和气温。
- **显示条件。** 每个图层可按昼夜、星期、时段或天气设置一项条件。指定时段包含起点、不含终点，支持跨午夜。起止相同代表全天。

## 像素字体

选中白天天气、夜间天气、自定义文字或时钟后，可在右侧选择 [缝合像素](https://github.com/TakWolf/fusion-pixel-font) 10 px 或 [方舟像素](https://github.com/TakWolf/ark-pixel-font) 12 px。天气描述会居中排版，长文本自动换行。如果当前字体缺字，而另一套字体能完整显示整段文字，应用会自动切换字体。

## JWT 认证与推送设置

![天气与后台设置](docs/settings.png)

仅使用日期、时钟、静态文字和图片时，可以直接推送。需要天气数据时，先按[和风天气认证指南](https://dev.qweather.com/docs/configuration/authentication/)创建 JWT 凭据，再完成以下设置。

1. 打开「天气与设备 → 设置」，填写专属 API Host、开发者 ID、项目 ID 和 JWT 凭据 ID。
2. 选择与已上传公钥配对的 Ed25519 私钥文件。应用支持未加密的 PEM 文件。
3. 在「位置」中输入城市名、城市代码或 `经度,纬度`。保存后点击「获取天气」，核对城市。遇到重名城市时，可以改用城市代码或坐标。

应用在本机签发有效期为 5 分钟的 JWT。输入城市名或代码时，应用通过 GeoAPI 获取首个匹配地点的坐标，再查询天气实况和逐日预报。直接输入坐标会跳过地点查询。

| 推送方式 | 使用的布局 | 何时刷新 |
| --- | --- | --- |
| 推送到屏幕 | 当前画布，包含未保存的修改 | 点击后立即推送。示例天气仅供预览 |
| 开启定时推送 | 最近保存的布局 | 默认每 30 分钟，可设为 1 至 1440 分钟 |

首次常规定时推送在一个间隔后执行。应用还会每分钟检查时段和定时显示条件。发生变化时会额外刷新并重新计时。获取天气失败或没有可见内容时，屏幕保留原画面。

设置和布局分别保存在 `settings.json` 和 `layout.json` 中。应用只记录私钥的文件路径，导出的布局不包含私钥或令牌。迁移旧设置时会保留位置和主机，忽略旧 API Key。

- Windows 使用 `%APPDATA%\WeatherDesk`
- macOS 使用 `~/Library/Application Support/WeatherDesk`

## 从源码运行

推荐使用 Python 3.11。在项目根目录执行 `python -m venv .venv`。Windows PowerShell 使用 `.\.venv\Scripts\Activate.ps1` 激活环境，macOS 使用 `source .venv/bin/activate`。然后运行以下命令。

```sh
python -m pip install -r requirements.txt
python main.py
```

旧脚本仍使用原有认证方式。运行旧脚本时，请单独创建虚拟环境并安装 `requirements-legacy.txt`，避免两个 HID 库的同名模块冲突。

[应用图标](design/weather-desk.svg)和[菜单栏图标](design/menu.svg)的矢量原稿保存在 `design`。运行 `python design/build_icons.py` 可重新生成图标和[深浅背景预览](docs/logo.png)。

## 许可

项目采用 [MIT 许可](LICENSE)。随应用分发的两套字体分别附有 [Fusion Pixel 许可](img/Fusion-Pixel-LICENSE-OFL.txt) 和 [Ark Pixel 许可](img/Ark-Pixel-OFL.txt)。
