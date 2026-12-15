<p align="center"><img src="img/desk.png" width="88" alt="Weather Desk"></p>

# Weather Desk

为瀚文 HW-75 的 **128 × 296 黑白墨水屏** 设计一张自己的桌面卡片。在 Windows 或 macOS 上拖放日期、天气、像素文字、图片和月历，预览一天中不同时间的画面，再通过 USB 推送到屏幕。

[下载发行版](https://github.com/HellSakura/UpdateWeather/releases) · [构建记录](https://github.com/HellSakura/UpdateWeather/actions/workflows/main.yml) · [后续计划](docs/roadmap.md)

![昼夜布局中的三日预报、月历和备忘](docs/periods.png)

## 下载与启动

从 Releases 里选择带有 `WeatherDesk-` 前缀的版本。只有 `UpdateWeather.zip` 的旧版本使用早期脚本。桌面版压缩包已包含运行环境。

| 电脑 | 文件名后缀 | 启动方式 |
| --- | --- | --- |
| Windows x64 | `windows-x64.zip` | 完整解压后打开 `WeatherDesk/WeatherDesk.exe` |
| Mac · Apple 芯片 | `macos-arm64.zip` | 解压后将 `WeatherDesk.app` 移到「应用程序」 |
| Mac · Intel | `macos-x64.zip` | 解压后将 `WeatherDesk.app` 移到「应用程序」 |

macOS 构建尚未经过 Apple 开发者发布签名和公证。需要校验文件时，可将 `shasum -a 256 文件名.zip` 或 PowerShell 的 `Get-FileHash 文件名.zip` 输出与同版本的 `SHA256SUMS.txt` 对照。

## 第一次使用

没有设备或天气凭据也能先试排版。打开「模板 → 昼夜」，拖动底部时间滑块，观察白天、夜间和凌晨的变化。通过右上角「… → 导出黑白 PNG」查看屏幕原尺寸效果。

![编辑器与图层属性](docs/editor.png)

1. 在经典天气模板上编辑，或从右上角的「…」菜单选择「空白画布」。点左上角「添加」，插入文字、图片、直线、时钟、日期、星期、昼夜图标、天气描述、温度或分隔符。
2. 在画布上拖动图层，拖动四角调整尺寸。接近中线时会吸附，按住 Alt 或 Option 可暂时关闭。选中画布或图层列表后，用方向键微调 1 像素，配合 Shift 移动 10 像素。右侧可以精调位置、宽高、水平对齐、显示和反色。
3. 列表上方的图层优先显示。文字和天气图案的白底透明，图片和反色图层会覆盖下方内容。重叠时可直接在列表选中图层。底部按钮可上移、下移、复制或删除。支持 Ctrl 或 Command 配合 Z 撤销、Shift+Z 重做、D 复制和 S 保存。
4. 点击「保存布局」设为下次启动和定时推送使用的布局。「…」菜单可导出原尺寸黑白 PNG 或可再次编辑的 JSON。布局内嵌处理后的图片，不含天气密钥。导入或切换模板后可以撤销。

## 昼夜模板

从顶部「模板 → 昼夜」打开，原布局可用撤销恢复，保存后才替换后台布局。下方滑块模拟同一天中的时间，天气实况和湿度仍取最近一次获取的数据。预览期间可以导出 PNG，手动推送需先点「回到现在」。定时推送始终使用真实时间。

![昼夜模板](docs/day-night.png)

- 画布上方选择固定 06–18 时、日出日落或预报 07–19 时。天气数据包含城市时区偏移时按当地时间计算，缺少日出日落时回退到固定时段。白天大图显示白天，小图显示今晚。入夜后分别显示今晚和明早，凌晨用实况和今早。开启定时推送后，每分钟检查时段或定时显示条件是否变化，变化时额外全刷并重新计时。网络失败、无可见内容时保留原画面。
- 顶部左侧用大号数字显示几号，右侧显示年月和星期。三个图层可以单独切换格式，默认一起移动。右栏「设置移动编组」让同名图层一起移动，清空组名即可解除。
- 旧版昼夜布局保留原样。如果「日期」编组仍包含年、月、日、星期四层，可用「模板 → 仅替换日期四宫格」把它们换成新版顶部日期，其他图层保留。可撤销，保存后才生效。
- 选中底部信息栏可切换今天起三日预报、像素月历或备忘。备忘内容随布局导出。
- 在自定义文字或备忘中用「插入动态字段」组合文字，例如 `{city} {weather} {temp_now}°`。每个图层可选一项显示条件，包括昼夜、星期、指定时段和天气。指定时段包含起点、不含终点，支持跨午夜，起止相同代表全天。

## 字体和缩放

选中白天天气、夜间天气、自定义文字或时钟，可在右侧选择[缝合像素](https://github.com/TakWolf/fusion-pixel-font) 10px 或[方舟像素](https://github.com/TakWolf/ark-pixel-font) 12px。天气描述按实际文字居中排版，较长时自动换行。若字体缺字且另一套能完整显示整段文字，自动切换。两套字体的 OFL 许可随应用分发。旧版脚本使用的天气文字 PNG 保留在源码中。

除直线外，图层默认锁定宽高比。拖动角点时对角固定，输入宽或高时左上角固定。需要改变比例时取消「锁定宽高比」，调好后重新勾选即可锁定新比例。旧布局按现有尺寸打开，已变形的图层可以先解锁并调整尺寸。

## 更新设备

在「天气与设备 → 设置」中可直接输入推送间隔，长按加减按钮连续调整，或点选 5、15、30、60 分钟。点击「保存」后生效。

![天气与后台设置](docs/settings.png)

使用 USB 连接已刷入 [HW-75 扩展固件](https://github.com/xingrz/zmk-config_helloword_hw-75/tree/master/config/boards/arm/hw75_dynamic) 的设备。只连接一台要更新的 HW-75。

- 在「天气与设备 → 设置」填写和风控制台的专属 API Host、开发者 ID、项目 ID 和 JWT 凭据 ID，选择与已上传公钥配对的未加密 Ed25519 私钥 PEM。详见[和风天气认证指南](https://dev.qweather.com/docs/configuration/authentication/)。位置可以输入城市名、城市代码或经度,纬度。点击「获取天气」后核对匹配的城市，重名时可改用城市代码。示例天气仅用于预览。
- 每次手动获取或定时刷新天气时，程序在本机签发 5 分钟后到期的 JWT。城市名和代码通过 GeoAPI 取第一条匹配结果，再使用坐标请求 v1 实况和逐日预报。直接输入坐标会跳过 GeoAPI。
- 仅使用日期、时钟、文字或图片等本地图层时，可直接点「推送到屏幕」。手动推送发送当前预览，即使布局还没保存。设备全屏刷新，选框和网格不会发送。
- 「开启定时推送」按已保存布局工作，默认每 30 分钟一次，可设置 1 到 1440 分钟。首次自动推送在一个间隔后，天气获取失败会跳过本次推送。时钟预览使用电脑本地时间，每分钟变化，设备只在推送时刷新。
- 关闭窗口或点击「后台运行」可收起到 Windows 系统托盘或 macOS 菜单栏，无法使用托盘时会最小化。收起窗口不改变定时开关。可在托盘菜单恢复编辑器、启停定时推送或退出。每次重新启动应用需手动开启定时推送。

设置和布局分别写入用户目录下的 `settings.json` 与 `layout.json`。设置仅保存私钥路径，私钥和令牌不会写入布局或安装包。迁移旧设置时会保留位置和主机，忽略 API Key。旧版独立脚本仍使用原有认证，请从 `main.py` 或桌面应用启动 JWT 版。

- Windows 使用 `%APPDATA%\WeatherDesk`
- macOS 使用 `~/Library/Application Support/WeatherDesk`

## 源码和构建

应用图标的[分层矢量原稿](design/weather-desk.svg)和[菜单栏原稿](design/menu.svg)保存在 `design`。安装项目依赖后可运行 `python design/build_icons.py` 重新生成 PNG、ICNS、ICO 和[深浅背景预览](docs/logo.png)。

推荐 Python 3.11。在项目根目录创建并激活虚拟环境。Windows 使用 `.venv\Scripts\Activate.ps1`，macOS 使用 `source .venv/bin/activate`。

```sh
python -m venv .venv
# 激活后执行
python -m pip install -r requirements.txt
python main.py
```

在目标操作系统分别运行测试和打包。Windows 产物为 `dist/WeatherDesk/` 整个目录，macOS 产物为 `dist/WeatherDesk.app`。

```sh
python -m unittest discover -s tests -v
python -m pip install "pyinstaller>=6.15,<7"
python -m PyInstaller --noconfirm WeatherDesk.spec
```

旧脚本与网页原型保留供参考。旧脚本使用 `requirements-legacy.txt`，请单独建虚拟环境，避免两个 HID 库的同名模块冲突。

## 版本构建与发布

[GitHub Actions 工作流](.github/workflows/main.yml) 并行构建三种桌面包。每个任务都先运行离线测试，再用 PyInstaller 打包、启动内置自检并检查 ZIP。构建无需天气凭据、私钥或实物设备。

- **普通分支推送**不会触发这个工作流。
- **手动试构建**可在 Actions → Weather Desk → Run workflow 选择分支。产物保存在该次运行的 Artifacts，文件名包含 `preview` 和运行序号。手动运行只构建。
- **正式发布**由推送新的 `v主版本.次版本.修订号` 标签触发。三个构建全部成功后，工作流校验压缩包、生成 SHA-256 清单并创建 GitHub Release。构建任务只读，发布任务使用仓库内置令牌写入 Release。

在准备发布的提交上执行以下命令。示例版本号请换成尚未使用的新版本，标签必须指向包含此工作流的提交。

```sh
git tag -a v2.0.0 -m "Weather Desk v2.0.0"
git push origin refs/tags/v2.0.0
```

## 许可

项目采用 [MIT 许可](LICENSE)。随包附带的字体分别使用 [Fusion Pixel 字体许可](img/Fusion-Pixel-LICENSE-OFL.txt) 和 [Ark Pixel 字体许可](img/Ark-Pixel-OFL.txt)。
