# 炫影 · 服务端管家 / Dazzling Shadow Server Deck

原生桌面 Minecraft 服务端管理器，Qt 6 编写，单文件免安装。左侧是服务端实例列表，右侧是所选实例的概览、控制台、插件与设置；插件自带的网页管理面板（BlueMap、Dynmap、Plan 等）可以直接在软件里打开。

A native desktop Minecraft server manager built with Qt 6, shipped as a single portable executable. Instances live in the left sidebar; the right side shows overview, console, plugins and settings. Plugin web panels (BlueMap, Dynmap, Plan, …) can be opened inside the app.

> 当前版本 / Current version: **1.0.0** · 开源许可 / License: **MIT** · 用户协议 / Terms: [USER-AGREEMENT.md](USER-AGREEMENT.md)

---

## 中文

### 两个版本

| 版本 | 体积 | 插件网页面板 | 适合 |
| --- | --- | --- | --- |
| **完整版** `DazzlingShadow-ServerDeck-<ver>-win64.exe` | 约 160 MB | 在软件内以标签页打开 | 不想来回切浏览器 |
| **Lite 版** `...-win64-Lite.exe` | 约 45 MB | 交给系统浏览器打开 | 拷贝方便、启动快 |

两版功能一致，唯一差别是是否内置 Chromium。Lite 版右键插件时菜单会标注「Lite 版没有内置 Chromium」，点「在软件内展示」会给出说明页和浏览器入口，不会白屏。

### 功能

- **多实例**：每个实例独立目录、独立进程、独立日志；左侧按「运行中 / 异常 / 已停止」分组，显示在线人数。
- **下载即用**：下载中心在窗口底部保留结果条（文件名、大小、完整路径），可「打开文件夹」或「添加为服务端」一键入库；下载中不能误关窗口。
- **过渡效果**：实例 / 标签页切换交叉淡出、换主题整窗柔化、弹窗浮现，都是 150–200ms 的缓动，不卡手也不闪屏（`MCSD_ANIM_SCALE=0` 可整机关掉动画）。
- **13 个内核入口**：原版 / Paper / Folia / Purpur / Leaves / Fabric / Mohist / Youer / Silkard / Leaf / Mili / Lophine / Lecithin / Spigot 镜像；Lophine 与 Lecithin 是同一上游的两支（生电主线 / 插件兼容），分开列出。
- **插件带前置**：下载插件时自动解析 Modrinth 的必装前置（如 ViaBackwards → ViaVersion）一起装进 plugins/，PlaceholderAPI / Vault / ProtocolLib / LuckPerms 可一键装。
- **链接可点**：用户协议、Minecraft EULA、「关于」里的官网与协议都以文字链接呈现（不裸露网址），点开走系统浏览器。
- **EULA 一键同意**：新目录里没有 `eula.txt` 时，点「启动」会弹出 EULA 确认框（带 https://aka.ms/MinecraftEULA 链接），「同意并启动」当场写入 `eula.txt`（`eula=true`）再启动，「取消」则不写任何文件；开机自启遇到未同意的实例直接跳过，不弹窗。
- **极简实例配置**：只选服务端目录，自动识别 `start.bat` / `start.sh` 等启动脚本，用脚本启动并把 stdout/stderr 实时接进软件控制台；没有脚本才回退到 `java -jar`。
- **控制台**：实时日志、快捷指令、玩家列表、内存与运行时长、崩溃原因提示；日志按 UTF-8 / GB18030 逐行自适应解码，Windows 下 GBK 输出不再乱码。
- **下载中心**：`更多 → 下载中心`。服务端支持原版 Vanilla、Paper、Folia、Purpur、Leaves、Fabric、Mohist、Youer、Silkard、Leaf、Mili、Luminol、Spigot（镜像），选版本一键下载 jar；插件页可搜索 Modrinth 与 Hangar 两大插件市场，选版本直接下到 `plugins/`，SpigotMC 需登录则自动打开网页。
- **启动脚本生成器**：导航栏「启动脚本」。拖内存滑块（或点 4/8/12/16/24/32 G），填名称、核心文件名、Java 路径，选输出格式（`start.sh` / `start.bat` / 单行命令）、垃圾回收器（Aikar 的 G1GC / ZGC / 基础参数）与游戏版本档位，勾选 Xms=Xmx、UTF-8、nogui、崩溃自动重启，还可以挂两个扩展开关：「MorninggloryClip · Mojang 官方源拉取核心」（核心 jar 缺失时按你填的版本从 Mojang 官方清单拉取，不走第三方镜像）与「MorninggloryClip · Mixin 注入」（同目录有 mcg-mixin-agent.jar 就以 javaagent 注入，没有则只写 mixin 兼容属性、不阻断启动），实时生成脚本，可复制或直接存进实例目录；输出格式与官网「启动脚本」页一致（`MIN_RAM=8G` / `MAX_RAM=8G`、`-Xms$MIN_RAM -Xmx$MAX_RAM`、`--nogui`、结尾 `read -r`）。
- **插件**：递归扫描 `plugins/*.jar` 读取 `plugin.yml` / `paper-plugin.yml`，识别 8 种常见网页面板并读取真实端口，支持手动映射。带网页界面的插件右键可选「在软件内展示」或「在浏览器里展示」；展示后插件表状态列显示「◎ 软件内展示中」，面板右上角和右键菜单都提供「取消展示」。
- **主题**：深空紫 / 暗夜翠 / 晨雾浅色 / 暮色青四套，切换即时生效；可开关液态玻璃背景。
- **机器人**：QQ 官方机器人（WebSocket 直连，无需公网 IP）与 OneBot v11 两条通道，指令统一：状态 / 启动 / 停止 / 重启 / 命令 / 日志 / 插件 / 版本，支持 `#编号` 指定实例。
- **权限**：按群身份放行——所有成员 / 仅群管理员 / 仅群主，两条通道共用同一档位；私聊无群身份，高级权限下只能靠白名单。
- **中英双语**：导航栏右侧一个按钮在「中 / EN」之间切换，整界面（导航、侧栏、四个标签页、插件表、所有对话框、状态栏、提示框）都走同一套词条表，切换后原文本可无损还原。
- **用户协议**：首次启动或删除 `Data/` 后重新打开时弹出协议确认，含完整条款链接；选「不同意并退出」直接结束进程，选「同意」写入设置后不再询问。
- **远程 API**：本地 HTTP 控制接口，供手机页面与第三方客户端使用。

### 快速开始

1. 把 exe 放进任意文件夹，双击运行。
2. 点「＋ 添加服务端」，选择服务端目录（含 `start.bat` / `start.sh` 或服务端 jar）。
3. 点「启动」，日志会直接出现在控制台页。
4. 需要机器人：设置 → 机器人，填 AppID / AppSecret（QQ 官方）或 `http://` / `ws://` 地址（OneBot）。

### 数据目录

服务端本体全在 `Data/servers/<名称>/` 下，每个实例一个文件夹；新建实例时按名称自动建目录，从外面拖进来的服务端文件夹或 jar 会被复制进库（重名自动加 `-2`）。

所有数据都在 exe 同级的 `Data/` 文件夹：`settings.json`、`instances.json`、`app.log`、`startup-error.log`。旧版本使用过的 `data/`、`DazzlingShadow-ServerDeck-Data/` 会在首次启动时自动合并进 `Data/`。整个文件夹拷走即可换机；卸载时手动删除该目录即可彻底清除。

> 注意：AppSecret、Bot Token、RCON 密码、远程访问令牌以**明文**保存在 `Data/settings.json`，请自行保护目录权限。

### 机器人说明

> 设置 → 机器人 页底部有「BOT 连接日志」：握手、token 校验、上报被拒、收到的每条指令和回复都会记一行，连不上时先看这里。

- **QQ 官方机器人**：在 QQ 开放平台创建应用，填 AppID / AppSecret 即可，程序主动连官方网关，最稳定，也不需要第三方协议端。
- **OneBot v11**：推荐 **LLOneBot** 或 **Lagrange**。填 `http://127.0.0.1:3001` 走 HTTP API + 上报，或填 `ws://127.0.0.1:3001` 让程序主动连正向 WebSocket；设置页有「测试连接」可验证端口与 Token。
- 群聊里需要 @机器人 再发指令；权限在「设置 → 机器人 → 允许控制」里调整。

### 构建

```bash
python -m pip install -r requirements.txt
python launcher.py                 # 直接运行
python tools/selfcheck.py          # 自检（无需图形界面）
```

打包使用 PyInstaller：完整版保留 `PySide6.QtWebEngine*`，Lite 版则排除这些模块与 Chromium 资源。

### 目录结构

```
app/
  core/     实例模型、进程管理、插件扫描、持久化
  remote/   本地 HTTP API、QQ 官方机器人、OneBot、指令路由
  ui/       主窗口、实例页、插件页、设置、主题、液态背景
  assets/   内置手机面板等资源
launcher.py 入口（含启动失败日志兜底）
tools/      自检脚本、版本信息
```

### 帮助与协议

- 帮助文档：<https://dazzlingshadow.rth1.xyz/#help>
- 用户协议：[USER-AGREEMENT.md](USER-AGREEMENT.md)
- 许可证：MIT，见 [LICENSE](LICENSE)

---

## English

### Two builds

| Build | Size | Plugin web panel | Best for |
| --- | --- | --- | --- |
| **Full** `DazzlingShadow-ServerDeck-<ver>-win64.exe` | ~160 MB | Opens in an in-app tab | No browser switching |
| **Lite** `...-win64-Lite.exe` | ~45 MB | Opens in your system browser | Small, fast startup |

Both share the same code; the only difference is whether Chromium is bundled. The Lite build labels the context-menu entry as “Lite build, no embedded browser” instead of showing an empty panel.

### Features

- **Multiple instances**, each with its own folder, process and log; grouped as running / crashed / stopped with live player counts.
- **Minimal instance setup**: pick the server folder, the app auto-detects `start.bat` / `start.sh` and launches through it, streaming stdout/stderr into the built-in console. Falls back to `java -jar` only when no script exists.
- **Console**: live log, quick commands, player list, memory and uptime, crash hints. Log lines are decoded per line as UTF-8 or GB18030, so GBK output on Windows no longer turns into garbage.
- **Download center**: `More → Download center`. Server cores include Vanilla, Paper, Folia, Purpur, Leaves, Fabric, Mohist, Youer, Silkard, Leaf, Mili, Luminol and Spigot (mirror) — pick a version and grab the jar in one click. The plugin tab searches the Modrinth and Hangar marketplaces, resolves the right file for your MC version, and saves it straight into `plugins/`. SpigotMC downloads require a login, so the resource page opens in your browser.
- **Startup script generator**: nav bar → "Script". Drag the memory slider (or click 4/8/12/16/24/32 G), name the server, set the core file name and Java path, then pick output format (`start.sh` / `start.bat` / one-liner), garbage collector (Aikar's G1GC / ZGC / basic) and MC version bucket; toggle Xms=Xmx, UTF-8, nogui and restart-on-crash. The script updates live and can be copied or saved into the instance folder.
- **Plugins**: recursive scan of `plugins/*.jar` (`plugin.yml` / `paper-plugin.yml`), eight known web-panel providers with real ports, plus manual mapping.
- **Themes**: Deep Space Purple, Night Jade, Morning Mist, Dusk Teal; switch instantly, with an optional liquid-glass background.
- **Bots**: QQ Official Bot (direct WebSocket gateway, no public IP needed) and OneBot v11 share one command set: status / start / stop / restart / command / logs / plugins / version, with `#index` to target an instance.
- **Permissions**: by group role — everyone / admins only / owner only, shared by both channels. Private chats have no group role, so higher levels require the whitelist.
- **Remote API**: local HTTP control endpoint for the mobile page and third-party clients.

### Quick start

1. Put the executable anywhere and run it.
2. Click “＋ Add server” and pick the server folder (with `start.bat` / `start.sh` or a server jar).
3. Click Start; the console tab shows live output.
4. For bots: Settings → Bot, fill AppID / AppSecret (QQ Official) or an `http://` / `ws://` endpoint (OneBot).

### Data folder

Server files live under `Data/servers/<name>/`, one folder per instance: creating an instance makes the folder for you, and any server folder or jar you drag into the window is copied into the library (duplicate names get a `-2` suffix).

Everything lives in `Data/` next to the executable: `settings.json`, `instances.json`, `app.log`, `startup-error.log`. Legacy `data/` and `DazzlingShadow-ServerDeck-Data/` folders are merged into `Data/` on first launch. Copy the folder to move the setup; delete it to remove all data.

> AppSecret, bot tokens, RCON passwords and the API token are stored **in plain text** in `Data/settings.json` — protect the folder accordingly.

### Bot notes

> Settings → Bot has a "BOT connection log" at the bottom: handshake, token checks, rejected reports, every command and reply is logged there — check it first when something won't connect.

- **QQ Official Bot**: create an app on the QQ Open Platform, fill AppID / AppSecret, and the client connects to the official gateway. Most reliable, no third-party protocol client required.
- **OneBot v11**: use **LLOneBot** or **Lagrange**. Enter `http://127.0.0.1:3001` for HTTP API + webhook, or `ws://127.0.0.1:3001` to let the app connect to a forward WebSocket. The “Test connection” button verifies port and token.
- Mention the bot (@bot) in group chats before sending commands; adjust access under Settings → Bot → Allow control.

### Build

```bash
python -m pip install -r requirements.txt
python launcher.py                 # run from source
python tools/selfcheck.py          # headless self-check
```

Packaging uses PyInstaller: the full build keeps `PySide6.QtWebEngine*`, the Lite build excludes those modules and Chromium resources.

### Layout

```
app/
  core/     instance model, process manager, plugin scanner, storage
  remote/   local HTTP API, QQ official bot, OneBot, command router
  ui/       main window, instance view, plugins view, settings, theme, liquid backdrop
  assets/   bundled mobile panel and other resources
launcher.py entry point (with startup-error logging)
tools/      self-check script, version info
```

### Help & legal

- Documentation: <https://dazzlingshadow.rth1.xyz/#help>
- License: MIT, see [LICENSE](LICENSE)