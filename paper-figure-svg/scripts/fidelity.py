# -*- coding: utf-8 -*-
"""保真闸门（2026-12-15 新建，同日扩 qb07）：重绘成品重测，与钉好的基准逐项 diff。

用法：python scripts\\fidelity.py qb05|qb07 [--img <png>]   # 默认 figs\\final\\qb05.png
退出码：0 全过；1 有 ✗。有 ✗ 时禁止出卡外发。

两种基准结构：
- 面板型（qb05）：json 顶层是 "panels" 数组（痕迹选择题四选项）；
- 平铺型（qb07）：json 顶层是 crossing_gaps/origin_on_axis/T1~T4_apex/arrow_*。
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import measure

# 容差（按「误差预算」给：比例类 0.02·BC、痕迹类 0.03~0.06·h）
TOL = {
    "apex_x": 0.02, "h_over_bc": 0.02, "P_x": 0.02,
    "perp_top_over_h": 0.03, "perp_bot_over_h": 0.03,
    "stub_bot_over_h": 0.06, "stub_dx_over_bc": 0.03,
    "ext_bot_over_h": 0.06, "ext_dx_over_bc": 0.03,
}
# kind → (实测键, 基准键)
TRACE_KEY = {
    "perp": (("top_over_h", "bot_over_h"), ("perp_top_over_h", "perp_bot_over_h")),
    "stub": (("bot_over_h", "dx_over_bc"), ("stub_bot_over_h", "stub_dx_over_bc")),
    "extend": (("bot_over_h", "dx_over_bc"), ("ext_bot_over_h", "ext_dx_over_bc")),
}

# 平铺型容差：交叉间距 ±0.04s、原点 ±0.03s、顶点坐标 ±0.05s
TOL_FLAT = {
    "crossing_gaps": 0.04, "origin_on_axis": 0.03,
    "apex_x": 0.05, "apex_h": 0.05,
}
ARROWS = ("arrow_x_lo", "arrow_x_hi", "arrow_y_lo", "arrow_y_hi")


def main():
    qid = sys.argv[1]
    img = (sys.argv[sys.argv.index("--img") + 1] if "--img" in sys.argv
           else os.path.join(BASE, "figs", "final", qid + ".png"))
    with open(os.path.join(HERE, qid + ".meas.json"), encoding="utf-8") as f:
        want = json.load(f)
    got_all = measure.SPECS[qid](img)
    bad = 0
    print("保真闸门 %s ← %s" % (qid, img))
    if "panels" in want:
        got = got_all["panels"]
        for g, w in zip(got, want["panels"]):
            print(" 面板 %s:" % w["name"])
            if w.get("skip"):
                print("   ⏭ 跳过（%s）" % w.get("skip_note", "原卷低置信"))
                continue
            for key in ("apex_x", "h_over_bc", "P_x"):
                gv = g.get(key)
                ok = gv is not None and abs(gv - w[key]) <= TOL[key]
                bad += 0 if ok else 1
                print("   %-10s 测 %s / 钉 %s (差 %s, 容 %.2f) %s" % (
                    key,
                    "%.3f" % gv if gv is not None else "None",
                    "%.3f" % w[key],
                    "%.3f" % abs(gv - w[key]) if gv is not None else "N/A",
                    TOL[key], "✓" if ok else "✗"))
            kind = w.get("kind")
            tr = g.get("trace") or {}
            if kind == "none":
                ok = tr.get("trace") == "none"
                bad += 0 if ok else 1
                print("   无痕迹       实测 %s  %s" % (tr.get("trace"), "✓" if ok else "✗"))
                continue
            got_keys, want_keys = TRACE_KEY[kind]
            if tr.get("trace") != kind:
                print("   痕迹类型     钉 %s / 实测 %s  ✗" % (kind, tr.get("trace")))
                bad += 1
            for gk, wk in zip(got_keys, want_keys):
                gv, wv, tol = tr.get(gk), w[wk], TOL[wk]
                ok = gv is not None and abs(gv - wv) <= tol
                bad += 0 if ok else 1
                print("   %-10s 测 %s / 钉 %s (差 %s, 容 %.2f) %s" % (
                    wk, "%.3f" % gv if gv is not None else "None", "%.3f" % wv,
                    "%.3f" % abs(gv - wv) if gv is not None else "N/A", tol,
                    "✓" if ok else "✗"))
    elif "scalars" in want:
        got = got_all
        for key, wv in want["scalars"].items():
            gv = got["scalars"].get(key)
            tol = want.get("tol", {}).get(key, 0.02)
            ok = gv is not None and abs(gv - wv) <= tol
            bad += 0 if ok else 1
            print("   %-12s 测 %s / 钉 %s (差 %s, 容 %.3f) %s" % (
                key,
                "%.3f" % gv if gv is not None else "None",
                "%.3f" % wv,
                "%.3f" % abs(gv - wv) if gv is not None else "N/A",
                tol, "✓" if ok else "✗"))
        for key, wv in want.get("bools", {}).items():
            gv = got["bools"].get(key)
            ok = gv is not None and bool(gv) == bool(wv)
            bad += 0 if ok else 1
            print("   %-12s 测 %s / 钉 %s  %s" % (key, gv, wv, "✓" if ok else "✗"))
        if got.get("res"):
            print("   拟合残差     %s px（仅供核对噪声）" % got["res"])
    else:
        got = got_all
        gv = got.get("crossing_gaps") or []
        wv = want.get("crossing_gaps") or []
        for i in range(max(len(gv), len(wv))):
            a = gv[i] if i < len(gv) else None
            b = wv[i] if i < len(wv) else None
            ok = a is not None and b is not None and abs(a - b) <= TOL_FLAT["crossing_gaps"]
            bad += 0 if ok else 1
            print("   gap[%d]      测 %s / 钉 %s (差 %s, 容 %.2f) %s" % (
                i,
                "%.3f" % a if a is not None else "None",
                "%.3f" % b if b is not None else "None",
                "%.3f" % abs(a - b) if a is not None and b is not None else "N/A",
                TOL_FLAT["crossing_gaps"], "✓" if ok else "✗"))
        gv, wv = got.get("origin_on_axis"), want.get("origin_on_axis")
        ok = gv is not None and abs(gv - wv) <= TOL_FLAT["origin_on_axis"]
        bad += 0 if ok else 1
        print("   origin       测 %s / 钉 %s (差 %s, 容 %.2f) %s" % (
            "%.3f" % gv if gv is not None else "None", "%.3f" % wv,
            "%.3f" % abs(gv - wv) if gv is not None else "N/A",
            TOL_FLAT["origin_on_axis"], "✓" if ok else "✗"))
        for t in ("T1", "T2", "T3", "T4"):
            gk = t + "_apex"
            gv, wv = got.get(gk), want.get(gk)
            if gv is None or wv is None:
                bad += 1
                print("   %s 顶点    缺测/缺钉 ✗" % t)
                continue
            for j, (key, tk) in enumerate((("x", "apex_x"), ("h", "apex_h"))):
                a, b = gv[j], wv[j]
                ok = abs(a - b) <= TOL_FLAT[tk]
                bad += 0 if ok else 1
                print("   %s_%s       测 %s / 钉 %s (差 %s, 容 %.2f) %s" % (
                    t, key, "%.3f" % a, "%.3f" % b, "%.3f" % abs(a - b),
                    TOL_FLAT[tk], "✓" if ok else "✗"))
        for k in ARROWS:
            gv, wv = got.get(k), want.get(k)
            ok = gv is not None and bool(gv) == bool(wv)
            bad += 0 if ok else 1
            print("   %-12s 测 %s / 钉 %s  %s" % (k, gv, wv, "✓" if ok else "✗"))
    print("合计 ✗ %d 项" % bad)
    print("保真闸门：%s" % ("通过" if bad == 0 else "不通过"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
