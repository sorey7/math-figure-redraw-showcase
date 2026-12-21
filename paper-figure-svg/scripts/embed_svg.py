# -*- coding: utf-8 -*-
"""把「忠实重绘」的位图封成 1:1 毫米尺寸的 SVG（位图内嵌），落进 figs\\final。

为什么内嵌而不是矢量化：这张是按原照片重画的线描，交给 AI 生成时就是位图；
本机没有可靠的描线矢量化工具，硬描会把细线描断。内嵌后仍是 .svg 单文件，
带 mm 物理尺寸，打印 1:1。

2026-12-12 徐老师返工（第 3 题「不是我选的那张」）：根因不是换了源图，是 300dpi + 二值
把 1489px 的原图压到 449px、细线断成虚线、字糊、底座被切。改法：
  * 内嵌分辨率提到 **600dpi**（38mm→898px），细节保住；
  * 默认 **8bit 灰度**（白底、纯黑线，只留抗锯齿），不再硬二值；要 1bit 用 --1bit；
  * 白边从 0.5mm 加到 **0.8mm**，紧裁不再切到基座边角；
  * 对比拉伸窗 (40,200) 把纸底灰压成纯白、墨线压成纯黑。
"""
import argparse
import base64
import io
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SRC = os.path.join(ROOT, "src", "gen", "忠实重绘.png")
DEFAULT_OUT = os.path.join(ROOT, "figs", "final", "q03.svg")


def build(src, out, dpi=600, gray=True, pad_mm=0.8, target_w_mm=38.0, thr=150, verbose=True):
    mm_per_px = 25.4 / dpi
    im = Image.open(src).convert("L")
    a = np.array(im)
    ys, xs = np.where(a < 200)
    if not len(xs):
        raise SystemExit("!! 源图全白：%s" % src)
    pad = int(round(pad_mm / mm_per_px))
    box = (max(0, xs.min() - pad), max(0, ys.min() - pad),
           min(im.width, xs.max() + pad + 1), min(im.height, ys.max() + pad + 1))
    crop = im.crop(box)
    px_w = max(1, round(target_w_mm / mm_per_px))
    px_h = max(1, round(px_w * crop.height / crop.width))
    w_mm, h_mm = px_w * mm_per_px, px_h * mm_per_px
    small = crop.resize((px_w, px_h), Image.LANCZOS)

    if gray:
        s = np.array(small, dtype=np.float32)
        s = (s - 40) / (200 - 40) * 255          # 纸底灰→白、墨线→黑
        small = Image.fromarray(np.clip(s, 0, 255).astype(np.uint8), "L")
    else:
        small = small.point(lambda v: 0 if v < thr else 255, mode="1")

    buf = io.BytesIO()
    small.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode()

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w_mm:.2f}mm" height="{h_mm:.2f}mm" '
        f'viewBox="0 0 {px_w} {px_h}">\n'
        f'<image x="0" y="0" width="{px_w}" height="{px_h}" '
        f'xlink:href="data:image/png;base64,{b64}"/>\n'
        f'</svg>\n'
    )
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    if verbose:
        print(f"{os.path.basename(out)}  {w_mm:.2f}×{h_mm:.2f}mm  {px_w}×{px_h}px  "
              f"{'gray' if gray else '1bit'}  {len(svg)/1024:.0f}KB")
    return w_mm, h_mm, px_w, px_h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="?", default=DEFAULT_SRC)
    ap.add_argument("out", nargs="?", default=DEFAULT_OUT)
    ap.add_argument("--dpi", type=int, default=600)
    ap.add_argument("--1bit", dest="onebit", action="store_true")
    ap.add_argument("--pad", type=float, default=0.8)
    ap.add_argument("--w", type=float, default=38.0)
    a = ap.parse_args()
    build(a.src, a.out, a.dpi, not a.onebit, a.pad, a.w)


if __name__ == "__main__":
    main()
