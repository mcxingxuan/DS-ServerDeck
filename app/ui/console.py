"""控制台输出与指令输入。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QLineEdit, QPlainTextEdit, QWidget

from . import theme
from .theme import mono_font


def level_color(line: str) -> str | None:
    p = theme.current()
    if line.startswith("[控制台]"):
        return p.accent2
    if line.startswith("[启动]") or line.startswith("[退出]") or line.startswith("[重启失败]"):
        return p.muted
    upper = line.upper()
    if "ERROR" in upper or "SEVERE" in upper or "FATAL" in upper or "EXCEPTION" in upper:
        return p.red
    if "WARN" in upper:
        return p.amber
    return None


class ConsoleView(QPlainTextEdit):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Console")
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setMaximumBlockCount(8000)
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.setFont(mono_font(9))
        self.setPlaceholderText("服务端控制台输出会显示在这里")

    def append_line(self, line: str) -> None:
        if not line:
            return
        fmt = QTextCharFormat()
        color = level_color(line)
        if color:
            fmt.setForeground(QColor(color))
        else:
            fmt.setForeground(QColor(theme.current().console_text))
        bar = self.verticalScrollBar()
        stick = bar.value() >= bar.maximum() - 6
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(line + "\n", fmt)
        if stick:
            bar.setValue(bar.maximum())

    def append_lines(self, lines: list[str]) -> None:
        bar = self.verticalScrollBar()
        stick = bar.value() >= bar.maximum() - 6
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        for line in lines:
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(level_color(line) or theme.current().console_text))
            cursor.insertText(line + "\n", fmt)
        if stick:
            bar.setValue(bar.maximum())


class CommandInput(QLineEdit):
    submitted = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText("输入指令后回车，例如：say 服务器 5 分钟后重启（不用带 /）")
        self.setFont(mono_font(9.5))
        self.setClearButtonEnabled(True)
        self._history: list[str] = []
        self._cursor = 0
        self.returnPressed.connect(self._on_return)

    def submit(self) -> None:
        self._on_return()

    def _on_return(self) -> None:
        text = self.text().strip()
        if not text:
            return
        if text not in self._history:
            self._history.append(text)
        self._cursor = len(self._history)
        self.clear()
        self.submitted.emit(text)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key_Up and self._history:
            self._cursor = max(0, self._cursor - 1)
            self.setText(self._history[self._cursor])
            return
        if event.key() == Qt.Key_Down and self._history:
            self._cursor = min(len(self._history) - 1, self._cursor + 1)
            self.setText(self._history[self._cursor])
            return
        super().keyPressEvent(event)