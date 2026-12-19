"""左侧实例竖列。"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMenu, QPushButton, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget,
)

from . import theme
from .. import i18n


class InstanceDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        data = index.data(Qt.UserRole) or {}
        return QSize(0, 30 if data.get("header") else 66)

    def paint(self, painter: QPainter, option, index) -> None:
        data = index.data(Qt.UserRole) or {}
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)

        p = theme.current()
        if data.get("header"):
            rect = QRectF(option.rect)
            font = QFont(option.font)
            font.setPointSizeF(8.8)
            font.setWeight(QFont.DemiBold)
            font.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
            painter.setFont(font)
            painter.setPen(QColor(p.muted))
            painter.drawText(rect.adjusted(14, 2, -8, 0),
                             Qt.AlignLeft | Qt.AlignVCenter, data["header"])
            painter.restore()
            return

        rect = QRectF(option.rect).adjusted(4, 4, -4, -4)
        selected = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)

        if selected:
            painter.setBrush(QColor(p.sidebar_sel))
            painter.setPen(QPen(QColor(p.line), 1))
            painter.drawRoundedRect(rect, 9, 9)
            painter.setBrush(QColor(p.accent))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRectF(rect.left() + 1, rect.top() + 12, 3, 34), 1.5, 1.5)
        elif hover:
            painter.setBrush(QColor(p.panel2))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(rect, 9, 9)

        status = data.get("status", "stopped")
        color = QColor(theme.status_color(status))
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(rect.left() + 15, rect.top() + 18, 8, 8))

        name_font = QFont(option.font)
        name_font.setPointSizeF(10.5)
        name_font.setWeight(QFont.DemiBold)
        painter.setFont(name_font)
        painter.setPen(QColor(p.text))
        name_rect = QRectF(rect.left() + 31, rect.top() + 9, rect.width() - 60, 20)
        name = data.get("name") or i18n.tr("未命名")
        painter.drawText(name_rect, Qt.AlignLeft | Qt.AlignVCenter,
                         QFontMetrics(name_font).elidedText(name, Qt.ElideRight, int(name_rect.width())))

        status_text = i18n.tr(theme.STATUS_LABELS.get(status, status))
        short_text = status_text
        if status in ("running", "starting"):
            status_text = i18n.tr(i18n.tf("{0} · {1} 人在线", i18n.tr(status_text), data.get("player_count", 0)))
        elif status == "crashed":
            status_text = i18n.tr("已崩溃 · 查看日志")

        sub_font = QFont(option.font)
        sub_font.setPointSizeF(8.8)
        painter.setFont(sub_font)
        painter.setPen(QColor(p.muted if status != "crashed" else p.red))
        sub_rect = QRectF(rect.left() + 31, rect.top() + 31, rect.width() - 48, 18)
        sub_w = int(sub_rect.width())
        # 侧边栏被拖窄时先砍掉「· N 人在线」，状态词本身必须留着
        if sub_w < 54:
            status_text = short_text
        painter.drawText(sub_rect, Qt.AlignLeft | Qt.AlignVCenter,
                         QFontMetrics(sub_font).elidedText(status_text, Qt.ElideRight, max(0, sub_w)))

        painter.restore()


class Sidebar(QWidget):
    instance_selected = Signal(str)
    add_requested = Signal()
    context_action = Signal(str, str)  # action, instance_id

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(268)
        self._ids: list[str] = []
        self._current: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        self.title_label = QLabel(i18n.t("side.title"))
        self.title_label.setObjectName("SidebarTitle")
        title = self.title_label
        self.count_label = QLabel("0")
        self.count_label.setObjectName("SidebarCount")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.count_label)
        layout.addLayout(header)

        self.hint_label = QLabel(i18n.t("side.hint"))
        self.hint_label.setObjectName("SidebarHint")
        hint = self.hint_label
        layout.addWidget(hint)

        self.list = QListWidget()
        self.list.setObjectName("InstanceList")
        self.list.setItemDelegate(InstanceDelegate(self.list))
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setMouseTracking(True)
        self.list.setFrameShape(QListWidget.NoFrame)
        self.list.currentItemChanged.connect(self._on_current_changed)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self.list, 1)

        self.add_button = QPushButton(i18n.t("side.add"))
        self.add_button.setObjectName("AddButton")
        self.add_button.setCursor(Qt.PointingHandCursor)
        self.add_button.clicked.connect(self.add_requested.emit)
        layout.addWidget(self.add_button)

    # ------------------------------------------------------------------ 数据
    _GROUPS = (("running", "side.running"), ("crashed", "side.crashed"), ("stopped", "side.stopped"))

    @staticmethod
    def _group_of(status: str) -> str:
        if status in ("running", "starting", "stopping"):
            return "running"
        if status == "crashed":
            return "crashed"
        return "stopped"

    def set_instances(self, items: list[dict]) -> None:
        self._items = items
        ids = [it["id"] for it in items]
        self.count_label.setText(str(len(items)))
        sig = tuple((it["id"], self._group_of(it.get("status", "stopped"))) for it in items)

        if sig != getattr(self, "_sig", None):
            self._ids = ids
            self._sig = sig
            buckets: dict[str, list[dict]] = {"running": [], "crashed": [], "stopped": []}
            for it in items:
                buckets[self._group_of(it.get("status", "stopped"))].append(it)
            self._rows: dict[str, int] = {}
            self.list.blockSignals(True)
            self.list.clear()
            for key, label in self._GROUPS:
                group = buckets[key]
                if not group:
                    continue
                head = QListWidgetItem()
                head.setData(Qt.UserRole, {"header": f"{i18n.t(label)} · {len(group)}"})
                head.setFlags(Qt.NoItemFlags)
                head.setSizeHint(QSize(0, 30))
                self.list.addItem(head)
                for it in group:
                    item = QListWidgetItem()
                    item.setData(Qt.UserRole, it)
                    item.setSizeHint(QSize(0, 66))
                    self.list.addItem(item)
                    self._rows[it["id"]] = self.list.count() - 1
            if self._current in self._rows:
                self.list.setCurrentRow(self._rows[self._current])
            self.list.blockSignals(False)
        else:
            for row in range(self.list.count()):
                item = self.list.item(row)
                data = item.data(Qt.UserRole) or {} if item else {}
                iid = data.get("id")
                if not iid:
                    continue
                for it in items:
                    if it["id"] == iid:
                        item.setData(Qt.UserRole, it)
                        break
            self.list.viewport().update()

        if self._current is None and ids:
            self.select(ids[0])

    def retranslate(self) -> None:
        self.title_label.setText(i18n.t("side.title"))
        self.hint_label.setText(i18n.t("side.hint"))
        self.add_button.setText(i18n.t("side.add"))
        self._sig = None
        self.set_instances(self._items) if hasattr(self, "_items") else None

    def select(self, instance_id: str) -> None:
        """程序里切换实例时同步高亮（阻断信号，避免再触发一次选中）。"""
        self._current = instance_id
        row = getattr(self, "_rows", {}).get(instance_id)
        if row is None:
            return
        if self.list.currentRow() != row:
            self.list.blockSignals(True)
            self.list.setCurrentRow(row)
            self.list.blockSignals(False)

    def refresh_theme(self) -> None:
        self.list.viewport().update()

    def selected_id(self) -> str | None:
        return self._current

    def _on_current_changed(self, current: QListWidgetItem | None, previous: QListWidgetItem | None) -> None:
        if current is None:
            return
        data = current.data(Qt.UserRole) or {}
        iid = data.get("id")
        if not iid:
            return
        if iid != self._current:
            self._current = iid
            self.instance_selected.emit(iid)

    def _on_context_menu(self, pos) -> None:
        item = self.list.itemAt(pos)
        if not item:
            return
        data = item.data(Qt.UserRole) or {}
        iid = data.get("id")
        status = data.get("status", "stopped")
        menu = QMenu(self)
        if status in ("running", "starting"):
            menu.addAction(i18n.tr("停止"), lambda: self.context_action.emit("stop", iid))
            menu.addAction(i18n.tr("重启"), lambda: self.context_action.emit("restart", iid))
        else:
            menu.addAction(i18n.tr("启动"), lambda: self.context_action.emit("start", iid))
        menu.addSeparator()
        menu.addAction(i18n.tr("打开服务端目录"), lambda: self.context_action.emit("open_folder", iid))
        menu.addAction(i18n.tr("编辑实例"), lambda: self.context_action.emit("edit", iid))
        menu.addSeparator()
        menu.addAction(i18n.tr("从列表移除"), lambda: self.context_action.emit("remove", iid))
        menu.exec(self.list.viewport().mapToGlobal(pos))