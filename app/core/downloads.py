"""服务端内核 / 插件的下载源封装。

只用公开 HTTP 接口，不落任何私钥；所有函数在失败时抛 DownloadError，
由界面层统一提示，不会因为某个源挂了就整页崩掉。
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

UA = {"User-Agent": "DazzlingShadow-ServerDeck/1.0 (+https://dazzlingshadow.rth1.xyz)"}
TIMEOUT = 15


class DownloadError(RuntimeError):
    pass


class DownloadCancelled(DownloadError):
    """用户主动点了取消：临时文件已删掉。"""


def _get(url: str, **kw) -> requests.Response:
    timeout = kw.pop("timeout", TIMEOUT)
    try:
        r = requests.get(url, headers=UA, timeout=timeout, **kw)
    except requests.RequestException as exc:
        raise DownloadError(f"网络不可达：{exc}") from exc
    if r.status_code >= 400:
        raise DownloadError(f"HTTP {r.status_code}：{url}")
    return r


def _json(url: str, **kw) -> Any:
    r = _get(url, **kw)
    try:
        return r.json()
    except ValueError as exc:
        raise DownloadError(f"返回不是 JSON：{url}") from exc


# ---------------------------------------------------------------------- 数据结构
@dataclass
class ServerBuild:
    core: str
    version: str
    build: str = ""
    filename: str = ""
    url: str = ""
    size: int = 0
    note: str = ""

    @property
    def size_text(self) -> str:
        if not self.size:
            return ""
        mb = self.size / 1024 / 1024
        return f"{mb:.1f} MB"


@dataclass
class PluginHit:
    source: str
    name: str
    version: str = ""
    author: str = ""
    description: str = ""
    downloads: int = 0
    id: str = ""
    page: str = ""

    @property
    def downloads_text(self) -> str:
        n = self.downloads
        if n >= 1_000_000:
            return f"{n / 1_000_000:.1f}M"
        if n >= 1000:
            return f"{n / 1000:.1f}k"
        return str(n)


@dataclass
class PluginFile:
    filename: str
    url: str
    version: str = ""
    note: str = ""


# ---------------------------------------------------------------------- 服务端
CORES: dict[str, str] = {
    "vanilla": "原版 Vanilla",
    "paper": "Paper",
    "folia": "Folia",
    "purpur": "Purpur",
    "leaves": "Leaves",
    "fabric": "Fabric",
    "mohist": "Mohist（Forge+插件）",
    "youer": "Youer（NeoForge+插件）",
    "silkard": "Silkard",
    "leaf": "Leaf",
    "mili": "Mili",
    "lophine": "Lophine（生电主线）",
    "lecithin": "Lecithin（插件兼容）",
    "spigot": "Spigot（镜像）",
}

CORES_NOTE = {
    "forge": "Forge 与 NeoForge 只有 installer，需要先运行安装器，暂不做一键下载。",
}


def core_versions(core: str) -> list[str]:
    """返回可用版本，最新的排在前面。"""
    core = core.lower()
    if core == "vanilla":
        data = _json("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
        return [v["id"] for v in data.get("versions", []) if v.get("type") == "release"]
    if core in ("paper", "folia"):
        data = _json(f"https://fill.papermc.io/v3/projects/{core}")
        out: list[str] = []
        for group in data.get("versions", {}).values():
            out.extend(group)
        # 预览版（-rc / -pre / SNAPSHOT）不进列表，只留能直接开服的稳定版
        stable = [v for v in _dedupe(out) if not re.search(r"-(rc|pre|snapshot)", v, re.I)]
        return _sort_versions(stable) or _dedupe(out)
    if core == "purpur":
        data = _json("https://api.purpurmc.org/v2/purpur")
        return list(reversed(data.get("versions", [])))
    if core == "leaves":
        data = _json("https://api.leavesmc.org/v2/projects/leaves")
        return list(reversed(data.get("versions", [])))
    if core == "fabric":
        data = _json("https://meta.fabricmc.net/v2/versions/game")
        return [v["version"] for v in data if v.get("stable")][:40]
    if core in ("mohist", "youer", "silkard"):
        data = _json(f"https://api.mohistmc.com/project/{core}/versions")
        return _sort_versions([str(x.get("name") or x) for x in data])
    if core == "spigot":
        data = _json("https://api.mslmc.cn/v4/mirrors/spigot")
        versions = data.get("data", data) if isinstance(data, dict) else data
        if isinstance(versions, dict):
            versions = versions.get("versions") or []
        return _sort_versions([str(v) for v in versions])
    if core in ("leaf", "mili", "lophine", "lecithin", "luminol"):
        return _cached_versions(core, lambda: _github_versions(_GITHUB_ALIAS.get(core, core)))
    raise DownloadError(f"还不支持 {core}")


def _cache_file():
    from . import library

    try:
        folder = library.root().parent / "cache"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / "versions.json"
    except Exception:  # noqa: BLE001 - 缓存写不了就不缓存
        return None


def _cached_versions(core: str, fetch, ttl: int = 600) -> list[str]:
    """版本列表缓存 10 分钟：GitHub 免登录只有 60 次/小时，开几次窗口就没了。

    拉取失败时退回上一次的结果（哪怕过期），总比空列表强。
    """
    import time

    path = _cache_file()
    data: dict[str, Any] = {}
    if path is not None and path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            data = {}
    hit = data.get(core) or {}
    if hit.get("ts", 0) + ttl > time.time() and hit.get("versions"):
        return list(hit["versions"])
    try:
        versions = fetch()
    except Exception:  # noqa: BLE001 - 网络挂了就用旧结果
        if hit.get("versions"):
            return list(hit["versions"])
        raise
    if not versions and hit.get("versions"):
        return list(hit["versions"])
    if versions and path is not None:
        data[core] = {"ts": time.time(), "versions": versions}
        try:
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    return versions


def _sort_versions(items: list[str]) -> list[str]:
    """按版本号从新到旧；解析不出来的排在最后，保持原有相对顺序。"""

    def key(v: str) -> tuple:
        parts = re.findall(r"\d+", v)
        return tuple(int(x) for x in parts[:3]) + (0,) * (3 - len(parts[:3]))

    return sorted(items, key=key, reverse=True)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for it in items:
        if it and it not in seen:
            seen.add(it)
            out.append(it)
    return out


_GITHUB_REPO = {
    "leaf": "Winds-Studio/Leaf",
    "mili": "xucy10/Mili",
    # LophineLabs 同时维护两支：Lophine 是生电主线，Lecithin 由它派生、专门补 Bukkit / Paper API 兼容
    "lophine": "LophineLabs/Lophine",
    "lecithin": "LophineLabs/Lecithin",
}
_GITHUB_ALIAS = {"luminol": "lophine"}

# 国内直连 GitHub 常常 403 / 超时，列几家常用的加速入口轮着试；
# 只在直连失败后用，成功一次就停，不会拖慢正常网络。
_GH_PROXIES = (
    "https://ghproxy.net/",
    "https://gh-proxy.com/",
    "https://ghfast.top/",
    "https://gh.llkk.cc/",
)
_GH_TIMEOUT = 8


def _mirrors(url: str) -> list[str]:
    """原地址 + 各加速入口，按顺序试。"""
    return [url] + [proxy + url for proxy in _GH_PROXIES]


def _first_json(urls: list[str]) -> Any:
    last: Exception | None = None
    for url in urls:
        try:
            return _json(url, timeout=_GH_TIMEOUT)
        except DownloadError as exc:
            last = exc
    raise last or DownloadError("线路都不可用")


def _first_text(urls: list[str]) -> str:
    last: Exception | None = None
    for url in urls:
        try:
            return _get(url, timeout=_GH_TIMEOUT).text
        except DownloadError as exc:
            last = exc
    raise last or DownloadError("线路都不可用")


def _jsdelivr_releases(repo: str) -> list[dict]:
    """jsDelivr 的包信息接口能直接给出 GitHub 的所有 tag，国内 CDN 一般能连上。"""
    url = f"https://data.jsdelivr.com/v1/packages/gh/{repo}"
    last: Exception | None = None
    data = None
    for _ in range(2):          # 偶尔 503，重试一次
        try:
            data = _first_json([url])
            break
        except DownloadError as exc:
            last = exc
    if data is None:
        raise last or DownloadError("jsDelivr 不可用")
    out: list[dict] = []
    for item in data.get("versions") or []:
        tag = item.get("version") if isinstance(item, dict) else str(item)
        if tag:
            out.append({"tag_name": tag, "title": tag, "assets": []})
    return out


def _api_releases(repo: str) -> list[dict]:
    """GitHub 官方 release 接口（直连 + 加速入口，按顺序）。"""
    last: Exception | None = None
    for url in _mirrors(f"https://api.github.com/repos/{repo}/releases?per_page=100"):
        try:
            data = _json(url, timeout=_GH_TIMEOUT)
        except DownloadError as exc:
            last = exc
            continue
        if isinstance(data, list) and data:
            return [r for r in data if isinstance(r, dict)]
    raise last or DownloadError(f"{repo} 的 release 接口没返回")


def _github_releases(repo: str) -> list[dict]:
    """GitHub release 列表：接口 / releases.atom / jsDelivr 三条线并行跑，谁先回来用谁。

    串行时国内直连要等满 8 秒超时，界面这段时间就是空的；并行之后
    通常 1–2 秒出结果，慢的线路还能在 1.5 秒宽限期内补上更多 tag。
    线程全部 daemon：退出程序时不会被还在超时的请求拖住。
    """
    import queue
    import threading

    jobs = {
        "api": lambda: _api_releases(repo),
        "atom": lambda: _scrape_releases(repo),
        "jsdelivr": lambda: _jsdelivr_releases(repo),
    }
    out: "queue.Queue[tuple[str, Any]]" = queue.Queue()

    def worker(name: str, fn) -> None:
        try:
            out.put((name, fn()))
        except Exception as exc:  # noqa: BLE001 - 单条线路失败不影响别的
            out.put((name, exc))

    for name, fn in jobs.items():
        threading.Thread(target=worker, args=(name, fn), name=f"ghrel-{name}", daemon=True).start()

    merged: dict[str, dict] = {}
    errors: list[Exception] = []
    deadline = time.time() + _GH_TIMEOUT * 2
    first_ok_at: float | None = None
    pending = len(jobs)
    while pending:
        left = deadline - time.time()
        if merged and first_ok_at is not None and time.time() - first_ok_at > 1.5:
            break
        if left <= 0:
            break
        try:
            _name, payload = out.get(timeout=min(left, 0.5))
        except queue.Empty:
            continue
        pending -= 1
        if isinstance(payload, Exception):
            errors.append(payload)
            continue
        for row in payload:
            if isinstance(row, dict):
                tag = row.get("tag_name") or row.get("title") or ""
                if tag:
                    merged.setdefault(tag, row)
        if merged and first_ok_at is None:
            first_ok_at = time.time()
    if merged:
        return list(merged.values())
    raise (errors[-1] if errors else DownloadError(f"取 {repo} 的版本列表失败"))


def _scrape_releases(repo: str) -> list[dict]:
    """API 被限流时的兜底：只读一次 releases.atom（直连不行就走加速）。

    以前对每个 tag 再抓一次 expanded_assets，40 个 tag 就是 40 个请求，
    慢到界面上表现为「没有版本」。现在标题直接当 tag 返回，资产等到
    真正下载某个版本时再单独解析。
    """
    page = _first_text(_mirrors(f"https://github.com/{repo}/releases.atom"))
    entries = re.findall(r"<entry>(.*?)</entry>", page, re.S)
    out: list[dict] = []
    for entry in entries:
        link = re.search(r"/releases/tag/([^\"<]+)", entry)
        tag = link.group(1) if link else ""
        title = re.search(r"<title>([^<]+)</title>", entry)
        if not tag:
            continue
        out.append({"tag_name": tag, "title": title.group(1) if title else tag, "assets": []})
    return out[:60]


def _github_versions(core: str) -> list[str]:
    repo = _GITHUB_REPO[_GITHUB_ALIAS.get(core, core)]
    data = _github_releases(repo)
    tags = [r.get("tag_name") or r.get("title", "") for r in data if isinstance(r, dict)]
    # tag 里通常带 MC 版本，例如 1.21.8-xxx
    out: list[str] = []
    for tag in tags:
        m = re.search(r"\d+\.\d+(?:\.\d+)?", tag)
        if m and m.group(0) not in out:
            out.append(m.group(0))
    return _sort_versions(out)


def resolve_build(core: str, version: str, build: str = "") -> ServerBuild:
    core = core.lower()
    if core == "vanilla":
        manifest = _json("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
        entry = next((v for v in manifest.get("versions", []) if v["id"] == version), None)
        if not entry:
            raise DownloadError(f"原版没有 {version}")
        detail = _json(entry["url"])
        server = (detail.get("downloads") or {}).get("server") or {}
        if not server.get("url"):
            raise DownloadError(f"{version} 没有发布服务端 jar")
        return ServerBuild("vanilla", version, "", f"server-{version}.jar", server["url"], server.get("size", 0))

    if core in ("paper", "folia"):
        data = _json(f"https://fill.papermc.io/v3/projects/{core}/versions/{version}/builds/latest")
        dl = (data.get("downloads") or {}).get("server:default") or {}
        if not dl.get("url"):
            raise DownloadError(f"{core} {version} 没有可下载构建")
        return ServerBuild(core, version, str(data.get("id", "")), dl.get("name", ""),
                           dl["url"], dl.get("size", 0))

    if core == "purpur":
        b = build or _json(f"https://api.purpurmc.org/v2/purpur/{version}").get("builds", {}).get("latest", "")
        url = f"https://api.purpurmc.org/v2/purpur/{version}/{b}/download"
        return ServerBuild("purpur", version, str(b), f"purpur-{version}-{b}.jar", url)

    if core == "leaves":
        data = _json(f"https://api.leavesmc.org/v2/projects/leaves/versions/{version}/builds/latest")
        dl = (data.get("downloads") or {}).get("application") or {}
        if not dl.get("name"):
            raise DownloadError("Leaves 没有可下载构建")
        name = dl["name"]
        url = (f"https://api.leavesmc.org/v2/projects/leaves/versions/{version}"
               f"/builds/{data.get('build')}/downloads/{name}")
        return ServerBuild("leaves", version, str(data.get("build", "")), name, url)

    if core == "fabric":
        loaders = _json("https://meta.fabricmc.net/v2/versions/loader")
        installer = _json("https://meta.fabricmc.net/v2/versions/installer")[0]["version"]
        loader = next((l["version"] for l in loaders if l.get("stable")), loaders[0]["version"])
        url = (f"https://meta.fabricmc.net/v2/versions/loader/{version}/{loader}/{installer}/server/jar")
        return ServerBuild("fabric", version, loader, f"fabric-server-{version}.jar", url,
                           note=f"loader {loader}")

    if core in ("mohist", "youer", "silkard"):
        builds = _json(f"https://api.mohistmc.com/project/{core}/{version}/builds")
        if not builds:
            raise DownloadError(f"{core} {version} 没有构建")
        latest = builds[-1]
        b = latest.get("build") or latest.get("number")
        commit = str(latest.get("commit") or "")[:8]
        name = f"{core}-{version}-{commit}-server.jar"
        url = f"https://mohistmc.com/builds-raw/builds/{core}/{version}/{b}/{name}"
        return ServerBuild(core, version, str(b), name, url)

    if core == "spigot":
        url = f"https://api.mslmc.cn/v4/download/server/spigot/{version}?build=latest"
        return ServerBuild("spigot", version, "latest", f"spigot-{version}.jar", url, note="MSL 镜像")

    if core in ("leaf", "mili", "lophine", "lecithin", "luminol"):
        core = _GITHUB_ALIAS.get(core, core)
        repo = _GITHUB_REPO[core]
        releases = _github_releases(repo)
        release = next((r for r in releases if version in r.get("tag_name", "")), None)
        if not release:
            raise DownloadError(f"{core} 没有匹配 {version} 的 release")
        assets = release.get("assets") or []
        if not assets:      # atom / jsDelivr 兜底时资产还没抓，只补这一个 tag
            tag = release.get("tag_name", "")
            try:
                html = _first_text(_mirrors(
                    f"https://github.com/{repo}/releases/expanded_assets/{tag}"))
            except DownloadError as exc:
                raise DownloadError(f"取 {tag} 的下载文件失败：{exc}") from exc
            names = list(dict.fromkeys(re.findall(r'/([^/"\']+\.jar)', html)))
            assets = [{"name": n, "size": 0,
                       "browser_download_url": f"https://github.com/{repo}/releases/download/{tag}/{n}"}
                      for n in names]
        asset = next((a for a in assets if a.get("name", "").endswith(".jar")), None)
        if not asset:
            raise DownloadError("该 release 没有 jar 附件")
        return ServerBuild(core, version, release.get("tag_name", ""), asset["name"],
                           asset["browser_download_url"], asset.get("size", 0))

    raise DownloadError(f"还不支持 {core}")


def download_file(url: str, target: Path, progress=None, cancel=None,
                  created_dirs: list[Path] | None = None) -> Path:
    """流式下载，progress(已下载, 总大小) 用于界面进度条。

    GitHub 的 release 直链在国内经常断，直连失败就换加速入口再试；
    cancel 是 threading.Event，用户点取消时立刻停并把半截文件删掉。
    created_dirs 收集本次新建出来的目录，方便取消后一起清掉。
    """
    try:
        return _download_once(url, target, progress, cancel, created_dirs)
    except DownloadCancelled:
        raise
    except DownloadError:
        if "github.com/" not in url:
            raise
        last: Exception | None = None
        for proxy in _GH_PROXIES:
            if cancel is not None and cancel.is_set():
                raise DownloadCancelled("已取消")
            try:
                return _download_once(proxy + url, target, progress, cancel, created_dirs)
            except DownloadCancelled:
                raise
            except DownloadError as exc:
                last = exc
        raise last or DownloadError("下载失败")


def _download_once(url: str, target: Path, progress=None, cancel=None,
                   created_dirs: list[Path] | None = None) -> Path:
    if cancel is not None and cancel.is_set():
        raise DownloadCancelled("已取消")
    missing = []
    probe = target.parent
    while probe and not probe.exists():
        missing.append(probe)
        probe = probe.parent
    target.parent.mkdir(parents=True, exist_ok=True)
    if created_dirs is not None:
        created_dirs.extend(reversed(missing))
    tmp = target.with_suffix(target.suffix + ".part")
    try:
        with _get(url, stream=True, timeout=30) as r:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            with tmp.open("wb") as fh:
                for chunk in r.iter_content(262_144):
                    if cancel is not None and cancel.is_set():
                        raise DownloadCancelled("已取消")
                    if not chunk:
                        continue
                    fh.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        if cancel is not None and cancel.is_set():
            raise DownloadCancelled("已取消")
        tmp.replace(target)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return target


# ---------------------------------------------------------------------- 插件
_TITLE_CACHE: dict[str, str] = {}


def project_title(project_id: str) -> str:
    """项目显示名，失败就退回 id，用来在界面上说明前置插件是谁。"""
    if project_id in _TITLE_CACHE:
        return _TITLE_CACHE[project_id]
    try:
        data = _json(f"https://api.modrinth.com/v2/project/{project_id}")
        name = data.get("title") or project_id
    except DownloadError:
        name = project_id
    _TITLE_CACHE[project_id] = name
    return name


def _modrinth_versions(project_id: str, game_version: str, loader: str) -> list[dict]:
    params: dict[str, Any] = {}
    if game_version:
        params["game_versions"] = json.dumps([game_version])
    if loader:
        params["loaders"] = json.dumps([loader])
    return _json(f"https://api.modrinth.com/v2/project/{project_id}/version",
                 params=params or None) or []


def _first_file(project_id: str, game_version: str, loader: str) -> tuple[PluginFile, list[dict]]:
    versions = _modrinth_versions(project_id, game_version, loader)
    if not versions and game_version:
        versions = _modrinth_versions(project_id, "", loader)
    if not versions:
        raise DownloadError("没有适配当前版本的构建")
    v = versions[0]
    files = v.get("files") or []
    primary = next((f for f in files if f.get("primary")), files[0] if files else None)
    if not primary:
        raise DownloadError("该版本没有文件")
    return PluginFile(primary["filename"], primary["url"], v.get("version_number", "")), v


def plugin_dependencies(project_id: str, game_version: str = "",
                        loader: str = "paper", depth: int = 2) -> list[tuple[str, PluginFile]]:
    """递归解析 Modrinth 上标记为 required 的前置插件，返回 [(显示名, 文件)]。

    只读公开接口；某个前置取不到就跳过，不影响主插件下载。
    """
    out: list[tuple[str, PluginFile]] = []
    seen: set[str] = {project_id}

    def walk(pid: str, level: int) -> None:
        if level < 0:
            return
        try:
            _, version = _first_file(pid, game_version, loader)
        except DownloadError:
            return
        for dep in version.get("dependencies") or []:
            if (dep.get("dependency_type") or "") != "required":
                continue
            dep_id = dep.get("project_id")
            if not dep_id or dep_id in seen:
                continue
            seen.add(dep_id)
            try:
                f, _ = _first_file(dep_id, game_version, loader)
            except DownloadError:
                continue
            out.append((project_title(dep_id), f))
            walk(dep_id, level - 1)

    walk(project_id, depth)
    return out


PLUGIN_SOURCES = {"modrinth": "Modrinth", "hangar": "Hangar（PaperMC）", "spigot": "SpigotMC"}


def browse_plugins(source: str, limit: int = 50, offset: int = 0, game_version: str = "",
                   loader: str = "paper") -> tuple[list[PluginHit], int]:
    """不带关键词的列表（按下载量排序），返回 (本页结果, 总数)。

    总数拿不到时返回 0，界面按「还有更多」处理。
    """
    source = source.lower()
    if source == "modrinth":
        facets = [["project_type:plugin"]]
        if game_version:
            facets.append([f"versions:{game_version}"])
        if loader:
            facets.append([f"categories:{loader}"])
        data = _json("https://api.modrinth.com/v2/search",
                     params={"query": "", "limit": limit, "offset": offset,
                             "index": "downloads", "facets": json.dumps(facets)})
        hits = [PluginHit("modrinth", h.get("title", ""), (h.get("versions") or [""])[-1],
                          h.get("author", ""), h.get("description", ""),
                          int(h.get("downloads") or 0), h.get("project_id", ""),
                          f"https://modrinth.com/plugin/{h.get('slug', '')}")
                for h in data.get("hits", [])]
        return hits, int(data.get("total_hits") or 0)
    if source == "hangar":
        data = _json("https://hangar.papermc.io/api/v1/projects",
                     params={"limit": limit, "offset": offset, "sort": "-downloads"})
        rows = (data.get("result") if isinstance(data, dict) else data) or []
        total = int(((data.get("pagination") or {}) if isinstance(data, dict) else {}).get("count") or 0)
        hits = [PluginHit("hangar", p.get("name", ""), "", (p.get("namespace") or {}).get("owner", ""),
                          p.get("description", ""), int((p.get("stats") or {}).get("downloads") or 0),
                          f"{(p.get('namespace') or {}).get('owner', '')}/{p.get('name', '')}",
                          f"https://hangar.papermc.io/{(p.get('namespace') or {}).get('owner', '')}/{p.get('name', '')}")
                for p in rows]
        return hits, total
    if source == "spigot":
        page = offset // max(1, limit) + 1
        data = _json("https://api.spiget.org/v2/resources",
                     params={"size": limit, "page": page, "sort": "-downloads"})
        hits = [PluginHit("spigot", r.get("name", ""), "", "", (r.get("tag") or "")[:160],
                          int(r.get("downloads") or 0), str(r.get("id", "")),
                          f"https://www.spigotmc.org/resources/{r.get('id')}/")
                for r in data]
        return hits, 0
    return [], 0


def search_plugins(source: str, query: str, limit: int = 20,
                   game_version: str = "", loader: str = "paper") -> list[PluginHit]:
    source = source.lower()
    if source == "modrinth":
        facets = [["project_type:plugin"]]
        if game_version:
            facets.append([f"versions:{game_version}"])
        if loader:
            facets.append([f"categories:{loader}"])
        data = _json("https://api.modrinth.com/v2/search",
                     params={"query": query, "limit": limit, "facets": json.dumps(facets)})
        out = []
        for hit in data.get("hits", []):
            out.append(PluginHit("modrinth", hit.get("title", ""), (hit.get("versions") or [""])[-1],
                                 hit.get("author", ""), hit.get("description", ""),
                                 int(hit.get("downloads") or 0), hit.get("project_id", ""),
                                 f"https://modrinth.com/plugin/{hit.get('slug', '')}"))
        return out

    if source == "hangar":
        data = _json("https://hangar.papermc.io/api/v1/projects",
                     params={"q": query, "limit": limit, "sort": "-downloads"})
        out = []
        for p in (data.get("result") if isinstance(data, dict) else data) or []:
            out.append(PluginHit("hangar", p.get("name", ""), "", p.get("namespace", {}).get("owner", ""),
                                 p.get("description", ""), int(p.get("stats", {}).get("downloads") or 0),
                                 f"{p.get('namespace', {}).get('owner', '')}/{p.get('name', '')}",
                                 f"https://hangar.papermc.io/{p.get('namespace', {}).get('owner', '')}/{p.get('name', '')}"))
        return out

    if source == "spigot":
        data = _json(f"https://api.spiget.org/v2/search/resources/{requests.utils.quote(query)}",
                     params={"field": "name", "size": limit})
        out = []
        for r in data:
            out.append(PluginHit("spigot", r.get("name", ""), "", "",
                                 (r.get("tag") or "")[:160], int(r.get("downloads") or 0),
                                 str(r.get("id", "")),
                                 f"https://www.spigotmc.org/resources/{r.get('id')}/"))
        return out

    raise DownloadError(f"未知插件源 {source}")


def resolve_plugin(source: str, hit_id: str, game_version: str = "",
                   loader: str = "paper") -> PluginFile:
    source = source.lower()
    if source == "modrinth":
        params = {}
        if game_version:
            params["game_versions"] = json.dumps([game_version])
        if loader:
            params["loaders"] = json.dumps([loader])
        versions = _json(f"https://api.modrinth.com/v2/project/{hit_id}/version", params=params or None)
        if not versions:
            raise DownloadError("这个插件没有适配当前版本的构建")
        v = versions[0]
        files = v.get("files") or []
        primary = next((f for f in files if f.get("primary")), files[0] if files else None)
        if not primary:
            raise DownloadError("该版本没有文件")
        return PluginFile(primary["filename"], primary["url"], v.get("version_number", ""))

    if source == "hangar":
        owner, _, name = hit_id.partition("/")
        data = _json(f"https://hangar.papermc.io/api/v1/projects/{owner}/{name}/versions",
                     params={"limit": 1, "offset": 0})
        versions = data.get("result") if isinstance(data, dict) else data
        if not versions:
            raise DownloadError("Hangar 上没有版本")
        v = versions[0]
        dl = (v.get("downloads") or {})
        entry = dl.get("PAPER") or dl.get("WATERFALL") or next(iter(dl.values()), None)
        if not entry:
            raise DownloadError("该版本没有可下载文件")
        if entry.get("downloadUrl"):
            url = entry["downloadUrl"]
        else:
            url = (f"https://hangar.papermc.io/api/v1/projects/{owner}/{name}/versions/"
                   f"{v.get('name')}/{entry.get('platform', 'PAPER')}/download")
        return PluginFile(entry.get("fileInfo", {}).get("name", f"{name}.jar"), url, v.get("name", ""))

    if source == "spigot":
        # SpigotMC 没有公开的直链接口，交给浏览器下载
        raise DownloadError("SpigotMC 需要登录才能下载，已在浏览器打开资源页")

    raise DownloadError(f"未知插件源 {source}")