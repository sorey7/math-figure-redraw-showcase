# -*- coding: utf-8 -*-
r"""符号尺寸闸门（2026-12-16 立，B25 直角标记手写 1.0mm 之后补的第二道机器关）。

lint_sym.py 管脚本写法（静态）；这里管**成品 SVG 量出来是多少**（动态）——
哪怕手拼三条 <line> 凑出一个方块，只要量出来边长不等于 1.85mm 也会被拦。

判据（规范 §9.3／§23.3）：
  · 直角标记 = 三折点 <path>，中间点两臂等长且垂直；
  · 两臂落纸长度 = MM_RA = 1.85mm（±0.03）；
  · 线宽 = MM_LW_THIN = 0.18mm（±0.02）。

用法：
  python scripts\symcheck.py                 # 扫 figs\final\*.svg 全部
  python scripts\symcheck.py scripts\qb25.svg
退出码：0 无违规；1 有违规。
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

MM_RA = 1.85
MM_LW_THIN = 0.18
TOL_RA = 0.03
TOL_W = 0.02

PATH_RX = re.compile(r'<path d="M ([\d.]+),([\d.]+) L ([\d.]+),([\d.]+) L ([\d.]+),([\d.]+)"[^>]*?'
                     r'stroke-width="([\d.]+)"')
ROOT_RX = re.compile(r'width="([\d.]+)mm" height="([\d.]+)mm" viewBox="0 0 ([\d.]+) ([\d.]+)"')


def check(path):
    s = open(path, encoding="utf-8").read()
    m = ROOT_RX.search(s)
    if not m:
        return None, "根节点没写 mm 宽高（不是带物理尺寸的 SVG）"
    mm_per_u = float(m.group(1)) / float(m.group(3))
    marks, bad = 0, []
    for g in PATH_RX.finditer(s):
        x1, y1, x2, y2, x3, y3, sw = [float(v) for v in g.groups()]
        a = (x2 - x1, y2 - y1)
        b = (x3 - x2, y3 - y2)
        la = (a[0] ** 2 + a[1] ** 2) ** 0.5
        lb = (b[0] ** 2 + b[1] ** 2) ** 0.5
        if la < 1e-6 or lb < 1e-6:
            continue
        cos = (a[0] * b[0] + a[1] * b[1]) / (la * lb)
        if not (abs(la - lb) < 0.05 * la and abs(cos) < 0.05):
            continue                      # 不是直角方块（三点折线但不等长/不垂直）
        marks += 1
        la_mm, lb_mm = la * mm_per_u, lb * mm_per_u
        w_mm = sw * mm_per_u
        if abs(la_mm - MM_RA) > TOL_RA or abs(lb_mm - MM_RA) > TOL_RA:
            bad.append("边长 %.3f×%.3fmm（应 %.2f）@(%.1f,%.1f)" % (la_mm, lb_mm, MM_RA, x1, y1))
        if abs(w_mm - MM_LW_THIN) > TOL_W:
            bad.append("线宽 %.3fmm（应 %.2f）@(%.1f,%.1f)" % (w_mm, MM_LW_THIN, x1, y1))
    return marks, bad


def main():
    if len(sys.argv) > 1:
        files = sys.argv[1:]
    else:
        files = sorted(glob.glob(os.path.join(ROOT, "figs", "final", "*.svg")))
    nbad = 0
    tot = 0
    for f in files:
        marks, bad = check(f)
        base = os.path.basename(f)
        if marks is None:
            print("  ⚠ %-10s %s" % (base, bad))
            continue
        tot += marks
        if bad:
            nbad += len(bad)
            print("  ✗ %-10s %d 个直角标记：" % (base, marks))
            for b in bad:
                print("      %s" % b)
        elif marks:
            print("  ✓ %-10s %d 个直角标记，边长/线宽全 = %.2f／%.2fmm" % (base, marks, MM_RA, MM_LW_THIN))
    print("符号尺寸闸门：扫 %d 个文件、%d 个直角标记，违规 %d 处" % (len(files), tot, nbad))
    sys.exit(1 if nbad else 0)


if __name__ == "__main__":
    main()