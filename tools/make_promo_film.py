"""横屏公测宣传片：虚化氛围底 + 居中窗口 + 底部字幕条。

    python3 tools/make_promo_film.py

输出 ../公测宣传/DazzlingShadow-横屏公测片.mp4（1920×1080 / 30fps）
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
OUT = ROOT.parent / "公测宣传" / "横屏片"
SCENES = OUT / "scenes"

W, H = 1920, 1080
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
LIGHT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Light.ttc"

WHITE = (244, 244, 248)
GREY = (168, 170, 186)
ORANGE = (232, 122, 78)
PAD = 96


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size, index=2)


def wrap(s: str, f: ImageFont.FreeTypeFont, maxw: int) -> list[str]:
    out, cur = [], ""
    for ch in s:
        if cur and f.getlength(cur + ch) > maxw:
            out.append(cur)
            cur = ch
        else:
            cur += ch
    out.append(cur)
    return out


def cover(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    w, h = size
    scale = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    x = (im.width - w) // 2
    y = (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def backdrop(path: Path) -> Image.Image:
    """把截图放大虚化当氛围底，再压暗，保证前景文字可读。"""
    im = cover(Image.open(path).convert("RGB"), (W, H))
    im = im.filter(ImageFilter.GaussianBlur(46))
    arr = np.asarray(im, dtype=np.float32) * 0.55
    gx = np.linspace(-1, 1, W)[None, :]
    gy = np.linspace(-1, 1, H)[:, None]
    arr *= (1 - 0.22 * np.clip((gx ** 2 + gy ** 2) / 2, 0, 1))[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB")


def window_card(shot: Path, box: tuple[int, int, int, int], title: str) -> Image.Image:
    """把截图装进一个带标题栏的窗口卡，返回 RGBA。"""
    x, y, bw, bh = box
    im = Image.open(shot).convert("RGB")
    scale = min(bw / im.width, bh / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)

    bar = 38
    card = Image.new("RGBA", (im.width, im.height + bar), (26, 25, 33, 255))
    card.paste(im, (0, bar))
    d = ImageDraw.Draw(card)
    for i, col in enumerate(((255, 106, 92), (250, 190, 80), (108, 200, 120))):
        cx = 20 + i * 22
        d.ellipse([cx - 6, bar // 2 - 6, cx + 6, bar // 2 + 6], fill=col)
    d.text((86, 9), title, font=font(MED, 17), fill=(150, 148, 162))
    d.line([0, bar, card.width, bar], fill=(44, 42, 54), width=1)

    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card.width - 1, card.height - 1], 12, fill=255)
    card.putalpha(mask)
    return card


def compose_window(shot: str, title: str, num: str, label: str, head: str, sub: str,
                   box: tuple[int, int, int, int] = (300, 70, 1320, 720)) -> Image.Image:
    bg = backdrop(SHOTS / shot)
    card = window_card(SHOTS / shot, box, title)

    x = (W - card.width) // 2
    y = box[1]
    shadow = Image.new("RGBA", (card.width + 160, card.height + 160), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [80, 92, 80 + card.width, 92 + card.height], 16, fill=(0, 0, 0, 165))
    shadow = shadow.filter(ImageFilter.GaussianBlur(48))
    bg.paste(shadow, (x - 80, y - 80), shadow)
    bg.paste(card, (x, y), card)

    d = ImageDraw.Draw(bg)
    # 底部字幕区：渐变压暗，保证文字稳
    band = Image.new("L", (1, H))
    for i in range(H):
        t = i / (H - 1)
        band.putpixel((0, i), 0 if t < 0.58 else int(232 * ((t - 0.58) / 0.42) ** 1.1))
    band = band.resize((W, H))
    bg.paste(Image.new("RGB", (W, H), (7, 6, 11)), (0, 0), band)

    d = ImageDraw.Draw(bg)
    d.rectangle([PAD - 34, 900, PAD - 28, 1052], fill=ORANGE)
    d.text((PAD, 892), f"{num}　{label}", font=font(MED, 22), fill=ORANGE)
    d.text((PAD, 930), head, font=font(BOLD, 48), fill=WHITE)
    f2 = font(LIGHT, 25)
    yy = 996
    for ln in wrap(sub, f2, 1220)[:2]:
        d.text((PAD, yy), ln, font=f2, fill=(176, 176, 194))
        yy += 36

    d.text((W - PAD, 92), "v1.1.0　公测", font=font(MED, 22), fill=(186, 184, 200), anchor="ra")
    return bg


def compose_title() -> Image.Image:
    shot = SHOTS / "31-中文-概览.png"
    bg = backdrop(shot)
    d = ImageDraw.Draw(bg)
    d.ellipse([PAD, 300, PAD + 14, 314], fill=ORANGE)
    d.text((PAD + 28, 294), "DAZZLING SHADOW", font=font(MED, 22), fill=(206, 202, 216))

    d.text((PAD, 358), "炫影 · 服务端管家", font=font(BOLD, 92), fill=WHITE)
    sub = font(LIGHT, 33)
    y = 492
    for ln in wrap("下载、开服、看日志、连机器人，都在同一个窗口里完成。", sub, 700):
        d.text((PAD, y), ln, font=sub, fill=(198, 196, 212))
        y += 50

    chips = ["v1.1.0 公测", "Windows 10 / 11", "45 MB 免安装"]
    f = font(MED, 23)
    x = PAD
    for c in chips:
        w = int(f.getlength(c)) + 44
        d.rounded_rectangle([x, y + 40, x + w, y + 84], 22, fill=(30, 28, 40),
                            outline=(96, 92, 120), width=1)
        d.text((x + 22, y + 52), c, font=f, fill=(212, 208, 226))
        x += w + 14

    card = window_card(shot, (620, 120, 1240, 560), "Dazzling Shadow Server Deck")
    cx = W - 150 - card.width
    shadow = Image.new("RGBA", (card.width + 160, card.height + 160), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [80, 92, 80 + card.width, 92 + card.height], 16, fill=(0, 0, 0, 170))
    shadow = shadow.filter(ImageFilter.GaussianBlur(50))
    bg.paste(shadow, (cx - 80, 120 - 80), shadow)
    bg.paste(card, (cx, 120), card)
    return bg


def compose_end() -> Image.Image:
    bg = backdrop(SHOTS / "34-中文-下载中心.png")

    # 右侧露出半个窗口，制造纵深，避免右半屏空
    card = window_card(SHOTS / "31-中文-概览.png", (0, 0, 1040, 640), "Dazzling Shadow Server Deck")
    shadow = Image.new("RGBA", (card.width + 160, card.height + 160), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [80, 92, 80 + card.width, 92 + card.height], 16, fill=(0, 0, 0, 180))
    shadow = shadow.filter(ImageFilter.GaussianBlur(52))
    cx, cy = 1120, 200
    bg.paste(shadow, (cx - 80, cy - 80), shadow)
    bg.paste(card, (cx, cy), card)

    # 左半压一层暗幕，保证文字压得住
    veil = Image.new("L", (W, H), 0)
    g = ImageDraw.Draw(veil)
    for i in range(W):
        g.line([(i, 0), (i, H)], fill=max(0, 150 - int(i * 150 / 1250)))
    bg.paste(Image.new("RGB", (W, H), (7, 6, 11)), (0, 0), veil)

    d = ImageDraw.Draw(bg)
    d.text((PAD, 330), "公测版已开放下载", font=font(LIGHT, 40), fill=(198, 196, 210))
    d.text((PAD, 396), "现在就能装", font=font(BOLD, 96), fill=WHITE)
    d.line([PAD, 534, PAD + 140, 534], fill=ORANGE, width=5)
    d.text((PAD, 578), "dazzlingshadow.rth1.xyz", font=font(MED, 44), fill=(198, 174, 240))

    f = font(MED, 23)
    x = PAD
    for c in ("Windows 10 / 11 x64", "完整版 160 MB", "Lite 45 MB"):
        w = int(f.getlength(c)) + 42
        d.rounded_rectangle([x, 676, x + w, 722], 23, fill=(32, 30, 42),
                            outline=(100, 96, 124), width=1)
        d.text((x + 21, 687), c, font=f, fill=(216, 212, 230))
        x += w + 14

    d.text((PAD, 782), "13 个内核　·　插件自动带前置　·　QQ 机器人远程",
           font=font(LIGHT, 26), fill=(170, 168, 186))
    d.text((PAD, 1006), "MIT License　·　Minecraft 是 Mojang Studios 的商标",
           font=font(LIGHT, 20), fill=(138, 136, 152))
    return bg


SCENES_DEF = [
    compose_title,
    lambda: compose_window("31-中文-概览.png", "概览 · Overview", "01", "实例总览",
                           "多开也不乱", "运行中 / 已停止标在列表里，点一下切换实例",
                           box=(200, 92, 1520, 720)),
    lambda: compose_window("34-中文-下载中心.png", "下载中心 · Download", "02", "内核下载",
                           "13 个内核，一键下完",
                           "原版、Paper、Folia、Purpur、Fabric、Mohist 等 13 个，版本自动排最新",
                           box=(200, 92, 1520, 720)),
    lambda: compose_window("40b-中文-插件下载-前置.png", "插件 · Plugins", "03", "插件前置",
                           "前置，它自己会装",
                           "读 Modrinth 依赖声明，ViaBackwards 会自动带上 ViaVersion",
                           box=(200, 92, 1520, 720)),
    lambda: compose_window("35-中文-启动脚本.png", "启动脚本 · Script", "04", "启动脚本",
                           "Aikar 参数，照着填好",
                           "G1GC / ZGC / 基础三档，Linux 与 Windows 各出一份",
                           box=(200, 92, 1520, 720)),
    lambda: compose_window("27-软件内展示-BlueMap面板.png", "插件面板 · Panel", "05", "插件面板",
                           "面板直接开在软件里",
                           "BlueMap / Dynmap / Plan / CMI 自动识别，右键切换展示方式",
                           box=(200, 60, 1520, 760)),
    lambda: compose_window("33-中文-设置BOT.png", "机器人 · BOT", "06", "远程控制",
                           "不在电脑前，也能管",
                           "QQ 机器人直连免公网 IP，手机打开 /m 就能发指令",
                           box=(200, 60, 1520, 760)),
    lambda: compose_window("10-主题-晨雾浅色.png", "主题 · Theme", "07", "主题与语言",
                           "四套主题，中英双语",
                           "深空紫 / 暗夜翠 / 晨雾浅色 / 暮色青，热切换不重启",
                           box=(200, 92, 1520, 720)),
    compose_end,
]

DURATIONS = [3.6] + [3.4] * 7 + [4.0]
PUSH = [0.0] + [0.03] * 8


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
    fps, fade = 30, 0.3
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
    out = OUT / "DazzlingShadow-横屏公测片.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30",
                    "-i", str(OUT / "frames" / "%04d.png"),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], check=True)
    shutil.rmtree(OUT / "frames", ignore_errors=True)
    print("video", out, round(out.stat().st_size / 1048576, 2), "MB", round(total / 30, 1), "s")


if __name__ == "__main__":
    main()