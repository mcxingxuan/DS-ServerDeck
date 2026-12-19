"""界面过渡效果：页面交叉淡出、弹窗浮现、主题切换柔化。

只有三件事，都是「先拍一张旧画面，盖在新画面上淡出」或「窗透明度 0→1」，
不放任何业务逻辑，也不依赖第三方库：

    crossfade_switch(container, switch)   切换页面时交叉淡出
    veil(container, pixmap)               给定旧画面，直接淡出
    fade_window(win)                      弹窗 / 窗口浮现

约束：
- 页面里含 QWebEngineView 时跳过，避免抓图变黑帧；
- 控件不可见、时长 ≤0 时退化成直接切换，绝不让界面卡住；
- 动画对象挂在控件或覆盖层上，随控件一起销毁，不留悬空引用。
"""
from __future__ import annotations

import os

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

DEFAULT_MS = 170
# 录屏时把动画拉长，方便逐帧抓；正常使用保持 1.0
_SCALE = max(0.0, float(os.environ.get("MCSD_ANIM_SCALE", "1") or 1))


def _ms(value: int) -> int:
    return int(value * _SCALE)
_OVERLAY = "SectionName"  # 占位：覆盖层只画位图，不吃 QSS 背景


def has_webview(widget: QWidget) -> bool:
    """页面里是否有 WebEngine 视图（抓图常常是黑的，直接跳过动画）。"""
    for child in widget.findChildren(QWidget):
        if "WebEngineView" in type(child).__name__:
            return True
    return False


def veil(container: QWidget, shot: QPixmap, duration: int = DEFAULT_MS) -> None:
    """把 shot 盖在 container 上淡出，用来看作「旧画面渐变到新画面」。

    实现上用 QTimer 逐帧把旧画面按递减不透明度重新合成（QPainter），不再用
    QGraphicsOpacityEffect：后者在部分显卡驱动 / 液态背景 / 离屏渲染下动画不会
    走完，覆盖层停在半透明，新旧两页就叠在一起（1.1.1 修的就是这个）。这里的
    帧数固定、最后一帧一定把覆盖层删掉，边界上还挂了兜底定时器。
    """
    duration = _ms(duration)
    if shot is None or shot.isNull() or not container.isVisible() or duration <= 0:
        return
    _drop_veil(container)

    overlay = QLabel(container)
    overlay.setAttribute(Qt.WA_TransparentForMouseEvents)
    overlay.setAttribute(Qt.WA_NoSystemBackground)
    overlay.setGeometry(container.rect())
    overlay.setPixmap(shot)
    overlay.show()
    overlay.raise_()
    container._veil = overlay  # type: ignore[attr-defined]

    steps = max(3, min(20, duration // 16))
    interval = max(8, duration // steps)
    state = {"i": 0}

    def finish() -> None:
        timer.stop()
        if getattr(container, "_veil", None) is overlay:
            container._veil = None  # type: ignore[attr-defined]
        overlay.hide()
        overlay.deleteLater()

    def tick() -> None:
        state["i"] += 1
        if state["i"] >= steps or not overlay.isVisible():
            finish()
            return
        alpha = 1.0 - state["i"] / steps
        frame = QPixmap(shot.size())
        frame.fill(Qt.transparent)
        painter = QPainter(frame)
        painter.setOpacity(alpha)
        painter.drawPixmap(0, 0, shot)
        painter.end()
        overlay.setPixmap(frame)

    timer = QTimer(overlay)
    timer.setInterval(interval)
    timer.timeout.connect(tick)
    overlay._fade = timer  # 防止定时器被回收
    timer.start()
    # 兜底：万一定时器被系统挂起（睡眠、远程桌面卡顿），这层也必须消失
    QTimer.singleShot(duration + 400, lambda: (getattr(container, "_veil", None) is overlay
                                               and finish()))


def _drop_veil(container: QWidget) -> None:
    """清掉上一次没走完的覆盖层，避免新旧两层叠在一起。"""
    old = getattr(container, "_veil", None)
    container._veil = None  # type: ignore[attr-defined]
    if old is None:
        return
    try:
        old.hide()
        old.deleteLater()
    except RuntimeError:
        pass


def crossfade_switch(container: QWidget, switch, duration: int = DEFAULT_MS) -> None:
    """执行 switch()，并用切换前的画面做一次交叉淡出。"""
    duration = _ms(duration)
    if not container.isVisible() or duration <= 0 or has_webview(container):
        _drop_veil(container)
        switch()
        return
    try:
        shot = container.grab()
    except RuntimeError:  # 控件正在销毁
        switch()
        return
    switch()
    veil(container, shot, duration)


def fade_window(win: QWidget, duration: int = 150) -> None:
    """窗口透明度 0→1 浮现；已可见或不可见时不重复做。"""
    duration = _ms(duration)
    if not win.isVisible() or duration <= 0:
        return
    anim = QPropertyAnimation(win, b"windowOpacity", win)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.OutCubic)

    def finish() -> None:  # 动画被打断时也别把窗口留在半透明
        win.setWindowOpacity(1.0)

    anim.finished.connect(finish)
    win._fade = anim
    anim.start()