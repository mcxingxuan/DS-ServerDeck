"""无界面自检：插件扫描 / 进程托管 / 控制 API / 机器人 / RCON 协议。

python3 tools/selfcheck.py
"""
from __future__ import annotations

import asyncio
import os
import socket
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TMP = Path(tempfile.mkdtemp(prefix="mcsd-check-"))
os.environ["MCSD_HOME"] = str(TMP / "home")

from app.core import discovery  # noqa: E402
from app.core.bus import EventBus  # noqa: E402
from app.core.models import Instance  # noqa: E402
from app.core.plugins import scan_plugins  # noqa: E402
from app.core.rcon import RconClient  # noqa: E402
from app.core.server import ServerManager  # noqa: E402
from app.core.store import Store  # noqa: E402
from app.remote.api import ControlServer  # noqa: E402
from app.remote.bot import BotRouter  # noqa: E402
from app.remote.qqbot import SANDBOX_BASE, QQOfficialBot  # noqa: E402
from tools.make_demo import create_demo  # noqa: E402

import requests  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(("✅" if ok else "❌"), name, ("— " + detail) if detail else "")


def wait_for(predicate, timeout: float = 12.0, interval: float = 0.2) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(interval)
    return False


def test_rcon_protocol() -> None:
    """本地假 RCON 服务，验证数据包格式。"""

    def server(sock: socket.socket) -> None:
        conn, _ = sock.accept()
        try:
            while True:
                raw = conn.recv(4)
                if len(raw) < 4:
                    return
                length = struct.unpack("<i", raw)[0]
                data = b""
                while len(data) < length:
                    chunk = conn.recv(length - len(data))
                    if not chunk:
                        return
                    data += chunk
                req_id, req_type = struct.unpack("<ii", data[:8])
                if req_type == 3:  # auth
                    body = struct.pack("<ii", req_id, 2) + b"\x00\x00"
                    conn.sendall(struct.pack("<i", len(body)) + body)
                elif req_type == 2:
                    payload = b"There are 2 of a max of 20 players online: Steve, Alex\x00\x00"
                    body = struct.pack("<ii", req_id, 0) + payload
                    conn.sendall(struct.pack("<i", len(body)) + body)
        finally:
            conn.close()

    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    threading.Thread(target=server, args=(srv,), daemon=True).start()

    try:
        with RconClient("127.0.0.1", port, "demo123", timeout=2) as rcon:
            out = rcon.command("list")
        check("RCON 协议", "Steve" in out, out[:60])
    except Exception as exc:  # noqa: BLE001
        check("RCON 协议", False, str(exc))
    finally:
        srv.close()


def test_one_click_dir_pick() -> None:
    """新建实例弹窗：选一次目录就该落地，不被「名称 → 目录」联动改回去。"""
    from PySide6.QtWidgets import QApplication, QFileDialog

    app = QApplication.instance() or QApplication([])
    from app.ui.dialogs import InstanceDialog

    picked = TMP / "picked-server"
    picked.mkdir(parents=True, exist_ok=True)
    (picked / "start.sh").write_text("#!/bin/sh\nexec java -Xmx2G -jar server.jar nogui\n")
    (picked / "server.jar").write_bytes(b"PK\x03\x04")
    dlg = InstanceDialog(Store(), None)
    dlg.name_edit.setText("")
    original = QFileDialog.getExistingDirectory
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(picked))
    try:
        dlg._browse_dir()
    finally:
        QFileDialog.getExistingDirectory = original
    ok_path = Path(dlg.path_edit.text()) == Path(picked)
    ok_name = dlg.name_edit.text() == Path(picked).name
    ok_script = dlg.script_edit.text() == "start.sh"
    check("选择目录一次落地", ok_path and ok_name and ok_script,
          f"{dlg.path_edit.text()} / {dlg.name_edit.text()} / {dlg.script_edit.text()}")
    dlg.deleteLater()
    app.processEvents()


def main() -> int:
    demo = create_demo(TMP / "demo-server")

    # ---------------------------------------------------------------- 插件扫描
    plugins = scan_plugins(demo)
    names = {p.name for p in plugins}
    check("插件扫描数量", len(plugins) == 7, f"{len(plugins)} 个：{sorted(names)}")
    dynmap = next(p for p in plugins if p.name == "Dynmap")
    check("Dynmap 端口来自配置", dynmap.web is not None and dynmap.web.port == 8123,
          dynmap.web.url if dynmap.web else "no web")
    cmi = next(p for p in plugins if p.name == "CMI")
    check("未知插件启发式端口", cmi.web is not None and cmi.web.port == 8081 and cmi.web.source == "guess")
    lp = next(p for p in plugins if p.name == "LuckPerms")
    check("外部网页编辑器", lp.web is not None and lp.web.kind == "external")
    ess = next(p for p in plugins if p.name == "Essentials")
    check("无网页插件不误判", ess.web is None)
    broken = next(p for p in plugins if p.name == "Broken")
    check("坏 jar 容错", "不是有效" in broken.note)

    # ---------------------------------------------------------------- 进程托管
    # ---------------------------------------------------------------- 启动脚本
    script_dir = TMP / "script-server"
    script_dir.mkdir(parents=True, exist_ok=True)
    (script_dir / "start.sh").write_text("#!/bin/sh\njava -jar server.jar nogui\n", encoding="utf-8")
    (script_dir / "server.jar").write_bytes(b"")
    check("启动脚本识别", discovery.detect_start_script(script_dir) == "start.sh",
          str(discovery.detect_start_script(script_dir)))
    # EULA：目录里没有 eula.txt 时「同意」要能立刻写出来
    eula_dir = TMP / "eula-server"
    eula_dir.mkdir(parents=True, exist_ok=True)
    (eula_dir / "server.jar").write_bytes(b"")
    check("EULA 初始未同意", discovery.is_eula_accepted(eula_dir) is False)
    check("EULA 写入成功", discovery.write_eula(eula_dir) and discovery.is_eula_accepted(eula_dir))
    check("EULA 内容正确", "eula=true" in (eula_dir / "eula.txt").read_text(encoding="utf-8"))

    # 过渡动画
    from app.ui import anim as _anim
    check("过渡动画可用",
          all(hasattr(_anim, n) for n in ("crossfade_switch", "veil", "fade_window", "has_webview")))

    # 版本排序：新→旧，且不把 1.9 排到 1.10 前面
    from app.core import downloads as _dl
    check("版本排序", _dl._sort_versions(["1.9", "1.10", "26.3"]) == ["26.3", "1.10", "1.9"],
          str(_dl._sort_versions(["1.9", "1.10", "26.3"])))
    try:                     # 这条要联网，断网就跳过，别把自检带崩
        versions = _dl.core_versions("paper")
        check("预览版过滤", all("-rc" not in v for v in versions[:5]), str(versions[:3]))
    except Exception as exc:  # noqa: BLE001
        check("预览版过滤（断网跳过）", True, type(exc).__name__)

    # 前置插件：只认 required，且能顺着链条往下找
    from app.core import downloads as dl

    fake = {
        "A": {"dependencies": [{"project_id": "B", "dependency_type": "required"},
                               {"project_id": "C", "dependency_type": "optional"}]},
        "B": {"dependencies": [{"project_id": "D", "dependency_type": "required"}]},
        "D": {"dependencies": []},
        "C": {"dependencies": []},
    }
    real_versions, real_title = dl._modrinth_versions, dl.project_title
    dl._modrinth_versions = lambda pid, gv="", loader="paper": (
        [dict(fake[pid], files=[{"primary": True, "filename": f"{pid}.jar",
                                 "url": f"https://example.invalid/{pid}.jar"}],
              version_number="1.0")] if pid in fake else [])
    dl.project_title = lambda pid: f"Dep-{pid}"
    try:
        deps = dl.plugin_dependencies("A")
        names = [n for n, _ in deps]
        check("前置插件解析", names == ["Dep-B", "Dep-D"], " / ".join(names) or "空")
        check("可选前置不下载", "Dep-C" not in names)
    finally:
        dl._modrinth_versions, dl.project_title = real_versions, real_title

    sinst = Instance(name="脚本服", path=str(script_dir), launch_mode="auto")
    sinst_dict = sinst.to_dict()
    check("启动方式持久化", Instance.from_dict(sinst_dict).launch_mode == "auto")

    store = Store()
    bus = EventBus()
    events: list[tuple[str, dict]] = []
    bus.subscribe(lambda kind, payload: events.append((kind, payload)))

    inst = Instance(
        name="演示服", path=str(demo), java=str(ROOT / "tools" / "fake-java"),
        jar="server.jar", memory_mb=1024, rcon_port=25575, rcon_password="demo123",
    )
    store.add(inst)
    manager = ServerManager(store, bus)

    scmd = manager.build_command(sinst)
    script_ok = (scmd[:2] == ["/bin/sh", "start.sh"]) if os.name != "nt" else (scmd[:2] == ["cmd.exe", "/c"])
    check("脚本启动命令", script_ok, " ".join(scmd[:3]))

    ok, msg = manager.start(inst.id)
    check("启动实例", ok, msg)
    check("进入运行状态", wait_for(lambda: manager.runtime(inst.id).status == "running"),
          manager.runtime(inst.id).status)
    check("玩家加入解析", wait_for(lambda: len(manager.runtime(inst.id).players) == 2),
          str(manager.runtime(inst.id).players))
    check("内存采集", manager.runtime(inst.id).memory_mb() > 0,
          f"{manager.runtime(inst.id).memory_mb()} MB")

    ok, msg = manager.command(inst.id, "say 自检通过")
    check("发送控制台指令", ok, msg)
    time.sleep(0.6)
    logs = [e["line"] for e in manager.logs(inst.id, 0, 200)["lines"]]
    check("指令进入日志", any("say 自检通过" in line and "[Server]" in line for line in logs))

    rt = manager.runtime(inst.id)
    rt.tps = ""
    manager.command(inst.id, "tps")
    check("TPS 解析", wait_for(lambda: rt.tps.startswith("20.0")), rt.tps)

    # ---------------------------------------------------------------- 控制 API
    api = ControlServer(store, manager, bus)
    ok, msg = api.start()
    check("启动控制 API", ok, msg)
    base = api.base_url
    token = api.token
    headers = {"X-Token": token}

    try:
        r = requests.get(f"{base}/api/ping", timeout=5)
        check("API 免鉴权 ping", r.ok and r.json().get("ok"))
        r = requests.get(f"{base}/api/snapshot", timeout=5)
        check("API 未带令牌拒绝", r.status_code == 401, str(r.status_code))
        r = requests.get(f"{base}/api/snapshot", headers=headers, timeout=5)
        data = r.json()
        check("API 快照", r.ok and data["instances"][0]["status"] == "running",
              data["instances"][0]["status_label"])
        r = requests.post(f"{base}/api/instances/{inst.id}/command",
                          json={"command": "list"}, headers=headers, timeout=5)
        check("API 发送指令", r.ok and r.json().get("ok"), r.text[:80])
        r = requests.get(f"{base}/api/instances/{inst.id}/plugins?force=1", headers=headers, timeout=10)
        check("API 插件列表", r.ok and len(r.json()["plugins"]) == 7)
        r = requests.get(f"{base}/m", timeout=5)
        check("手机面板默认关闭", r.status_code == 403, str(r.status_code))
    except Exception as exc:  # noqa: BLE001
        check("控制 API 请求", False, str(exc))

    # ---------------------------------------------------------------- 机器人
    router = BotRouter(store, manager)
    store.settings.bot_admins = ["10001"]
    text = router.handle("状态", "10001")
    check("机器人状态", "运行中" in text, text.replace("\n", " | ")[:80])
    text = router.handle("插件 演示服", "10001")
    check("机器人插件", "Dynmap" in text, text.replace("\n", " | ")[:80])
    store.settings.bot_min_role = "admin"
    text = router.handle("状态", "99999", role="member")
    check("机器人权限拦截", "权限" in text)
    store.settings.bot_min_role = "member"
    text = router.handle("状态", "10001")
    check("机器人状态带编号", "#1 演示服" in text, text.replace("\n", " | ")[:60])
    text = router.handle("启动 #9", "10001")
    check("机器人编号越界提示", "找不到实例「#9」" in text, text[:50])

    # 群身份权限：成员 / 管理员 / 群主
    store.settings.bot_allow_all = False
    store.settings.bot_admins = []
    store.settings.bot_min_role = "member"
    check("权限-成员可控制", "权限" not in router.handle("状态", "20002", role="member"))
    store.settings.bot_min_role = "admin"
    check("权限-成员被拒", "权限" in router.handle("状态", "20002", role="member"))
    check("权限-管理员放行", "运行中" in router.handle("状态", "20003", role="admin"))
    store.settings.bot_min_role = "owner"
    check("权限-管理员被拒", "权限" in router.handle("状态", "20003", role="admin"))
    check("权限-群主放行", "运行中" in router.handle("状态", "20004", role="owner"))
    check("权限-私聊被拒", "权限" in router.handle("状态", "20004", role="owner", is_group=False))
    store.settings.bot_min_role = "owner"
    store.settings.bot_admins = ["10001"]
    check("权限-白名单始终放行", "运行中" in router.handle("状态", "10001", role="member"))
    store.settings.bot_admins = ["10001"]
    store.settings.bot_min_role = "member"

    # 监控采样：整机有数、进程能读到自己的内存
    from app.core.monitor import Sampler
    mon = Sampler()
    host = mon.host("/tmp")
    check("监控-整机内存", host["mem_total"] > 0 and host["mem_used"] > 0,
          f'{host["mem_percent"]:.0f}%')
    check("监控-整机磁盘", host["disk_total"] > 0)
    check("监控-核数", host["cores"] >= 1)
    import os as _os
    me = mon.process(_os.getpid())
    check("监控-进程内存", bool(me) and me["rss"] > 1024 * 1024, f'{(me or {}).get("rss", 0) // 1048576} MB')
    check("监控-无进程返回空", mon.process(None) is None)

    # 概览页的「资源监控」：设备四指标 + 两条走势 + 本实例占用
    from PySide6.QtWidgets import QApplication as _QApp, QFrame
    _app_ref = _QApp.instance() or _QApp([])
    globals()["_SELFCHECK_APP"] = _app_ref      # 别让 QApplication 被回收
    from app.ui.instance_view import InstanceView
    iv = InstanceView(store, manager, inst)
    iv._refresh_live()
    check("概览监控-设备指标", "%" in iv.lv_mem.value_label.text() and "%" in iv.lv_cpu.value_label.text(),
          f"{iv.lv_cpu.value_label.text()} / {iv.lv_mem.value_label.text()}")
    check("概览监控-走势在走", iv.lv_cpu_chart.values[-1] >= 0 and len(iv.lv_cpu_chart.values) == 60,
          str(len(iv.lv_cpu_chart.values)))
    inst_line = iv.live_inst.text()
    check("概览监控-本实例占用", "本实例" in inst_line and "MB" in inst_line, inst_line)
    check("概览监控-日志在监控卡里", iv.log_tail.parent() is iv._live_card,
          type(iv.log_tail.parent()).__name__)
    check("概览监控-卡里没有独立日志卡", iv.findChild(QFrame, "LogCard") is None)
    check("实例页-只剩四个页签", [iv.tabs.tabText(i) for i in range(iv.tabs.count())]
          == ["概览", "控制台", "插件", "设置"],
          " / ".join(iv.tabs.tabText(i) for i in range(iv.tabs.count())))

    # 艾特唤醒：群里不 @ 就不吭声，@ 了或私聊照常
    store.settings.bot_mention_only = True
    plain = {"post_type": "message", "message_type": "group", "group_id": 1,
             "user_id": 30001, "self_id": 10000, "raw_message": "状态",
             "message": [{"type": "text", "data": {"text": "状态"}}]}
    ated = {"post_type": "message", "message_type": "group", "group_id": 1,
            "user_id": 30001, "self_id": 10000, "raw_message": "[CQ:at,qq=10000] 状态",
            "message": [{"type": "at", "data": {"qq": "10000"}},
                        {"type": "text", "data": {"text": " 状态"}}]}
    private = {"post_type": "message", "message_type": "private", "user_id": 30001,
               "self_id": 10000, "raw_message": "状态"}
    check("艾特唤醒-群里不@不回", router.onebot_reply(plain) is None)
    reply = router.onebot_reply(ated)
    check("艾特唤醒-群里@就回", reply is not None and "实例状态" in reply[0])
    check("艾特唤醒-私聊不受限", router.onebot_reply(private) is not None)
    check("艾特唤醒-两种格式都认",
          router.mentioned(ated) and router.mentioned({"self_id": 10000, "message": [],
                                                      "raw_message": "[CQ:at,qq=10000] hi"}))
    store.settings.bot_mention_only = False
    check("艾特唤醒-关掉后全收", router.onebot_reply(plain) is not None)
    store.settings.bot_mention_only = True

    # 机器人要能报占用：状态里带 CPU / 内存，占用指令单独成表
    status = router.handle("状态", "30001")
    check("机器人-状态带占用",
          "设备 CPU" in status and "磁盘" in status and "网络" in status and "· #1" in status,
          status.splitlines()[1][:70])
    perf = router.handle("占用", "30001")
    check("机器人-占用指令", "【资源占用】" in perf and "设备 CPU" in perf, perf.splitlines()[1][:70])

    # 上报地址：给框架填的那两个，方向和端口必须对得上
    store.settings.onebot_token = "tk-self"
    http_url, ws_url = api.report_urls()
    check("上报地址-http", http_url.startswith(f"{base}/onebot/event"), http_url)
    check("上报地址-反向ws", ws_url.startswith("ws://") and ws_url.endswith("/onebot/ws?access_token=tk-self"), ws_url)
    check("上报地址-带令牌", "access_token=tk-self" in http_url and "access_token=tk-self" in ws_url)
    store.settings.onebot_token = ""
    http_url, ws_url = api.report_urls()
    check("上报地址-无令牌不拼参数", "access_token" not in http_url and "access_token" not in ws_url)

    # 两条通道共用同一个权限档位
    store.settings.bot_min_role = "owner"
    store.settings.qqbot_min_role = "member"
    check("权限-OneBot 收紧", "权限" in router.handle("状态", "30001", role="admin"))
    check("权限-QQ官方 同步收紧",
          "权限" in router.handle("状态", "30001", role="member", min_role=store.settings.bot_min_role))
    store.settings.bot_min_role = "member"
    store.settings.qqbot_min_role = "member"

    # ---------------------------------------------------------------- QQ 官方机器人
    qq = QQOfficialBot(store, router)
    store.settings.qqbot_enabled = False
    ok, msg = qq.start()
    check("QQ官方 未启用拦截", (not ok) and "未启用" in msg, msg)
    store.settings.qqbot_enabled = True
    store.settings.qqbot_app_id = ""
    store.settings.qqbot_app_secret = ""
    ok, msg = qq.start()
    check("QQ官方 缺参数提示", (not ok) and "AppID" in msg, msg)
    store.settings.qqbot_enabled = False

    payload = {"content": "<@!123456> 状态", "id": "msg-1", "group_openid": "G1",
               "author": {"member_openid": "U1"}}
    check("QQ官方 @提及剥离", qq._extract_text(payload) == "状态", qq._extract_text(payload))
    url, user = qq._target(payload)
    check("QQ官方 群回复地址", url.endswith("/v2/groups/G1/messages") and user == "U1", url)
    store.settings.qqbot_sandbox = True
    url_sandbox, _ = qq._target(payload)
    check("QQ官方 沙箱域名", url_sandbox.startswith(SANDBOX_BASE), url_sandbox)
    store.settings.qqbot_sandbox = False

    c2c = {"content": "状态", "id": "msg-2", "author": {"user_openid": "U9"}}
    url_c2c, user_c2c = qq._target(c2c)
    check("QQ官方 单聊回复地址", url_c2c.endswith("/v2/users/U9/messages"), url_c2c)

    store.settings.qqbot_admins = ["U1"]
    captured: dict = {}

    async def fake_send(token, url, content, msg_id):
        captured.update(url=url, content=content, msg_id=msg_id)

    qq._send = fake_send  # type: ignore[method-assign]
    asyncio.run(qq._on_message("token", payload))
    check("QQ官方 指令执行", "运行中" in captured.get("content", ""),
          str(captured.get("content", "")).replace("\n", " | ")[:70])
    check("QQ官方 回复带 msg_id", captured.get("msg_id") == "msg-1", str(captured.get("msg_id")))

    captured.clear()
    asyncio.run(qq._on_message("token", payload))   # 同一 msg_id 重投
    check("QQ官方 重复消息去重", "content" not in captured)

    store.settings.bot_min_role = "admin"
    stranger = {**payload, "id": "msg-3", "author": {"member_openid": "U2"}}
    asyncio.run(qq._on_message("token", stranger))
    check("QQ官方 权限拦截", "权限" in captured.get("content", ""),
          str(captured.get("content", ""))[:50])
    store.settings.bot_min_role = "member"

    # ---------------------------------------------------------------- 停止
    ok, msg = manager.stop(inst.id)
    check("停止实例", ok, msg)
    check("回到停止状态", wait_for(lambda: manager.runtime(inst.id).status == "stopped", 15),
          manager.runtime(inst.id).status)
    check("停止后清空玩家", not manager.runtime(inst.id).players)

    test_rcon_protocol()
    test_one_click_dir_pick()

    api.stop()
    manager.shutdown_all(timeout=5)

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} 项通过")
    if failed:
        print("失败项：" + "、".join(r[0] for r in failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())