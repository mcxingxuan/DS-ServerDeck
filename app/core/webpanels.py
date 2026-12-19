r"""已知带 Web 图形界面的插件登记表。

新增插件只需在 KNOWN_PANELS 里加一条：
    {
        "key": "dynmap",                     # 唯一标识
        "label": "Dynmap 网页地图",           # UI 显示名
        "aliases": ["dynmap"],               # 用于匹配 jar 名 / 插件名（小写、去符号后包含即可）
        "kind": "local",                     # local=本机网页 / external=外部站点 / api=接口文档
        "port": 8123,
        "path": "/",
        "configs": [("plugins/dynmap/configuration.txt", r"webserver-port\s*:\s*(\d+)")],
        "doc": "https://github.com/webbukkit/dynmap",
    }

configs 里的正则第一个分组就是端口；找不到时回退到 default_port。
"""
from __future__ import annotations

import re
from typing import Any

KNOWN_PANELS: list[dict[str, Any]] = [
    {
        "key": "dynmap",
        "label": "Dynmap 网页地图",
        "aliases": ["dynmap"],
        "kind": "local",
        "port": 8123,
        "path": "/",
        "configs": [
            ("plugins/dynmap/configuration.txt", r"(?im)^\s*webserver-port\s*:\s*(\d{2,5})"),
            ("plugins/dynmap/worlds.txt", r"(?im)^\s*webserver-port\s*:\s*(\d{2,5})"),
        ],
        "doc": "https://github.com/webbukkit/dynmap",
    },
    {
        "key": "bluemap",
        "label": "BlueMap 3D 地图",
        "aliases": ["bluemap"],
        "kind": "local",
        "port": 8100,
        "path": "/",
        "configs": [
            ("plugins/BlueMap/core.conf", r"(?im)^\s*port\s*:\s*(\d{2,5})"),
            ("plugins/BlueMap/webserver.conf", r"(?im)^\s*port\s*:\s*(\d{2,5})"),
        ],
        "doc": "https://bluemap.bluecolored.de/",
    },
    {
        "key": "squaremap",
        "label": "squaremap 网页地图",
        "aliases": ["squaremap"],
        "kind": "local",
        "port": 8080,
        "path": "/",
        "configs": [("plugins/squaremap/config.yml", r"(?im)^\s*port\s*:\s*(\d{2,5})")],
        "doc": "https://github.com/jpenilla/squaremap",
    },
    {
        "key": "plan",
        "label": "Plan 玩家分析",
        "aliases": ["plan", "plan-player-analytics"],
        "kind": "local",
        "port": 8804,
        "path": "/",
        "configs": [
            ("plugins/Plan/config.yml", r"(?im)^\s*Port\s*:\s*(\d{2,5})"),
            ("plugins/Plan/config.yml", r"(?im)^\s*Webserver\s*:\s*\n(?:.*\n)*?\s*Port\s*:\s*(\d{2,5})"),
        ],
        "doc": "https://github.com/plan-player-analytics/Plan",
    },
    {
        "key": "litebans",
        "label": "LiteBans 封禁面板",
        "aliases": ["litebans"],
        "kind": "local",
        "port": 8080,
        "path": "/",
        "configs": [("plugins/LiteBans/config.yml", r"(?im)^\s*port\s*:\s*(\d{2,5})")],
        "doc": "https://www.spigotmc.org/resources/litebans.3715/",
    },
    {
        "key": "servertap",
        "label": "ServerTap REST API",
        "aliases": ["servertap"],
        "kind": "api",
        "port": 4567,
        "path": "/swagger",
        "configs": [("plugins/ServerTap/config.yml", r"(?im)^\s*port\s*:\s*(\d{2,5})")],
        "doc": "https://servertap.io/",
    },
    {
        "key": "luckperms",
        "label": "LuckPerms 网页编辑器",
        "aliases": ["luckperms"],
        "kind": "external",
        "url": "https://luckperms.net/editor",
        "doc": "https://luckperms.net/",
    },
    {
        "key": "spark",
        "label": "spark 性能分析",
        "aliases": ["spark"],
        "kind": "external",
        "url": "https://spark.lucko.me/",
        "doc": "https://spark.lucko.me/docs",
    },
]

# 通用端口识别：只在疑似“网页/地图/面板”的配置文件里猜测
_SECTION = re.compile(r"(?im)^\s*(webserver|web-server|web|http|panel|map|webserver\.port)\s*[:\{]\s*$")
_PORT_LINE = re.compile(
    r"""(?im)^[\s"']*(?:
        webserver[-_]?port |
        web[-_]?server[-_]?port |
        http[-_]?port |
        web[-_]?port |
        port
    )[\s"']*[:=]\s*["']?(\d{2,5})""",
    re.VERBOSE,
)
_HINT_WORDS = ("web", "http", "map", "panel", "dashboard", "browser", "console")


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def match_plugin(name: str, jar_stem: str) -> dict[str, Any] | None:
    """按插件名 / jar 名匹配已知面板。"""
    candidates = {normalize(name), normalize(jar_stem)}
    # Dynmap-3.7 这类带版本号的 jar：去掉尾部数字再比一次
    for c in list(candidates):
        candidates.add(re.sub(r"\d+$", "", c))
    for spec in KNOWN_PANELS:
        for alias in spec["aliases"]:
            a = normalize(alias)
            if not a:
                continue
            for c in candidates:
                if c and (a == c or a in c or c in a):
                    return spec
    return None


def is_web_like_config(path_name: str, text: str) -> bool:
    low = path_name.lower()
    if any(w in low for w in _HINT_WORDS):
        return True
    return bool(_SECTION.search(text))


def guess_port_from_text(text: str) -> int | None:
    """在配置文本中找端口：优先 webserver 段之后，其次带 web/http 关键字的行。"""
    section = _SECTION.search(text)
    if section:
        tail = text[section.end():]
        m = _PORT_LINE.search(tail)
        if m:
            return int(m.group(1))
    for m in _PORT_LINE.finditer(text):
        start = max(0, m.start() - 120)
        if any(w in text[start:m.start()].lower() for w in _HINT_WORDS):
            return int(m.group(1))
    return None