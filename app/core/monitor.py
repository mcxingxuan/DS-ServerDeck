"""设备与实例的资源监控采样。

只做采样与换算，不碰界面：
- `Sampler.host()` 给整机 CPU / 内存 / 交换分区 / 磁盘 / 网络速率 / 运行时长；
- `Sampler.process(pid)` 给单个实例（含子进程 java）的 CPU 百分比、常驻内存、线程数、运行时长。

有 psutil 就走 psutil，没有就退回 /proc（Linux）/ 直接给空值（Windows 无 psutil 时
只显示内存以外的项会缺，但不会崩）。
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

try:                    # psutil 是必需依赖，这里仍做防御，缺了也不该整窗崩
    import psutil
except Exception:       # noqa: BLE001
    psutil = None  # type: ignore[assignment]


def _human_bytes(n: float) -> str:
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit not in ("B", "KB") else f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _uptime_text(seconds: float) -> str:
    """运行时长。界面切成英文时单位也跟着走，否则英文句子里会夹中文「分」。"""
    seconds = int(max(0, seconds))
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, _ = divmod(rem, 60)
    try:                                        # 延迟导入，避免 core ↔ 界面互相拖
        from .. import i18n
        english = i18n.en()
    except Exception:                           # noqa: BLE001
        english = False
    if english:
        if d:
            return f"{d} d {h} h"
        if h:
            return f"{h} h {m} min"
        return f"{m} min"
    if d:
        return f"{d} 天 {h} 小时"
    if h:
        return f"{h} 小时 {m} 分"
    return f"{m} 分"


class Sampler:
    """带上一次采样的快照，用来算 CPU 百分比与网络速率。"""

    def __init__(self) -> None:
        self._t0 = time.time()
        self._host_at = 0.0
        self._host_cpu: list[float] = []
        self._net_at = 0.0
        self._net: tuple[float, float] = (0.0, 0.0)   # 上次 (sent, recv)
        self._net_rate: tuple[float, float] = (0.0, 0.0)
        self._proc_at: dict[int, float] = {}
        self._proc_cpu: dict[int, float] = {}
        self._proc_times: dict[int, float] = {}
        self._cpu_cores: int = os.cpu_count() or 1
        self._cpu_first = True

    # ------------------------------------------------------------------ 整机
    def host(self, disk_path: str | Path | None = None) -> dict[str, Any]:
        now = time.time()
        out: dict[str, Any] = {
            "cpu": 0.0, "cpu_max": float(self._cpu_cores * 100),
            "cores": self._cpu_cores,
            "load": "",
            "mem_total": 0, "mem_used": 0, "mem_percent": 0.0,
            "swap_total": 0, "swap_used": 0,
            "disk_total": 0, "disk_used": 0, "disk_percent": 0.0,
            "net_up": 0.0, "net_down": 0.0,
            "uptime": 0.0, "platform": os.name,
        }
        if psutil is not None:
            try:
                # 第一次调用 psutil.cpu_percent 一定返回 0，先攒一拍
                interval = 0.0 if self._cpu_first else None
                pct = psutil.cpu_percent(interval=interval)
                if self._cpu_first:
                    self._cpu_first = False
                    pct = 0.0
                out["cpu"] = float(pct)
                vm = psutil.virtual_memory()
                out["mem_total"] = vm.total
                out["mem_used"] = vm.total - vm.available
                out["mem_percent"] = float(vm.percent)
                try:
                    sw = psutil.swap_memory()
                    out["swap_total"] = sw.total
                    out["swap_used"] = sw.used
                except Exception:  # noqa: BLE001
                    pass
                try:
                    path = str(disk_path or Path.home())
                    du = psutil.disk_usage(path)
                    out["disk_total"], out["disk_used"] = du.total, du.used
                    out["disk_percent"] = float(du.percent)
                except Exception:  # noqa: BLE001
                    pass
                try:
                    io = psutil.net_io_counters()
                    if self._net_at:
                        dt = max(0.2, now - self._net_at)
                        up = (io.bytes_sent - self._net[0]) / dt
                        down = (io.bytes_recv - self._net[1]) / dt
                        self._net_rate = (max(0.0, up), max(0.0, down))
                    self._net = (io.bytes_sent, io.bytes_recv)
                    self._net_at = now
                    out["net_up"], out["net_down"] = self._net_rate
                except Exception:  # noqa: BLE001
                    pass
                try:
                    out["uptime"] = now - psutil.boot_time()
                except Exception:  # noqa: BLE001
                    pass
                try:
                    load = os.getloadavg()
                    out["load"] = f"{load[0]:.2f} / {load[1]:.2f} / {load[2]:.2f}"
                except Exception:  # noqa: BLE001
                    pass
            except Exception:  # noqa: BLE001
                pass
        self._host_at = now
        return out

    # ------------------------------------------------------------------ 单进程
    def process(self, pid: int | None) -> dict[str, Any] | None:
        if not pid:
            return None
        if psutil is None:
            return {"pid": pid, "cpu": 0.0, "rss": 0, "threads": 0, "children": 0,
                    "uptime": 0.0, "procs": 1}
        try:
            proc = psutil.Process(pid)
            now = time.time()
            total_rss = 0
            total_threads = 0
            cpu_times = 0.0
            procs = 1
            try:
                total_rss = proc.memory_info().rss
                total_threads = proc.num_threads()
                cpu_times = sum(proc.cpu_times()[:2])
            except Exception:  # noqa: BLE001
                pass
            for child in proc.children(recursive=True):
                procs += 1
                try:
                    total_rss += child.memory_info().rss
                    total_threads += child.num_threads()
                    cpu_times += sum(child.cpu_times()[:2])
                except Exception:  # noqa: BLE001
                    continue
            last_at = self._proc_at.get(pid)
            last_cpu = self._proc_times.get(pid, cpu_times)
            cpu = 0.0
            if last_at:
                dt = max(0.2, now - last_at)
                # 单核 100% 记作 100%，多线程 java 会超过 100%（和任务管理器口径一致需再除核数）
                cpu = max(0.0, (cpu_times - last_cpu) / dt * 100.0)
            else:
                cpu = self._proc_cpu.get(pid, 0.0)
            self._proc_at[pid] = now
            self._proc_times[pid] = cpu_times
            self._proc_cpu[pid] = cpu
            try:
                uptime = now - proc.create_time()
            except Exception:  # noqa: BLE001
                uptime = 0.0
            return {"pid": pid, "cpu": cpu, "rss": total_rss, "threads": total_threads,
                    "children": max(0, procs - 1), "uptime": uptime, "procs": procs}
        except Exception:  # noqa: BLE001
            self._proc_at.pop(pid, None)
            self._proc_times.pop(pid, None)
            return None

    def forget(self, pid: int | None) -> None:
        if not pid:
            return
        self._proc_at.pop(pid, None)
        self._proc_times.pop(pid, None)
        self._proc_cpu.pop(pid, None)


human_bytes = _human_bytes
uptime_text = _uptime_text
