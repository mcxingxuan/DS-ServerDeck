"""内置远程控制 API（aiohttp）：
- REST + 长轮询给手机/第三方客户端
- OneBot v11 webhook 给 QQ 机器人
- 可选的手机遥控面板 /m

整个服务跑在独立线程里，UI 关掉也不影响（headless 模式）。
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
from urllib.parse import quote
import threading
import time
from pathlib import Path
from typing import Any

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web

from ..config import APP_NAME, APP_NAME_CN, ASSETS_DIR, VERSION
from ..core.bus import EventBus
from ..core.discovery import local_ip
from .. import i18n
from ..core import botlog
from ..core.server import ServerManager
from ..core.store import Store
from .bot import BotRouter
from .qqbot import QQOfficialBot

log = logging.getLogger(__name__)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, X-Token",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
}


class ControlServer:
    def __init__(self, store: Store, manager: ServerManager, bus: EventBus) -> None:
        self.store = store
        self.manager = manager
        self.bus = bus
        self.bot = BotRouter(store, manager)
        self.qqbot = QQOfficialBot(store, self.bot)
        self.port: int = int(store.settings.api_port)
        self.error: str = ""
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._runner: web.AppRunner | None = None
        self._ready = threading.Event()
        self._started = False
        self._session: ClientSession | None = None
        self._tasks: set[asyncio.Task] = set()
        self._onebot_ws = None
        self._onebot_in = None            # 反向 WS：框架连进来的那条连接
        self.onebot_state: tuple[str, str] = ("idle", "未启动")
        # 上报模式没有长连接，只能靠“最近一次收到事件”判断通不通
        self.onebot_last: float = 0.0
        self.onebot_count: int = 0
        self.onebot_who: str = ""
        self._lifecycle_lock = threading.Lock()

    # ------------------------------------------------------------------ 生命周期
    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and self._started)

    @property
    def token(self) -> str:
        return self.store.settings.api_token

    @property
    def base_url(self) -> str:
        host = "127.0.0.1" if self.store.settings.api_host in ("0.0.0.0", "::") else self.store.settings.api_host
        return f"http://{host}:{self.port}"

    @property
    def lan_url(self) -> str:
        return f"http://{local_ip()}:{self.port}"

    # ------------------------------------------------------------------ 上报地址
    def report_urls(self) -> tuple[str, str]:
        """返回 (HTTP 上报地址, 反向 WS 地址)，给设置页显示 / 复制。

        这两个地址是**填在 QQ 框架里**的，和「API / WS 地址」正好相反：
        那边写 ws:// 就是框架主动连过来（反向 WS），写 http:// 就是框架 POST 事件过来。
        """
        base = self.base_url
        ws_base = "ws" + base[len("http"):]
        token = (self.store.settings.onebot_token or "").strip()
        tail = f"?access_token={quote(token)}" if token else ""
        return f"{base}/onebot/event{tail}", f"{ws_base}/onebot/ws{tail}"

    def onebot_activity(self) -> str:
        """最近一次收到 OneBot 事件的时间描述，用于状态栏。"""
        if not self.onebot_last:
            return ""
        ago = max(0, int(time.time() - self.onebot_last))
        if ago < 60:
            return f"{ago} 秒前"
        if ago < 3600:
            return f"{ago // 60} 分钟前"
        return f"{ago // 3600} 小时前"

    def start(self) -> tuple[bool, str]:
        with self._lifecycle_lock:
            return self._start_locked()

    def _start_locked(self) -> tuple[bool, str]:
        # QQ 官方机器人不吃本地端口，远程控制关掉也照常连
        try:
            self.qqbot.start()
        except Exception:  # noqa: BLE001
            log.exception("启动 QQ 官方机器人失败")

        if self.running:
            return True, self.base_url
        if not self.store.settings.api_enabled and not self.store.settings.onebot_enabled:
            return False, "远程控制已关闭"

        self.port = int(self.store.settings.api_port)
        self.error = ""
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, name="control-api", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=5)
        if self.error:
            return False, self.error
        self._started = True
        return True, self.base_url

    def stop(self) -> None:
        with self._lifecycle_lock:
            self._stop_locked()

    def _stop_locked(self, keep_bot: bool = False) -> None:
        if not keep_bot:
            try:
                self.qqbot.stop()
            except Exception:  # noqa: BLE001
                log.exception("停止 QQ 官方机器人失败")
        if self._loop and self._loop.is_running():
            ws = self._onebot_ws
            if ws is not None:
                try:
                    self._loop.call_soon_threadsafe(lambda: asyncio.ensure_future(ws.close()))
                except Exception:
                    pass
            ws_in = self._onebot_in
            if ws_in is not None:
                try:
                    self._loop.call_soon_threadsafe(lambda: asyncio.ensure_future(ws_in.close()))
                except Exception:
                    pass
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=4)
        self._thread = None
        self._loop = None
        self._started = False

    # ------------------------------------------------------------------ aiohttp
    def _run(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        try:
            app = self._build_app()
            self._runner = web.AppRunner(app)
            loop.run_until_complete(self._runner.setup())
            site = web.TCPSite(self._runner, self.store.settings.api_host, self.port)
            loop.run_until_complete(site.start())
            try:
                sockets = getattr(site._server, "sockets", None) or []
                if sockets:
                    self.port = sockets[0].getsockname()[1]
            except Exception:
                pass
            self._ready.set()
            log.info("控制 API 已启动：%s", self.base_url)
            loop.create_task(self._onebot_ws_loop())
            loop.run_forever()
        except OSError as exc:
            self.error = f"端口 {self.port} 无法监听：{exc}"
            log.error(self.error)
            self._ready.set()
        except Exception as exc:  # noqa: BLE001
            self.error = f"控制服务启动失败：{exc}"
            log.exception("控制服务启动失败")
            self._ready.set()
        finally:
            try:
                if self._runner:
                    loop.run_until_complete(self._runner.cleanup())
            except Exception:
                pass
            try:
                loop.close()
            except Exception:
                pass

    def _check_token(self, request: web.Request) -> bool:
        token = self.token
        if not token:
            return False
        supplied = request.headers.get("X-Token") or ""
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            supplied = auth[7:].strip()
        if not supplied:
            supplied = request.query.get("token", "")
        if not supplied:
            supplied = request.cookies.get("mcsd_token", "")
        return hmac.compare_digest(supplied, token)

    def _build_app(self) -> web.Application:
        @web.middleware
        async def guard(request: web.Request, handler):
            if request.method == "OPTIONS":
                return web.Response(status=204, headers=CORS_HEADERS)
            if request.path == "/m" and not self.store.settings.mobile_panel:
                return web.Response(status=403, text="手机遥控面板未启用，请在桌面端 设置 → 远程控制 里打开。")
            need_auth = (request.path.startswith("/api/") and request.path != "/api/ping")
            if request.path == "/m":
                need_auth = True
            if need_auth and not self._check_token(request):
                return web.json_response({"error": "unauthorized", "hint": "在请求头带 X-Token / Bearer，或在 URL 上加 ?token="},
                                         status=401, headers=CORS_HEADERS)
            try:
                response = await handler(request)
            except web.HTTPException:
                raise
            except Exception as exc:  # noqa: BLE001
                log.exception("API 处理失败: %s", request.path)
                return web.json_response({"error": str(exc)}, status=500, headers=CORS_HEADERS)
            for k, v in CORS_HEADERS.items():
                response.headers.setdefault(k, v)
            return response

        app = web.Application(middlewares=[guard])
        app.router.add_get("/", self._index)
        app.router.add_get("/api/ping", self._ping)
        app.router.add_get("/api/snapshot", self._snapshot)
        app.router.add_get("/api/instances", self._instances)
        app.router.add_get("/api/instances/{iid}", self._instance_detail)
        app.router.add_post("/api/instances/{iid}/action", self._action)
        app.router.add_post("/api/instances/{iid}/command", self._command)
        app.router.add_get("/api/instances/{iid}/logs", self._logs)
        app.router.add_get("/api/instances/{iid}/plugins", self._plugins)
        app.router.add_post("/api/instances/{iid}/plugins/rescan", self._plugins_rescan)
        app.router.add_get("/m", self._mobile)
        app.router.add_post("/onebot/event", self._onebot_event)
        # 反向 WS：框架把上报地址填成 ws://…:8720/onebot/ws 时连这里。
        # 两个路径都收，用户照抄 SnowLuma 提示里的 /onebot/event 也能用。
        app.router.add_get("/onebot/ws", self._onebot_ws_in)
        app.router.add_get("/onebot/event", self._onebot_ws_in)
        return app

    # ------------------------------------------------------------------ 路由实现
    async def _index(self, request: web.Request) -> web.Response:
        return web.json_response({
            "app": APP_NAME,
            "app_cn": APP_NAME_CN,
            "version": VERSION,
            "instances": len(self.store.instances),
            "docs": "/api/snapshot（需 token）",
            "mobile": "/m" if self.store.settings.mobile_panel else "disabled",
        })

    async def _ping(self, request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "app": APP_NAME, "version": VERSION, "time": time.time()})

    async def _snapshot(self, request: web.Request) -> web.Response:
        include_plugins = request.query.get("plugins") in ("1", "true", "yes")
        instances = await asyncio.to_thread(self.manager.snapshots, include_plugins)
        for inst in instances:
            tail = self.manager.logs(inst["id"], since=0, limit=6)
            inst["log_tail"] = [e["line"] for e in tail["lines"]]
        return web.json_response({
            "app": APP_NAME,
            "version": VERSION,
            "time": time.time(),
            "host": local_ip(),
            "instances": instances,
        })

    async def _instances(self, request: web.Request) -> web.Response:
        return web.json_response({"instances": await asyncio.to_thread(self.manager.snapshots, True)})

    async def _instance_detail(self, request: web.Request) -> web.Response:
        iid = request.match_info["iid"]
        inst = self.store.get(iid)
        if not inst:
            return web.json_response({"error": "instance not found"}, status=404)
        rt = self.manager.runtime(iid)
        data = rt.summary() if rt else {}
        data["config"] = inst.to_dict()
        return web.json_response(data)

    async def _action(self, request: web.Request) -> web.Response:
        iid = request.match_info["iid"]
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        action = str(payload.get("action", "")).lower()
        handlers = {
            "start": self.manager.start,
            "stop": self.manager.stop,
            "restart": self.manager.restart,
            "kill": self.manager.kill,
        }
        if action not in handlers:
            return web.json_response({"error": f"unknown action: {action}"}, status=400)
        ok, msg = await asyncio.to_thread(handlers[action], iid)
        return web.json_response({"ok": ok, "message": msg}, status=200 if ok else 409)

    async def _command(self, request: web.Request) -> web.Response:
        iid = request.match_info["iid"]
        payload = await request.json()
        cmd = str(payload.get("command", ""))
        ok, msg = await asyncio.to_thread(self.manager.command, iid, cmd)
        return web.json_response({"ok": ok, "message": msg}, status=200 if ok else 409)

    async def _logs(self, request: web.Request) -> web.Response:
        iid = request.match_info["iid"]
        since = int(request.query.get("since", 0) or 0)
        limit = min(2000, max(1, int(request.query.get("limit", 300) or 300)))
        data = await asyncio.to_thread(self.manager.logs, iid, since, limit)
        return web.json_response(data)

    async def _plugins(self, request: web.Request) -> web.Response:
        iid = request.match_info["iid"]
        force = request.query.get("force") in ("1", "true")
        plugins = await asyncio.to_thread(self.manager.plugins, iid, force)
        return web.json_response({"plugins": [p.to_dict() for p in plugins]})

    async def _plugins_rescan(self, request: web.Request) -> web.Response:
        iid = request.match_info["iid"]
        plugins = await asyncio.to_thread(self.manager.plugins, iid, True)
        return web.json_response({"ok": True, "count": len(plugins),
                                  "plugins": [p.to_dict() for p in plugins]})

    async def _mobile(self, request: web.Request) -> web.Response:
        if not self.store.settings.mobile_panel:
            return web.Response(status=403, text="手机遥控面板未启用，请在桌面端 设置 → 远程控制 里打开。")
        path = Path(ASSETS_DIR) / "mobile.html"
        if not path.is_file():
            return web.Response(status=500, text="mobile.html 缺失")
        html = path.read_text(encoding="utf-8").replace("__APP_NAME__", APP_NAME_CN).replace("__VERSION__", VERSION)
        return web.Response(text=html, content_type="text/html", charset="utf-8")

    # ------------------------------------------------------------------ OneBot
    # ------------------------------------------------------------------ OneBot 正向 WS
    def _onebot_target(self) -> tuple[str, str]:
        s = self.store.settings
        if not s.onebot_enabled:
            return "", ""
        api = (s.onebot_api or "").strip()
        if api and "://" not in api:
            api = f"http://{api}"
        return api, (s.onebot_token or "").strip()

    async def _onebot_ws_loop(self) -> None:
        """配置成 ws:// 时主动连 OneBot 实现（SnowLuma / Lagrange / LLOneBot 等）的正向 WebSocket。"""
        while self._loop is not None and self._loop.is_running():
            url, token = self._onebot_target()
            if not url.lower().startswith(("ws://", "wss://")):
                # 没填 ws:// 就走「框架推消息」的两条路：反向 WS 已连 或 HTTP 上报。
                # 这里不能把状态改回 idle，否则设置页测通了、状态栏还显示“等待连接”。
                if self._onebot_in is not None:
                    self.onebot_state = ("ok", "反向 WS 已连接（框架 → 本程序）")
                elif self.onebot_last:
                    self.onebot_state = ("http", "上报模式 · 最近一次上报 " + self.onebot_activity())
                else:
                    if self.onebot_state[0] != "http":
                        botlog.add("OneBot", "等框架推消息：把上报地址填 ws://IP:端口/onebot/ws（推荐）或 http://IP:端口/onebot/event")
                    self.onebot_state = ("http", "已就绪，等框架上报")
                await asyncio.sleep(3)
                continue
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            candidates = [url]
            if token and "access_token=" not in url:
                sep = "&" if "?" in url else "?"
                candidates.append(f"{url}{sep}access_token={quote(token)}")
            try:
                async with ClientSession(timeout=ClientTimeout(total=None, sock_connect=8)) as sess:
                    ws = None
                    last_exc: Exception | None = None
                    for cand in candidates:
                        try:
                            ws = await sess.ws_connect(cand, headers=headers, heartbeat=30)
                            break
                        except Exception as wexc:  # noqa: BLE001
                            last_exc = wexc
                    if ws is None:
                        raise last_exc or RuntimeError("无法建立 WebSocket")
                    async with ws:
                        self._onebot_ws = ws
                        self.onebot_state = ("ok", f"已连接 {url}")
                        log.info("OneBot 正向 WS 已连接：%s", url)
                        botlog.add("OneBot", f"已连接 {url}" + ("（带 token）" if token else "（无 token）"))
                        async for msg in ws:
                            if msg.type == WSMsgType.TEXT:
                                try:
                                    payload = json.loads(msg.data)
                                except json.JSONDecodeError:
                                    continue
                                self.onebot_last = time.time()
                                self.onebot_count += 1
                                if not self.onebot_who and payload.get("self_id"):
                                    self.onebot_who = str(payload.get("self_id"))
                                if payload.get("post_type"):
                                    task = asyncio.create_task(self._onebot_dispatch(payload))
                                    self._tasks.add(task)
                                    task.add_done_callback(self._tasks.discard)
                            elif msg.type in (WSMsgType.ERROR, WSMsgType.CLOSED):
                                break
            except asyncio.CancelledError:
                self.onebot_state = ("idle", "已停止")
                botlog.add("OneBot", "已停止连接")
                return
            except Exception as exc:  # noqa: BLE001
                text = str(exc) or type(exc).__name__
                if self.onebot_state != ("error", text):
                    botlog.add("OneBot", f"连接失败：{text}（5 秒后重试）")
                self.onebot_state = ("error", text)
                log.warning("OneBot WS 连接失败：%s（5 秒后重试）", text)
            finally:
                self._onebot_ws = None
            await asyncio.sleep(5)

    def reload_onebot(self) -> None:
        """设置改完后立刻按新地址重连。"""
        self.onebot_state = ("idle", "重连中…")
        loop = self._loop
        if loop is not None and loop.is_running():
            loop.call_soon_threadsafe(lambda: None)

    def _onebot_token_ok(self, request: web.Request) -> bool:
        token = (self.store.settings.onebot_token or "").strip()
        if not token:
            return True
        supplied = request.query.get("access_token", "") or ""
        auth = request.headers.get("Authorization", "")
        if not supplied and auth.lower().startswith("bearer "):
            supplied = auth[7:].strip()
        if not supplied:
            supplied = auth.strip()
        return hmac.compare_digest(supplied, token)

    async def _onebot_ws_in(self, request: web.Request) -> web.StreamResponse:
        """反向 WS：QQ 框架主动连进来（SnowLuma 上报地址填 ws://IP:端口/onebot/ws）。

        和 HTTP 上报相比，这条是真连接：断了能看出来，也能顺着同一条连接回消息。
        """
        if not self.store.settings.onebot_enabled:
            return web.Response(status=403, text="OneBot 未启用")
        if not self._onebot_token_ok(request):
            botlog.add("OneBot", "反向 WS 被拒：access_token 不匹配")
            return web.Response(status=401, text="bad token")

        ws = web.WebSocketResponse(heartbeat=30, max_msg_size=4 * 1024 * 1024)
        await ws.prepare(request)
        # 只保留最新一条，旧的多半是框架重连没断干净
        self._onebot_in = ws
        self.onebot_state = ("ok", "反向 WS 已连接（框架 → 本程序）")
        botlog.add("OneBot", f"反向 WS 已连接：{request.remote}")
        log.info("OneBot 反向 WS 已连接：%s", request.remote)
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        payload = json.loads(msg.data)
                    except json.JSONDecodeError:
                        continue
                    self.onebot_last = time.time()
                    self.onebot_count += 1
                    if not self.onebot_who and payload.get("self_id"):
                        self.onebot_who = str(payload.get("self_id"))
                    if payload.get("post_type"):
                        task = asyncio.create_task(self._onebot_dispatch(payload))
                        self._tasks.add(task)
                        task.add_done_callback(self._tasks.discard)
                elif msg.type in (WSMsgType.ERROR, WSMsgType.CLOSED):
                    break
        finally:
            if self._onebot_in is ws:
                self._onebot_in = None
                self.onebot_state = ("idle", "反向 WS 已断开，等框架重连")
                botlog.add("OneBot", "反向 WS 已断开，等框架重连")
        return ws

    async def _onebot_event(self, request: web.Request) -> web.Response:
        settings = self.store.settings
        body = await request.read()
        if settings.onebot_secret:
            sig = request.headers.get("X-Signature", "")
            expect = "sha1=" + hmac.new(settings.onebot_secret.encode(), body, hashlib.sha1).hexdigest()
            if not hmac.compare_digest(sig, expect):
                botlog.add("OneBot", "上报被拒：X-Signature 不匹配（Secret 填错了？）")
                return web.Response(status=403, text="bad signature")
        try:
            payload = json.loads(body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return web.Response(status=400, text="bad json")
        self.onebot_last = time.time()
        self.onebot_count += 1
        if not self.onebot_who and payload.get("self_id"):
            self.onebot_who = str(payload.get("self_id"))
        if self._onebot_in is None and self.onebot_state[0] != "ok":
            self.onebot_state = ("http", "上报模式 · 最近一次上报 " + self.onebot_activity())
        task = asyncio.create_task(self._onebot_dispatch(payload))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return web.Response(status=204)

    async def _onebot_dispatch(self, payload: dict[str, Any]) -> None:
        try:
            sender = (payload.get("sender") or {}).get("nickname") or payload.get("user_id")
            where = (i18n.tf("群 {0}", payload.get("group_id"))
                     if payload.get("message_type") == "group" else i18n.tr("私聊"))
            text_in = str(payload.get("raw_message") or "").strip()
            if payload.get("post_type") == "message" and text_in:
                botlog.add("OneBot", f"收到 {where} {sender}：{text_in[:80]}")
            result = await asyncio.to_thread(self.bot.onebot_reply, payload)
            if not result:
                if payload.get("post_type") == "message":
                    botlog.add("OneBot", "消息未匹配指令，忽略")
                return
            reply, target = result
            botlog.add("OneBot", f"回复：{reply.splitlines()[0][:80]}")
            await self._onebot_send(reply, target)
        except Exception as exc:  # noqa: BLE001
            botlog.add("OneBot", f"处理消息出错：{exc}")
            log.exception("处理机器人消息失败")

    async def _onebot_send(self, text: str, target: dict[str, Any]) -> None:
        kind = target.get("type", "private")
        settings = self.store.settings
        if not settings.onebot_enabled:
            return
        if self._session is None or self._session.closed:
            self._session = ClientSession(timeout=ClientTimeout(total=8))
        # 反向 WS 连进来时优先走这条连接：框架那边不用再开 HTTP 服务也能回话
        ws = self._onebot_ws or self._onebot_in
        if ws is not None and not ws.closed:
            action = f"send_{kind}_msg"
            params: dict[str, Any] = {"message": text}
            if kind == "group":
                params["group_id"] = target.get("group_id")
            else:
                params["user_id"] = target.get("user_id")
            try:
                await ws.send_json({"action": action, "params": params})
                log.info("OneBot(WS) 已回复 %s 字", len(text))
                botlog.add("OneBot", f"已通过 WS 发送 {action}")
                return
            except Exception:  # noqa: BLE001
                log.warning("OneBot WS 发送失败，改用 HTTP API")

        raw = (settings.onebot_api or "").strip()
        if raw and "://" not in raw:
            raw = f"http://{raw}"
        base = raw.rstrip("/")
        if not base:
            botlog.add("OneBot", "回复没发出去：没有 HTTP API 地址，反向 WS 也断了")
            return
        url = f"{base}/send_{kind}_msg"
        body: dict[str, Any] = {"message": text, "auto_escape": False}
        if kind == "group":
            body["group_id"] = target.get("group_id")
        else:
            body["user_id"] = target.get("user_id")
        headers = {"Authorization": f"Bearer {settings.onebot_token}"} if settings.onebot_token else {}
        try:
            async with self._session.post(url, json=body, headers=headers) as resp:
                if resp.status >= 400:
                    body_text = (await resp.text())[:160]
                    log.warning("OneBot 发送失败 %s: %s", resp.status, body_text)
                    botlog.add("OneBot", f"发送失败 HTTP {resp.status}：{body_text}")
                else:
                    log.info("OneBot 已回复 %s 字 -> %s", len(text), url)
                    botlog.add("OneBot", f"已通过 HTTP 发送到 {url}")
        except Exception as exc:  # noqa: BLE001
            log.warning("OneBot 发送异常：%s", exc)
            botlog.add("OneBot", f"发送异常：{exc}")