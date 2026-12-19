"""机器人控制层：把 QQ / OneBot 的消息翻译成服务端操作。

与具体机器人实现解耦：任何能收发文本的渠道（OneBot、Telegram、Discord…）
只要调用 handle() 并把返回文本发回去即可。
"""
from __future__ import annotations

import logging
import re
import time
from typing import Any

from ..core.models import Instance
from ..core.server import STATUS_LABEL, ServerManager
from ..core.store import Store

log = logging.getLogger(__name__)

ROLE_RANK = {"member": 0, "admin": 1, "owner": 2}
ROLE_LABEL = {"member": "成员", "admin": "管理员", "owner": "群主"}

HELP_TEXT = """炫影服务端管家 · 机器人指令
状态 / 列表 —— 查看所有实例（含 CPU / 内存占用）
占用 / 性能 —— 只看整机与各实例资源占用
启动 <实例> —— 启动服务端
停止 <实例> —— 保存并停止
重启 <实例>
命令 <实例> <指令> —— 发送控制台指令（不带 /）
日志 <实例> [行数] —— 最近日志
插件 <实例> —— 插件与网页面板
只发“启动”时默认操作唯一的实例；多实例用 #编号 或名称指定，例如：启动 #2。
状态 里会列出每个实例的编号。"""


class BotRouter:
    def __init__(self, store: Store, manager: ServerManager) -> None:
        self.store = store
        self.manager = manager

    # ------------------------------------------------------------------ 权限
    def is_admin(
        self,
        user_id: str,
        admins: list[str] | None = None,
        role: str = "",
        is_group: bool = True,
        min_role: str | None = None,
    ) -> bool:
        """白名单永远放行；否则按群身份（成员/管理员/群主）比对该通道的设置。"""
        s = self.store.settings
        pool = s.bot_admins if admins is None else admins
        if str(user_id) in {str(x) for x in pool}:
            return True
        need = (min_role or getattr(s, "bot_min_role", "member") or "member").lower()
        if s.bot_allow_all or need == "member":
            return True
        if not is_group:
            return False                      # 私聊没有群身份，只能靠白名单
        have = ROLE_RANK.get((role or "member").lower(), 0)
        return have >= ROLE_RANK.get(need, 0)

    # ------------------------------------------------------------------ 实例解析
    def _find(self, keyword: str | None) -> Instance | None:
        instances = list(self.store.ordered())
        if not keyword:
            return instances[0] if len(instances) == 1 else None
        raw = keyword.strip()
        # 支持「#2」「2」按序号选，多实例时不用输入中文名
        if raw.startswith("#") or raw.isdigit():
            try:
                index = int(raw.lstrip("#"))
            except ValueError:
                index = 0
            if 1 <= index <= len(instances):
                return instances[index - 1]
            return None
        key = raw.lower()
        for inst in instances:
            if inst.id == raw:
                return inst
        for inst in instances:
            if inst.name.lower() == key:
                return inst
        matches = [i for i in instances if key in i.name.lower()]
        return matches[0] if len(matches) == 1 else None

    def _name_list(self) -> str:
        instances = list(self.store.ordered())
        return "、".join(f"#{n} {i.name}" for n, i in enumerate(instances, 1)) or "（还没有实例）"

    def _missing(self, keyword: str | None = None) -> str:
        instances = list(self.store.ordered())
        if not instances:
            return "还没有实例，先在桌面端「＋ 添加服务端」里建一个。"
        if keyword is None and len(instances) > 1:
            return "有多个实例，请指定一个：" + self._name_list()
        if keyword is None:
            return "找不到实例。现有：" + self._name_list()
        return f"找不到实例「{keyword}」。现有：" + self._name_list()

    # ------------------------------------------------------------------ 主入口
    def handle(
        self,
        text: str,
        user_id: str = "",
        admins: list[str] | None = None,
        role: str = "",
        is_group: bool = True,
        min_role: str | None = None,
    ) -> str:
        raw = (text or "").strip()
        raw = raw.split("]", 1)[-1] if raw.startswith("[CQ:") else raw
        raw = raw.strip().lstrip("/")
        if not raw:
            return HELP_TEXT
        parts = raw.split()
        cmd = parts[0].lower()
        args = parts[1:]

        if cmd in ("帮助", "help", "?", "菜单"):
            return HELP_TEXT

        if not self.is_admin(user_id, admins, role, is_group, min_role):
            need = min_role or getattr(self.store.settings, "bot_min_role", "member") or "member"
            who = ROLE_LABEL.get((role or "").lower(), "未识别身份")
            return (
                f"你没有操作权限（{user_id}，{who}）。当前要求：{ROLE_LABEL.get(need, need)}及以上；"
                "也可以把 ID 加进桌面端“设置 → 机器人 → 管理员白名单”。"
            )

        if cmd in ("状态", "status", "列表", "list"):
            return self._status()

        if cmd in ("占用", "性能", "cpu", "perf", "资源"):
            return self._perf()

        if cmd in ("启动", "start", "开服"):
            inst = self._find(args[0] if args else None)
            if not inst:
                return self._missing(args[0] if args else None)
            ok, msg = self.manager.start(inst.id)
            return f"{'✅' if ok else '⚠️'} {inst.name}：{msg}"

        if cmd in ("停止", "stop", "关服"):
            inst = self._find(args[0] if args else None)
            if not inst:
                return self._missing(args[0] if args else None)
            ok, msg = self.manager.stop(inst.id)
            return f"{'✅' if ok else '⚠️'} {inst.name}：{msg}"

        if cmd in ("重启", "restart"):
            inst = self._find(args[0] if args else None)
            if not inst:
                return self._missing(args[0] if args else None)
            ok, msg = self.manager.restart(inst.id)
            return f"{'✅' if ok else '⚠️'} {inst.name}：{msg}"

        if cmd in ("命令", "cmd", "执行", "runcmd"):
            if len(args) < 2:
                return "用法：命令 <实例> <指令>，例如：命令 生存服 say 服务器五分钟後重启"
            inst = self._find(args[0])
            if not inst:
                return self._missing(args[0])
            ok, msg = self.manager.command(inst.id, " ".join(args[1:]))
            return f"{'✅' if ok else '⚠️'} {inst.name}：{msg}"

        if cmd in ("日志", "log", "logs"):
            inst = self._find(args[0] if args else None)
            if not inst:
                return self._missing(args[0] if args else None)
            n = 15
            if len(args) > 1 and args[1].isdigit():
                n = max(1, min(60, int(args[1])))
            data = self.manager.logs(inst.id, since=0, limit=n)
            lines = [e["line"] for e in data["lines"]]
            body = "\n".join(lines[-n:]) or "（暂无日志）"
            return f"【{inst.name}】最近 {n} 行：\n{body}"

        if cmd in ("插件", "plugins"):
            inst = self._find(args[0] if args else None)
            if not inst:
                return self._missing(args[0] if args else None)
            return self._plugins(inst)

        if cmd in ("版本", "version"):
            from ..config import VERSION

            return f"炫影服务端管家 v{VERSION}"

        return f"无法识别的指令：{cmd}\n\n{HELP_TEXT}"

    # ------------------------------------------------------------------ 输出
    def _sampler(self):
        """采样器只建一次，进程 CPU 才有前后两次的差值可算。"""
        sampler = getattr(self, "_sampler_obj", None)
        if sampler is None:
            from ..core.monitor import Sampler

            sampler = Sampler()
            self._sampler_obj = sampler
        return sampler

    def _usage(self, inst: Instance) -> dict:
        """一个实例的实时占用：CPU / 内存（含它派生的 java 子进程）/ 线程 / 已运行。"""
        from ..core.monitor import human_bytes, uptime_text

        rt = self.manager.runtime(inst.id)
        pid = getattr(getattr(rt, "proc", None), "pid", None) if rt else None
        alive = bool(pid) and rt.status in ("starting", "running")
        info = self._sampler().process(pid if alive else None)
        if not alive:
            self._sampler().forget(pid)
        if not alive or not info:
            return {"alive": False}
        started = getattr(rt, "started_at", None)
        return {
            "alive": True,
            "pid": pid,
            "cpu": info["cpu"],
            "rss": human_bytes(info["rss"]),
            "threads": info["threads"] or "—",
            "uptime": uptime_text(time.time() - started) if started else uptime_text(info["uptime"]),
        }

    def _host_line(self) -> str:
        from ..core.monitor import human_bytes

        s = self.store.settings
        host = self._sampler().host(getattr(s, "home_dir", None))
        # 一项一行，手机上不用横向滚屏
        disk = f"磁盘 {host['disk_percent']:.0f}%"
        if host.get("disk_total"):
            disk += f"（{human_bytes(host['disk_used'])}/{human_bytes(host['disk_total'])}）"
        return "\n".join([
            f"设备 CPU {host['cpu']:.0f}%（{host['cores']} 核，负载 {host['load'] or '—'}）",
            f"内存 {host['mem_percent']:.0f}%（{human_bytes(host['mem_used'])}/"
            f"{human_bytes(host['mem_total'])}）",
            disk,
            f"网络 ↑{human_bytes(host['net_up'])}/s ↓{human_bytes(host['net_down'])}/s",
        ])

    def _status(self) -> str:
        rows = ["【实例状态】", self._host_line()]
        for number, inst in enumerate(self.store.ordered(), 1):
            rt = self.manager.runtime(inst.id)
            if rt is None:
                continue
            label = STATUS_LABEL.get(rt.status, rt.status)
            use = self._usage(inst)
            extra = []
            if use["alive"]:
                extra.append(f"{len(rt.players)} 人在线")
                extra.append(f"CPU {use['cpu']:.0f}%")
                extra.append(f"内存 {use['rss']}")
                extra.append(f"线程 {use['threads']}")
                extra.append(f"PID {use['pid']}")
                extra.append(f"已运行 {use['uptime']}")
            elif rt.last_error and rt.status == "crashed":
                extra.append(rt.last_error[:60])
            line = f"· #{number} {inst.name}：{label}"
            if extra:
                line += f"（{'，'.join(extra)}）"
            rows.append(line)
        if len(rows) == 2:
            rows.append("（暂无实例）")
        return "\n".join(rows)

    def _perf(self) -> str:
        """占用 / 性能：整机 + 每个实例一行占用，排查卡顿时看这个。"""
        rows = ["【资源占用】", self._host_line(), ""]
        running = 0
        for number, inst in enumerate(self.store.ordered(), 1):
            rt = self.manager.runtime(inst.id)
            state = STATUS_LABEL.get(rt.status, rt.status) if rt else "已停止"
            use = self._usage(inst)
            if use["alive"]:
                running += 1
                rows.append(f"· #{number} {inst.name}：CPU {use['cpu']:.0f}% · 内存 {use['rss']}"
                            f" · 线程 {use['threads']} · PID {use['pid']} · 已运行 {use['uptime']}")
            else:
                rows.append(f"· #{number} {inst.name}：{state}（无进程占用）")
        if running == 0:
            rows.append("")
            rows.append("当前没有实例在跑，占用只有控制服务和机器人本身。")
        return "\n".join(rows)

    def _plugins(self, inst: Instance) -> str:
        plugins = self.manager.plugins(inst.id)
        if not plugins:
            return f"【{inst.name}】plugins 目录里没有找到 jar"
        lines = []
        for p in plugins:
            if p.web:
                flag = "🟢 面板在线" if p.port_open else "⚪ 面板未响应"
                lines.append(f"· {p.name} {p.version} — {p.web.label}（{flag}）")
            else:
                lines.append(f"· {p.name} {p.version}")
        web = sum(1 for p in plugins if p.web)
        return f"【{inst.name}】共 {len(plugins)} 个插件，{web} 个带网页界面：\n" + "\n".join(lines[:40])

    # ------------------------------------------------------------------ 供 API 调用
    @staticmethod
    def mentioned(payload: dict[str, Any]) -> bool:
        """这条消息有没有 @ 机器人（兼容数组 message 与原始 CQ 码两种上报格式）。"""
        self_id = str(payload.get("self_id", "") or "")
        if not self_id:
            return False
        segs = payload.get("message")
        if isinstance(segs, list):
            for seg in segs:
                if not isinstance(seg, dict) or seg.get("type") != "at":
                    continue
                qq = str((seg.get("data") or {}).get("qq", "") or "")
                if qq and qq == self_id:
                    return True
        raw = str(payload.get("raw_message") or "")
        return f"[CQ:at,qq={self_id}]" in raw

    def onebot_reply(self, payload: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
        """返回 (回复文本, 发送目标)，非消息事件返回 None。"""
        if payload.get("post_type") != "message":
            return None
        user_id = str(payload.get("user_id", ""))
        if str(payload.get("self_id", "")) == user_id:
            return None  # 别回自己，避免自问自答
        text = payload.get("raw_message") or payload.get("message") or ""
        if isinstance(text, list):  # 数组格式的 message
            text = " ".join(str(seg.get("data", {}).get("text", "")) for seg in text if isinstance(seg, dict))
        text = str(text)
        text = re.sub(r"\[CQ:at,[^\]]*\]", " ", text).strip()  # 去掉 @机器人 的 CQ 码
        is_group = payload.get("message_type") == "group"
        if is_group and getattr(self.store.settings, "bot_mention_only", True) \
                and not self.mentioned(payload):
            # 艾特唤醒：群里没 @ 机器人就当没看见，避免刷屏时被误触发。
            log.info("OneBot 群里没 @ 机器人，忽略 user=%s group=%s", user_id, payload.get("group_id") or "")
            return None
        log.info("OneBot 收到消息 user=%s group=%s text=%r", user_id, payload.get("group_id") or "", text[:80])
        sender = payload.get("sender") or {}
        reply = self.handle(
            text,
            user_id,
            role=str(sender.get("role") or ""),
            is_group=payload.get("message_type") == "group",
        )
        if payload.get("message_type") == "group":
            return reply, {"type": "group", "group_id": payload.get("group_id")}
        return reply, {"type": "private", "user_id": payload.get("user_id")}