"""界面文案的中英对照表。

- 纯中文键 = 精确匹配。
- 含 `{...}` 的键 = 模板，`{0}` `{1}` 在英文里按占位符出现顺序填值。
"""
from __future__ import annotations

EN: dict[str, str] = {
    # ---------------------------------------------------------------- 导航 / 状态栏
    "添加服务端": "Add server",
    "下载中心": "Downloads",
    "下载服务端内核与插件": "Download server cores and plugins",
    "启动脚本": "Startup script",
    "生成 start.sh / start.bat": "Generate start.sh / start.bat",
    "设置": "Settings",
    "说明": "About",
    "关于本程序": "About this app",
    "退出": "Quit",
    "关闭程序": "Quit the app",
    "液态": "Liquid",
    "开 / 关背景液态玻璃效果": "Toggle the liquid glass background",
    "切换界面语言 / Switch language": "Switch language",
    "界面语言：中文": "Language: Chinese",
    "液态玻璃：已开启": "Liquid glass: on",
    "液态玻璃：已关闭（省 CPU）": "Liquid glass: off (saves CPU)",
    "控制服务：未启动": "Control API: not running",
    "控制服务：已关闭（机器人不受影响）": "Control API: off (bots unaffected)",
    "机器人：{0}": "Bots: {0}",
    "OneBot：已启用": "OneBot: enabled",
    "OneBot：未启用": "OneBot: disabled",
    "已连接": "connected",
    "连接失败": "connection failed",
    "等待连接": "waiting for connection",
    "显示主界面": "Show window",
    "已最小化到托盘，服务端继续运行。": "Minimized to the tray; servers keep running.",
    "访问地址与令牌已复制": "Access details copied",
    "部分未导入": "Some items were skipped",
    "无法启动": "Can't start",
    "实例正在运行": "The server is running",
    "请先停止服务端，再从列表移除。": "Stop the server before removing it from the list.",
    "从列表移除": "Remove from list",
    "关闭窗口": "Close window",
    "最小化到托盘": "Minimize to tray",
    "停止并退出": "Stop servers and quit",
    "取消": "Cancel",
    "提示": "Notice",
    "控制服务尚未启动。": "The control API isn't running yet.",
    "请先在 设置 → 远程控制 里启用并保存，或检查端口是否被占用。":
        "Enable and save it under Settings → Remote control, or check whether the port is taken.",
    "远程访问信息": "Remote access",
    "关于": "About",
    "原生桌面 Minecraft 服务端管理器：多实例、控制台、插件网页面板内嵌，":
        "A native desktop Minecraft server manager: multiple instances, console and embedded plugin panels,",
    "并支持手机 / QQ 机器人远程控制。<br><br>": " with remote control from your phone or a QQ bot.<br><br>",


    "存到实例": "Save into instance",
    "保存到实例": "Save into instance",
    "选内核和版本，下完就是一个新实例；也可以选已有实例放进去。":
        "Pick a core and version — the download becomes a new instance, or drop it into an existing one.",
    "取消下载": "Cancel download",
    "正在取消…": "Cancelling…",
    "正在取消，等当前分片写完…": "Cancelling — waiting for the current chunk to finish…",
    "已取消下载，临时文件已删除": "Download cancelled — temporary file removed",
    "已取消下载，已下载的文件已删除": "Download cancelled — downloaded files removed",
    "已取消：没有留下任何文件": "Cancelled: nothing was kept",
    # ---- OneBot 测试连接
    "测试连接失败 {0}：{1}":
        "Connection test failed {0}: {1}",
    "测试失败：{0}":
        "Test failed: {0}",
    "请先填写地址":
        "Fill in the address first",
    "连不上":
        "Cannot connect",
    "连不上的原因":
        "Why it will not connect",
    "Token 不对":
        "Wrong token",
    "这个端口是 WebSocket":
        "That port speaks WebSocket",
    "已把地址改成 {0}":
        "Address changed to {0}",
    "WebSocket 握手失败":
        "WebSocket handshake failed",
    "端口可用 {0}（WebSocket 握手成功）":
        "Port {0} reachable (WebSocket handshake OK)",
    "{0}:{1} 端口打不开。\n{2}\n\n先确认框架已启动；SnowLuma 默认 3001，NapCat / LLOneBot 常见 3000、3001 或 6099。":
        "{0}:{1} is not accepting connections.\n{2}\n\nStart the bot framework first; SnowLuma defaults to 3001, NapCat / LLOneBot often use 3000, 3001 or 6099.",
    "WebSocket 握手成功：{0}\n\n保存后程序会主动连这个地址；框架要 Token 的话确认已填。":
        "WebSocket handshake OK: {0}\n\nAfter saving, the app connects to this address; fill in the token if the framework needs one.",
    "端口是通的，但 WebSocket 握手没成功：\n{0}\n\n可能是路径不对（有的框架是 /onebot/v11/ws），或者 Token / Secret 没填对。":
        "The port is open but the WebSocket handshake failed:\n{0}\n\nThe path may be wrong (some frameworks use /onebot/v11/ws) or the token / secret is incorrect.",
    "框架拒绝了这个请求（HTTP {0}）。\n把框架里配置的 Access Token 原样填到「Token」再试。":
        "The framework rejected this request (HTTP {0}).\nPaste the Access Token configured in the framework into “Token” and retry.",
    "{0} 上没有 OneBot 的 HTTP API，但 WebSocket 握手是通的。\n\n要把地址改成 {1} 吗？":
        "There is no OneBot HTTP API on {0}, but the WebSocket handshake works.\n\nSwitch the address to {1}?",
    "这个端口返回的是网页，多半是框架的 Web 控制台，不是 OneBot 的接口。":
        "That port returned a web page — most likely the framework's web console, not the OneBot API.",
    "这个端口有回应，但内容是空的。":
        "That port answered with an empty body.",
    "这个端口有回应，但返回的不是 OneBot 的 JSON。":
        "That port answered, but not with OneBot JSON.",
    "已连上：{0}（{1}）\n接口：{2} {3}":
        "Connected: {0} ({1})\nEndpoint: {2} {3}",
    "{0}\n\nHTTP {1} · {2} {3}\n{4}\n\n怎么办：\n1) 在框架里打开「OneBot v11 HTTP 服务」，端口要和这里一致；\n2) 只开了正向 WebSocket 的话，把地址改成 ws://{5}:{6}；\n3) SnowLuma 的上报地址是 http://127.0.0.1:8720/onebot/event，别和 API 地址弄混。":
        "{0}\n\nHTTP {1} · {2} {3}\n{4}\n\nWhat to do:\n1) Enable “OneBot v11 HTTP server” in the framework and match this port;\n2) If only the forward WebSocket is enabled, use ws://{5}:{6};\n3) SnowLuma's report URL is http://127.0.0.1:8720/onebot/event — do not mix it up with the API address.",
    "下载到": "Download into",
    "新建实例（推荐）": "New instance (recommended)",
    "已有实例 · {0}": "Existing instance · {0}",
    "自定义目录…": "Custom folder…",
    "自定义目录": "Custom folder",
    "选择实例…": "Choose an instance…",
    "版本号，例如 1.21.4": "Version, e.g. 1.21.4",
    "选「新建实例」时下完自动建成服务端；选已有实例则放进它的目录。":
        "With a new instance the folder becomes a server automatically; an existing instance gets the jar in its own folder.",
    "{0}：版本列表没拉到（{1}）。可以直接在左边手填版本号，或点「刷新」再试。":
        "{0}: could not load the version list ({1}). Type a version on the left, or press Refresh.",
    "{0} 不可用，可手填版本号": "{0} unavailable — type a version",
    "没有关键词时按下载量列出全部插件，滚到底自动接着加载；双击即下载。":
        "Without a keyword every plugin is listed by downloads — scroll to load more, double-click to download.",
    "加载更多": "Load more",
    "正在加载更多插件…": "Loading more plugins…",
    "加载更多失败：{0}": "Could not load more: {0}",
    "插件 {0} 个（{1}）": "{0} plugins ({1})",
    "共 {0} 个插件，已显示 {1} 个": "{0} plugins in total, {1} shown",
    "已显示 {0} 个插件": "{0} plugins shown",
    "全部 {0} 个插件都在这里了": "That is all {0} plugins",
    "搜索到 {0} 个": "{0} results",
    "下载完成：{0} {1} · {2}\n{3}": "Downloaded: {0} {1} · {2}\n{3}",
    "已自动创建服务端实例：{0}": "Server instance created: {0}",
    "{0} 次下载": "{0} downloads",
    "MC {0}": "MC {0}",
    "热门插件 {0} 个（{1}）": "{0} popular plugins ({1})",
    "插件列表加载失败：{0}，可直接输入关键词搜索":
        "Could not load the plugin list: {0} — type a keyword to search instead",

    # ---------------------------------------------------------------- BOT 日志
    "未配置 ws:// 地址，暂不连接（当前用 HTTP 上报模式）":
        "No ws:// address configured — staying offline (HTTP report mode)",
    "已连接 {0}（带 token）": "Connected {0} (with token)",
    "已连接 {0}（无 token）": "Connected {0} (no token)",
    "已停止连接": "Connection stopped",
    "连接失败：{0}（5 秒后重试）": "Connect failed: {0} (retry in 5s)",
    "上报被拒：X-Signature 不匹配（Secret 填错了？）":
        "Report rejected: X-Signature mismatch (wrong Secret?)",
    "收到 {0} {1}：{2}": "Received {0} {1}: {2}",
    "群消息": "group message",
    "私聊": "private chat",
    "群 {0}": "group {0}",
    "沙箱": "sandbox",
    "正式": "production",
    "消息未匹配指令，忽略": "Not a command — ignored",
    "回复：{0}": "Reply: {0}",
    "处理消息出错：{0}": "Message handling failed: {0}",
    "已通过 WS 发送 {0}": "Sent over WS: {0}",
    "发送失败 HTTP {0}：{1}": "Send failed HTTP {0}: {1}",
    "已通过 HTTP 发送到 {0}": "Sent over HTTP to {0}",
    "发送异常：{0}": "Send error: {0}",
    "缺少 AppID / AppSecret，无法连接": "Missing AppID / AppSecret — cannot connect",
    "开始连接（AppID {0}，{1}环境）": "Connecting (AppID {0}, {1})",
    "连接失败：{0}": "Connect failed: {0}",
    "收到消息 {0}：{1}": "Message from {0}: {1}",
    "设置已保存，OneBot 已关闭": "Settings saved — OneBot disabled",

    # ---------------------------------------------------------------- 主题
    "深空紫": "Deep Purple",
    "暗夜翠": "Night Jade",
    "晨雾浅色": "Morning Light",
    "暮色青": "Dusk Teal",
    "Dazzling Shadow 品牌主题：深空蓝紫 + 霓虹渐变":
        "Dazzling Shadow brand theme: deep blue-purple with neon gradients",
    "沉稳的墨绿控制台，长时间盯日志更舒服":
        "A calm dark-green console that's easier on the eyes during long log sessions",
    "白天或投屏时使用，浅色界面配深色控制台":
        "For daytime or projectors: a light UI with a dark console",
    "深青 + 薄荷色高亮，安静克制的夜间主题":
        "Deep teal with mint highlights — a quiet, understated night theme",
    "主题：深空紫": "Theme: Deep Purple",
    "主题：暗夜翠": "Theme: Night Jade",
    "主题：晨雾浅色": "Theme: Morning Light",
    "主题：暮色青": "Theme: Dusk Teal",
    "已切换到「深空紫」": 'Switched to "Deep Purple"',
    "已切换到「暗夜翠」": 'Switched to "Night Jade"',
    "已切换到「晨雾浅色」": 'Switched to "Morning Light"',
    "已切换到「暮色青」": 'Switched to "Dusk Teal"',

    # ---------------------------------------------------------------- 侧栏 / 实例头
    "服务端实例": "Servers",
    "左键切换 · 右键启动/停止": "Click to switch · right-click to start or stop",
    "＋  添加服务端": "＋  Add server",
    "运行中": "Running",
    "启动中": "Starting",
    "停止中": "Stopping",
    "已停止": "Stopped",
    "已崩溃": "Crashed",
    "异常": "Crashed",
    "启动": "Start",
    "重启": "Restart",
    "停止": "Stop",
    "打开目录": "Open folder",
    "编辑实例": "Edit instance",
    "还没有服务端实例": "No servers yet",
    "添加服务端目录": "Add server folder",

    # ---------------------------------------------------------------- 概览
    "运行状态": "Status",
    "在线玩家": "Players",
    "内存占用": "Memory",
    "服务端端口": "Server port",
    "暂无玩家": "No players",
    "快捷操作": "Quick actions",
    "保存世界": "Save world",
    "广播消息": "Broadcast",
    "玩家列表": "Player list",
    "重载数据": "Reload data",
    "最近日志": "Recent log",
    "查看完整控制台 →": "Open full console →",
    "首次启动后生成 server.properties，随后显示端口":
        "server.properties appears after the first start; the port shows up then",
    "发送给所有玩家的内容：": "Message for every player:",

    # ---------------------------------------------------------------- 控制台 / 设置页
    "发送": "Send",
    "指令会写入服务端 stdin，与在服务器控制台输入完全一致。":
        "Commands go straight to the server's stdin, exactly as if typed in its own console.",
    "服务端控制台输出会显示在这里": "Server console output appears here",
    "输入指令后回车，例如：say 服务器 5 分钟后重启（不用带 /）":
        "Type a command and press Enter, e.g. say Restarting in 5 minutes (no leading slash)",
    "服务端目录": "Server folder",
    "启动方式": "Launch",
    "内存": "Memory",
    "由启动脚本决定": "Set by the script",
    "端口 {0}（已配置密码）": "Port {0} (password set)",
    "端口 {0}（无密码）": "Port {0} (no password)",
    "已同意": "Accepted",
    "未同意（启动会自动提示）": "Not accepted (prompted on start)",
    "编辑实例配置": "Edit instance",
    "测试 RCON": "Test RCON",
    "测试中…": "Testing…",
    "打开 server.properties": "Open server.properties",
    "插件网页面板的端口，可在“插件”页右键插件手动指定。":
        "Set plugin web panel ports from the Plugins tab (right-click a plugin).",
    "目录不存在": "Folder not found",
    "还没有配置文件": "No config file yet",
    "服务端第一次启动后才会生成 server.properties。":
        "server.properties is created the first time the server starts.",
    "无法发送": "Can't send",
    "RCON 连接成功": "RCON connected",
    "RCON 连接失败": "RCON connection failed",
    "并已通过 stop/重启让配置生效。": " and restart the server so it takes effect.",

    # ---------------------------------------------------------------- 实例对话框
    "新建服务端实例": "New server instance",
    "编辑服务端实例": "Edit server instance",
    "新建一个服务端实例（Ctrl+N）": "Create a new server instance (Ctrl+N)",
    "名称": "Name",
    "选择…": "Browse…",
    "自动检测": "Auto-detect",
    "自动识别 start.bat / start.sh": "Auto-detect start.bat / start.sh",
    "打开软件时自动启动这个实例": "Start this instance when the app opens",
    "新建目录：保存时会创建，之后可以在「下载中心」把内核下到这里":
        "A new folder is created on save; later you can download a core here from Downloads",
    "服务端直接用目录里的启动脚本运行，脚本里的 -Xmx、JVM 参数、jar 名称都照原样生效；选已有的目录就原地使用，不复制、不搬移，world 与插件都在原处。输出会实时显示在软件控制台里，RCON 端口与密码自动从 server.properties 读取。":
        "The server runs through the startup script in its folder, so its -Xmx, JVM flags and jar name apply "
        "as-is. Pointing at an existing folder uses it in place — nothing is copied or moved, world and plugins "
        "stay where they are. Output streams into the console here; RCON port and password are read from "
        "server.properties automatically.",
    "名称一填，目录跟着变成 Data/servers/<名称>；手动改过目录就不再抢。":
        "Typing a name updates the folder to Data/servers/<name>; once you edit the folder by hand it stays put.",
    "留空也行，保存时会在 Data/servers 下按名称建好目录":
        "Optional — on save a folder named after the server is created under Data/servers",
    "例如：生存服 / 创造测试服": "e.g. Survival / Creative test",
    "先填一个服务端名称，软件会在 Data/servers 下建同名文件夹。":
        "Enter a name first; a matching folder is created under Data/servers.",
    "缺少名称": "Name required",
    "目录无效": "Invalid folder",
    "这个目录不存在，请重新选择。": "That folder doesn't exist — please pick another one.",
    "目录里没有 start.bat / start.sh。\n保存后会退回 java -jar 启动，需要系统 PATH 里有 java。":
        "No start.bat or start.sh in this folder.\nOn save the app falls back to java -jar, which needs java on PATH.",
    "目录里既没有启动脚本，也没有可用的 jar。\n请放入 start.bat / start.sh，或确认 jar 文件名。":
        "This folder has neither a startup script nor a usable jar.\n"
        "Add start.bat / start.sh, or check the jar file name.",
    "没有找到启动脚本": "No startup script found",
    "没有可用的启动方式": "No usable launch method",
    "选择目录后会自动识别启动脚本、EULA 与插件数量":
        "Picking a folder auto-detects the script, EULA and plugin count",
    "文件已存在": "File exists",
    "保存失败": "Save failed",
    "已保存": "Saved",
    "缺少参数": "Missing input",
    "先选一个目录": "Pick a folder first",

    # ---------------------------------------------------------------- 设置 · 外观
    "外观": "Appearance",
    "机器人": "Bots",
    "界面主题": "Theme",
    "液态玻璃效果（动态柔光背景 + 半透明表面）": "Liquid glass (animated glow + translucent surfaces)",
    "✓ 使用中": "✓ In use",
    "选中即时预览，点「保存」生效；点「取消」会退回打开设置前的主题。":
        "Selecting previews instantly; Save keeps it, Cancel restores the previous theme.",
    "动画背景；关闭液态效果时退化为静态渐变。":
        "Animated background; falls back to a static gradient when liquid glass is off.",
    "开关液态玻璃效果：只影响 QSS 的透明表面，不改布局。":
        "Toggles translucent surfaces only; the layout stays the same.",

    # ---------------------------------------------------------------- 设置 · 机器人
    "OneBot / QQ 官方机器人设置": "OneBot / QQ bot settings",
    "启用 OneBot v11 机器人": "Enable OneBot v11",
    "OneBot v11（QQ 协议端 / SnowLuma、Lagrange、LLOneBot 等）":
        "OneBot v11 (QQ protocol backends such as SnowLuma, Lagrange or LLOneBot)",
    "API / WS 地址": "API / WS address",
    "例如 http://127.0.0.1:3001 或 ws://127.0.0.1:3001":
        "e.g. http://127.0.0.1:3001 or ws://127.0.0.1:3001",
    "访问令牌（可留空）": "Access token (optional)",
    "上报地址": "Report URL",
    "上报签名密钥（可留空）": "Signing secret (optional)",
    "HTTP API 或 ws:// 正向 WS，例如 http://127.0.0.1:3001":
        "HTTP API or a forward ws:// URL, e.g. http://127.0.0.1:3001",
    "或在这里填 ws:// 地址让程序主动连。": "Or put a ws:// URL here and the app connects to it.",
    "保存后程序会主动连这个 WebSocket；若框架要求 Token，请确认已填。":
        "After saving, the app connects to this WebSocket; fill the token if your framework needs one.",
    "测试连接": "Test connection",
    "艾特唤醒：群里只有 @ 机器人才执行指令": "Mention-only: in groups the bot acts only when @-mentioned",
    "私聊不受影响，@ 一次就直接当指令；关掉这个开关，群里任何消息都会被当成指令（容易被刷）。":
        "Private chat is unaffected and a single @ counts as a command. Turn this off and every group message is treated as a command (easy to spam).",
    "点右侧验证端口与 Token 是否真的能连上":
        "Use the button on the right to check the port and token really work",
    "连接成功": "Connected",
    "测试失败：{0}（{1}）": "Test failed: {0} ({1})",
    "未知昵称": "unknown nick",
    "端口可用": "Port reachable",
    "QQ 官方机器人（QQ 开放平台 · WebSocket 长连接）": "QQ bot (QQ Open Platform · WebSocket)",
    "启用 QQ 官方机器人": "Enable the QQ bot",
    "开放平台里的 AppID": "AppID from the Open Platform",
    "AppSecret，只保存在本地 settings.json": "AppSecret, stored only in the local settings.json",
    "使用沙箱环境（调试用，api.sandbox.sgroup.qq.com）":
        "Use the sandbox (api.sandbox.sgroup.qq.com)",
    "当前状态": "Status",
    "测试 QQ 连接": "Test QQ connection",
    "先填 AppID 和 AppSecret。": "Fill in AppID and AppSecret first.",
    "不需要公网 IP、也不用装第三方框架：程序自己连官方 WebSocket 网关收消息，收到后用 msg_id 被动回复。群聊里 @机器人 再发指令即可。":
        "No public IP and no third-party framework: the app connects to the official WebSocket gateway, "
        "then replies passively with msg_id. Mention the bot in a group to send commands.",
    "指令与 OneBot 相同：状态 / 启动 生存服 / 命令 生存服 say hi …":
        "Commands match OneBot: status / start Survival / cmd Survival say hi …",
    "QQ 官方机器人只需 AppID / AppSecret，保存后自动重连。":
        "The QQ bot only needs AppID / AppSecret; it reconnects after saving.",
    "OneBot 的上报地址填 http://本机IP:API端口/onebot/event；":
        "Point OneBot's report URL at http://<this machine>:<API port>/onebot/event;",
    "指令权限（OneBot 与 QQ 官方机器人共用）": "Command permission (shared by OneBot and the QQ bot)",
    "所有成员（任何人都能控制）": "Everyone (anyone can control)",
    "仅群管理员": "Group admins only",
    "仅群主": "Group owner only",
    "按群身份判定，OneBot 读 sender.role，QQ 官方读事件里的 member_role。\n":
        "Checked by group role: OneBot reads sender.role, the QQ bot reads member_role.\n",
    "私聊没有群身份：选“仅群管理员/仅群主”后私聊不可用，请让成员在群里 @机器人。":
        "Private chats have no group role, so the admin/owner modes block them — ask members to mention the bot in a group.",
    "用 WebSocket 时填 ws://127.0.0.1:3001（SnowLuma 默认端口）；机器人框架里把 HTTP 上报填到：http://localhost:8720/onebot/event；":
        "For WebSocket use ws://127.0.0.1:3001 (SnowLuma's default port); point the bot framework's HTTP report at "
        "http://localhost:8720/onebot/event;",
    "BOT 连接日志（握手、出错原因、收到的指令都在这里）":
        "Bot connection log (handshakes, errors and incoming commands)",
    "还没有记录。启用 BOT 后，连接过程会实时出现在这里。":
        "Nothing yet. Once a bot is enabled its connection log shows up here in real time.",
    "复制全部": "Copy all",
    "清空": "Clear",
    "打开 app.log": "Open app.log",

    # ---------------------------------------------------------------- 下载中心
    "服务端": "Servers",
    "内核": "Core",
    "保存到": "Save to",
    "下载服务端 jar": "Download server jar",
    "下载完点结果条里的「添加为服务端」，启动脚本会自动识别。":
        "Hit “Add as a server” in the result bar afterwards; the start script is detected automatically.",
    "下载完在「添加服务端」里选这个目录，启动脚本会自动识别。":
        "When it finishes, pick this folder in Add server; the startup script is detected automatically.",
    "已接入：": "Sources: ",
    "选择内核后会拉取版本列表。": "Pick a core to load its version list.",
    "版本列表还没加载完。": "The version list isn't ready yet.",
    "先选版本": "Pick a version first",
    "下载完成": "Download complete",
    "下载失败": "Download failed",
    "搜索插件，例如 EssentialsX / WorldEdit / 领地":
        "Search plugins, e.g. EssentialsX / WorldEdit / claims",
    "MC 版本，可空": "MC version (optional)",
    "搜索": "Search",
    "搜索插件…": "Search plugins…",
    "输入关键词": "Enter a keyword",
    "插件保存目录（留空 = 上面的保存目录）": "Plugin folder (blank = the folder above)",
    "下载所选": "Download selected",
    "双击结果直接下载；SpigotMC 会打开网页。":
        "Double-click a result to download; SpigotMC opens in your browser.",
    "先选插件": "Select a plugin first",
    "下载中心：服务端内核 + 插件市场。": "Downloads: server cores and plugin markets.",

    # ---------------------------------------------------------------- 启动脚本
    "启动脚本生成器": "Startup script builder",
    "选一个实例，就会按它目录里的服务端核心自动填好下面的参数":
        "Pick an instance and the fields below fill in from its server core",
    "从实例读取": "Read from instance",
    "重新识别": "Re-scan",
    "分配内存": "Memory",
    "服务端名称": "Server name",
    "核心文件名": "Core file",
    "Java 路径": "Java path",
    "Java 放在服务器根目录的子文件夹里": "Java lives in a subfolder of the server root",
    "例如 jre / zuLu-25": "e.g. jre / zuLu-25",
    "输出格式": "Output",
    "命令": "Command",
    "垃圾回收器": "Garbage collector",
    "Aikar 的 G1GC": "Aikar's G1GC",
    "基础参数": "Basic flags",
    "游戏版本": "Game version",
    "额外 JVM 参数（可选，空格分隔）": "Extra JVM flags (optional, space-separated)",
    "初始内存与上限相同（Xms = Xmx）": "Same initial and max heap (Xms = Xmx)",
    "UTF-8 编码（-Dfile.encoding=UTF-8）": "UTF-8 encoding (-Dfile.encoding=UTF-8)",
    "不显示图形界面（--nogui）": "No GUI (--nogui)",
    "崩溃后自动重启": "Restart after a crash",
    "需要同意 Minecraft EULA": "Minecraft EULA required",
    "正在解析前置…": "Resolving dependencies…",
    "前置解析失败：{0}": "Could not resolve dependencies: {0}",
    "{0} 没有必装前置，直接下载即可。": "{0} needs no dependencies — just download it.",
    "{0} 需要前置：{1}（会一起下载）": "{0} requires: {1} (downloaded together)",
    "{0} 不提供前置信息，下载时只装主插件。":
        "{0} does not expose dependency info here; only the plugin itself is installed.",
    "没有找到 {0}": "Nothing found for {0}",
    "正在查找 {0}…": "Looking up {0}…",
    "已保存 {0} 个文件": "Saved {0} file(s)",
    "下载完成：{0} · {1}，另装前置 {2}\n{3}": "Downloaded: {0} · {1}, plus dependencies {2}\n{3}",
    "下载完成：{0} · {1}\n{2}": "Downloaded: {0} · {1}\n{2}",
    "例如 EssentialsX、WorldEdit、领地。": "e.g. EssentialsX, WorldEdit, claims.",
    "在列表里点一个插件。": "Pick a plugin from the list first.",
    "{0} · 共 {1} 个版本，最新的排在最前面。":
        "{0} · {1} versions, newest first.",
    "{0} {1} 下载": "{0}   ·   {1} downloads",
    "Modrinth": "Modrinth",
    "Hangar（PaperMC）": "Hangar (PaperMC)",
    "SpigotMC": "SpigotMC",
    "已接入：{0}。Forge / NeoForge 只提供 installer，需要运行安装器生成启动脚本。":
        "Sources: {0}. Forge / NeoForge ship an installer only — run it to generate the launch script.",
    "下载完会在结果条里给出路径，可一键添加为服务端。":
        "The result bar shows the path, and one click adds it as a server.",
    "关键词，例如 EssentialsX / WorldEdit / 领地": "Keyword, e.g. EssentialsX / WorldEdit / claims",
    "前置插件": "Dependencies",
    "双击结果即可下载；SpigotMC 需要登录，会打开网页。":
        "Double-click a result to download; SpigotMC opens its page (login required).",
    "常用前置": "Common prerequisites",
    "插件目录（留空 = 上面的保存目录）": "Plugin folder (blank = folder above)",
    "搜索插件": "Search plugins",
    "服务端内核": "Server core",
    "服务端内核与插件；插件会自动带上所需前置。":
        "Server cores and plugins; plugins bring their required dependencies along.",
    "自动下载所需前置": "Fetch required dependencies",
    "选中插件后会显示它需要的前置；打包下载时一并装进 plugins 目录。":
        "Select a plugin to see what it needs; everything is installed into plugins/ together.",
    "选内核、选版本，下完点结果条里的「添加为服务端」即可。":
        "Pick a core and a version, then use “Add as server” in the result bar.",
    "选最新": "Latest",

"原生桌面 Minecraft 服务端管理器：多实例、控制台、插件网页面板内嵌，"
    "并支持手机 / QQ 机器人远程控制。<br><br>"
    '官网：<a href="{0}">Dazzling Shadow 官网</a><br>'
    '用户协议：<a href="{1}">用户协议全文</a><br>'
    'Minecraft EULA：<a href="{2}">Minecraft EULA 全文</a><br>'
    '源码与版本发布：<a href="{3}">GitHub 上的 DS-ServerDeck 仓库</a><br>'
    '开源许可：<a href="{5}">GPL-3.0 全文</a><br><br>'
    "数据目录：{4}":
        "Native desktop Minecraft server manager: multi-instance, console, embedded plugin panels, "
        "plus phone / QQ bot remote control.<br><br>"
        'Website: <a href="{0}">Dazzling Shadow website</a><br>'
        'User agreement: <a href="{1}">full user agreement</a><br>'
        'Minecraft EULA: <a href="{2}">full Minecraft EULA</a><br>'
        'Source and releases: <a href="{3}">DS-ServerDeck on GitHub</a><br>'
        'Licence: <a href="{5}">full GPL-3.0 text</a><br><br>'
        "Data folder: {4}",

"Minecraft 服务端（官方与 Paper / Purpur 等衍生核心）启动前必须同意 Mojang 的最终用户许可协议；"
    "没有 eula.txt 时服务端会直接退出。\n\n"
    "点「同意并启动」会在实例目录里写好 eula.txt（内容 eula=true），之后不再询问；"
    "点「取消」这次不启动，目录里不会多出任何文件。":
        "Minecraft servers (official, and forks such as Paper / Purpur) must accept the Mojang EULA "
        "before they will boot; without eula.txt the server just exits.\n\n"
        "\"Agree and start\" writes eula.txt with eula=true into the instance folder and stops asking; "
        "\"Cancel\" skips this start and leaves the folder untouched.",

    "这款服务端还没同意 Minecraft EULA": "This server has not accepted the Minecraft EULA yet",
    "同意并启动": "Agree and start",
    "同意后软件只写这一个文件，不会改动服务端的其它内容。":
        "Agreeing only writes this one file; nothing else in the server folder is touched.",
    "下载完成：{0} {1} · {2}\n{3}": "Downloaded: {0} {1} · {2}\n{3}",
    "正在下载": "Download in progress",
    "文件还在下载，等进度条走完再关闭。": "The file is still downloading; wait for the progress bar to finish.",
    "打开文件夹": "Open folder",
    "添加为服务端": "Add as a server",
    "这个目录已经在列表里：{0}": "That folder is already in the list: {0}",
    "已把 {0} 加进列表": "Added {0} to the list",
    "目录里既没有启动脚本，也没有可用的 jar。\n请先下载服务端 jar，或放入 start.bat / start.sh。":
        "This folder has neither a start script nor a usable jar.\nDownload a server jar first, "
        "or drop in start.bat / start.sh.",
    "无法写入 eula.txt": "Cannot write eula.txt",
    "请检查实例目录是否有写入权限，或手动新建 eula.txt 并写 eula=true。":
        "Check that the instance folder is writable, or create eula.txt yourself with eula=true.",
    '查看 <a href="{0}">Minecraft EULA 全文</a>':
        'Read the <a href="{0}">full Minecraft EULA</a>',
    "实例：{0}": "Instance: {0}",
    "MorninggloryClip · Mojang 官方源拉取核心": "MorninggloryClip · pull the core from Mojang",
    "MorninggloryClip · Mixin 注入": "MorninggloryClip · Mixin injection",
    "拉取版本": "Version to pull",
    "例如 1.21.4": "e.g. 1.21.4",
    "核心 jar 不存在时，启动脚本会先从 Mojang 官方源把它拉下来，不走第三方镜像":
        "When the core jar is missing the script downloads it from Mojang's own source first, "
        "never a third-party mirror",
    "把同目录的 mcg-mixin-agent.jar 作为 javaagent 注入；没有该文件时只写入 mixin 兼容属性":
        "Loads mcg-mixin-agent.jar from the same folder as a javaagent; "
        "without that file only mixin compatibility properties are set",
    "内核下载、Modrinth / Hangar 插件搜索在「下载中心」里；这里只负责生成脚本。":
        "Cores and Modrinth / Hangar searches live in Downloads; this window only builds scripts.",
    "保存位置": "Save to",
    "生成结果": "Result",
    "复制": "Copy",
    "另存为…": "Save as…",
    "保存": "Save",
    "关闭": "Close",
    "浏览…": "Browse…",
    "手动填写模式：下面的数值不会被实例覆盖": "Manual mode: the values below are never overwritten",
    "（空）": " (empty)",
    "需要 Java 21（ZGC、1.20.5 以上版本）。内存写在 MIN_RAM / MAX_RAM 里，改这两个数就行。Linux / macOS 下载后先 chmod +x start.sh，Windows 直接双击 start.bat。":
        "Java 21 is required (ZGC, 1.20.5+). Memory lives in MIN_RAM / MAX_RAM — just edit those two numbers. "
        "On Linux/macOS run chmod +x start.sh after downloading; on Windows double-click start.bat.",
    "Linux / macOS 下载后先 chmod +x start.sh，Windows 直接双击 start.bat。":
        "On Linux/macOS run chmod +x start.sh after downloading; on Windows double-click start.bat.",
    "脚本存到哪个文件夹": "Folder to save the script in",
    "脚本 (*.sh *.bat *.txt)": "Scripts (*.sh *.bat *.txt)",
    "选择保存位置": "Choose where to save",
    "已复制": "Copied",
    "另存为": "Save as",
    "保存到此处": "Save here",

    # ---------------------------------------------------------------- 插件页
    "只看带网页面板的": "Web panels only",
    "手动映射面板": "Map panel",
    "取消展示": "Hide panel",
    "重新扫描": "Rescan",
    "内置登记表": "Built-in registry",
    "配置推测": "Config guess",
    "手动映射": "Manual",
    "● 在线": "● Online",
    "○ 未响应": "○ No response",
    "外部站点": "External site",
    "◎ 软件内展示中": "◎ Shown in app",
    "在软件内展示": "Show in app",
    "在浏览器里展示": "Show in browser",
    "在浏览器打开": "Open in browser",
    "复制地址": "Copy address",
    "手动指定端口 / 地址": "Set port / address",
    "插件主页": "Plugin homepage",
    "Lite 版没有内置 Chromium，会显示提示页；完整版可内嵌显示":
        "The Lite build has no Chromium and shows a notice; the full build embeds the page",
    "扫描 plugins/*.jar 读取插件描述；带网页界面的插件会出现在这里，双击即可在客户端内打开。":
        "Scans plugins/*.jar for plugin metadata; plugins with a web UI show up here — double-click to open one.",
    "双击用浏览器打开面板 · 右键可复制地址或手动指定端口":
        "Double-click to show in app · right-click for browser or hide",
    "插件面板": "Plugin panel",
    "关闭这个插件面板": "Close this plugin panel",
    "关闭这个插件面板，回到插件列表": "Close this panel and return to the plugin list",
    "复制面板地址": "Copy panel URL",
    "清除映射": "Clear mapping",
    "去除这个插件面板": "Close this plugin panel",

    # ---------------------------------------------------------------- 浏览器面板
    "刷新": "Reload",
    "主页": "Home",
    "复制链接": "Copy link",
    "这是 Lite 精简版（未内置 Chromium，所以体积只有 40MB 左右）。\n":
        "This is the Lite build (no Chromium bundled, which keeps it around 40 MB).\n",
    "点右上角“浏览器打开”即可在系统浏览器里看这个面板；\n":
        "Use “Open in browser” at the top right to view this panel in your system browser;\n",
    "想在本窗口内嵌显示，请换用完整版；点上面的「取消展示」可以关掉这个面板。\n\n":
        "switch to the full build to embed it here. Press “Hide panel” above to close this panel.\n\n",
    "当前环境没有安装 Qt WebEngine，无法内嵌网页。\n":
        "Qt WebEngine isn't installed here, so pages can't be embedded.\n",
    "执行  pip install PySide6-Addons  后重启即可；也可以点右上角“浏览器打开”。\n\n":
        "Run `pip install PySide6-Addons` and restart, or use “Open in browser”.\n\n",
    # ---------------------------------------------------------------- 用户协议
    "用户协议": "Terms of Use",
    "使用前请阅读并同意用户协议": "Read and accept the terms before using",
    "本软件用于在本机管理 Minecraft 服务端：下载内核、启动/停止进程、查看控制台、内嵌插件网页界面，并可通过手机或 QQ 机器人远程控制。<br><br>· 请只在自己拥有或已获授权的服务器上使用；<br>· 软件不会上传你的服务端数据，配置都保存在本地数据目录；<br>· 下载的第三方服务端与插件遵循各自的许可协议；<br>· 因使用本软件造成的存档、数据或服务损失，需自行承担。<br><br>完整条款见 <a href=\"https://dazzlingshadow.rth1.xyz/#rules\">用户协议</a>。":
        "This app manages Minecraft servers on your own machine: downloading cores, starting and stopping "
        "processes, reading the console, embedding plugin web panels, and remote control from a phone or QQ bot."
        "<br><br>· Use it only on servers you own or are authorized to manage;<br>"
        "· Nothing is uploaded — configuration stays in the local data folder;<br>"
        "· Downloaded third-party cores and plugins keep their own licenses;<br>"
        "· You are responsible for any world, data or service loss caused by using this app.<br><br>"
        "Full terms in the <a href=\"https://dazzlingshadow.rth1.xyz/#rules\">user agreement</a>.",
    "点「同意」后不再重复询问；删除数据目录后会重新弹出。":
        "Agreeing stops the prompt; deleting the data folder brings it back.",
    "不同意并退出": "Decline and quit",
    "同意": "Agree",
    "名称（留空自动创建）": "name (auto-created when blank)",
    "关掉当前插件在软件内打开的面板": "Close the in-app panel of this plugin",
    "手动填写": "Enter manually",
    "加载中…": "Loading…",
    "原版 Vanilla": "Vanilla",
    "Lophine（生电主线）": "Lophine (technical mainline)",
    "Lecithin（插件兼容）": "Lecithin (plugin compatibility)",
    "Mohist（Forge+插件）": "Mohist (Forge + plugins)",
    "Youer（NeoForge+插件）": "Youer (NeoForge + plugins)",
    "Spigot（镜像）": "Spigot (mirror)",
    "已接入：{0}。Forge / NeoForge 只有": "Sources: {0}. Forge / NeoForge only",
    "外部站点（远程地址）": "External site (remote URL)",
    "本机网页（插件自带 Web 服务）": "Local web panel (plugin's own web server)",
    "端口": "Port",
    "路径": "Path",
    "连接": "Connection",
    "允许控制": "Allow control",
    "保存后会写入 settings.json，重新扫描插件时优先使用这个映射。清空端口和地址可取消映射。":
        "Saved into settings.json and preferred when plugins are rescanned. "
        "Clear port and URL to remove the mapping.",
    "外部站点填完整地址；本机留空自动生成 http://127.0.0.1:端口/路径":
        "Full URL for external sites; leave blank for local, where "
        "http://127.0.0.1:port/path is generated.",
    "access_token（可留空）": "access_token (optional)",
    "OneBot 的上报地址填 http://本机IP:API端口/onebot/event；QQ 官方机器人只需 AppID / AppSecret，保存后自动重连。":
        "Point OneBot's report URL to http://LAN-IP:API-port/onebot/event; the official QQ bot "
        "only needs AppID / AppSecret and reconnects right after saving.",
    "不需要公网 IP、也不用装第三方框架：程序自己连官方 WebSocket 网关收消息，收到后用 msg_id 被动回复。群聊里 @机器人 再发指令即可。\n指令与 OneBot 相同：状态 / 启动 生存服 / 命令 生存服 say hi …":
        "No public IP and no third-party framework: the app connects the official WebSocket "
        "gateway itself and replies passively with msg_id. In group chats, @ the bot and send a command.\n\n"
        "Commands match OneBot: status / start <server> / cmd <server> say hi …",
    "用 WebSocket 时填 ws://127.0.0.1:3001（SnowLuma 默认端口）；机器人框架里把 HTTP 上报填到：http://localhost:8720/onebot/event；或在这里填 ws:// 地址让程序主动连。":
        "For WebSocket use ws://127.0.0.1:3001 (SnowLuma's default); set the framework's HTTP "
        "report URL to http://localhost:8720/onebot/event; or put a ws:// address here and the "
        "app will dial it.",
    "按群身份判定，OneBot 读 sender.role，QQ 官方读事件里的 member_role。\n私聊没有群身份：选“仅群管理员/仅群主”后私聊不可用，请让成员在群里 @机器人。":
        "Group roles decide: OneBot reads sender.role, the official QQ bot reads member_role.\n"
        "Private chats carry no group role, so “admins only / owner only” disables them — ask "
        "members to @ the bot in a group.",

    # ---------------------------------------------------------------- 动态界面文本
    '上限 {0} MB': 'Limit {0} MB',
    '启动脚本 {0}（内存 / JVM 参数由脚本决定）': 'Start script {0} (memory and JVM flags come from the script)',
    'java -jar {0}（PATH 中的 java）': 'java -jar {0} (java from PATH)',
    '最大 {0} MB': 'Max {0} MB',
    '端口 {0}': 'Port {0}',
    '（已配置密码）': ' (password set)',
    '（无密码）': ' (no password)',
    '{0} 个插件 jar': '{0} plugin jars',
    '端口 {0} · RCON {1} · 端口与密码都在 server.properties 里修改': 'Port {0} · RCON {1} · change both in server.properties',
    '{0} 小时 {1} 分': '{0} h {1} min',
    '{0} 分 {1} 秒': '{0} min {1} s',
    '已运行 {0}': 'Up {0}',
    '接近上限，建议调高内存': 'Near the limit — raise the memory',
    '{0}\n\n请确认 server.properties 里 enable-rcon=true、rcon.password 正确，并已通过 stop/重启让配置生效。': '{0}\n\nMake sure enable-rcon=true and rcon.password are correct in server.properties, then restart the server so they take effect.',
    '清除「{0}」的手动映射': 'Clear the manual mapping of “{0}”',
    '控制服务：运行中 · 端口 {0}': 'Control service: running · port {0}',
    '端口 {0}\n令牌：{1}': 'Port {0}\nToken: {1}',
    '控制服务：已关闭': 'Control service: off',
    '控制服务未启动：{0}': 'Control service failed to start: {0}',
    '服务端口：{0}\n访问令牌：{1}\n\n手机与电脑连同一个 Wi-Fi 即可访问；机器人上报地址使用本机回环即可。': 'Service port: {0}\nAccess token: {1}\n\nPhone and PC on the same Wi-Fi can reach it; bots can report to the loopback address.',
    '令牌：{0}': 'Token: {0}',
    '主题：{0}': 'Theme: {0}',
    "主题 · {0}": "Theme · {0}",
    "机器人设置": "Bot settings",
    "机器人连接设置": "Bot connection settings",
    "切换界面主题（四套）": "Switch theme (four presets)",
    "当前版本 v{0} · 点击检查更新": "Current version v{0} · click to check for updates",
    '已切换到「{0}」': 'Switched to “{0}”',
    '{0}（不像服务端目录）': '{0} (not a server folder)',
    '{0}（已在列表里）': '{0} (already in the list)',
    '已导入 {0} 个服务端：{1}': 'Imported {0} server(s): {1}',
    '机器人：': 'Bot: ',
    'OneBot：{0}': 'OneBot: {0}',
    'QQ 官方：{0}': 'QQ official bot: {0}',
    'QQ官方·{0}': 'QQ bot·{0}',
    '已启用': 'enabled',
    '未启用': 'disabled',
    '确定把「{0}」从列表移除吗？\n\n只删除配置记录，不会删除服务端目录里的任何文件。': 'Remove “{0}” from the list?\n\nOnly the record is deleted — nothing in the server folder is touched.',
    '设置已保存，按新地址重连：{0}': 'Saved — reconnecting to {0}',
    'QQ 官方机器人：{0}': 'QQ official bot: {0}',
    '数据目录：{0}': 'Data folder: {0}',
    '还有 {0} 个服务端在运行。\n\n退出会先执行 stop 保存世界，确定退出吗？': '{0} server(s) are still running.\n\nQuitting runs stop first to save the world. Quit anyway?',
    '还有 {0} 个服务端在运行，要怎么做？': '{0} server(s) are still running. What should happen?',
    '还有 {0} 个服务端在运行，退出会先执行 stop 保存世界。继续吗？': '{0} server(s) are still running. Quitting runs stop first to save the world. Continue?',
    '共 {0} 个插件，{1} 个带网页界面 · 双击用浏览器打开面板 · 右键可复制地址或手动指定端口': '{0} plugins, {1} with a web panel · double-click to open in your browser · right-click to copy the URL or map a port',
    '核心 {0}': 'Core {0}',
    '版本 {0} → {1}': 'Version {0} → {1}',
    '内存 {0} GB': 'Memory {0} GB',
    '目录里已有 {0}': '{0} is already in this folder',
    '{0} 已经在这个文件夹里了，覆盖吗？': '{0} already exists here. Overwrite?',
    '脚本已保存到：\n{0}': 'Script saved to:\n{0}',
    '{0} · {1} 人在线': '{0} · {1} online',
    '下载中 {0} / {1} MB': 'Downloading {0} / {1} MB',
    '下载中 {0} MB': 'Downloading {0} MB',
    '正在获取 {0} 的版本列表…': 'Fetching the version list of {0}…',
    '{0}：{1}': '{0}: {1}',
    '{0} 不可用': '{0} is unavailable',
    '{0} · 共 {1} 个版本，选好后点下载。': '{0} · {1} versions — pick one, then download.',
    '{0}：{1} 个版本': '{0}: {1} versions',
    '下载失败：{0}': 'Download failed: {0}',
    '已保存：{0}': 'Saved: {0}',
    '搜索失败：{0}': 'Search failed: {0}',
    '{0}   ·   {1} 下载': '{0}   ·   {1} downloads',
    '{0}：找到 {1} 个': '{0}: {1} results',
    '{0} {1}\n{2}\n\n接着用「添加服务端」把这个目录加进来即可。': '{0} {1}\n{2}\n\nAdd this folder with “Add server” next.',
    '{0} {1}\n{2}\n\n放到服务端 plugins/ 目录后重启服务器生效。': "{0} {1}\n{2}\n\nDrop it into the server's plugins/ folder and restart to take effect.",
    'SpigotMC 需要登录，已打开资源页': 'SpigotMC needs a login — the page is open in your browser',
    '处理中…': 'Working…',
    '选择目录': 'Choose folder',
    '{0} · {1} 个插件 · {2} · 服务器端口 {3}': '{0} · {1} plugins · {2} · server port {3}',
    '已识别启动脚本：{0}': 'Detected start script: {0}',
    '启动脚本 {0}': 'Start script {0}',
    '未找到脚本，将用 java -jar': 'No script found — falling back to java -jar',
    'EULA 已同意': 'EULA accepted',
    'EULA 未同意': 'EULA not accepted',
    '目录里没有 {0}。': 'There is no {0} in this folder.',
    '{0} 还不存在。': '{0} does not exist yet.',
    'token 获取成功（{0} 秒有效）\n网关：{1}\n\n点“保存”后程序会自动连上；群聊里需要 @机器人 再发指令。': 'Token OK ({0} s).\nGateway: {1}\n\nSave and the app connects itself; in group chats @ the bot before typing a command.',
    '测试连接失败 {0}：{1}: {2}': 'Connection test failed for {0}: {1}: {2}',
    '端口可用 {0}:{1}（WebSocket 将在保存后连接）': 'Port {0}:{1} is reachable (WebSocket connects after saving)',
    '{0}:{1} 可以连接。\n保存后程序会主动连这个 WebSocket；若框架要求 Token，请确认已填。': '{0}:{1} is reachable.\nThe app will dial this WebSocket after saving; fill in the token if your framework needs one.',
    '测试成功：{0}（{1}）': 'Test OK: {0} ({1})',
    '已连上：{0}（{1}）': 'Connected: {0} ({1})',
    '测试返回异常 HTTP {0}：{1}': 'Unexpected HTTP {0} from the test: {1}',
    '测试失败：{0}: {1}': 'Test failed: {0}: {1}',
    '手动映射面板 · {0}': 'Manual panel mapping · {0}',
    '<b>{0}</b> v{1}<br><br>原生桌面 Minecraft 服务端管理器：多实例、控制台、插件网页面板内嵌，并支持手机 / QQ 机器人远程控制。<br><br>数据目录：{2}': '<b>{0}</b> v{1}<br><br>Native desktop Minecraft server manager: multiple servers, console, embedded plugin web panels, plus phone / QQ bot remote control.<br><br>Data folder: {2}',
    '已接入：{0}。Forge / NeoForge 只有 installer，需要手动运行安装器。': 'Sources: {0}. Forge / NeoForge ship an installer only — run it manually.',
    '（{0}）': ' ({0})',

    # ---------------------------------------------------------------- 插件面板名
    'Dynmap 网页地图': 'Dynmap web map',
    'BlueMap 3D 地图': 'BlueMap 3D map',
    'squaremap 网页地图': 'squaremap web map',
    'Plan 玩家分析': 'Plan player analytics',
    'LiteBans 封禁面板': 'LiteBans panel',
    'LuckPerms 网页编辑器': 'LuckPerms web editor',
    'spark 性能分析': 'spark profiler',
    '{0} 网页界面': '{0} web panel',
    '网页界面': 'web panel',

    # ---------------------------------------------------------------- 表头
    '网页面板': 'Web panel',
    '插件': 'Plugins',
    '类型': 'Type',
    '识别方式': 'Source',
    '地址': 'Address',
    '状态': 'Status',
    '版本': 'Version',
    "启动时检查更新（只查版本号，不自动下载）": "Check for updates on startup (version only, never downloads)",
    "其他": "Miscellaneous",
    "液态玻璃效果（动作条右上角的「液态」按钮也能随时开关）":
        "Liquid glass (the Liquid button at the right of the action bar toggles it too)",
    "主题在动作条右端的「主题 · 当前主题名」里切换，不占这个窗口。":
        "Themes switch from the Theme menu at the right end of the action bar; this window stays bot-only.",
    "关闭后背景变成静态纯色，可省一点 CPU；主题与配色不受影响。":
        "Turn off the drifting light backdrop to save a little CPU; colours and themes stay the same.",
    "启动 2 秒后在后台问一次 GitHub 发布页；有新版本只在动作条上提示，不会改动本机文件。":
        "Two seconds after launch the app asks GitHub once in the background; a newer version is only flagged in the action bar and nothing on disk is touched.",
    "关于、设置与检查更新（Ctrl+,）": "About, settings and update check (Ctrl+,)",
    # ---------------------------------------------------------------- 更新检查
    "发现新版本": "New version",
    "发现新版本 v{0}": "New version v{0}",
    "发现新版本 v{0}，点这里查看": "New version v{0} — click to see it",
    "检测到新版本，点这里查看": "A newer version was found, click to see it",
    "检查更新": "Check for updates",
    "启动时检查更新": "Check for updates on startup",
    "检查中…": "Checking\u2026",
    "更新检查失败": "Update check failed",
    "仓库里还没有发布版本。": "No release has been published yet.",
    "已经是最新版本（v{0}）。": "You are on the latest version (v{0}).",
    "当前版本 v{0}\u3000\u00b7\u3000最新版本 v{1}{2}": "Current v{0}   \u00b7   Latest v{1}{2}",
    "这个版本没有附更新说明，点「打开下载页」查看完整内容。":
        "This release has no notes. Open the download page for the full details.",
    "安装包：{0}": "Packages: {0}",
    "打开下载页": "Open download page",
    "稍后再说": "Later",
    "此版本不再提醒": "Skip this version",
    "有新版本 v{0}，点上方按钮查看": "Version v{0} is available \u2014 see the button in the action bar",

    # ---------------------------------------------------------------- 脚本窗口
    '未识别': 'unknown',
    '1.20.5 以上': '1.20.5+',
    '1.18 – 1.20.4': '1.18 – 1.20.4',
    '1.17': '1.17',
    '1.16.5 及以下': '1.16.5 and older',
    '（取自现有脚本 -Xmx）': " (from the existing script's -Xmx)",
    '（取实例设置）': ' (from the server settings)',
    '已读取 {0}：{1}': 'Read {0}: {1}',
    # ---------------------------------------------------------------- 机器人：上报地址与连接诊断
    "等上报": "awaiting report",
    "反向 WS（推荐）": "Reverse WS (recommended)",
    "HTTP 上报": "HTTP report",
    "填这个就是真连接，断线状态栏立刻能看出来": "This one is a real connection: the status bar shows it drop",
    "只推消息过来，不保持连接": "Only pushes events; no persistent connection",
    "已复制，粘到框架的「上报地址」里": "Copied — paste it into the framework's report URL",
    "下面两个地址填到 QQ 框架（SnowLuma「节点配置 → 上报地址」）里，方向别搞反：这里是它连你。接收靠「远程控制」里的控制服务，那个开关要是在，端口别被占用。": "Paste the two addresses below into the QQ framework (SnowLuma → node config → report URL). Direction matters: this side is the listener. Receiving depends on the control service under Remote Control, so keep it on and the port free.",
    "这个框架也能主动连": "This framework also accepts outbound connections",
    "接口通了，还差一步": "Endpoint reached — one more step",
    "已连上 {0}（{1}），而且 {2} 是正向 WebSocket。\n\n要把地址改成 {3} 吗？改完保存，程序会主动连过去，状态栏显示「已连接」，不用再在框架里填上报地址。": "Reached {0} ({1}), and {2} speaks forward WebSocket.\n\nSwitch the address to {3}? After saving, this app connects out, the status bar shows Connected, and you do not need report URLs in the framework.",
    "已经能问到机器人 {0}（{1}），HTTP 接口是通的。\n\n但这只是「本程序能问它」；消息得它推过来才算真的连上，所以状态栏这会儿还显示没连上。\n\n最省事：把下面这个填到 SnowLuma 的「上报地址」，它连本程序，断了状态栏能看出来：\n{2}\n\n退一步也可以填 HTTP 上报：\n{3}\n\n填完在群里 @ 它发「状态」试一下。": "The HTTP API of {0} ({1}) answers, so this app can query the bot.\n\nBut that only proves outbound calls work; messages must be pushed to this app, which is why the status bar still shows not connected.\n\nEasiest fix: paste the WebSocket URL below into SnowLuma's report URL. The framework then connects here, and the status bar reflects a real connection:\n{2}\n\nAlternatively use HTTP reporting:\n{3}\n\nThen @ the bot in a group and send \"\u72b6\u6001\" to test.",
    "收到事件：{0} 条": "Events received: {0}",
    "还没收到框架推来的消息": "No events pushed by the framework yet",
    "点这里打开机器人设置，里面有要填到框架的上报地址": "Click to open bot settings, which lists the report URLs for the framework",

    # ---------------------------------------------------------------- 监控页 · 服务端管理
    "基本设置": "Basics",
    "插件管理": "Plugins",
    "内置插件 Web 管理": "Plugin web panels",
    "还没有选中实例": "No instance selected",
    "内存上限": "Memory limit",
    "RCON 端口": "RCON port",
    "修改设置": "Edit settings",
    "打开控制台": "Open console",
    "打开插件页": "Plugin page",
    "去下载中心装插件": "Get plugins",
    "已配置密码": "password set",
    "端口 {0} · 已配置密码": "Port {0} · password set",
    "端口 {0} · 未配置密码": "Port {0} · no password",
    "在软件内打开": "Open in app",
    "浏览器打开": "Open in browser",
    "未配置密码": "no password",
    "自动（有脚本用脚本）": "Auto (script if present)",
    "只用启动脚本": "Start script only",
    "直接 java -jar": "java -jar",
    "已安装 {0} 个插件 · {1} 个带网页界面": "{0} plugins · {1} with a web panel",
    "{0} 个插件带网页面板，点开用浏览器查看": "{0} plugins have a web panel — open them in your browser",
    "没有可以内嵌的网页面板": "No embeddable web panel",
    "这个实例还没有带网页界面的插件。装 BlueMap / Dynmap / Plan 这类插件后，"
    "这里会列出来，点「浏览器打开」就能看。":
        "This instance has no plugin with a web panel yet. Install BlueMap / Dynmap / Plan and they "
        "will show up here — one click opens the panel inside the app.",
    # ---------------------------------------------------------------- 概念：概览页资源监控
    "资源监控": "Resource monitor",
    "每 1 秒采样 · 开机 {0}": "Sampling every 1 s · up {0}",
    "打开监控页 →": "Open monitor →",
    "本实例未运行": "This instance is not running",
    "本实例 · CPU {0} · 内存 {1} · 线程 {2} · PID {3} · 已运行 {4}":
        "This instance · CPU {0} · memory {1} · threads {2} · PID {3} · up {4}",
    # ---------------------------------------------------------------- 监控页
    "监控": "Monitor",
    "CPU {0}% · 内存 {1}%": "CPU {0}% · MEM {1}%",
    "整机实时占用：CPU / 内存 / 磁盘 / 网络":
        "Live host usage: CPU / memory / disk / network",
    "整机实时占用\nCPU {0}% · {1} 核\n内存 {2} / {3}（{4}%）\n"
    "磁盘 {5}% · 网络 ↑{6}/s ↓{7}/s":
        "Live host usage\nCPU {0}% · {1} cores\n"
        "Memory {2} / {3} ({4}%)\nDisk {5}% · Network ↑{6}/s ↓{7}/s",
    "整机 CPU / 内存 / 磁盘 / 网络，以及各实例的实时占用": "Host CPU / memory / disk / network plus per-instance usage",
    "CPU 占用": "CPU usage",
    "内存": "Memory",
    "磁盘": "Disk",
    "网络": "Network",
    "CPU 走势 · 最近 60 秒": "CPU · last 60 s",
    "内存走势 · 最近 60 秒": "Memory · last 60 s",
    "实例": "Instance",
    "状态": "Status",
    "线程": "Threads",
    "已运行": "Uptime",
    "暂停刷新": "Pause",
    "继续刷新": "Resume",
    "每 1 秒采样 · 开机 {0}": "Sampling every 1 s · up {0}",
    "{0} 核 · 负载 {1}": "{0} cores · load {1}",
    "已用 {0} / 共 {1}": "{0} used of {1}",
    "交换分区 {0} / {1}": "Swap {0} / {1}",
    "↓ {0}/s · 开机 {1}": "↓ {0}/s · up {1}",
    "实例的 CPU / 内存包含它派生的 java 子进程；内存是常驻（RSS），不是堆上限。": "An instance's CPU and memory include the java child processes; memory is resident (RSS), not the heap limit.",
}
