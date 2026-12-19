"""生成一个用于演示/自检的假服务端目录（不需要真的 Minecraft）。

python3 tools/make_demo.py ./demo-server
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

PLUGIN_YML = """name: {name}
version: {version}
main: com.example.{name}.Plugin
api-version: '1.20'
authors: [{author}]
description: {desc}
website: {website}
"""


def _jar(path: Path, descriptor: str, text: str, extra: dict[str, str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(descriptor, text)
        zf.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")
        for name, content in (extra or {}).items():
            zf.writestr(name, content)


def create_demo(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "eula.txt").write_text("eula=true\n", encoding="utf-8")
    (root / "server.properties").write_text(
        "server-port=25565\nmotd=炫影演示服务器\nenable-rcon=true\nrcon.port=25575\nrcon.password=demo123\n"
        "level-name=world\nonline-mode=false\n",
        encoding="utf-8",
    )
    (root / "plugins").mkdir(exist_ok=True)

    # Dynmap：已知网页面板 + 配置端口
    _jar(root / "plugins" / "dynmap-3.7.2.jar", "plugin.yml",
         PLUGIN_YML.format(name="Dynmap", version="3.7.2", author="mikeprimm",
                           desc="Real-time web map", website="https://github.com/webbukkit/dynmap"))
    (root / "plugins" / "dynmap").mkdir(exist_ok=True)
    (root / "plugins" / "dynmap" / "configuration.txt").write_text(
        "# dynmap 配置\nwebserver-port: 8123\nwebserver-bindaddress: 0.0.0.0\n", encoding="utf-8")

    # BlueMap：paper-plugin.yml
    _jar(root / "plugins" / "BlueMap-3.20.jar", "paper-plugin.yml",
         PLUGIN_YML.format(name="BlueMap", version="3.20", author="Blue",
                           desc="3D web map", website="https://bluemap.bluecolored.de/"))
    (root / "plugins" / "BlueMap").mkdir(exist_ok=True)
    (root / "plugins" / "BlueMap" / "core.conf").write_text(
        'accept-download: true\nwebserver {\n  enabled: true\n  port: 8100\n  bind: "0.0.0.0"\n}\n',
        encoding="utf-8")

    # LuckPerms：外部网页编辑器
    _jar(root / "plugins" / "LuckPerms-Bukkit-5.4.140.jar", "plugin.yml",
         PLUGIN_YML.format(name="LuckPerms", version="5.4.140", author="Luck",
                           desc="Permissions plugin", website="https://luckperms.net/"))

    # Plan：已知网页面板
    _jar(root / "plugins" / "Plan-5.6.jar", "plugin.yml",
         PLUGIN_YML.format(name="Plan", version="5.6.7", author="Rsl1122",
                           desc="Player analytics", website="https://github.com/plan-player-analytics/Plan"))
    (root / "plugins" / "Plan").mkdir(exist_ok=True)
    (root / "plugins" / "Plan" / "config.yml").write_text(
        "Webserver:\n  Port: 8804\n  Enabled: true\n", encoding="utf-8")

    # CMI：没有登记表，靠配置启发式识别
    _jar(root / "plugins" / "CMI-9.7.4.2.jar", "plugin.yml",
         PLUGIN_YML.format(name="CMI", version="9.7.4.2", author="Zrips",
                           desc="All in one plugin", website="https://www.zrips.net/cmi/"))
    (root / "plugins" / "CMI").mkdir(exist_ok=True)
    (root / "plugins" / "CMI" / "config.yml").write_text(
        "General:\n  Language: zh_CN\nWebServer:\n  Enabled: true\n  Port: 8081\n", encoding="utf-8")

    # EssentialsX：没有网页界面
    _jar(root / "plugins" / "EssentialsX-2.20.1.jar", "plugin.yml",
         PLUGIN_YML.format(name="Essentials", version="2.20.1", author="EssentialsX",
                           desc="The essential plugin", website="https://essentialsx.net/"))

    # 一个坏 jar，检查容错
    (root / "plugins" / "Broken.jar").write_bytes(b"not a zip")

    # 服务端 jar 占位（演示用假 Java 只检查文件存在）
    (root / "server.jar").write_bytes(b"placeholder")
    return root


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "demo-server")
    create_demo(target)
    print(json.dumps({"ok": True, "path": str(target.resolve())}, ensure_ascii=False))