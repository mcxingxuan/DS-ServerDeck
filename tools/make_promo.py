"""公测宣传片（柔和风格）。

    python3 tools/make_promo.py                  # 渲染场景 + 逐帧推镜 + 编码
    PROMO_REUSE=1 python3 tools/make_promo.py     # 复用已有场景图，只重排成片

输出 ../公测宣传/DazzlingShadow-公测宣传.mp4（1920×1080 / 30fps）
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT.parent / "预览图"
OUT = ROOT.parent / "公测宣传"
SCENES = OUT / "scenes"

W, H = 1920, 1080
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
LIGHT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Light.ttc"

INK = (238, 236, 246)
SOFT = (176, 180, 200)
FAINT = (132, 138, 160)
ACCENT = (166, 150, 226)
ACCENT2 = (150, 190, 214)


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size, index=2)  # index 2 = 简体中文字形


def wrap(s: str, f: ImageFont.FreeTypeFont, maxw: int) -> list[str]:
    lines, cur = [], ""
    for ch in s:
        if f.getlength(cur + ch) > maxw and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def background() -> Image.Image:
    """低饱和渐变底 + 柔光叠加 + 轻暗角，整体安静但通透。"""
    import numpy as np

    top, bot = (48, 43, 66), (15, 16, 24)
    ys = (np.linspace(0, 1, H) ** 0.9)[:, None]
    arr = (np.array(top)[None, None, :] * (1 - ys[:, :, None])
           + np.array(bot)[None, None, :] * ys[:, :, None])
    arr = np.repeat(arr, W, axis=1).astype(np.float32)

    # 柔光：小尺寸绘制再放大，叠加而非覆盖
    sw, sh = W // 4, H // 4
    layer = Image.new("RGB", (sw, sh), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for cx, cy, r, color, strength in (
        (0.16, -0.08, 0.60, (150, 120, 210), 0.62),
        (0.94, 0.14, 0.52, (120, 160, 196), 0.46),
        (0.70, 1.06, 0.56, (198, 152, 178), 0.34),
    ):
        x, y, rr = cx * sw, cy * sh, r * sh
        d.ellipse([x - rr, y - rr, x + rr, y + rr],
                  fill=tuple(int(c * strength) for c in color))
    glow = np.asarray(
        layer.filter(ImageFilter.GaussianBlur(34)).resize((W, H), Image.BICUBIC),
        dtype=np.float32)
    arr += glow * 0.62

    # 轻暗角：中心 1.0，四角 0.72
    gx = np.linspace(-1, 1, W)[None, :]
    gy = np.linspace(-1, 1, H)[:, None]
    r2 = np.clip((gx ** 2 + gy ** 2) / 2, 0, 1)
    arr *= (1 - 0.28 * r2 ** 1.2)[:, :, None]

    return Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB")


def rounded(im: Image.Image, radius: int = 14) -> Image.Image:
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.size[0] - 1, im.size[1] - 1], radius, fill=255)
    out = im.convert("RGBA")
    out.putalpha(mask)
    return out


def paste_shot(bg: Image.Image, shot: Path, box: tuple[int, int, int, int]) -> None:
    x, y, bw, bh = box
    im = Image.open(shot).convert("RGB")
    scale = min(bw / im.width, bh / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    card = rounded(im, 14)

    shadow = Image.new("RGBA", (card.width + 120, card.height + 120), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [60, 66, 60 + card.width, 66 + card.height], 16, fill=(0, 0, 0, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(34))

    px, py = x + (bw - card.width) // 2, y + (bh - card.height) // 2
    bg.paste(shadow, (px - 60, py - 60), shadow)

    edge = Image.new("RGB", (card.width + 2, card.height + 2), (58, 56, 78))
    bg.paste(edge, (px - 1, py - 1))
    bg.paste(card, (px, py), card)


def text(d: ImageDraw.ImageDraw, xy: tuple[int, int], s: str, f: ImageFont.FreeTypeFont,
         fill=INK, anchor: str = "la", spacing: int = 0) -> None:
    if not spacing:
        d.text(xy, s, font=f, fill=fill, anchor=anchor)
        return
    x, y = xy
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill, anchor=anchor)
        x += f.getlength(ch) + spacing


def brand(d: ImageDraw.ImageDraw, x: int, y: int) -> None:
    d.ellipse([x, y + 5, x + 11, y + 16], fill=ACCENT)
    text(d, (x + 22, y), "DAZZLING SHADOW", font(MED, 19), (168, 166, 190), spacing=4)


def scene_title() -> Image.Image:
    bg = background()
    d = ImageDraw.Draw(bg)
    brand(d, 150, 150)
    text(d, (150, 330), "炫影 · 服务端管家", font(BOLD, 104), INK)
    text(d, (154, 476), "把 Minecraft 服务端，收进一个安静的窗口", font(LIGHT, 40), SOFT)
    d.line([150, 566, 300, 566], fill=(96, 92, 124), width=2)
    text(d, (150, 600), "v1.1.0　公测", font(MED, 26), ACCENT)
    d.line([150, 858, 670, 858], fill=(52, 52, 68), width=2)
    text(d, (150, 888), "Windows 10 / 11 x64　·　单文件免安装　·　45 MB", font(LIGHT, 26), FAINT)
    return bg


def scene_feature(shot: str, kicker: str, headline: str, lines: list[str]) -> Image.Image:
    bg = background()
    d = ImageDraw.Draw(bg)
    brand(d, 120, 104)
    text(d, (120, 208), kicker, font(MED, 24), ACCENT2, spacing=4)

    hf = font(BOLD, 58)
    y = 262
    for ln in wrap(headline, hf, 660):
        text(d, (120, y), ln, hf, INK)
        y += 76

    bf = font(LIGHT, 31)
    hang = int(bf.getlength("·  "))
    y += 22
    for line in lines:
        for i, part in enumerate(wrap(line, bf, 660 - hang)):
            x = 122 if i == 0 else 122 + hang
            text(d, (x, y), ("·  " if i == 0 else "") + part, bf, (188, 192, 210))
            y += 48
        y += 10

    paste_shot(bg, SHOTS / shot, (840, 130, 980, 790))
    return bg


def scene_duo(a: str, b: str, kicker: str, headline: str) -> Image.Image:
    bg = background()
    d = ImageDraw.Draw(bg)
    brand(d, 120, 104)
    text(d, (120, 208), kicker, font(MED, 24), ACCENT2, spacing=4)
    text(d, (120, 262), headline, font(BOLD, 58), INK)

    cf = font(MED, 24)
    x = 122
    for label, color in (("深空紫", (92, 74, 128)), ("暗夜翠", (52, 96, 88)),
                         ("晨雾浅色", (176, 168, 152)), ("暮色青", (56, 88, 108))):
        w = int(cf.getlength(label)) + 46
        d.rounded_rectangle([x, 356, x + w, 404], 24, fill=color)
        text(d, (x + 23, 368), label, cf, (238, 236, 244))
        x += w + 16

    paste_shot(bg, SHOTS / a, (110, 452, 800, 500))
    paste_shot(bg, SHOTS / b, (1010, 452, 800, 500))
    return bg


def scene_outro() -> Image.Image:
    bg = background()
    d = ImageDraw.Draw(bg)
    brand(d, 150, 160)
    text(d, (150, 340), "公测版，现在可以装了", font(BOLD, 84), INK)
    text(d, (154, 474), "dazzlingshadow.rth1.xyz", font(MED, 54), (172, 186, 224))
    d.line([150, 570, 300, 570], fill=(96, 92, 124), width=2)
    text(d, (150, 606), "13 个内核　·　插件自动带前置　·　机器人远程控制",
         font(LIGHT, 31), SOFT)

    f = font(MED, 25)
    for i, label in enumerate(("Windows 10 / 11 x64", "完整版 160 MB　Lite 45 MB")):
        w = int(f.getlength(label)) + 44
        x = 150 + i * 420
        d.rounded_rectangle([x, 704, x + w, 752], 24, fill=(38, 34, 52),
                            outline=(88, 82, 116), width=1)
        text(d, (x + 22, 716), label, f, (196, 194, 214))

    text(d, (150, 930), "MIT License　·　Minecraft 是 Mojang Studios 的商标", font(LIGHT, 23), FAINT)
    return bg


SCENE_LIST = [
    scene_title,
    lambda: scene_feature("31-中文-概览.png", "MULTI-INSTANCE", "多开也不乱",
                          ["左侧实例列表，运行中 / 已停止一眼看清",
                           "概览、控制台、插件、设置四页",
                           "日志按 UTF-8 / GB18030 自适应解码"]),
    lambda: scene_feature("34-中文-下载中心.png", "DOWNLOAD CENTER", "13 个内核，一键下完",
                          ["原版 / Paper / Folia / Purpur / Leaves",
                           "Fabric / Mohist / Youer / Silkard / Leaf",
                           "Mili / Spigot，Lophine 与 Lecithin 单列"]),
    lambda: scene_feature("40b-中文-插件下载-前置.png", "DEPENDENCIES", "前置自动带上",
                          ["读 Modrinth 依赖声明，只装必需项",
                           "递归两层：ViaBackwards 自带 ViaVersion",
                           "PlaceholderAPI / Vault 一键装好"]),
    lambda: scene_feature("35-中文-启动脚本.png", "STARTUP SCRIPT", "脚本与官网同款",
                          ["Aikar G1GC / ZGC / 基础参数三档",
                           "MIN_RAM=8G、--nogui、read -r 全对齐",
                           "Linux / Windows 双格式，可直接存盘"]),
    lambda: scene_feature("27-软件内展示-BlueMap面板.png", "WEB PANELS", "面板开在软件里",
                          ["BlueMap / Dynmap / Plan / CMI 自动识别",
                           "右键「在软件内展示」，不用切浏览器",
                           "状态列常驻「◎ 软件内展示中」"]),
    lambda: scene_feature("33-中文-设置BOT.png", "REMOTE", "不在电脑前也能管",
                          ["QQ 官方机器人直连，不需要公网 IP",
                           "兼容 OneBot v11（NapCat / Lagrange）",
                           "手机打开 /m 就能看状态发指令"]),
    lambda: scene_duo("10-主题-晨雾浅色.png", "13-英文界面.png", "LOOK & FEEL",
                      "四套主题，中英双语"),
    scene_outro,
]

DURATIONS = [3.2] + [4.0] * 5 + [4.2, 4.4]
PUSH = [0.0] + [0.045] * 7 + [0.04]


def render_scenes() -> list[Image.Image]:
    SCENES.mkdir(parents=True, exist_ok=True)
    images = []
    for i, fn in enumerate(SCENE_LIST):
        img = fn().convert("RGB")
        img.save(SCENES / f"{i:02d}.png")
        images.append(img)
        print("scene", i, flush=True)
    return images


def build_frames(images: list[Image.Image]) -> int:
    fps, fade = 30, 0.5
    FADE = round(fade * fps)
    fdir = OUT / "frames"
    shutil.rmtree(fdir, ignore_errors=True)
    fdir.mkdir(parents=True)

    total = 0
    tail: list[Image.Image] = []
    for si, (im, dur, pz) in enumerate(zip(images, DURATIONS, PUSH)):
        big = im.resize((round(W * 1.06), round(H * 1.06)), Image.LANCZOS).convert("RGB")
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
    if reuse and all((SCENES / f"{i:02d}.png").exists() for i in range(len(SCENE_LIST))):
        images = [Image.open(SCENES / f"{i:02d}.png").convert("RGB")
                  for i in range(len(SCENE_LIST))]
        print("reuse scenes")
    else:
        images = render_scenes()

    total = build_frames(images)

    out = OUT / "DazzlingShadow-公测宣传.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30",
           "-i", str(OUT / "frames" / "%04d.png"),
           "-c:v", "libx264", "-preset", "medium", "-crf", "21",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    shutil.rmtree(OUT / "frames", ignore_errors=True)
    print("video", out, round(out.stat().st_size / 1048576, 1), "MB", round(total / 30, 1), "s")


if __name__ == "__main__":
    main()