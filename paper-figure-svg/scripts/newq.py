# -*- coding: utf-8 -*-
"""newq —— 生成一题的绘图脚本骨架，省掉每次抄文件头。

用法（工程根下）：
    python tools/newq.py 23

生成 tools/q23.py：已填好原卷配图尺寸、题干里与尺寸有关的几个数字的位置提醒，
画的部分留 TODO。跑 `python tools/run.py 23` 走全流程。
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TPL = '''# -*- coding: utf-8 -*-
"""第 {q} 题（{desc}）

原卷配图：{ow:.2f}×{oh:.2f}mm（{opx}）
落纸目标：墨迹宽 ≈ 原卷宽（±0.1mm，§23.6），高度按几何自洽，不强求等号。

画之前先做完 §24 的三件事：
  1) 读题干（src/paras.json 第 {paras} 段），把每个条件翻成几何约束；
  2) 列线段清单，每条写端点与出处（§24.3），清单外的线不画；
  3) 判断题面给了足够约束没有：给了就先解坐标再摆（§24.5）。

出图：python tools/run.py {q}
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from figlib import Fig

K = 7.2          # mm / 单位
W, H = 5.0, 2.0  # 画布单位数（= 题面尺寸，按题意改）
OX, BY = 2.0, 1.0
RW, TOP = 0.55, 0.7   # 左右／上边标签位（按字母数改）

f = Fig(W, H, K, ox=OX, by=BY)


def main():
    # TODO: 画
    # f.line(...)  主体线 0.25mm
    # f.path([...], kind="dash")  折痕／辅助线／不可见 0.18mm
    # f.txt("A", x, y)  字母斜体；绝对不要给几何顶点打点（§9.1）
    p = os.path.join(ROOT_FIGS, "q{q}.svg")
    f.save(p)
    print("saved", os.path.basename(p))


ROOT_FIGS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "figs", "final")

if __name__ == "__main__":
    main()
'''


def main():
    if len(sys.argv) < 2:
        print("用法: python tools/newq.py 23")
        return 1
    q = int(sys.argv[1])
    dst = os.path.join(ROOT, "tools", "q%02d.py" % q)
    if os.path.exists(dst):
        print("已存在，不覆盖：", dst)
        return 1
    ow = oh = 0.0
    opx = ""
    op = os.path.join(ROOT, "figs", "orig", "sizes.json")
    if os.path.exists(op):
        s = json.load(open(op, encoding="utf-8")).get("q%02d" % q)
        if s:
            ow, oh = s["mm_w"], s["mm_h"]
            opx = "%d×%d px" % (s["px_w"], s["px_h"])
    paras = "TODO"
    pp = os.path.join(ROOT, "src", "paras.json")
    if os.path.exists(pp):
        ps = json.load(open(pp, encoding="utf-8"))
        idx = [str(p["i"]) for p in ps if ("%d." % q) in str(p.get("t", ""))[:6]]
        if idx:
            paras = "/".join(idx[:4])
    open(dst, "w", encoding="utf-8").write(
        TPL.format(q=q, desc="TODO 一句话说清图形", ow=ow, oh=oh, opx=opx, paras=paras))
    print("已生成", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
