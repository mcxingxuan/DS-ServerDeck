"""对话框：添加/编辑实例、应用设置、插件面板手动映射。"""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QSpinBox, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from ..core import botlog, discovery, library, updates
from ..core.models import Instance
from .. import i18n
from ..core.store import Store
from .theme import mono_font
from .open_path import open_path


def _scrollable(widget: QWidget) -> QScrollArea:
    """给设置页套一层滚动容器，小屏 / 高缩放下不会把保存按钮顶出窗口。"""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(widget)
    return area


class InstanceDialog(i18n.I18nDialog, QDialog):
    """实例设置：只需选目录，启动脚本自动识别；Java 路径不用填，走 PATH 或脚本里的写法。"""

    def __init__(self, store: Store, instance: Instance | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self.instance = instance
        self._path_touched = bool(instance)
        self.setWindowTitle(i18n.tr("编辑服务端实例" if instance else "新建服务端实例"))
        self.resize(620, 340)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight)

        self.name_edit = QLineEdit(instance.name if instance else "")
        self.name_edit.setPlaceholderText("例如：生存服 / 创造测试服")
        form.addRow("名称", self.name_edit)

        path_row = QHBoxLayout()
        self.path_edit = QLineEdit(instance.path if instance else "")
        self.path_edit.setPlaceholderText(
            f"{library.root()}{os.sep}" + i18n.tr("名称（留空自动创建）"))
        browse = QPushButton("选择…")
        browse.clicked.connect(self._browse_dir)
        path_row.addWidget(self.path_edit, 1)
        path_row.addWidget(browse)
        form.addRow("服务端目录", path_row)

        script_row = QHBoxLayout()
        self.script_edit = QLineEdit(instance.script if instance else "")
        self.script_edit.setPlaceholderText("自动识别 start.bat / start.sh")
        detect = QPushButton("自动检测")
        detect.clicked.connect(self._detect_script)
        script_row.addWidget(self.script_edit, 1)
        script_row.addWidget(detect)
        form.addRow("启动脚本", script_row)

        self.auto_start_check = QCheckBox("打开软件时自动启动这个实例")
        self.auto_start_check.setChecked(bool(instance.auto_start) if instance else False)
        form.addRow("", self.auto_start_check)

        layout.addLayout(form)

        self.inspect_label = QLabel("选择目录后会自动识别启动脚本、EULA 与插件数量")
        self.inspect_label.setObjectName("Muted")
        self.inspect_label.setWordWrap(True)
        layout.addWidget(self.inspect_label)

        hint = QLabel(
            "服务端直接用目录里的启动脚本运行，脚本里的 -Xmx、JVM 参数、jar 名称都照原样生效；"
            "选已有的目录就原地使用，不复制、不搬移，world 与插件都在原处。"
            "输出会实时显示在软件控制台里，RCON 端口与密码自动从 server.properties 读取。"
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        layout.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Save).setProperty("kind", "primary")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.name_edit.textChanged.connect(self._sync_path_from_name)
        self.path_edit.textChanged.connect(self._inspect)
        self.path_edit.textEdited.connect(lambda _t: setattr(self, "_path_touched", True))

        if not instance:
            self._sync_path_from_name()

    # ------------------------------------------------------------------ 交互
    def _sync_path_from_name(self) -> None:
        """名称一填，目录跟着变成 Data/servers/<名称>；手动改过目录就不再抢。"""
        if self._path_touched:
            return
        name = self.name_edit.text().strip()
        base = library.root()
        self.path_edit.blockSignals(True)
        self.path_edit.setText(str(base / library.sanitize(name)) if name else "")
        self.path_edit.blockSignals(False)
        self._inspect()

    def _browse_dir(self) -> None:
        """选目录：一次就要落地。

        以前点一次会被「名称 → 目录」的联动改回去（选完目录时名称还是空的，
        textChanged 把路径重置成 Data/servers/<名称>），所以得点第二次。
        现在先标记目录已被手工指定，再改名称，联动就不再抢。
        """
        start = self.path_edit.text().strip()
        if not Path(start).is_dir():
            start = str(Path.home())
        path = QFileDialog.getExistingDirectory(self, "选择服务端目录", start)
        if not path:
            return
        path = str(Path(path))          # 统一成系统分隔符，Windows 上不再出现混合斜杠
        self._path_touched = True       # 目录由用户指定，名称联动不再覆盖
        self.path_edit.blockSignals(True)
        self.path_edit.setText(path)
        self.path_edit.blockSignals(False)
        if not self.name_edit.text().strip():
            self.name_edit.blockSignals(True)
            self.name_edit.setText(Path(path).name)
            self.name_edit.blockSignals(False)
        self._inspect()                 # 立刻刷新“启动脚本 / 插件 / EULA / 端口”
        self._detect_script(silent=True)

    def _detect_script(self, silent: bool = False) -> None:
        path = self.path_edit.text().strip()
        if not path:
            return
        name = discovery.detect_start_script(path)
        if name:
            self.script_edit.setText(name)
            if not silent:
                self.inspect_label.setText(i18n.tf("已识别启动脚本：{0}", name))
        elif not silent:
            QMessageBox.information(
                self, "没有找到启动脚本",
                "目录里没有 start.bat / start.sh。\n保存后会退回 java -jar 启动，需要系统 PATH 里有 java。",
            )

    def _inspect(self) -> None:
        path = self.path_edit.text().strip()
        if not path:
            self.inspect_label.setText("留空也行，保存时会在 Data/servers 下按名称建好目录")
            return
        if not Path(path).is_dir():
            if library.is_inside(path) and Path(path).parent.exists():
                self.inspect_label.setText("新建目录：保存时会创建，之后可以在「下载中心」把内核下到这里")
            else:
                self.inspect_label.setText("目录不存在")
            return
        info = discovery.inspect_folder(path)
        eula = "EULA 已同意" if info["eula"] else "EULA 未同意"
        script = discovery.detect_start_script(path)
        launch = (i18n.tf("启动脚本 {0}", script) if script
                  else i18n.tr("未找到脚本，将用 java -jar"))
        self.inspect_label.setText(i18n.tf(
            "{0} · {1} 个插件 · {2} · 服务器端口 {3}",
            launch, info["plugin_jars"], i18n.tr(eula), info["server_port"]))

    def _save(self) -> None:
        name = self.name_edit.text().strip()
        raw = self.path_edit.text().strip()
        path = raw
        if not name and raw:
            name = Path(raw).name
        if not name:
            QMessageBox.warning(self, "缺少名称", "先填一个服务端名称，软件会在 Data/servers 下建同名文件夹。")
            return
        if not path:
            # 没指定目录：在库里自动建一个
            if self.instance:
                path = self.instance.path
                Path(path).mkdir(parents=True, exist_ok=True)
            else:
                path = str(library.create_folder(name))
                self.path_edit.setText(path)
        elif not Path(path).is_dir():
            parent = Path(path).parent
            if parent.exists() and (parent == library.root() or library.is_inside(path)):
                Path(path).mkdir(parents=True, exist_ok=True)
            else:
                QMessageBox.warning(self, "目录无效", "这个目录不存在，请重新选择。")
                return

        script = self.script_edit.text().strip() or (discovery.detect_start_script(path) or "")
        if script and not (Path(path) / script).is_file():
            QMessageBox.warning(self, "找不到脚本", i18n.tf("目录里没有 {0}。", script))
            return
        jar = discovery.detect_jar(path) or "server.jar"
        empty = not any(Path(path).iterdir())
        if not script and not (Path(path) / jar).is_file() and not empty:
            QMessageBox.warning(
                self, "没有可用的启动方式",
                "目录里既没有启动脚本，也没有可用的 jar。\n请放入 start.bat / start.sh，或确认 jar 文件名。",
            )
            return

        # RCON 不在这里配：直接从 server.properties 读，读不到就用默认值
        props = discovery.read_server_properties(path)
        values = dict(
            name=name, path=path, jar=jar, script=script, launch_mode="auto",
            rcon_port=int(props.get("rcon.port") or 25575),
            rcon_password=props.get("rcon.password", ""),
            auto_start=self.auto_start_check.isChecked(),
        )
        if self.instance:
            inst = self.instance
            for key, value in values.items():
                setattr(inst, key, value)
            self.store.update(inst)
        else:
            inst = Instance(**values)
            self.store.add(inst)
        self.instance = inst
        self.accept()


class ThemeCard(QFrame):
    """主题预览卡：色板缩略 + 名称 + 说明，点击即选中。"""

    picked = Signal(str)

    def __init__(self, key: str, spec, current: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = key
        self.setObjectName("ThemeCard")
        self.setProperty("selected", "true" if current else "false")
        self.setCursor(Qt.PointingHandCursor)

        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(6)
        name = QLabel(spec.label)
        name.setObjectName("CardTitle")
        head.addWidget(name)
        head.addStretch(1)
        self.mark = QLabel("✓ 使用中" if current else "")
        self.mark.setObjectName("Muted")
        head.addWidget(self.mark)
        box.addLayout(head)

        swatch = QHBoxLayout()
        swatch.setSpacing(4)
        for color in spec.swatches:
            chip = QLabel()
            chip.setFixedSize(30, 16)
            chip.setStyleSheet(f"background:{color}; border-radius:4px;")
            swatch.addWidget(chip)
        swatch.addStretch(1)
        box.addLayout(swatch)

        desc = QLabel(spec.hint)
        desc.setObjectName("Muted")
        desc.setWordWrap(True)
        box.addWidget(desc)
        box.addStretch(1)

    def set_current(self, current: bool) -> None:
        self.setProperty("selected", "true" if current else "false")
        self.mark.setText("✓ 使用中" if current else "")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.picked.emit(self.key)
        super().mousePressEvent(event)


class SettingsDialog(i18n.I18nDialog, QDialog):
    def __init__(self, store: Store, api_url: str = "", parent: QWidget | None = None,
                 apply_theme=None, qqbot=None, tab: str = "") -> None:
        super().__init__(parent)
        self.store = store
        self.settings = store.settings
        self._apply_theme = apply_theme
        self.qqbot = qqbot
        # 这个弹窗只管机器人：外观（主题 / 液态 / 更新检查）已经在动作条与「说明」里，不再占页签
        self.only_bot = True
        self.setWindowTitle(i18n.tr("机器人设置"))
        self.resize(880, 660)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.resize(
                min(940, int(avail.width() * 0.9)),
                min(740, int(avail.height() * 0.86)),
            )
        self.setMinimumSize(640, 480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.addTab(_scrollable(self._build_bot()), "机器人")
        self.tabs.tabBar().setVisible(False)          # 只有一页，不摆页签
        layout.addWidget(self.tabs, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Save).setProperty("kind", "primary")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self._cancel)
        layout.addWidget(buttons)

    def closeEvent(self, event) -> None:  # noqa: N802
        timer = getattr(self, "_botlog_timer", None)
        if timer is not None:
            timer.stop()
        super().closeEvent(event)

    def _cancel(self) -> None:
        self.reject()

    def _copy(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.bot_test_label.setText(i18n.tr("已复制，粘到框架的「上报地址」里"))

    def _report_urls(self) -> tuple[str, str]:
        """本程序这一侧的上报入口（填在 QQ 框架里），端口跟着「远程控制」走。"""
        s = self.store.settings
        host = s.api_host if s.api_host not in ("", "0.0.0.0", "::") else "127.0.0.1"
        base = f"http://{host}:{int(s.api_port)}"
        ws_base = "ws" + base[len("http"):]
        token = (s.onebot_token or "").strip()
        tail = f"?access_token={token}" if token else ""
        return f"{base}/onebot/event{tail}", f"{ws_base}/onebot/ws{tail}"

    # ------------------------------------------------------------------ 页面
    def _build_bot(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(12)

        # ---------------- 共用权限 ----------------
        perm = QGroupBox("指令权限（OneBot 与 QQ 官方机器人共用）")
        pform = QFormLayout(perm)
        pform.setContentsMargins(12, 16, 12, 12)
        pform.setSpacing(8)
        self.bot_role_combo = QComboBox()
        self.bot_role_combo.addItem("所有成员（任何人都能控制）", "member")
        self.bot_role_combo.addItem("仅群管理员", "admin")
        self.bot_role_combo.addItem("仅群主", "owner")
        cur_role = "member" if self.settings.bot_allow_all else (self.settings.bot_min_role or "member")
        self.bot_role_combo.setCurrentIndex(max(0, self.bot_role_combo.findData(cur_role)))
        pform.addRow("允许控制", self.bot_role_combo)
        ptip = QLabel(
            "按群身份判定，OneBot 读 sender.role，QQ 官方读事件里的 member_role。\n"
            "私聊没有群身份：选“仅群管理员/仅群主”后私聊不可用，请让成员在群里 @机器人。"
        )
        ptip.setObjectName("Muted")
        ptip.setWordWrap(True)
        pform.addRow("", ptip)
        outer.addWidget(perm)

        # ---------------- OneBot ----------------
        onebot = QGroupBox("OneBot v11（QQ 协议端 / SnowLuma、Lagrange、LLOneBot 等）")
        form = QFormLayout(onebot)
        form.setContentsMargins(12, 16, 12, 12)
        form.setSpacing(10)

        self.bot_enabled_check = QCheckBox("启用 OneBot v11 机器人")
        self.bot_enabled_check.setChecked(self.settings.onebot_enabled)
        form.addRow("", self.bot_enabled_check)

        self.bot_api_edit = QLineEdit(self.settings.onebot_api)
        self.bot_api_edit.setPlaceholderText("HTTP API 或 ws:// 正向 WS，例如 http://127.0.0.1:3001")
        form.addRow("API / WS 地址", self.bot_api_edit)

        self.bot_token_edit = QLineEdit(self.settings.onebot_token)
        self.bot_token_edit.setPlaceholderText("access_token（可留空）")
        form.addRow("Token", self.bot_token_edit)

        self.bot_secret_edit = QLineEdit(self.settings.onebot_secret)
        self.bot_secret_edit.setPlaceholderText("上报签名密钥（可留空）")
        form.addRow("Secret", self.bot_secret_edit)

        self.bot_mention_check = QCheckBox("艾特唤醒：群里只有 @ 机器人才执行指令")
        self.bot_mention_check.setChecked(bool(getattr(self.settings, "bot_mention_only", True)))
        form.addRow("", self.bot_mention_check)
        mention_tip = QLabel("私聊不受影响，@ 一次就直接当指令；关掉这个开关，群里任何消息都会被当成指令（容易被刷）。")
        mention_tip.setObjectName("Muted")
        mention_tip.setWordWrap(True)
        form.addRow("", mention_tip)

        test_row = QHBoxLayout()
        self.bot_test_label = QLabel("点右侧验证端口与 Token 是否真的能连上")
        self.bot_test_label.setObjectName("Muted")
        bot_test_btn = QPushButton("测试连接")
        bot_test_btn.clicked.connect(self._test_onebot)
        test_row.addWidget(self.bot_test_label, 1)
        test_row.addWidget(bot_test_btn)
        form.addRow("连接", test_row)

        report = QLabel("下面两个地址填到 QQ 框架（SnowLuma「节点配置 → 上报地址」）里，方向别搞反：这里是它连你。"
                        "接收靠「远程控制」里的控制服务，那个开关要是在，端口别被占用。")
        report.setObjectName("Muted")
        report.setWordWrap(True)
        form.addRow("上报地址", report)

        http_url, ws_url = self._report_urls()
        for label, value, hint in (
            ("反向 WS（推荐）", ws_url, "填这个就是真连接，断线状态栏立刻能看出来"),
            ("HTTP 上报", http_url, "只推消息过来，不保持连接"),
        ):
            row = QHBoxLayout()
            edit = QLineEdit(value)
            edit.setReadOnly(True)
            edit.setCursorPosition(0)
            copy_btn = QPushButton("复制")
            copy_btn.setFixedWidth(64)
            copy_btn.clicked.connect(lambda _=False, v=value: self._copy(v))
            row.addWidget(edit, 1)
            row.addWidget(copy_btn)
            form.addRow(label, row)
            tip = QLabel(hint)
            tip.setObjectName("Muted")
            form.addRow("", tip)

        outer.addWidget(onebot)

        # ---------------- QQ 官方 ----------------
        official = QGroupBox("QQ 官方机器人（QQ 开放平台 · WebSocket 长连接）")
        qform = QFormLayout(official)
        qform.setContentsMargins(12, 16, 12, 12)
        qform.setSpacing(10)

        self.qqbot_enabled_check = QCheckBox("启用 QQ 官方机器人")
        self.qqbot_enabled_check.setChecked(self.settings.qqbot_enabled)
        qform.addRow("", self.qqbot_enabled_check)

        self.qqbot_app_id_edit = QLineEdit(self.settings.qqbot_app_id)
        self.qqbot_app_id_edit.setPlaceholderText("开放平台里的 AppID")
        qform.addRow("AppID", self.qqbot_app_id_edit)

        self.qqbot_secret_edit = QLineEdit(self.settings.qqbot_app_secret)
        self.qqbot_secret_edit.setEchoMode(QLineEdit.Password)
        self.qqbot_secret_edit.setPlaceholderText("AppSecret，只保存在本地 settings.json")
        qform.addRow("AppSecret", self.qqbot_secret_edit)

        self.qqbot_sandbox_check = QCheckBox("使用沙箱环境（调试用，api.sandbox.sgroup.qq.com）")
        self.qqbot_sandbox_check.setChecked(self.settings.qqbot_sandbox)
        qform.addRow("", self.qqbot_sandbox_check)

        status_row = QHBoxLayout()
        self.qqbot_status_label = QLabel(self.qqbot.status_text() if self.qqbot else "未连接")
        self.qqbot_status_label.setObjectName("Muted")
        test_btn = QPushButton("测试 QQ 连接")
        test_btn.clicked.connect(self._test_qq)
        status_row.addWidget(QLabel("当前状态"))
        status_row.addWidget(self.qqbot_status_label, 1)
        status_row.addWidget(test_btn)
        qform.addRow("", status_row)

        qtip = QLabel(
            "不需要公网 IP、也不用装第三方框架：程序自己连官方 WebSocket 网关收消息，"
            "收到后用 msg_id 被动回复。群聊里 @机器人 再发指令即可。\n"
            "指令与 OneBot 相同：状态 / 启动 生存服 / 命令 生存服 say hi …"
        )
        qtip.setObjectName("Muted")
        qtip.setWordWrap(True)
        qform.addRow("", qtip)
        outer.addWidget(official)

        tip = QLabel(
            "OneBot 的上报地址填 http://本机IP:API端口/onebot/event；"
            "QQ 官方机器人只需 AppID / AppSecret，保存后自动重连。"
        )
        tip.setObjectName("Muted")
        tip.setWordWrap(True)
        outer.addWidget(tip)

        # ---------------- 其他（原来「外观」页签里剩下的两个开关） ----------------
        misc = QGroupBox("其他")
        mbox = QVBoxLayout(misc)
        mbox.setContentsMargins(12, 16, 12, 12)
        mbox.setSpacing(8)
        self.check_updates_check = QCheckBox("启动时检查更新（只查版本号，不自动下载）")
        self.check_updates_check.setChecked(self.settings.check_updates)
        mbox.addWidget(self.check_updates_check)
        self.liquid_check = QCheckBox("液态玻璃效果（动作条右上角的「液态」按钮也能随时开关）")
        self.liquid_check.setChecked(self.settings.liquid)
        mbox.addWidget(self.liquid_check)
        mnote = QLabel("主题在动作条右端的「主题 · 当前主题名」里切换，不占这个窗口。")
        mnote.setObjectName("Muted")
        mnote.setWordWrap(True)
        mbox.addWidget(mnote)
        outer.addWidget(misc)

        # ---------------- 连接日志 ----------------
        log_box = QGroupBox("BOT 连接日志（握手、出错原因、收到的指令都在这里）")
        lbox = QVBoxLayout(log_box)
        lbox.setContentsMargins(12, 16, 12, 12)
        lbox.setSpacing(8)

        self.bot_log_view = QPlainTextEdit()
        self.bot_log_view.setReadOnly(True)
        self.bot_log_view.setFont(mono_font(9))
        self.bot_log_view.setMinimumHeight(150)
        self.bot_log_view.setPlaceholderText("还没有记录。启用 BOT 后，连接过程会实时出现在这里。")
        self.bot_log_view.setPlainText(botlog.text())
        lbox.addWidget(self.bot_log_view)

        lrow = QHBoxLayout()
        copy_log = QPushButton("复制全部")
        copy_log.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.bot_log_view.toPlainText()))
        clear_log = QPushButton("清空")
        clear_log.clicked.connect(self._clear_bot_log)
        open_log = QPushButton("打开 app.log")
        open_log.clicked.connect(self._open_app_log)
        lrow.addWidget(copy_log)
        lrow.addWidget(clear_log)
        lrow.addWidget(open_log)
        lrow.addStretch(1)
        lbox.addLayout(lrow)
        outer.addWidget(log_box)

        # 定时刷新（只在窗口开着的时候跑）
        self._botlog_timer = QTimer(self)
        self._botlog_timer.setInterval(800)
        self._botlog_timer.timeout.connect(self._refresh_bot_log)
        self._botlog_timer.start()

        outer.addStretch(1)
        return page

    def _refresh_bot_log(self) -> None:
        if not hasattr(self, "bot_log_view"):
            return
        bar = self.bot_log_view.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 4
        text = botlog.text()
        if text != self.bot_log_view.toPlainText():
            self.bot_log_view.setPlainText(text)
            if at_bottom:
                bar.setValue(bar.maximum())

    def _clear_bot_log(self) -> None:
        botlog.clear()
        self.bot_log_view.clear()

    def _open_app_log(self) -> None:
        from ..config import LOG_FILE

        if LOG_FILE.exists():
            open_path(LOG_FILE)
        else:
            QMessageBox.information(self, "没有日志文件", i18n.tf("{0} 还不存在。", LOG_FILE))

    def _test_qq(self) -> None:
        """用当前填写的 AppID/Secret 走一遍取 token + 取网关，确认账号与网络可用。"""
        import requests

        app_id = self.qqbot_app_id_edit.text().strip()
        secret = self.qqbot_secret_edit.text().strip()
        if not app_id or not secret:
            QMessageBox.warning(self, "缺少参数", "先填 AppID 和 AppSecret。")
            return
        base = "https://sandbox.api.sgroup.qq.com" if self.qqbot_sandbox_check.isChecked() else "https://api.sgroup.qq.com"
        try:
            r = requests.post("https://bots.qq.com/app/getAppAccessToken",
                              json={"appId": app_id, "clientSecret": secret}, timeout=12)
            data = r.json()
            token = data.get("access_token")
            if not token:
                QMessageBox.warning(self, "取 token 失败", f"HTTP {r.status_code}\n{str(data)[:300]}")
                return
            g = requests.get(f"{base}/gateway", headers={"Authorization": f"QQBot {token}"}, timeout=12)
            gdata = g.json()
            url = gdata.get("url")
            if not url:
                QMessageBox.warning(self, "取网关失败", f"HTTP {g.status_code}\n{str(gdata)[:300]}")
                return
            QMessageBox.information(
                self, "连接正常",
                i18n.tf("token 获取成功（{0} 秒有效）\n网关：{1}\n\n"
                        "点“保存”后程序会自动连上；群聊里需要 @机器人 再发指令。",
                        data.get("expires_in", "?"), url),
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "测试失败", f"{type(exc).__name__}: {exc}")

    def _test_onebot(self) -> None:
        """测试 OneBot 连接：把常见的协议/端口不匹配翻译成人话，而不是甩一串英文异常。"""
        from ..remote import probe

        raw = self.bot_api_edit.text().strip()
        if not raw:
            QMessageBox.warning(self, i18n.tr("请先填写地址"),
                                i18n.tr("例如 http://127.0.0.1:3001 或 ws://127.0.0.1:3001"))
            return
        token = self.bot_token_edit.text().strip()
        host, port, scheme = probe.split_host_port(raw)
        ok, err = probe.tcp_ok(host, port)
        if not ok:
            botlog.add("OneBot", i18n.tf("测试连接失败 {0}：{1}", raw, err))
            QMessageBox.warning(
                self, i18n.tr("连不上"),
                i18n.tf("{0}:{1} 端口打不开。\n{2}\n\n先确认框架已启动；SnowLuma 默认 3001，NapCat / LLOneBot 常见 3000、3001 或 6099。", host, port, err))
            return

        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if scheme.startswith("ws"):
                ws = probe.probe_ws(raw, token)
                if ws.get("ok"):
                    botlog.add("OneBot", i18n.tf("端口可用 {0}（WebSocket 握手成功）", host))
                    QMessageBox.information(
                        self, i18n.tr("端口可用"),
                        i18n.tf("WebSocket 握手成功：{0}\n\n保存后程序会主动连这个地址；框架要 Token 的话确认已填。", ws.get("url", raw)))
                    return
                botlog.add("OneBot", i18n.tf("测试失败：{0}", ws.get("detail", "")))
                QMessageBox.warning(
                    self, i18n.tr("WebSocket 握手失败"),
                    i18n.tf("端口是通的，但 WebSocket 握手没成功：\n{0}\n\n可能是路径不对（有的框架是 /onebot/v11/ws），或者 Token / Secret 没填对。", ws.get("detail", "")))
                return

            http = probe.probe_http(raw, token)
            if http.get("ok"):
                name = http.get("nickname") or i18n.tr("未知昵称")
                uid = http.get("user_id") or "?"
                botlog.add("OneBot", i18n.tf("测试成功：{0}（{1}）", name, uid))
                http_url, ws_url = self._report_urls()
                # 「问得到」不等于「收得到」：消息是框架推过来的。
                # 这个端口如果同时开了正向 WS，最省事就是让程序主动连过去。
                ws_try = probe.probe_ws(raw, token)
                if ws_try.get("ok"):
                    suggest = ws_try.get("url", raw)
                    answer = QMessageBox.question(
                        self, i18n.tr("这个框架也能主动连"),
                        i18n.tf("已连上 {0}（{1}），而且 {2} 是正向 WebSocket。\n\n要把地址改成 {3} 吗？"
                                "改完保存，程序会主动连过去，状态栏显示「已连接」，不用再在框架里填上报地址。",
                                name, uid, raw, suggest))
                    if answer == QMessageBox.Yes:
                        self.bot_api_edit.setText(suggest)
                        botlog.add("OneBot", i18n.tf("已把地址改成 {0}", suggest))
                    return
                QMessageBox.information(
                    self, i18n.tr("接口通了，还差一步"),
                    i18n.tf("已经能问到机器人 {0}（{1}），HTTP 接口是通的。\n\n"
                            "但这只是「本程序能问它」；消息得它推过来才算真的连上，所以状态栏这会儿还显示没连上。\n\n"
                            "最省事：把下面这个填到 SnowLuma 的「上报地址」，它连本程序，断了状态栏能看出来：\n{2}\n\n"
                            "退一步也可以填 HTTP 上报：\n{3}\n\n"
                            "填完在群里 @ 它发「状态」试一下。", name, uid, ws_url, http_url))
                return

            if http.get("kind") == "auth":
                botlog.add("OneBot", i18n.tf("测试返回异常 HTTP {0}：{1}",
                                            http.get("status_code", "?"), http.get("detail", "")))
                QMessageBox.warning(
                    self, i18n.tr("Token 不对"),
                    i18n.tf("框架拒绝了这个请求（HTTP {0}）。\n把框架里配置的 Access Token 原样填到「Token」再试。", http.get("status_code", "?")))
                return

            ws = probe.probe_ws(raw, token)
            if ws.get("ok"):
                suggest = ws.get("url", raw)
                answer = QMessageBox.question(
                    self, i18n.tr("这个端口是 WebSocket"),
                    i18n.tf("{0} 上没有 OneBot 的 HTTP API，但 WebSocket 握手是通的。\n\n要把地址改成 {1} 吗？", raw, suggest))
                if answer == QMessageBox.Yes:
                    self.bot_api_edit.setText(suggest)
                    botlog.add("OneBot", i18n.tf("已把地址改成 {0}", suggest))
                return

            kind = http.get("kind", "empty")
            snippet = http.get("snippet") or http.get("detail") or ""
            if kind == "html":
                why = i18n.tr("这个端口返回的是网页，多半是框架的 Web 控制台，不是 OneBot 的接口。")
            elif kind == "empty":
                why = i18n.tr("这个端口有回应，但内容是空的。")
            else:
                why = i18n.tr("这个端口有回应，但返回的不是 OneBot 的 JSON。")
            botlog.add("OneBot", i18n.tf("测试失败：{0}", why))
            QMessageBox.warning(
                self, i18n.tr("连不上的原因"),
                i18n.tf("{0}\n\nHTTP {1} · {2} {3}\n{4}\n\n怎么办：\n1) 在框架里打开「OneBot v11 HTTP 服务」，端口要和这里一致；\n2) 只开了正向 WebSocket 的话，把地址改成 ws://{5}:{6}；\n3) SnowLuma 的上报地址是 http://127.0.0.1:8720/onebot/event，别和 API 地址弄混。",
                        why, http.get("status_code", "?"), http.get("method", "GET"),
                        http.get("url", raw), snippet[:160], host, port))
        finally:
            QGuiApplication.restoreOverrideCursor()

    # ------------------------------------------------------------------ 保存
    def _save(self) -> None:
        s = self.settings
        s.theme = self.store.settings.theme
        s.onebot_enabled = self.bot_enabled_check.isChecked()
        s.onebot_api = self.bot_api_edit.text().strip()
        s.onebot_token = self.bot_token_edit.text().strip()
        s.onebot_secret = self.bot_secret_edit.text().strip()
        s.bot_mention_only = self.bot_mention_check.isChecked()
        s.bot_min_role = self.bot_role_combo.currentData() or "member"
        s.bot_allow_all = s.bot_min_role == "member"

        s.qqbot_enabled = self.qqbot_enabled_check.isChecked()
        s.qqbot_app_id = self.qqbot_app_id_edit.text().strip()
        s.qqbot_app_secret = self.qqbot_secret_edit.text().strip()
        s.qqbot_sandbox = self.qqbot_sandbox_check.isChecked()
        s.qqbot_min_role = s.bot_min_role
        if hasattr(self, "check_updates_check"):
            s.check_updates = self.check_updates_check.isChecked()
        liquid_changed = False
        if hasattr(self, "liquid_check"):
            liquid_changed = s.liquid != self.liquid_check.isChecked()
            s.liquid = self.liquid_check.isChecked()
        self.store.save_settings()
        if liquid_changed and self._apply_theme:
            self._apply_theme(s.theme, persist=False)
        self.accept()


class PanelMappingDialog(i18n.I18nDialog, QDialog):
    """给任意插件手动指定网页面板。"""

    def __init__(self, plugin_name: str, current: dict | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(i18n.tf("手动映射面板 · {0}", plugin_name))
        self.resize(480, 300)
        current = current or {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        form = QFormLayout()
        form.setSpacing(10)

        self.kind_combo = QComboBox()
        self.kind_combo.addItem("本机网页（插件自带 Web 服务）", "local")
        self.kind_combo.addItem("外部站点（远程地址）", "external")
        if current.get("kind") == "external":
            self.kind_combo.setCurrentIndex(1)
        form.addRow("类型", self.kind_combo)

        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(int(current.get("port") or 8080))
        form.addRow("端口", self.port_spin)

        self.path_edit = QLineEdit(current.get("path") or "/")
        form.addRow("路径", self.path_edit)

        self.url_edit = QLineEdit(current.get("url") or "")
        self.url_edit.setPlaceholderText("外部站点填完整地址；本机留空自动生成 http://127.0.0.1:端口/路径")
        form.addRow("地址", self.url_edit)

        layout.addLayout(form)

        tip = QLabel("保存后会写入 settings.json，重新扫描插件时优先使用这个映射。清空端口和地址可取消映射。")
        tip.setObjectName("Muted")
        tip.setWordWrap(True)
        layout.addWidget(tip)
        layout.addStretch(1)

        row = QHBoxLayout()
        clear = QPushButton("清除映射")
        clear.setProperty("kind", "danger")
        clear.clicked.connect(self._clear)
        row.addWidget(clear)
        row.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Save).setProperty("kind", "primary")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        row.addWidget(buttons)
        layout.addLayout(row)

        self.result_data: dict | None = None

    def _clear(self) -> None:
        self.result_data = None
        self.done(2)

    def panel_data(self) -> dict | None:
        kind = self.kind_combo.currentData()
        url = self.url_edit.text().strip()
        if kind == "external" and not url:
            return None
        return {
            "kind": kind,
            "port": 0 if kind == "external" else self.port_spin.value(),
            "path": self.path_edit.text().strip() or "/",
            "url": url,
        }


class UpdateDialog(i18n.I18nDialog, QDialog):
    """发现新版本时的提示：版本号、更新说明、跳转下载页。不做自动替换。"""

    def __init__(self, release: updates.Release, current: str, store: Store | None = None,
                 parent: QWidget | None = None, manual: bool = False, on_skip=None) -> None:
        super().__init__(parent)
        self.release = release
        self.store = store
        self.manual = manual
        self._on_skip = on_skip
        self.setWindowTitle(i18n.tr("发现新版本"))
        self.setModal(True)
        self.setMinimumWidth(620)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)

        title = QLabel(i18n.tf("发现新版本 v{0}", release.version))
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        meta = QLabel(i18n.tf("当前版本 v{0}　·　最新版本 v{1}{2}",
                              current, release.version,
                              f"　·　{release.published}" if release.published else ""))
        meta.setObjectName("HintLabel")
        layout.addWidget(meta)

        if release.notes:
            notes = QTextBrowser()
            # 更新说明是外部内容：只放行 http/https，其余链接不交给系统去开
            notes.setOpenLinks(False)
            notes.setOpenExternalLinks(False)
            notes.anchorClicked.connect(self._open_link)
            notes.setMinimumHeight(230)
            try:
                notes.setMarkdown(release.notes)
            except Exception:  # noqa: BLE001 - 说明里有奇怪标记时退回纯文本
                notes.setPlainText(release.notes)
            layout.addWidget(notes)
        else:
            hint = QLabel(i18n.tr("这个版本没有附更新说明，点「打开下载页」查看完整内容。"))
            hint.setWordWrap(True)
            layout.addWidget(hint)

        if release.assets:
            names = "　·　".join(release.assets[:4])
            assets = QLabel(i18n.tf("安装包：{0}", names))
            assets.setObjectName("HintLabel")
            assets.setWordWrap(True)
            layout.addWidget(assets)

        self.check_auto = QCheckBox(i18n.tr("启动时检查更新"))
        self.check_auto.setChecked(True if store is None else bool(store.settings.check_updates))
        layout.addWidget(self.check_auto)

        row = QHBoxLayout()
        skip = QPushButton(i18n.tr("此版本不再提醒"))
        skip.clicked.connect(self._skip)
        row.addWidget(skip)
        row.addStretch(1)
        later = QPushButton(i18n.tr("稍后再说"))
        later.clicked.connect(self.reject)
        row.addWidget(later)
        go = QPushButton(i18n.tr("打开下载页"))
        go.setProperty("kind", "primary")
        go.clicked.connect(self._open)
        row.addWidget(go)
        layout.addLayout(row)

    @staticmethod
    def _open_link(url: QUrl) -> None:
        if url.scheme().lower() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)

    def _persist(self) -> None:
        if self.store is None:
            return
        self.store.settings.check_updates = self.check_auto.isChecked()
        self.store.save_settings()

    def _open(self) -> None:
        self._persist()
        QDesktopServices.openUrl(QUrl(self.release.url or updates.RELEASES_URL))
        self.accept()

    def _skip(self) -> None:
        if self.store is not None:
            self.store.settings.skipped_version = self.release.version
        self._persist()
        if callable(self._on_skip):
            try:
                self._on_skip(self.release)
            except Exception:  # noqa: BLE001 - 回调失败不影响关闭弹窗
                pass
        self.reject()

    def accept(self) -> None:  # noqa: D401 - 记住勾选状态再关闭
        self._persist()
        super().accept()

    def reject(self) -> None:  # noqa: D401
        self._persist()
        super().reject()


class AboutDialog(i18n.I18nDialog, QDialog):
    """关于：版本、数据目录，官网 / 用户协议 / Minecraft EULA 全部做成可点超链接。"""

    SITE = "https://dazzlingshadow.rth1.xyz/"
    LICENSE = "https://www.gnu.org/licenses/gpl-3.0.txt"
    RULES = "https://dazzlingshadow.rth1.xyz/#rules"
    EULA = "https://aka.ms/MinecraftEULA"
    REPO = updates.PAGE_URL

    def __init__(self, app_name: str, version: str, data_dir: str,
                 parent: QWidget | None = None, on_check_update=None,
                 on_open_settings=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(i18n.tr("关于"))
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)

        title = QLabel(f"<b>{app_name}</b> v{version}")
        title.setObjectName("SectionTitle")
        title.setTextFormat(Qt.RichText)
        layout.addWidget(title)

        body = QLabel(i18n.tf(
            "原生桌面 Minecraft 服务端管理器：多实例、控制台、插件网页面板内嵌，"
            "并支持手机 / QQ 机器人远程控制。<br><br>"
            '官网：<a href="{0}">Dazzling Shadow 官网</a><br>'
            '用户协议：<a href="{1}">用户协议全文</a><br>'
            'Minecraft EULA：<a href="{2}">Minecraft EULA 全文</a><br>'
            '源码与版本发布：<a href="{3}">GitHub 上的 DS-ServerDeck 仓库</a><br>'
            '开源许可：<a href="{5}">GPL-3.0 全文</a><br><br>'
            "数据目录：{4}",
            self.SITE, self.RULES, self.EULA, self.REPO, data_dir, self.LICENSE))
        body.setTextFormat(Qt.RichText)
        body.setWordWrap(True)
        body.setOpenExternalLinks(True)
        body.setTextInteractionFlags(Qt.TextBrowserInteraction)
        layout.addWidget(body)

        row = QHBoxLayout()
        if on_open_settings is not None:
            settings_btn = QPushButton(i18n.tr("机器人设置"))
            settings_btn.setToolTip(i18n.tr("机器人连接设置"))
            settings_btn.clicked.connect(lambda: (self.accept(), on_open_settings()))
            row.addWidget(settings_btn)
        if on_check_update is not None:
            check_btn = QPushButton(i18n.tr("检查更新"))
            check_btn.clicked.connect(lambda: (self.accept(), on_check_update()))
            row.addWidget(check_btn)
        row.addStretch(1)
        ok_btn = QPushButton(i18n.tr("关闭"))
        ok_btn.setProperty("kind", "primary")
        ok_btn.clicked.connect(self.accept)
        row.addWidget(ok_btn)
        layout.addLayout(row)


class EulaDialog(i18n.I18nDialog, QDialog):
    """启动前确认 Minecraft EULA：目录里没有 eula.txt 时，当场同意并写进去。"""

    EULA_URL = "https://aka.ms/MinecraftEULA"

    def __init__(self, instance_name: str = "", folder: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(i18n.tr("需要同意 Minecraft EULA"))
        self.setModal(True)
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)

        title = QLabel(i18n.tr("这款服务端还没同意 Minecraft EULA"))
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        body = QLabel()
        body.setWordWrap(True)
        i18n.set_text(body,
                      "Minecraft 服务端（官方与 Paper / Purpur 等衍生核心）启动前必须同意 Mojang 的最终用户许可协议；"
                      "没有 eula.txt 时服务端会直接退出。\n\n"
                      "点「同意并启动」会在实例目录里写好 eula.txt（内容 eula=true），之后不再询问；"
                      "点「取消」这次不启动，目录里不会多出任何文件。")
        layout.addWidget(body)

        link = QLabel(i18n.tf(
            '查看 <a href="{0}">Minecraft EULA 全文</a>', self.EULA_URL))
        link.setTextFormat(Qt.RichText)
        link.setOpenExternalLinks(True)
        link.setTextInteractionFlags(Qt.TextBrowserInteraction)
        layout.addWidget(link)

        if instance_name or folder:
            where = QLabel(i18n.tf("实例：{0}", instance_name) + (f"    {folder}" if folder else ""))
            where.setObjectName("Muted")
            where.setWordWrap(True)
            layout.addWidget(where)

        tip = QLabel(i18n.tr("同意后软件只写这一个文件，不会改动服务端的其它内容。"))
        tip.setObjectName("Muted")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        row = QHBoxLayout()
        row.addStretch(1)
        self.cancel_btn = QPushButton(i18n.tr("取消"))
        self.cancel_btn.clicked.connect(self.reject)
        self.agree_btn = QPushButton(i18n.tr("同意并启动"))
        self.agree_btn.setProperty("kind", "primary")
        self.agree_btn.setDefault(True)
        self.agree_btn.clicked.connect(self.accept)
        row.addWidget(self.cancel_btn)
        row.addWidget(self.agree_btn)
        layout.addLayout(row)


def ensure_eula(instance, parent: QWidget | None = None) -> bool:
    """启动前兜底：已同意就直接过，缺 eula.txt 就弹窗让用户当场同意。"""
    folder = getattr(instance, "path", "") or ""
    name = getattr(instance, "name", "") or ""
    if not folder or not Path(folder).is_dir():
        return True
    try:
        if discovery.is_eula_accepted(folder):
            return True
    except Exception:
        return True
    dialog = EulaDialog(name, folder, parent)
    if dialog.exec() != EulaDialog.Accepted:
        return False
    if not discovery.write_eula(folder):
        QMessageBox.warning(parent, i18n.tr("无法写入 eula.txt"),
                            i18n.tr("请检查实例目录是否有写入权限，或手动新建 eula.txt 并写 eula=true。"))
        return False
    return True


class TermsDialog(i18n.I18nDialog, QDialog):
    """首次启动 / 新建 Data 目录时弹出：不同意就退出。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(i18n.tr("用户协议"))
        self.setModal(True)
        self.setMinimumWidth(580)
        self.setWindowFlag(Qt.WindowCloseButtonHint, False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)

        title = QLabel(i18n.tr("使用前请阅读并同意用户协议"))
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        body = QLabel(i18n.tr(
            "本软件用于在本机管理 Minecraft 服务端：下载内核、启动/停止进程、查看控制台、"
            "内嵌插件网页界面，并可通过手机或 QQ 机器人远程控制。<br><br>"
            "· 请只在自己拥有或已获授权的服务器上使用；<br>"
            "· 软件不会上传你的服务端数据，配置都保存在本地数据目录；<br>"
            "· 下载的第三方服务端与插件遵循各自的许可协议；<br>"
            "· 因使用本软件造成的存档、数据或服务损失，需自行承担。<br><br>"
            '完整条款见 <a href="https://dazzlingshadow.rth1.xyz/#rules">用户协议</a>。'
        ))
        body.setTextFormat(Qt.RichText)
        body.setOpenExternalLinks(True)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextBrowserInteraction)
        layout.addWidget(body)

        tip = QLabel(i18n.tr("点「同意」后不再重复询问；删除数据目录后会重新弹出。"))
        tip.setObjectName("Muted")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        row = QHBoxLayout()
        row.addStretch(1)
        self.decline_btn = QPushButton(i18n.tr("不同意并退出"))
        self.decline_btn.setProperty("kind", "danger")
        self.decline_btn.clicked.connect(self.reject)
        self.accept_btn = QPushButton(i18n.tr("同意"))
        self.accept_btn.setProperty("kind", "primary")
        self.accept_btn.setDefault(True)
        self.accept_btn.clicked.connect(self.accept)
        row.addWidget(self.decline_btn)
        row.addWidget(self.accept_btn)
        layout.addLayout(row)

    def reject(self) -> None:  # noqa: D401
        super().reject()
