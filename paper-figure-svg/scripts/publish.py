# -*- coding: utf-8 -*-
"""publish —— 把重绘图按交付规格落到桌面。

   桌面\\题目配图-<卷名>\\SVG\\第5题配图.svg
   桌面\\题目配图-<卷名>\\PNG\\第5题配图.png
   一题多图：第5题配图（1）.svg／.png、第5题配图（2）.svg／.png

用法（工作区根下）：
    python tools\\publish.py --paper "2026-2027 学年江苏省南京市八年级（上）期中数学练习"
    python tools\\publish.py --paper "…" --dry          # 只打印清单，不落盘
    python tools\\publish.py --paper "…" --from figs\\final
    python tools\\publish.py --paper "…" --out "D:\\交作业"

规矩（v1.6 起，2026-12-12 徐老师改）：
  * **两种格式都要交**：`SVG\\` 与 `PNG\\` 两个子文件夹，同名成对；
  * **PNG 由落盘的 SVG 直接转**（`scripts\\svg2png.py`），像素＝width_mm÷25.4×300，尺寸与 SVG 一致；
  * 根目录不放零散图；`_` 开头的临时件、sizes_mm.json 不进桌面；
  * 默认一题一张；同一题出现 q05-1.svg／q05_1.svg 这类带序号的，按「一题多图」处理，
    **每张都带（1）（2）**；
  * 一题既有无号件又有带号件 → 按一题多图发布，无号件忽略（打一行提示）；
  * 目标已存在时不删旧内容：覆盖同名、其余保留，末尾报「SVG 新增／覆盖，PNG 新增／覆盖」。
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DESK = os.path.join(os.path.expanduser("~"), "Desktop")
FIG = re.compile(r"^q(\d{1,2})(?:[-_](\d))?\.svg$", re.I)
BAD = re.compile(r'[\\/:*?"<>|\r\n\t]')

sys.path.insert(0, HERE)
from svg2png import render as svg_to_png   # noqa: E402


def parse():
    a = {"paper": "", "from": os.path.join(ROOT, "figs", "final"),
         "out": "", "dry": False}
    it = sys.argv[1:]
    i = 0
    while i < len(it):
        k = it[i]
        if k in ("--paper", "--from", "--out") and i + 1 < len(it):
            a[k[2:]] = it[i + 1]
            i += 2
            continue
        if k == "--dry":
            a["dry"] = True
        i += 1
    return a


def plan(d):
    """返回 [(目标名, 源文件)]，按题号排；顺带报冲突。"""
    single, multi, bad = {}, {}, []
    for fn in sorted(os.listdir(d)):
        m = FIG.match(fn)
        if not m or fn.startswith("_"):
            continue
        q, k = int(m.group(1)), m.group(2)
        if k is None:
            single[q] = fn
        else:
            multi.setdefault(q, {})[int(k)] = fn
    rows = []
    for q in sorted(set(single) | set(multi)):
        if q in multi:
            if q in single:
                bad.append("第 %d 题有无号件 %s，也有带号件 %s；按一题多图发布，无号件忽略"
                           % (q, single[q], "、".join(sorted(multi[q].values()))))
            for k in sorted(multi[q]):
                rows.append(("第%d题配图（%d）.svg" % (q, k), multi[q][k]))
        else:
            rows.append(("第%d题配图.svg" % q, single[q]))
    return rows, bad


def main():
    a = parse()
    if not a["paper"].strip():
        print(__doc__)
        return 1
    d = os.path.abspath(a["from"])
    if not os.path.isdir(d):
        print("!! 没有这个目录：%s" % d)
        return 1
    name = BAD.sub("", a["paper"]).strip() or "未命名试卷"
    dst = os.path.abspath(a["out"]) if a["out"] else os.path.join(DESK, "题目配图-" + name)
    dst_svg, dst_png = os.path.join(dst, "SVG"), os.path.join(dst, "PNG")

    rows, bad = plan(d)
    for b in bad:
        print("!! " + b)
    if not rows:
        print("!! %s 里没有 qNN.svg，先跑 tools\\run.py 出图" % d)
        return 1

    existed = os.path.isdir(dst)
    old = set(os.listdir(dst_svg)) if os.path.isdir(dst_svg) else set()
    n_q = len({r[0].split("题")[0] for r in rows})
    print("卷名：%s" % name)
    print("目标：%s （SVG\\ 与 PNG\\ 两个子文件夹）%s" % (dst, "（已存在，只更新同名）" if existed else ""))
    for t, s in rows:
        print("  %-22s ← %s   + 同名 .png%s" % (t, s, "" if t not in old else "   （覆盖）"))
    print("共 %d 题、%d 对图（每对 1 个 SVG + 1 个 PNG）。" % (n_q, len(rows)))
    if a["dry"]:
        print("--dry：只打印，未落盘。")
        return 0

    os.makedirs(dst_svg, exist_ok=True)
    os.makedirs(dst_png, exist_ok=True)
    added = replaced = 0
    png_ok = png_new = 0
    for t, s in rows:
        if t in old:
            replaced += 1
        else:
            added += 1
        to = os.path.join(dst_svg, t)
        shutil.copy2(os.path.join(d, s), to)

        png = os.path.join(dst_png, t[:-4] + ".png")
        if os.path.exists(png):
            png_ok += 1
        else:
            png_new += 1
        (bw, bh), (mmw, mmh) = svg_to_png(to, png)
        print("  %-22s PNG %d×%d px ＝ %.2f×%.2f mm" % (t, bw, bh, mmw, mmh))

    print("已落盘：SVG 新增 %d／覆盖 %d → %s" % (added, replaced, dst_svg))
    print("        PNG 新增 %d／覆盖 %d → %s" % (png_new, png_ok, dst_png))
    return 0


if __name__ == "__main__":
    sys.exit(main())
