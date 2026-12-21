# -*- coding: utf-8 -*-
"""把原卷配图按列方向空白切成子图，存放大图，并报每块墨迹框（px 与 mm）。"""
import os
import sys
import numpy as np
from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(q, thr=150, gap=25):
    p = os.path.join(BASE, "figs", "orig", q + ".png")
    im = Image.open(p).convert("L")
    a = np.array(im)
    ink = a < thr
    cols = ink.any(axis=0)
    segs, s = [], None
    for i, v in enumerate(cols):
        if v and s is None:
            s = i
        elif not v and s is not None:
            segs.append((s, i - 1))
            s = None
    if s is not None:
        segs.append((s, len(cols) - 1))
    # 合并间距小于 gap 的段
    merged = []
    for a0, b0 in segs:
        if merged and a0 - merged[-1][1] <= gap:
            merged[-1] = (merged[-1][0], b0)
        else:
            merged.append((a0, b0))
    print(q, f"{im.width}x{im.height}px", f"{im.width*25.4/300:.2f}x{im.height*25.4/300:.2f}mm",
          "k=", 25.4 / 300)
    for i, (x0, x1) in enumerate(merged):
        sub = ink[:, x0:x1 + 1]
        rows = np.where(sub.any(axis=1))[0]
        y0, y1 = rows.min(), rows.max()
        print(f"  seg{i+1}: x {x0}..{x1} ({x1-x0+1}px, {(x1-x0+1)*25.4/300:.2f}mm)"
              f"  y {y0}..{y1} ({(y1-y0+1)*25.4/300:.2f}mm)")
        big = Image.open(p).crop((max(0, x0 - 10), 0, min(im.width, x1 + 11), im.height))
        big = big.resize((big.width * 2, big.height * 2), Image.LANCZOS)
        out = os.path.join(BASE, "out", f"_{q}_seg{i+1}.png")
        big.save(out)
        print("    ->", out)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 150,
         int(sys.argv[3]) if len(sys.argv) > 3 else 25)
