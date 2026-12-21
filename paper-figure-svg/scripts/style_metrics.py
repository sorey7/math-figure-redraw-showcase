# -*- coding: utf-8 -*-
"""style_metrics —— 量实景重绘图的风格硬指标，对照规范 §0.9.3 的合格区间。

用法：
    python scripts\\style_metrics.py 图.png [落纸宽mm，默认 38]
    python scripts\\style_metrics.py 图.png 38 --anchor   # 与本包 assets 里的基准图并排比

合格区间（§0.9.3）：墨迹率 4%~7%、中间调 <3%、结构细线 0.15~0.2mm、主杆件 0.3~0.5mm。
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PASS = {
    "ink": (4.0, 7.0),
    "mid": (0.0, 3.0),
    "thin": (0.15, 0.2),
    "main": (0.3, 0.5),
}


def metrics(path, width_mm=38.0):
    a = np.array(Image.open(path).convert("L"))
    h, w = a.shape
    ink = a < 128
    runs = []
    for row in ink[::4]:
        c = 0
        for v in row:
            if v:
                c += 1
            elif c:
                runs.append(c)
                c = 0
        if c:
            runs.append(c)
    runs = np.array(runs) if runs else np.array([1])
    k = width_mm / w
    return {
        "size": (w, h),
        "ink": ink.mean() * 100,
        "mid": ((a >= 40) & (a <= 215)).mean() * 100,
        "thin": float(np.median(runs)) * k,
        "main": float(np.percentile(runs, 95)) * k,
    }


def show(tag, m, width_mm):
    print("%s  %dx%d  （整图按 %.1fmm 宽换算）" % (tag, m["size"][0], m["size"][1], width_mm))
    for key, name, unit in [("ink", "墨迹率", "%"), ("mid", "中间调", "%"),
                            ("thin", "结构细线", "mm"), ("main", "主杆件", "mm")]:
        lo, hi = PASS[key]
        ok = "OK" if lo <= m[key] <= hi else "超区间"
        print("  %s %6.2f%s  合格 %s~%s%s  %s" % (name, m[key], unit, lo, hi, unit, ok))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    path = sys.argv[1]
    width_mm = float(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else 38.0
    show(os.path.basename(path), metrics(path, width_mm), width_mm)
    if "--anchor" in sys.argv:
        anchor = os.path.join(os.path.dirname(HERE), "assets", "style-photo-lineart.png")
        if os.path.exists(anchor):
            print("")
            show("风格锚（基准）", metrics(anchor, width_mm), width_mm)
