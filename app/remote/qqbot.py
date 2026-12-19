"""QQ 官方机器人（QQ 开放平台）接入：WebSocket 收消息 + REST 被动回复。

与 OneBot 的区别：
- 鉴权不是 token 直连，而是 AppID + AppSecret 换 access_token（约 2 小时过期）；
- 收消息走官方 WebSocket 网关，不需要公网 IP，也不用装第三方 OneBot 实现；
- 回复是“被动消息”，必须在收到事件后带上 msg_id 回给同一个会话；
- 用户身份是 member_openid / user_openid，不是 QQ 号。

指令解析复用 BotRouter.handle()，只是管理员名单换成 qqbot_admins。
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
import time
from collections import deque
from typing import Any

from aiohttp import ClientSession, ClientTimeout, WSMsgType

from .. import i18n
from ..core import botlog
from ..core.store import Store
from .bot import BotRouter

log = logging.getLogger(__name__)

TOKEN_URL = "https://bots.qq.com/app/getAppAccessToken"
API_BASE = "https://api.sgroup.qq.com"
SANDBOX_BASE = "https://sandbox.api.sgroup.qq.com"

# 群聊 @ 机器人 + 单聊消息（GROUP_AND_C2C_EVENT）。
# 注意：不要额外带未开通的 intent，网关会直接以 4914 拒绝鉴权。
INTENTS = 1 << 25

_MENTION = re.compile(r"<@!?[^>\s]+>")
MAX_REPLY = 1800


class QQOfficialBot:
    """QQ 官方机器人。线程内自建事件循环，和桌面界面互不阻塞。"""

    def __init__(self, store: Store, router: BotRouter) -> None:
        self.store = store
        self.router = router
        self.state = "disabled"      # disabled / connecting / connected / error
        self.detail = ""
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ws = None
        self._stop = threading.Event()
        self._token = ""
        self._token_deadline = 0.0
        self._last_error = ""
        self._seen: deque[str] = deque(maxlen=500)

    # ------------------------------------------------------------------ 状态
    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def status_text(self) -> str:
        if not self.store.settings.qqbot_enabled:
            return "未启用"
        if self.state == "connected":
            return "已连接"
        if self.state == "connecting":
            return "连接中"
        if self.state == "error":
            return f"连接失败：{self.detail}" if self.detail else "连接失败"
        return "未启动"

    # ------------------------------------------------------------------ 生命周期
    def start(self) -> tuple[bool, str]:
        s = self.store.settings
        if not s.qqbot_enabled:
            self.state = "disabled"
            botlog.add("QQ", "未启用")
            return False, "QQ 官方机器人未启用"
        if not s.qqbot_app_id or not s.qqbot_app_secret:
            self.state = "error"
            self.detail = "缺少 AppID / AppSecret"
            botlog.add("QQ", "缺少 AppID / AppSecret，无法连接")
            return False, self.detail
        if self.running:
            return True, "QQ 官方机器人已在运行"

        self._stop.clear()
        self._last_error = ""
        self.state = "connecting"
        botlog.add("QQ", f"开始连接（AppID {s.qqbot_app_id}，{'沙箱' if s.qqbot_sandbox else '正式'}环境）")
        self._thread = threading.Thread(target=self._run, name="qqbot", daemon=True)
        self._thread.start()
        return True, "正在连接 QQ 开放平台"

    def stop(self) -> None:
        self._stop.set()
        loop = self._loop
        ws = self._ws
        if loop and loop.is_running():
            try:
                # 主动关掉长连接，否则 ws 读取会一直阻塞，线程退不出去
                if ws is not None:
                    loop.call_soon_threadsafe(lambda: asyncio.ensure_future(ws.close()))
                loop.call_soon_threadsafe(lambda: None)
            except RuntimeError:
                pass
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=3)
        self._thread = None
        self.state = "disabled"
        self.detail = ""

    def reload(self) -> tuple[bool, str]:
        self.stop()
        return self.start()

    # ------------------------------------------------------------------ 线程主体
    def _run(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._main())
        except Exception as exc:  # noqa: BLE001
            log.exception("QQ 官方机器人异常退出")
            self.state = "error"
            self.detail = str(exc)
        finally:
            self._ws = None
            try:
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:  # noqa: BLE001
                pass
            loop.close()
            self._loop = None

    async def _main(self) -> None:
        backoff = 3
        async with ClientSession(timeout=ClientTimeout(total=20)) as session:
            self._session = session
            while not self._stop.is_set():
                try:
                    token = await self._access_token(session)
                    gateway = await self._gateway(session, token)
                    self.state = "connecting"
                    await self._listen(session, token, gateway)
                    backoff = 3
                except Exception as exc:  # noqa: BLE001
                    self._last_error = str(exc)
                    self.state = "error"
                    self.detail = str(exc)[:120]
                    log.warning("QQ 官方机器人连接失败：%s", exc)
                    botlog.add("QQ", f"连接失败：{str(exc)[:160]}")
                if self._stop.is_set():
                    break
                await self._nap(backoff)
                backoff = min(backoff * 2, 60)
            self._session = None
        self.state = "disabled"

    async def _nap(self, seconds: float) -> None:
        """可被 stop() 立刻打断的等待，避免退出时卡在退避里。"""
        end = time.time() + seconds
        while not self._stop.is_set() and time.time() < end:
            await asyncio.sleep(0.2)

    # ------------------------------------------------------------------ 鉴权
    async def _access_token(self, session: ClientSession) -> str:
        if self._token and time.time() < self._token_deadline:
            return self._token
        s = self.store.settings
        payload = {"appId": s.qqbot_app_id, "clientSecret": s.qqbot_app_secret}
        async with session.post(TOKEN_URL, json=payload) as resp:
            text = await resp.text()
            if resp.status >= 400:
                raise RuntimeError(f"获取 access_token 失败 {resp.status}: {text[:120]}")
            data = json.loads(text)
        token = data.get("access_token")
        if not token:
            raise RuntimeError(f"access_token 响应异常：{text[:120]}")
        expires = int(data.get("expires_in", 7200) or 7200)
        self._token = token
        self._token_deadline = time.time() + max(60, expires - 120)
        log.info("QQ 官方机器人已获取 access_token（%s 秒有效）", expires)
        return token

    def _api_base(self) -> str:
        return SANDBOX_BASE if self.store.settings.qqbot_sandbox else API_BASE

    async def _gateway(self, session: ClientSession, token: str) -> str:
        headers = {"Authorization": f"QQBot {token}"}
        async with session.get(f"{self._api_base()}/gateway", headers=headers) as resp:
            data = await resp.json(content_type=None)
        url = (data or {}).get("url")
        if not url:
            raise RuntimeError(f"获取网关地址失败：{data}")
        return url

    # ------------------------------------------------------------------ WebSocket
    async def _listen(self, session: ClientSession, token: str, url: str) -> None:
        seq: int | None = None
        heartbeat: asyncio.Task | None = None
        try:
            async with session.ws_connect(url, heartbeat=None, max_msg_size=0) as ws:
                self._ws = ws
                async for msg in ws:
                    if msg.type in (WSMsgType.CLOSED, WSMsgType.ERROR):
                        log.warning("QQ 网关断开：code=%s msg=%s", ws.close_code, msg.data)
                        self.detail = f"网关断开 {ws.close_code}"
                    if self._stop.is_set():
                        await ws.close()
                        break
                    if msg.type != WSMsgType.TEXT:
                        if msg.type in (WSMsgType.CLOSED, WSMsgType.ERROR):
                            break
                        continue
                    try:
                        payload = json.loads(msg.data)
                    except json.JSONDecodeError:
                        continue
                    op = payload.get("op")
                    if payload.get("s") is not None:
                        seq = payload.get("s")
                    if op == 10:  # hello
                        interval = int(payload.get("d", {}).get("heartbeat_interval", 30000)) / 1000
                        if heartbeat:
                            heartbeat.cancel()
                        heartbeat = asyncio.create_task(self._heartbeat(ws, interval, lambda: seq))
                        await ws.send_json({
                            "op": 2,
                            "d": {
                                "token": f"QQBot {token}",
                                "intents": INTENTS,
                                "shard": [0, 1],
                                "properties": {},
                            },
                        })
                    elif op == 0:  # dispatch
                        event = payload.get("t") or ""
                        if event == "READY":
                            self.state = "connected"
                            self.detail = ""
                            botlog.add("QQ", "已上线（READY）"
                                       + (f"，机器人 {(payload.get('d') or {}).get('user', {}).get('username', '')}"
                                          if (payload.get("d") or {}).get("user") else ""))
                            log.info("QQ 官方机器人已上线：%s", (payload.get("d") or {}).get("user", {}).get("username", ""))
                        elif event in ("GROUP_ADD_ROBOT", "FRIEND_ADD_ROBOT", "C2C_MSG_RECEIVE"):
                            log.info("QQ 机器人被添加：%s", event)
                        elif event == "GROUP_MESSAGE_CREATE" and getattr(
                                self.store.settings, "bot_mention_only", True):
                            # 艾特唤醒：群里没 @ 机器人的普通消息直接不看。
                            log.info("QQ 群里没 @ 机器人，忽略")
                        elif event in ("GROUP_AT_MESSAGE_CREATE", "C2C_MESSAGE_CREATE",
                                       "AT_MESSAGE_CREATE", "GROUP_MESSAGE_CREATE"):
                            asyncio.create_task(self._on_message(token, payload.get("d") or {}))
                    elif op == 11:
                        continue
                    elif op in (7, 9):  # 重连 / 会话失效
                        log.info("QQ 网关要求重连（op=%s）", op)
                        if op == 9:
                            self._token = ""
                        await ws.close()
                        break
        finally:
            if heartbeat:
                heartbeat.cancel()

    async def _heartbeat(self, ws, interval: float, get_seq) -> None:
        try:
            while True:
                await asyncio.sleep(interval)
                await ws.send_json({"op": 1, "d": get_seq()})
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ 收消息
    def _extract_text(self, data: dict[str, Any]) -> str:
        raw = str(data.get("content") or "")
        return _MENTION.sub("", raw).strip()

    def _target(self, data: dict[str, Any]) -> tuple[str | None, str | None]:
        """返回 (发送地址, 用户 openid)。"""
        group = data.get("group_openid")
        author = data.get("author") or {}
        user = author.get("member_openid") or author.get("user_openid") or ""
        if group:
            return f"{self._api_base()}/v2/groups/{group}/messages", user
        if user:
            return f"{self._api_base()}/v2/users/{user}/messages", user
        return None, user

    async def _on_message(self, token: str, data: dict[str, Any]) -> None:
        mid = str(data.get("id") or "")
        if mid:
            if mid in self._seen:      # 网关重连可能重投，按消息 ID 去重
                return
            self._seen.append(mid)
        text = self._extract_text(data)
        gid = data.get("group_openid")
        where = i18n.tf("群 {0}", gid) if gid else i18n.tr("私聊")
        botlog.add("QQ", i18n.tf("收到消息 {0}：{1}", where, text[:80]))
        author = data.get("author") or {}
        user_hint = author.get("member_openid") or author.get("user_openid") or ""
        log.info("QQ 收到消息 user=%s group=%s text=%r", user_hint, data.get("group_openid") or "", text[:80])
        if not text:
            return
        url, user = self._target(data)
        if not url:
            log.warning("QQ 消息缺少会话标识，忽略：%s", list(data.keys()))
            return
        try:
            data_sender = data.get("sender") or {}
            role = str(
                data_sender.get("member_role")
                or (data.get("author") or {}).get("member_role")
                or ""
            )
            reply = await asyncio.to_thread(
                self.router.handle,
                text,
                user,
                self.store.settings.qqbot_admins,
                role,
                bool(data.get("group_openid")),
                self.store.settings.bot_min_role,
            )
        except Exception:  # noqa: BLE001
            log.exception("QQ 官方机器人处理指令失败")
            return
        if not reply.strip():
            return
        await self._send(token, url, reply[:MAX_REPLY], mid)

    async def _send(self, token: str, url: str, content: str, msg_id: str) -> None:
        session = self._session
        if session is None or session.closed:
            return
        body = {"content": content, "msg_type": 0}
        if msg_id:
            body["msg_id"] = msg_id   # 被动回复必须带，且 5 分钟内有效
        headers = {"Authorization": f"QQBot {token}", "X-Union-Appid": self.store.settings.qqbot_app_id}
        try:
            async with session.post(url, json=body, headers=headers) as resp:
                if resp.status >= 400:
                    log.warning("QQ 官方机器人发送失败 %s：%s", resp.status, (await resp.text())[:160])
                    self.detail = f"发送失败 {resp.status}"
                else:
                    log.info("QQ 官方机器人已回复 %s 字", len(content))
        except Exception as exc:  # noqa: BLE001
            log.warning("QQ 官方机器人发送异常：%s", exc)