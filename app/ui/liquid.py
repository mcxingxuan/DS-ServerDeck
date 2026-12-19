"""液态玻璃背景。

缓慢漂移的柔光色团 + 半透明玻璃表面。只负责画，不处理交互；
由 MainWindow 放在内容层最底下，上面的侧栏 / 卡片 / 表格都是半透明表面，
于是色团会在它们下面缓慢流动，看起来像隔着磨砂玻璃。

层次：底色 → 8 颗椭圆柔光团（Plus 叠加，交汇处自然融合）→ 斜向焦散高光带
→ 顶部薄高光 → 四角暗角。
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QRadialGradient
from PySide6.QtWidgets import QWidget

from . import theme

# 颜色序号, 中心 x/y 比例, 半径比例, 扁率, 漂移幅度, 相位, 强度
_BLOBS = (
    (0, 0.20, 0.14, 0.46, 0.70, 0.10, 0.0, 1.00),
    (1, 0.72, 0.08, 0.40, 0.62, 0.11, 1.7, 0.92),
    (2, 0.90, 0.78, 0.36, 0.66, 0.09, 3.1, 0.72),
    (0, 0.12, 0.86, 0.34, 0.64, 0.08, 4.4, 0.66),
    (1, 0.52, 0.46, 0.26, 0.86, 0.13, 5.6, 0.50),
    (2, 0.66, 0.26, 0.22, 0.84, 0.15, 2.4, 0.44),
    (0, 0.36, 0.72, 0.24, 0.80, 0.12, 0.9, 0.40),
    (1, 0.86, 0.40, 0.20, 0.88, 0.14, 3.8, 0.34),
)


class LiquidBackdrop(QWidget):
    """动画背景；关闭液态效果时退化为静态渐变。"""

    FRAME_MS = 40  # 25 fps

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("LiquidBackdrop")
        # 注意：这是内容层的父控件，绝不能设 WA_TransparentForMouseEvents，
        # 否则会连带子控件一起收不到鼠标事件（按钮全部点不动）。
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setAutoFillBackground(False)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(self.FRAME_MS)
        self._timer.timeout.connect(self._tick)

    # ------------------------------------------------------------------ 控制
    def refresh(self) -> None:
        self._sync_timer()
        self.update()

    def _sync_timer(self) -> None:
        if theme.liquid_enabled() and self.isVisible():
            if not self._timer.isActive():
                self._timer.start()
        elif self._timer.isActive():
            self._timer.stop()

    def _tick(self) -> None:
        if not theme.liquid_enabled():
            self._timer.stop()
            return
        self._phase += 0.055
        self.update()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._timer.stop()

    # ------------------------------------------------------------------ 绘制
    def paintEvent(self, event) -> None:  # noqa: N802
        p = theme.current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        if rect.width() <= 0 or rect.height() <= 0:
            return
        painter.fillRect(rect, QColor(p.bg))

        if not theme.liquid_enabled():
            painter.end()
            return

        w, h = float(rect.width()), float(rect.height())
        span = max(w, h)
        colors = (p.accent, p.accent2, p.amber)
        move = self._phase

        # 底色斜向渐变：避免整块死黑
        base = QLinearGradient(0, 0, w, h)
        base.setColorAt(0.0, QColor(p.bg).lighter(112 if p.dark else 104))
        base.setColorAt(1.0, QColor(p.bg).darker(108 if p.dark else 102))
        painter.fillRect(rect, base)

        # 色团
        painter.setPen(Qt.NoPen)
        painter.setCompositionMode(
            QPainter.CompositionMode_Plus if p.dark else QPainter.CompositionMode_SourceOver
        )
        for idx, cx, cy, rad, flat, amp, phase, weight in _BLOBS:
            x = (cx + amp * math.sin(move * 0.55 + phase)) * w
            y = (cy + amp * 0.8 * math.cos(move * 0.42 + phase * 1.25)) * h
            radius = rad * span
            color = QColor(colors[idx % len(colors)])
            alpha = (96 if p.dark else 70) * weight
            color.setAlpha(int(max(0, min(255, alpha))))

            grad = QRadialGradient(QPointF(0, 0), radius)
            grad.setColorAt(0.0, color)
            mid = QColor(color)
            mid.setAlpha(int(color.alpha() * 0.45))
            grad.setColorAt(0.5, mid)
            far = QColor(color)
            far.setAlpha(int(color.alpha() * 0.12))
            grad.setColorAt(0.8, far)
            clear = QColor(color)
            clear.setAlpha(0)
            grad.setColorAt(1.0, clear)

            painter.save()
            painter.translate(x, y)
            painter.rotate(math.degrees(move * 0.18 + phase))
            painter.scale(1.0, flat)
            painter.setBrush(grad)
            painter.drawEllipse(QPointF(0, 0), radius, radius)
            painter.restore()

        # 斜向流动高光带
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        band_x = (0.5 + 0.55 * math.sin(move * 0.33)) * w
        band = QLinearGradient(band_x - w * 0.55, 0, band_x + w * 0.55, h)
        glow = QColor(colors[1] if p.dark else colors[0])
        glow.setAlpha(24 if p.dark else 20)
        band.setColorAt(0.0, QColor(255, 255, 255, 0))
        band.setColorAt(0.45, glow)
        band.setColorAt(0.55, QColor(255, 255, 255, 14 if p.dark else 28))
        band.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setBrush(band)
        painter.drawRect(rect)

        # 顶部薄高光，玻璃面有厚度
        sheen = QLinearGradient(0, 0, 0, h * 0.55)
        sheen.setColorAt(0.0, QColor(255, 255, 255, 16 if p.dark else 36))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setBrush(sheen)
        painter.drawRect(rect)

        # 四角压暗
        vignette = QRadialGradient(QPointF(w * 0.5, h * 0.45), max(w, h) * 0.8)
        vignette.setColorAt(0.55, QColor(0, 0, 0, 0))
        vignette.setColorAt(1.0, QColor(0, 0, 0, 60 if p.dark else 18))
        painter.setBrush(vignette)
        painter.drawRect(rect)
        painter.end()