"""模拟一个 Minecraft 服务端进程，用于本地自检（不依赖真服）。

它接受和 java 一样的参数，从 stdin 读指令，往 stdout 打与服务器相近的日志。
"""
from __future__ import annotations

import sys
import threading
import time

players: set[str] = set()


def out(text: str) -> None:
    print(text, flush=True)


def joins() -> None:
    time.sleep(1.0)
    for name in ("Steve", "Alex"):
        players.add(name)
        out(f"[Server thread/INFO]: {name} joined the game")


out("Starting minecraft server version 1.21.4")
out("[Server thread/INFO]: Loading properties")
time.sleep(0.2)
out('Done (1.234s)! For help, type "help"')
threading.Thread(target=joins, daemon=True).start()

for raw in sys.stdin:
    cmd = raw.strip()
    if not cmd:
        continue
    out(f"[Server thread/INFO]: [Server] {cmd}")
    if cmd == "stop":
        out("Stopping the server")
        time.sleep(0.3)
        out("Saving worlds")
        out("ThreadedAnvilChunkStorage: All dimensions are saved")
        sys.exit(0)
    if cmd.startswith("list"):
        out(f"There are {len(players)} of a max of 20 players online: {', '.join(sorted(players))}")
    elif cmd.startswith("tps"):
        out("TPS from last 1m, 5m, 15m: 20.0, 19.98, 19.95")
