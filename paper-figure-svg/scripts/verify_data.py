# -*- coding: utf-8 -*-
"""verify_data.py —— 数据类配图的读数自洽校验（规范 §6.8，v2.9 新增）

用途：折线图／条形图／扇形图这类「图上读数决定图形」的图，出图前必须把
读数表与题干给的统计量逐项核对。任一项不符 → 读数错了，禁止出图。

用法：
    python verify_data.py 读数表.json
    python verify_data.py 读数表.json -v      # 附带每种对调组合的试算

读数表 schema：
{
  "title": "第20题 折线统计图",
  "total": 50,                                  # 可选：每组的合计人数
  "series": [
    {"name": "八年级",
     "points": [[6, 7], [7, 15], [8, 10], [9, 7], [10, 11]],
     "expect": {"sum": 50, "mean": 8, "var": 1.88, "mode": 7, "median": 8}}
  ]
}

points 是 [分数/类目值, 人数/频数]。expect 里每一项都可省，
省了就不校验那一项。mode 指「人数最多的那一档的分数值」。

退出码：0 全部通过；1 有不符项（禁止出图）。
"""
import json
import sys


def series_stats(points):
    nf = sum(f for _, f in points)
    n = int(round(nf))
    if n == 0:
        return {}
    mean = sum(x * f for x, f in points) / nf
    var = sum(f * (x - mean) ** 2 for x, f in points) / n
    top = max(f for _, f in points)
    modes = sorted(x for x, f in points if f == top)
    # 中位数：按人数展开后取中间位（偶数为中间两个的均值）
    flat = []
    for x, f in points:
        cnt = int(round(f))
        if abs(f - cnt) > 1e-9:
            return {"sum": n, "mean": mean, "var": var,
                    "mode": modes[0] if len(modes) == 1 else modes, "median": None}
        flat.extend([x] * cnt)
    flat.sort()
    if n % 2 == 1:
        med = flat[n // 2]
    else:
        med = (flat[n // 2 - 1] + flat[n // 2]) / 2
    return {"sum": n, "mean": mean, "var": var,
            "mode": modes[0] if len(modes) == 1 else modes, "median": med}


TOL = {"sum": 0, "mean": 0.005, "var": 0.005, "mode": 1e-9, "median": 1e-9}
LABEL = {"sum": "合计人数", "mean": "平均数", "var": "方差",
         "mode": "众数", "median": "中位数"}


def fmt(v):
    if isinstance(v, list):
        return "多个（%s）" % "、".join(str(x) for x in v)
    if isinstance(v, float) and abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return ("%.3f" % v).rstrip("0").rstrip(".")


def check(spec, verbose=False, quiet=False):
    bad = []
    out = (lambda s: None) if quiet else print
    out("=" * 56)
    out(spec.get("title", "数据校验"))
    out("=" * 56)
    total = spec.get("total")
    for s in spec["series"]:
        pts = [(float(a), float(b)) for a, b in s["points"]]
        got = series_stats(pts)
        exp = s.get("expect", {})
        out("\n[%s] 读数 %s" % (s["name"], "／".join("%g→%g" % p for p in pts)))
        out("  实算：合计 %s　平均 %s　方差 %s　众数 %s　中位数 %s"
            % (fmt(got["sum"]), fmt(got["mean"]), fmt(got["var"]),
               fmt(got["mode"]), fmt(got["median"])))
        for key in ("sum", "mean", "var", "mode", "median"):
            if key not in exp:
                continue
            want = exp[key]
            have = got[key]
            ok = (abs(have - want) <= TOL[key]) if not isinstance(have, list) \
                else (want in have)
            tag = "✓" if ok else "✗"
            out("  %s %-6s 题给 %-8s 实算 %s" % (tag, LABEL[key], fmt(want), fmt(have)))
            if not ok:
                bad.append((s["name"], key, want, have))
        if total is not None and got["sum"] != total and "sum" not in exp:
            out("  ✗ 合计  题给 %-8s 实算 %s" % (fmt(total), fmt(got["sum"])))
            bad.append((s["name"], "sum", total, got["sum"]))
    out("\n" + "-" * 56)
    if bad:
        out("结论：不合格（%d 项不符）——读数有误，禁止出图。" % len(bad))
        for name, key, want, have in bad:
            out("  · %s 的%s：题给 %s，实算 %s" % (name, LABEL[key], fmt(want), fmt(have)))
        out("  处置：回到原卷放大重读该组数据，或按题给统计量反解唯一可行读数。")
        return 1
    out("结论：合格（所有题给统计量均与读数吻合）。")
    return 0


def trial_swap(spec):
    """反解试算：先试整组对调，再试逐点对调，报出哪一处改动能全部吻合。"""
    import copy
    import io
    import contextlib
    series = spec["series"]

    def ok_after(mut):
        t = copy.deepcopy(spec)
        mut(t["series"])
        with contextlib.redirect_stdout(io.StringIO()):
            return check(t) == 0

    hits = []
    for i in range(len(series)):
        for j in range(i + 1, len(series)):
            a, b = series[i], series[j]
            name = "%s ↔ %s" % (a["name"], b["name"])
            if len(a["points"]) == len(b["points"]):
                def whole(ss, i=i, j=j):
                    ss[i]["points"], ss[j]["points"] = \
                        [p[:] for p in ss[j]["points"]], [p[:] for p in ss[i]["points"]]
                if ok_after(whole):
                    hits.append((name, "整组读数对调", True))
            for k in range(min(len(a["points"]), len(b["points"]))):
                (x1, y1), (x2, y2) = a["points"][k], b["points"][k]
                if x1 != x2 or y1 == y2:
                    continue

                def one(ss, i=i, j=j, k=k):
                    ss[i]["points"][k][1], ss[j]["points"][k][1] = \
                        ss[j]["points"][k][1], ss[i]["points"][k][1]
                hit = ok_after(one)
                hits.append((name, "在 %g 分处把两组数值对调" % x1, hit))
    return [(n, w) for n, w, f in hits if f]


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    verbose = "-v" in argv
    with open(path, "r", encoding="utf-8-sig") as f:
        spec = json.load(f)
    code = check(spec, verbose)
    if verbose and code != 0:
        print("\n【反解试算：改动哪一处读数能让全部统计量吻合】")
        hits = trial_swap(spec)
        if not hits:
            print("  · 无单点或整组交换能自洽——需回原卷重读整组读数。")
        for name, what in hits:
            print("  · %s：%s → 全部吻合 ★ 这一处就是错处" % (name, what))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
