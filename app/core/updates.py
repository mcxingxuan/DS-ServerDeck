"""检查 GitHub 上的新版本。

只读 `releases/latest`，不做任何自动下载与自替换：拿到新版本号后由界面提示，
用户点「打开下载页」自己去 GitHub 取包，避免程序在用户机器上改自己。
"""
from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger(__name__)

REPO = "mcxingxuan/DS-ServerDeck"
PAGE_URL = f"https://github.com/{REPO}"
RELEASES_URL = f"{PAGE_URL}/releases"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
ATOM_URL = f"https://github.com/{REPO}/releases.atom"
UA = "DazzlingShadow-ServerDeck-Updater"


@dataclass
class Release:
    version: str
    name: str = ""
    notes: str = ""
    url: str = RELEASES_URL
    published: str = ""
    prerelease: bool = False
    assets: list[str] = field(default_factory=list)


def parse_version(text: str) -> tuple[int, ...]:
    """把 v1.2.3 / 1.2.3-beta.1 变成可比较的元组，取不到数字就当 0。"""
    nums = re.findall(r"\d+", (text or "").lstrip("vV"))
    return tuple(int(n) for n in nums[:4]) or (0,)


def is_newer(remote: str, local: str) -> bool:
    return parse_version(remote) > parse_version(local)


def _pick_asset(names: list[str]) -> list[str]:
    """下载页只用来跳转，但仍把包名挑出来展示，方便用户一眼找到对应平台。"""
    return [n for n in names if n.lower().endswith((".exe", ".zip", ".appimage",
                                                     ".deb", ".tar.gz", ".dmg"))]


def _atom_fallback(timeout: float) -> tuple[Release | None, str]:
    """API 被限流时改读 releases.atom：只有标题和链接，没有正文说明。"""
    req = urllib.request.Request(ATOM_URL, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            xml = resp.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None, ""
    entry = re.search(r"<entry>(.*?)</entry>", xml, re.S)
    if not entry:
        return None, ""
    block = entry.group(1)
    title = re.search(r"<title>(.*?)</title>", block, re.S)
    link = re.search(r'<link[^>]+href="([^"]+)"', block)
    updated = re.search(r"<updated>(.*?)</updated>", block)
    tag = (title.group(1) if title else "").strip()
    if not tag:
        return None, ""
    return Release(
        version=tag.lstrip("vV"),
        name=tag,
        notes="",
        url=link.group(1) if link else RELEASES_URL,
        published=(updated.group(1)[:10] if updated else ""),
    ), ""


def latest(timeout: float = 8.0) -> tuple[Release | None, str]:
    """返回 (版本信息, 错误说明)。没有 release 时返回 (None, "")。"""
    req = urllib.request.Request(API_URL, headers={
        "User-Agent": UA,
        "Accept": "application/vnd.github+json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:          # 仓库还没发过 release
            return None, ""
        if exc.code in (403, 429):
            rel, err = _atom_fallback(timeout)
            return (rel, "") if rel else (None, "GitHub 限制了本次查询（API 频率超限），稍后再试")
        return None, f"GitHub 返回 {exc.code}"
    except urllib.error.URLError as exc:
        return None, f"连不上 GitHub：{exc.reason}"
    except (TimeoutError, OSError) as exc:
        return None, f"连不上 GitHub：{exc}"
    except ValueError:
        return None, "GitHub 返回的内容无法解析"

    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    if not tag:
        return None, ""
    assets = _pick_asset([a.get("name", "") for a in data.get("assets") or []])
    return Release(
        version=tag.lstrip("vV"),
        name=str(data.get("name") or tag),
        notes=str(data.get("body") or "").strip(),
        url=str(data.get("html_url") or RELEASES_URL),
        published=str(data.get("published_at") or "")[:10],
        prerelease=bool(data.get("prerelease")),
        assets=assets,
    ), ""