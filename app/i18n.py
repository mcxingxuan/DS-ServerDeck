"""中英文双语：整界面文案翻译。

用法分两类：
1. `t("nav.add")` —— 少量结构化、可复用的键（导航、侧栏、标签页等）。
2. `tr("添加服务端")` —— 直接把中文原文翻成英文，查不到时原样返回。

界面上的静态控件由 `localize_tree()` 统一翻译（切换语言时再跑一遍即可），
运行期动态改写的文本用 `set_text()` 保证「中文原文」可回溯，切回中文不会串味。
"""
from __future__ import annotations

import re

from .i18n_table import EN as _EN

LANG = "zh"

# ---------------------------------------------------------------- 结构化键
_KEYS: dict[str, tuple[str, str]] = {
    "nav.add": ("添加服务端", "Add server"),
    "nav.bot": ("BOT 连接", "Bot"),
    "nav.help": ("帮助", "Help"),
    "nav.more": ("更多", "More"),
    "nav.theme": ("主题", "Theme"),
    "nav.lang": ("EN", "ZH"),
    "nav.settings": ("设置…", "Settings…"),
    "nav.about": ("说明", "About"),
    "nav.terms": ("用户协议", "Terms"),
    "nav.quit": ("退出", "Quit"),
    "nav.help_tip": ("打开在线帮助文档（F1）", "Open the online help (F1)"),
    "side.title": ("服务端实例", "Servers"),
    "side.hint": ("左键切换 · 右键启动/停止", "Click to switch · right-click to start or stop"),
    "side.add": ("＋  添加服务端", "＋  Add server"),
    "side.running": ("运行中", "Running"),
    "side.crashed": ("异常", "Crashed"),
    "side.stopped": ("已停止", "Stopped"),
    "empty.title": ("还没有服务端实例", "No servers yet"),
    "empty.text": (
        "已有的服务端目录可以直接加进来，软件原地使用、不复制文件。\n"
        "点下面的按钮新建，或者把服务端文件夹 / jar 直接拖进窗口。",
        "An existing server folder can be added as it is — nothing is copied.\n"
        "Create one below, or drag a server folder or jar into the window.",
    ),
    "empty.button": ("添加服务端目录", "Add server folder"),
    "tab.overview": ("概览", "Overview"),
    "tab.console": ("控制台", "Console"),
    "tab.manage": ("管理", "Manage"),
    "tab.plugins": ("插件", "Plugins"),
    "tab.settings": ("设置", "Settings"),
    "status.api_off": ("控制服务：未启动", "Control API: stopped"),
    "status.bot": ("机器人：", "Bots: "),
}

_tpl_cache: list[tuple[re.Pattern, str]] | None = None


def _templates() -> list[tuple[re.Pattern, str]]:
    """把带占位符的中文模板编译成正则，用来匹配运行期拼好的句子。"""
    global _tpl_cache
    if _tpl_cache is not None:
        return _tpl_cache
    out: list[tuple[re.Pattern, str]] = []
    for zh, en in _EN.items():
        if "{" not in zh:
            continue
        parts = re.split(r"\{[^{}]*\}", zh)
        rx = "(.+?)".join(re.escape(p) for p in parts)
        try:
            out.append((re.compile("^" + rx + "$", re.S), en))
        except re.error:
            continue
    out.sort(key=lambda item: len(item[0].pattern), reverse=True)
    _tpl_cache = out
    return out


def t(key: str) -> str:
    pair = _KEYS.get(key)
    if not pair:
        return key
    return pair[1] if LANG == "en" else pair[0]


def tr(text: str) -> str:
    """把中文原文翻成当前语言；已是目标语言或查不到时原样返回。"""
    if LANG != "en" or not text:
        return text
    hit = _EN.get(text)
    if hit is not None:
        return hit
    for rx, en in _templates():
        m = rx.match(text)
        if not m:
            continue
        try:
            return en.format(*m.groups())
        except (IndexError, KeyError, ValueError):
            continue
    return text


def tf(template: str, *args) -> str:
    """带占位符的翻译：tf("共 {0} 个", 5) → "5 total"。"""
    text = tr(template)
    try:
        return text.format(*args)
    except (IndexError, KeyError, ValueError):
        try:
            return template.format(*args)
        except Exception:  # noqa: BLE001
            return text


def current_lang() -> str:
    return LANG


def set_lang(code: str) -> None:
    global LANG
    LANG = "en" if str(code).lower().startswith("en") else "zh"


def en() -> bool:
    return LANG == "en"


# ---------------------------------------------------------------- 动态文本
_MARK_SRC = "_i18n_src"
_MARK_OUT = "_i18n_out"


def set_text(widget, zh_text: str) -> None:
    """写入文本，同时记住中文原文，切换语言后能正确还原。"""
    if widget is None:
        return
    widget.setProperty(_MARK_SRC, zh_text)
    out = tr(zh_text)
    widget.setProperty(_MARK_OUT, out)
    widget.setText(out)


def set_tip(widget, zh_text: str) -> None:
    if widget is None:
        return
    widget.setProperty(_MARK_SRC + "_tip", zh_text)
    widget.setToolTip(tr(zh_text))


# ---------------------------------------------------------------- 静态树翻译
def _apply(widget, getter, setter, mark: str = "") -> None:
    if widget.property("noi18n"):   # 文案由代码按当前语言拼好的控件，别被自动翻译覆盖
        return
    try:
        cur = getter()
    except RuntimeError:  # 控件已销毁
        return
    if not cur:
        return
    key_src = _MARK_SRC + mark
    key_out = _MARK_OUT + mark
    src = widget.property(key_src)
    out = widget.property(key_out)
    if src is None or cur != out:
        src = cur
        widget.setProperty(key_src, src)
    new = tr(src)
    if new != cur:
        setter(new)
    widget.setProperty(key_out, new)


def localize_tree(root) -> None:
    """递归翻译一个控件树里的静态文案（按钮、标签、勾选框、标签页、表头…）。"""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QAbstractButton, QComboBox, QGroupBox, QLabel, QLineEdit, QMenu,
        QDialog, QPlainTextEdit, QTabWidget, QTableWidget, QWidget,
    )

    if root is None:
        return

    stack = [root]
    while stack:
        w = stack.pop()
        if isinstance(w, QWidget):
            stack.extend(w.findChildren(QWidget, options=Qt.FindDirectChildrenOnly))

        if isinstance(w, QGroupBox):
            _apply(w, w.title, w.setTitle)
        elif isinstance(w, QAbstractButton):
            _apply(w, w.text, w.setText)

        if isinstance(w, QLabel):
            _apply(w, w.text, w.setText)

        if isinstance(w, (QLineEdit, QPlainTextEdit)) and w.placeholderText():
            _apply(w, w.placeholderText, w.setPlaceholderText, "_ph")

        if w.toolTip():
            _apply(w, w.toolTip, w.setToolTip, "_tip")

        if isinstance(w, QComboBox) and w.count():
            src = w.property(_MARK_SRC + "_items")
            out = w.property(_MARK_OUT + "_items")
            items = [w.itemText(i) for i in range(w.count())]
            if src is None or items != list(out or []):
                src = items
                w.setProperty(_MARK_SRC + "_items", src)
            new_items = [tr(x) for x in src]
            for i, text in enumerate(new_items):
                if items[i] != text:
                    w.setItemText(i, text)
            w.setProperty(_MARK_OUT + "_items", new_items)

        if isinstance(w, QTabWidget) and w.count():
            src = w.property(_MARK_SRC + "_tabs")
            out = w.property(_MARK_OUT + "_tabs")
            items = [w.tabText(i) for i in range(w.count())]
            if src is None or items != list(out or []):
                src = items
                w.setProperty(_MARK_SRC + "_tabs", src)
            new_items = [tr(x) for x in src]
            for i, text in enumerate(new_items):
                if items[i] != text:
                    w.setTabText(i, text)
            w.setProperty(_MARK_OUT + "_tabs", new_items)

        if isinstance(w, QTableWidget) and w.columnCount():
            src = w.property(_MARK_SRC + "_hdr")
            out = w.property(_MARK_OUT + "_hdr")
            items = [w.horizontalHeaderItem(i).text() if w.horizontalHeaderItem(i) else ""
                     for i in range(w.columnCount())]
            if src is None or items != list(out or []):
                src = items
                w.setProperty(_MARK_SRC + "_hdr", src)
            new_items = [tr(x) for x in src]
            for i, text in enumerate(new_items):
                item = w.horizontalHeaderItem(i)
                if item is not None and item.text() != text:
                    item.setText(text)
            w.setProperty(_MARK_OUT + "_hdr", new_items)

        if isinstance(w, QDialog) and w.windowTitle():
            _apply(w, w.windowTitle, w.setWindowTitle, "_title")

        if isinstance(w, QMenu):
            localize_menu(w)


def localize_menu(menu) -> None:
    for act in menu.actions():
        if act.isSeparator():
            continue
        _apply(act, act.text, act.setText)


def install_messagebox_hook() -> None:
    """让 QMessageBox / QInputDialog 的标题与正文也走翻译。"""
    from PySide6.QtWidgets import QInputDialog, QMessageBox

    if getattr(QMessageBox, "_i18n_hooked", False):
        return

    orig = {name: getattr(QMessageBox, name)
            for name in ("information", "warning", "critical", "question")}

    def make(name):
        def inner(parent, title, text, *args, **kwargs):
            return orig[name](parent, tr(title), tr(text), *args, **kwargs)

        return staticmethod(inner)

    for name in orig:
        setattr(QMessageBox, name, make(name))

    _about = QMessageBox.about

    def about(parent, title, text):
        return _about(parent, tr(title), tr(text))

    QMessageBox.about = staticmethod(about)

    _get_text = QInputDialog.getText

    def get_text(parent, title, label, *args, **kwargs):
        return _get_text(parent, tr(title), tr(label), *args, **kwargs)

    QInputDialog.getText = staticmethod(get_text)
    QMessageBox._i18n_hooked = True


class I18nDialog:
    """弹窗基类：显示前把整棵树翻一遍。"""

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        localize_tree(self)
        try:  # 淡入，让弹窗不是硬弹出来
            from .ui.anim import fade_window

            fade_window(self, 150)
        except Exception:  # noqa: BLE001 - 动画失败绝不影响弹窗
            pass
