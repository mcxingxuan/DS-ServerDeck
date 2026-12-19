"""主题系统：调色板、QSS 生成、运行时切换。

新增主题只需往 THEMES 里加一个 Palette；界面里的自绘控件统一通过
theme.current() 取色，切换后调用 apply_theme() 即可整体换肤。
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class Palette:
    key: str
    label: str
    hint: str
    dark: bool
    bg: str
    panel: str
    panel2: str
    panel3: str
    line: str
    text: str
    muted: str
    accent: str
    accent2: str
    on_accent: str
    amber: str
    red: str
    console_bg: str
    console_text: str
    selection: str
    sidebar_sel: str
    scroll: str
    input_bg: str

    @property
    def swatches(self) -> tuple[str, ...]:
        """给主题预览卡用的色板缩略。"""
        return (self.bg, self.panel2, self.accent, self.accent2, self.amber)


THEMES: dict[str, Palette] = {
    "dsc": Palette(
        key="dsc", label="深空紫", hint="Dazzling Shadow 品牌主题：深空蓝紫 + 霓虹渐变",
        dark=True,
        bg="#0a0e19", panel="#111728", panel2="#161e33", panel3="#1d2742",
        line="#26314f", text="#e9eeff", muted="#8b95b8",
        accent="#7aa2ff", accent2="#c084fc", on_accent="#0a0d18",
        amber="#f0b35b", red="#ff7a8a",
        console_bg="#060911", console_text="#c7d2ee",
        selection="#1c2a4a", sidebar_sel="#18223c", scroll="#2c3a5c",
        input_bg="#0e1424",
    ),
    "jade": Palette(
        key="jade", label="暗夜翠", hint="沉稳的墨绿控制台，长时间盯日志更舒服",
        dark=True,
        bg="#0d1014", panel="#141920", panel2="#1a212a", panel3="#202935",
        line="#25303c", text="#e7edf5", muted="#8b97a6",
        accent="#4cc38a", accent2="#58c7c0", on_accent="#06130d",
        amber="#e5a54b", red="#e0605e",
        console_bg="#070a0e", console_text="#c9d5e2",
        selection="#23303c", sidebar_sel="#1e2a35", scroll="#2d3947",
        input_bg="#10151b",
    ),
    "light": Palette(
        key="light", label="晨雾浅色", hint="白天或投屏时使用，浅色界面配深色控制台",
        dark=False,
        bg="#f3f6fc", panel="#ffffff", panel2="#edf2fa", panel3="#e3eaf6",
        line="#d3dcea", text="#16203a", muted="#64708a",
        accent="#3f6fd8", accent2="#8b5cf6", on_accent="#ffffff",
        amber="#b06f14", red="#d64550",
        console_bg="#0e1422", console_text="#cfd8ea",
        selection="#dbe6fb", sidebar_sel="#e7eefc", scroll="#b7c5da",
        input_bg="#f7f9fd",
    ),
    "dusk": Palette(
        key="dusk", label="暮色青", hint="深青 + 薄荷色高亮，安静克制的夜间主题",
        dark=True,
        bg="#08120f", panel="#0d1a17", panel2="#122320", panel3="#172e29",
        line="#1f3a34", text="#e6f5f1", muted="#86a49c",
        accent="#5eead4", accent2="#7dd3fc", on_accent="#04211b",
        amber="#f3c969", red="#f87171",
        console_bg="#050d0b", console_text="#c8e6df",
        selection="#14332c", sidebar_sel="#123029", scroll="#295047",
        input_bg="#0a1714",
    ),
}

DEFAULT_THEME = "dsc"
_current: Palette = THEMES[DEFAULT_THEME]
_liquid = True

STATUS_LABELS = {
    "running": "运行中",
    "starting": "启动中",
    "stopping": "停止中",
    "crashed": "已崩溃",
    "stopped": "已停止",
}


def current() -> Palette:
    return _current


def set_current(key: str) -> Palette:
    global _current
    _current = THEMES.get(key, THEMES[DEFAULT_THEME])
    return _current


def liquid_enabled() -> bool:
    return _liquid


def set_liquid(enabled: bool) -> None:
    """开关液态玻璃效果：只影响 QSS 的透明表面，不改布局。"""
    global _liquid
    _liquid = bool(enabled)


def status_color(status: str) -> str:
    p = _current
    return {
        "running": p.accent,
        "starting": p.amber,
        "stopping": p.amber,
        "crashed": p.red,
        "stopped": p.muted,
    }.get(status, p.muted)


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def build_qss(p: Palette) -> str:
    accent_soft = _rgba(p.accent, 0.16)
    amber_soft = _rgba(p.amber, 0.16)
    red_soft = _rgba(p.red, 0.16)
    accent_disabled = _rgba(p.accent, 0.18)
    accent_border = _rgba(p.accent, 0.4)
    row_alt = _rgba(p.text, 0.025) if p.dark else _rgba(p.text, 0.035)
    glass = _liquid
    surf = _rgba(p.panel, 0.64) if glass else p.panel
    surf2 = _rgba(p.panel2, 0.68) if glass else p.panel2
    surf3 = _rgba(p.panel3, 0.72) if glass else p.panel3
    edge = _rgba(p.line, 0.85) if glass else p.line
    sheen = _rgba(p.text, 0.14)
    console_surf = _rgba(p.console_bg, 0.86) if glass else p.console_bg
    input_surf = _rgba(p.input_bg, 0.70) if glass else p.input_bg

    g_liquid = "" if not glass else f"""
QWidget#LiquidRoot {{ background: transparent; }}
QSplitter {{ background: transparent; }}
QStackedWidget#ContentStack {{ background: transparent; }}
QWidget#InstanceView {{ background: transparent; }}
#Sidebar {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 {_rgba(p.panel, 0.66)}, stop:1 {_rgba(p.bg, 0.42)});
    border-right: 1px solid {edge};
}}
QFrame#HeaderBar {{ background: transparent; border-bottom: 1px solid {edge}; }}
QFrame#Card, QFrame#ThemeCard {{
    background: {surf};
    border: 1px solid {edge};
    border-top-color: {sheen};
}}
QFrame#LiveCard {{
    background: {surf};
    border: 1px solid {edge};
    border-top-color: {sheen};
    border-radius: 14px;
}}
#ActionBar {{
    background: {_rgba(p.panel, 0.55)};
    border-bottom: 1px solid {p.line};
}}
QPushButton#ActionChip {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 12px;
    color: {p.text};
}}
QPushButton#ActionChip:hover {{
    background: {surf2};
    border-color: {_rgba(p.accent, 0.45)};
}}
QPushButton#ActionChip:checked {{
    background: {_rgba(p.accent, 0.22)};
    border-color: {_rgba(p.accent, 0.7)};
    color: {p.text};
}}
QPushButton#ThemeChip {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 9px;
    color: {p.muted};
}}
QPushButton#ThemeChip:hover {{
    background: {surf2};
    border-color: {_rgba(p.accent, 0.4)};
    color: {p.text};
}}
QPushButton#ThemeChip:checked {{
    background: {_rgba(p.accent, 0.20)};
    border-color: {_rgba(p.accent, 0.75)};
    color: {p.text};
}}
QPushButton#VersionChip {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 9px;
    color: {p.muted};
}}
QPushButton#VersionChip:hover {{
    background: {surf2};
    border-color: {_rgba(p.accent, 0.4)};
    color: {p.text};
}}
QFrame#AppearanceGroup {{
    background: {_rgba(p.panel, 0.7)};
    border: 1px solid {p.line};
    border-radius: 12px;
}}
QToolButton#ThemeCard {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 3px 10px;
    color: {p.text};
}}
QToolButton#ThemeCard:hover {{
    background: {surf2};
    border-color: {_rgba(p.accent, 0.45)};
}}
QToolButton#ThemeCard:checked {{
    background: {_rgba(p.accent, 0.20)};
    border-color: {_rgba(p.accent, 0.75)};
}}
QFrame#ActionSep {{
    background: {p.line};
    border: none;
    margin: 8px 4px;
}}
QPushButton {{ background: {surf2}; border: 1px solid {edge}; }}
QPushButton:hover {{ background: {surf3}; border-color: {_rgba(p.accent, 0.55)}; }}
QPushButton[kind="ghost"] {{ background: transparent; }}
QPushButton[kind="ghost"]:hover {{ background: {surf2}; }}
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
    background: {input_surf};
}}
QPlainTextEdit#Console {{ background: {console_surf}; }}
QPlainTextEdit#LogTail {{ background: {console_surf}; }}
QTableWidget {{ background: {_rgba(p.panel, 0.74)}; border: 1px solid {edge}; }}
QHeaderView::section {{ background: {surf2}; }}
QTabWidget::pane {{ border-top: 1px solid {edge}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {_rgba(p.text, 0.18)}; border-radius: 5px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: {_rgba(p.accent, 0.55)}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QStatusBar {{ background: {_rgba(p.panel, 0.70)}; border-top: 1px solid {edge}; }}
QMenu {{ background: {_rgba(p.panel2, 0.94)}; }}
"""

    return f"""
* {{ outline: none; }}

QMainWindow, QDialog {{
    background: {p.bg};
    color: {p.text};
}}
QWidget {{
    color: {p.text};
    font-family: "Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QMenuBar {{ background: {p.bg}; border-bottom: 1px solid {p.line}; padding: 2px; }}
QMenuBar::item {{ color: {p.text}; padding: 5px 10px; border-radius: 6px; background: transparent; }}
QMenuBar::item:selected {{ background: {p.panel3}; color: {p.text}; }}
QMenuBar::item:pressed {{ background: {p.accent}; color: {p.on_accent}; }}
QMenu {{ background: {p.panel2}; border: 1px solid {p.line}; padding: 6px; border-radius: 8px; }}
QMenu::item {{ color: {p.text}; padding: 7px 26px 7px 14px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p.panel3}; color: {p.text}; }}
QMenu::item:disabled {{ color: {p.muted}; }}
QMenu::separator {{ height: 1px; background: {p.line}; margin: 6px 8px; }}
QMenu::indicator {{ width: 14px; height: 14px; margin-left: 6px; }}

QToolTip {{
    background: {p.panel3}; color: {p.text}; border: 1px solid {p.line};
    padding: 6px 8px; border-radius: 6px;
}}

#Sidebar {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 {p.panel}, stop:1 {p.bg});
    border-right: 1px solid {p.line};
}}
#SidebarTitle {{ font-size: 13px; font-weight: 700; color: {p.text}; letter-spacing: 1px; }}
#SidebarCount {{ color: {p.muted}; font-size: 12px; }}
#SidebarHint {{ color: {p.muted}; font-size: 11.5px; }}

QListWidget#InstanceList {{
    background: transparent; border: 0; padding: 4px 4px 8px 4px;
}}
QListWidget#InstanceList::item {{ border: 0; }}

QPushButton#PickChip {{
    background: {_rgba(p.panel2, 0.50)};
    border: 1px solid {_rgba(p.scroll, 0.35)};
    border-radius: 8px;
    padding: 6px 10px;
    color: {p.text};
}}
QPushButton#PickChip:hover {{
    background: {surf2};
    border-color: {_rgba(p.accent, 0.60)};
}}
QPushButton#PickChip:checked {{
    background: {_rgba(p.accent, 0.22)};
    border-color: {_rgba(p.accent, 0.80)};
}}
QListWidget#PluginResults {{
    background: {_rgba(p.panel, 0.35)};
    border: 1px solid {_rgba(p.scroll, 0.25)};
    border-radius: 10px;
    padding: 4px;
}}
QListWidget#PluginResults::item {{
    padding: 6px 8px;
    border-radius: 8px;
}}
QListWidget#PluginResults::item:selected {{
    background: {_rgba(p.accent, 0.22)};
    color: {p.text};
}}

QPushButton {{
    color: {p.text};
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {_rgba(p.panel3, 0.80)}, stop:0.55 {_rgba(p.panel2, 0.66)},
        stop:1 {_rgba(p.panel, 0.58)});
    border: 1px solid {_rgba(p.scroll, 0.55)};
    border-radius: 9px; padding: 7px 13px;
}}
QPushButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {_rgba(p.accent, 0.30)}, stop:0.5 {_rgba(p.panel3, 0.86)},
        stop:1 {_rgba(p.panel2, 0.78)});
    border-color: {_rgba(p.accent, 0.65)};
}}
QPushButton:pressed {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {_rgba(p.accent, 0.42)}, stop:1 {_rgba(p.panel2, 0.88)});
    border-color: {_rgba(p.accent, 0.85)};
}}
QPushButton:disabled {{ color: {p.muted}; background: {_rgba(p.panel, 0.55)}; border-color: {p.line}; }}
QPushButton[kind="primary"] {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {p.accent2}, stop:0.48 {p.accent}, stop:1 {_rgba(p.accent, 0.82)});
    border: 1px solid {_rgba(p.accent2, 0.75)}; color: {p.on_accent}; font-weight: 600;
}}
QPushButton[kind="primary"]:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {p.accent}, stop:0.48 {p.accent2}, stop:1 {p.accent});
    border-color: {_rgba('#ffffff', 0.45)};
}}
QPushButton[kind="primary"]:disabled {{
    background: {accent_disabled}; border-color: {accent_border}; color: {p.muted};
}}
QPushButton[kind="danger"] {{
    background: {red_soft}; border-color: {_rgba(p.red, 0.45)}; color: {p.red};
}}
QPushButton[kind="danger"]:hover {{ background: {_rgba(p.red, 0.26)}; }}
QPushButton[kind="ghost"] {{ background: transparent; border-color: {_rgba(p.scroll, 0.45)}; }}
QPushButton[kind="ghost"]:hover {{ background: {_rgba(p.panel3, 0.55)}; border-color: {_rgba(p.accent, 0.5)}; }}
QPushButton#AddButton {{
    background: {p.panel2}; border: 1px dashed {p.scroll}; color: {p.text};
    padding: 10px; border-radius: 10px; font-weight: 600;
}}
QPushButton#AddButton:hover {{ border-color: {p.accent}; color: {p.accent}; }}

QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
    background: {p.input_bg}; border: 1px solid {p.line}; border-radius: 8px;
    padding: 7px 9px; selection-background-color: {p.selection};
    placeholder-text-color: {p.muted};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border-color: {p.accent}; }}
QComboBox QAbstractItemView {{
    background: {p.panel2}; border: 1px solid {p.line}; selection-background-color: {p.selection};
}}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border: 1px solid {p.scroll}; border-radius: 4px;
    background: {p.input_bg};
}}
QCheckBox::indicator:hover {{ border-color: {p.accent}; }}
QCheckBox::indicator:checked {{ background: {p.accent}; border-color: {p.accent}; }}
QSpinBox::up-button, QSpinBox::down-button {{
    width: 18px; border: 0; background: transparent; margin: 2px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {p.panel3}; border-radius: 3px; }}

QTabWidget::pane {{ border: 0; border-top: 1px solid {p.line}; top: 0px; }}
QTabBar::tab {{
    background: transparent; color: {p.muted}; padding: 9px 16px; margin-right: 4px;
    border: 0; border-bottom: 2px solid transparent; font-size: 13px;
}}
QTabBar::tab:selected {{ color: {p.text}; border-bottom: 2px solid {p.accent}; font-weight: 600; }}
QTabBar::tab:hover {{ color: {p.text}; }}
QPushButton#TabClose {{
    background: transparent; border: 0; border-radius: 9px;
    padding: 0; margin: 0 4px 0 2px; color: {p.muted}; font-size: 11px;
}}
QPushButton#TabClose:hover {{ background: {_rgba(p.red, 0.22)}; color: {p.red}; }}

QTableWidget {{
    background: {p.panel}; border: 1px solid {p.line}; border-radius: 10px;
    gridline-color: transparent; selection-background-color: {p.selection};
    alternate-background-color: {row_alt};
}}
QTableWidget::item {{ padding: 4px 6px; border-bottom: 1px solid {_rgba(p.line, 0.6)}; }}
QHeaderView::section {{
    background: {p.panel2}; color: {p.muted}; border: 0; border-bottom: 1px solid {p.line};
    padding: 8px 6px; font-weight: 600;
}}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p.scroll}; border-radius: 5px; min-height: 26px; }}
QScrollBar::handle:vertical:hover {{ background: {p.accent}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p.scroll}; border-radius: 5px; min-width: 26px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

QStatusBar {{ background: {p.panel}; border-top: 1px solid {p.line}; color: {p.muted}; }}
QStatusBar::item {{ border: 0; }}
QStatusBar QLabel {{ color: {p.muted}; }}
QStatusBar QLabel#LinkLabel {{ color: {p.accent}; }}
QFrame#ThemeCard {{
    background: {p.panel};
    border: 1px solid {p.line};
    border-radius: 10px;
}}
QFrame#ThemeCard:hover {{ border-color: {p.accent}; }}
QFrame#ThemeCard[selected="true"] {{
    border: 1px solid {p.accent};
    background: {p.panel2};
}}
QLabel#ApiStatus {{ color: {p.muted}; padding-left: 6px; }}
QLabel#ApiStatus[state="ok"] {{ color: {p.accent}; }}
QLabel#ApiStatus[state="error"] {{ color: {p.red}; }}
QLabel#SysMeter {{
    color: {p.text}; padding: 1px 10px; margin: 0 8px 0 4px;
    background: {p.panel2}; border: 1px solid {p.line}; border-radius: 9px;
}}
QLabel#SysMeter:hover {{ border-color: {p.accent}; color: {p.accent}; }}

#HeaderBar {{ background: {p.bg}; border-bottom: 1px solid {p.line}; }}
#InstanceTitle {{ font-size: 21px; font-weight: 700; color: {p.text}; }}
#PathLabel {{ color: {p.muted}; font-size: 12px; }}

QLabel#Badge {{
    background: {p.panel3}; color: {p.text}; border-radius: 11px; padding: 4px 11px;
    font-size: 12px; font-weight: 600;
}}
QLabel#Badge[status="running"] {{ background: {accent_soft}; color: {p.accent}; }}
QLabel#Badge[status="starting"], QLabel#Badge[status="stopping"] {{ background: {amber_soft}; color: {p.amber}; }}
QLabel#Badge[status="crashed"] {{ background: {red_soft}; color: {p.red}; }}
QLabel#Badge[status="stopped"] {{ background: {p.panel3}; color: {p.muted}; }}

QFrame#Card {{
    background: {p.panel}; border: 1px solid {p.line}; border-radius: 12px;
}}
QFrame#LiveCard {{
    background: {p.panel}; border: 1px solid {p.line}; border-radius: 12px;
}}
QLabel#CardTitle {{ color: {p.muted}; font-size: 11.5px; }}
QLabel#CardValue {{ font-size: 19px; font-weight: 700; color: {p.text}; }}
QLabel#CardSub {{ color: {p.muted}; font-size: 11.5px; }}

QPlainTextEdit#Console {{
    background: {p.console_bg}; border: 1px solid {p.line}; border-radius: 10px;
    color: {p.console_text}; padding: 8px; font-size: 12px;
}}
QPlainTextEdit#LogTail {{
    background: {p.console_bg}; border: 1px solid {p.line}; border-radius: 8px;
    color: {p.console_text}; padding: 6px; font-size: 11.5px;
}}
QLabel#EmptyTitle {{ font-size: 22px; font-weight: 700; color: {p.text}; }}
QLabel#EmptyText {{ color: {p.muted}; font-size: 13px; }}
QLabel#SectionTitle {{ font-size: 13px; font-weight: 700; color: {p.text}; }}
QLabel#Muted {{ color: {p.muted}; }}
QLabel#LinkLabel {{ color: {p.accent}; }}
QFrame#ThemeCard {{
    background: {p.panel};
    border: 1px solid {p.line};
    border-radius: 10px;
}}
QFrame#ThemeCard:hover {{ border-color: {p.accent}; }}
QFrame#ThemeCard[selected="true"] {{
    border: 1px solid {p.accent};
    background: {p.panel2};
}}
QGroupBox {{
    border: 1px solid {p.line}; border-radius: 10px; margin-top: 14px; padding: 14px 12px 10px 12px;
    font-weight: 600;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {p.muted}; }}
QSplitter::handle {{ background: {edge}; }}

/* ---- 液态玻璃表面：叠在动态背景上的半透明层 ---- */
{g_liquid}
"""


def apply_theme(app: QApplication, key: str = DEFAULT_THEME) -> Palette:
    p = set_current(key)
    app.setStyle("Fusion")
    app.setStyleSheet(build_qss(p))

    pal = QPalette()
    roles = {
        QPalette.ColorRole.Window: p.bg,
        QPalette.ColorRole.WindowText: p.text,
        QPalette.ColorRole.Base: p.input_bg,
        QPalette.ColorRole.AlternateBase: p.panel2,
        QPalette.ColorRole.Text: p.text,
        QPalette.ColorRole.Button: p.panel2,
        QPalette.ColorRole.ButtonText: p.text,
        QPalette.ColorRole.Highlight: p.accent,
        QPalette.ColorRole.HighlightedText: p.on_accent,
        QPalette.ColorRole.ToolTipBase: p.panel3,
        QPalette.ColorRole.ToolTipText: p.text,
        QPalette.ColorRole.PlaceholderText: p.muted,
        QPalette.ColorRole.Link: p.accent,
    }
    for role, color in roles.items():
        pal.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                 QPalette.ColorRole.ButtonText, QPalette.ColorRole.PlaceholderText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(p.muted))
    app.setPalette(pal)

    font = QFont()
    font.setFamilies(["Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", "Segoe UI"])
    font.setPointSize(10)
    app.setFont(font)
    return p


def mono_font(size: int = 10) -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    font.setPointSize(size)
    font.setStyleHint(QFont.Monospace)
    return font


def app_icon() -> QIcon:
    """程序图标：主题色圆角方块 + 草方块。"""
    p = _current
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(p.panel2))
    painter.setPen(QColor(p.accent))
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(p.accent))
    painter.drawRoundedRect(QRectF(14, 14, 36, 14), 3, 3)
    painter.setBrush(QColor("#6b4a2f"))
    painter.drawRoundedRect(QRectF(14, 30, 36, 20), 3, 3)
    painter.setBrush(QColor(p.accent2))
    painter.drawRect(QRectF(26, 34, 6, 6))
    painter.drawRect(QRectF(36, 40, 6, 5))
    painter.end()
    return QIcon(pix)