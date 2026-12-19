"""通用小部件。"""
from __future__ import annotations

from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from . import theme
from .. import i18n


class Badge(QLabel):
    """状态胶囊。"""

    def __init__(self, status: str = "stopped", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Badge")
        self.setAlignment(Qt.AlignCenter)
        self.set_status(status)

    def set_status(self, status: str, text: str | None = None) -> None:
        self.setProperty("status", status)
        i18n.set_text(self, text or theme.STATUS_LABELS.get(status, status))
        self.style().unpolish(self)
        self.style().polish(self)


class MetricTile(QFrame):
    def __init__(self, title: str, value: str = "—", sub: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(2)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("CardValue")
        self.sub_label = QLabel(sub)
        self.sub_label.setObjectName("CardSub")

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.sub_label)
        layout.addStretch(1)

    def set_value(self, value: str, sub: str | None = None) -> None:
        i18n.set_text(self.value_label, value)
        if sub is not None:
            i18n.set_text(self.sub_label, sub)


class EmptyState(QWidget):
    add_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(10)
        layout.setContentsMargins(40, 40, 40, 40)

        icon = QLabel("⛏")
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(f"font-size: 46px; color: {theme.current().accent};")
        self.icon_label = icon

        self.title_label = QLabel(i18n.t("empty.title"))
        title = self.title_label
        title.setObjectName("EmptyTitle")
        title.setAlignment(Qt.AlignCenter)

        self.text_label = QLabel(i18n.t("empty.text"))
        text = self.text_label
        text.setObjectName("EmptyText")
        text.setAlignment(Qt.AlignCenter)

        self.add_button = QPushButton(i18n.t("empty.button"))
        button = self.add_button
        button.setProperty("kind", "primary")
        button.setFixedWidth(180)
        button.clicked.connect(self.add_requested.emit)

        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addWidget(text)
        layout.addSpacing(8)
        layout.addWidget(button, alignment=Qt.AlignCenter)

    def retranslate(self) -> None:
        self.title_label.setText(i18n.t("empty.title"))
        self.text_label.setText(i18n.t("empty.text"))
        self.add_button.setText(i18n.t("empty.button"))

    def refresh_theme(self) -> None:
        self.icon_label.setStyleSheet(f"font-size: 46px; color: {theme.current().accent};")


HISTORY = 60


class Sparkline(QWidget):
    """一条 0–100 的走势线，CPU 与内存各画一条。"""

    def __init__(self, color_key: str = "accent", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.values: deque[float] = deque([0.0] * HISTORY, maxlen=HISTORY)
        self.color_key = color_key
        self.setMinimumHeight(56)
        self.setMaximumHeight(74)

    def push(self, value: float) -> None:
        self.values.append(max(0.0, min(100.0, float(value))))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        p = theme.current()
        color = QColor(getattr(p, self.color_key, p.accent))
        rect = QRectF(self.rect()).adjusted(1, 4, -1, -4)

        grid = QColor(p.line)
        grid.setAlpha(90)
        painter.setPen(QPen(grid, 1))
        for i in (0.25, 0.5, 0.75):
            y = rect.top() + rect.height() * i
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))

        if not self.values:
            return
        step = rect.width() / max(1, len(self.values) - 1)
        path = QPainterPath()
        for i, value in enumerate(self.values):
            x = rect.left() + step * i
            y = rect.bottom() - rect.height() * (value / 100.0)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        fill = QPainterPath(path)
        fill.lineTo(rect.right(), rect.bottom())
        fill.lineTo(rect.left(), rect.bottom())
        fill.closeSubpath()
        grad = QLinearGradient(0, rect.top(), 0, rect.bottom())
        top = QColor(color)
        top.setAlpha(70)
        bottom = QColor(color)
        bottom.setAlpha(6)
        grad.setColorAt(0, top)
        grad.setColorAt(1, bottom)
        painter.setPen(Qt.NoPen)
        painter.setBrush(grad)
        painter.drawPath(fill)

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(color, 1.6))
        painter.drawPath(path)
