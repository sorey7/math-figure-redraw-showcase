# -*- coding: utf-8 -*-
"""figcheck —— 单图综合自检（规范 §10.3 字母间隙 / §9.1 打点 / §13 对账的机器部分）

用法（工程根下）：
    python tools/figcheck.py figs/final/q18.svg
    python tools/figcheck.py figs/final            # 扫目录

查三样：
  一、字母到线段的间隙：按字形包围盒的四个边到线段的最短欧氏距离算，
      **< 1.0mm 报警**（§10.3 的 1.1mm 留 0.1mm 余量，§23.3 的 1.1mm 是硬下限）；
      **< 0.5mm 判不合格**，就是"字母压线"那一类返工。
  二、打点清单：把每个实心点的坐标和半径列出来，供人对照 §9.1 判"这个点该不该打"。
      （脚本判不了"该不该"，但列出来就不会漏看。）
  三、图幅：与 figs/orig/sizes.json 里原卷的毫米宽高并列打印，差多少一目了然。

字宽表与字高口径直接复用 check_text_bounds.py，不另立一套。
"""
import glob
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

_HERE = os.path.dirname(os.path.abspath(__file__))


def _spec_tools():
    """规范库 tools 的位置：包内自带优先（别人机器上没有规范库），否则现找。"""
    if os.path.exists(os.path.join(_HERE, "check_text_bounds.py")):
        return _HERE
    try:
        import spec_path
        return spec_path.tools_dir()
    except Exception:
        return r"C:\Users\sorey\Documents\坚果云的全部文件\wb配图训练\tools"


SPEC_TOOLS = _spec_tools()
if SPEC_TOOLS not in sys.path:      # check_text_bounds 归规范库，工程里不另存副本
    sys.path.append(SPEC_TOOLS)
from check_text_bounds import ATTR, TEXT_TAG, VIEWBOX, char_w, text_box

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 已备案清单：{"q07.svg": {"30°": 2}, ...}——把「原卷本来就这么排、用户也验收过」
# 的贴线字记在册，批量自检才不会年年报同一批假警，真问题才看得见。
_waive = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figcheck_waive.json")
ALLOW = json.load(open(_waive, encoding="utf-8")) if os.path.exists(_waive) else {}

LINE = re.compile(r"<line\b([^>]*)/>")
PATH = re.compile(r"<path\b([^>]*)/>")
CIRC = re.compile(r"<circle\b([^>]*)/>")

WARN = 1.0        # 报警线（mm）
BAD = 0.5         # 不合格线（mm）


def _f(a, key, default=None):
    try:
        return float(a[key])
    except (KeyError, ValueError):
        if default is None:
            raise
        return default


def text_boxes(raw):
    out = []
    for attrs, body in TEXT_TAG.findall(raw):
        a = dict(ATTR.findall(attrs))
        if "x" not in a or "y" not in a:
            continue
        s = re.sub(r"<[^>]+>", "", body).strip()
        if not s:
            continue
        size = _f(a, "font-size", 3.82)
        w, up, dn = text_box(s, size)
        if "italic" in attrs or "italic" in body:
            w += 0.03 * size
        x, y = _f(a, "x"), _f(a, "y")
        anchor = a.get("text-anchor", "start")
        x0 = x - w / 2 if anchor == "middle" else (x - w if anchor == "end" else x)
        out.append(dict(s=s, box=(x0, y - up, x0 + w, y + dn)))
    return out


def segments(raw, only_ink=True):
    """取出用于量间隙的线段。only_ink=True 时只取黑色图形线——
    网格（§4.9 的 0.24mm 浅灰 #BBB）是背景，刻度数字本来就压在格线上，
    把它算进间隙等于每道坐标系题都报一堆假警。"""
    segs = []
    for attrs in LINE.findall(raw):
        a = dict(ATTR.findall(attrs))
        if only_ink and (a.get("stroke") or "#000").upper() not in ("#000", "#000000", "BLACK"):
            continue
        try:
            segs.append(((_f(a, "x1"), _f(a, "y1")), (_f(a, "x2"), _f(a, "y2"))))
        except (KeyError, ValueError):
            continue
    for attrs in PATH.findall(raw):
        a = dict(ATTR.findall(attrs))
        if only_ink and (a.get("stroke") or "#000").upper() not in ("#000", "#000000", "BLACK"):
            continue
        d = a.get("d", "")
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", d)]
        pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
        for i in range(len(pts) - 1):
            segs.append((pts[i], pts[i + 1]))
    return segs


def dots(raw):
    out = []
    for attrs in CIRC.findall(raw):
        a = dict(ATTR.findall(attrs))
        try:
            cx, cy, r = _f(a, "cx"), _f(a, "cy"), _f(a, "r")
        except (KeyError, ValueError):
            continue
        if "none" in (a.get("stroke") or "") and r < 0.45:
            out.append((cx, cy, r))
    return out


DARK_FILL = {"none", "", "#fff", "#ffffff", "white", "#000", "#000000", "black"}


def fills(raw):
    """只取**浅色填充面**（§9.6 的阴影、色块），深色填充是箭头/实心点，不算面。

    2026-12-14 加：字压在阴影上是正常的（原卷 S₁~S₅ 都压着），所以这一项
    不做默认判据，只给 --fill 显式开启时用。
    """
    out = []
    for attrs in PATH.findall(raw):
        a = dict(ATTR.findall(attrs))
        if (a.get("fill") or "none").lower() in DARK_FILL:
            continue
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", a.get("d", ""))]
        pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
        if len(pts) >= 3:
            out.append(pts)
    return out


def in_poly(p, pts):
    x, y = p
    n, inside = len(pts), False
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        if pt_seg(p, (x1, y1), (x2, y2)) < 1e-9:
            return True
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xin:
                inside = not inside
    return inside


def box_hit(a, b, tol=0.0):
    """两个盒是否实质重叠（重叠宽度和高度都 > tol）。

    tol 以 **mm** 计，盒坐标是画布单位 u，所以调用前要用 mm/k 折算（见 §13.5）。
    2026-12-14 起「字与字」那一处传 0.01/k：字宽表给的是 advance 宽（数字 0.50em、
    负号 0.564em），墨迹比它窄 6~8%（第 21 题 "−5" 表 3.937、纸上 3.64）；刻度数字按
    符号线摆位时 advance 框必然咬 0.007mm，纸上却留着 0.29mm 白缝——0 容差把这判成
    "重叠"。0.01mm 是 300dpi 一像素的 1/8，量不出来，只用来吸收字宽表的余量。
    """
    return (min(a[2], b[2]) - max(a[0], b[0]) > tol
            and min(a[3], b[3]) - max(a[1], b[1]) > tol)


def pt_rect(p, box):
    x, y = p
    x0, y0, x1, y1 = box
    dx = max(x0 - x, 0.0, x - x1)
    dy = max(y0 - y, 0.0, y - y1)
    return math.hypot(dx, dy)


def pt_seg(p, a, b):
    px, py = p
    ax, ay = a
    bx, by = b
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def seg_rect(a, b, box):
    x0, y0, x1, y1 = box
    # 端点落框内即相交
    for p in (a, b):
        if x0 <= p[0] <= x1 and y0 <= p[1] <= y1:
            return 0.0
    d = min(pt_rect(a, box), pt_rect(b, box))
    for c in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        d = min(d, pt_seg(c, a, b))
    return d


def check(svg, warn=WARN, bad=BAD, pairs=False, fillchk=False):
    raw = open(svg, encoding="utf-8").read()
    m = VIEWBOX.search(raw)
    k = 1.0
    if m:
        fx, fy, fw, fh = (float(g) for g in m.groups())
        mw = re.search(r'width="([\d.]+)mm"', raw)
        if mw and fw:
            k = float(mw.group(1)) / fw          # mm / u
    boxes = text_boxes(raw)
    segs = segments(raw)
    ds = dots(raw)

    pairs = []
    for t in boxes:
        best = (9e9, None)
        for s in segs:
            d = seg_rect(s[0], s[1], t["box"])
            if d < best[0]:
                best = (d, s)
        if best[1] is not None:
            pairs.append((t["s"], best[0] * k, best[1]))

    name = os.path.basename(svg)
    allow = ALLOW.get(name, {})          # 已备案的字：原卷就这么排的，不算返工
    print("%s  字 %d 个 / 线段 %d 条 / 实心点 %d 个" % (name, len(boxes), len(segs), len(ds)))
    nbad = nwarn = nwaive = 0
    for s, dmm, seg in sorted(pairs, key=lambda t: t[1]):
        if dmm < bad and allow.get(s, 0) > 0:
            allow[s] -= 1
            nwaive += 1
            print("    = '%s' 仅 %.2fmm，已备案（见 tools/figcheck_waive.json）" % (s, dmm))
        elif dmm < bad:
            nbad += 1
            print("    ✗ '%s' 到线段 (%.1f,%.1f)-(%.1f,%.1f) 仅 %.2fmm（<%.1f，压线）"
                  % (s, seg[0][0], seg[0][1], seg[1][0], seg[1][1], dmm, bad))
        elif dmm < warn:
            nwarn += 1
            print("    ! '%s' 到线段 (%.1f,%.1f)-(%.1f,%.1f) %.2fmm（<%.1f）"
                  % (s, seg[0][0], seg[0][1], seg[1][0], seg[1][1], dmm, warn))
    if ds:
        print("    打点清单：" + "、".join("(%.2f,%.2f)" % (x, y) for x, y, r in ds)
              + "　— 按 §9.1 逐个看：几何顶点不许打点，只有已给点/补点/圆心才打")
    else:
        print("    打点：无")

    # ---- 字与字重叠（2026-12-14 补）----
    # 旧口径只查「字 ↔ 线」，第 16 题 E 与 S₁ 贴到差点粘住时它一声不响。
    if pairs:
        hit = 0
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                # tol=0.01mm（§13.5），盒坐标是 u，故除以 k 折算
                if box_hit(boxes[i]["box"], boxes[j]["box"], tol=0.01 / k):
                    hit += 1
                    nbad += 1
                    print("    ✗ '%s' 与 '%s' 字形盒重叠" % (boxes[i]["s"], boxes[j]["s"]))
        if not hit:
            print("    字与字：无重叠")

    # ---- 字与浅色填充面（默认关）----
    if fillchk:
        fs = fills(raw)
        hit = 0
        for t in boxes:
            x0, y0, x1, y1 = t["box"]
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            if any(in_poly((px, py), poly) for poly in fs
                   for px, py in ((cx, cy), (x0, y0), (x1, y1), (x0, y1), (x1, y0))):
                hit += 1
                if hit <= 12:
                    print("    ! '%s' 压在填充面上，确认是否为原卷排法" % t["s"])
        if not hit:
            print("    字与填充面：无交叠")

    print("    结论：字母间隙 合格" if (nbad == 0) else "    结论：字母间隙 不合格 %d 处" % nbad)
    return nbad, nwarn, len(ds)


def figsize(svg):
    q = os.path.basename(svg)[:-4]
    p = os.path.join(ROOT, "figs", "orig", "sizes.json")
    if not os.path.exists(p):
        return ""
    sizes = json.load(open(p, encoding="utf-8"))
    o = sizes.get(q)
    if not o:
        return ""
    raw = open(svg, encoding="utf-8").read()
    mw = re.search(r'width="([\d.]+)mm"', raw)
    mh = re.search(r'height="([\d.]+)mm"', raw)
    if not (mw and mh):
        return ""
    w, h = float(mw.group(1)), float(mh.group(1))
    return "    图幅 %.2f×%.2fmm，原卷 %.2f×%.2fmm（差 %+.2f / %+.2f）" % (
        w, h, o["mm_w"], o["mm_h"], w - o["mm_w"], h - o["mm_h"])


def main(argv):
    pairs = "--pairs" in argv          # 查字与字重叠
    fillchk = "--fill" in argv         # 查字与浅色填充面
    tg = [a for a in argv[1:] if not a.startswith("--")] or ["figs/final"]
    files = []
    for t in tg:
        if os.path.isdir(t):
            files += sorted(glob.glob(os.path.join(t, "*.svg")))
        elif any(c in t for c in "*?["):
            files += sorted(glob.glob(t))
        else:
            files.append(t)
    files = [f for f in files if f.lower().endswith(".svg")]
    if not files:
        print("扫到 0 个 SVG，等于没跑")
        return 1
    tot = 0
    for f in files:
        tot += check(f, pairs=pairs, fillchk=fillchk)[0]
        print(figsize(f))
    print("扫了 %d 个文件；压线合计 %d 处。%s" % (len(files), tot, "合格" if tot == 0 else "不合格"))
    return 0 if tot == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
