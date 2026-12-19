"""OneBot v11 连接的“体检”工具：给设置页的「测试连接」用。

现实中框架五花八门：
- SnowLuma / LLOneBot / Lagrange 的 HTTP API 通常只认 **POST** {"action": ...}；
  直接 GET /get_login_info 会拿到 404 页面甚至空响应，历史上这里会抛
  JSONDecodeError，用户只看到一行英文，根本不知道怎么办。
- 有的框架只开了正向 WebSocket，HTTP 端口上其实是 Web 控制台。

所以这里不假设协议，按「标准 POST → POST /get_login_info → GET → get_status」
依次试，并且把「不是 JSON」的情况翻译成人话；顺带探一次 WebSocket，
告诉用户该把地址改成 ws:// 还是去框架里开 HTTP API。
"""
from __future__ import annotations

import json
import socket
from typing import Any
from urllib.parse import urlparse

import requests

TIMEOUT = 5


def normalize(base: str) -> str:
    base = (base or "").strip()
    if not base:
        return ""
    if "://" not in base:
        base = "http://" + base
    return base.rstrip("/")


def split_host_port(base: str) -> tuple[str, int, str]:
    parsed = urlparse(normalize(base))
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme in ("https", "wss") else 80)
    return host, port, parsed.scheme


def tcp_ok(host: str, port: int, timeout: float = 4) -> tuple[bool, str]:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, ""
    except OSError as exc:
        return False, f"{type(exc).__name__}: {exc}"


def _headers(token: str, style: str = "bearer") -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}" if style == "bearer" else token
    return headers


def _body_kind(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return "empty"
    if stripped.startswith(("{", "[")):
        return "json"
    if stripped.startswith("<"):
        return "html"
    return "text"


def probe_http(base: str, token: str = "", timeout: int = TIMEOUT) -> dict[str, Any]:
    """试几种常见的 OneBot HTTP 写法，返回可直接展示给人看的结果。"""
    base = normalize(base)
    action = {"action": "get_login_info", "params": {}, "echo": "deck-probe"}
    attempts: list[tuple[str, str, dict[str, Any] | None, str]] = [
        ("POST", "", action, "bearer"),
        ("POST", "/get_login_info", action, "bearer"),
        ("GET", "/get_login_info", None, "bearer"),
        ("POST", "", action, "raw"),
        ("POST", "", {"action": "get_status", "params": {}, "echo": "deck-probe"}, "bearer"),
        ("GET", "/get_status", None, "bearer"),
    ]
    first_bad: dict[str, Any] | None = None
    for method, path, payload, style in attempts:
        url = base + path
        try:
            if method == "POST":
                r = requests.post(url, headers=_headers(token, style), json=payload, timeout=timeout)
            else:
                r = requests.get(url, headers=_headers(token, style), timeout=timeout)
        except requests.RequestException as exc:
            return {"ok": False, "kind": "unreachable", "detail": f"{type(exc).__name__}: {exc}",
                    "url": url}
        if r.status_code in (401, 403):
            return {"ok": False, "kind": "auth", "url": url, "method": method,
                    "status_code": r.status_code,
                    "detail": " ".join((r.text or "").split())[:160]}
        text = r.text or ""
        kind = _body_kind(text)
        if kind == "json":
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            if isinstance(data, dict):
                retcode = data.get("retcode", data.get("status"))
                info = data.get("data") if isinstance(data.get("data"), dict) else {}
                if retcode in (0, "ok", None) and (info or data.get("status") == "ok"):
                    return {
                        "ok": True, "kind": "json", "url": url, "method": method,
                        "nickname": info.get("nickname") or info.get("name") or "",
                        "user_id": info.get("user_id") or "",
                        "retcode": retcode,
                    }
                if retcode in (1, 100, 401, 403) or r.status_code in (401, 403):
                    return {"ok": False, "kind": "auth", "url": url, "method": method,
                            "status_code": r.status_code,
                            "detail": str(data)[:200]}
                if first_bad is None:
                    first_bad = {"ok": False, "kind": "retcode", "url": url, "method": method,
                                 "status_code": r.status_code, "detail": str(data)[:200]}
        elif first_bad is None or (r.status_code == 200 and first_bad.get("status_code") != 200):
            # 先记住第一个失败，但 200 的响应更有说服力（405 只是方法不对，
            # 真正返回网页的那次才能告诉用户「这是控制台，不是 API」）。
            snippet = " ".join(text.strip().split())[:140]
            ctype = r.headers.get("Content-Type", "")
            if "html" in ctype.lower() and kind == "text":
                kind = "html"
            first_bad = {"ok": False, "kind": kind, "url": url, "method": method,
                         "status_code": r.status_code,
                         "content_type": ctype,
                         "snippet": snippet}
    return first_bad or {"ok": False, "kind": "empty", "detail": "没有任何响应内容", "url": base}


def probe_ws(base: str, token: str = "", timeout: int = 6) -> dict[str, Any]:
    """试一次 WebSocket 握手：能连上就说明这个端口是正向 WS，而不是 HTTP API。"""
    import asyncio

    url = normalize(base)
    if url.startswith("http"):
        url = "ws" + url[len("http"):]
    elif not url.startswith(("ws://", "wss://")):
        url = "ws://" + url

    async def run() -> dict[str, Any]:
        from aiohttp import ClientSession, ClientTimeout

        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            timeout_cfg = ClientTimeout(total=timeout)
            async with ClientSession(timeout=timeout_cfg) as session:
                async with session.ws_connect(url, headers=headers, heartbeat=None) as ws:
                    await ws.receive(timeout=1)
                    return {"ok": True, "url": url}
        except Exception as exc:  # noqa: BLE001 - 各种握手错误都归到一句话
            return {"ok": False, "url": url, "detail": f"{type(exc).__name__}: {exc}"}

    def _run_isolated() -> dict[str, Any]:
        """在新线程里跑，避免调用方已经身处事件循环时 asyncio.run 直接报错。"""
        import threading

        box: dict[str, Any] = {}

        def target() -> None:
            try:
                box.update(asyncio.run(run()))
            except Exception as exc:  # noqa: BLE001
                box.update({"ok": False, "url": url, "detail": f"{type(exc).__name__}: {exc}"})

        th = threading.Thread(target=target, name="probe-ws", daemon=True)
        th.start()
        th.join(timeout + 3)
        if th.is_alive():
            return {"ok": False, "url": url, "detail": "握手超时"}
        return box or {"ok": False, "url": url, "detail": "握手没有返回"}

    try:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(run())
        return _run_isolated()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "url": url, "detail": f"{type(exc).__name__}: {exc}"}
