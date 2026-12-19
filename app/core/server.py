"""服务端进程托管：启动/停止/重启、控制台、玩家与日志缓冲。"""
from __future__ import annotations

import logging
import os
import re
import shlex
import signal
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

from .bus import EventBus
from .discovery import detect_start_script, inspect_folder, java_ok, read_server_properties, write_eula
from .models import Instance
from .plugins import PluginInfo, scan_plugins
from .store import Store

log = logging.getLogger(__name__)

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
JOIN_RE = re.compile(r"\]:\s+([A-Za-z0-9_.\-]{1,16})\s+joined the game")
JOIN_RE2 = re.compile(r"\]:\s+([A-Za-z0-9_.\-]{1,16})\[/[\d.:]+\]\s+logged in")
LEAVE_RE = re.compile(r"\]:\s+([A-Za-z0-9_.\-]{1,16})\s+left the game")
LOST_RE = re.compile(r"\]:\s+([A-Za-z0-9_.\-]{1,16})\s+lost connection")
TPS_RE = re.compile(r"TPS from last 1m, 5m, 15m:\s*([\d.,*]+)")

ERROR_HINTS = [
    ("UnsupportedClassVersionError", "Java 版本太低，服务端需要更高版本的 Java"),
    ("Unable to access jarfile", "找不到 jar 文件，请检查实例设置里的 jar 名称"),
    ("Address already in use", "端口被占用，可能已有一个服务端在运行"),
    ("You need to agree to the EULA", "需要先同意 EULA"),
    ("Error occurred during initialization of VM", "JVM 启动参数或内存设置有问题"),
    ("java.lang.OutOfMemoryError", "内存不足，请调大实例内存"),
    ("Exception in thread \"main\"", "服务端主线程异常退出，请查看控制台完整日志"),
]

STATUS_LABEL = {
    "stopped": "已停止",
    "starting": "启动中",
    "running": "运行中",
    "stopping": "停止中",
    "crashed": "已崩溃",
}


class Runtime:
    """单个实例的运行时状态。"""

    def __init__(self, inst: Instance) -> None:
        self.inst = inst
        self.proc: subprocess.Popen | None = None
        self.status = "stopped"
        self.players: dict[str, float] = {}
        self.logs: deque[dict[str, Any]] = deque(maxlen=8000)
        self.seq = 0
        self.started_at: float | None = None
        self.last_exit: int | None = None
        self.last_error = ""
        self.tps: str = ""
        self.stop_requested = False
        self.restart_pending = False
        self.resolved_script = ""
        self.pgid: int | None = None

    # ------------------------------------------------------------------ 状态快照
    def memory_mb(self) -> float:
        if not self.proc or self.proc.poll() is not None:
            return 0.0
        try:
            import psutil

            p = psutil.Process(self.proc.pid)
            total = p.memory_info().rss
            for child in p.children(recursive=True):
                try:
                    total += child.memory_info().rss
                except Exception:
                    pass
            return round(total / 1024 / 1024, 1)
        except Exception:
            return 0.0

    def summary(self) -> dict[str, Any]:
        inst = self.inst
        return {
            "id": inst.id,
            "name": inst.name,
            "path": inst.path,
            "status": self.status,
            "status_label": STATUS_LABEL.get(self.status, self.status),
            "players": sorted(self.players.keys()),
            "player_count": len(self.players),
            "pid": self.proc.pid if self.proc and self.proc.poll() is None else None,
            "uptime": int(time.time() - self.started_at) if self.started_at and self.status in ("starting", "running") else 0,
            "memory_mb": self.memory_mb(),
            "memory_limit_mb": inst.memory_mb,
            "tps": self.tps,
            "last_error": self.last_error,
            "last_exit": self.last_exit,
            "rcon_port": inst.rcon_port,
            "jar": inst.jar,
            "launch_mode": inst.launch_mode,
            "script": self.resolved_script,
        }


class ServerManager:
    def __init__(self, store: Store, bus: EventBus) -> None:
        self.store = store
        self.bus = bus
        self._runtimes: dict[str, Runtime] = {}
        self._lock = threading.RLock()
        self._scan_lock = threading.Lock()
        self._plugin_cache: dict[str, tuple[float, list[PluginInfo]]] = {}

    # ------------------------------------------------------------------ 工具
    def _rt(self, instance_id: str) -> Runtime | None:
        inst = self.store.get(instance_id)
        if not inst:
            return None
        with self._lock:
            rt = self._runtimes.get(instance_id)
            if rt is None:
                rt = Runtime(inst)
                self._runtimes[instance_id] = rt
            else:
                rt.inst = inst
            return rt

    def runtime(self, instance_id: str) -> Runtime | None:
        return self._rt(instance_id)

    def _set_status(self, rt: Runtime, status: str, message: str = "") -> None:
        if rt.status == status:
            return
        rt.status = status
        self.bus.emit("status", {"instance_id": rt.inst.id, "status": status,
                                 "label": STATUS_LABEL.get(status, status), "message": message})

    def _append(self, rt: Runtime, line: str, stream: str = "stdout") -> None:
        line = ANSI.sub("", line).rstrip("\r\n")
        if not line.strip():
            return
        with self._lock:
            rt.seq += 1
            entry = {"seq": rt.seq, "ts": time.time(), "line": line}
            rt.logs.append(entry)
        self._inspect(rt, line)
        self.bus.emit("log", {"instance_id": rt.inst.id, **entry})

    # ------------------------------------------------------------------ 日志解析
    def _inspect(self, rt: Runtime, line: str) -> None:
        if "Done (" in line and ("For help" in line or "Type \"help\"" in line):
            self._set_status(rt, "running")
            self._plugin_cache.pop(rt.inst.id, None)

        if "Stopping server" in line or "Stopping the server" in line:
            self._set_status(rt, "stopping")

        for pattern in (JOIN_RE, JOIN_RE2):
            m = pattern.search(line)
            if m:
                rt.players[m.group(1)] = time.time()
                self.bus.emit("players", {"instance_id": rt.inst.id, "players": sorted(rt.players)})
                break

        m = LEAVE_RE.search(line) or LOST_RE.search(line)
        if m and m.group(1) in rt.players:
            rt.players.pop(m.group(1), None)
            self.bus.emit("players", {"instance_id": rt.inst.id, "players": sorted(rt.players)})

        m = TPS_RE.search(line)
        if m:
            rt.tps = m.group(1).replace("*", "").split(",")[0].strip()

        low = line.lower()
        if "error" in low or "exception" in low or "caused by" in low:
            for needle, hint in ERROR_HINTS:
                if needle.lower() in low:
                    rt.last_error = hint
                    break
            else:
                if len(rt.last_error) < 300:
                    rt.last_error = line.strip()[:300]

    # ------------------------------------------------------------------ 启动
    def resolve_script(self, inst: Instance) -> Path | None:
        """按启动方式决定用哪个脚本：manual 指定 > auto 识别 > 无（走 java -jar）。"""
        if inst.launch_mode == "jar":
            return None
        root = Path(inst.path)
        if inst.script:
            candidate = root / inst.script
            if candidate.is_file():
                return candidate
            if inst.launch_mode == "script":
                return candidate  # 明确指定但不存在，交给 start() 报错
        if inst.launch_mode == "script":
            return None
        name = detect_start_script(root)
        return (root / name) if name else None

    def build_command(self, inst: Instance) -> list[str]:
        script = self.resolve_script(inst)
        if script is not None:
            name = script.name
            if os.name == "nt":
                if name.lower().endswith((".bat", ".cmd")):
                    return ["cmd.exe", "/c", name]
                return ["cmd.exe", "/c", "sh", name]
            return ["/bin/sh", name]
        mem = max(512, int(inst.memory_mb or 2048))
        args = [
            inst.java or "java", f"-Xms{mem}M", f"-Xmx{mem}M",
            "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8",
        ]
        if inst.jvm_args.strip():
            args += shlex.split(inst.jvm_args, posix=(os.name != "nt"))
        args += ["-jar", inst.jar]
        if inst.server_args.strip():
            args += shlex.split(inst.server_args, posix=(os.name != "nt"))
        return args

    def start(self, instance_id: str) -> tuple[bool, str]:
        rt = self._rt(instance_id)
        if rt is None:
            return False, "实例不存在"
        if rt.status in ("running", "starting", "stopping"):
            return False, "实例已在运行或正在切换状态"

        inst = self.store.get(instance_id) or rt.inst
        root = Path(inst.path)
        if not root.is_dir():
            return False, f"服务端目录不存在：{inst.path}"

        # RCON 不手工配置：启动时从 server.properties 补齐端口与密码
        props = read_server_properties(root)
        if props:
            try:
                port = int(props.get("rcon.port") or 0)
            except ValueError:
                port = 0
            if port:
                inst.rcon_port = port
            if props.get("rcon.password"):
                inst.rcon_password = props["rcon.password"]
            self.store.update(inst)

        script = self.resolve_script(inst)
        if script is not None:
            if not script.is_file():
                return False, f"找不到启动脚本：{script.name}，请在实例设置里重新选择"
        elif inst.launch_mode == "script":
            return False, "启动方式设成了“启动脚本”，但目录里没有 start.bat / start.sh"
        elif not (root / inst.jar).is_file():
            return False, f"找不到 {inst.jar}，请在实例设置里改成正确的 jar 名称"

        if not inspect_folder(root)["eula"]:
            if self.store.settings.auto_accept_eula:
                if not write_eula(root):
                    return False, "无法写入 eula.txt，请检查目录权限"
            else:
                return False, "尚未同意 Minecraft EULA：请在软件里点「启动」时同意，或手动新建 eula.txt 并写 eula=true"

        if script is None:
            ok, java_info = java_ok(inst.java)
            if not ok:
                return False, java_info
        else:
            java_info = f"启动脚本 {script.name}"

        cmd = self.build_command(inst)
        popen_kwargs: dict[str, Any] = dict(
            cwd=str(root),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=False,
            bufsize=0,
        )
        if os.name == "nt":
            popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            # Linux / macOS：给服务端单独一个进程组，停止时能连同 start.sh 的子进程一起收拾
            popen_kwargs["start_new_session"] = True

        if script is not None:
            # 脚本模式下让脚本输出的中文不乱码
            env = os.environ.copy()
            env.setdefault("PYTHONIOENCODING", "utf-8")
            popen_kwargs["env"] = env

        try:
            proc = subprocess.Popen(cmd, **popen_kwargs)
        except FileNotFoundError:
            return False, f"找不到 Java：{inst.java}"
        except OSError as exc:
            return False, f"启动失败：{exc}"

        with self._lock:
            rt.proc = proc
            rt.resolved_script = script.name if script is not None else ""
            if os.name != "nt":
                try:
                    rt.pgid = os.getpgid(proc.pid)
                except OSError:
                    rt.pgid = None
            rt.stop_requested = False
            rt.players.clear()
            rt.last_error = ""
            rt.last_exit = None
            rt.started_at = time.time()
            rt.tps = ""
        self._set_status(rt, "starting", f"PID {proc.pid}")
        self._append(rt, f"[启动] {java_info}", "meta")
        self._append(rt, f"[启动] {' '.join(cmd)}", "meta")

        threading.Thread(target=self._reader, args=(rt, proc), daemon=True,
                         name=f"reader-{inst.id}").start()
        threading.Thread(target=self._waiter, args=(rt, proc), daemon=True,
                         name=f"waiter-{inst.id}").start()
        return True, "正在启动"

    @staticmethod
    def _decode(raw: bytes) -> str:
        """Windows 下 Java / 脚本可能输出 GBK，Linux 下是 UTF-8；逐行自适应。"""
        for enc in ("utf-8", "gb18030"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", "replace")

    def _reader(self, rt: Runtime, proc: subprocess.Popen) -> None:
        assert proc.stdout is not None
        try:
            for raw in iter(proc.stdout.readline, b""):
                if not raw:
                    break
                self._append(rt, self._decode(raw))
        except Exception:
            log.exception("读取控制台失败")
        finally:
            try:
                proc.stdout.close()
            except Exception:
                pass

    def _waiter(self, rt: Runtime, proc: subprocess.Popen) -> None:
        code = proc.wait()
        with self._lock:
            if rt.proc is proc:
                rt.proc = None
            rt.last_exit = code
            rt.players.clear()
            rt.started_at = None
        if rt.stop_requested:
            self._set_status(rt, "stopped", "已停止")
        elif code == 0:
            self._set_status(rt, "stopped", "进程正常退出")
        else:
            self._set_status(rt, "crashed", f"退出码 {code}" + (f" · {rt.last_error}" if rt.last_error else ""))
        self._append(rt, f"[退出] 进程结束，退出码 {code}", "meta")
        if os.name != "nt":
            self._reap_group(rt)
        self._plugin_cache.pop(rt.inst.id, None)
        self.bus.emit("exit", {"instance_id": rt.inst.id, "code": code})
        if rt.restart_pending:
            rt.restart_pending = False
            time.sleep(0.8)
            ok, msg = self.start(rt.inst.id)
            if not ok:
                self._append(rt, f"[重启失败] {msg}", "meta")

    # ------------------------------------------------------------------ 停止 / 重启
    def stop(self, instance_id: str, force: bool = False) -> tuple[bool, str]:
        rt = self._rt(instance_id)
        if rt is None or rt.proc is None or rt.proc.poll() is not None:
            return False, "实例未运行"
        rt.stop_requested = True
        self._set_status(rt, "stopping", "强制结束" if force else "发送 stop 指令")
        proc = rt.proc
        if force:
            self._kill_tree(proc)
            return True, "已强制结束"

        try:
            if proc.stdin:
                proc.stdin.write(b"stop\n")
                proc.stdin.flush()
        except (OSError, ValueError):
            pass
        self._append(rt, "[控制台] > stop", "meta")
        threading.Thread(target=self._graceful_kill, args=(proc, bool(rt.resolved_script)), daemon=True).start()
        return True, "正在停止，等待服务端保存数据"

    def _reap_group(self, rt: Runtime) -> None:
        """主进程退出后补收它的子进程。

        有些 start.sh 是 `java ... &` 或包了一层 wrapper，脚本先退出、java 留在后面，
        界面显示已停止但端口被占着。这里对实例自己的进程组再补一刀。
        """
        pgid = rt.pgid
        rt.pgid = None
        if not pgid:
            return
        try:
            if pgid == os.getpgid(0):
                return
            os.killpg(pgid, 0)
        except OSError:
            return
        try:
            os.killpg(pgid, signal.SIGTERM)
            for _ in range(15):
                time.sleep(0.1)
                os.killpg(pgid, 0)
            os.killpg(pgid, signal.SIGKILL)
            log.warning("实例 %s 退出后仍有子进程，已清理进程组 %s", rt.inst.name, pgid)
        except OSError:
            pass

    @staticmethod
    def _kill_tree(proc: subprocess.Popen) -> None:
        """结束整个进程树：脚本模式下 java 是子进程，只杀 cmd 会留下孤儿进程。"""
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                               capture_output=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
                return
            except OSError:
                pass
        else:
            # POSIX：先礼后兵，整组发 SIGTERM，1.5 秒后还在就 SIGKILL
            try:
                pgid = os.getpgid(proc.pid)
            except OSError:
                pgid = None
            if pgid and pgid != os.getpgid(0):
                try:
                    os.killpg(pgid, signal.SIGTERM)
                    for _ in range(15):
                        if proc.poll() is not None:
                            break
                        time.sleep(0.1)
                    if proc.poll() is None:
                        os.killpg(pgid, signal.SIGKILL)
                        try:
                            proc.wait(timeout=2)
                        except (subprocess.TimeoutExpired, OSError):
                            pass
                    return
                except OSError:
                    pass
        try:
            proc.kill()
        except OSError:
            pass

    def _graceful_kill(self, proc: subprocess.Popen, script_mode: bool = False) -> None:
        # 脚本模式：start.bat 末尾常有 pause，等太久没意义，缩短超时后直接结束进程树
        try:
            proc.wait(timeout=12 if script_mode else 30)
            return
        except subprocess.TimeoutExpired:
            pass
        # 超时了：无论哪个平台都走整组回收，否则脚本拉起的子进程会留下来继续占端口
        self._kill_tree(proc)
        try:
            proc.wait(timeout=3)
        except (subprocess.TimeoutExpired, OSError):
            try:
                proc.kill()
            except OSError:
                pass

    def kill(self, instance_id: str) -> tuple[bool, str]:
        return self.stop(instance_id, force=True)

    def restart(self, instance_id: str) -> tuple[bool, str]:
        rt = self._rt(instance_id)
        if rt is None:
            return False, "实例不存在"
        if rt.status in ("running", "starting", "stopping") and rt.proc is not None:
            rt.restart_pending = True
            ok, msg = self.stop(instance_id)
            return ok, "重启中：" + msg
        return self.start(instance_id)

    # ------------------------------------------------------------------ 控制台
    def command(self, instance_id: str, text: str) -> tuple[bool, str]:
        rt = self._rt(instance_id)
        if rt is None:
            return False, "实例不存在"
        if rt.proc is None or rt.proc.poll() is not None:
            return False, "实例未运行"
        cmd = text.strip().lstrip("/")
        if not cmd:
            return False, "指令为空"
        try:
            assert rt.proc.stdin is not None
            data = cmd.encode("utf-8", "replace") + b"\n"
            rt.proc.stdin.write(data)
            rt.proc.stdin.flush()
        except (OSError, ValueError) as exc:
            return False, f"写入失败：{exc}"
        self._append(rt, f"[控制台] > {cmd}", "meta")
        return True, "已发送"

    def logs(self, instance_id: str, since: int = 0, limit: int = 500) -> dict[str, Any]:
        rt = self._rt(instance_id)
        if rt is None:
            return {"lines": [], "next": since}
        with self._lock:
            entries = [e for e in rt.logs if e["seq"] > since]
        if limit and len(entries) > limit:
            entries = entries[-limit:]
        nxt = entries[-1]["seq"] if entries else since
        return {"lines": entries, "next": nxt}

    # ------------------------------------------------------------------ 插件
    def plugins(self, instance_id: str, force: bool = False, ttl: float = 20.0) -> list[PluginInfo]:
        rt = self._rt(instance_id)
        if rt is None:
            return []
        cached = self._plugin_cache.get(instance_id)
        if cached and not force and time.time() - cached[0] < ttl:
            return cached[1]
        with self._scan_lock:
            cached = self._plugin_cache.get(instance_id)
            if cached and not force and time.time() - cached[0] < ttl:
                return cached[1]
            result = scan_plugins(rt.inst.path, self.store.settings.plugin_panels)
            self._plugin_cache[instance_id] = (time.time(), result)
            self.bus.emit("plugins", {"instance_id": instance_id,
                                      "count": len(result),
                                      "web_count": sum(1 for p in result if p.web)})
            return result

    def invalidate_plugins(self, instance_id: str) -> None:
        self._plugin_cache.pop(instance_id, None)

    # ------------------------------------------------------------------ 整体
    def snapshots(self, include_plugins: bool = False) -> list[dict[str, Any]]:
        out = []
        for inst in self.store.ordered():
            rt = self._rt(inst.id)
            if rt is None:
                continue
            data = rt.summary()
            if include_plugins:
                pl = self.plugins(inst.id)
                data["plugins"] = [
                    {"name": p.name, "version": p.version, "port_open": p.port_open,
                     "web": p.web.to_dict() if p.web else None}
                    for p in pl
                ]
            out.append(data)
        return out

    def shutdown_all(self, timeout: float = 25.0) -> None:
        running = [rt for rt in self._runtimes.values() if rt.proc and rt.proc.poll() is None]
        for rt in running:
            try:
                self.stop(rt.inst.id)
            except Exception:
                log.exception("停止实例失败")
        deadline = time.time() + timeout
        while time.time() < deadline:
            if all(not rt.proc or rt.proc.poll() is not None for rt in running):
                break
            time.sleep(0.5)
        for rt in running:
            if rt.proc and rt.proc.poll() is None:
                try:
                    rt.proc.kill()
                except OSError:
                    pass