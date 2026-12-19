"""单个实例的右侧详情页。"""
from __future__ import annotations

import threading
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QFormLayout, QFrame, QHBoxLayout, QInputDialog, QLabel, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QTabWidget, QVBoxLayout,
    QWidget,
)

from .. import i18n
from ..core import discovery
from ..core.models import Instance
from ..core.monitor import Sampler, human_bytes, uptime_text
from ..core.rcon import test_connection
from ..core.server import ServerManager, STATUS_LABEL
from ..core.store import Store
from . import anim
from .console import CommandInput, ConsoleView
from .dialogs import InstanceDialog
from .plugins_view import PluginsView
from .widgets import Badge, MetricTile, Sparkline
from .open_path import open_path


class _Signals(QObject):
    rcon_done = Signal(bool, str)


class InstanceView(QWidget):
    """左侧选中实例后显示的右侧内容。"""

    # 「插件」页里点「去下载中心装插件」
    download_requested = Signal()

    def __init__(self, store: Store, manager: ServerManager, instance: Instance, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("InstanceView")
        self.store = store
        self.manager = manager
        self.instance = instance
        self._pending_shot: QPixmap | None = None
        self.sampler = Sampler()
        self._signals = _Signals()
        self._signals.rcon_done.connect(self._on_rcon_result)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(12)

        layout.addWidget(self._build_header())

        self.tabs = QTabWidget()
        self.tabs.addTab(self._wrap_scroll(self._build_overview()), i18n.t("tab.overview"))
        self.tabs.addTab(self._build_console(), i18n.t("tab.console"))
        self.plugins_view = PluginsView()
        self.plugins_view.map_requested.connect(self._map_panel)
        self.plugins_view.rescan_requested.connect(lambda: self.reload_plugins(force=True))
        self.tabs.addTab(self.plugins_view, i18n.t("tab.plugins"))
        self.tabs.addTab(self._build_settings(), i18n.t("tab.settings"))
        self.tabs.tabBar().installEventFilter(self)
        self.tabs.currentChanged.connect(self._fade_tab)
        self.tabs.currentChanged.connect(lambda _i: self._sync_live_timer())
        layout.addWidget(self.tabs, 1)
        self._tab_keys = ["overview", "console", "plugins", "settings"]

        self.reload_config()

    # ------------------------------------------------------------------ 顶部
    # ------------------------------------------------------------------ 过渡
    def eventFilter(self, obj, event):  # noqa: N802
        """点标签页之前先把当前页拍下来，切换后用位图淡出，替换掉硬切。"""
        if obj is self.tabs.tabBar() and event.type() == QEvent.MouseButtonPress:
            current = self.tabs.currentWidget()
            if current is not None:
                self._pending_shot = current.grab()
        return super().eventFilter(obj, event)

    def _fade_tab(self, _index: int) -> None:
        shot, self._pending_shot = self._pending_shot, None
        page = self.tabs.currentWidget()
        if shot is not None and page is not None and not anim.has_webview(page):
            anim.veil(page, shot, 160)

    def _build_header(self) -> QWidget:
        header = QFrame()
        header.setObjectName("HeaderBar")
        outer = QVBoxLayout(header)
        outer.setContentsMargins(0, 0, 0, 12)
        outer.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.title_label = QLabel(self.instance.name)
        self.title_label.setObjectName("InstanceTitle")
        self.badge = Badge("stopped")
        row.addWidget(self.title_label)
        row.addWidget(self.badge)
        row.addStretch(1)

        self.start_btn = QPushButton("启动")
        self.start_btn.setProperty("kind", "primary")
        self.start_btn.clicked.connect(self._start)

        self.restart_btn = QPushButton("重启")
        self.restart_btn.setProperty("kind", "ghost")
        self.restart_btn.clicked.connect(self._restart)

        self.stop_btn = QPushButton("停止")
        self.stop_btn.setProperty("kind", "danger")
        self.stop_btn.clicked.connect(self._stop)

        self.folder_btn = QPushButton("打开目录")
        self.folder_btn.setProperty("kind", "ghost")
        self.folder_btn.clicked.connect(self._open_folder)

        row.addWidget(self.folder_btn)
        row.addWidget(self.restart_btn)
        row.addWidget(self.stop_btn)
        row.addWidget(self.start_btn)
        outer.addLayout(row)

        self.path_label = QLabel(self.instance.path)
        self.path_label.setObjectName("PathLabel")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        outer.addWidget(self.path_label)
        return header

    # ------------------------------------------------------------------ 概览
    @staticmethod
    def _wrap_scroll(page: QWidget) -> QScrollArea:
        """概览塞进滚动区：窗口矮的时候能滚，别把指标卡和走势图挤扁。"""
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        page.setMinimumWidth(320)
        area.setWidget(page)
        return area

    def _build_overview(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(12)

        tiles = QHBoxLayout()
        tiles.setSpacing(10)
        self.tile_status = MetricTile("运行状态", "已停止", "—")
        self.tile_players = MetricTile("在线玩家", "0", "暂无玩家")
        self.tile_memory = MetricTile("内存占用", "0 MB", i18n.tf("上限 {0} MB", self.instance.memory_mb))
        self.tile_address = MetricTile("服务端端口", "—", f"RCON {self.instance.rcon_port}")
        for tile in (self.tile_status, self.tile_players, self.tile_memory, self.tile_address):
            tiles.addWidget(tile, 1)
        layout.addLayout(tiles)

        quick = QFrame()
        quick.setObjectName("Card")
        quick.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        qlayout = QVBoxLayout(quick)
        qlayout.setContentsMargins(14, 12, 14, 12)
        qlayout.setSpacing(8)
        qtitle = QLabel("快捷操作")
        qtitle.setObjectName("SectionTitle")
        qlayout.addWidget(qtitle)

        qrow = QHBoxLayout()
        qrow.setSpacing(8)
        for text, cmd in (
            ("保存世界", "save-all"),
            ("广播消息", "__say__"),
            ("玩家列表", "list"),
            ("重载数据", "reload confirm"),
        ):
            btn = QPushButton(text)
            btn.setProperty("kind", "ghost")
            btn.clicked.connect(lambda _=False, c=cmd: self._quick_command(c))
            qrow.addWidget(btn)
        qrow.addStretch(1)
        qlayout.addLayout(qrow)

        self.address_hint = QLabel("")
        self.address_hint.setObjectName("Muted")
        self.address_hint.setTextInteractionFlags(Qt.TextSelectableByMouse)
        qlayout.addWidget(self.address_hint)
        layout.addWidget(quick)

        # 概览下方整块就是监控：设备占用 + 走势 + 本实例进程 + 日志尾巴。
        layout.addWidget(self._build_live_card(), 1)

        self.tile_status.set_value(STATUS_LABEL.get("stopped", "已停止"), "—")
        return page

    # ------------------------------------------------------------------ 资源监控（概览页）
    def _build_live_card(self) -> QFrame:
        """概览页的「资源监控」：设备四个指标 + CPU / 内存 60 秒走势 + 本实例占用。

        原先这块是「最近日志」占满整页，日志没起来时就是一片空白；现在上面先给
        实时占用，日志压成一条尾巴放在下面。
        """
        card = QFrame()
        self._live_card = card
        card.setObjectName("LiveCard")
        card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("监控")
        title.setObjectName("SectionTitle")
        self.live_sub = QLabel("")
        self.live_sub.setObjectName("Muted")
        head.addWidget(title)
        head.addSpacing(8)
        head.addWidget(self.live_sub, 1)
        lay.addLayout(head)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.lv_cpu = MetricTile("CPU 占用", "—", "—")
        self.lv_mem = MetricTile("内存", "—", "—")
        self.lv_disk = MetricTile("磁盘", "—", "—")
        self.lv_net = MetricTile("网络", "—", "—")
        for tile in (self.lv_cpu, self.lv_mem, self.lv_disk, self.lv_net):
            row.addWidget(tile, 1)
        lay.addLayout(row)

        charts_host = QWidget()
        charts_host.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        charts = QHBoxLayout(charts_host)
        charts.setContentsMargins(0, 0, 0, 0)
        charts.setSpacing(10)
        self.lv_cpu_chart = Sparkline("accent")
        self.lv_mem_chart = Sparkline("accent2")
        for key, chart in (("CPU 走势 · 最近 60 秒", self.lv_cpu_chart),
                           ("内存走势 · 最近 60 秒", self.lv_mem_chart)):
            chart.setMaximumHeight(220)   # 概览页空间大，走势图跟着长高，别留白
            box = QVBoxLayout()
            box.setSpacing(2)
            caption = QLabel(key)
            caption.setObjectName("CardTitle")
            box.addWidget(caption)
            box.addWidget(chart, 1)
            charts.addLayout(box, 1)
        lay.addWidget(charts_host, 1)

        self.live_inst = QLabel(i18n.tr("本实例未运行"))
        self.live_inst.setObjectName("Muted")
        self.live_inst.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.live_inst)

        # 最近日志压成一条尾巴：没输出时不至于空掉半页，有输出也能一眼扫到。
        lay.addSpacing(4)
        log_row = QHBoxLayout()
        log_title = QLabel("最近日志")
        log_title.setObjectName("CardTitle")
        more = QPushButton("查看完整控制台 →")
        more.setProperty("kind", "ghost")
        more.clicked.connect(lambda: self.tabs.setCurrentIndex(self.page_index("console")))
        log_row.addWidget(log_title)
        log_row.addStretch(1)
        log_row.addWidget(more)
        lay.addLayout(log_row)

        self.log_tail = ConsoleView()
        self.log_tail.setObjectName("LogTail")
        self.log_tail.setMaximumBlockCount(200)
        self.log_tail.setMinimumHeight(88)
        self.log_tail.setMaximumHeight(150)
        lay.addWidget(self.log_tail)

        self._live_timer = QTimer(self)
        self._live_timer.setInterval(1000)
        self._live_timer.timeout.connect(self._refresh_live)
        return card

    def _sync_live_timer(self) -> None:
        """只有「概览」页真正露出来时才每秒采样，切走 / 切实例就停。"""
        on = self.isVisible() and self.tabs.currentIndex() == 0
        if on:
            if not self._live_timer.isActive():
                self._live_timer.start()
            self._refresh_live()
        else:
            self._live_timer.stop()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_live_timer()

    def hideEvent(self, event) -> None:  # noqa: N802
        self._live_timer.stop()
        super().hideEvent(event)

    def _refresh_live(self) -> None:
        home = getattr(self.store.settings, "home_dir", None)
        host = self.sampler.host(home)
        self.lv_cpu.set_value(f"{host['cpu']:.0f}%",
                              i18n.tf("{0} 核 · 负载 {1}", host["cores"], host["load"] or "—"))
        self.lv_mem.set_value(
            f"{host['mem_percent']:.0f}%",
            i18n.tf("已用 {0} / 共 {1}", human_bytes(host["mem_used"]), human_bytes(host["mem_total"])))
        if host["swap_total"]:
            self.lv_mem.setToolTip(i18n.tf("交换分区 {0} / {1}",
                                          human_bytes(host["swap_used"]), human_bytes(host["swap_total"])))
        self.lv_disk.set_value(f"{host['disk_percent']:.0f}%",
                               i18n.tf("已用 {0} / 共 {1}",
                                       human_bytes(host["disk_used"]), human_bytes(host["disk_total"])))
        self.lv_net.set_value(f"↑ {human_bytes(host['net_up'])}/s",
                              i18n.tf("↓ {0}/s · 开机 {1}",
                                      human_bytes(host["net_down"]), uptime_text(host["uptime"])))
        self.lv_cpu_chart.push(host["cpu"])
        self.lv_mem_chart.push(host["mem_percent"])
        self.live_sub.setText(i18n.tf("每 1 秒采样 · 开机 {0}", uptime_text(host["uptime"])))

        rt = self.manager.runtime(self.instance.id)
        pid = getattr(getattr(rt, "proc", None), "pid", None) if rt else None
        alive = bool(pid) and rt.status in ("starting", "running")
        info = self.sampler.process(pid if alive else None)
        if alive and info:
            i18n.set_text(self.live_inst, i18n.tf(
                "本实例 · CPU {0} · 内存 {1} · 线程 {2} · PID {3} · 已运行 {4}",
                f"{info['cpu']:.0f}%", human_bytes(info["rss"]),
                info["threads"] or "—", pid,
                uptime_text(time.time() - rt.started_at)
                if getattr(rt, "started_at", None) else uptime_text(info["uptime"])))
        else:
            i18n.set_text(self.live_inst, "本实例未运行")

    # ------------------------------------------------------------------ 控制台
    def _build_console(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(8)

        self.console = ConsoleView()
        layout.addWidget(self.console, 1)

        row = QHBoxLayout()
        self.cmd_input = CommandInput()
        self.cmd_input.submitted.connect(self._send_command)
        send = QPushButton("发送")
        send.clicked.connect(self.cmd_input.submit)
        row.addWidget(self.cmd_input, 1)
        row.addWidget(send)
        layout.addLayout(row)

        hint = QLabel("指令会写入服务端 stdin，与在服务器控制台输入完全一致。")
        hint.setObjectName("Muted")
        layout.addWidget(hint)
        return page

    # ------------------------------------------------------------------ 设置
    def _build_settings(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(16, 14, 16, 14)
        form.setSpacing(10)

        self.info_labels: dict[str, QLabel] = {}
        for key, title in (
            ("path", "服务端目录"), ("launch", "启动方式"),
            ("memory", "内存"), ("rcon", "RCON"), ("eula", "EULA"), ("plugins", "插件"),
        ):
            label = QLabel("—")
            label.setObjectName("Muted")
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            label.setWordWrap(True)
            self.info_labels[key] = label
            form.addRow(title, label)
        layout.addWidget(card)

        row = QHBoxLayout()
        edit_btn = QPushButton("编辑实例配置")
        edit_btn.setProperty("kind", "primary")
        edit_btn.clicked.connect(self._edit_instance)

        test_btn = QPushButton("测试 RCON")
        test_btn.clicked.connect(self._test_rcon)
        self.test_btn = test_btn

        props_btn = QPushButton("打开 server.properties")
        props_btn.setProperty("kind", "ghost")
        props_btn.clicked.connect(self._open_properties)

        row.addWidget(edit_btn)
        row.addWidget(test_btn)
        row.addWidget(props_btn)
        row.addStretch(1)
        layout.addLayout(row)

        tip = QLabel("插件网页面板的端口，可在“插件”页右键插件手动指定。")
        tip.setObjectName("Muted")
        layout.addWidget(tip)
        layout.addStretch(1)
        return page

    # ------------------------------------------------------------------ 管理页
    def page_index(self, key: str) -> int:
        """按名字找页签下标（「管理」插进来之后下标会变，别再写死数字）。"""
        try:
            return self._tab_keys.index(key)
        except ValueError:
            return 0

    def show_page(self, key: str) -> None:
        self.tabs.setCurrentIndex(self.page_index(key))

    # ------------------------------------------------------------------ 实例数据
    def reload_config(self) -> None:
        inst = self.store.get(self.instance.id) or self.instance
        self.instance = inst
        self.title_label.setText(inst.name)
        self.path_label.setText(inst.path)
        self.path_label.setToolTip(inst.path)
        self.tile_memory.set_value("—", i18n.tf("上限 {0} MB", inst.memory_mb))

        info = discovery.inspect_folder(inst.path)
        i18n.set_text(self.info_labels["path"], inst.path)
        script = inst.script or discovery.detect_start_script(inst.path) or ""
        use_script = bool(script) and inst.launch_mode != "jar"
        i18n.set_text(self.info_labels["launch"],
                      i18n.tf("启动脚本 {0}（内存 / JVM 参数由脚本决定）", script) if use_script
                      else i18n.tf("java -jar {0}（PATH 中的 java）", inst.jar))
        i18n.set_text(self.info_labels["memory"],
                      "由启动脚本决定" if use_script
                      else i18n.tf("最大 {0} MB", inst.memory_mb))
        i18n.set_text(self.info_labels["rcon"],
                      i18n.tf("端口 {0}", inst.rcon_port)
                      + i18n.tr("（已配置密码）" if inst.rcon_password else "（无密码）"))
        i18n.set_text(self.info_labels["eula"],
                      "已同意" if info["eula"] else "未同意（启动会自动提示）")
        i18n.set_text(self.info_labels["plugins"],
                      i18n.tf("{0} 个插件 jar", info["plugin_jars"]))

        port = str(info["server_port"]) if info["has_properties"] else "—"
        self.tile_address.set_value(port, f"RCON {inst.rcon_port}")
        i18n.set_text(
            self.address_hint,
            i18n.tf("端口 {0} · RCON {1} · 端口与密码都在 server.properties 里修改",
                    port, inst.rcon_port)
            if info["has_properties"] else "首次启动后生成 server.properties，随后显示端口")

    # ------------------------------------------------------------------ 状态
    def refresh_status(self, summary: dict) -> None:
        status = summary.get("status", "stopped")
        self.badge.set_status(status, summary.get("status_label"))
        self._buttons_for(status)

        uptime = summary.get("uptime", 0)
        uptime_text = (i18n.tf("{0} 小时 {1} 分", uptime // 3600, uptime % 3600 // 60)
                       if uptime >= 3600 else i18n.tf("{0} 分 {1} 秒", uptime // 60, uptime % 60))
        sub = f"PID {summary.get('pid')}" if summary.get("pid") else (summary.get("last_error") or "—")
        if status == "running":
            sub = i18n.tf("已运行 {0}", uptime_text) + (
                f" · PID {summary.get('pid')}" if summary.get("pid") else "")
            if summary.get("tps"):
                sub += f" · TPS {summary['tps']}"
        self.tile_status.set_value(STATUS_LABEL.get(status, status), sub)

        players = summary.get("players") or []
        self.tile_players.set_value(str(len(players)),
                                    ", ".join(players)[:120] or i18n.tr("暂无玩家"))
        mem = summary.get("memory_mb", 0)
        self.tile_memory.set_value(f"{mem:.0f} MB" if mem else "—",
                                   i18n.tf("上限 {0} MB", summary.get("memory_limit_mb")))

        if status in ("running", "starting") and summary.get("memory_mb", 0) > 0:
            limit = max(1, summary.get("memory_limit_mb") or 1)
            if mem / limit > 0.92:
                self.tile_memory.set_value(f"{mem:.0f} MB", i18n.tr("接近上限，建议调高内存"))

    def _buttons_for(self, status: str) -> None:
        self.start_btn.setEnabled(status in ("stopped", "crashed"))
        self.stop_btn.setEnabled(status in ("running", "starting"))
        self.restart_btn.setEnabled(status in ("running", "starting", "stopped", "crashed"))
        self.cmd_input.setEnabled(status == "running")

    def retranslate(self) -> None:
        for key, index in ((k, self.page_index(k)) for k in self._tab_keys):
            self.tabs.setTabText(index, i18n.t(f"tab.{key}"))
        self.plugins_view.refresh_language()
        self.reload_config()
        rt = self.manager.runtime(self.instance.id)
        if rt:
            self.refresh_status(rt.summary())
        i18n.localize_tree(self)

    def refresh_theme(self) -> None:
        self.plugins_view.refresh_theme()
        self.load_history()
        rt = self.manager.runtime(self.instance.id)
        if rt:
            self.refresh_status(rt.summary())

    # ------------------------------------------------------------------ 日志
    def append_log(self, line: str) -> None:
        self.console.append_line(line)
        self.log_tail.append_line(line)

    def load_history(self) -> None:
        data = self.manager.logs(self.instance.id, since=0, limit=800)
        lines = [e["line"] for e in data["lines"]]
        self.console.clear()
        self.console.append_lines(lines)
        self.log_tail.clear()
        self.log_tail.append_lines(lines[-30:])

    # ------------------------------------------------------------------ 操作
    def _start(self) -> None:
        from .dialogs import ensure_eula

        if not ensure_eula(self.instance, self):
            return
        ok, msg = self.manager.start(self.instance.id)
        if not ok:
            QMessageBox.warning(self, "无法启动", msg)

    def _stop(self) -> None:
        ok, msg = self.manager.stop(self.instance.id)
        if not ok:
            QMessageBox.information(self, "提示", msg)

    def _restart(self) -> None:
        ok, msg = self.manager.restart(self.instance.id)
        if not ok:
            QMessageBox.information(self, "提示", msg)

    def _open_folder(self) -> None:
        path = Path(self.instance.path)
        if path.is_dir():
            if not open_path(path):
                QMessageBox.information(self, "打不开文件管理器",
                                        "系统里没有可用的文件管理器，请手动打开：\n" + str(path))
        else:
            QMessageBox.warning(self, "目录不存在", str(path))

    def _open_properties(self) -> None:
        path = Path(self.instance.path) / "server.properties"
        if path.is_file():
            open_path(path)
        else:
            QMessageBox.information(self, "还没有配置文件", "服务端第一次启动后才会生成 server.properties。")

    def _quick_command(self, cmd: str) -> None:
        if cmd == "__say__":
            text, ok = QInputDialog.getText(self, "广播消息", "发送给所有玩家的内容：")
            if not ok or not text.strip():
                return
            cmd = f"say {text.strip()}"
        ok, msg = self.manager.command(self.instance.id, cmd)
        if not ok:
            QMessageBox.information(self, "无法发送", msg)

    def _send_command(self, text: str) -> None:
        ok, msg = self.manager.command(self.instance.id, text)
        if not ok:
            QMessageBox.information(self, "无法发送", msg)

    def _edit_instance(self) -> None:
        dialog = InstanceDialog(self.store, self.store.get(self.instance.id), self)
        if dialog.exec():
            self.reload_config()
            self.manager.invalidate_plugins(self.instance.id)
            self.reload_plugins(force=True)
            self.store.touch(self.instance.id)

    def _test_rcon(self) -> None:
        inst = self.instance
        self.test_btn.setEnabled(False)
        i18n.set_text(self.test_btn, "测试中…")

        def worker() -> None:
            try:
                ok, msg = test_connection("127.0.0.1", inst.rcon_port, inst.rcon_password)
            except Exception as exc:  # noqa: BLE001
                ok, msg = False, str(exc)
            self._signals.rcon_done.emit(ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _on_rcon_result(self, ok: bool, msg: str) -> None:
        self.test_btn.setEnabled(True)
        i18n.set_text(self.test_btn, "测试 RCON")
        if ok:
            QMessageBox.information(self, "RCON 连接成功", msg)
        else:
            QMessageBox.warning(self, "RCON 连接失败",
                                i18n.tf("{0}\n\n请确认 server.properties 里 enable-rcon=true、"
                                        "rcon.password 正确，并已通过 stop/重启让配置生效。", msg))

    # ------------------------------------------------------------------ 插件
    def reload_plugins(self, force: bool = False) -> None:
        plugins = self.manager.plugins(self.instance.id, force=force)
        self.plugins_view.set_plugins(plugins)

    def _map_panel(self, data: dict) -> None:
        from .dialogs import PanelMappingDialog

        name = data.get("name") or "插件"
        dialog = PanelMappingDialog(name, data, self)
        code = dialog.exec()
        if code == 2:  # 清除
            self.store.set_panel_override(name, None)
            self.manager.invalidate_plugins(self.instance.id)
            self.reload_plugins(force=True)
            return
        if code:
            payload = dialog.panel_data()
            if payload is None:
                QMessageBox.warning(self, "地址为空", "外部站点需要填写完整 URL。")
                return
            self.store.set_panel_override(name, payload)
            self.manager.invalidate_plugins(self.instance.id)
            self.reload_plugins(force=True)

    def open_panel(self, web: dict) -> None:
        """插件面板一律交给系统浏览器，软件里不再内嵌 Chromium。"""
        url = (web or {}).get("url", "")
        if url:
            QDesktopServices.openUrl(QUrl(url))
