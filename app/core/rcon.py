"""纯标准库实现的 Source RCON 客户端（Minecraft 服务端 rcon）。"""
from __future__ import annotations

import socket
import struct
import threading

SERVERDATA_AUTH = 3
SERVERDATA_AUTH_RESPONSE = 8
SERVERDATA_EXECCOMMAND = 2
SERVERDATA_RESPONSE_VALUE = 0


class RconError(Exception):
    pass


class RconClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 25575, password: str = "", timeout: float = 4.0):
        self.host = host
        self.port = int(port)
        self.password = password or ""
        self.timeout = timeout
        self._sock: socket.socket | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ 基础收发
    def _recv_exact(self, n: int) -> bytes:
        assert self._sock is not None
        chunks = b""
        while len(chunks) < n:
            chunk = self._sock.recv(n - len(chunks))
            if not chunk:
                raise RconError("连接被关闭")
            chunks += chunk
        return chunks

    def _send(self, req_id: int, req_type: int, body: str) -> None:
        assert self._sock is not None
        payload = struct.pack("<ii", req_id, req_type) + body.encode("utf-8") + b"\x00\x00"
        self._sock.sendall(struct.pack("<i", len(payload)) + payload)

    def _recv_packet(self) -> tuple[int, int, str]:
        raw_len = self._recv_exact(4)
        length = struct.unpack("<i", raw_len)[0]
        if length < 10 or length > 1024 * 1024:
            raise RconError(f"非法的响应长度: {length}")
        data = self._recv_exact(length)
        req_id, resp_type = struct.unpack("<ii", data[:8])
        body = data[8:-2].decode("utf-8", "replace")
        return req_id, resp_type, body

    # ------------------------------------------------------------------ 对外接口
    def connect(self) -> "RconClient":
        self.close()
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        except OSError as exc:
            raise RconError(f"无法连接 {self.host}:{self.port} - {exc}") from exc
        sock.settimeout(self.timeout)
        self._sock = sock

        self._send(1, SERVERDATA_AUTH, self.password)
        try:
            req_id, _, _ = self._recv_packet()
        except socket.timeout as exc:
            raise RconError("RCON 认证超时，请检查密码") from exc
        if req_id == -1:
            self.close()
            raise RconError("RCON 密码错误")
        return self

    def command(self, cmd: str) -> str:
        with self._lock:
            if self._sock is None:
                raise RconError("RCON 未连接")
            self._send(2, SERVERDATA_EXECCOMMAND, cmd)
            chunks: list[str] = []
            # 大响应会被拆成多个包，用短超时判断结束
            self._sock.settimeout(1.0)
            try:
                while True:
                    _, _, body = self._recv_packet()
                    chunks.append(body)
                    self._sock.settimeout(0.15)
            except (socket.timeout, RconError):
                pass
            finally:
                if self._sock:
                    self._sock.settimeout(self.timeout)
            return "".join(chunks).strip()

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def __enter__(self) -> "RconClient":
        return self.connect()

    def __exit__(self, *exc) -> None:
        self.close()


def test_connection(host: str, port: int, password: str, timeout: float = 4.0) -> tuple[bool, str]:
    """给 UI 用的连通性测试。"""
    try:
        with RconClient(host, port, password, timeout) as rcon:
            out = rcon.command("list")
        return True, out or "已连接"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)