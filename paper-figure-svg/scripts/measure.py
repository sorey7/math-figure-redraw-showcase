# -*- coding: utf-8 -*-
"""通用量图库＋各题测量规格（保真闸门第一层，2026-12-15 新建）。

把「像不像原卷」从脚本注释里搬进机器。所有数值都归一成
  · x 类：BC 的百分比（底边左端=0、右端=1）
  · y 类：h 的倍数（底边=0，向上为负、向下为正）
裁图怎么换、像素怎么变都不失效；同一套规格同时量原卷裁图和重绘成品。

用法：
  python scripts\\measure.py qb05 --orig                       # 量原卷 → 出草稿 json
  python scripts\\measure.py qb05 --img figs\\final\\qb05.png     # 量任意 PNG → 打印
草稿 json 经人工核定后钉成 scripts\\qb05.meas.json，供 fidelity.py 当基准。
"""
import os
import sys
import math
import json
from PIL import Image

TH = 150
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)


def load(path):
    im = Image.open(path).convert("L")
    return im, im.load()


def runs(px, y, x0, x1, th=TH):
    out, s = [], None
    for x in range(x0, x1):
        if px[x, y] < th:
            if s is None:
                s = x
        else:
            if s is not None:
                out.append((s, x - 1))
                s = None
    if s is not None:
        out.append((s, x1 - 1))
    return out


def clusters(px, y, x0, x1, gap=5, th=TH):
    xs = [x for x in range(x0, x1) if px[x, y] < th]
    out = []
    for x in xs:
        if out and x - out[-1][-1] <= gap:
            out[-1].append(x)
        else:
            out.append([x])
    return [sum(g) / len(g) for g in out]


def base_lines(im, px, count=4, min_frac=0.06):
    """全图找 count 条最长水平黑线（同一条线的相邻行去重），按 x 排序。"""
    W, H = im.size
    cand = []
    for y in range(H):
        for a, b in runs(px, y, 0, W):
            if b - a >= min_frac * W:
                cand.append((b - a, y, a, b))
    cand.sort(reverse=True)
    picked = []
    for L, y, a, b in cand:
        if any(abs(y - p[2]) <= 2 and not (b < p[0] - 6 or a > p[1] + 6) for p in picked):
            continue
        picked.append((a, b, y))
        if len(picked) >= count:
            break
    return sorted(picked, key=lambda p: p[0])


def fit(pts):
    n = len(pts)
    sx = sum(p[0] for p in pts)
    sy = sum(p[1] for p in pts)
    sxx = sum(p[0] * p[0] for p in pts)
    sxy = sum(p[0] * p[1] for p in pts)
    den = n * sxx - sx * sx
    if abs(den) < 1e-9:
        return None
    k = (n * sxy - sx * sy) / den
    b = (sy - k * sx) / n
    res = sum(abs(p[1] - (k * p[0] + b)) for p in pts) / n
    return k, b, res


def triangle_metrics(px, W, H, xl, xr, yb):
    """底边上方三角形的顶点与高。扫 yb-4 .. yb-0.30·BC（避开顶点字母），
    左右边缘各自线性回归求交点。返回 {ax, ay, h, res}，res 是残差（置信度）。"""
    BC = xr - xl
    y_hi = max(0, yb - int(0.30 * BC))
    left, right = [], []
    for y in range(yb - 4, y_hi - 1, -1):
        xs = [x for x in range(max(0, xl - 2), min(W, xr + 3)) if px[x, y] < TH]
        if len(xs) >= 2:
            left.append((xs[0], y))
            right.append((xs[-1], y))
    if len(left) < 8 or len(right) < 8:
        return None
    fl, fr = fit(left), fit(right)
    if not fl or not fr or abs(fl[0] - fr[0]) < 1e-9:
        return None
    k1, b1, r1 = fl
    k2, b2, r2 = fr
    ax = (b2 - b1) / (k1 - k2)
    ay = k1 * ax + b1
    return {"ax": ax, "ay": ay, "h": yb - ay, "res": max(r1, r2)}


def col_ink_above(px, W, c, y_top, y_bot):
    cnt = 0
    for y in range(max(0, y_top), y_bot):
        for x in (c - 1, c, c + 1):
            if 0 <= x < W and px[x, y] < TH:
                cnt += 1
    return cnt


def point_P(px, W, H, xl, xr, yb):
    """P 落点：底边上方 5px 处的墨簇。
    只在「中点附近 ±0.2·BC」找（远的是三角形右边线等杂簇）；
    正确答案里中垂线与 AP 在 P 重合，若 P 画偏会出现两个簇——
    长竖线簇是中垂线，短簇才是 AP 端点，所以要排除长竖线列。"""
    cs = clusters(px, yb - 5, xl + 3, xr - 3)
    if not cs:
        return None
    mid = (xl + xr) / 2
    win = 0.2 * (xr - xl)
    cs = [c for c in cs if abs(c - mid) <= win]
    if not cs:
        return None
    span = int(0.5 * (xr - xl))
    long = [c for c in cs
            if col_ink_above(px, W, int(c), yb - 5 - span, yb - 5) > 0.2 * (xr - xl)]
    pool = [c for c in cs if c not in long] if long and len(long) < len(cs) else cs
    return min(pool, key=lambda c: abs(c - mid))


def trace_metrics(px, W, H, xl, xr, yb, BC, h, Px, kind):
    """底边下方贴底窄痕（kind = perp/stub/extend/none）。
    宽 ≤6px 的游程才算「痕」，宽的墨块是字母（P 标签），不算。"""
    P = xl + int(Px * BC)
    x0, x1 = P - int(0.04 * BC), P + int(0.10 * BC)
    y0 = yb + 4
    y1 = min(H - 1, yb + int(0.9 * h))
    # 贴底边的窄痕：宽 ≤6px 的游程且**连续 ≥4 行**才算「痕」；
    # 字母的圆弧顶在 1~3 行内也会细成窄游程，用连续性排除。
    consec = 0
    narrow = False
    for y in range(y0, min(y0 + 8, y1 + 1)):
        if any(b - a <= 6 for a, b in runs(px, y, x0, x1)):
            consec += 1
            if consec >= 4:
                narrow = True
                break
        else:
            consec = 0
    if not narrow:
        return {"trace": "none"}
    if kind == "perp":
        top, bot = H, 0
        for x in range(P - 2, P + 3):
            for y in range(0, y1 + 1):
                if px[x, y] < TH:
                    top = min(top, y)
                    bot = max(bot, y)
        return {"trace": "perp",
                "top_over_h": round((yb - top) / h - 1, 3),
                "bot_over_h": round((bot - yb) / h, 3)}
    ink = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1) if px[x, y] < TH]
    bot = max(p[1] for p in ink)
    right = max(p[0] for p in ink)
    name = kind if kind != "none" else "unexpected"
    return {"trace": name,
            "bot_over_h": round((bot - yb) / h, 3),
            "dx_over_bc": round((right - xl) / BC - Px, 3)}


# ---------- qb07 原语 ----------

def longest_run_row(im, px):
    W, H = im.size
    best = (0, 0, 0, 0)
    for y in range(H):
        for a, b in runs(px, y, 0, W):
            if b - a > best[0]:
                best = (b - a, y, a, b)
    return best[1], best[2], best[3]  # y, xa, xb


def longest_run_col(im, px):
    W, H = im.size
    best = (0, 0, 0, 0)
    for x in range(W):
        s = None
        for y in range(H):
            if px[x, y] < TH:
                if s is None:
                    s = y
            else:
                if s is not None:
                    if y - s > best[0]:
                        best = (y - s, x, s, y)
                    s = None
        if s is not None and H - s > best[0]:
            best = (H - s, x, s, H)
    return best[1], best[2], best[3]  # x, ya, yb


def edge_lines(px, W, H, xa, xb, y_top, y_bot, lc, rc):
    """收集 x∈[xa,xb]、y∈[y_top,y_bot] 的最左/最右墨点（整行含 >8px 宽墨块则跳过），
    左点限走廊 lc=(lo,hi)、右点限走廊 rc=(lo,hi)，各自回归 y=kx+b。
    返回 (k1,b1,r1,k2,b2,r2) 或 None。"""
    left, right = [], []
    for y in range(y_top, y_bot):
        rs = runs(px, y, xa, xb)
        if not rs:
            continue
        if max(b - a for a, b in rs) > 8:
            continue
        if len(rs) < 2:
            continue
        lx, rxv = rs[0][0], rs[-1][1]
        if lc[0] <= lx <= lc[1] and rc[0] <= rxv <= rc[1]:
            left.append((lx, y))
            right.append((rxv, y))
    if len(left) < 8 or len(right) < 8:
        return None
    fl, fr = fit(left), fit(right)
    if not fl or not fr:
        return None
    return fl + fr


def arrow_end(px, W, H, ax, a0, a1, horiz):
    """轴端燕尾箭头：端部 40px 内、离轴 5~32px 的【两侧】都要有墨（单侧墨迹
    多为标签下标，不算箭头）。返回 (lo, hi)。"""
    def ink(a, w0, w1, side):
        for b in range(max(0, w0), min((W if horiz else H), w1)):
            for off in range(5, 33):
                xx = b if horiz else ax + side * off
                yy = ax + side * off if horiz else b
                if 0 <= xx < W and 0 <= yy < H and px[xx, yy] < TH:
                    return True
        return False
    def both(a, w0, w1):
        return ink(a, w0, w1, 1) and ink(a, w0, w1, -1)
    return both(a0 - 2, a0 - 2, a0 + 40), both(a1 + 2, a1 - 40, a1 + 2)


def meas_qb07(path):
    """B 卷第 7 题：斜边 2,4,6,8 的等腰直角三角形簇。
    用四条边的走廊拟合反推 5 个轴交点与 4 个顶点；箭头只查正向端。
    测量结果只用于核对「结构」，保真基准钉题干给定量，不钉手绘噪声。"""
    im, px = load(path)
    W, H = im.size
    y0, xa, xb = longest_run_row(im, px)
    x0, ya, yb = longest_run_col(im, px)
    # 粗估 s：下带（离轴 16~90px）最左/最右墨列差
    cols = []
    for y in range(y0 + 16, y0 + 90):
        xs = [x for x in range(xa, xb) if px[x, y] < TH]
        if xs:
            cols.append((xs[0], xs[-1]))
    if not cols:
        raise ValueError("下带无墨迹，无法粗估间距")
    s0 = (max(c[1] for c in cols) - min(c[0] for c in cols) + 32) / 4.0
    if not (10 < s0 < 2000):
        raise ValueError("粗估间距异常：%.1f" % s0)
    def tri(strip, y_top, y_bot, lc, rc):
        r = edge_lines(px, W, H, int(x0 + strip[0]), int(x0 + strip[1]),
                       y_top, y_bot, (int(x0 + lc[0]), int(x0 + lc[1])),
                       (int(x0 + rc[0]), int(x0 + rc[1])))
        if not r:
            return None
        k1, b1, r1, k2, b2, r2 = r
        if abs(k1 - k2) < 1e-9:
            return None
        ax = (b2 - b1) / (k1 - k2)
        ay = k1 * ax + b1
        return {"ax": ax, "ay": ay, "lf": (y0 - b1) / k1, "rf": (y0 - b2) / k2,
                "res": max(r1, r2)}
    t1 = tri((6, s0 - 2), y0 - int(0.62 * s0), y0 - 3, (6, s0 / 2 + 6), (s0 / 2 - 6, s0 + 4))
    t2 = tri((6, 2 * s0 - 2), y0 + 14, y0 + int(0.6 * s0), (6, s0 + 4), (s0 - 6, 2 * s0 + 4))
    t3 = tri((-s0 - 2, 2 * s0 - 2), y0 - int(1.5 * s0) + 6, y0 - 14, (-s0 - 4, -16), (s0 / 2 + 6, 2 * s0 + 6))
    t4 = tri((-s0 - 2, 3 * s0 - 2), y0 + 14, y0 + int(2.0 * s0), (-s0 - 4, -6), (s0 + 6, 3 * s0 + 8))
    for nm, t in (("T1", t1), ("T2", t2), ("T3", t3), ("T4", t4)):
        if not t:
            raise ValueError("%s 走廊拟合失败（标签遮挡或无墨）" % nm)
    a7 = (t3["lf"] + t4["lf"]) / 2.0
    a3 = (t1["lf"] + t2["lf"]) / 2.0
    a5 = (t2["rf"] + t3["rf"]) / 2.0
    cs = [a7, a3, t1["rf"], a5, t4["rf"]]
    s = (cs[-1] - cs[0]) / 4.0
    out = {
        "crossing_gaps": [round((cs[i + 1] - cs[i]) / s, 3) for i in range(4)],
        "origin_on_axis": round((cs[1] - x0) / s, 3),
        "T1_apex": [round((t1["ax"] - x0) / s, 3), round((y0 - t1["ay"]) / s, 3), round(t1["res"], 2)],
        "T2_apex": [round((t2["ax"] - x0) / s, 3), round((y0 - t2["ay"]) / s, 3), round(t2["res"], 2)],
        "T3_apex": [round((t3["ax"] - x0) / s, 3), round((y0 - t3["ay"]) / s, 3), round(t3["res"], 2)],
        "T4_apex": [round((t4["ax"] - x0) / s, 3), round((y0 - t4["ay"]) / s, 3), round(t4["res"], 2)],
    }
    out["arrow_x_lo"], out["arrow_x_hi"] = arrow_end(px, W, H, y0, xa, xb, True)
    out["arrow_y_lo"], out["arrow_y_hi"] = arrow_end(px, W, H, x0, ya, yb, False)
    return out


# ---------- 各题测量规格 ----------

def meas_qb05(path):
    """B 卷第 5 题：四幅同三角的作图痕迹选项（顺序 A/B/C/D）。"""
    im, px = load(path)
    W, H = im.size
    bases = base_lines(im, px, count=4)
    if len(bases) < 4:
        raise ValueError("只找到 %d 条底边（要 4 条）" % len(bases))
    kinds = ["perp", "stub", "extend", "none"]
    panels = []
    for i, (xl, xr, yb) in enumerate(bases):
        BC = xr - xl
        tri = triangle_metrics(px, W, H, xl, xr, yb)
        p = point_P(px, W, H, xl, xr, yb)
        Px = None if p is None else (p - xl) / BC
        h = tri["h"] if tri and 0.15 * BC < tri["h"] < 0.8 * BC else 0.4 * BC
        Px0 = Px if Px is not None else 0.5
        tr = trace_metrics(px, W, H, xl, xr, yb, BC, h, Px0, kinds[i])
        panels.append({
            "name": "ABCD"[i],
            "apex_x": round((tri["ax"] - xl) / BC, 3) if tri else None,
            "h_over_bc": round(tri["h"] / BC, 3) if tri else None,
            "conf": round(tri["res"], 2) if tri else None,
            "P_x": round(Px, 3) if Px is not None else None,
            "trace": tr,
        })
    return {"panels": panels}


# ---------- qb08 原语 ----------

def hough(px, W, H, x0, x1, y0, y1, ms, db=2.0):
    """矩形区域内按给定斜率窗口做 Hough：统计 b=y-m·x 直方图峰值。
    返回 (count, m, b)。用于挑出特定倾角的那一条线段。"""
    pts = [(x, y) for y in range(max(0, y0), min(H, y1))
           for x in range(max(0, x0), min(W, x1)) if px[x, y] < TH]
    best = (0, None, None)
    for m in ms:
        hist = {}
        for x, y in pts:
            k = int(round((y - m*x) / db))
            hist[k] = hist.get(k, 0) + 1
        for k, c in hist.items():
            if c > best[0]:
                best = (c, m, k*db)
    return best


def refine(px, W, H, x0, x1, y0, y1, m, b, band=3.0):
    """把 Hough 初值精修：取 |y-mx-b|<=band 的墨点做最小二乘。返回 (m, b, res)。"""
    pts = []
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            if px[x, y] < TH and abs(y - m*x - b) <= band:
                pts.append((x, y))
    f = fit(pts)
    if not f:
        return m, b, 0.0
    k, bb, r = f
    return k, bb, r


def meas_qb08(path):
    """B 卷第 8 题：等腰直角△ABC（CA 竖直、CB 水平），D 为 BC 中点，P 在 AC，
    PD 下方作等边△PDQ，连 CQ。
    量法：最长竖线/横线定出两条直角边；斜率窗口 Hough 找 PD、DQ、QP 三条斜线，
    两两求交得 P、D、Q，再折算成比例量。"""
    im, px = load(path)
    W, H = im.size
    yh, xa, xb = longest_run_row(im, px)     # CB：y=yh，x∈[xa,xb]
    xv, ya, yb = longest_run_col(im, px)     # CA：x=xv，y∈[ya,yb]
    BC = xb - xa
    AC = yh - ya
    if BC < 60 or AC < 60:
        raise ValueError("直角边太短（%d×%d px），量图失败" % (BC, AC))
    upx = BC / 4.0                            # 1 个数学单位 = 多少 px

    # PD：斜向右下、斜率≈+0.75（AB 斜边是 1.0，用窗口避开）
    c1, m1, b1 = hough(px, W, H, xv + 5, xb - 5, ya + 5, yh - 5,
                       [0.60 + 0.01*i for i in range(29)])
    if c1 < 20:
        raise ValueError("PD 线没找到（峰值仅 %d）" % c1)
    m1, b1, r1 = refine(px, W, H, xv + 5, xb - 5, ya + 5, yh - 5, m1, b1)

    # DQ：斜向左下、斜率≈-0.43（在 CB 线下方找）
    c2, m2, b2 = hough(px, W, H, int(xv - 1.4*upx), int(xv + 2.1*upx),
                       yh + 5, int(yh + 1.7*upx),
                       [-0.55 + 0.01*i for i in range(24)])
    if c2 < 20:
        raise ValueError("DQ 线没找到（峰值仅 %d），Q 可能画到 PD 上方了" % c2)
    m2, b2, r2 = refine(px, W, H, int(xv - 1.4*upx), int(xv + 2.1*upx),
                        yh + 5, int(yh + 1.7*upx), m2, b2)

    # QP：几乎竖直、斜率≈-8（在 CA 线左侧找）
    c3, m3, b3 = hough(px, W, H, int(xv - 1.0*upx), xv - 3,
                       int(ya + 0.9*AC), int(yh + 1.7*upx),
                       [-12.0 + 0.25*i for i in range(27)])
    if c3 < 20:
        raise ValueError("QP 线没找到（峰值仅 %d）" % c3)
    m3, b3, r3 = refine(px, W, H, int(xv - 1.0*upx), xv - 3,
                        int(ya + 0.9*AC), int(yh + 1.7*upx), m3, b3)

    def cross(mA, bA, mB, bB):
        if abs(mA - mB) < 1e-6:
            raise ValueError("两条线平行，无法求交")
        x = (bB - bA) / (mA - mB)
        return x, mA*x + bA

    Px_, Py_ = xv, m1*xv + b1                 # PD ∩ CA
    Dx_, Dy_ = (yh - b1)/m1, yh               # PD ∩ CB
    Qx_, Qy_ = cross(m2, b2, m3, b3)          # DQ ∩ QP
    pd = math.hypot(Dx_ - Px_, Dy_ - Py_)
    pq = math.hypot(Qx_ - Px_, Qy_ - Py_)
    dq = math.hypot(Qx_ - Dx_, Qy_ - Dy_)

    return {
        "scalars": {
            "ac_over_bc":  round(AC / BC, 3),
            "cp_over_ca":  round((yh - Py_) / AC, 3),
            "cd_over_cb":  round((Dx_ - xv) / BC, 3),
            "pd_over_bc":  round(pd / BC, 3),
            "pq_over_pd":  round(pq / pd, 3),
            "dq_over_pd":  round(dq / pd, 3),
            "corner_dx":   round(abs(xv - xa) / BC, 4),
        },
        "bools": {"q_below_cb": bool(Qy_ > yh + 2)},
        "res": [round(r1, 2), round(r2, 2), round(r3, 2)],
    }


def meas_qb12(path):
    """B 卷第 12 题：△ABC≌△DEF，F-B-E-C 共线（CF=8、BE=4）。
    量法：最长横线定底线 F—C；四条斜边各按斜率窗口 Hough＋精修后与底线求交，
    得 B、E、F、C 四个落点；两条陡边与两条缓边两两求交得顶点 A、D。
    全部折成 CF 的百分比（底线左端=0、右端=1）。"""
    im, px = load(path)
    W, H = im.size
    y0, xa, xb = longest_run_row(im, px)
    CF = xb - xa
    if CF < 80:
        raise ValueError("底线太短（%d px），量图失败" % CF)
    ytop = max(0, int(y0 - 0.80 * CF))     # 只取底线上方，避开底线与下方字母

    def slant(ms, tag):
        c, m, b = hough(px, W, H, xa + 2, xb - 1, ytop, y0 - 4, ms)
        if c < 25:
            raise ValueError("%s 线没找到（峰值仅 %d）" % (tag, c))
        m, b, r = refine(px, W, H, xa + 2, xb - 1, ytop, y0 - 4, m, b)
        return m, b, r

    mAB, bAB, r1 = slant([2.2 + 0.02 * i for i in range(121)], "AB")     # 陡、向右下
    mAC, bAC, r2 = slant([0.40 + 0.005 * i for i in range(60)], "AC")    # 缓、向右下
    mDE, bDE, r3 = slant([-4.6 + 0.02 * i for i in range(121)], "DE")    # 陡、向左下
    mDF, bDF, r4 = slant([-0.70 + 0.005 * i for i in range(60)], "DF")   # 缓、向左下

    def cross(mA, bA, mB, bB):
        if abs(mA - mB) < 1e-6:
            raise ValueError("两线平行，无法求交")
        x = (bB - bA) / (mA - mB)
        return x, mA * x + bA

    xF, xB = (y0 - bDF) / mDF, (y0 - bAB) / mAB
    xE, xC = (y0 - bDE) / mDE, (y0 - bAC) / mAC
    axA, ayA = cross(mAB, bAB, mAC, bAC)
    axD, ayD = cross(mDE, bDE, mDF, bDF)

    def seg(m1, b1, m2, b2, x1, x2):
        return math.hypot(x2 - x1, (m2 * x2 + b2) - (m1 * x1 + b1))

    ab = math.hypot(xB - axA, y0 - ayA)
    de = math.hypot(xE - axD, y0 - ayD)
    ac = math.hypot(xC - axA, y0 - ayA)
    df = math.hypot(xF - axD, y0 - ayD)

    return {
        "scalars": {
            "fb_over_cf": round((xB - xF) / CF, 3),
            "be_over_cf": round((xE - xB) / CF, 3),
            "ec_over_cf": round((xC - xE) / CF, 3),
            "hA_over_cf": round((y0 - ayA) / CF, 3),
            "hD_over_cf": round((y0 - ayD) / CF, 3),
            "xA_over_cf": round((axA - xF) / CF, 3),
            "xD_over_cf": round((axD - xF) / CF, 3),
            "ab_over_de": round(ab / de, 3),
            "ac_over_df": round(ac / df, 3),
            "F_on_left_end": round((xF - xa) / CF, 4),
            "C_on_right_end": round((xC - xb) / CF, 4),
        },
        "bools": {"xA_left_of_B": bool(axA < xB), "xD_right_of_E": bool(axD > xE)},
        "res": [round(r1, 2), round(r2, 2), round(r3, 2), round(r4, 2)],
    }


def meas_qb14(path):
    """B 卷第 14 题：两次折叠（∠BAC=90°、AB=12、CE=5，折后 AD=AB、ED=EC）。
    只信三条拟合得住的实线：底边左端定 A，AD（flap 边）、AM（第一折折痕）、
    BC（M→D 实线＋D→C 虚线，同一条直线）。D=AD∩BC、M=AM∩BC。
    E 不直接用底边右端（虚线首段与实线粘连，会把 E 多算 3%）：
    先按「5-12-13 ⇒ ED⊥AD」算出 E 的预测位置，再在它 ±6%AE 的窄窗里把 DE 线拟出来，
    实测 E 落在底边哪里 —— 预测与实测的偏差就是真直角判据。
    比例统一用 AD 归一（AD 是图上最长的可拟合实线，误差最小）。"""
    im, px = load(path)
    W, H = im.size
    y0, xa, xb = longest_run_row(im, px)          # 底边（A→E 实线，右端被首段虚线沾长）
    AE0 = xb - xa
    if AE0 < 90:
        raise ValueError("底边太短（%d px），量图失败" % AE0)
    ytop = max(0, int(y0 - 0.85 * AE0))

    def slant(m0, m1, tag, band=3.0, box=None):
        x1, x2, y1, y2 = box or (xa + 1, xb + 2, ytop, y0 - 3)
        ms = [m0 + 0.005 * i for i in range(int((m1 - m0) / 0.005) + 1)]
        c, m, b = hough(px, W, H, x1, x2, y1, y2, ms)
        if c < 25:
            raise ValueError("%s 线没找到（峰值仅 %d）" % (tag, c))
        m, b, r = refine(px, W, H, x1, x2, y1, y2, m, b, band)
        return m, b, r

    def cross(mA, bA, mB, bB):
        if abs(mA - mB) < 1e-6:
            raise ValueError("两线平行，无法求交")
        x = (bB - bA) / (mA - mB)
        return x, mA * x + bA

    mAD, bAD, r1 = slant(-0.60, -0.25, "AD")      # 缓、向右上（A→D）
    mAM, bAM, r2 = slant(-1.90, -1.10, "AM")      # 陡、向右上（折痕）
    mBC, bBC, r3 = slant(0.45, 0.90, "BC")        # 缓、向右下（B—M—D—C 同一条线）

    axA, _ = cross(mAD, bAD, 0.0, float(y0))
    axD, ayD = cross(mAD, bAD, mBC, bBC)
    axM, ayM = cross(mAM, bAM, mBC, bBC)

    # 预测 E：过 D 作 AD 的垂线与底边交点
    mperp = -1.0 / mAD
    xE0 = axD + (y0 - ayD) / mperp
    # 在预测位置附近窄窗拟合 DE
    half = 0.06 * AE0
    mSEED = (y0 - ayD) / (xE0 - axD) if abs(xE0 - axD) > 1e-6 else 2.4
    mDE, bDE, r4 = slant(mSEED - 0.35, mSEED + 0.35, "DE", band=3.0,
                         box=(int(xE0 - half), int(xE0 + half), int(ayD) - 2, y0 + 2))
    axE, _ = cross(mDE, bDE, 0.0, float(y0))

    ad = math.hypot(axD - axA, y0 - ayD)
    de = math.hypot(axE - axD, y0 - ayD)
    am = math.hypot(axM - axA, y0 - ayM)
    dm = math.hypot(axD - axM, ayD - ayM)

    return {
        "scalars": {
            "de_over_ad": round(de / ad, 3),
            "am_over_ad": round(am / ad, 3),
            "dm_over_ad": round(dm / ad, 3),
            "xd_over_ad": round((axD - axA) / ad, 3),
            "yd_over_ad": round((y0 - ayD) / ad, 3),
            "xm_over_ad": round((axM - axA) / ad, 3),
            "ym_over_ad": round((y0 - ayM) / ad, 3),
            "e_perp_off": round((axE - xE0) / ad, 4),
            "A_at_base_end": round((axA - xa) / AE0, 3),
        },
        "bools": {"m_left_of_d": bool(axM < axD), "e_right_of_d": bool(axE > axD)},
        "res": [round(r1, 2), round(r2, 2), round(r3, 2), round(r4, 2)],
    }


def meas_qb15(path):
    """B 卷第 15 题：长方形草地（AB=6、AD=5）上横一根截面 2×2 的长方体木块（长边∥AD）。
    全部用横线游程量，不用 Hough：
      · 底边那一行被木块前脸的白底切断 ⇒ 两段游程给出 A、B 与木块的脚印 [x1,x2]；
      · 上方找最长横段 ⇒ 草地远边 DC，其左端即 D；
      · 再找两段「≈木块宽」的横段：最靠下的是前脸顶棱，最靠上的是远端截断口。
    单位一律折成 AB 的百分比。"""
    im, px = load(path)
    W, H = im.size
    y0, _, _ = longest_run_row(im, px)
    rs = [r for r in runs(px, y0, 0, W) if r[1] - r[0] > 0.08 * W]
    if len(rs) < 2:
        raise ValueError("底边没被木块切断（只找到 %d 段），量图失败" % len(rs))
    xa, xb = rs[0][0], rs[-1][1]
    AB = xb - xa
    x1, x2 = rs[0][1], rs[1][0]                 # 木块脚印（底边缺口）

    dc = None
    for y in range(int(y0 - 0.85 * AB), int(y0 - 0.30 * AB)):
        for a, b in runs(px, y, 0, W):
            if 0.20 * AB < b - a < 0.45 * AB and (dc is None or b - a > dc[0]):
                dc = (b - a, y, a, b)
    if dc is None:
        raise ValueError("草地远边 DC 没找到")

    cx = (x1 + x2) / 2.0
    face = []
    for y in range(int(y0 - 0.95 * AB), int(y0 - 0.04 * AB)):
        for a, b in runs(px, y, 0, W):
            if 0.26 * AB <= b - a <= 0.42 * AB and abs((a + b) / 2.0 - cx) < 1.2 * AB:
                face.append((y, a, b))
    if not face:
        raise ValueError("木块的横棱一条也没找到")
    y_face = max(f[0] for f in face)            # 最靠下 = 前脸顶棱
    y_far = min(f[0] for f in face)             # 最靠上 = 远端截断口

    _, y_dc, x_dcl, _ = dc
    return {
        "scalars": {
            "blk_x_over_ab": round((x1 - xa) / AB, 3),
            "blk_w_over_ab": round((x2 - x1) / AB, 3),
            "dc_h_over_ab": round((y0 - y_dc) / AB, 3),
            "ad_dx_over_ab": round((x_dcl - xa) / AB, 3),
            "ad_over_ab": round(math.hypot(x_dcl - xa, y0 - y_dc) / AB, 3),
            "face_h_over_ab": round((y0 - y_face) / AB, 3),
            "far_top_over_ab": round((y0 - y_far) / AB, 3),
        },
        "bools": {"block_pierces_dc": bool(y_far < y_dc)},
    }


def meas_qb16(path):
    """B 卷第 16 题：MN⊥PQ 于 O，A∈OP、OA=2，∠AOF=24°、OF=4，B∈ON，C 为△AOB 对 O 的旁心。
    量法：最长横线/竖线定出两条轴 → O 与 1 单位比例（MN 右端画到 4.3）；再按斜率窗口
    分别拟合 AB、AC、BC、OF、FC 五条实线；A=AB∩AC、B=AB∩MN、C=AC∩BC、F=OF∩FC。
    比例统一用 OB 归一，另加 A 必在 PQ 上、C 必在 y=x 上的两条自检。"""
    im, px = load(path)
    W, H = im.size
    y0, xl, xr = longest_run_row(im, px)      # MN
    x0, ya, yb = longest_run_col(im, px)      # PQ
    if xr - xl < 80:
        raise ValueError("MN 太短（%d px）" % (xr - xl))
    s = (xr - x0) / 4.3                        # 每数学单位多少 px（MN 右端 = 4.3）

    def slant(m0, m1, tag, box, band=3.0):
        x1, x2, y1, y2 = [int(v) for v in box]
        ms = [m0 + 0.005 * i for i in range(int((m1 - m0) / 0.005) + 1)]
        c, m, b = hough(px, W, H, x1, x2, y1, y2, ms)
        if c < 20:
            raise ValueError("%s 线没找到（峰值仅 %d）" % (tag, c))
        m, b, r = refine(px, W, H, x1, x2, y1, y2, m, b, band)
        return m, b, r

    def cross(mA, bA, mB, bB):
        if abs(mA - mB) < 1e-6:
            raise ValueError("两线平行，无法求交")
        x = (bB - bA) / (mA - mB)
        return x, mA * x + bA

    mAB, bAB, r1 = slant(0.70, 1.50, "AB",
                         (x0 + 0.1*s, x0 + 2.2*s, y0 - 2.1*s, y0 - 2))
    mAC, bAC, r2 = slant(-0.70, -0.15, "AC",
                         (x0 + 0.1*s, x0 + 3.4*s, y0 - 3.45*s, y0 - 2.0*s))
    mBC, bBC, r3 = slant(-3.20, -1.60, "BC",
                         (x0 + 1.7*s, x0 + 3.6*s, y0 - 3.4*s, y0 - 0.2*s))
    mOF, bOF, r4 = slant(-2.80, -1.80, "OF",
                         (x0 + 0.05*s, x0 + 1.75*s, y0 - 3.9*s, y0 - 0.3*s))
    mFC, bFC, r5 = slant(0.00, 0.60, "FC",
                         (x0 + 1.35*s, x0 + 3.6*s, y0 - 3.95*s, y0 - 3.05*s))

    axA, ayA = cross(mAB, bAB, mAC, bAC)
    axB, _ = cross(mAB, bAB, 0.0, float(y0))
    axC, ayC = cross(mAC, bAC, mBC, bBC)
    axF, ayF = cross(mOF, bOF, mFC, bFC)

    ob = math.hypot(axB - x0, 0.0)
    oa = math.hypot(axA - x0, ayA - y0)
    oc = math.hypot(axC - x0, ayC - y0)
    of = math.hypot(axF - x0, ayF - y0)
    ang = math.degrees(math.atan2(axF - x0, y0 - ayF))   # OF 相对 OP 的角

    return {
        "scalars": {
            "oa_over_ob": round(oa / ob, 3),
            "of_over_ob": round(of / ob, 3),
            "oc_over_ob": round(oc / ob, 3),
            "f_angle_deg": round(ang, 2),
            "c_bisector_off": round(((axC - x0) - (y0 - ayC)) / ob, 4),
            "a_on_axis": round((axA - x0) / ob, 4),
        },
        "bools": {"c_right_of_f": bool(axC > axF)},
        "res": [round(r1, 2), round(r2, 2), round(r3, 2), round(r4, 2), round(r5, 2)],
    }


def meas_qb22(path):
    """B 卷第 22 题：树 CD 高（所求）、B 在 CD 上且 BC=6m、池塘 A 距树 12m、DA 为跳跃路线。
    树冠／树干属装饰，不进比例口径。量法：
      · 最长横线 = 地面 CA（左端 C、右端 A）；
      · 最长竖线 = CD（上端 D、下端 C）；
      · 在 CD 那一列、自 D 往下 15%~45% 的带里找「笔画最宽的一行」= B 的实心点
        （点径 0.55mm ≈ 2 倍线宽；带外有树冠横穿 CD，故意避开）；
      · DA 取横向 25%~70% 段的残差（px），那一段只有这一条斜线。
    比例以 CD 归一：ca/cd 应 = 12/9、b/cd 应 = 6/9。"""
    im, px = load(path)
    W, H = im.size
    yg, xc0, xa = longest_run_row(im, px)         # 地面行：y、左端、右端
    x0, ya, yb = longest_run_col(im, px)          # CD：列、上端 D、下端 C
    # C 取「CD 那一列与地面的交点」，不取地面游程左端——树干底线与地面共线，
    # 会把游程向左延长 0.7m 左右，取左端会把 CA 量长 6%。
    xc = float(x0)
    cd, ca = float(yb - ya), float(xa - xc)
    if cd < 60 or ca < 60:
        raise ValueError("地面或树高太短（cd=%.0f, ca=%.0f），量图失败" % (cd, ca))

    y_b, wbest = None, 0
    for y in range(int(ya + 0.15 * cd), int(ya + 0.45 * cd)):
        for a, b in runs(px, y, x0 - 10, x0 + 11):
            if a <= x0 <= b and (b - a) > wbest:
                wbest, y_b = b - a, y
    if y_b is None:
        raise ValueError("CD 那一列上没找到 B 点")

    res = []
    for xi in range(int(xc + 0.25 * ca), int(xc + 0.70 * ca)):
        ypred = yg + (xi - xa) * (ya - yg) / (x0 - xa)
        cand = [y for y in range(int(ypred) - 10, int(ypred) + 11) if px[xi, y] < TH]
        if cand:
            res.append(abs(sum(cand) / len(cand) - ypred))
    if not res:
        raise ValueError("DA 线没找到")

    return {
        "scalars": {
            "ca_over_cd": round(ca / cd, 3),
            "b_over_cd": round((yb - y_b) / cd, 3),
            "da_res_px": round(max(res), 2),
        },
        "bools": {"a_right_of_c": bool(xa > xc), "d_above_c": bool(ya < yb)},
        "res": [round(sum(res) / len(res), 2)],
    }


def meas_qb23(path):
    """B 卷第 23 题：五子棋棋盘（虚线网格）＋12 枚棋子。

    这题的致命错法是「棋子串位」「棋盘格数不对」，都不是长度比例能抓的，所以分两步：
    ① 格线：把像素分「细」（左右/上下 ±5px 内无墨）与「宽」两类，细的做行列投影。
       虚线占空 55% 远高于阈值 0.15；棋子圆盘/圆环一律算宽，撑不出假峰（这条是 12-15
       试出来的：白子 0.18mm 描边在纯灰掩膜里会和格线混，多出假簇）。空白格被棋子
       挡住的那条格线用行距的等差数列补位，再在 ±0.12 节拍内吸附到最近的簇。
    ② 棋子：在格点阵上扫同心圆环，最黑一圈占空比 >0.55 判有子，内圈 >0.3 判黑棋。
       不找连通块的原因：原卷格线是黑的，按暗像素连通整盘会粘成一坨。
    产出全部以「1 格」为单位（位移无关）；棋谱期望值见 EXP_B/EXP_W。
    注意：原卷黑子是**斜线阴影圆**，内圈覆盖率低，本规格会把它们判成白子（原卷量出
    3B8W）；棋谱基准是人工核定的——12-15 用 _dbg23.py 的环形墨迹率独立复核过，
    位置与 EXP_B/EXP_W 完全一致，且已与裁图逐格目视对照。"""
    im, px = load(path)
    W, H = im.size
    nw = [[px[x, y] < 215 for y in range(H)] for x in range(W)]
    col, row = [0] * W, [0] * H
    for x in range(W):
        for y in range(H):
            if not nw[x][y]:
                continue
            if (0 <= x - 5 and x + 5 < W and nw[x - 5][y] and nw[x + 5][y]) or \
                    (0 <= y - 5 and y + 5 < H and nw[x][y - 5] and nw[x][y + 5]):
                continue                       # 宽结构：棋子、字母
            col[x] += 1
            row[y] += 1

    def clusters(cnt, n):
        grp = []
        for i, c in enumerate(cnt):
            if c <= 0.15 * n:
                continue
            if grp and i - grp[-1][-1] <= 3:
                grp[-1].append(i)
            else:
                grp.append([i])
        return [sum(g) / len(g) for g in grp]

    xc, yr = clusters(col, H), clusters(row, W)
    if len(xc) < 2 or len(yr) < 2:
        raise ValueError("格线没量到（竖 %d 条、横 %d 条）" % (len(xc), len(yr)))
    pitch = (yr[-1] - yr[0]) / (len(yr) - 1)          # 横线最干净，用它的间距当标准节拍
    nx = int(round((xc[-1] - xc[0]) / pitch))
    xs = []
    for k in range(nx + 1):
        want = xc[0] + k * pitch
        best = min(xc, key=lambda c: abs(c - want))
        xs.append(best if abs(best - want) <= 0.12 * pitch else want)
    ys = yr

    def dark(x, y):
        return 1 if (0 <= x < W and 0 <= y < H and px[x, y] < TH) else 0

    ANG = [(math.cos(t * math.pi / 60), math.sin(t * math.pi / 60)) for t in range(120)]

    def scan(cx, cy):
        best, br, solid = 0.0, 0, 0
        for r in range(max(4, int(0.22 * pitch)), int(0.42 * pitch) + 1):
            v = sum(dark(int(cx + r * c), int(cy + r * s)) for c, s in ANG) / 120.0
            if v >= 0.85:
                solid = r                       # 整圈都在墨里 = 黑子圆盘半径
            if v > best:
                best, br = v, r
        if best <= 0.55:
            return None, 0
        rr = max(1, int(0.5 * br))
        core = sum(dark(int(cx + rr * c), int(cy + rr * s)) for c, s in ANG[:40]) / 40.0
        return ("B" if core > 0.3 else "W"), (solid if solid else br)

    EXP_B = {(4, 0), (5, 1), (7, 1), (6, 2), (5, 3), (4, 4)}
    EXP_W = {(5, 0), (4, 1), (3, 2), (4, 2), (4, 3), (4, 5)}
    black, white, rad = set(), set(), []
    for j, cy in enumerate(ys):
        for i, cx in enumerate(xs):
            t, r = scan(cx, cy)
            if t == "B":
                black.add((i, j))
                rad.append(r)
            elif t == "W":
                white.add((i, j))
                rad.append(r)

    return {
        "scalars": {
            "cells_x": len(xs) - 1,
            "cells_y": len(ys) - 1,
            "n_black": len(black),
            "n_white": len(white),
            "piece_d_over_cell": round(2.0 * sum(rad) / len(rad) / pitch, 2) if rad else 0.0,
        },
        "bools": {
            "layout_ok": bool(black == EXP_B and white == EXP_W),
            "a_is_black": bool((4, 0) in black),
            "b_is_white": bool((3, 2) in white),
        },
        "res": [round(pitch, 2)],
    }


def meas_qb24(path):
    """B 卷第 24 题：Rt△ABC（∠B=90°）、D 在 BC、DE⊥AC 于 E、AE=AB、AD∩BE=P。

    本题几何是确定的（∠A=60°：BC/AB=√3、AC/AB=2、E 是 AC 中点、BD=BC/3=AB/√3、P 是 BE 中点），
    量三件最能看出画歪的事：
      · bc_over_ab：最长竖线／最长横线（12-14 版画成 2.4，原卷 1.74，整张图被拉瘦）；
      · ac_over_ab：A、C 两点距离／AB（原卷 2.01，理论 2）；
      · d_y_over_ab：D 离 AB 的高度／AB（原卷 0.573，理论 0.577）。
        D 的取法：在 BC 左侧 6px 那列找离「y_AB−0.577·AB」最近的墨段中心——
        AD 与 DE 在 D 处几乎平行（斜率 0.577/0.596），汇成一个粗段，正好当 D 用。
    没量 E 的高度：E 处有直角符号，沿 AC 扫「墨最厚」会偏到符号角上（实测偏 0.07，
    原卷 0.848／矢量图 0.774，理论 0.866），噪声太大，E 的约束改由 d 与 ac 间接把住。"""
    im, px = load(path)
    W, H = im.size
    yAB, xA, xB = longest_run_row(im, px)
    xBC, yC, yB = longest_run_col(im, px)
    ab = float(xB - xA)
    bc = float(yB - yC)
    if ab < 60 or bc < 60:
        raise ValueError("AB/BC 太短（%.0f, %.0f），量图失败" % (ab, bc))
    ac = math.hypot(float(xBC - xA), float(yAB - yC))

    want = yAB - 0.577 * ab                     # D 的期望高度
    xcol = int(xBC) - 6
    ys = [y for y in range(max(0, int(want) - 25), min(H, int(want) + 25))
          if 0 <= xcol < W and px[xcol, y] < TH]
    if not ys:
        raise ValueError("BC 左侧没找到 D 处的墨")
    yd = sum(ys) / len(ys)

    return {
        "scalars": {
            "bc_over_ab": round(bc / ab, 3),
            "ac_over_ab": round(ac / ab, 3),
            "d_y_over_ab": round((yAB - yd) / ab, 3),
        },
        "bools": {"a_left_of_b": bool(xA < xB), "c_above_b": bool(yC < yB)},
        "res": [round(ab, 1), round(yd, 1)],
    }


def _vlines(px, W, H, frac=0.22):
    """逐列找「连续 ≥frac·H 的墨段」→ 相邻列（≤4px）聚成一条竖线。
    返回 [(x_mid, y_top, y_bot)]，按 x 升序。竖线的倾斜/字母均撑不出这么长的段。"""
    cand = []
    for x in range(W):
        s = None
        for y in range(H):
            if px[x, y] < TH:
                if s is None:
                    s = y
            elif s is not None:
                if y - s >= frac * H:
                    cand.append((x, s, y - 1))
                s = None
        if s is not None and H - s >= frac * H:
            cand.append((x, s, H - 1))
    groups = []
    for x, a, b in cand:
        if groups and x - groups[-1][-1][0] <= 4:
            groups[-1].append((x, a, b))
        else:
            groups.append([(x, a, b)])
    return [(sum(p[0] for p in g) / len(g), min(p[1] for p in g), max(p[2] for p in g))
            for g in groups]


def _hsegs(px, W, H, minlen):
    """逐行找长 ≥minlen 的横段，相邻行同区间的去重。返回 [(y, x0, x1)]。"""
    raw = []
    for y in range(H):
        for a, b in runs(px, y, 0, W):
            if b - a >= minlen:
                raw.append((y, a, b))
    picked = []
    for y, a, b in raw:
        if not any(abs(y - p[0]) <= 3 and abs(a - p[1]) <= 5 and abs(b - p[2]) <= 5
                   for p in picked):
            picked.append((y, a, b))
    return picked


def meas_qb25(path):
    """B 卷第 25 题：勾股定理三图并排（弦图 / 铁路 / 直角三角形）。

    三幅图各自独立，量四件事：
      · fig1_t：弦图外方上边被内方顶点分出的左段占比。原卷实测 0.358（画出 1:1.82），
        12-14 版写成 a=3>b=2（左段占 0.6）⇒ 内方朝反方向转、整幅图镜像，这条正是抓它的。
        量法：在上边下方 +4px、+8px 两行取「方框内最左那段墨」的中心，直线外推到上边。
      · fig2_ad_over_ab / fig2_bc_over_ab：铁路图两堵墙的高／AB。题干 12/16、8/16；
        原卷只画出 0.675/0.448（都偏矮 10%），12-14 版更把两堵墙画成等高。
      · fig3_bc_over_ac：直角三角形的高／底。原卷 1.43，题干 4/3=1.333。
    竖线一律用「连续长墨段」取，斜边（斜率 1.33）每列只有 1~2px，不会被误认。"""
    im, px = load(path)
    W, H = im.size
    vs = _vlines(px, W, H)
    if len(vs) != 5:
        raise ValueError("竖线应为 5 条（方框左右 + 两堵墙 + 三角形高），实得 %d 条" % len(vs))
    v0, v1, v2, v3, v4 = vs
    hs = _hsegs(px, W, H, minlen=0.10 * W)

    def pick(x0, x1, tol, take="long"):
        """take="long" 取最长的那条（同一根线在扫描件里会横跨 2~3 行、长度不齐）；
        "min"/"max" 取最上/最下。"""
        cand = [s for s in hs
                if (x0 is None or abs(s[1] - x0) <= tol)
                and (x1 is None or abs(s[2] - x1) <= tol)]
        if not cand:
            raise ValueError("找不到期望的横线（x %s..%s）；候选 %s"
                             % (x0, x1, [(round(s[1]), round(s[2]), s[0]) for s in hs]))
        if take == "long":
            return max(cand, key=lambda s: s[2] - s[1])
        best = max(s[2] - s[1] for s in cand)
        cand = [s for s in cand if s[2] - s[1] >= 0.9 * best]   # 先剔除残行
        return (min if take == "min" else max)(cand, key=lambda s: s[0])

    side = v1[0] - v0[0]
    top1 = pick(v0[0], v1[0], 6, "min")
    pick(v0[0], v1[0], 6, "max")                      # 方底（只用于确认存在）
    ab2 = pick(v2[0], v3[0], 6)
    ac3 = pick(None, v4[0], 6)
    if not ac3[1] > v3[0] + 6:
        raise ValueError("图3 底边的左端不在 v3 右侧，认错了")

    # fig1_t：上边下方两行的最左墨段外推
    def leftmost(y):
        rs = [r for r in runs(px, y, int(v0[0]) + 8, int(v1[0]) - 8)]
        if not rs:
            raise ValueError("弦图第 %d 行没有斜线墨迹" % y)
        return (rs[0][0] + rs[0][1]) / 2.0
    yt = top1[0] + 1
    x4, x8 = leftmost(yt + 4), leftmost(yt + 8)
    xT = x4 + (x4 - x8) * (4.0 / 4.0)                 # 斜率固定，回推 4px
    fig1_t = (xT - v0[0]) / side

    ybase = float(ab2[0])
    ad2, bc2 = ybase - v2[1], ybase - v3[1]
    bc3 = ybase - v4[1]
    ac3_len = float(ac3[2] - ac3[1])

    return {
        "scalars": {
            "fig1_t": round(fig1_t, 3),
            "fig2_ad_over_ab": round(ad2 / (v3[0] - v2[0]), 3),
            "fig2_bc_over_ab": round(bc2 / (v3[0] - v2[0]), 3),
            "fig3_bc_over_ac": round(bc3 / ac3_len, 3),
            "fig1_side_over_ab": round(side / (v3[0] - v2[0]), 3),
        },
        "bools": {"three_panels": bool(len(vs) == 5),
                  "fig3_taller_than_fig2": bool(bc3 > ad2)},
        "res": [round(side, 1), round(ybase, 1)],
    }


# ---------- qb26 原语 ----------
def _qb26_panels(px, W, H, n=3):
    """按「整列无墨」切出 n 幅并排图（空隙最小的两段优先合并）。"""
    cols = [any(px[x, y] < TH for y in range(H)) for x in range(W)]
    segs, s = [], None
    for x in range(W):
        if cols[x] and s is None:
            s = x
        elif not cols[x] and s is not None:
            segs.append([s, x - 1]); s = None
    if s is not None:
        segs.append([s, W - 1])
    while len(segs) > n:
        i = min(range(len(segs) - 1), key=lambda k: segs[k + 1][0] - segs[k][1])
        segs[i] = [segs[i][0], segs[i + 1][1]]
        del segs[i + 1]
    if len(segs) != n:
        raise ValueError("并排图应 %d 幅，切开得 %d 段：%s" % (n, len(segs), segs))
    return segs


def _qb26_base(px, H, x0, x1, minlen):
    """面板内横线：取最长的 run，再把它上下 ±4 行里长度 ≥minlen 的 run 一起加权求 y 与 x 界。
    返回 (ybase, xa, xb)。"""
    best = (0, 0, 0, 0)
    for y in range(H):
        for a, b in runs(px, y, x0, x1 + 1):
            if b - a > best[0]:
                best = (b - a, y, a, b)
    if best[0] < minlen:
        raise ValueError("面板 %d..%d 找不到底边（最长横段 %d px）" % (x0, x1, best[0]))
    _, y0, _, _ = best
    sw = sy = 0.0
    xa, xb = 10 ** 9, -1
    for y in range(max(0, y0 - 4), min(H, y0 + 5)):
        for a, b in runs(px, y, x0, x1 + 1):
            if b - a >= minlen:
                sw += b - a; sy += y * (b - a)
                xa = min(xa, a); xb = max(xb, b)
    return sy / sw, xa, xb


def _qb26_track(px, W, H, x0, y0, y1, tol=5.0, step=4, slope=0.0):
    """逐行按「最近游程中心」跟踪一条斜线：从 (x0,y0) 向 y1 走，slope＝初估 dx/dy。"""
    pts, xp, sl, miss = [], float(x0), float(slope), 0
    dy = step if y1 >= y0 else -step
    y = y0
    while (dy > 0 and y <= y1) or (dy < 0 and y >= y1):
        a = int(max(0, round(xp - tol))); b = int(min(W, round(xp + tol) + 1))
        best = None
        for r in runs(px, y, a, b):
            c = (r[0] + r[1]) / 2.0
            if best is None or abs(c - xp) < abs(best - xp):
                best = c
        if best is None:
            miss += 1
            if miss >= 2:
                break
        else:
            miss = 0
            pts.append((best, y))
            if len(pts) >= 2:
                k = min(6, len(pts))
                sl = (pts[-1][0] - pts[-k][0]) / float(pts[-1][1] - pts[-k][1])
        xp = (pts[-1][0] if pts else x0) + sl * dy
        y += dy
    return pts


def _qb26_fit(pts, tol=2.0):
    """迭代剔除离群点的稳健最小二乘，返回 (sw, a, b, res, n)。
    sw=False：y=a·x+b；sw=True：x=a·y+b。
    重绘图的 AD 是真竖线（x 全等），按 y=kx+b 拟合会除零，故 x 方差为 0 时
    改把 x 当因变量；取用一律走 _qb26_lx／_qb26_ly／_qb26_cross。"""
    cur = list(pts)
    xs = [p[0] for p in cur]
    sw = (max(xs) - min(xs)) < 1e-9

    def _uv(ps):
        # v = a·u + b 的取法：sw=False 时 (u,v)=(x,y)；sw=True 时 (u,v)=(y,x)
        return [(p[1], p[0]) for p in ps] if sw else list(ps)

    def _ls(ps):
        r = fit([(p[1], p[0]) for p in ps] if sw else ps)
        return (r[0], r[1]) if r is not None else None

    r0 = _ls(cur)
    if r0 is None:
        sw = not sw
        r0 = _ls(cur)
    if r0 is None:
        raise ValueError("_qb26_fit: 拟合失败（%d 点）" % len(pts))
    a, b = r0
    for _ in range(6):
        res = [abs(p[0] - (a * p[1] + b)) if sw else abs(p[1] - (a * p[0] + b))
               for p in cur]
        sr = sorted(res)
        n_ = len(sr)
        med = sr[n_ // 2] if n_ % 2 else 0.5 * (sr[n_ // 2 - 1] + sr[n_ // 2])
        keep = [p for p, r_ in zip(cur, res) if r_ <= max(tol, 2.5 * med)]
        if len(keep) == len(cur) or len(keep) < 4:
            break
        cur = keep
        rr = _ls(cur)
        if rr is not None:
            a, b = rr
    res = max(abs(p[0] - (a * p[1] + b)) if sw else abs(p[1] - (a * p[0] + b))
              for p in cur)
    if res > 3 * tol or len(cur) < 0.6 * len(pts):
        # 两点定线一致性（穷举）救场：重绘图图③ 的 E 字母落在扫描带内，带内两簇墨迹
        # 各占一半时最小二乘初值救不回来（实测 slope 0.30、res 21px）。
        uv = _uv(pts)
        best = None
        n_ = len(uv)
        for i in range(n_):
            for j in range(i + 1, n_):
                du = uv[j][0] - uv[i][0]
                if abs(du) < 1e-6:
                    continue
                a_ = (uv[j][1] - uv[i][1]) / du
                b_ = uv[i][1] - a_ * uv[i][0]
                cnt = sum(1 for u, v in uv if abs(v - (a_ * u + b_)) <= tol)
                if best is None or cnt > best[0]:
                    best = (cnt, a_, b_)
        if best is not None:
            _, a, b = best
            inl = [p for p, (u, v) in zip(pts, uv) if abs(v - (a * u + b)) <= tol]
            if len(inl) >= 4:
                cur = inl
            rr = _ls(cur)
            if rr is not None:
                a, b = rr
            res = max(abs(p[0] - (a * p[1] + b)) if sw else abs(p[1] - (a * p[0] + b))
                      for p in cur)
    res = max(abs(p[0] - (a * p[1] + b)) if sw else abs(p[1] - (a * p[0] + b))
              for p in cur)
    return sw, a, b, res, len(cur)


def _qb26_pq(L):
    """(sw, a, b) → 隐式 Ax+By+C=0。"""
    sw, a, b = L[0], L[1], L[2]
    return (1.0, -a, -b) if sw else (a, -1.0, b)


def _qb26_lx(L, y):
    """线上给定 y 的 x。"""
    return L[1] * y + L[2] if L[0] else (y - L[2]) / L[1]


def _qb26_cross(L1, L2):
    """两线交点 (x, y)。"""
    A1, B1, C1 = _qb26_pq(L1)
    A2, B2, C2 = _qb26_pq(L2)
    d = A1 * B2 - A2 * B1
    return ((B1 * C2 - C1 * B2) / d, (C1 * A2 - A1 * C2) / d)


def _qb26_dxdy(L):
    """dx/dy（给沿 y 逐行跟踪用的斜率提示）。"""
    return L[1] if L[0] else 1.0 / L[1]


def meas_qb26(path):
    """B 卷第 26 题：AB=AC、D 为 BC 中点，三图并排（①② 等腰直角；③ 高瘦等腰＋尺规痕迹）。

    量 17 个比例量＋ 4 个布尔量：
      图① f1_h_bc（高/BC）、f1_apex（顶点横向位置）、f1_e（AE/AB）、f1_f（AF/AC）；
      图② f2_h_bc、f2_apex、f2_be（BE/BD）、f2_af（AF/AE）、bool f2_has_df；
      图③ f3_h_bc、f3_apex、f3_be（BE/BD）、f3_am（AM/AE）、f3_an（AN/AC）、
           f3_ap（AP/AG，P＝DN 线的上端点落在 AG 上）、f3_dg（DG/h，G＝BC 延长线上射线落点）、
           f3_tail_dm／f3_tail_dn（两条过 D 直线伸出 BC 下方的长度/h）；
           bool f3_has_ag、f3_dn_past_ac（DN 穿过 AC 后还继续到 AG）。
    量法：面板按空白列切；底边取最长横段；斜边/射线用逐行最近游程跟踪＋剔除离群点拟合；
    图③的 DM、DN 两线＝逐行扣除 5 条已知射线后的「多余游程」按 AD 左右分开拟合。
    """
    im, px = load(path)
    W, H = im.size
    ps = _qb26_panels(px, W, H, 3)
    out = {"scalars": {}, "bools": {}, "res": []}
    sc, bl, rs = out["scalars"], out["bools"], out["res"]

    # ---------------- 图① ----------------
    x0, x1 = ps[0]
    yb1, b1a, b1b = _qb26_base(px, H, x0, x1, 0.15 * W)
    y_s = int(yb1) - 10
    r_s = runs(px, y_s, x0, x1 + 1)
    h_est = 0.5 * (b1b - b1a)
    y_top = int(yb1 - 0.55 * h_est)
    tAB = _qb26_track(px, W, H, (r_s[0][0] + r_s[0][1]) / 2.0, y_s, y_top)
    tAC = _qb26_track(px, W, H, (r_s[-1][0] + r_s[-1][1]) / 2.0, y_s, y_top)
    LAB = _qb26_fit(tAB)
    LAC = _qb26_fit(tAC)
    r1, r2 = LAB[3], LAC[3]
    xA1, yA1 = _qb26_cross(LAB, LAC)
    xB1, xC1 = _qb26_lx(LAB, yb1), _qb26_lx(LAC, yb1)
    BC1, h1 = xC1 - xB1, yb1 - yA1
    # DE / DF：底边上方 30px 行里，AB 与 AC 之间最左、最右的游程
    y_d = int(yb1) - 30
    rs_d = runs(px, y_d, x0, x1 + 1)
    xa_, xc_ = _qb26_lx(LAB, y_d), _qb26_lx(LAC, y_d)
    mid = [r for r in rs_d if xa_ + 4 < (r[0] + r[1]) / 2.0 < xc_ - 4]
    if len(mid) < 2:
        raise ValueError("图① 行 %d 找不到 DE/DF（%s）" % (y_d, rs_d))
    tDE = _qb26_track(px, W, H, (mid[0][0] + mid[0][1]) / 2.0, y_d, int(yb1 - 0.56 * h1), tol=4.5)
    tDF = _qb26_track(px, W, H, (mid[-1][0] + mid[-1][1]) / 2.0, y_d, int(yb1 - 0.30 * h1), tol=4.5)
    LDE = _qb26_fit(tDE)
    LDF = _qb26_fit(tDF)
    r3, r4 = LDE[3], LDF[3]
    xE1, yE1 = _qb26_cross(LAB, LDE)
    xF1, yF1 = _qb26_cross(LAC, LDF)
    sc["f1_h_bc"] = round(h1 / BC1, 3)
    sc["f1_apex"] = round((xA1 - xB1) / BC1, 3)
    sc["f1_e"] = round((yE1 - yA1) / h1, 3)
    sc["f1_f"] = round((yF1 - yA1) / h1, 3)
    rs += [round(r1, 1), round(r2, 1), round(r3, 1), round(r4, 1)]

    # ---------------- 图② ----------------
    x0, x1 = ps[1]
    yb2, b2a, b2b = _qb26_base(px, H, x0, x1, 0.15 * W)
    y_s = int(yb2) - 10
    r_s = runs(px, y_s, x0, x1 + 1)
    h_est = 0.5 * (b2b - b2a)
    y_top = int(yb2 - 0.50 * h_est)
    tAB = _qb26_track(px, W, H, (r_s[0][0] + r_s[0][1]) / 2.0, y_s, y_top)
    tAC = _qb26_track(px, W, H, (r_s[-1][0] + r_s[-1][1]) / 2.0, y_s, y_top)
    L2AB = _qb26_fit(tAB)
    L2AC = _qb26_fit(tAC)
    r1, r2 = L2AB[3], L2AC[3]
    xA2, yA2 = _qb26_cross(L2AB, L2AC)
    xB2, xC2 = _qb26_lx(L2AB, yb2), _qb26_lx(L2AC, yb2)
    BC2, h2 = xC2 - xB2, yb2 - yA2
    # AE：底上 12px 行里 AB 右侧第一条（游程第 2 条）
    y_e = int(yb2) - 12
    rs_e = runs(px, y_e, x0, x1 + 1)
    if len(rs_e) < 4:
        raise ValueError("图② 行 %d 游程不足（%s）" % (y_e, rs_e))
    tAE = _qb26_track(px, W, H, (rs_e[1][0] + rs_e[1][1]) / 2.0, y_e, int(yb2 - 0.30 * h2), tol=4.5)
    LAE = _qb26_fit(tAE)
    r3 = LAE[3]
    xE2 = _qb26_lx(LAE, yb2)
    # CF：自下而上扫「宽游程」(≥5.5px，浅斜线的横切宽)
    cf_pts = []
    for y in range(int(yb2 - 0.33 * h2), int(yb2 - 0.05 * h2)):
        for a, b in runs(px, y, x0, x1 + 1):
            if b - a >= 5.5:
                cf_pts.append(((a + b) / 2.0, y))
    if len(cf_pts) < 8:
        raise ValueError("图② CF 宽游程太少（%d）" % len(cf_pts))
    LCF = _qb26_fit(cf_pts, tol=2.5)
    r4 = LCF[3]
    xF2, yF2 = _qb26_cross(LAE, LCF)
    sc["f2_h_bc"] = round(h2 / BC2, 3)
    sc["f2_apex"] = round((xA2 - xB2) / BC2, 3)
    sc["f2_be"] = round((xE2 - xB2) / ((xC2 - xB2) / 2.0), 3)
    sc["f2_af"] = round((yF2 - yA2) / (yb2 - yA2), 3)
    # DF 存在？取 F 与 D(BC 中点) 连线中点查墨
    xD2 = (xB2 + xC2) / 2.0
    mx, my = (xF2 + xD2) / 2.0, (yF2 + yb2) / 2.0
    bl["f2_has_df"] = any(px[int(mx) + dx, int(my) + dy] < TH
                          for dx in range(-3, 4) for dy in range(-3, 4))
    rs += [round(r3, 1), round(r4, 1)]

    # ---------------- 图③ ----------------
    x0, x1 = ps[2]
    yb3, b3a, b3b = _qb26_base(px, H, x0, x1, 0.15 * W)
    # 顶点：从最上面往下找第一行「恰好 5 条游程」（五条射线分开的那一行）
    y5 = None
    for y in range(0, H):
        r5 = runs(px, y, x0, x1 + 1)
        if len(r5) == 5 and all(b - a <= 12 for a, b in r5):
            y5 = y; break
    if y5 is None:
        raise ValueError("图③ 找不到 5 条射线分开的起始行")
    r5 = runs(px, y5 + 4, x0, x1 + 1)
    y_end = int(y5 + 0.42 * (yb3 - y5))
    names5 = ["AB", "AE", "AD", "AC", "AG"]
    L3 = {}
    for nm, r in zip(names5, r5):
        pts = _qb26_track(px, W, H, (r[0] + r[1]) / 2.0, y5 + 4, y_end, tol=5.0, step=4)
        L3[nm] = _qb26_fit(pts)
    xA3, yA3 = _qb26_cross(L3["AB"], L3["AC"])
    xB3, xE3, xC3, xG3 = (_qb26_lx(L3[nm], yb3) for nm in ("AB", "AE", "AC", "AG"))
    xD3 = _qb26_lx(L3["AD"], yb3)
    BC3, h3 = xC3 - xB3, yb3 - yA3
    sc["f3_h_bc"] = round(h3 / BC3, 3)
    sc["f3_apex"] = round((xA3 - xB3) / BC3, 3)
    sc["f3_be"] = round((xE3 - xB3) / (xD3 - xB3), 3)
    sc["f3_dg"] = round((xG3 - xD3) / h3, 3)

    # DM / DN：逐行扣除 5 条射线后剩下的「多余游程」，按 AD 左右分开
    for nm in ("AB", "AE", "AC", "AG"):
        pass
    dm_pts, dn_pts = [], []
    for y in range(int(yb3 - 0.70 * h3), int(yb3 - 0.05 * h3), 2):
        xad = _qb26_lx(L3["AD"], y)
        for a, b in runs(px, y, x0, x1 + 1):
            c = (a + b) / 2.0
            if any(abs(_qb26_lx(L3[nm], y) - c) < 4.5 for nm in ("AB", "AE", "AC", "AG")) \
                    or abs(c - xad) < 4.5:
                continue
            (dm_pts if c < xad else dn_pts).append((c, y))
    LDM = _qb26_fit(dm_pts)
    LDN = _qb26_fit(dn_pts)
    r5_, r6_ = LDM[3], LDN[3]
    xM, yM = _qb26_cross(L3["AE"], LDM)
    xN, yN = _qb26_cross(L3["AC"], LDN)
    xP, yP = _qb26_cross(L3["AG"], LDN)
    sc["f3_am"] = round((yM - yA3) / (yb3 - yA3), 3)
    sc["f3_an"] = round((yN - yA3) / (yb3 - yA3), 3)
    sc["f3_ap"] = round((yP - yA3) / (yb3 - yA3), 3)

    # 两条尾巴：从 D 向下沿 DM、DN 跟踪
    kdm, kdn = _qb26_dxdy(LDM), _qb26_dxdy(LDN)
    tdm = _qb26_track(px, W, H, xD3 + 4 * kdm, int(yb3) + 4, min(H - 1, int(yb3 + 0.9 * h3)),
                      tol=5.0, step=3, slope=kdm)
    tdn = _qb26_track(px, W, H, xD3 + 4 * kdn, int(yb3) + 4, min(H - 1, int(yb3 + 0.9 * h3)),
                      tol=7.0, step=3, slope=kdn)
    dlm = math.hypot(tdm[-1][0] - xD3, tdm[-1][1] - yb3) if tdm else 0.0
    dln = math.hypot(tdn[-1][0] - xD3, tdn[-1][1] - yb3) if tdn else 0.0
    sc["f3_tail_dm"] = round(dlm / h3, 3)
    sc["f3_tail_dn"] = round(dln / h3, 3)
    # DN 穿过 AC 之后是否还继续到 AG：取 N、P 的中点查墨
    qx, qy = (xN + xP) / 2.0, (yN + yP) / 2.0
    bl["f3_dn_past_ac"] = any(px[int(qx) + dx, int(qy) + dy] < TH
                              for dx in range(-3, 4) for dy in range(-3, 4))
    bl["f3_has_ag"] = bool(len(_qb26_track(px, W, H, (r5[4][0] + r5[4][1]) / 2.0, y5 + 4,
                                           y_end, tol=5.0)) >= 8)
    rs += [round(r5_, 1), round(r6_, 1)]
    return out



def _q06_biggest_comp(a, th=TH):
    """返回最大连通块（8 邻域）的像素坐标 (array Nx2, 列=x 行=y)。"""
    import numpy as np
    H, W = a.shape
    m = a < th
    seen = np.zeros_like(m, dtype=bool)
    best = []
    ys, xs = np.where(m)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        st = [(y0, x0)]
        seen[y0, x0] = True
        comp = []
        while st:
            y, x = st.pop()
            comp.append((x, y))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < H and 0 <= xx < W and m[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        st.append((yy, xx))
        if len(comp) > len(best):
            best = comp
    return np.array(best, dtype=float)


def _q06_lines(pts, k=5):
    """Hough 逐条找 k 条直线：返回 [(nx, ny, c, t0, t1, dirx, diry)]。

    (nx,ny,c) 为法式直线 nx·x+ny·y=c；dir=(dirx,diry) 为线方向单位向量，
    t0/t1 为该线 inliers 沿 dir 的投影范围（用来判定交点是否落在线段内）。
    """
    import numpy as np
    P = pts.copy()
    out = []
    thetas = np.deg2rad(np.arange(0.0, 180.0, 0.5))
    ct, st = np.cos(thetas), np.sin(thetas)
    for _ in range(k):
        if len(P) < 30:
            break
        rho = P[:, 0][None, :] * ct[:, None] + P[:, 1][None, :] * st[:, None]
        rmin = rho.min()
        nb = int(rho.max() - rmin) + 2
        acc = np.zeros((len(thetas), nb), dtype=np.int32)
        idx = np.clip(((rho - rmin).astype(int)), 0, nb - 1)
        rows = np.repeat(np.arange(len(thetas)), P.shape[0])
        np.add.at(acc, (rows, idx.ravel()), 1)
        t_i, b_i = np.unravel_index(np.argmax(acc), acc.shape)
        th = thetas[t_i]
        nx, ny = math.cos(th), math.sin(th)
        r0 = rmin + b_i
        m = np.abs(P[:, 0] * nx + P[:, 1] * ny - r0) <= 2.0
        if m.sum() < 25:
            break
        Q = P[m]
        c = Q.mean(0)
        _, _, vt = np.linalg.svd(Q - c, full_matrices=False)
        v = vt[0]
        nx, ny = -v[1], v[0]
        cc = nx * c[0] + ny * c[1]
        d2 = np.abs(P[:, 0] * nx + P[:, 1] * ny - cc)
        m2 = d2 <= 2.2
        Q2 = P[m2]
        t = np.sort(Q2[:, 0] * v[0] + Q2[:, 1] * v[1])
        # 只取最长的一段连续 t（隔 >6px 就断）：别线交叉处蹭进来的孤立像素不拉伸线段范围
        brk = np.where(np.diff(t) > 6.0)[0]
        segs = np.split(t, brk + 1)
        t = max(segs, key=len)
        out.append((nx, ny, cc, float(t.min()), float(t.max()), v[0], v[1]))
        P = P[~m2]
    return out


def _q06_inter(l1, l2):
    """两线交点 + 是否落在两线的线段范围内。"""
    import numpy as np
    A = np.array([l1[:2], l2[:2]], dtype=float)
    det = A[0, 0] * A[1, 1] - A[0, 1] * A[1, 0]
    if abs(det) < 1e-6:
        return None
    x, y = np.linalg.solve(A, np.array([l1[2], l2[2]], dtype=float))
    ok = True
    for l in (l1, l2):
        t = x * l[5] + y * l[6]
        if t < l[3] - 5 or t > l[4] + 5:
            ok = False
    return (float(x), float(y), ok)


def meas_q06(path):
    """苏大实验润学课堂 1026 第 6 题：△ABF≌△CDE 条件判定图。

    A 左上、D 右上、B 左下、C 右下、E、F 在 AC 上；5 条线：AB、AC、BF、ED、DC。
    先把字母当小连通块滤掉（只留最大连通块＝线网），Hough 找 5 条线 → 两两求交，
    只保留落在线段范围内的交点（6 个真顶点），按 y 排：最上两点 A(左)/D(右)、
    最下两点 B(左)/C(右)、中间两点贴近 A 的＝E、另一＝F。一切长度都除以 AC。
    """
    import numpy as np
    im = Image.open(path).convert("L")
    a = np.asarray(im).astype(float)
    H, W = a.shape
    pts = _q06_biggest_comp(a)
    lines = _q06_lines(pts, k=5)
    inter = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            p = _q06_inter(lines[i], lines[j])
            if p and p[2]:
                inter.append(p[:2])
    pts_u = []
    for x, y in inter:
        for g in pts_u:
            if math.hypot(x - g[0], y - g[1]) < 8:
                g[2].append((x, y)); break
        else:
            pts_u.append([x, y, [(x, y)]])
    P = [(sum(p[0] for p in g[2]) / len(g[2]), sum(p[1] for p in g[2]) / len(g[2])) for g in pts_u]
    P.sort(key=lambda p: p[1])
    if len(P) != 6:
        return {"scalars": {}, "bools": {}, "res": "vertices=%d" % len(P)}
    top, mid, bot = P[:2], P[2:4], P[-2:]
    A = min(top, key=lambda p: p[0]); D = max(top, key=lambda p: p[0])
    B = min(bot, key=lambda p: p[0]); C = max(bot, key=lambda p: p[0])
    if math.hypot(mid[0][0] - A[0], mid[0][1] - A[1]) <= math.hypot(mid[1][0] - A[0], mid[1][1] - A[1]):
        E, F = mid[0], mid[1]
    else:
        E, F = mid[1], mid[0]

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    AC = dist(A, C)
    sc = {}
    sc["ae_ac"] = round(dist(A, E) / AC, 3)
    sc["cf_ac"] = round(dist(C, F) / AC, 3)
    sc["ef_ac"] = round(dist(E, F) / AC, 3)
    sc["ab_ac"] = round(dist(A, B) / AC, 3)
    sc["bf_ac"] = round(dist(B, F) / AC, 3)
    sc["ed_ac"] = round(dist(E, D) / AC, 3)
    sc["dc_ac"] = round(dist(D, C) / AC, 3)
    sc["ang_afb"] = round(ang(A, F, B), 1)
    sc["ang_ced"] = round(ang(C, E, D), 1)
    ux, uy = (C[0] - A[0]) / AC, (C[1] - A[1]) / AC

    def h_ac(p):
        return abs((p[0] - A[0]) * (-uy) + (p[1] - A[1]) * ux) / AC

    sc["hd_ac"] = round(h_ac(D), 3)
    sc["hb_ac"] = round(h_ac(B), 3)
    res = 0.0
    for p in (E, F):
        res = max(res, abs((p[0] - A[0]) * (-uy) + (p[1] - A[1]) * ux))
    bl = {"E_F_on_AC": bool(res < 2.5)}
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl,
            "res": round(float(res), 2)}


def meas_q07(path):
    """苏大实验润学课堂 1026 第 7 题：△ABC≌△DEC（C 公共顶点，E 在 AB 上，∠ACD=28°）。

    最大连通块 → Hough 6 线（AB、AC、BC、CE、ED、DC）→ 交点按线内范围筛 → 聚类：
    最上＝C，最左＝D，最下排三点按 x＝A、E、B，余下＝AC×ED 内部交点 X。
    E 认作「下排中间」那个（AB 上的点）；全部长度除以 AC。
    """
    import numpy as np
    im = Image.open(path).convert("L")
    a = np.asarray(im).astype(float)
    pts = _q06_biggest_comp(a)
    lines = _q06_lines(pts, k=6)
    inter = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            p_ = _q06_inter(lines[i], lines[j])
            if p_ and p_[2]:
                inter.append(p_[:2])
    pts_u = []
    for x, y in inter:
        for g in pts_u:
            if math.hypot(x - g[0], y - g[1]) < 8:
                g[2].append((x, y)); break
        else:
            pts_u.append([x, y, [(x, y)]])
    P = [(sum(q[0] for q in g[2]) / len(g[2]), sum(q[1] for q in g[2]) / len(g[2])) for g in pts_u]
    if len(P) != 6:
        return {"scalars": {}, "bools": {}, "res": "vertices=%d" % len(P)}
    C_ = min(P, key=lambda q: q[1])
    D_ = min(P, key=lambda q: q[0])
    rest = [q for q in P if q is not C_ and q is not D_]
    rest.sort(key=lambda q: -q[1])
    bot = sorted(rest[:3], key=lambda q: q[0])
    A_, E_, B_ = bot

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    AC = dist(A_, C_)
    sc = {}
    sc["ab_ac"] = round(dist(A_, B_) / AC, 3)
    sc["ae_ac"] = round(dist(A_, E_) / AC, 3)
    sc["eb_ac"] = round(dist(E_, B_) / AC, 3)
    sc["bc_ac"] = round(dist(B_, C_) / AC, 3)
    sc["ce_ac"] = round(dist(C_, E_) / AC, 3)
    sc["de_ac"] = round(dist(D_, E_) / AC, 3)
    sc["dc_ac"] = round(dist(D_, C_) / AC, 3)
    sc["ang_acd"] = round(ang(A_, C_, D_), 1)
    sc["ang_bce"] = round(ang(B_, C_, E_), 1)
    sc["ang_b"] = round(ang(A_, B_, C_), 1)
    sc["ang_a"] = round(ang(B_, A_, C_), 1)
    # A-E-B 共线残差（px）
    res = abs((E_[0] - A_[0]) * (B_[1] - A_[1]) - (E_[1] - A_[1]) * (B_[0] - A_[0])) / dist(A_, B_)
    bl = {"AEB_collinear": bool(res < 1.5)}
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl,
            "res": round(float(res), 2)}


def meas_q08(path):
    """苏大实验润学课堂 1026 第 8 题：Rt△ABC（∠C=90°，6-8-10）＋动线段 DE=6＋中点 N＋M∈AB。

    最大连通块 → Hough 5 线（AC、CB、AB、DE、NM）→ 交点按线内范围筛 → 7 顶点：
    最上＝A，底边两端左＝C 右＝B；余下最左（贴 AC）＝D，余下最下（贴 CB）＝E；
    剩下两点 x 大者＝M（在 AB 上）、另一＝N（在 DE 上）。长度全除以 AC。
    """
    import numpy as np
    im = Image.open(path).convert("L")
    a = np.asarray(im).astype(float)
    pts = _q06_biggest_comp(a)
    lines = _q06_lines(pts, k=5)
    inter = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            p_ = _q06_inter(lines[i], lines[j])
            if p_ and p_[2]:
                inter.append(p_[:2])
    pts_u = []
    for x, y in inter:
        for g in pts_u:
            if math.hypot(x - g[0], y - g[1]) < 8:
                g[2].append((x, y)); break
        else:
            pts_u.append([x, y, [(x, y)]])
    P = [(sum(q[0] for q in g[2]) / len(g[2]), sum(q[1] for q in g[2]) / len(g[2])) for g in pts_u]
    if len(P) != 7:
        return {"scalars": {}, "bools": {}, "res": "vertices=%d" % len(P)}
    A_ = min(P, key=lambda q: q[1])
    rest = [q for q in P if q is not A_]
    ymax = max(q[1] for q in rest)
    bot = [q for q in rest if q[1] >= ymax - 6.0]
    C_ = min(bot, key=lambda q: q[0])
    B_ = max(bot, key=lambda q: q[0])
    rest = [q for q in rest if q is not C_ and q is not B_]
    D_ = min(rest, key=lambda q: q[0])
    rest = [q for q in rest if q is not D_]
    E_ = max(rest, key=lambda q: q[1])
    rest = [q for q in rest if q is not E_]
    M_ = max(rest, key=lambda q: q[0])
    N_ = min(rest, key=lambda q: q[0])

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    def pl(p, q, r):
        """点 r 到直线 pq 的垂距（px）。"""
        return abs((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / dist(p, q)

    AC = dist(A_, C_)
    sc = {}
    sc["ab_ac"] = round(dist(A_, B_) / AC, 3)
    sc["bc_ac"] = round(dist(B_, C_) / AC, 3)
    sc["ad_ac"] = round(dist(A_, D_) / AC, 3)
    sc["dc_ac"] = round(dist(D_, C_) / AC, 3)
    sc["ce_ac"] = round(dist(C_, E_) / AC, 3)
    sc["eb_ac"] = round(dist(E_, B_) / AC, 3)
    sc["de_ac"] = round(dist(D_, E_) / AC, 3)
    sc["dn_ac"] = round(dist(D_, N_) / AC, 3)
    sc["ne_ac"] = round(dist(N_, E_) / AC, 3)
    sc["cn_ac"] = round(dist(C_, N_) / AC, 3)
    sc["nm_ac"] = round(dist(N_, M_) / AC, 3)
    sc["am_ac"] = round(dist(A_, M_) / AC, 3)
    sc["ang_c"] = round(ang(A_, C_, B_), 1)
    sc["ang_a"] = round(ang(B_, A_, C_), 1)
    sc["ang_b"] = round(ang(A_, B_, C_), 1)
    res = max(pl(A_, C_, D_), pl(C_, B_, E_), pl(D_, E_, N_), pl(A_, B_, M_))
    bl = {"D_on_AC": bool(pl(A_, C_, D_) < 2.5), "E_on_CB": bool(pl(C_, B_, E_) < 2.5),
          "N_on_DE": bool(pl(D_, E_, N_) < 2.5), "M_on_AB": bool(pl(A_, B_, M_) < 2.5),
          "DN_eq_NE": bool(abs(dist(D_, N_) - dist(N_, E_)) < 2.5)}
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl,
            "res": round(float(res), 2)}


def meas_q13(path):
    """苏大实验润学课堂 1026 第 13 题：△ABC 中 D∈BC（以 A 为圆心 AC 为半径的弧交 BC），
    B、D 为圆心的两弧交于 M、N，MN 交 AB 于 E（作图痕迹题，按原卷像素级还原）。

    实线网＝最大连通块 → Hough 5 线（AB、AC、BC、AD、ED）→ 交点按线内范围筛 → 5 顶点：
    最上＝A；最下带左右＝B、C；余下两点 y 大（贴 BC）＝D，另一点＝E。
    痕迹特征（暗像素去掉实线网后量）：
      竖直虚线列＝列直方图峰值 → x 及上下端 y；弧 DC＝BC 下方、D..C 之间的暗点 → 最低点与 x 范围。
    一切长度除以 BC。原卷图与重绘图同一把尺子量，直接比。
    """
    import numpy as np
    im = Image.open(path).convert("L")
    a = np.asarray(im).astype(float)
    H, W = a.shape
    pts = _q06_biggest_comp(a)
    lines = _q06_lines(pts, k=5)
    inter = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            p_ = _q06_inter(lines[i], lines[j])
            if p_ and p_[2]:
                inter.append(p_[:2])
    pts_u = []
    for x, y in inter:
        for g in pts_u:
            if math.hypot(x - g[0], y - g[1]) < 8:
                g[2].append((x, y)); break
        else:
            pts_u.append([x, y, [(x, y)]])
    P = [(sum(q[0] for q in g[2]) / len(g[2]), sum(q[1] for q in g[2]) / len(g[2])) for g in pts_u]
    if len(P) != 5:
        return {"scalars": {}, "bools": {}, "res": "vertices=%d" % len(P)}
    A_ = min(P, key=lambda q: q[1])
    rest = [q for q in P if q is not A_]
    ymax = max(q[1] for q in rest)
    bot = [q for q in rest if q[1] >= ymax - 6.0]
    B_ = min(bot, key=lambda q: q[0])
    C_ = max(bot, key=lambda q: q[0])
    rest = [q for q in rest if q is not B_ and q is not C_]
    D_ = max(rest, key=lambda q: q[1])
    E_ = min(rest, key=lambda q: q[1])

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    def pl(p, q, r):
        return abs((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / dist(p, q)

    BC = dist(B_, C_)
    sc = {}
    sc["ab_bc"] = round(dist(A_, B_) / BC, 4)
    sc["ac_bc"] = round(dist(A_, C_) / BC, 4)
    sc["ad_bc"] = round(dist(A_, D_) / BC, 4)
    sc["bd_bc"] = round(dist(B_, D_) / BC, 4)
    sc["cd_bc"] = round(dist(C_, D_) / BC, 4)
    sc["ed_bc"] = round(dist(E_, D_) / BC, 4)
    sc["eb_bc"] = round(dist(E_, B_) / BC, 4)
    sc["ang_bac"] = round(ang(B_, A_, C_), 1)
    sc["ang_abc"] = round(ang(A_, B_, C_), 1)
    sc["ang_aed"] = round(ang(A_, E_, D_), 1)

    # ---- 痕迹特征：去实线网后的暗像素 ----
    dark = a < TH
    comp = np.zeros((H, W), dtype=bool)
    comp[pts[:, 1].astype(int), pts[:, 0].astype(int)] = True
    rem = dark & ~comp
    colcnt = rem.sum(axis=0).astype(float)
    x0 = int(np.argmax(colcnt))
    lo, hi = max(0, x0 - 3), min(W, x0 + 4)
    cw = colcnt[lo:hi]
    cols = np.arange(lo, hi)
    sel = cw >= 0.6 * colcnt[x0]
    xdash = float((cols[sel] * cw[sel]).sum() / cw[sel].sum())
    c0, c1 = int(round(xdash)) - 2, int(round(xdash)) + 3
    strip = rem[:, max(0, c0):min(W, c1)]
    ys_ = np.where(strip.any(axis=1))[0]
    ytop, ybot = float(ys_.min()), float(ys_.max())

    ylo = int(BC * 0.0 + (B_[1] + C_[1]) / 2.0 + 3)
    xl = int(D_[0] + 0.02 * BC)
    xr = int(C_[0] - 0.02 * BC)
    sub = rem[ylo:, xl:xr]
    ya, xa = np.where(sub)
    if len(xa) == 0:
        return {"scalars": {}, "bools": {}, "res": "arc-missing"}
    arc_low = float(ya.max() + ylo)
    arc_xmin = float(xa.min() + xl)
    arc_xmax = float(xa.max() + xl)

    sc["dash_x_bc"] = round((xdash - B_[0]) / BC, 4)
    sc["dash_top_bc"] = round(((B_[1] + C_[1]) / 2.0 - ytop) / BC, 4)
    sc["dash_bot_bc"] = round((ybot - (B_[1] + C_[1]) / 2.0) / BC, 4)
    sc["arc_low_bc"] = round((arc_low - (B_[1] + C_[1]) / 2.0) / BC, 4)
    sc["arc_x0_bc"] = round((arc_xmin - D_[0]) / BC, 4)
    sc["arc_x1_bc"] = round((arc_xmax - D_[0]) / BC, 4)

    res = max(pl(B_, C_, D_), pl(A_, B_, E_))
    mid = (B_[0] + D_[0]) / 2.0
    bl = {"D_on_BC": bool(pl(B_, C_, D_) < 2.5), "E_on_AB": bool(pl(A_, B_, E_) < 2.5),
          "EB_eq_ED": bool(abs(dist(E_, B_) - dist(E_, D_)) < 2.5),
          "dash_mid_BD": bool(abs(xdash - mid) < 2.5),
          "arc_below_BC": bool(arc_low > (B_[1] + C_[1]) / 2.0 + 0.04 * BC)}
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl,
            "res": round(float(res), 2)}


def meas_q16(path):
    """苏大实验润学课堂 1026 第 16 题：△ABC，∠BAC=78°，D、E 在 BC 上，AB=BE，AC=CD（答 ∠DAE=51°）。

    最大连通块 → Hough 5 线（AB、AC、BC、AD、AE）→ 交点按线内范围筛 → 5 顶点：
    最上＝A；其余 4 点都在底边 BC 上，按 x 排＝B、D、E、C。
    长度全除以 BC；全部对设计值（非原卷示意图）。
    """
    import numpy as np
    im = Image.open(path).convert("L")
    a = np.asarray(im).astype(float)
    pts = _q06_biggest_comp(a)
    lines = _q06_lines(pts, k=5)
    inter = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            p_ = _q06_inter(lines[i], lines[j])
            if p_ and p_[2]:
                inter.append(p_[:2])
    pts_u = []
    for x, y in inter:
        for g in pts_u:
            if math.hypot(x - g[0], y - g[1]) < 8:
                g[2].append((x, y)); break
        else:
            pts_u.append([x, y, [(x, y)]])
    P = [(sum(q[0] for q in g[2]) / len(g[2]), sum(q[1] for q in g[2]) / len(g[2])) for g in pts_u]
    if len(P) != 5:
        return {"scalars": {}, "bools": {}, "res": "vertices=%d" % len(P)}
    A_ = min(P, key=lambda q: q[1])
    bot = sorted([q for q in P if q is not A_], key=lambda q: q[0])
    if len(bot) != 4:
        return {"scalars": {}, "bools": {}, "res": "bottom=%d" % len(bot)}
    B_, D_, E_, C_ = bot

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    def pl(p, q, r):
        return abs((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / dist(p, q)

    BC = dist(B_, C_)
    sc = {}
    sc["ab_bc"] = round(dist(A_, B_) / BC, 4)
    sc["ac_bc"] = round(dist(A_, C_) / BC, 4)
    sc["ad_bc"] = round(dist(A_, D_) / BC, 4)
    sc["ae_bc"] = round(dist(A_, E_) / BC, 4)
    sc["bd_bc"] = round(dist(B_, D_) / BC, 4)
    sc["de_bc"] = round(dist(D_, E_) / BC, 4)
    sc["ec_bc"] = round(dist(E_, C_) / BC, 4)
    sc["be_bc"] = round(dist(B_, E_) / BC, 4)
    sc["cd_bc"] = round(dist(C_, D_) / BC, 4)
    sc["ang_bac"] = round(ang(B_, A_, C_), 1)
    sc["ang_abc"] = round(ang(A_, B_, C_), 1)
    sc["ang_acb"] = round(ang(A_, C_, B_), 1)
    sc["ang_dae"] = round(ang(D_, A_, E_), 1)
    res = max(pl(B_, C_, D_), pl(B_, C_, E_))
    bl = {"D_on_BC": bool(pl(B_, C_, D_) < 2.5), "E_on_BC": bool(pl(B_, C_, E_) < 2.5),
          "AB_eq_BE": bool(abs(dist(A_, B_) - dist(B_, E_)) < 2.5),
          "AC_eq_CD": bool(abs(dist(A_, C_) - dist(C_, D_)) < 2.5),
          "order_BDEC": bool(B_[0] < D_[0] < E_[0] < C_[0]),
          "DAE_51": bool(abs(ang(D_, A_, E_) - 51.0) < 0.6)}
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl,
            "res": round(float(res), 2)}


def meas_q20(path):
    """苏大实验润学课堂 1026 第 20 题：点 E、F 在 CD 上，CE=DF，AE=BF，AE∥BF，求证 △AEC≌△BFD。

    最大连通块 → Hough 5 线（AC、CD、DB、AE、FB）→ 交点按线内范围筛 → 6 顶点：
    最上排两点按 x＝A（左）、C（右）；最下排两点按 x＝D（左）、B（右）；
    中间两点按 x＝E（左）、F（右）。长度全除以 CD。
    """
    import numpy as np
    im = Image.open(path).convert("L")
    a = np.asarray(im).astype(float)
    pts = _q06_biggest_comp(a)
    lines = _q06_lines(pts, k=5)
    inter = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            p_ = _q06_inter(lines[i], lines[j])
            if p_ and p_[2]:
                inter.append(p_[:2])
    pts_u = []
    for x, y in inter:
        for g in pts_u:
            if math.hypot(x - g[0], y - g[1]) < 8:
                g[2].append((x, y)); break
        else:
            pts_u.append([x, y, [(x, y)]])
    P = [(sum(q[0] for q in g[2]) / len(g[2]), sum(q[1] for q in g[2]) / len(g[2])) for g in pts_u]
    if len(P) != 6:
        return {"scalars": {}, "bools": {}, "res": "vertices=%d" % len(P)}
    P.sort(key=lambda q: q[1])
    A_, C_ = sorted(P[:2], key=lambda q: q[0])
    E_, F_ = sorted(P[2:4], key=lambda q: q[0])
    D_, B_ = sorted(P[-2:], key=lambda q: q[0])

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    def pl(p, q, r):
        return abs((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / dist(p, q)

    def vang(v1, v2):
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    CD = dist(C_, D_)
    sc = {}
    sc["ac_cd"] = round(dist(A_, C_) / CD, 4)
    sc["bd_cd"] = round(dist(B_, D_) / CD, 4)
    sc["ae_cd"] = round(dist(A_, E_) / CD, 4)
    sc["bf_cd"] = round(dist(B_, F_) / CD, 4)
    sc["ce_cd"] = round(dist(C_, E_) / CD, 4)
    sc["df_cd"] = round(dist(D_, F_) / CD, 4)
    sc["cf_cd"] = round(dist(C_, F_) / CD, 4)
    sc["de_cd"] = round(dist(D_, E_) / CD, 4)
    sc["ef_cd"] = round(dist(E_, F_) / CD, 4)
    sc["ang_eac"] = round(ang(E_, A_, C_), 2)
    sc["ang_ace"] = round(ang(A_, C_, E_), 2)
    sc["ang_aec"] = round(ang(A_, E_, C_), 2)
    sc["ang_fbd"] = round(ang(F_, B_, D_), 2)
    sc["ang_bdf"] = round(ang(B_, D_, F_), 2)
    sc["ang_bfd"] = round(ang(B_, F_, D_), 2)
    sc["ang_ae_fb"] = round(vang((E_[0] - A_[0], E_[1] - A_[1]),
                                 (B_[0] - F_[0], B_[1] - F_[1])), 2)
    res = max(pl(C_, D_, E_), pl(C_, D_, F_))
    bl = {"E_on_CD": bool(pl(C_, D_, E_) < 2.5), "F_on_CD": bool(pl(C_, D_, F_) < 2.5),
          "order_CFED": bool(C_[0] > F_[0] > E_[0] > D_[0] and C_[1] < F_[1] < E_[1] < D_[1]),
          "CE_eq_DF": bool(abs(dist(C_, E_) - dist(D_, F_)) < 2.5),
          "AE_eq_BF": bool(abs(dist(A_, E_) - dist(B_, F_)) < 2.5),
          "AC_eq_BD": bool(abs(dist(A_, C_) - dist(B_, D_)) < 2.5),
          "AE_par_BF": bool(sc["ang_ae_fb"] < 1.0),
          "angC_eq_angD": bool(abs(sc["ang_ace"] - sc["ang_bdf"]) < 1.0),
          "angA_eq_angB": bool(abs(sc["ang_eac"] - sc["ang_fbd"]) < 1.0),
          "angE_eq_angF": bool(abs(sc["ang_aec"] - sc["ang_bfd"]) < 1.0)}
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl,
            "res": round(float(res), 2)}


def meas_q21(path):
    """苏大实验润学课堂 1026 第 21 题：AB=AC，AB 的垂直平分线是 DE，D 在 AC 上。

    最大连通块 → Hough 5 线（AB、AC、BC、DB、DE；E 处直角标记线段短于 DE 不入选）
    → 交点按线内范围筛 → 5 顶点：最上＝C，次上＝D，最下排按 x＝A（左）、E（中）、B（右）。
    长度全除以 AB。
    """
    import numpy as np
    im = Image.open(path).convert("L")
    a = np.asarray(im).astype(float)
    pts = _q06_biggest_comp(a)
    lines = _q06_lines(pts, k=5)
    inter = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            p_ = _q06_inter(lines[i], lines[j])
            if p_ and p_[2]:
                inter.append(p_[:2])
    pts_u = []
    for x, y in inter:
        for g in pts_u:
            if math.hypot(x - g[0], y - g[1]) < 8:
                g[2].append((x, y)); break
        else:
            pts_u.append([x, y, [(x, y)]])
    P = [(sum(q[0] for q in g[2]) / len(g[2]), sum(q[1] for q in g[2]) / len(g[2])) for g in pts_u]
    if len(P) != 5:
        return {"scalars": {}, "bools": {}, "res": "vertices=%d" % len(P)}
    P.sort(key=lambda q: q[1])
    C_, D_ = P[0], P[1]
    A_, E_, B_ = sorted(P[2:5], key=lambda q: q[0])

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    def pl(p, q, r):
        return abs((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / dist(p, q)

    AB = dist(A_, B_)
    sc = {}
    sc["ac_ab"] = round(dist(A_, C_) / AB, 4)
    sc["bc_ab"] = round(dist(B_, C_) / AB, 4)
    sc["ae_ab"] = round(dist(A_, E_) / AB, 4)
    sc["eb_ab"] = round(dist(E_, B_) / AB, 4)
    sc["de_ab"] = round(dist(D_, E_) / AB, 4)
    sc["db_ab"] = round(dist(D_, B_) / AB, 4)
    sc["ad_ab"] = round(dist(A_, D_) / AB, 4)
    sc["dc_ab"] = round(dist(D_, C_) / AB, 4)
    sc["ang_bac"] = round(ang(B_, A_, C_), 2)
    sc["ang_abc"] = round(ang(A_, B_, C_), 2)
    sc["ang_acb"] = round(ang(A_, C_, B_), 2)
    sc["ang_aed"] = round(ang(A_, E_, D_), 2)
    sc["ang_deb"] = round(ang(D_, E_, B_), 2)
    sc["ang_adb"] = round(ang(A_, D_, B_), 2)
    res = max(pl(A_, B_, E_), pl(A_, C_, D_))
    bl = {"E_on_AB": bool(pl(A_, B_, E_) < 2.5), "D_on_AC": bool(pl(A_, C_, D_) < 2.5),
          "order_AEB": bool(A_[0] < E_[0] < B_[0]),
          "order_ADC": bool(A_[1] > D_[1] > C_[1]),
          "AB_eq_AC": bool(abs(dist(A_, B_) - dist(A_, C_)) < 2.5),
          "AE_eq_EB": bool(abs(dist(A_, E_) - dist(E_, B_)) < 2.5),
          "DA_eq_DB": bool(abs(dist(D_, A_) - dist(D_, B_)) < 2.5),
          "DE_perp_AB": bool(abs(sc["ang_deb"] - 90.0) < 1.0),
          "angB_eq_angC": bool(abs(sc["ang_abc"] - sc["ang_acb"]) < 1.0)}
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl,
            "res": round(float(res), 2)}


def meas_q22(path):
    """苏大实验润学课堂 1026 第 22 题：Rt△ABC，∠C=90°（B 左上、C 左下、A 右下）。

    最大连通块 → Hough 3 线（BC、CA、AB；C 处直角标记线短于三条主线不入选）
    → 两两求交 → 3 顶点：最上＝B，最下排按 x＝C（左）、A（右）。长度全除以 CA。
    """
    import numpy as np
    im = Image.open(path).convert("L")
    a = np.asarray(im).astype(float)
    pts = _q06_biggest_comp(a)
    lines = _q06_lines(pts, k=3)
    inter = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            p_ = _q06_inter(lines[i], lines[j])
            if p_ and p_[2]:
                inter.append(p_[:2])
    pts_u = []
    for x, y in inter:
        for g in pts_u:
            if math.hypot(x - g[0], y - g[1]) < 8:
                g[2].append((x, y)); break
        else:
            pts_u.append([x, y, [(x, y)]])
    P = [(sum(q[0] for q in g[2]) / len(g[2]), sum(q[1] for q in g[2]) / len(g[2])) for g in pts_u]
    if len(P) != 3:
        return {"scalars": {}, "bools": {}, "res": "vertices=%d" % len(P)}
    P.sort(key=lambda q: q[1])
    B_ = P[0]
    C_, A_ = sorted(P[1:3], key=lambda q: q[0])

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    CA = dist(C_, A_)
    sc = {}
    sc["bc_ca"] = round(dist(C_, B_) / CA, 4)
    sc["ab_ca"] = round(dist(A_, B_) / CA, 4)
    sc["ang_c"] = round(ang(A_, C_, B_), 2)
    sc["ang_a"] = round(ang(C_, A_, B_), 2)
    sc["ang_b"] = round(ang(A_, B_, C_), 2)
    bl = {"C_right_angle": bool(abs(sc["ang_c"] - 90.0) < 1.0),
          "B_above_C": bool(B_[1] < C_[1]),
          "A_right_of_C": bool(A_[0] > C_[0]),
          "CA_horiz": bool(abs(A_[1] - C_[1]) < 2.5),
          "BC_vert": bool(abs(B_[0] - C_[0]) < 2.5)}
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl, "res": 0.0}


def _q24_track(g, p0, p1, half=4.0, n=90, t0=0.12, t1=0.88, th=175):
    """沿种子线段 p0→p1 的法向加权质心跟踪一条直线，返回采样点 Nx2（x,y）。"""
    import numpy as np
    x0, y0 = p0; x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    H, W = g.shape
    pts = []
    offs = np.arange(-half, half + 0.251, 0.25)
    for t in np.linspace(t0, t1, n):
        cx, cy = x0 + dx * t, y0 + dy * t
        if not (0 <= cx < W and 0 <= cy < H):
            continue
        xs = np.clip((cx + nx * offs).round().astype(int), 0, W - 1)
        ys = np.clip((cy + ny * offs).round().astype(int), 0, H - 1)
        vals = g[ys, xs]
        w = np.clip(th - vals, 0, None)
        if w.sum() > 80:
            o = (offs * w).sum() / w.sum()
            pts.append((cx + nx * o, cy + ny * o))
    return np.array(pts)


def _q24_fitline(pts, it=3):
    """SVD 拟合直线，返回 (nx,ny,c,v,rms,n)；nx·x+ny·y=c。"""
    import numpy as np
    P = pts.copy()
    for _ in range(it):
        c = P.mean(0)
        _, _, vt = np.linalg.svd(P - c, full_matrices=False)
        v = vt[0]; nx, ny = -v[1], v[0]
        d = np.abs((P[:, 0] - c[0]) * nx + (P[:, 1] - c[1]) * ny)
        P = P[d <= max(0.8, 2.0 * float(np.median(d)))]
    c = P.mean(0)
    _, _, vt = np.linalg.svd(P - c, full_matrices=False)
    v = vt[0]; nx, ny = -v[1], v[0]; cc = nx * c[0] + ny * c[1]
    rms = float(np.sqrt((((P[:, 0] * nx + P[:, 1] * ny) - cc) ** 2).mean()))
    return (float(nx), float(ny), float(cc), v, rms, len(P))


def _q24_inter(L1, L2):
    import numpy as np
    A = np.array([L1[:2], L2[:2]], float)
    b = np.array([L1[2], L2[2]], float)
    x, y = np.linalg.solve(A, b)
    return np.array([x, y])


def meas_q24(path):
    """苏大实验润学课堂 1026 第 24 题（BH）：三图并排（图1/图2/图3）。

    三块按列投影空白（>45px＝3.8mm）自动切块；每块取最大连通块＝线网（标签/图题另块，不进量测）。
    图1/图2：连通块底边长横线定 BC、最高点定 A、底边上方两行 3 个游程的中点外推定 P/D；
    图3：在测得 B,C 上按设计比例给种子，沿 AB/AC/MN/AD/AE/DE/BE 七条线法向跟踪＋SVD 拟合，
    交点得 A,B,C,D,E；MN 线上连通块投影极值（按 y 小者为 M、大者为 N）得 M,N。
    全部长度归一为 BC 的比例、角度为度。"""
    import numpy as np
    im = Image.open(path).convert("L")
    arr = np.asarray(im).astype(float)
    m = arr < 190
    cols = m.any(axis=0)
    idx = np.where(cols)[0]
    segs = []; s = idx[0]; prev = idx[0]
    for i in idx[1:]:
        if i - prev > 45:
            segs.append((s, prev)); s = i
        prev = i
    segs.append((s, prev))
    blocks = []
    for a1, b1 in segs[:3]:
        sub = arr[:, a1:b1 + 1]
        pts = _q06_biggest_comp(sub, th=190)
        pts[:, 0] += a1
        blocks.append(pts)
    if len(blocks) != 3:
        return {"scalars": {}, "bools": {}, "res": "blocks=%d" % len(blocks)}

    def dist(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])

    def ang(p, q, r):
        v1 = (p[0] - q[0], p[1] - q[1]); v2 = (r[0] - q[0], r[1] - q[1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        return math.degrees(math.acos(max(-1.0, min(1.0, c))))

    sc = {}; bl = {}; res = []

    # ---------------- 图1 ----------------
    P = blocks[0]
    xmin, xmax = P[:, 0].min(), P[:, 0].max()
    ymax = P[:, 1].max()
    base_rows = [y for y in range(int(ymax) - 8, int(ymax) + 1)
                 if int((P[:, 1] == y).sum()) > 0.45 * (xmax - xmin)]
    yb = sum(base_rows) / len(base_rows)
    Q = P[np.isin(P[:, 1], base_rows)]
    Bx, Cx = float(Q[:, 0].min()), float(Q[:, 0].max())
    BC = Cx - Bx
    ytop = P[:, 1].min()
    Ax = float(P[P[:, 1] <= ytop + 0.6][:, 0].mean()); Ay = float(ytop + 0.7)

    def mid_run(y):
        row = P[P[:, 1] == y]
        xs = np.sort(row[:, 0])
        if len(xs) == 0:
            return None
        runs = []; st = xs[0]; prev = xs[0]
        for z in xs[1:]:
            if z - prev > 2:
                runs.append((st, prev)); st = z
            prev = z
        runs.append((st, prev))
        if len(runs) < 3:
            return None
        runs.sort(key=lambda r: abs((r[0] + r[1]) / 2 - (Bx + Cx) / 2))
        r = runs[0]
        return float((r[0] + r[1]) / 2)

    ra, rb = int(yb) - 4, int(yb) - 8
    c1, c2 = mid_run(ra), mid_run(rb)
    if c1 is None or c2 is None:
        return {"scalars": {}, "bools": {}, "res": "p1 P crossing missing"}
    Px = c1 + (c1 - c2) / (ra - rb) * (yb - ra)
    sc["p1_apex_x"] = round((Ax - Bx) / BC, 4)
    sc["p1_h_bc"] = round((yb - Ay) / BC, 4)
    sc["p1_p_x"] = round((Px - Bx) / BC, 4)
    bl["p1_P_mid"] = bool(abs((Px - Bx) - (Cx - Px)) < 3.0)
    bl["p1_P_on_BC"] = bool(Bx < Px < Cx)
    bl["p1_AB_gt_AC"] = bool(dist((Ax, Ay), (Bx, yb)) > dist((Ax, Ay), (Cx, yb)))

    # ---------------- 图2 ----------------
    P = blocks[1]
    xmin, xmax = P[:, 0].min(), P[:, 0].max()
    ymax = P[:, 1].max()
    base_rows = [y for y in range(int(ymax) - 10, int(ymax) + 1)
                 if int((P[:, 1] == y).sum()) > 0.45 * (xmax - xmin)]
    yb = sum(base_rows) / len(base_rows)
    Q = P[np.isin(P[:, 1], base_rows)]
    Bx, Cx = float(Q[:, 0].min()), float(Q[:, 0].max())
    BC = Cx - Bx
    ytop = P[:, 1].min()
    Ax = float(P[P[:, 1] <= ytop + 0.6][:, 0].mean()); Ay = float(ytop + 0.7)
    ra, rb = int(yb) - 4, int(yb) - 8
    c1, c2 = mid_run(ra), mid_run(rb)
    if c1 is None or c2 is None:
        return {"scalars": {}, "bools": {}, "res": "p2 D crossing missing"}
    Dx = c1 + (c1 - c2) / (ra - rb) * (yb - ra)
    sc["p2_apex_x"] = round((Ax - Bx) / BC, 4)
    sc["p2_h_bc"] = round((yb - Ay) / BC, 4)
    sc["p2_d_x"] = round((Dx - Bx) / BC, 4)
    ab = dist((Ax, Ay), (Bx, yb)); ac = dist((Ax, Ay), (Cx, yb))
    sc["p2_ab_ac"] = round(ab / ac, 4)
    sc["p2_ac_ab"] = round(ac / ab, 4)
    bl["p2_D_mid"] = bool(abs((Dx - Bx) - (Cx - Dx)) < 3.0)
    bl["p2_D_on_BC"] = bool(Bx < Dx < Cx)
    bl["p2_AC_eq_2AB"] = bool(abs(ac / ab - 2.0) < 0.05)
    bl["p2_A_left_of_D"] = bool(Ax < Dx)

    # ---------------- 图3 ----------------
    P = blocks[2]
    base_rows = []
    for y in range(int(P[:, 1].min()), int(P[:, 1].max()) + 1):
        if int((P[:, 1] == y).sum()) > 100:
            base_rows.append(y)
    yb = sum(base_rows) / len(base_rows)
    Q = P[np.isin(P[:, 1], base_rows)]
    Bx, Cx = float(Q[:, 0].min()), float(Q[:, 0].max())
    BC0 = Cx - Bx
    B = np.array([Bx, yb]); C = np.array([Cx, yb])
    A_g = np.array([Bx + 0.5 * BC0, yb - 0.5 * BC0])
    D_g = np.array([Cx + 0.2934 * BC0, yb - 0.2934 * BC0])
    E_g = np.array([Bx + 0.7067 * BC0, yb - 1.2934 * BC0])
    M_g = np.array([Bx + 1.6096 * BC0, yb - 0.6096 * BC0])
    N_g = np.array([Bx + 0.8455 * BC0, yb + 0.1545 * BC0])
    segs_t = {"AB": (A_g, B), "AC": (A_g, C), "MN": (M_g, N_g),
              "AD": (A_g, D_g), "AE": (A_g, E_g), "DE": (D_g, E_g), "BE": (B, E_g)}
    L = {}
    for k, (p0, p1) in segs_t.items():
        L[k] = _q24_fitline(_q24_track(arr, p0, p1))
        res.append(L[k][4])
    L["BC"] = (0.0, 1.0, float(yb), np.array([1.0, 0.0]), 0.0, 0)
    A_ = _q24_inter(L["AB"], L["AC"])
    B_ = _q24_inter(L["AB"], L["BC"])
    C_ = _q24_inter(L["AC"], L["BC"])
    D_ = _q24_inter(L["AD"], L["MN"])
    E1 = _q24_inter(L["AE"], L["DE"])
    E2 = _q24_inter(L["AE"], L["BE"])
    E3 = _q24_inter(L["DE"], L["BE"])
    E_ = (E1 + E2 + E3) / 3.0
    nx, ny, cc, v, _, _ = L["MN"]
    orth = np.abs(P[:, 0] * nx + P[:, 1] * ny - cc)
    t = P[orth <= 2.2] @ v
    Cproj = C_ @ v
    P_a = C_ + v * (t.min() - Cproj); P_b = C_ + v * (t.max() - Cproj)
    M_, N_ = (P_a, P_b) if P_a[1] < P_b[1] else (P_b, P_a)
    BC = dist(B_, C_)
    sc["p3_a_mid"] = round((A_[0] - B_[0]) / BC, 4)
    sc["p3_a_h"] = round((yb - A_[1]) / BC, 4)
    sc["p3_cd_bc"] = round(dist(C_, D_) / BC, 4)
    sc["p3_cm_bc"] = round(dist(C_, M_) / BC, 4)
    sc["p3_cn_bc"] = round(dist(C_, N_) / BC, 4)
    sc["p3_ad_bc"] = round(dist(A_, D_) / BC, 4)
    sc["p3_ae_bc"] = round(dist(A_, E_) / BC, 4)
    sc["p3_e_x"] = round((E_[0] - B_[0]) / BC, 4)
    sc["p3_e_h"] = round((yb - E_[1]) / BC, 4)
    sc["p3_ang_bac"] = round(ang(B_, A_, C_), 2)
    sc["p3_ang_dae"] = round(ang(D_, A_, E_), 2)
    sc["p3_ang_acd"] = round(ang(A_, C_, D_), 2)
    bl["p3_AB_eq_AC"] = bool(abs(dist(A_, B_) - dist(A_, C_)) < 0.01 * BC)
    bl["p3_BAC_90"] = bool(abs(sc["p3_ang_bac"] - 90) < 0.8)
    bl["p3_AD_eq_AE"] = bool(abs(dist(A_, D_) - dist(A_, E_)) < 0.01 * BC)
    bl["p3_DAE_90"] = bool(abs(sc["p3_ang_dae"] - 90) < 0.8)
    bl["p3_MN_perp_AC"] = bool(abs(sc["p3_ang_acd"] - 90) < 0.8)
    dC = abs(nx * C_[0] + ny * C_[1] - cc)
    dot_CM = (D_[0] - C_[0]) * (M_[0] - C_[0]) + (D_[1] - C_[1]) * (M_[1] - C_[1])
    bl["p3_D_on_CM"] = bool(dC < 1.5 and dot_CM > 0 and dist(C_, D_) < dist(C_, M_))
    bl["p3_N_other_side"] = bool((D_[0] - C_[0]) * (N_[0] - C_[0]) + (D_[1] - C_[1]) * (N_[1] - C_[1]) < 0)
    bl["p3_E_above_A"] = bool(E_[1] < A_[1])
    return {"scalars": {k: float(v) for k, v in sc.items()}, "bools": bl,
            "res": round(float(np.mean(res)), 3)}


SPECS = {"q06": meas_q06, "q07": meas_q07, "q08": meas_q08, "q13": meas_q13, "q16": meas_q16, "q20": meas_q20, "q21": meas_q21, "q22": meas_q22, "q24": meas_q24, "qb05": meas_qb05, "qb07": meas_qb07, "qb08": meas_qb08,
         "qb12": meas_qb12, "qb14": meas_qb14, "qb15": meas_qb15, "qb16": meas_qb16,
         "qb22": meas_qb22, "qb23": meas_qb23, "qb24": meas_qb24, "qb25": meas_qb25,
         "qb26": meas_qb26}


if __name__ == "__main__":
    qid = sys.argv[1]
    if qid not in SPECS:
        sys.exit("没有 %s 的测量规格（现有：%s）" % (qid, ", ".join(SPECS)))
    if "--orig" in sys.argv:
        path = os.path.join(BASE, "figs", "orig", qid + ".png")
    elif "--img" in sys.argv:
        path = sys.argv[sys.argv.index("--img") + 1]
    else:
        sys.exit("用法：measure.py qb05 --orig | --img <png>")
    out = SPECS[qid](path)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if "--orig" in sys.argv:
        dst = os.path.join(HERE, qid + ".meas-draft.json")
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print("已写草稿", dst, "（人工核定后另存为 %s.meas.json）" % qid)

