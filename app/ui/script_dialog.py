"""启动脚本生成器：按内存 / 版本 / GC 输出 start.sh、start.bat 或单行命令。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSlider, QVBoxLayout,
    QWidget,
)

from .. import i18n
from ..core import library, scriptgen
from .theme import mono_font


class _Chip(QPushButton):
    def __init__(self, text: str, value: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.value = value
        self.setObjectName("ThemeChip")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)


class ScriptDialog(i18n.I18nDialog, QDialog):
    def __init__(self, store=None, instance=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self.instances = list(getattr(store, "instances", []) or [])
        self.target_dir = getattr(instance, "path", "") or ""
        self._instance = instance
        self.setWindowTitle("启动脚本生成器")
        self.resize(1200, 840)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.resize(
                min(1200, int(avail.width() * 0.94)),
                min(840, int(avail.height() * 0.9)),
            )
        self.setMinimumSize(980, 620)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # 横向两栏：左边参数（可滚动），右边生成结果（常驻，不与参数抢竖直空间）
        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 16, 0)
        columns.setSpacing(12)
        outer.addLayout(columns, 1)

        left_area = QScrollArea()
        left_area.setWidgetResizable(True)
        left_area.setFrameShape(QFrame.NoFrame)
        left_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_area.setMinimumWidth(560)
        body = QWidget()
        left_area.setWidget(body)
        columns.addWidget(left_area, 1)

        layout = QVBoxLayout(body)
        layout.setContentsMargins(18, 12, 8, 12)
        layout.setSpacing(8)

        # 选择实例：直接按目录里的核心自动配好
        picker = QHBoxLayout()
        picker.setSpacing(8)
        pick_cap = QLabel("从实例读取")
        pick_cap.setObjectName("Muted")
        self.instance_combo = QComboBox()
        self.instance_combo.addItem("手动填写", "")
        for inst in self.instances:
            self.instance_combo.addItem(inst.name, inst.id)
        picker.addWidget(pick_cap)
        picker.addWidget(self.instance_combo, 1)
        self.reload_btn = QPushButton("重新识别")
        self.reload_btn.clicked.connect(self._apply_current_instance)
        picker.addWidget(self.reload_btn)
        layout.addLayout(picker)

        self.detect_label = QLabel("选一个实例，就会按它目录里的服务端核心自动填好下面的参数")
        self.detect_label.setObjectName("Muted")
        self.detect_label.setWordWrap(True)
        layout.addWidget(self.detect_label)

        # 内存
        head = QHBoxLayout()
        title = QLabel("分配内存")
        title.setObjectName("SectionTitle")
        self.mem_label = QLabel("4 GB")
        self.mem_label.setObjectName("CardValue")
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.mem_label)
        layout.addLayout(head)

        self.mem_slider = QSlider(Qt.Horizontal)
        self.mem_slider.setRange(1, 64)          # 0.5G 步进
        self.mem_slider.setValue(8)              # 4 GB
        self.mem_slider.valueChanged.connect(self._on_memory)
        layout.addWidget(self.mem_slider)

        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.mem_chips: list[_Chip] = []
        for gb in (4, 8, 12, 16, 24, 32):
            chip = _Chip(f"{gb} G", str(gb))
            chip.clicked.connect(lambda _c=False, g=gb: self.mem_slider.setValue(g * 2))
            chips.addWidget(chip)
            self.mem_chips.append(chip)
        chips.addStretch(1)
        layout.addLayout(chips)

        # 名称 / jar / java
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self.name_edit = QLineEdit(getattr(instance, "name", "") or "server")
        self.name_edit.setPlaceholderText("server-1.21")
        self.jar_edit = QLineEdit(getattr(instance, "jar", "") or "server.jar")
        self.jar_edit.setPlaceholderText("server.jar")
        self.java_edit = QLineEdit(getattr(instance, "java", "") or "java")
        self.java_edit.setPlaceholderText("java")
        for col, (label, widget) in enumerate((
            ("服务端名称", self.name_edit), ("核心文件名", self.jar_edit), ("Java 路径", self.java_edit))):
            cap = QLabel(label)
            cap.setObjectName("Muted")
            grid.addWidget(cap, 0, col)
            grid.addWidget(widget, 1, col)
            grid.setColumnStretch(col, 1)
        layout.addLayout(grid)

        self.folder_check = QCheckBox("Java 放在服务器根目录的子文件夹里")
        layout.addWidget(self.folder_check)
        self.folder_edit = QLineEdit("jre")
        self.folder_edit.setPlaceholderText("例如 jre / zuLu-25")
        self.folder_edit.setEnabled(False)
        self.folder_check.toggled.connect(self.folder_edit.setEnabled)
        layout.addWidget(self.folder_edit)

        # 三组选项
        self.fmt_chips = self._chip_row(layout, "输出格式",
                                        [("Linux / macOS", "sh"), ("Windows", "bat"), ("命令", "cmd")])
        self.gc_chips = self._chip_row(layout, "垃圾回收器",
                                       [("Aikar 的 G1GC", "aikar"), ("ZGC", "zgc"), ("基础参数", "basic")])
        self.ver_chips = self._chip_row(layout, "游戏版本",
                                        [(scriptgen.VERSION_LABELS[k], k) for k in scriptgen.VERSION_KEYS])

        extra_cap = QLabel("额外 JVM 参数（可选，空格分隔）")
        extra_cap.setObjectName("Muted")
        layout.addWidget(extra_cap)
        self.extra_edit = QLineEdit()
        self.extra_edit.setPlaceholderText("-Dxxx=1 -Dyyy=2")
        layout.addWidget(self.extra_edit)

        self.xms_check = QCheckBox("初始内存与上限相同（Xms = Xmx）")
        self.xms_check.setChecked(True)
        self.utf8_check = QCheckBox("UTF-8 编码（-Dfile.encoding=UTF-8）")
        self.utf8_check.setChecked(True)
        self.nogui_check = QCheckBox("不显示图形界面（--nogui）")
        self.nogui_check.setChecked(True)
        self.restart_check = QCheckBox("崩溃后自动重启")
        self.fetch_check = QCheckBox("MorninggloryClip · Mojang 官方源拉取核心")
        self.fetch_check.setToolTip("核心 jar 不存在时，启动脚本会先从 Mojang 官方源把它拉下来，不走第三方镜像")
        self.mixin_check = QCheckBox("MorninggloryClip · Mixin 注入")
        self.mixin_check.setToolTip("把同目录的 mcg-mixin-agent.jar 作为 javaagent 注入；没有该文件时只写入 mixin 兼容属性")
        # 开关横排成两列，省竖向空间
        flags = QGridLayout()
        flags.setHorizontalSpacing(16)
        flags.setVerticalSpacing(6)
        boxes = (self.xms_check, self.utf8_check, self.nogui_check,
                 self.restart_check, self.fetch_check, self.mixin_check)
        for idx, box in enumerate(boxes):
            flags.addWidget(box, idx // 2, idx % 2)
        flags.setColumnStretch(0, 1)
        flags.setColumnStretch(1, 1)
        layout.addLayout(flags)

        # 拉取核心要指定确切版本号（官方清单里只有精确版本）
        mcver_row = QHBoxLayout()
        mcver_row.setSpacing(8)
        self.mcver_cap = QLabel("拉取版本")
        self.mcver_cap.setObjectName("Muted")
        self.mcver_edit = QLineEdit("1.21.4")
        self.mcver_edit.setPlaceholderText("例如 1.21.4")
        self.mcver_edit.setEnabled(False)
        self.fetch_check.toggled.connect(self.mcver_edit.setEnabled)
        self.fetch_check.toggled.connect(self.mcver_cap.setEnabled)
        mcver_row.addWidget(self.mcver_cap)
        mcver_row.addWidget(self.mcver_edit, 1)
        layout.addLayout(mcver_row)

        note = QLabel("内核下载、Modrinth / Hangar 插件搜索在「下载中心」里；这里只负责生成脚本。")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)

        # 右栏：生成结果
        pane = QFrame()
        pane.setObjectName("Card")
        pane.setMinimumWidth(460)
        res = QVBoxLayout(pane)
        res.setContentsMargins(14, 12, 14, 12)
        res.setSpacing(8)
        columns.addWidget(pane, 0)

        res_head = QHBoxLayout()
        res_title = QLabel("生成结果")
        res_title.setObjectName("SectionTitle")
        self.copy_btn = QPushButton("复制")
        self.copy_btn.clicked.connect(self._copy)
        self.save_btn = QPushButton("保存到此处")
        self.save_btn.setProperty("kind", "primary")
        self.save_btn.clicked.connect(self._save)
        self.saveas_btn = QPushButton("另存为…")
        self.saveas_btn.clicked.connect(self._save_as)
        res_head.addWidget(res_title)
        res_head.addStretch(1)
        res_head.addWidget(self.copy_btn)
        res_head.addWidget(self.saveas_btn)
        res_head.addWidget(self.save_btn)
        res.addLayout(res_head)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(mono_font(10))
        self.output.setMinimumHeight(260)
        self.output.setLineWrapMode(QPlainTextEdit.NoWrap)
        res.addWidget(self.output, 1)

        # 保存位置放在结果旁边，跟着输出走
        self._last_dir = QSettings("DazzlingShadow", "ServerDeck").value("script/last_dir", "", str)
        save_cap = QLabel("保存到实例")
        save_cap.setObjectName("Muted")
        res.addWidget(save_cap)
        # 直接挑实例：脚本就该落在服务端目录里，不再让人手打路径
        self.inst_box = QComboBox()
        self.inst_box.addItem("选择实例…", "")
        for item in self.store.instances:
            self.inst_box.addItem(item.name, item.path)
        cur = str(self.target_dir or "")
        if cur:
            idx = self.inst_box.findData(cur)
            if idx > 0:
                self.inst_box.setCurrentIndex(idx)
        self.inst_box.currentIndexChanged.connect(self._pick_instance)
        res.addWidget(self.inst_box)

        save_row = QHBoxLayout()
        save_row.setSpacing(6)
        self.dir_edit = QLineEdit(self._last_dir or str(Path(self.target_dir) if self.target_dir else library.root()))
        self.dir_edit.setPlaceholderText("脚本存到哪个文件夹")
        browse_btn = QPushButton("浏览…")
        browse_btn.clicked.connect(self._browse_dir)
        save_row.addWidget(self.dir_edit, 1)
        save_row.addWidget(browse_btn)
        res.addLayout(save_row)

        hint = QLabel(
            "需要 Java 21（ZGC、1.20.5 以上版本）。内存写在 MIN_RAM / MAX_RAM 里，改这两个数就行。"
            "Linux / macOS 下载后先 chmod +x start.sh，Windows 直接双击 start.bat。"
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        res.addWidget(hint)

        footer = QHBoxLayout()
        footer.setContentsMargins(18, 8, 18, 12)
        footer.addStretch(1)
        close_btn = QPushButton("关闭")
        close_btn.setProperty("kind", "primary")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        outer.addLayout(footer)

        # 默认选中
        self._select(self.fmt_chips, "sh")
        self._select(self.gc_chips, "aikar")
        self._select(self.ver_chips, "1205")
        self.name_edit.textChanged.connect(self._refresh)
        self.jar_edit.textChanged.connect(self._refresh)
        self.java_edit.textChanged.connect(self._refresh)
        self.folder_edit.textChanged.connect(self._refresh)
        self.extra_edit.textChanged.connect(self._refresh)
        for box in (self.xms_check, self.utf8_check, self.nogui_check, self.restart_check,
                    self.fetch_check, self.mixin_check):
            box.toggled.connect(self._refresh)
        self.mcver_edit.textChanged.connect(self._refresh)
        self.folder_check.toggled.connect(self._refresh)
        self.instance_combo.currentIndexChanged.connect(self._apply_current_instance)

        if self._instance is not None:
            index = self.instance_combo.findData(self._instance.id)
            if index > 0:
                self.instance_combo.setCurrentIndex(index)
            self._apply_instance(self._instance)
        else:
            self._on_memory(self.mem_slider.value())

    # ------------------------------------------------------------------ 组件
    def _chip_row(self, layout: QVBoxLayout, title: str, items: list[tuple[str, str]]) -> list[_Chip]:
        cap = QLabel(title)
        cap.setObjectName("Muted")
        layout.addWidget(cap)
        row = QHBoxLayout()
        row.setSpacing(6)
        chips: list[_Chip] = []
        for text, value in items:
            chip = _Chip(text, value)
            chip.clicked.connect(lambda _c=False, v=value, group=chips: self._pick(group, v))
            row.addWidget(chip)
            chips.append(chip)
        row.addStretch(1)
        layout.addLayout(row)
        return chips

    @staticmethod
    def _select(chips: list[_Chip], value: str) -> None:
        for chip in chips:
            chip.setChecked(chip.value == value)

    def _pick(self, chips: list[_Chip], value: str) -> None:
        self._select(chips, value)
        self._refresh()

    @staticmethod
    def _value(chips: list[_Chip]) -> str:
        return next((c.value for c in chips if c.isChecked()), chips[0].value)

    # ------------------------------------------------------------------ 自动配置
    def _apply_current_instance(self) -> None:
        iid = self.instance_combo.currentData()
        inst = next((i for i in self.instances if i.id == iid), None)
        if inst is None:
            self.detect_label.setText("手动填写模式：下面的数值不会被实例覆盖")
            return
        self._apply_instance(inst)

    def _apply_instance(self, inst) -> None:
        self.target_dir = inst.path
        if hasattr(self, "dir_edit") and inst.path:
            self.dir_edit.setText(inst.path)
        info = scriptgen.autofill(inst.path, inst.memory_mb)
        jar = inst.jar if (inst.jar and (Path(inst.path) / inst.jar).is_file()) else info["jar"]
        version_raw = scriptgen.read_version(inst.path) or jar or inst.path
        bucket = scriptgen.bucket_for(version_raw)
        xmx = scriptgen.read_max_memory(inst.path, inst.script)
        memory_gb = round(xmx / 1024 * 2) / 2 if xmx else info["memory_gb"]
        self.name_edit.setText(inst.name)
        self.jar_edit.setText(jar)
        self.java_edit.setText(inst.java or "java")
        self.mem_slider.setValue(max(1, min(64, int(round(memory_gb * 2)))))
        self._select(self.ver_chips, bucket)
        if (Path(inst.path) / "start.bat").is_file() and not (Path(inst.path) / "start.sh").is_file():
            self._select(self.fmt_chips, "bat")
        import re as _re

        m_ver = _re.search(r"\b(1\.\d{1,2}(?:\.\d{1,2})?)\b", str(version_raw))
        if m_ver:
            self.mcver_edit.setText(m_ver.group(1))
        ver_show = scriptgen.parse_version(str(version_raw))
        ver_text = ".".join(str(x) for x in ver_show) if ver_show else i18n.tr("未识别")
        bits = [i18n.tf("核心 {0}", jar),
                i18n.tf("版本 {0} → {1}", ver_text,
                        i18n.tr(scriptgen.version_text(bucket))),
                i18n.tf("内存 {0} GB", f"{memory_gb:g}")
                + i18n.tr("（取自现有脚本 -Xmx）" if xmx else "（取实例设置）")]
        if inst.script:
            bits.append(i18n.tf("目录里已有 {0}", inst.script))
        self.detect_label.setText(i18n.tf("已读取 {0}：{1}", inst.name, " · ".join(bits)))
        self._refresh()

    # ------------------------------------------------------------------ 逻辑
    def _on_memory(self, raw: int) -> None:
        gb = raw / 2
        text = f"{gb:.1f}".rstrip("0").rstrip(".") + " GB"
        self.mem_label.setText(text)
        for chip in self.mem_chips:
            chip.setChecked(int(chip.value) * 2 == raw)
        self._refresh()

    def options(self) -> scriptgen.ScriptOptions:
        return scriptgen.ScriptOptions(
            memory_gb=self.mem_slider.value() / 2,
            name=self.name_edit.text().strip() or "server",
            jar=self.jar_edit.text().strip() or "server.jar",
            java=self.java_edit.text().strip() or "java",
            java_in_folder=self.folder_edit.text().strip() if self.folder_check.isChecked() else "",
            fmt=self._value(self.fmt_chips),
            gc=self._value(self.gc_chips),
            version=self._value(self.ver_chips),
            extra_jvm=self.extra_edit.text().strip(),
            xms_equal=self.xms_check.isChecked(),
            utf8=self.utf8_check.isChecked(),
            nogui=self.nogui_check.isChecked(),
            auto_restart=self.restart_check.isChecked(),
            mojang_fetch=self.fetch_check.isChecked(),
            mixin_inject=self.mixin_check.isChecked(),
            mc_version=self.mcver_edit.text().strip(),
        )

    def _refresh(self) -> None:
        if getattr(self, "_loading", False) or not hasattr(self, "output"):
            return
        self.output.setPlainText(scriptgen.build(self.options()))

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.output.toPlainText())
        self.copy_btn.setText("已复制")

    def _pick_instance(self, _index: int = -1) -> None:
        path = self.inst_box.currentData() or ""
        if path:
            self.dir_edit.setText(path)

    def _browse_dir(self) -> None:
        start = self.dir_edit.text().strip() or str(library.root())
        path = QFileDialog.getExistingDirectory(self, "选择保存位置", start)
        if path:
            self.dir_edit.setText(path)

    def _remember(self, folder: Path) -> None:
        self._last_dir = str(folder)
        self.dir_edit.setText(str(folder))
        QSettings("DazzlingShadow", "ServerDeck").setValue("script/last_dir", str(folder))

    def _write(self, target: Path) -> bool:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(self.output.toPlainText(), encoding="utf-8", newline="")
        except Exception as exc:
            QMessageBox.warning(self, "保存失败", str(exc))
            return False
        if target.suffix == ".sh":
            try:
                target.chmod(0o755)
            except Exception:
                pass
        self._remember(target.parent)
        return True

    def _save(self) -> None:
        """直接存到「保存位置」里的文件夹，文件名按格式自动取。"""
        opts = self.options()
        folder = Path(self.dir_edit.text().strip() or library.root())
        target = folder / scriptgen.filename_for(opts.fmt)
        if target.exists():
            answer = QMessageBox.question(
                self, "文件已存在", i18n.tf("{0} 已经在这个文件夹里了，覆盖吗？", target.name),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        if self._write(target):
            QMessageBox.information(self, "已保存", i18n.tf("脚本已保存到：\n{0}", target))

    def _save_as(self) -> None:
        opts = self.options()
        folder = Path(self.dir_edit.text().strip() or library.root())
        suggested = str(folder / scriptgen.filename_for(opts.fmt))
        path, _ = QFileDialog.getSaveFileName(self, "另存为", suggested, "脚本 (*.sh *.bat *.txt)")
        if not path:
            return
        target = Path(path)
        if self._write(target):
            QMessageBox.information(self, "已保存", i18n.tf("脚本已保存到：\n{0}", target))