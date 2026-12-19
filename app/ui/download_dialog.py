"""下载中心：服务端内核 + 插件市场。

界面分两段：左边芯片切换「服务端 / 插件」，每段一张卡片。
插件段会自动解析 Modrinth 上的 required 前置，一并下载到 plugins 目录。
所有网络请求都在后台线程，结果留在底部结果条上，不会被关掉就找不到。
"""
from __future__ import annotations

import logging
import threading
import webbrowser
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QProgressBar, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import i18n
from ..core import downloads, library
from .open_path import open_path

CORE_ITEMS = list(downloads.CORES.items())
LOADING = "加载中…"
log = logging.getLogger(__name__)


class _Seg(QPushButton):
    """芯片按钮：段切换用 ThemeChip，选项用带边框的 PickChip。"""

    def __init__(self, text: str, style: str = "ThemeChip") -> None:
        super().__init__(text)
        self.setObjectName(style)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)


class DownloadDialog(i18n.I18nDialog, QDialog):
    sig = Signal(str, object, object)  # op, payload, error

    def __init__(self, store, parent=None, target_dir: str = "") -> None:
        super().__init__(parent)
        self.store = store
        self.target_dir = Path(target_dir) if target_dir else library.root()
        self.setWindowTitle("下载中心")
        self.resize(1000, 720)

        self._hits: list[downloads.PluginHit] = []
        self._handlers: dict[str, callable] = {}
        self._downloading = 0
        self._dep_token = 0
        self._cancel_event: threading.Event | None = None
        self._offset = 0
        self._total = 0
        self._page_size = 50
        self._searching = False
        self._loading_more = False
        self._result_folder: Path | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 14)
        outer.setSpacing(12)

        # ---------------------------------------------------------- 头部
        head = QHBoxLayout()
        head.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel(i18n.tr("下载中心"))
        title.setObjectName("PageTitle")
        titles.addWidget(title)
        sub = QLabel(i18n.tr("服务端内核与插件；插件会自动带上所需前置。"))
        sub.setObjectName("Muted")
        titles.addWidget(sub)
        head.addLayout(titles, 1)

        self.seg_server = _Seg(i18n.tr("服务端"))
        self.seg_plugin = _Seg(i18n.tr("插件"))
        self.seg_server.setChecked(True)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for chip in (self.seg_server, self.seg_plugin):
            group.addButton(chip)
            head.addWidget(chip)
        outer.addLayout(head)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_server_page())
        self.stack.addWidget(self._build_plugin_page())
        self.seg_server.toggled.connect(lambda on: on and self.stack.setCurrentIndex(0))
        self.seg_plugin.toggled.connect(lambda on: on and self._open_plugin_page())
        outer.addWidget(self.stack, 1)

        # ---------------------------------------------------------- 结果条
        self.result_bar = QFrame()
        self.result_bar.setObjectName("Card")
        bar = QHBoxLayout(self.result_bar)
        bar.setContentsMargins(14, 10, 12, 10)
        bar.setSpacing(8)
        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        self.result_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.open_btn = QPushButton(i18n.tr("打开文件夹"))
        self.open_btn.clicked.connect(self._open_result_folder)
        self.add_btn = QPushButton(i18n.tr("添加为服务端"))
        self.add_btn.setProperty("kind", "primary")
        self.add_btn.clicked.connect(self._add_as_instance)
        bar.addWidget(self.result_label, 1)
        bar.addWidget(self.open_btn)
        bar.addWidget(self.add_btn)
        self.result_bar.setVisible(False)
        outer.addWidget(self.result_bar)

        # ---------------------------------------------------------- 状态行
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.progress, 2)
        self.cancel_btn = QPushButton(i18n.tr("取消下载"))
        self.cancel_btn.setProperty("kind", "ghost")
        self.cancel_btn.clicked.connect(self._cancel_download)
        self.cancel_btn.setVisible(False)
        bottom.addWidget(self.cancel_btn)
        outer.addLayout(bottom)

        self.sig.connect(self._route)
        QTimer.singleShot(120, self._load_versions)

    # ------------------------------------------------------------------ 服务端页
    def _build_server_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 4, 0, 0)
        v.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        c = QVBoxLayout(card)
        c.setContentsMargins(16, 14, 16, 14)
        c.setSpacing(10)

        c.addWidget(self._section(i18n.tr("服务端内核")))
        hint = QLabel(i18n.tr("选内核和版本，下完就是一个新实例；也可以选已有实例放进去。"))
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        c.addWidget(hint)

        self.core_group = QButtonGroup(self)
        self.core_group.setExclusive(True)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self.core_chips: dict[str, QPushButton] = {}
        for index, (key, label) in enumerate(CORE_ITEMS):
            chip = _Seg(i18n.tr(label), "PickChip")
            chip.clicked.connect(lambda _c=False, k=key: self._select_core(k))
            self.core_group.addButton(chip)
            grid.addWidget(chip, index // 4, index % 4)
            self.core_chips[key] = chip
        c.addLayout(grid)
        if CORE_ITEMS:
            self.core_chips[CORE_ITEMS[0][0]].setChecked(True)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel(i18n.tr("版本")))
        self.version_box = QComboBox()
        self.version_box.setMinimumWidth(170)
        self.version_box.setEditable(True)      # 列表拉不到时可以直接手填版本号
        self.version_box.lineEdit().setPlaceholderText(i18n.tr("版本号，例如 1.21.4"))
        self.version_box.currentIndexChanged.connect(lambda _i=0: self._sync_dest())
        row.addWidget(self.version_box, 2)
        self.latest_btn = QPushButton(i18n.tr("选最新"))
        self.latest_btn.setProperty("kind", "ghost")
        self.latest_btn.clicked.connect(self._pick_latest)
        row.addWidget(self.latest_btn)
        self.refresh_btn = QPushButton(i18n.tr("刷新"))
        self.refresh_btn.setProperty("kind", "ghost")
        self.refresh_btn.clicked.connect(self._load_versions)
        row.addWidget(self.refresh_btn)
        row.addStretch(1)
        c.addLayout(row)

        self.build_label = QLabel(i18n.tr("选择内核后会拉取版本列表。"))
        self.build_label.setObjectName("Muted")
        self.build_label.setWordWrap(True)
        c.addWidget(self.build_label)

        dest_row = QHBoxLayout()
        dest_row.setSpacing(8)
        dest_row.addWidget(QLabel(i18n.tr("下载到")))
        self.dest_box = QComboBox()
        self.dest_box.addItem(i18n.tr("新建实例（推荐）"), "new")
        for item in self.store.instances:
            self.dest_box.addItem(i18n.tf("已有实例 · {0}", item.name), f"inst::{item.path}")
        self.dest_box.addItem(i18n.tr("自定义目录…"), "custom")
        idx = self.dest_box.findData(f"inst::{self.target_dir}")
        if idx > 0:
            self.dest_box.setCurrentIndex(idx)
        self.dest_box.currentIndexChanged.connect(lambda _i=0: self._sync_dest())
        dest_row.addWidget(self.dest_box, 1)
        c.addLayout(dest_row)

        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)
        dir_row.addWidget(QLabel(i18n.tr("保存到")))
        self.dir_edit = QLineEdit(str(self.target_dir))
        dir_row.addWidget(self.dir_edit, 1)
        self.dir_pick = QPushButton(i18n.tr("选择…"))
        self.dir_pick.clicked.connect(lambda: self._pick_dir(self.dir_edit, self.dir_edit.text()))
        dir_row.addWidget(self.dir_pick)
        c.addLayout(dir_row)

        go_row = QHBoxLayout()
        go_row.setSpacing(10)
        self.dl_server_btn = QPushButton(i18n.tr("下载服务端 jar"))
        self.dl_server_btn.setProperty("kind", "primary")
        self.dl_server_btn.setMinimumHeight(36)
        self.dl_server_btn.clicked.connect(self._download_server)
        go_row.addWidget(self.dl_server_btn)
        self.server_tip = QLabel(i18n.tr("选「新建实例」时下完自动建成服务端；选已有实例则放进它的目录。"))
        self.server_tip.setObjectName("Muted")
        self.server_tip.setWordWrap(True)
        go_row.addWidget(self.server_tip, 1)
        c.addLayout(go_row)

        v.addWidget(card)

        sep = ", " if i18n.current_lang() == "en" else "、"
        note = QLabel(i18n.tf(
            "已接入：{0}。Forge / NeoForge 只提供 installer，需要运行安装器生成启动脚本。",
            sep.join(i18n.tr(lbl) for _, lbl in CORE_ITEMS)))
        note.setObjectName("Muted")
        note.setWordWrap(True)
        v.addWidget(note)
        v.addStretch(1)
        return page

    # ------------------------------------------------------------------ 插件页
    def _build_plugin_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 4, 0, 0)
        v.setSpacing(10)

        search = QFrame()
        search.setObjectName("Card")
        s = QVBoxLayout(search)
        s.setContentsMargins(16, 14, 16, 14)
        s.setSpacing(10)
        s.addWidget(self._section(i18n.tr("搜索插件")))

        row = QHBoxLayout()
        row.setSpacing(8)
        self.src_box = QComboBox()
        for key, label in downloads.PLUGIN_SOURCES.items():
            self.src_box.addItem(i18n.tr(label), key)
        self.src_box.setMinimumWidth(150)
        row.addWidget(self.src_box)
        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText(i18n.tr("关键词，例如 EssentialsX / WorldEdit / 领地"))
        self.query_edit.returnPressed.connect(self._search_plugins)
        row.addWidget(self.query_edit, 1)
        self.gv_edit = QLineEdit()
        self.gv_edit.setPlaceholderText(i18n.tr("MC 版本，可空"))
        self.gv_edit.setMaximumWidth(120)
        row.addWidget(self.gv_edit)
        search_btn = QPushButton(i18n.tr("搜索"))
        search_btn.setProperty("kind", "primary")
        search_btn.clicked.connect(self._search_plugins)
        row.addWidget(search_btn)
        s.addLayout(row)
        v.addWidget(search)

        self.pl_hint = QLabel(i18n.tr("没有关键词时按下载量列出全部插件，滚到底自动接着加载；双击即下载。"))
        self.pl_hint.setObjectName("Muted")
        self.pl_hint.setWordWrap(True)
        v.addWidget(self.pl_hint)

        self.result_list = QListWidget()
        self.result_list.setObjectName("PluginResults")
        self.result_list.itemDoubleClicked.connect(lambda _i: self._download_plugin())
        self.result_list.currentItemChanged.connect(lambda *_: self._preview_deps())
        self.result_list.verticalScrollBar().valueChanged.connect(lambda _v=0: self._maybe_more())
        v.addWidget(self.result_list, 1)

        more_row = QHBoxLayout()
        more_row.setSpacing(8)
        self.list_note = QLabel("")
        self.list_note.setObjectName("Muted")
        more_row.addWidget(self.list_note, 1)
        self.more_btn = QPushButton(i18n.tr("加载更多"))
        self.more_btn.setProperty("kind", "ghost")
        self.more_btn.clicked.connect(lambda: self._browse_plugins(append=True))
        self.more_btn.setVisible(False)
        more_row.addWidget(self.more_btn)
        v.addLayout(more_row)

        dep_card = QFrame()
        dep_card.setObjectName("Card")
        d = QVBoxLayout(dep_card)
        d.setContentsMargins(16, 12, 16, 12)
        d.setSpacing(8)

        line = QHBoxLayout()
        line.setSpacing(8)
        line.addWidget(self._section(i18n.tr("前置插件")))
        self.dep_check = QCheckBox(i18n.tr("自动下载所需前置"))
        self.dep_check.setChecked(True)
        self.dep_check.toggled.connect(lambda _on: self._preview_deps())
        line.addWidget(self.dep_check)
        line.addStretch(1)
        d.addLayout(line)

        self.dep_label = QLabel(i18n.tr("选中插件后会显示它需要的前置；打包下载时一并装进 plugins 目录。"))
        self.dep_label.setObjectName("Muted")
        self.dep_label.setWordWrap(True)
        d.addWidget(self.dep_label)

        chips_row = QHBoxLayout()
        chips_row.setSpacing(8)
        chips_row.addWidget(QLabel(i18n.tr("常用前置")))
        for name in ("PlaceholderAPI", "Vault", "ProtocolLib", "LuckPerms"):
            chip = QPushButton(name)
            chip.setObjectName("PickChip")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _c=False, n=name: self._download_named(n))
            chips_row.addWidget(chip)
        chips_row.addStretch(1)
        d.addLayout(chips_row)
        v.addWidget(dep_card)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.plugin_note = QLabel(i18n.tr("双击结果即可下载；SpigotMC 需要登录，会打开网页。"))
        self.plugin_note.setObjectName("Muted")
        self.plugin_note.setWordWrap(True)
        foot.addWidget(self.plugin_note, 1)
        self.pl_plugins_dir = QLineEdit("")
        self.pl_plugins_dir.setPlaceholderText(i18n.tr("插件目录（留空 = 上面的保存目录）"))
        self.pl_plugins_dir.setMinimumWidth(230)
        foot.addWidget(self.pl_plugins_dir)
        pick = QPushButton(i18n.tr("选择…"))
        pick.clicked.connect(lambda: self._pick_dir(self.pl_plugins_dir, self.dir_edit.text()))
        foot.addWidget(pick)
        self.dl_plugin_btn = QPushButton(i18n.tr("下载所选"))
        self.dl_plugin_btn.setProperty("kind", "primary")
        self.dl_plugin_btn.clicked.connect(self._download_plugin)
        foot.addWidget(self.dl_plugin_btn)
        v.addLayout(foot)
        return page

    def _dest_kind(self) -> str:
        data = self.dest_box.currentData() or "new"
        if data == "new":
            return "new"
        if data == "custom":
            return "custom"
        return "inst"

    def _new_instance_dir(self) -> Path:
        """新实例的默认目录：<数据目录>/servers/<内核>-<版本>，重名就加序号。"""
        from ..config import SERVERS_DIR

        core = self._current_core()
        version = self.version_box.currentText().strip()
        if version == i18n.tr(LOADING):
            version = ""
        base = f"{core}-{version}" if version else core
        folder = SERVERS_DIR / base
        n = 2
        while folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
            folder = SERVERS_DIR / f"{base}-{n}"
            n += 1
        return folder

    def _sync_dest(self) -> None:
        """「下载到」变了：新建实例自动算目录，已有实例用它自己的路径。"""
        kind = self._dest_kind()
        custom = kind == "custom"
        self.dir_edit.setReadOnly(not custom)
        self.dir_pick.setEnabled(custom)
        if kind == "new":
            self.dir_edit.setText(str(self._new_instance_dir()))
        elif kind == "inst":
            data = self.dest_box.currentData() or ""
            self.dir_edit.setText(data.split("::", 1)[-1])

    def _open_plugin_page(self) -> None:
        self.stack.setCurrentIndex(1)
        if not getattr(self, "_browsed", False):
            self._browsed = True
            self._browse_plugins()

    def _browse_plugins(self, append: bool = False) -> None:
        """插件页的浏览列表：按下载量分页拉，滚到底或点「加载更多」接着来。"""
        source = self.src_box.currentData() or "modrinth"
        gv = self._game_version()
        self._searching = False
        size = getattr(self, "_page_size", 50)
        offset = self._offset if append else 0
        if append and getattr(self, "_loading_more", False):
            return
        self._loading_more = True
        if append:
            self._idle(i18n.tr("正在加载更多插件…"))

        def handler(result, error):
            self._loading_more = False
            if error is not None:
                if append:
                    self._idle(i18n.tf("加载更多失败：{0}", error))
                    return
                self.result_list.clear()
                self._offset = 0
                self.more_btn.setVisible(False)
                self.list_note.setText("")
                self._idle(i18n.tf("插件列表加载失败：{0}，可直接输入关键词搜索", error))
                return
            hits, total = result
            self._total = total
            self._fill_hits(hits, append=append)
            self._offset = offset + len(hits)
            self._sync_more()
            self._idle(i18n.tf("插件 {0} 个（{1}）", self.result_list.count(),
                               i18n.tr(downloads.PLUGIN_SOURCES.get(source, source))))

        self._start(f"browse:{source}:{offset}",
                    lambda: downloads.browse_plugins(source, size, offset, gv), handler,
                    block=not append)

    def _sync_more(self) -> None:
        """结果计数与「加载更多」按钮状态。"""
        shown = self.result_list.count()
        total = getattr(self, "_total", 0)
        self.more_btn.setVisible(not self._searching and (total > shown or (not total and shown)))
        self.more_btn.setEnabled(True)
        if self._searching:
            self.list_note.setText(i18n.tf("搜索到 {0} 个", shown))
        elif total:
            self.list_note.setText(i18n.tf("共 {0} 个插件，已显示 {1} 个", total, shown))
        else:
            self.list_note.setText(i18n.tf("已显示 {0} 个插件", shown))
        if total and shown >= total:
            self.more_btn.setVisible(False)
            self.list_note.setText(i18n.tf("全部 {0} 个插件都在这里了", total))

    def _maybe_more(self) -> None:
        bar = self.result_list.verticalScrollBar()
        if not self.more_btn.isVisible() or self._loading_more:
            return
        if bar.value() >= bar.maximum() - 4 and bar.maximum() > 0:
            self._browse_plugins(append=True)

    def _fill_hits(self, hits, append: bool = False) -> None:
        if append:
            self._hits = list(self._hits) + list(hits)
        else:
            self._hits = list(hits)
            self.result_list.clear()
        for hit in hits:
            meta = [hit.downloads_text]
            if hit.author:
                meta.append(hit.author)
            if hit.version:
                meta.append(i18n.tf("MC {0}", hit.version))
            item = QListWidgetItem(f"{hit.name}\n{' · '.join(meta)}\n{hit.description[:100]}")
            item.setToolTip(hit.page or hit.name)
            item.setData(Qt.UserRole, hit)
            item.setSizeHint(QSize(0, 76))
            self.result_list.addItem(item)
        if not append and hits:
            self.result_list.setCurrentRow(0)

    def _section(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("SectionTitle")
        return label

    # ------------------------------------------------------------------ 基础
    def _pick_dir(self, edit: QLineEdit, start: str = "") -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, i18n.tr("选择目录"), (start or edit.text() or str(Path.home())))
        if chosen:
            edit.setText(chosen)

    def reject(self) -> None:  # noqa: D401
        if self._downloading:
            QMessageBox.information(self, i18n.tr("正在下载"),
                                    i18n.tr("文件还在下载，先点「取消下载」再关闭。"))
            return
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._downloading:
            QMessageBox.information(self, i18n.tr("正在下载"),
                                    i18n.tr("文件还在下载，先点「取消下载」再关闭。"))
            event.ignore()
            return
        super().closeEvent(event)

    def _show_result(self, ok: bool, text: str, folder: Path | None = None,
                     can_add: bool = False) -> None:
        self._result_folder = folder if folder and Path(folder).is_dir() else None
        self.result_label.setText(("✅ " if ok else "⚠️ ") + text)
        self.result_label.setObjectName("SectionTitle" if ok else "CardSub")
        for widget in (self.result_label,):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self.open_btn.setVisible(self._result_folder is not None)
        self.add_btn.setVisible(bool(can_add) and self._result_folder is not None)
        self.result_bar.setVisible(True)

    def _open_result_folder(self) -> None:
        if self._result_folder is not None:
            open_path(self._result_folder)

    def _make_instance(self, folder: Path) -> str:
        """「新建实例」模式：下完直接把目录登记成实例，不用再点添加。"""
        folder = Path(folder)
        win = self.parent()
        if hasattr(win, "add_instance_from_folder"):
            win.add_instance_from_folder(str(folder))
        if not any(Path(i.path) == folder for i in self.store.instances):
            from ..core import discovery
            from ..core.models import Instance

            self.store.add(Instance(
                name=folder.name, path=str(folder),
                jar=discovery.detect_jar(str(folder)) or "server.jar",
                script=discovery.detect_start_script(str(folder)) or "",
            ))
        if not any(self.dest_box.itemData(i) == f"inst::{folder}" for i in range(self.dest_box.count())):
            self.dest_box.insertItem(1, i18n.tf("已有实例 · {0}", folder.name), f"inst::{folder}")
        return i18n.tf("已自动创建服务端实例：{0}", folder.name)

    def _add_as_instance(self) -> None:
        if self._result_folder is None:
            return
        win = self.parent()
        if hasattr(win, "add_instance_from_folder"):
            win.add_instance_from_folder(str(self._result_folder))
            self.accept()
        else:
            self._idle(i18n.tf("已保存：{0}", self._result_folder))

    # ------------------------------------------------------------------ 取消
    def _begin_cancel(self) -> threading.Event:
        """开始一次可取消的下载：显示取消按钮，返回取消信号。"""
        event = threading.Event()
        self._cancel_event = event
        self.cancel_btn.setText(i18n.tr("取消下载"))
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.setVisible(True)
        return event

    def _end_cancel(self) -> None:
        self._cancel_event = None
        self.cancel_btn.setVisible(False)

    def _cancel_download(self) -> None:
        if self._cancel_event is None:
            return
        self._cancel_event.set()
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setText(i18n.tr("正在取消…"))
        self.status.setText(i18n.tr("正在取消，等当前分片写完…"))

    @staticmethod
    def _drop_paths(paths, folders=()) -> int:
        """取消后收摊：删掉下载出来的文件，再清掉空目录。"""
        removed = 0
        for path in paths:
            try:
                if Path(path).is_file():
                    Path(path).unlink()
                    removed += 1
            except OSError:
                pass
        for folder in folders:
            try:
                if Path(folder).is_dir() and not any(Path(folder).iterdir()):
                    Path(folder).rmdir()
            except OSError:
                pass
        return removed

    def _busy(self, text: str) -> None:
        self.status.setText(text)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)

    def _idle(self, text: str = "") -> None:
        self.status.setText(text)
        self.progress.setVisible(False)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)

    def _start(self, op: str, work, handler, block: bool = True) -> None:
        self._handlers[op] = handler
        if block:
            self._busy(i18n.tr("处理中…"))

        def run():
            try:
                self.sig.emit(op, work(), None)
            except Exception as exc:  # noqa: BLE001
                self.sig.emit(op, None, exc)

        threading.Thread(target=run, daemon=True).start()

    def _route(self, op: str, payload, error) -> None:
        if op == "progress":
            done, total = payload
            if total:
                self.progress.setRange(0, 100)
                self.progress.setValue(int(done * 100 / total))
                self.status.setText(i18n.tf("下载中 {0} / {1} MB",
                                            f"{done / 1048576:.1f}", f"{total / 1048576:.1f}"))
            else:
                self.status.setText(i18n.tf("下载中 {0} MB", f"{done / 1048576:.1f}"))
            return
        handler = self._handlers.pop(op, None)
        if handler:
            handler(payload, error)

    # ------------------------------------------------------------------ 服务端
    def _current_core(self) -> str:
        for key, chip in self.core_chips.items():
            if chip.isChecked():
                return key
        return CORE_ITEMS[0][0] if CORE_ITEMS else "vanilla"

    def _select_core(self, key: str) -> None:
        chip = self.core_chips.get(key)
        if chip is not None:
            chip.setChecked(True)
        self._load_versions()

    def _pick_latest(self) -> None:
        if self.version_box.count():
            self.version_box.setCurrentIndex(0)

    def _load_versions(self) -> None:
        core = self._current_core()
        label = i18n.tr(downloads.CORES.get(core, core))
        self.version_box.clear()
        self.version_box.addItem(i18n.tr(LOADING))
        self.build_label.setText(i18n.tf("正在获取 {0} 的版本列表…", label))

        def handler(versions, error):
            self.version_box.clear()
            if error is not None:
                self.build_label.setText(i18n.tf(
                    "{0}：版本列表没拉到（{1}）。可以直接在左边手填版本号，或点「刷新」再试。",
                    label, error))
                self.version_box.lineEdit().setText("")
                self._idle(i18n.tf("{0} 不可用，可手填版本号", label))
                return
            self.version_box.addItems(versions[:300])
            self.build_label.setText(
                i18n.tf("{0} · 共 {1} 个版本，最新的排在最前面。", label, len(versions)))
            self._idle(i18n.tf("{0}：{1} 个版本", label, len(versions)))
            self._sync_dest()

        self._start(f"versions:{core}", lambda: downloads.core_versions(core), handler, block=False)

    def _download_server(self) -> None:
        core = self._current_core()
        version = self.version_box.currentText()
        if not version or version == i18n.tr(LOADING):
            QMessageBox.information(self, i18n.tr("先选版本"), i18n.tr("版本列表还没加载完。"))
            return
        target_dir = Path(self.dir_edit.text().strip() or self.target_dir)
        new_instance = self._dest_kind() == "new"
        self.dl_server_btn.setEnabled(False)
        self.result_bar.setVisible(False)
        self._downloading += 1

        cancel = self._begin_cancel()
        made_dirs: list[Path] = []
        got: list[Path] = []

        def work():
            build = downloads.resolve_build(core, version)
            path = downloads.download_file(
                build.url, target_dir / build.filename,
                lambda done, total: self.sig.emit("progress", (done, total), None),
                cancel, made_dirs,
            )
            got.append(path)
            return build, path

        def handler(result, error):
            self._downloading = max(0, self._downloading - 1)
            self.dl_server_btn.setEnabled(True)
            self._end_cancel()
            if isinstance(error, downloads.DownloadCancelled):
                self._drop_paths(got, [target_dir] if new_instance else [])
                log.info("服务端下载已取消 %s %s", core, version)
                self._idle(i18n.tr("已取消下载，临时文件已删除"))
                self._show_result(False, i18n.tr("已取消：没有留下任何文件"))
                return
            if error is not None:
                self._drop_paths(got, made_dirs)
                self._idle(i18n.tf("下载失败：{0}", error))
                self._show_result(False, i18n.tf("下载失败：{0}", error))
                QMessageBox.warning(self, i18n.tr("下载失败"), str(error))
                return
            build, path = result
            size = f"{path.stat().st_size / 1048576:.1f} MB" if Path(path).is_file() else ""
            log.info("服务端下载完成 %s %s -> %s", build.core, build.version, path)
            made = ""
            if new_instance:
                made = self._make_instance(Path(path).parent)
            self._idle(i18n.tf("已保存：{0}", path))
            text = i18n.tf("下载完成：{0} {1} · {2}\n{3}", build.core, build.version, size, str(path))
            if made:
                text += "\n" + made
            self._show_result(True, text, Path(path).parent, can_add=not made)

        self._start(f"server:{core}:{version}", work, handler)

    # ------------------------------------------------------------------ 插件
    def _game_version(self) -> str:
        return self.gv_edit.text().strip()

    def _plugin_dir(self) -> Path:
        return Path(self.pl_plugins_dir.text().strip()
                    or self.dir_edit.text().strip() or self.target_dir)

    def _search_plugins(self) -> None:
        source = self.src_box.currentData() or "modrinth"
        query = self.query_edit.text().strip()
        if not query:
            QMessageBox.information(self, i18n.tr("输入关键词"),
                                    i18n.tr("例如 EssentialsX、WorldEdit、领地。"))
            return
        gv = self._game_version()

        def handler(hits, error):
            self._searching = True
            self.result_list.clear()
            if error is not None:
                self._idle(i18n.tf("搜索失败：{0}", error))
                self.result_list.addItem(i18n.tf("搜索失败：{0}", error))
                self.list_note.setText("")
                self.more_btn.setVisible(False)
                return
            self._total = len(hits)
            self._fill_hits(hits)
            self._sync_more()
            self._idle(i18n.tf("{0}：找到 {1} 个",
                               i18n.tr(downloads.PLUGIN_SOURCES.get(source, source)), len(hits)))

        self._start(f"search:{source}",
                    lambda: downloads.search_plugins(source, query, 25, gv), handler)

    def _preview_deps(self) -> None:
        """选中插件后异步看一眼它要哪些前置，只做提示，不阻塞下载。"""
        item = self.result_list.currentItem()
        self._dep_token += 1
        token = self._dep_token
        if item is None or not self.dep_check.isChecked():
            self.dep_label.setText(i18n.tr("选中插件后会显示它需要的前置；打包下载时一并装进 plugins 目录。"))
            return
        hit = item.data(Qt.UserRole)
        if hit.source != "modrinth":
            self.dep_label.setText(i18n.tf("{0} 不提供前置信息，下载时只装主插件。",
                                           i18n.tr(downloads.PLUGIN_SOURCES.get(hit.source, hit.source))))
            return
        self.dep_label.setText(i18n.tr("正在解析前置…"))
        gv = self._game_version()

        def handler(deps, error):
            if token != self._dep_token:
                return
            if error is not None:
                self.dep_label.setText(i18n.tf("前置解析失败：{0}", error))
                return
            if not deps:
                self.dep_label.setText(i18n.tf("{0} 没有必装前置，直接下载即可。", hit.name))
                return
            names = ", ".join(name for name, _ in deps)
            self.dep_label.setText(i18n.tf("{0} 需要前置：{1}（会一起下载）", hit.name, names))

        self._start("deps", lambda: downloads.plugin_dependencies(hit.id, gv), handler, block=False)

    def _download_plugin(self) -> None:
        item = self.result_list.currentItem()
        if not item:
            QMessageBox.information(self, i18n.tr("先选插件"), i18n.tr("在列表里点一个插件。"))
            return
        self._fetch_and_save(item.data(Qt.UserRole))

    def _download_named(self, name: str) -> None:
        """常用前置一键装：按名字搜 Modrinth，取第一个结果下载。"""
        self.seg_plugin.setChecked(True)
        gv = self._game_version()

        def handler(hits, error):
            if error is not None or not hits:
                self._idle(i18n.tf("没有找到 {0}", name))
                self._show_result(False, i18n.tf("没有找到 {0}", name))
                return
            self.query_edit.setText(name)
            self.result_list.clear()
            hit = hits[0]
            item = QListWidgetItem(f"{hit.name}\n{hit.description[:120]}")
            item.setData(Qt.UserRole, hit)
            self.result_list.addItem(item)
            self.result_list.setCurrentRow(0)
            self._fetch_and_save(hit)

        self._busy(i18n.tf("正在查找 {0}…", name))
        self._start(f"quick:{name}", lambda: downloads.search_plugins("modrinth", name, 1, gv), handler)

    def _fetch_and_save(self, hit: downloads.PluginHit) -> None:
        if hit.source == "spigot":
            webbrowser.open(hit.page)
            self._idle(i18n.tr("SpigotMC 需要登录，已打开资源页"))
            return
        target = self._plugin_dir()
        gv = self._game_version()
        with_deps = self.dep_check.isChecked() and hit.source == "modrinth"
        self.result_bar.setVisible(False)
        self._downloading += 1

        cancel = self._begin_cancel()
        made_dirs: list[Path] = []
        saved_box: list[Path] = []

        def work():
            info = downloads.resolve_plugin(hit.source, hit.id, gv)
            files = [(hit.name, info)]
            if with_deps:
                try:
                    files += downloads.plugin_dependencies(hit.id, gv)
                except Exception as exc:  # noqa: BLE001
                    log.warning("前置解析失败：%s", exc)
            saved = []
            for name, f in files:
                path = downloads.download_file(
                    f.url, target / f.filename,
                    lambda done, total: self.sig.emit("progress", (done, total), None),
                    cancel, made_dirs,
                )
                saved_box.append(path)
                saved.append((name, path))
            return saved

        def handler(saved, error):
            self._downloading = max(0, self._downloading - 1)
            self._end_cancel()
            if isinstance(error, downloads.DownloadCancelled):
                self._drop_paths(saved_box, [target])
                log.info("插件下载已取消 %s", hit.name)
                self._idle(i18n.tr("已取消下载，已下载的文件已删除"))
                self._show_result(False, i18n.tr("已取消：没有留下任何文件"))
                return
            if error is not None:
                self._drop_paths(saved_box, made_dirs)
                self._idle(i18n.tf("下载失败：{0}", error))
                self._show_result(False, i18n.tf("下载失败：{0}", error))
                QMessageBox.warning(self, i18n.tr("下载失败"), str(error))
                return
            main_name, main_path = saved[0]
            size = (f"{Path(main_path).stat().st_size / 1048576:.1f} MB"
                    if Path(main_path).is_file() else "")
            log.info("插件下载完成 %s -> %s", main_name, main_path)
            if len(saved) > 1:
                extra = ", ".join(name for name, _ in saved[1:])
                text = i18n.tf("下载完成：{0} · {1}，另装前置 {2}\n{3}",
                               main_name, size, extra, str(Path(main_path).parent))
            else:
                text = i18n.tf("下载完成：{0} · {1}\n{2}",
                               main_name, size, str(Path(main_path).parent))
            self._idle(i18n.tf("已保存 {0} 个文件", len(saved)))
            self._show_result(True, text, Path(main_path).parent, can_add=False)

        self._start(f"plugin:{hit.id}", work, handler)