# 炫影 · 服务端管家 / Dazzling Shadow Server Deck

原生桌面 Minecraft 服务端管理器，Qt 6 编写，单文件免安装。左侧是实例列表，右侧是所选实例的概览、控制台、插件与设置；插件自带的网页管理面板（BlueMap、Dynmap、Plan 等）可以直接在软件里打开，也能用 QQ 机器人或手机网页远程操作。

A native desktop Minecraft server manager built with Qt 6, shipped as a single portable executable. Instances live in the left sidebar; the right side shows overview, console, plugins and settings. Plugin web panels (BlueMap, Dynmap, Plan, …) open inside the app, and everything can be driven from a QQ bot or a phone browser.

> 版本 / Version **1.1.0** · 许可 / License **GPL-3.0**

**手册 / Manuals**：[中文手册 Explanation.md](Explanation.md) · [English manual Explanation.en.md](Explanation.en.md)

---

## 中文

### 下载哪个版本

| 版本 | 体积 | 插件网页面板 | 适合 |
| --- | --- | --- | --- |
| `...-win64.exe`（完整版） | 约 160 MB | 在软件内以标签页打开 | 不想来回切浏览器 |
| `...-win64-Lite.exe`（Lite 版） | 约 45 MB | 交给系统浏览器打开 | 拷贝方便、启动快 |
| `...-linux-x86_64`（Linux 版） | 约 60 MB | 交给系统浏览器打开 | Linux 桌面双击即开 |

两版功能完全一致，唯一差别是是否内置 Chromium。Lite 版点「在软件内展示」会给出说明页和浏览器入口，不会白屏。

### 快速开始

1. 把 exe 放进任意有写权限的文件夹，双击运行，同意用户协议。
2. 点「添加服务端」选目录（含 `start.bat` / `start.sh` 或服务端 jar），或直接把文件夹拖进窗口。
3. 点「启动」。空目录会先弹 EULA 确认框，点「同意并启动」即写入 `eula.txt` 并继续。
4. 需要机器人：动作条「BOT 连接」，填 AppID / AppSecret（QQ 官方）或 `http://` / `ws://` 地址（OneBot v11）。

### 功能一览

- **多实例**：每个实例独立目录、进程与日志；左侧按「运行中 / 异常 / 已停止」分组并显示在线人数。
- **下载中心**：14 个内核（原版、Paper、Folia、Purpur、Leaves、Fabric、Mohist、Youer、Silkard、Leaf、Mili、Lophine、Lecithin、Spigot 镜像）选版本即下 jar；插件页支持 Modrinth / Hangar / SpigotMC，自动解析并递归安装**必装前置**（如 ViaBackwards → ViaVersion），PlaceholderAPI / Vault / ProtocolLib / LuckPerms 一键装。
- **结果条**：每次下载在窗口底部留一条（文件名、大小、完整路径），可「打开文件夹」或「添加为服务端」；下载中不能误关窗口。
- **控制台**：实时日志、快捷指令、玩家列表、内存与运行时长、崩溃原因提示；UTF-8 / GB18030 逐行自适应解码，Windows 下 GBK 输出不再乱码。
- **启动脚本生成器**：内存滑杆、核心文件名、Java 路径，输出 `start.sh` / `start.bat` / 单行命令，可选 Aikar G1GC / ZGC、Xms=Xmx、UTF-8、`--nogui`、崩溃自动重启，以及 MorninggloryClip 的两个扩展开关（Mojang 官方源拉取核心、Mixin 注入）。
- **插件**：递归扫描 `plugins/*.jar`，读 `plugin.yml` / `paper-plugin.yml`，识别 8 种常见网页面板并取真实端口，可手动指定；右键「在软件内展示 / 在浏览器里展示 / 复制地址」。
- **停服干净**：Linux 下服务端独立进程组，停止时先整组 `SIGTERM`、1.5 秒未退再 `SIGKILL`，脚本派生的 java 不会变成孤儿占端口。
- **主题**：深空紫 / 暗夜翠 / 晨雾浅色 / 暮色青四套，即时生效；可开关液态玻璃背景，切换有 150–200 ms 缓动（`MCSD_ANIM_SCALE=0` 关闭动画）。
- **机器人**：QQ 官方机器人（WebSocket 直连，无需公网 IP）与 OneBot v11 双通道，指令统一：状态 / 启动 / 停止 / 重启 / 命令 / 日志 / 插件 / 版本，支持 `#编号` 指定实例；权限按所有成员 / 群管理员 / 群主分级。
- **远程与手机**：控制 API 默认 `8720`，手机浏览器打开 `http://<电脑IP>:8720/m` 即可（默认关闭，需在设置里开，请求带 `X-Token`）。
- **更新提示**：启动 2 秒后静默比对 GitHub `mcxingxuan/DS-ServerDeck` 的版本号，只提示、不下载、不改本机文件；弹窗里可看更新说明、跳下载页、跳过该版本。

### 数据目录

服务端本体在 `Data/servers/<名称>/`，每个实例一个文件夹。程序优先便携：`DSSD_HOME` → exe 同级 `Data/` → `~/.dazzling-shadow-serverdeck/`。

`Data/` 里有 `settings.json`（含 API 端口、令牌、机器人密钥，**明文保存，请保护目录权限**）、`instances.json`、`logs/`。整个目录拷走即可换机，删除即彻底清除（注意 `Data/servers/` 里的服务端文件会一起删）。

### 构建

```bash
python -m pip install -r requirements.txt
python launcher.py                 # 直接运行
python tools/selfcheck.py          # 自检（无需图形界面，60 项）
```

打包用 PyInstaller，Lite 规格在 `tools/deck.spec`（排除 QtWebEngine 与无关依赖，按需保留 Qt 插件与图片格式）：

```bash
bash tools/build_linux.sh          # Linux 单文件 → dist-linux/DazzlingShadow-ServerDeck
bash tools/build_win_lite.sh       # Windows Lite（wine + Windows Python）
```

### 目录结构

```
app/
  core/     实例模型、进程管理、插件扫描、持久化、更新检查
  remote/   本地 HTTP API、QQ 官方机器人、OneBot、指令路由
  ui/       主窗口、实例页、插件页、设置、主题、液态背景
  assets/   内置手机面板等资源
launcher.py 入口（含启动失败日志兜底）
tools/      自检、打包规格与脚本、文档生成
```

### 帮助与许可

- 中文手册：[Explanation.md](Explanation.md)
- 许可：[LICENSE](LICENSE) · 第三方组件：[THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt)

---

## English

### Which build

| Build | Size | Plugin panels | Best for |
| --- | --- | --- | --- |
| `...-win64.exe` (full) | ~160 MB | tabs inside the app | you would rather not switch browsers |
| `...-win64-Lite.exe` (Lite) | ~45 MB | handed to the system browser | easy to copy, fast to start |
| `...-linux-x86_64` (Linux) | ~60 MB | handed to the system browser | double-click on a Linux desktop |

Features are identical; the only difference is bundled Chromium. In the Lite build, "Show inside the app" displays an explanatory page with a browser button instead of a blank view.

### Quick start

1. Put the executable in any writable folder, run it and accept the user agreement.
2. Click "Add server" and pick a folder (with `start.bat` / `start.sh` or a server jar), or drag the folder into the window.
3. Click "Start". An empty folder shows the EULA dialog first — "Agree and start" writes `eula.txt` and continues.
4. For a bot: "Bot" in the action bar, then AppID / AppSecret (QQ official) or a `http://` / `ws://` endpoint (OneBot v11).

### Features

- **Multiple instances**, each with its own folder, process and log; the sidebar groups them as running / error / stopped and shows the online player count.
- **Download center**: 14 cores (Vanilla, Paper, Folia, Purpur, Leaves, Fabric, Mohist, Youer, Silkard, Leaf, Mili, Lophine, Lecithin, Spigot mirror) — pick a version and download the jar. The plugin page covers Modrinth / Hangar / SpigotMC and resolves **required dependencies** recursively (ViaBackwards → ViaVersion); PlaceholderAPI / Vault / ProtocolLib / LuckPerms are one click away.
- **Result bar**: every download leaves a line at the bottom of the window (name, size, full path) with "Open folder" and "Add as server"; the window refuses to close mid-download.
- **Console**: live log, quick commands, player list, memory and uptime, crash hints; UTF-8 / GB18030 decoded line by line, so GBK output on Windows is no longer mojibake.
- **Startup script generator**: memory slider, core file name, Java path; outputs `start.sh` / `start.bat` / a one-line command with Aikar G1GC / ZGC, `-Xms` = `-Xmx`, UTF-8, `--nogui`, restart-on-crash and the two MorninggloryClip switches (fetch the core from Mojang, Mixin injection).
- **Plugins**: recursive `plugins/*.jar` scan reading `plugin.yml` / `paper-plugin.yml`, eight known web panels with their real ports, manual override, and a right-click menu with "Show inside the app" / "Show in browser" / "Copy address".
- **Clean shutdown**: on Linux the server runs in its own process group — `SIGTERM` to the whole group, `SIGKILL` 1.5 s later — so a java process forked by `start.sh` never survives as an orphan holding the port.
- **Themes**: Deep Space Purple / Night Emerald / Morning Mist / Dusk Teal, applied instantly; optional liquid-glass background; 150–200 ms eased transitions (`MCSD_ANIM_SCALE=0` disables them).
- **Bots**: QQ official bot (WebSocket, no public IP needed) and OneBot v11, one command set: status / start / stop / restart / cmd / log / plugins / version, with `#n` to pick an instance; permissions by member / group admin / group owner.
- **Remote and phone**: control API on `8720`; open `http://<computer-ip>:8720/m` on a phone (off by default, enable it in settings, requests carry `X-Token`).
- **Update notifications**: two seconds after launch the app quietly compares version numbers against GitHub `mcxingxuan/DS-ServerDeck`. It only notifies — nothing is downloaded and no local file changes. The dialog shows release notes, links to the download page and can skip that version.

### Data folder

Server data lives in `Data/servers/<name>/`, one folder per instance. Resolution order: `DSSD_HOME` → `Data/` next to the executable → `~/.dazzling-shadow-serverdeck/`.

`Data/` holds `settings.json` (API port, token, bot secrets — **stored in plain text, protect the folder**), `instances.json` and `logs/`. Copy the whole folder to move machines; delete it to remove everything (the server files under `Data/servers/` go too).

### Build

```bash
python -m pip install -r requirements.txt
python launcher.py                 # run from source
python tools/selfcheck.py          # headless self-check (60 checks)
```

Packaging uses PyInstaller; the Lite spec is `tools/deck.spec` (drops QtWebEngine and unrelated dependencies, keeps only the needed Qt plugins and image formats):

```bash
bash tools/build_linux.sh          # Linux single file → dist-linux/DazzlingShadow-ServerDeck
bash tools/build_win_lite.sh       # Windows Lite (wine + Windows Python)
```

### Layout

```
app/
  core/     instance model, process management, plugin scan, persistence, update check
  remote/   local HTTP API, QQ official bot, OneBot, command routing
  ui/       main window, instance page, plugin page, settings, themes, liquid background
  assets/   bundled phone panel and other resources
launcher.py entry point (with startup-failure logging)
tools/      self-check, packaging spec and scripts, doc generation
```

### Docs and licence

- English manual: [Explanation.en.md](Explanation.en.md)
- License: [LICENSE](LICENSE) · Third-party: [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt)
