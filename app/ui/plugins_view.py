"""插件列表：扫描结果 + 网页面板入口。"""
from __future__ import annotations

import logging

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMenu, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .. import i18n
from ..core import crashlog
from ..core.plugins import PluginInfo
from . import theme

log = logging.getLogger(__name__)

KIND_LABEL = {
    "paper": "Paper",
    "bukkit": "Bukkit/Spigot",
    "bungee": "BungeeCord",
    "velocity": "Velocity",
    "fabric": "Fabric",
    "forge": "Forge/NeoForge",
    "unknown": "—",
}


class PluginsView(QWidget):
    map_requested = Signal(dict)
    rescan_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._plugins: list[PluginInfo] = []
        self._menu: QMenu | None = None      # 右键菜单活过 exec()，避免被提前回收

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)

        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索插件…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(240)
        self.search.textChanged.connect(self._apply_filter)

        self.only_web = QCheckBox("只看带网页面板的")
        self.only_web.stateChanged.connect(self._apply_filter)

        self.map_btn = QPushButton("手动映射面板")
        self.map_btn.setProperty("kind", "ghost")
        self.map_btn.clicked.connect(self._map_selected)

        self.rescan_btn = QPushButton("重新扫描")
        self.rescan_btn.clicked.connect(self.rescan_requested.emit)

        top.addWidget(self.search)
        top.addWidget(self.only_web)
        top.addStretch(1)
        top.addWidget(self.map_btn)
        top.addWidget(self.rescan_btn)
        layout.addLayout(top)

        self.table = QTableWidget(0, 7)
        headers = ["插件", "版本", "类型", "网页面板", "识别方式", "地址", "状态"]
        self.table.setHorizontalHeaderLabels([i18n.tr(h) for h in headers])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.doubleClicked.connect(self._on_double_click)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)

        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(64)      # 状态列再窄也不至于被挤没
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        layout.addWidget(self.table, 1)

        self.hint = QLabel("扫描 plugins/*.jar 读取插件描述；带网页界面的插件会出现在这里，双击就用浏览器打开面板。")
        self.hint.setObjectName("Muted")
        layout.addWidget(self.hint)

    # ------------------------------------------------------------------ 数据
    def set_plugins(self, plugins: list[PluginInfo]) -> None:
        self._plugins = plugins
        self._apply_filter()

    def _apply_filter(self) -> None:
        keyword = self.search.text().strip().lower()
        only_web = self.only_web.isChecked()

        pal = theme.current()
        rows = []
        for p in self._plugins:
            if only_web and not p.web:
                continue
            if keyword and keyword not in p.name.lower() and keyword not in (p.version or "").lower():
                continue
            rows.append(p)

        self.table.setRowCount(len(rows))
        for row, p in enumerate(rows):
            name_item = QTableWidgetItem(p.name)
            name_item.setData(Qt.UserRole, p)
            if p.web and p.port_open:
                name_item.setForeground(QColor(pal.accent))
            self.table.setItem(row, 0, name_item)

            self.table.setItem(row, 1, QTableWidgetItem(p.version or "—"))
            self.table.setItem(row, 2, QTableWidgetItem(KIND_LABEL.get(p.kind, p.kind)))

            web_label = i18n.tr(p.web.label) if p.web else "—"
            web_item = QTableWidgetItem(web_label)
            if p.web:
                web_item.setToolTip((p.web.note or p.web.url)[:400])
            self.table.setItem(row, 3, web_item)

            SOURCE_LABEL = {"registry": "内置登记表", "guess": "配置推测", "manual": "手动映射"}
            source_item = QTableWidgetItem(
                i18n.tr(SOURCE_LABEL.get(p.web.source, p.web.source)) if p.web else "—")
            source_item.setForeground(QColor(pal.muted if not p.web else pal.text))
            self.table.setItem(row, 4, source_item)

            url_item = QTableWidgetItem(p.web.url if p.web else "")
            url_item.setForeground(QColor(pal.muted))
            self.table.setItem(row, 5, url_item)

            if not p.web:
                status_item = QTableWidgetItem("—")
                status_item.setForeground(QColor(pal.muted))
            elif p.web.kind == "external":
                status_item = QTableWidgetItem(i18n.tr("外部站点"))
                status_item.setForeground(QColor(pal.muted))
            elif p.port_open:
                status_item = QTableWidgetItem(i18n.tr("● 在线"))
                status_item.setForeground(QColor(pal.accent))
            else:
                status_item = QTableWidgetItem(i18n.tr("○ 未响应"))
                status_item.setForeground(QColor(pal.red if p.note and "失败" in p.note else pal.muted))
            self.table.setItem(row, 6, status_item)

        web_count = sum(1 for p in self._plugins if p.web)
        i18n.set_text(
            self.hint,
            i18n.tf("共 {0} 个插件，{1} 个带网页界面 · "
                    "双击用浏览器打开面板 · 右键可复制地址或手动指定端口",
                    len(self._plugins), web_count))

    def refresh_theme(self) -> None:
        self._apply_filter()

    def refresh_language(self) -> None:
        self._apply_filter()

    def _selected_plugin(self) -> PluginInfo | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.data(Qt.UserRole) if item else None

    # ------------------------------------------------------------------ 展示状态
    # ------------------------------------------------------------------ 动作
    def _on_double_click(self, _index=None) -> None:
        """双击行：带网页的用系统浏览器打开面板，否则请用户手动映射。

        整个链路用 try/except 兜住——双击和右键曾经在 Windows 上直接闪退，
        任何一步出问题都只该记日志，不该把整个窗口带走。
        """
        try:
            self._open_selected()
        except Exception as exc:  # noqa: BLE001
            crashlog.note("插件页双击", exc)

    def _open_selected(self) -> None:
        p = self._selected_plugin()
        if p and p.web:
            QDesktopServices.openUrl(QUrl(p.web.url))
        elif p:
            self.map_requested.emit({"name": p.name, "jar": p.jar, "folder": p.folder})

    def _map_selected(self) -> None:
        try:
            p = self._selected_plugin()
            if p:
                data = p.web.to_dict() if p.web else {}
                data.update({"name": p.name, "jar": p.jar, "folder": p.folder})
                self.map_requested.emit(data)
        except Exception as exc:  # noqa: BLE001
            crashlog.note("插件页手动映射", exc)

    def _context_menu(self, pos) -> None:
        try:
            index = self.table.indexAt(pos)
            if not index.isValid():
                return
            self.table.selectRow(index.row())
            p = self._selected_plugin()
            if not p:
                return
            if self._menu is not None:
                self._menu.deleteLater()
                self._menu = None
            menu = self._build_menu(p)
            # 关键：菜单必须活过 exec()。以前是局部变量，exec() 返回后 Python 立刻回收，
            # Windows 的菜单还没走完自己的动画/消息就没了原生对象，表现为右键即闪退。
            self._menu = menu
            menu.exec(self.table.viewport().mapToGlobal(pos))
        except Exception as exc:  # noqa: BLE001
            crashlog.note("插件页右键菜单", exc)
        finally:
            if self._menu is not None:
                self._menu.deleteLater()
                self._menu = None

    def _build_menu(self, p: PluginInfo) -> QMenu:
        """插件行的右键菜单（拆出来便于测试/复用）。"""
        menu = QMenu(self)

        def safe(label: str, fn):
            def run():
                try:
                    fn()
                except Exception as exc:  # noqa: BLE001
                    crashlog.note(f"插件菜单 · {label}", exc)
            return run

        if p.web:
            menu.addAction(i18n.tr("在浏览器里展示"),
                           safe("在浏览器里展示",
                                lambda: QDesktopServices.openUrl(QUrl(p.web.url))))
            menu.addAction(i18n.tr("复制地址"),
                           safe("复制地址",
                                lambda: QGuiApplication.clipboard().setText(p.web.url)))
            menu.addSeparator()
        menu.addAction(i18n.tr("手动指定端口 / 地址"), safe("手动指定端口 / 地址",
                                                            self._map_selected))
        if p.website:
            menu.addAction(i18n.tr("插件主页"),
                           safe("插件主页", lambda: QDesktopServices.openUrl(QUrl(p.website))))
        if p.description:
            menu.addSeparator()
            desc = menu.addAction(p.description[:80])
            desc.setEnabled(False)
        return menu

