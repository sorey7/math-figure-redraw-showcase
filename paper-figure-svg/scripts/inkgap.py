# -*- coding: utf-8 -*-
"""墨迹级字线间隙检查（2026-12-15 新建，补 figcheck 字框判据的盲区）。

figcheck 按字框半宽算间隙：斜体 P 的墨迹右伸 2.57mm、字框半宽只有 ~1.7mm，
0.34mm 的贴线它都判合格。本关把 <text> 单独渲染成「纯字图」，用最近锚点
把墨点分给每个字，得**真实墨迹包围盒**，再与 SVG 全部线段算最短距离。

用法：python scripts\\inkgap.py --svg scripts\\qb05.svg [--dpi 300]
判定：间隙 <0.5mm 报错（✗，退出码 1），<1.0mm 软警（!）。
"""
import os
import re
import sys
import math
import subprocess
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TH = 150
ATTR = re.compile(r'([\w:-]+)="([^"]*)"')
# 灰色网格（#BBB 及同档灰）是背景层：规范 §4.9.1 明写「灰色虚线网格，允许数字或字母与
# 网格线部分重叠」（徐老师 2026-12-14 定）。此前只说没落地，12-15 画五子棋时 B 被格线判成
# 压线才补上——不豁免的话，5mm 格子里 3.7mm 字母根本没有落点。
GRID_GRAY = {"#BBB", "#BBBBBB", "#CCC", "#CCCCCC", "#DDD", "#DDDDDD"}


def parse_svg(path):
    s = open(path, encoding="utf-8").read()
    mroot = re.search(r'<svg([^>]*)>', s)
    root = dict(ATTR.findall(mroot.group(1)))
    mmw, mmh = float(root["width"].rstrip("mm")), float(root["height"].rstrip("mm"))
    vw, vh = (float(v) for v in root["viewBox"].split()[-2:])
    sx = mmw / vw
    texts, lines = [], []
    for m in re.finditer(r'<text([^>]*)>(.*?)</text>', s, re.S):
        a = dict(ATTR.findall(m.group(1)))
        content = re.sub(r'<[^>]*>', '', m.group(2))
        texts.append({"x": float(a["x"]) * sx, "y": float(a["y"]) * sx,
                      "fs": float(a.get("font-size", "43.7")) * sx,
                      "anchor": a.get("text-anchor", "middle"),
                      "content": content})
    for m in re.finditer(r'<line([^>]*)/>', s):
        a = dict(ATTR.findall(m.group(1)))
        if a.get("stroke", "").upper() in GRID_GRAY:
            continue          # 灰色虚线网格是背景层，不进间隙统计（规范 §4.9.1，2026-12-15 落地）
        sw = float(a.get("stroke-width", "1")) * sx
        lines.append((float(a["x1"]) * sx, float(a["y1"]) * sx,
                      float(a["x2"]) * sx, float(a["y2"]) * sx, sw))
    for tag in ("path", "polyline"):
        for m in re.finditer(r'<%s([^>]*)/>' % tag, s):
            a = dict(ATTR.findall(m.group(1)))
            if a.get("stroke", "").upper() in GRID_GRAY:
                continue
            src = a.get("d", "") if tag == "path" else a.get("points", "")
            pts = [tuple(float(t) for t in pt)
                   for pt in re.findall(r'([\d.-]+)[, ]([\d.-]+)', src)]
            sw = float(a.get("stroke-width", "1")) * sx
            for p1, p2 in zip(pts, pts[1:]):
                lines.append((p1[0] * sx, p1[1] * sx, p2[0] * sx, p2[1] * sx, sw))
    # 圆也是障碍物：五子棋的棋子、坐标系的端点圈都是 <circle>，以前只查 line/path，
    # 字母和圆之间等于没查（12-15 画五子棋时发现的盲区）。用 24 边折线近似参与计距。
    for m in re.finditer(r'<circle([^>]*)/>', s):
        a = dict(ATTR.findall(m.group(1)))
        try:
            cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
        except (KeyError, ValueError):
            continue
        if r * sx < 0.3:                      # 小于 0.3mm 的实心点不参与（点贴着字母很正常）
            continue
        sw = float(a.get("stroke-width", "0")) * sx
        pts = [(cx + r * math.cos(t * math.pi / 12.0), cy + r * math.sin(t * math.pi / 12.0))
               for t in range(24)]
        for p1, p2 in zip(pts, pts[1:] + pts[:1]):
            lines.append((p1[0] * sx, p1[1] * sx, p2[0] * sx, p2[1] * sx, 0.0))
    return mmw, mmh, vw, vh, texts, lines


def text_only_svg(path):
    s = open(path, encoding="utf-8").read()
    root = re.search(r'<svg[^>]*>', s).group(0)
    texts = re.findall(r'<text[^>]*>.*?</text>', s, re.S)
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', root)
    return ('%s<rect width="%s" height="%s" fill="#ffffff"/>%s</svg>'
            % (root, m.group(1), m.group(2), "".join(texts)))


def render(svg):
    tmp = tempfile.mkdtemp(prefix="_inkgap_")
    p = os.path.join(tmp, "t.svg")
    with open(p, "w", encoding="utf-8") as f:
        f.write(svg)
    r = subprocess.run([sys.executable, os.path.join(HERE, "_render.py"), p,
                        "--dpi", "300"], capture_output=True, text=True, timeout=180)
    png = os.path.splitext(p)[0] + ".png"
    if not os.path.exists(png):
        raise RuntimeError("纯字图渲染失败：%s" % r.stdout + r.stderr)
    return png


def ink_pixels(png, texts, dpi):
    """每个字：最近锚点分配墨点 → 返回 (包围盒 mm, 墨点列表 mm)。无墨迹返回 None。"""
    im = Image.open(png).convert("L")
    arr = np.asarray(im)
    ys, xs = np.where(arr < TH)
    scale = dpi / 25.4
    if len(xs) == 0:
        return [None] * len(texts)
    ax = np.array([t["x"] * scale for t in texts])
    ay = np.array([t["y"] * scale for t in texts])
    D = (xs[None, :] - ax[:, None]) ** 2 + (ys[None, :] - ay[:, None]) ** 2
    owner = D.argmin(axis=0)
    out = []
    for i in range(len(texts)):
        m = owner == i
        if m.sum() == 0:
            out.append(None)
            continue
        box = (xs[m].min() / scale, xs[m].max() / scale,
               ys[m].min() / scale, ys[m].max() / scale)
        out.append((box, list(zip(xs[m] / scale, ys[m] / scale))))
    return out


def dist_point_seg(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    l2 = vx * vx + vy * vy
    if l2 == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / l2))
    return math.hypot(p[0] - (a[0] + t * vx), p[1] - (a[1] + t * vy))


def seg_seg(a, b, c, d):
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    if a == b:
        return dist_point_seg(a, c, d)
    if c == d:
        return dist_point_seg(c, a, b)
    d1, d2 = cross(a, b, c), cross(a, b, d)
    d3, d4 = cross(c, d, a), cross(c, d, b)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return 0.0
    return min(dist_point_seg(a, c, d), dist_point_seg(b, c, d),
               dist_point_seg(c, a, b), dist_point_seg(d, a, b))


def dist_box_seg(box, s):
    x0, x1, y0, y1 = box
    edges = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
             ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
    return min(seg_seg(e0, e1, (s[0], s[1]), (s[2], s[3])) for e0, e1 in edges)


def box_box(b1, b2):
    dx = max(0.0, b1[0] - b2[1], b2[0] - b1[1])
    dy = max(0.0, b1[2] - b2[3], b2[2] - b1[3])
    return math.hypot(dx, dy)


def main():
    svg = sys.argv[sys.argv.index("--svg") + 1]
    dpi = 300
    if "--dpi" in sys.argv:
        dpi = int(sys.argv[sys.argv.index("--dpi") + 1])
    mmw, mmh, vw, vh, texts, lines = parse_svg(svg)
    png = render(text_only_svg(svg))
    got = ink_pixels(png, texts, dpi)
    print("墨迹级间隙  %s（%d 字 / %d 线段）" % (svg, len(texts), len(lines)))
    bad = 0
    soft = 0
    rows = []
    for i, (t, item) in enumerate(zip(texts, got)):
        if item is None:
            print("  ⚠ 字[%d] %r 无墨迹（字体缺失？）" % (i, t["content"]))
            continue
        box, pts = item
        g = 1e9
        for s in lines:
            d = min(dist_point_seg(p, (s[0], s[1]), (s[2], s[3])) for p in pts) - s[4] / 2.0
            g = min(g, d)
        rows.append((g, t["content"], "line"))
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            if got[i] is None or got[j] is None:
                continue
            d = box_box(got[i][0], got[j][0])
            if d < 3.0:  # 只报紧的
                rows.append((d, "%s↔%s" % (texts[i]["content"], texts[j]["content"]), "text"))
    rows.sort()
    for g, who, kind in rows[:12]:
        mark = "✓" if g >= 1.0 else ("!" if g >= 0.5 else "✗")
        if g < 0.5:
            bad += 1
        elif g < 1.0:
            soft += 1
        print("   %s  %.2fmm  %s" % (mark, g, who))
    if not rows:
        print("   （无字线对）")
    print("✗ %d 处、! %d 处" % (bad, soft))
    print("墨迹级间隙：%s" % ("合格" if bad == 0 else "不合格"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
