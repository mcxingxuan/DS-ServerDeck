"""把 Explanation.md 生成单文件 HTML（内联样式 + 内联截图，双击即可看）。

    python3 tools/build_help_html.py

输出：../帮助文档.html
"""
from __future__ import annotations

import base64
import io
import re
from pathlib import Path

import markdown
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Explanation.md"
OUT = ROOT.parent / "帮助文档.html"
SHOTS = ROOT.parent / "预览图"

# 章节 → 配图（放在该标题下面）
FIGURES = {
    "## 4. 界面导览": "31-中文-概览.png",
    "## 6. 下载中心": "34-中文-下载中心.png",
    "### 插件页": "40b-中文-插件下载-前置.png",
    "## 8. 启动脚本生成器": "35-中文-启动脚本.png",
    "## 11. 机器人与手机远程控制": "33-中文-设置BOT.png",
    "## 12. 主题、语言与液态背景": "10-主题-晨雾浅色.png",
}

CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body {
  margin: 0; padding: 48px 24px 80px;
  background: radial-gradient(1200px 600px at 15% -10%, #2b2150 0%, #12101c 45%, #0b0a12 100%);
  color: #e8ecf5;
  font: 15.5px/1.75 "Noto Sans SC", "Microsoft YaHei", "PingFang SC", system-ui, sans-serif;
}
main { max-width: 900px; margin: 0 auto; }
h1 {
  font-size: 34px; line-height: 1.3; margin: 0 0 6px;
  background: linear-gradient(92deg, #b79bff, #7ee0ff 55%, #ffb3e6);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
h2 {
  font-size: 23px; margin: 46px 0 14px; padding-bottom: 8px;
  border-bottom: 1px solid rgba(255,255,255,.10);
}
h3 { font-size: 17.5px; margin: 26px 0 8px; color: #cfd6e6; }
p, li { color: #ccd3e2; }
strong { color: #fff; }
a { color: #8fb8ff; text-decoration: none; border-bottom: 1px solid rgba(143,184,255,.35); }
a:hover { border-bottom-color: #8fb8ff; }
blockquote {
  margin: 16px 0; padding: 12px 16px; border-left: 3px solid #7c5cff;
  background: rgba(124,92,255,.10); border-radius: 0 10px 10px 0; color: #c9d0e0;
}
blockquote p { margin: 4px 0; }
code {
  background: rgba(255,255,255,.08); padding: 2px 6px; border-radius: 5px;
  font: 13.5px/1.5 ui-monospace, "Cascadia Code", Consolas, monospace; color: #ffd9a8;
}
pre {
  background: #0d0c14; border: 1px solid rgba(255,255,255,.08); border-radius: 12px;
  padding: 14px 16px; overflow-x: auto;
}
pre code { background: none; padding: 0; color: #cfe3ff; }
table {
  width: 100%; border-collapse: collapse; margin: 18px 0; font-size: 14.5px;
  border: 1px solid rgba(255,255,255,.10); border-radius: 12px; overflow: hidden;
}
th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid rgba(255,255,255,.07); vertical-align: top; }
th { background: rgba(255,255,255,.05); color: #fff; font-weight: 600; }
tr:last-child td { border-bottom: 0; }
figure { margin: 20px 0 26px; }
figure img {
  width: 100%; border-radius: 12px; display: block;
  border: 1px solid rgba(255,255,255,.10); box-shadow: 0 18px 46px rgba(0,0,0,.45);
}
figcaption { margin-top: 8px; font-size: 13px; color: #8b93a7; text-align: center; }
hr { border: 0; border-top: 1px solid rgba(255,255,255,.08); margin: 34px 0; }
.toc { background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.08);
       border-radius: 14px; padding: 16px 22px; }
.toc ol { margin: 6px 0; padding-left: 20px; }
@media print {
  body { background: #fff; color: #111; }
  h1 { color: #4b3aa6; -webkit-text-fill-color: #4b3aa6; }
  h2, h3, p, li, td, th { color: #111; }
  table, pre, figure img { border-color: #ccc; }
}
"""


def embed(path: Path, width: int = 1280, quality: int = 82) -> str:
    img = Image.open(path).convert("RGB")
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    data = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/jpeg;base64,{data}"


def main() -> None:
    text = SRC.read_text(encoding="utf-8")
    for heading, shot in FIGURES.items():
        file = SHOTS / shot
        if not file.exists():
            print("skip missing", shot)
            continue
        fig = (f"\n<figure><img alt=\"{shot}\" src=\"{embed(file)}\">"
               f"<figcaption>{shot.rsplit('.', 1)[0]}</figcaption></figure>\n")
        text = text.replace(heading + "\n", heading + "\n" + fig, 1)

    body = markdown.markdown(
        text,
        extensions=["tables", "fenced_code", "sane_lists", "md_in_html", "nl2br"],
    )
    # 目录块加个卡片样式
    body = body.replace("<ol>", '<ol class="toc-list">', 1)

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>炫影 · 服务端管家 使用手册 v1.0.0</title>
<style>{CSS}</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""
    OUT.write_text(html, encoding="utf-8")
    print("html", OUT, f"{OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()