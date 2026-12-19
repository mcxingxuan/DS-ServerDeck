"""实例与设置的持久化（原子写入的 JSON）。"""
from __future__ import annotations

import json
import logging
import os
import shutil
import time
from pathlib import Path
from typing import Iterable

from ..config import INSTANCES_FILE, SETTINGS_FILE, ensure_data_dir, new_token
from .models import Instance, Settings

log = logging.getLogger(__name__)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class Store:
    def __init__(self) -> None:
        ensure_data_dir()
        self.instances: list[Instance] = []
        self.settings = Settings()
        self.load()

    # ------------------------------------------------------------------ 载入/保存
    def load(self) -> None:
        self.instances = []
        if INSTANCES_FILE.exists():
            try:
                raw = json.loads(INSTANCES_FILE.read_text(encoding="utf-8"))
                self.instances = [Instance.from_dict(d) for d in raw.get("instances", [])]
            except Exception:
                log.exception("instances.json 解析失败，已备份")
                try:
                    shutil.copy2(INSTANCES_FILE, INSTANCES_FILE.with_suffix(".broken.json"))
                except Exception:
                    pass

        if SETTINGS_FILE.exists():
            try:
                self.settings = Settings.from_dict(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
            except Exception:
                log.exception("settings.json 解析失败，使用默认设置")
                self.settings = Settings()

        if not self.settings.api_token:
            self.settings.api_token = new_token(20)
            self.save_settings()

    def save_instances(self) -> None:
        data = {"version": 1, "instances": [i.to_dict() for i in self.instances]}
        _atomic_write(INSTANCES_FILE, json.dumps(data, ensure_ascii=False, indent=2))

    def save_settings(self) -> None:
        _atomic_write(SETTINGS_FILE, json.dumps(self.settings.to_dict(), ensure_ascii=False, indent=2))

    # ------------------------------------------------------------------ 实例 CRUD
    def get(self, instance_id: str) -> Instance | None:
        return next((i for i in self.instances if i.id == instance_id), None)

    def add(self, inst: Instance) -> Instance:
        self.instances.append(inst)
        self.save_instances()
        return inst

    def update(self, inst: Instance) -> None:
        for idx, old in enumerate(self.instances):
            if old.id == inst.id:
                self.instances[idx] = inst
                break
        else:
            self.instances.append(inst)
        self.save_instances()

    def remove(self, instance_id: str) -> None:
        self.instances = [i for i in self.instances if i.id != instance_id]
        self.save_instances()

    def touch(self, instance_id: str) -> None:
        inst = self.get(instance_id)
        if inst:
            inst.last_opened = time.time()
            self.save_instances()

    def ordered(self) -> Iterable[Instance]:
        return sorted(self.instances, key=lambda i: (not i.last_opened, -i.last_opened, i.name.lower()))

    # ------------------------------------------------------------------ 手动面板映射
    def panel_override(self, key: str) -> dict | None:
        return self.settings.plugin_panels.get(key)

    def set_panel_override(self, key: str, data: dict | None) -> None:
        if data:
            self.settings.plugin_panels[key] = data
        else:
            self.settings.plugin_panels.pop(key, None)
        self.save_settings()