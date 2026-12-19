"""数据模型：服务端实例与应用设置。"""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field, fields
from typing import Any

from ..config import new_instance_id, new_token


@dataclass
class Instance:
    """一个 Minecraft 服务端实例。"""

    name: str
    path: str
    id: str = field(default_factory=new_instance_id)
    launch_mode: str = "auto"    # auto=优先用目录里的启动脚本 | script=只用脚本 | jar=java -jar
    script: str = ""             # 启动脚本文件名（相对实例目录），auto 时自动识别
    java: str = "java"
    jar: str = "server.jar"
    memory_mb: int = 4096
    jvm_args: str = ""          # 例如 -XX:+UseG1GC -XX:MaxGCPauseMillis=200
    server_args: str = "nogui"   # 例如 nogui
    rcon_port: int = 25575
    rcon_password: str = ""
    auto_start: bool = False
    notes: str = ""
    created_at: float = field(default_factory=time.time)
    last_opened: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Instance":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    @property
    def jar_path(self) -> str:
        from pathlib import Path

        p = Path(self.path) / self.jar
        return str(p)


@dataclass
class Settings:
    """应用级设置，保存在 settings.json。"""

    # 远程控制 API
    api_enabled: bool = True
    api_host: str = "0.0.0.0"
    api_port: int = 8720
    api_token: str = field(default_factory=lambda: new_token(20))
    mobile_panel: bool = False        # 手机遥控面板（可选，默认关闭）

    # QQ / OneBot v11 机器人
    onebot_enabled: bool = False
    onebot_api: str = "http://127.0.0.1:3000"   # OneBot 实现的 HTTP API 地址
    onebot_token: str = ""                        # OneBot access_token
    onebot_secret: str = ""                       # 上报签名密钥（可留空）
    bot_allow_all: bool = False                   # 兼容旧配置：为 True 时等同 member
    bot_mention_only: bool = True                 # 艾特唤醒：群里只有 @ 机器人才响应
    bot_min_role: str = "member"                  # OneBot 指令权限：member / admin / owner
    qqbot_min_role: str = "member"                # 兼容旧配置，已并入 bot_min_role

    # QQ 官方机器人（QQ 开放平台）
    qqbot_enabled: bool = False
    qqbot_app_id: str = ""
    qqbot_app_secret: str = ""
    qqbot_sandbox: bool = False          # 沙箱环境（api.sandbox）
    qqbot_admins: list[str] = field(default_factory=list)  # 成员 openid
    bot_admins: list[str] = field(default_factory=list)  # QQ 号

    # 外观
    theme: str = "dsc"
    language: str = "zh"
    liquid: bool = True               # 液态玻璃背景（动态渐变 + 半透明表面）

    # 行为
    auto_scan_plugins: bool = True
    auto_accept_eula: bool = False
    check_updates: bool = True
    skipped_version: str = ""
    plugin_panels: dict[str, dict[str, Any]] = field(default_factory=dict)  # 手动映射
    registry_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    remember_geometry: str = ""
    first_run: bool = True
    terms_accepted: bool = False     # 用户协议是否已同意（新数据目录会重新询问）

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        known = {f.name for f in fields(cls)}
        obj = cls(**{k: v for k, v in data.items() if k in known})
        if not obj.api_token:
            obj.api_token = new_token(20)
        return obj