"""竖屏宣传短片（9:16 · 浅色纸感），与横屏版完全不同的版式。

    python3 tools/make_promo_portrait.py

输出 ../公测宣传/DazzlingShadow-竖屏短片.mp4（1080×1920 / 30fps）
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT.parent / "预览图"
OUT = ROOT.parent / "公测宣传" / "竖屏"
SCENES = OUT / "scenes"

W, H = 1080, 1920
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
LIGHT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Light.ttc"

PAPER = (243, 241, 235)
INK = (24, 23, 28)
GREY = (108, 104, 100)
LINE = (206, 200, 190)
ORANGE = (214, 88, 44)

PAD = 64  # 左右页边距


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size, index=2)


def wrap(s: str, f: ImageFont.FreeTypeFont, maxw: int) -> list[str]:
    out: list[str] = []
    for para in s.split("\n"):
        cur = ""
        for ch in para:
            if f.getlength(cur + ch) > maxw and cur:
                out.append(cur)
                cur = ch
            else:
                cur += ch
        out.append(cur)
    return out


def paper() -> Image.Image:
    """暖白纸底 + 极细颗粒 + 四角柔和压暗。"""
    rng = np.random.default_rng(7)
    base = np.full((H, W, 3), PAPER, dtype=np.float32)
    base += rng.normal(0, 2.2, (H, W, 1)).astype(np.float32)
    gx = np.linspace(-1, 1, W)[None, :]
    gy = np.linspace(-1, 1, H)[:, None]
    r2 = np.clip((gx ** 2 + gy ** 2) / 2, 0, 1)
    base -= (10 * r2 ** 1.3)[:, :, None]
    return Image.fromarray(np.clip(base, 0, 255).astype("uint8"), "RGB")


def paste_shot(bg: Image.Image, shot: Path, top: int, width: int, center: bool = True,
               crop: tuple[float, float] | None = None) -> int:
    """按宽度贴图（可只截取纵向区间），返回图片底边 y。"""
    im = Image.open(shot).convert("RGB")
    if crop:
        t, b = crop
        im = im.crop((0, round(im.height * t), im.width, round(im.height * b)))
    scale = width / im.width
    im = im.resize((width, round(im.height * scale)), Image.LANCZOS)

    x = (W - im.width) // 2 if center else PAD
    shadow = Image.new("RGBA", (im.width + 80, im.height + 80), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [40, 48, 40 + im.width, 48 + im.height], 10, fill=(80, 68, 54, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))
    bg.paste(shadow, (x - 40, top - 40), shadow)

    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 10, fill=255)
    card = im.convert("RGBA")
    card.putalpha(mask)
    bg.paste(card, (x, top), card)

    d = ImageDraw.Draw(bg)
    d.rounded_rectangle([x, top, x + im.width - 1, top + im.height - 1], 10,
                        outline=(196, 190, 180), width=1)
    return top + im.height


def text(d: ImageDraw.ImageDraw, xy, s, f, fill=INK, anchor="la", spacing=0):
    if not spacing:
        d.text(xy, s, font=f, fill=fill, anchor=anchor)
        return
    x, y = xy
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill, anchor=anchor)
        x += f.getlength(ch) + spacing


def kicker(d: ImageDraw.ImageDraw, num: str, label: str) -> None:
    d.line([PAD, 168, PAD + 42, 168], fill=ORANGE, width=3)
    text(d, (PAD + 56, 152), label, font(MED, 25), GREY, spacing=3)
    text(d, (PAD, 232), num, font(BOLD, 118), (222, 216, 204))


def headline(d: ImageDraw.ImageDraw, y: int, s: str, size: int = 74, maxw: int = W - PAD * 2) -> int:
    f = font(BOLD, size)
    for ln in wrap(s, f, maxw):
        d.text((PAD, y), ln, font=f, fill=INK)
        y += round(size * 1.28)
    return y


def bullets(d: ImageDraw.ImageDraw, y: int, lines: list[str], size: int = 37) -> int:
    f = font(LIGHT, size)
    for ln in lines:
        d.rectangle([PAD, y + 12, PAD + 8, y + 22], fill=ORANGE)
        for i, part in enumerate(wrap(ln, f, W - PAD * 2 - 40)):
            d.text((PAD + 32, y), part, font=f, fill=(52, 50, 56))
            y += round(size * 1.5)
        y += 4
    return y


def stats_row(d: ImageDraw.ImageDraw, y: int, items: list[tuple[str, str]]) -> None:
    """底部数据条：大数字 + 小注，撑住下半屏。"""
    d.line([PAD, y - 44, W - PAD, y - 44], fill=LINE, width=1)
    colw = (W - PAD * 2) / max(1, len(items))
    for i, (val, cap) in enumerate(items):
        x = PAD + round(i * colw)
        d.text((x, y), val, font=font(BOLD, 56), fill=INK)
        d.text((x, y + 82), cap, font=font(LIGHT, 24), fill=GREY)


def footer(d: ImageDraw.ImageDraw, label: str) -> None:
    text(d, (PAD, H - 96), "炫影 · 服务端管家", font(MED, 24), (150, 144, 136))
    text(d, (W - PAD, H - 96), f"{label} / v1.1.0", font(MED, 24), (150, 144, 136), anchor="ra")


def scene_hook() -> Image.Image:
    bg = paper()
    d = ImageDraw.Draw(bg)
    text(d, (PAD, 600), "DAZZLING SHADOW", font(MED, 25), ORANGE, spacing=6)
    y = headline(d, 680, "开服这件事，\n一个窗口就够", 92)
    y += 36
    d.line([PAD, y, PAD + 120, y], fill=ORANGE, width=3)
    y += 44
    bullets(d, y, ["下载内核、开服关服、看日志", "插件前置自动补齐", "手机也能远程发指令"], 38)
    stats_row(d, H - 420, [("13", "服务端内核"), ("45 MB", "免安装包"), ("Win", "10 / 11")])
    footer(d, "01")
    return bg


def scene_shot(shot: str, num: str, label: str, head: str, lines: list[str],
               stats: list[tuple[str, str]], width: int = W - PAD * 2, top: int = 560,
               crop: tuple[float, float] | None = None) -> Image.Image:
    bg = paper()
    d = ImageDraw.Draw(bg)
    kicker(d, num, label)
    headline(d, 400, head)
    bottom = paste_shot(bg, SHOTS / shot, top, width, crop=crop)
    d = ImageDraw.Draw(bg)
    y = bottom + 64
    for ln in lines:
        d.text((PAD, y), ln, font=font(LIGHT, 33), fill=(56, 54, 60))
        y += 52
    stats_row(d, H - 300, stats)
    footer(d, num)
    return bg


def scene_theme() -> Image.Image:
    bg = paper()
    d = ImageDraw.Draw(bg)
    kicker(d, "07", "LOOK")
    y = headline(d, 400, "四套主题，中英双语")
    y += 24
    f = font(MED, 26)
    x = PAD
    for name, col in (("深空紫", (74, 58, 104)), ("暗夜翠", (40, 78, 70)),
                      ("晨雾浅色", (160, 148, 128)), ("暮色青", (44, 72, 92))):
        w = int(f.getlength(name)) + 44
        d.rounded_rectangle([x, y, x + w, y + 52], 26, fill=col)
        text(d, (x + 22, y + 10), name, f, (245, 242, 236))
        x += w + 14
    top = y + 96
    half = (W - PAD * 2 - 28) // 2

    def place(path: Path, x: int, w: int) -> int:
        im = Image.open(path).convert("RGB")
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 10, fill=255)
        card = im.convert("RGBA")
        card.putalpha(mask)
        bg.paste(card, (x, top), card)
        ImageDraw.Draw(bg).rounded_rectangle(
            [x, top, x + im.width - 1, top + im.height - 1], 10, outline=(196, 190, 180), width=1)
        return top + im.height

    b1 = place(SHOTS / "10-主题-晨雾浅色.png", PAD, half)
    b2 = place(SHOTS / "13-英文界面.png", PAD + half + 28, half)
    cap = font(MED, 25)
    d.text((PAD, b1 + 16), "晨雾浅色 · 中文", font=cap, fill=GREY)
    d.text((PAD + half + 28, b1 + 16), "深空紫 · English", font=cap, fill=GREY)

    q = font(LIGHT, 40)
    for i, ln in enumerate(["换主题不用重启，", "切语言不用重进。"]):
        d.text((PAD, b1 + 130 + i * 66), ln, font=q, fill=(58, 56, 62))
    stats_row(d, H - 360, [("4", "套主题"), ("2", "种语言"), ("0", "需重启")])
    footer(d, "07")
    return bg


def scene_cta() -> Image.Image:
    bg = paper()
    d = ImageDraw.Draw(bg)
    text(d, (PAD, 420), "公测版已开放", font(LIGHT, 44), GREY)
    text(d, (PAD, 500), "现在就能装", font(BOLD, 110), INK)
    d.line([PAD, 660, PAD + 120, 660], fill=ORANGE, width=4)
    text(d, (PAD, 700), "dazzlingshadow", font(BOLD, 52), INK)
    text(d, (PAD, 768), ".rth1.xyz", font(BOLD, 52), ORANGE)

    f = font(MED, 27)
    items = ["Windows 10 / 11 x64", "单文件免安装 45 MB", "开源 MIT 许可"]
    y = 900
    for it in items:
        d.rounded_rectangle([PAD, y, W - PAD, y + 76], 14, fill=(250, 248, 243),
                            outline=LINE, width=1)
        d.ellipse([PAD + 24, y + 32, PAD + 36, y + 44], fill=ORANGE)
        text(d, (PAD + 54, y + 22), it, f, (60, 58, 62))
        y += 92
    text(d, (PAD, 1260), "三步开始", font(MED, 28), ORANGE)
    steps = [("01", "下载 exe，双击运行"), ("02", "下载中心挑内核"),
             ("03", "添加为服务端，点启动")]
    sf, nf = font(LIGHT, 32), font(BOLD, 30)
    yy = 1320
    for num, label in steps:
        d.text((PAD, yy), num, font=nf, fill=ORANGE)
        d.text((PAD + 76, yy - 2), label, font=sf, fill=(52, 50, 56))
        yy += 66
    text(d, (PAD, H - 170), "13 个内核 · 插件自动带前置 · QQ 机器人", font(LIGHT, 27), GREY)
    footer(d, "END")
    return bg


SCENES_DEF = [
    scene_hook,
    lambda: scene_shot("34-中文-下载中心.png", "02", "DOWNLOAD", "13 个内核，点一下就下",
                       ["原版 / Paper / Purpur / Fabric / Mohist 都在里面",
                        "版本列表从新到旧，默认选中最新"],
                       [("13", "服务端内核"), ("104", "可选版本"), ("0", "手动解压")],
                       crop=(0.0, 0.62)),
    lambda: scene_shot("40b-中文-插件下载-前置.png", "03", "PLUGINS", "前置，它自己会装",
                       ["读 Modrinth 的依赖声明，只装必需项",
                        "ViaBackwards 自动带上 ViaVersion"],
                       [("2 层", "依赖递归"), ("自动", "补齐前置"), ("原源", "Modrinth")]),
    lambda: scene_shot("35-中文-启动脚本.png", "04", "SCRIPT", "参数照着填，不用背",
                       ["Aikar G1GC / ZGC / 基础参数三档",
                        "Linux 与 Windows 各出一份"],
                       [("3 档", "GC 方案"), ("2 种", "脚本格式"), ("8G", "默认内存")]),
    lambda: scene_shot("27-软件内展示-BlueMap面板.png", "05", "PANELS", "插件面板，开在软件里",
                       ["BlueMap / Dynmap / Plan / CMI 自动识别",
                        "右键切换「软件内 / 浏览器」展示"],
                       [("4 个", "常见面板"), ("免切", "浏览器"), ("常驻", "状态列")]),
    lambda: scene_shot("33-中文-设置BOT.png", "06", "REMOTE", "不在电脑前，也能管",
                       ["QQ 机器人直连，不需要公网 IP",
                        "手机打开 /m，看状态、发指令"],
                       [("免", "公网 IP"), ("2 种", "机器人协议"), ("手机", "即可操作")],
                       crop=(0.0, 0.72)),
    scene_theme,
    scene_cta,
]

DURATIONS = [3.0] + [3.0] * 5 + [3.4, 3.4]
PUSH = [0.0] + [0.035] * 7


def render_scenes() -> list[Image.Image]:
    SCENES.mkdir(parents=True, exist_ok=True)
    out = []
    for i, fn in enumerate(SCENES_DEF):
        img = fn().convert("RGB")
        img.save(SCENES / f"{i:02d}.png")
        out.append(img)
        print("scene", i, flush=True)
    return out


def build_frames(images: list[Image.Image]) -> int:
    fps, fade = 30, 0.45
    FADE = round(fade * fps)
    fdir = OUT / "frames"
    shutil.rmtree(fdir, ignore_errors=True)
    fdir.mkdir(parents=True)

    total = 0
    tail: list[Image.Image] = []
    for si, (im, dur, pz) in enumerate(zip(images, DURATIONS, PUSH)):
        big = im.resize((round(W * 1.05), round(H * 1.05)), Image.LANCZOS).convert("RGB")
        n = round(dur * fps)
        start = max(0, total - FADE) if si else 0
        for f in range(n):
            z = 1.0 + pz * (f / max(1, n - 1))
            cw, ch = round(big.width / z), round(big.height / z)
            left, top = (big.width - cw) // 2, (big.height - ch) // 2
            frame = big.crop((left, top, left + cw, top + ch)).resize((W, H), Image.BICUBIC)
            pos = start + f
            if si and f < FADE and f < len(tail):
                frame = Image.blend(tail[f], frame, (f + 1) / (FADE + 1))
            frame.save(fdir / f"{pos:04d}.png", compress_level=1)
        total = start + n
        tail = [Image.open(fdir / f"{i:04d}.png").convert("RGB")
                for i in range(max(0, total - FADE), total)]
        del big
        print("clip", si, total, flush=True)
    return total


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    reuse = os.environ.get("PROMO_REUSE") == "1"
    if reuse and all((SCENES / f"{i:02d}.png").exists() for i in range(len(SCENES_DEF))):
        images = [Image.open(SCENES / f"{i:02d}.png").convert("RGB")
                  for i in range(len(SCENES_DEF))]
        print("reuse scenes")
    else:
        images = render_scenes()

    total = build_frames(images)
    out = OUT / "DazzlingShadow-竖屏短片.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30",
                    "-i", str(OUT / "frames" / "%04d.png"),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], check=True)
    shutil.rmtree(OUT / "frames", ignore_errors=True)
    print("video", out, round(out.stat().st_size / 1048576, 2), "MB", round(total / 30, 1), "s")


if __name__ == "__main__":
    main()