"""主窗口：左侧实例竖列 + 右侧详情。"""
from __future__ import annotations

import logging
import threading
from pathlib import Path

from PySide6.QtCore import QByteArray, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox, QPushButton,
    QSplitter, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from ..config import APP_NAME, APP_NAME_CN, DATA_DIR, VERSION
from ..core import discovery, library, updates
from ..core.monitor import Sampler, human_bytes
from ..core.models import Instance
from ..core.server import ServerManager
from ..core.store import Store
from ..remote.api import ControlServer
from .dialogs import InstanceDialog, SettingsDialog, UpdateDialog
from .instance_view import InstanceView
from . import anim
from .liquid import LiquidBackdrop
from .sidebar import Sidebar
from . import theme
from .. import i18n
from .widgets import EmptyState
from .open_path import open_path

log = logging.getLogger(__name__)


class QtBridge(QObject):
    event = Signal(str, dict)
    api_ready = Signal(bool, str)
    update_ready = Signal(object, str, bool)   # release, 错误说明, 是否手动触发


class MainWindow(QMainWindow):
    def __init__(self, store: Store, manager: ServerManager, bus, api: ControlServer) -> None:
        super().__init__()
        i18n.set_lang(store.settings.language)
        self.store = store
        self.manager = manager
        self.api = api
        self._views: dict[str, InstanceView] = {}
        self._snapshots: dict[str, dict] = {}
        self._current_id: str | None = None
        self._closing = False
        self._dropped = 0
        self.setAcceptDrops(True)

        self.setWindowTitle(f"{APP_NAME_CN} v{VERSION}")
        self.setWindowIcon(theme.app_icon())
        self.resize(1320, 840)
        self.setMinimumSize(1000, 640)
        self._restore_geometry()

        self.bridge = QtBridge()
        self.bridge.event.connect(self._on_event)
        self.bridge.api_ready.connect(self._on_api_ready)
        self.bridge.update_ready.connect(self._on_update_result)
        bus.subscribe(self.bridge.event.emit)

        self._build_menu()
        self._build_central()
        self._build_statusbar()
        self._build_tray()

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

        self.plugin_timer = QTimer(self)
        self.plugin_timer.setInterval(15000)
        self.plugin_timer.timeout.connect(self._refresh_plugin_status)
        self.plugin_timer.start()

        self._refresh_sidebar()
        self._refresh_bot_label()
        i18n.install_messagebox_hook()
        i18n.localize_tree(self)
        QTimer.singleShot(300, self._start_api_async)
        QTimer.singleShot(600, self._auto_start_instances)
        QTimer.singleShot(1800, self.check_updates)

    # ------------------------------------------------------------------ 界面
    def _build_menu(self) -> None:
        """导航栏：全部平铺，没有任何下拉菜单。

        左侧：添加服务端 / 下载中心 / 启动脚本 / BOT 连接 / 帮助 / 说明 / 退出
        设置收进「说明」弹窗；机器人因为要天天看连接状态，留在动作条上。
        右侧：主题菜单 / 液态开关 / 中英文 / 版本号。
        主题切换只是从「BOT 连接」旁边挪走，功能仍在；「主题 · 当前主题」点开就是四套。
        """
        self.menuBar().hide()
        self.action_bar = QWidget()
        self.action_bar.setObjectName("ActionBar")
        row = QHBoxLayout(self.action_bar)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(4)

        def chip(text: str, slot, tip: str = "", shortcut: str = "", checkable: bool = False):
            btn = QPushButton(text)
            btn.setObjectName("ActionChip")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setCheckable(checkable)
            if tip:
                btn.setToolTip(tip)
            if shortcut:
                btn.setShortcut(QKeySequence(shortcut))
            btn.clicked.connect(slot)
            row.addWidget(btn)
            return btn

        self.nav_add = chip(i18n.t("nav.add"), lambda: self.add_instance(),
                            "新建一个服务端实例（Ctrl+N）", "Ctrl+N")
        self.nav_download = chip("下载中心", self.open_download, "下载服务端内核与插件")
        self.nav_script = chip("启动脚本", self.open_script_dialog, "生成 start.sh / start.bat")
        self.nav_bot = chip(i18n.t("nav.bot"), self.open_bot_settings,
                            "OneBot / QQ 官方机器人设置")
        self.nav_help = chip(i18n.t("nav.help"), lambda: QDesktopServices.openUrl(
            QUrl("https://dazzlingshadow.rth1.xyz/#help")), i18n.t("nav.help_tip"), "F1")
        self.nav_about = chip("说明", self._about, "关于、设置与检查更新（Ctrl+,）", "Ctrl+,")
        self.nav_update = chip(i18n.tr("发现新版本"), self._show_update,
                               i18n.tr("检测到新版本，点这里查看"))
        self.nav_update.setProperty("noi18n", True)   # 文案含版本号，由 retranslate 自己拼
        self.nav_update.setVisible(False)
        self.nav_quit = chip("退出", self.quit_app, "关闭程序")

        row.addStretch(1)

        # 右侧：主题菜单（不再挨着「BOT 连接」）、液态开关、语言、版本号
        self.theme_buttons: dict[str, QPushButton] = {}

        self.theme_button = QPushButton()
        self.theme_button.setObjectName("ThemeChip")
        self.theme_button.setCursor(Qt.PointingHandCursor)
        self.theme_button.setToolTip(i18n.tr("切换界面主题（四套）"))
        self.theme_menu = QMenu(self.theme_button)
        self._theme_actions: dict[str, QAction] = {}
        for key, spec in theme.THEMES.items():
            act = QAction(spec.label, self.theme_menu)
            act.setCheckable(True)
            act.setData(key)
            act.setChecked(key == self.store.settings.theme)
            self._theme_actions[key] = act
            self.theme_menu.addAction(act)
        self.theme_menu.triggered.connect(lambda a: self.apply_theme(a.data()))
        self.theme_button.setMenu(self.theme_menu)
        self._sync_theme_button()
        row.addWidget(self.theme_button)

        self.liquid_button = QPushButton("液态")
        self.liquid_button.setObjectName("ThemeChip")
        self.liquid_button.setCursor(Qt.PointingHandCursor)
        self.liquid_button.setCheckable(True)
        self.liquid_button.setChecked(self.store.settings.liquid)
        self.liquid_button.setToolTip("开 / 关背景液态玻璃效果")
        self.liquid_button.clicked.connect(
            lambda _c=False: self.set_liquid(self.liquid_button.isChecked()))
        row.addWidget(self.liquid_button)

        self.lang_button = QPushButton(i18n.t("nav.lang"))
        self.lang_button.setObjectName("ThemeChip")
        self.lang_button.setCursor(Qt.PointingHandCursor)
        self.lang_button.setToolTip("切换界面语言 / Switch language")
        self.lang_button.clicked.connect(self.toggle_language)
        row.addWidget(self.lang_button)

        # 版本号常驻动作条最右端：一眼能看出手里跑的是哪个版本，点一下就是手动检查更新
        self.version_badge = QPushButton(f"v{VERSION}")
        self.version_badge.setObjectName("VersionChip")
        self.version_badge.setProperty("noi18n", True)
        self.version_badge.setCursor(Qt.PointingHandCursor)
        self.version_badge.setToolTip(i18n.tf("当前版本 v{0} · 点击检查更新", VERSION))
        self.version_badge.clicked.connect(lambda: self.check_updates(manual=True))
        row.addWidget(self.version_badge)

        self.action_bar.setFixedHeight(50)

    # ------------------------------------------------------------------ 语言
    def toggle_language(self) -> None:
        code = "en" if self.store.settings.language != "en" else "zh"
        self.store.settings.language = code
        i18n.set_lang(code)
        self.store.save_settings()
        self.retranslate()
        self.statusBar().showMessage("Language: English" if code == "en" else "界面语言：中文", 2000)

    def retranslate(self) -> None:
        self.nav_add.setText(i18n.t("nav.add"))
        if hasattr(self, "nav_bot"):
            self.nav_bot.setText(i18n.t("nav.bot"))
        self.nav_help.setText(i18n.t("nav.help"))
        if hasattr(self, "sys_label"):
            self.sys_label.setToolTip(i18n.tr(
                "整机实时占用：CPU / 内存 / 磁盘 / 网络"))
            self._tick_meter()
        if hasattr(self, "nav_update"):
            ver = getattr(self, "_update_release", None)
            self.nav_update.setText(i18n.tf("发现新版本 v{0}", ver.version) if ver
                                    else i18n.tr("发现新版本"))
            self.nav_update.setToolTip(i18n.tr("检测到新版本，点这里查看"))
        self.lang_button.setText(i18n.t("nav.lang"))
        for key, btn in getattr(self, "theme_buttons", {}).items():
            label = theme.THEMES[key].label
            btn.setText(self._theme_en(label) if self.store.settings.language == "en" else label)
        for key, act in getattr(self, "_theme_actions", {}).items():
            label = theme.THEMES[key].label
            act.setText(self._theme_en(label) if self.store.settings.language == "en" else label)
        self._sync_theme_button()
        if hasattr(self, "theme_button"):
            self.theme_button.setToolTip(i18n.tr("切换界面主题（四套）"))
        if hasattr(self, "version_badge"):
            self.version_badge.setToolTip(i18n.tf("当前版本 v{0} · 点击检查更新", VERSION))
        if hasattr(self, "liquid_button"):
            self.liquid_button.setText(i18n.tr("液态") if i18n.current_lang() != "en" else "Liquid")
        if hasattr(self, "sidebar"):
            self.sidebar.retranslate()
        if hasattr(self, "empty"):
            self.empty.retranslate()
        for view in self._views.values():
            view.retranslate()
        self._refresh_bot_label()
        self._set_api_state(*self._api_state)
        if hasattr(self, "theme_label"):
            i18n.set_text(self.theme_label, i18n.tf("主题：{0}", i18n.tr(theme.current().label)))
        i18n.localize_tree(self)
        for view in self._views.values():
            i18n.localize_tree(view)

    def _sync_theme_button(self, key: str = "") -> None:
        """主题按钮显示当前主题名；菜单里的勾跟着走。"""
        if key not in theme.THEMES:
            key = self.store.settings.theme if self.store.settings.theme in theme.THEMES \
                else theme.DEFAULT_THEME
        label = theme.THEMES[key].label
        shown = self._theme_en(label) if self.store.settings.language == "en" else label
        if hasattr(self, "theme_button"):
            self.theme_button.setText(i18n.tf("主题 · {0}", shown))
        for act_key, act in getattr(self, "_theme_actions", {}).items():
            act.setChecked(act_key == key)

    @staticmethod
    def _theme_en(label: str) -> str:
        return {"深空紫": "Deep Purple", "暗夜翠": "Night Jade",
                "晨雾浅色": "Morning Light", "暮色青": "Dusk Teal"}.get(label, label)

    def open_download(self) -> None:
        from .download_dialog import DownloadDialog

        target = ""
        inst = self._current_instance()
        if inst is not None:
            target = inst.path
        DownloadDialog(self.store, self, target_dir=target).exec()

    def open_script_dialog(self) -> None:
        from .script_dialog import ScriptDialog

        dialog = ScriptDialog(self.store, self._current_instance(), self)
        dialog.exec()

    def open_bot_settings(self) -> None:
        self.open_settings(tab="bot")

    def _build_central(self) -> None:
        self.sidebar = Sidebar()
        self.sidebar.instance_selected.connect(self._select_instance)
        self.sidebar.add_requested.connect(self.add_instance)
        self.sidebar.context_action.connect(self._context_action)

        self.stack = QStackedWidget()
        self.stack.setObjectName("ContentStack")
        self.empty = EmptyState()
        self.empty.add_requested.connect(self.add_instance)
        self.stack.addWidget(self.empty)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.sidebar)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([268, 1050])
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(1)
        self.splitter = splitter

        root = LiquidBackdrop()
        shell = QVBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        shell.addWidget(self.action_bar)
        shell.addWidget(splitter)
        self.backdrop = root
        self.setCentralWidget(root)

    def _build_statusbar(self) -> None:
        bar = self.statusBar()
        self._api_state: tuple[str, str, str] = ("muted", "控制服务：未启动", "")
        self.api_label = QLabel(self._api_state[1])
        self.api_label.setObjectName("ApiStatus")
        self.api_label.setProperty("state", "muted")
        self.api_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bar.addWidget(self.api_label)

        self.bot_label = QLabel("")
        self.bot_label.setCursor(Qt.PointingHandCursor)
        self.bot_label.mousePressEvent = lambda _e: self.open_settings()  # noqa: ARG005
        bar.addWidget(self.bot_label, 1)

        self.theme_label = QLabel(i18n.tf("主题：{0}", i18n.tr(theme.current().label)))
        self.theme_label.setObjectName("Muted")
        bar.addPermanentWidget(self.theme_label)

        # 资源占用常显：状态栏右侧一行「CPU / 内存」，只显示，不接点击。
        # 放在这里是因为它跟「控制服务 / 机器人 / 主题 / 版本」这些常驻状态是同一类信息，
        # 而且不占导航条的位置。
        self.sys_label = QLabel("")
        self.sys_label.setObjectName("SysMeter")
        self.sys_label.setToolTip(i18n.tr(
            "整机实时占用：CPU / 内存 / 磁盘 / 网络"))
        bar.addPermanentWidget(self.sys_label)

        self._meter_sampler = Sampler()
        self._meter_timer = QTimer(self)
        self._meter_timer.setInterval(2000)
        self._meter_timer.timeout.connect(self._tick_meter)
        self._meter_timer.start()
        self._tick_meter()

        version = QLabel(f"v{VERSION}")
        version.setStyleSheet(f"padding-right:6px; color:{theme.current().muted};")
        self.version_label = version
        bar.addPermanentWidget(version)

    def _build_tray(self) -> None:
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(theme.app_icon(), self)
        self.tray.setToolTip(APP_NAME_CN)
        menu = QMenu()
        show_action = menu.addAction(i18n.tr("显示主界面"))
        show_action.triggered.connect(self._restore_window)
        menu.addSeparator()
        quit_action = menu.addAction(i18n.tr("退出"))
        quit_action.triggered.connect(self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self._restore_window()
                                    if reason == QSystemTrayIcon.DoubleClick else None)
        self.tray.show()

    # ------------------------------------------------------------------ 实例列表
    # ------------------------------------------------------------------ 拖拽导入
    def dragEnterEvent(self, event) -> None:
        if self._dropped_paths(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if self._dropped_paths(event.mimeData()):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        paths = self._dropped_paths(event.mimeData())
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self.import_paths(paths)

    @staticmethod
    def _dropped_paths(mime) -> list[Path]:
        if not mime.hasUrls():
            return []
        out: list[Path] = []
        for url in mime.urls():
            if not url.isLocalFile():
                continue
            p = Path(url.toLocalFile())
            if p.is_dir() or p.suffix.lower() == ".jar":
                out.append(p)
        return out

    def import_paths(self, paths: list[Path]) -> None:
        """登记拖进来的服务端文件夹（原地使用，不复制）或 jar（建目录放进去）。"""
        added: list[str] = []
        skipped: list[str] = []
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for src in paths:
                try:
                    if src.suffix.lower() == ".jar":
                        folder, name, jar = library.import_jar(src)
                        existing = next((i for i in self.store.instances
                                         if Path(i.path) == folder), None)
                        if existing is None:
                            inst = Instance(name=name, path=str(folder), jar=jar,
                                            script="", launch_mode="auto")
                            self.store.add(inst)
                            added.append(name)
                        continue
                    if not library.looks_like_server(src):
                        skipped.append(i18n.tf("{0}（不像服务端目录）", src.name))
                        continue
                    folder, name = library.import_folder(src)
                    if any(Path(i.path) == Path(folder) for i in self.store.instances):
                        skipped.append(i18n.tf("{0}（已在列表里）", src.name))
                        continue
                    script = discovery.detect_start_script(str(folder)) or ""
                    props = discovery.read_server_properties(str(folder))
                    inst = Instance(
                        name=name, path=str(folder),
                        jar=discovery.detect_jar(str(folder)) or "server.jar", script=script,
                        launch_mode="auto",
                        rcon_port=int(props.get("rcon.port") or 25575),
                        rcon_password=props.get("rcon.password", ""),
                    )
                    self.store.add(inst)
                    added.append(name)
                except Exception as exc:  # 单个失败不影响其它
                    log.exception("导入失败 %s", src)
                    skipped.append(f"{src.name}（{exc}）")
        finally:
            QApplication.restoreOverrideCursor()

        self._refresh_sidebar()
        if added:
            target = next((i for i in self.store.instances if i.name == added[-1]), None)
            if target:
                self._select_instance(target.id)
            sep = ", " if i18n.current_lang() == "en" else "、"
            self.statusBar().showMessage(
                i18n.tf("已添加 {0} 个服务端（直接使用原目录）：{1}", len(added), sep.join(added)), 4000)
        if skipped:
            QMessageBox.information(self, "部分未导入", "\n".join(skipped))

    def _refresh_sidebar(self) -> None:
        snapshots = self.manager.snapshots()
        self._snapshots = {s["id"]: s for s in snapshots}
        self.sidebar.set_instances(snapshots)
        if self._current_id is None and snapshots:
            self._select_instance(snapshots[0]["id"])
        if not snapshots:
            self.stack.setCurrentWidget(self.empty)
            self._current_id = None

    def _tick_meter(self) -> None:
        """状态栏那行「CPU / 内存」：每 2 秒刷一次，采不到就显示 —，不弹不闹。"""
        try:
            info = self._meter_sampler.host()
        except Exception as exc:  # noqa: BLE001
            log.debug("状态栏资源采样失败：%s", exc)
            i18n.set_text(self.sys_label, "CPU — · " + i18n.tr("内存") + " —")
            return
        cpu = f"{info.get('cpu', 0):.0f}"
        mem_pct = f"{info.get('mem_percent', 0):.0f}"
        used = human_bytes(info.get("mem_used", 0))
        total = human_bytes(info.get("mem_total", 0))
        i18n.set_text(self.sys_label, i18n.tf("CPU {0}% · 内存 {1}%", cpu, mem_pct))
        self.sys_label.setToolTip(i18n.tf(
            "整机实时占用\nCPU {0}% · {1} 核\n内存 {2} / {3}（{4}%）\n"
            "磁盘 {5}% · 网络 ↑{6}/s ↓{7}/s",
            cpu, info.get("cores", "?"), used, total, mem_pct,
            f"{info.get('disk_percent', 0):.0f}",
            human_bytes(info.get("net_up", 0)), human_bytes(info.get("net_down", 0))))

    def _select_instance(self, instance_id: str) -> None:
        inst = self.store.get(instance_id)
        if not inst:
            return
        self._current_id = instance_id
        view = self._views.get(instance_id)
        if view is None:
            view = InstanceView(self.store, self.manager, inst)
            view.download_requested.connect(self.open_download)
            self._views[instance_id] = view
            self.stack.addWidget(view)
            view.load_history()
            view.reload_plugins()
        else:
            view.reload_config()
        if self.stack.currentWidget() is not view:
            anim.crossfade_switch(self.stack, lambda: self.stack.setCurrentWidget(view), 180)
        else:
            self.stack.setCurrentWidget(view)
        sidebar = getattr(self, "sidebar", None)
        if sidebar is not None:
            sidebar.select(instance_id)
        summary = self._snapshots.get(instance_id)
        if summary:
            view.refresh_status(summary)
        self.store.touch(instance_id)
        self.setWindowTitle(f"{inst.name} · {APP_NAME_CN}")

    def _current_instance(self):
        if not self._current_id:
            return None
        return self.store.get(self._current_id)

    def _current_view(self) -> InstanceView | None:
        if not self._current_id:
            return None
        return self._views.get(self._current_id)

    # ------------------------------------------------------------------ 事件
    def _on_event(self, kind: str, payload: dict) -> None:
        iid = payload.get("instance_id")
        view = self._views.get(iid) if iid else None
        if kind == "log" and view:
            view.append_log(payload.get("line", ""))
        elif kind == "status" and view:
            snap = self._snapshots.get(iid, {})
            snap.update({"status": payload.get("status"), "status_label": payload.get("label")})
            self._snapshots[iid] = snap
            view.refresh_status(snap)
        elif kind == "plugins" and view:
            QTimer.singleShot(200, view.reload_plugins)

    def _tick(self) -> None:
        qq_state = (self.api.qqbot.status_text(),
                    getattr(self.api, "onebot_state", ("", ""))[0],
                    getattr(self.api, "onebot_state", ("", ""))[1])
        if qq_state != getattr(self, "_qq_state_shown", None):
            self._qq_state_shown = qq_state
            self._refresh_bot_label()
        self._refresh_sidebar()
        view = self._current_view()
        summary = self._snapshots.get(self._current_id) if self._current_id else None
        if view and summary:
            view.refresh_status(summary)

    def _refresh_plugin_status(self) -> None:
        view = self._current_view()
        if not view:
            return
        summary = self._snapshots.get(view.instance.id, {})
        if view.tabs.currentIndex() == 2 and summary.get("status") in ("running", "starting", "stopped", "crashed"):
            view.reload_plugins()

    # ------------------------------------------------------------------ 远程控制
    def _start_api_async(self) -> None:
        def worker() -> None:
            ok, msg = self.api.start()
            self._emit_api_ready(ok, msg)

        threading.Thread(target=worker, daemon=True, name="api-start").start()

    def _restart_api_async(self) -> None:
        def worker() -> None:
            self.api.stop()
            ok, msg = self.api.start()
            self._emit_api_ready(ok, msg)

        threading.Thread(target=worker, daemon=True, name="api-restart").start()

    def _emit_api_ready(self, ok: bool, msg: str) -> None:
        """窗口正在销毁时后台线程就别再发信号了，免得退出时报 Signal source has been deleted。"""
        try:
            self.bridge.api_ready.emit(ok, msg)
        except RuntimeError:
            pass

    def _on_api_ready(self, ok: bool, msg: str) -> None:
        if ok:
            self._set_api_state("ok", i18n.tf("控制服务：运行中 · 端口 {0}", self.api.port),
                                i18n.tf("端口 {0}\n令牌：{1}", self.api.port, self.api.token))
        elif msg == "远程控制已关闭":
            self._set_api_state("muted", i18n.tr("控制服务：已关闭"), "")
        else:
            self._set_api_state("error", i18n.tf("控制服务未启动：{0}", msg), i18n.tr(msg))
        self._refresh_bot_label()

    def _set_api_state(self, state: str, text: str, tooltip: str = "") -> None:
        self._api_state = (state, text, tooltip)
        i18n.set_text(self.api_label, text)
        self.api_label.setToolTip(tooltip)
        self.api_label.setProperty("state", state)
        self.api_label.style().unpolish(self.api_label)
        self.api_label.style().polish(self.api_label)

    def show_remote_info(self) -> None:
        if not self.api.running:
            QMessageBox.warning(self, "控制服务未运行",
                                "请先在 设置 → 远程控制 里启用并保存，或检查端口是否被占用。")
            return
        text = i18n.tf("服务端口：{0}\n访问令牌：{1}\n\n"
                       "手机与电脑连同一个 Wi-Fi 即可访问；机器人上报地址使用本机回环即可。",
                       self.api.port, self.api.token)
        QMessageBox.information(self, "远程访问信息", text)

    def _copy_remote_info(self) -> None:
        if not self.api.running:
            QMessageBox.information(self, "提示", "控制服务尚未启动。")
            return
        text = i18n.tf("令牌：{0}", self.api.token)
        QGuiApplication.clipboard().setText(text)
        self.statusBar().showMessage(i18n.tr("访问地址与令牌已复制"), 2500)

    # ------------------------------------------------------------------ 实例操作
    def add_instance_from_folder(self, folder: str) -> None:
        """下载完的目录一键加进列表（不弹表单，直接按目录里现有的东西认）。"""
        path = str(Path(folder))
        if not Path(path).is_dir():
            QMessageBox.warning(self, "目录不存在", path)
            return
        for inst in self.store.instances:
            if inst.path and Path(inst.path) == Path(path):
                self._select_instance(inst.id)
                self.statusBar().showMessage(i18n.tf("这个目录已经在列表里：{0}", inst.name), 3000)
                return
        script = discovery.detect_start_script(path) or ""
        jar = discovery.detect_jar(path) or "server.jar"
        if not script and not (Path(path) / jar).is_file():
            QMessageBox.warning(
                self, "没有可用的启动方式",
                i18n.tr("目录里既没有启动脚本，也没有可用的 jar。\n请先下载服务端 jar，或放入 start.bat / start.sh。"))
            return
        props = discovery.read_server_properties(path)
        inst = Instance(
            name=Path(path).name, path=path, jar=jar, script=script, launch_mode="auto",
            rcon_port=int(props.get("rcon.port") or 25575),
            rcon_password=props.get("rcon.password", ""),
        )
        self.store.add(inst)
        self._refresh_sidebar()
        self._select_instance(inst.id)
        self.statusBar().showMessage(i18n.tf("已把 {0} 加进列表", inst.name), 4000)

    def add_instance(self) -> None:
        dialog = InstanceDialog(self.store, None, self)
        if dialog.exec() and dialog.instance:
            self._refresh_sidebar()
            self._select_instance(dialog.instance.id)

    def _context_action(self, action: str, instance_id: str) -> None:
        if action == "open_folder":
            inst = self.store.get(instance_id)
            if inst:
                open_path(inst.path)
        elif action == "edit":
            inst = self.store.get(instance_id)
            if inst:
                dialog = InstanceDialog(self.store, inst, self)
                if dialog.exec():
                    view = self._views.get(instance_id)
                    if view:
                        view.reload_config()
                        self.manager.invalidate_plugins(instance_id)
                        view.reload_plugins(force=True)
        elif action == "remove":
            self._remove_instance(instance_id)
        elif action == "start":
            from .dialogs import ensure_eula

            inst = self.store.get(instance_id)
            if inst is None or not ensure_eula(inst, self):
                return
            ok, msg = self.manager.start(instance_id)
            if not ok:
                QMessageBox.warning(self, "无法启动", msg)
        elif action == "stop":
            self.manager.stop(instance_id)
        elif action == "restart":
            self.manager.restart(instance_id)

    def _remove_instance(self, instance_id: str) -> None:
        inst = self.store.get(instance_id)
        if not inst:
            return
        if self.manager.runtime(instance_id) and self.manager.runtime(instance_id).status in ("running", "starting"):
            QMessageBox.warning(self, "实例正在运行", "请先停止服务端，再从列表移除。")
            return
        answer = QMessageBox.question(
            self, "从列表移除",
            i18n.tf("确定把「{0}」从列表移除吗？\n\n只删除配置记录，不会删除服务端目录里的任何文件。",
                            inst.name),
        )
        if answer != QMessageBox.Yes:
            return
        self.store.remove(instance_id)
        view = self._views.pop(instance_id, None)
        if view:
            self.stack.removeWidget(view)
            view.deleteLater()
        if self._current_id == instance_id:
            self._current_id = None
        self._refresh_sidebar()

    def _start_current(self) -> None:
        if self._current_view():
            self._current_view()._start()

    def _stop_current(self) -> None:
        if self._current_view():
            self._current_view()._stop()

    def _restart_current(self) -> None:
        if self._current_view():
            self._current_view()._restart()

    def _open_current_folder(self) -> None:
        if self._current_view():
            self._current_view()._open_folder()

    def _rescan_current(self) -> None:
        view = self._current_view()
        if view:
            view.reload_plugins(force=True)
            view.show_page("plugins")

    def _auto_start_instances(self) -> None:
        from ..core import discovery

        for inst in list(self.store.instances):
            if not inst.auto_start:
                continue
            # 开机自启不弹窗：没同意 EULA 的直接跳过，免得每次启动都卡一个提示
            folder = Path(inst.path) if inst.path else None
            if folder and folder.is_dir() and not discovery.is_eula_accepted(folder):
                continue
            self.manager.start(inst.id)

    # ------------------------------------------------------------------ 设置 / 退出
    def open_settings(self, tab: str = "") -> None:
        old = (self.store.settings.api_host, self.store.settings.api_port,
               self.store.settings.api_enabled, self.store.settings.api_token)
        old_ob = (self.store.settings.onebot_enabled, self.store.settings.onebot_api,
                  self.store.settings.onebot_token, self.store.settings.onebot_secret)
        old_qq = (self.store.settings.qqbot_enabled, self.store.settings.qqbot_app_id,
                  self.store.settings.qqbot_app_secret, self.store.settings.qqbot_sandbox)
        dialog = SettingsDialog(self.store, self.api.lan_url if self.api.running else "", self,
                                apply_theme=self.apply_theme, qqbot=self.api.qqbot, tab=tab)
        if dialog.exec():
            new = (self.store.settings.api_host, self.store.settings.api_port,
                   self.store.settings.api_enabled, self.store.settings.api_token)
            if new != old:
                if not self.store.settings.api_enabled and not self.store.settings.onebot_enabled:
                    # 只关本地 HTTP，不连带停掉 QQ 官方机器人（它不吃本地端口）
                    self.api.stop(keep_bot=True)
                    try:
                        self.api.qqbot.start()
                    except Exception:  # noqa: BLE001
                        pass
                    self._set_api_state("muted", "控制服务：已关闭（机器人不受影响）")
                else:
                    self._restart_api_async()
            new_ob = (self.store.settings.onebot_enabled, self.store.settings.onebot_api,
                      self.store.settings.onebot_token, self.store.settings.onebot_secret)
            if new_ob != old_ob:
                from ..core import botlog

                if self.store.settings.onebot_enabled:
                    addr = self.store.settings.onebot_api or "（空）"
                    botlog.add("OneBot", i18n.tf("设置已保存，按新地址重连：{0}", addr))
                else:
                    botlog.add("OneBot", "设置已保存，OneBot 已关闭")
                self.api.reload_onebot()
            new_qq = (self.store.settings.qqbot_enabled, self.store.settings.qqbot_app_id,
                      self.store.settings.qqbot_app_secret, self.store.settings.qqbot_sandbox)
            if new_qq != old_qq:
                ok, msg = self.api.qqbot.reload()
                log.info("QQ 官方机器人重载：%s / %s", ok, msg)
                self.statusBar().showMessage(i18n.tr(i18n.tf("QQ 官方机器人：{0}", msg)), 3000)
            self._refresh_bot_label()

    def _refresh_bot_label(self) -> None:
        s = self.store.settings
        parts = []
        if s.onebot_enabled:
            st, detail = getattr(self.api, "onebot_state", ("idle", ""))
            mark = {"ok": "已连接", "http": "等上报", "error": "连接失败", "idle": "未启动"}.get(st, "")
            parts.append(f"OneBot·{i18n.tr(mark)}" if mark else "OneBot")
        if s.qqbot_enabled:
            parts.append(i18n.tf("QQ官方·{0}", i18n.tr(self.api.qqbot.status_text())))
        i18n.set_text(self.bot_label, (i18n.tr("机器人：") + " / ".join(parts)) if parts else "")
        detail = getattr(self.api, "onebot_state", ("", ""))[1] if s.onebot_enabled else ""
        count = int(getattr(self.api, "onebot_count", 0) or 0)
        tips = [
            i18n.tf("OneBot：{0}", i18n.tr("已启用") if s.onebot_enabled else i18n.tr("未启用"))
            + (i18n.tf("（{0}）", i18n.tr(detail)) if detail else ""),
        ]
        if s.onebot_enabled:
            tips.append(i18n.tf("收到事件：{0} 条", count) if count else i18n.tr("还没收到框架推来的消息"))
            tips.append(i18n.tr("点这里打开机器人设置，里面有要填到框架的上报地址"))
        tips.append(i18n.tf("QQ 官方：{0}", i18n.tr(self.api.qqbot.status_text())))
        self.bot_label.setToolTip("\n".join(tips))

    def set_liquid(self, enabled: bool, persist: bool = True) -> None:
        self.store.settings.liquid = bool(enabled)
        theme.set_liquid(enabled)
        self.apply_theme(self.store.settings.theme, persist=False)
        if persist:
            self.store.save_settings()
        self.statusBar().showMessage(
            i18n.tr("液态玻璃：已开启" if enabled else "液态玻璃：已关闭（省 CPU）"), 2000)
        if hasattr(self, "liquid_button") and self.liquid_button.isChecked() != bool(enabled):
            self.liquid_button.setChecked(bool(enabled))

    def apply_theme(self, key: str, persist: bool = True) -> None:
        app = QApplication.instance()
        if key not in theme.THEMES:
            key = theme.DEFAULT_THEME
        shot = None
        if self.isVisible() and key != getattr(theme.current(), "key", key):
            try:  # 换主题前拍一张，换完淡出，避免整页硬闪
                shot = self.grab()
            except RuntimeError:
                shot = None
        theme.set_liquid(self.store.settings.liquid)
        theme.apply_theme(app, key)
        self.setWindowIcon(theme.app_icon())
        if self.tray:
            self.tray.setIcon(theme.app_icon())

        for btn_key, btn in getattr(self, "theme_buttons", {}).items():
            btn.setChecked(btn_key == key)
        for act_key, act in getattr(self, "_theme_actions", {}).items():
            act.setChecked(act_key == key)
        self._sync_theme_button(key)
        if hasattr(self, "theme_label"):
            i18n.set_text(self.theme_label, i18n.tf("主题：{0}", i18n.tr(theme.current().label)))
            self.theme_label.setText(i18n.tf("主题：{0}", i18n.tr(theme.current().label)))
        self.version_label.setStyleSheet(f"padding-right:6px; color:{theme.current().muted};")
        self._set_api_state(*self._api_state)
        self._refresh_bot_label()

        self.backdrop.refresh()
        if shot is not None:
            anim.veil(self, shot, 200)
        self.sidebar.refresh_theme()
        self.empty.refresh_theme()
        for view in self._views.values():
            view.refresh_theme()

        if persist:
            self.store.settings.theme = key
            self.store.save_settings()
            self.statusBar().showMessage(
                i18n.tf("已切换到「{0}」", i18n.tr(theme.current().label)), 2000)

    def _about(self) -> None:
        from .dialogs import AboutDialog

        AboutDialog(APP_NAME, VERSION, str(DATA_DIR), self,
                    on_check_update=lambda: self.check_updates(manual=True),
                    on_open_settings=lambda: self.open_settings()).exec()

    # ------------------------------------------------------------------ 更新
    def check_updates(self, manual: bool = False) -> None:
        """后台问一次 GitHub。自动模式只在设置允许且没被跳过时跑。"""
        if not manual and (not self.store.settings.check_updates
                           or self.store.settings.skipped_version):
            return
        if getattr(self, "_update_busy", False):
            return
        self._update_busy = True
        if manual:
            self.statusBar().showMessage(i18n.tr("检查中…"), 4000)
        threading.Thread(target=self._update_worker, args=(manual,), daemon=True).start()

    def _update_worker(self, manual: bool) -> None:
        try:
            rel, err = updates.latest()
        except Exception as exc:  # noqa: BLE001 - 任何异常都只当检查失败
            rel, err = None, str(exc)
        self.bridge.update_ready.emit(rel, err or "", manual)

    def _on_update_result(self, rel, err: str, manual: bool) -> None:
        self._update_busy = False
        if err:
            if manual:
                QMessageBox.information(self, i18n.tr("更新检查失败"), err)
            return
        if rel is None:
            if manual:
                QMessageBox.information(self, i18n.tr("检查更新"),
                                        i18n.tr("仓库里还没有发布版本。"))
            return
        if updates.is_newer(rel.version, VERSION):
            self._update_release = rel
            self.nav_update.setText(i18n.tf("发现新版本 v{0}", rel.version))
            self.nav_update.setVisible(True)
            self.statusBar().showMessage(i18n.tf("有新版本 v{0}，点上方按钮查看", rel.version), 8000)
            if manual:
                self._show_update()
        else:
            # 仓库里没有更新的版本：把之前可能还挂着的提示收起来
            self._update_release = None
            self.nav_update.setVisible(False)
            if manual:
                QMessageBox.information(self, i18n.tr("检查更新"),
                                        i18n.tf("已经是最新版本（v{0}）。", VERSION))

    def _show_update(self) -> None:
        rel = getattr(self, "_update_release", None)
        if rel is None:
            self.check_updates(manual=True)
            return
        dlg = UpdateDialog(rel, VERSION, self.store, self, manual=True,
                           on_skip=lambda _rel: self.nav_update.setVisible(False))
        dlg.exec()
        if self.store.settings.skipped_version >= rel.version:
            self.nav_update.setVisible(False)

    def _restore_geometry(self) -> None:
        raw = self.store.settings.remember_geometry
        if raw:
            try:
                self.restoreGeometry(QByteArray.fromBase64(raw.encode("ascii")))
            except Exception:
                pass

    def _save_geometry(self) -> None:
        try:
            data = bytes(self.saveGeometry().toBase64()).decode("ascii")
            self.store.settings.remember_geometry = data
            self.store.save_settings()
        except Exception:
            pass

    def _restore_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self) -> None:
        if self._closing:
            return
        running = [s for s in self._snapshots.values() if s.get("status") in ("running", "starting")]
        if running:
            answer = QMessageBox.question(
                self, "退出",
                i18n.tf("还有 {0} 个服务端在运行。\n\n退出会先执行 stop 保存世界，确定退出吗？", len(running)),
            )
            if answer != QMessageBox.Yes:
                return
        self._closing = True
        self._save_geometry()
        self.timer.stop()
        self.plugin_timer.stop()
        self.api.stop()
        self.manager.shutdown_all(timeout=20)
        if self.tray:
            self.tray.hide()
        QApplication.instance().quit()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._closing:
            event.accept()
            return
        running = [s for s in self._snapshots.values() if s.get("status") in ("running", "starting")]
        if running and self.tray:
            box = QMessageBox(self)
            box.setWindowTitle(i18n.tr("关闭窗口"))
            box.setText(i18n.tr(i18n.tf("还有 {0} 个服务端在运行，要怎么做？", len(running))))
            minimize = box.addButton(i18n.tr("最小化到托盘"), QMessageBox.AcceptRole)
            quit_btn = box.addButton(i18n.tr("停止并退出"), QMessageBox.DestructiveRole)
            box.addButton(i18n.tr("取消"), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is minimize:
                self.hide()
                self.tray.showMessage(APP_NAME, "已最小化到托盘，服务端继续运行。",
                                      QSystemTrayIcon.Information, 2500)
                event.ignore()
                return
            if box.clickedButton() is quit_btn:
                self.quit_app()
                event.ignore()
                return
            event.ignore()
            return
        if running:
            answer = QMessageBox.question(
                self, "退出",
                i18n.tf("还有 {0} 个服务端在运行，退出会先执行 stop 保存世界。继续吗？", len(running)),
            )
            if answer != QMessageBox.Yes:
                event.ignore()
                return
        self._closing = True
        self._save_geometry()
        self.api.stop()
        self.manager.shutdown_all(timeout=15)
        event.accept()
        QApplication.instance().quit()