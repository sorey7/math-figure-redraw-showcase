# -*- coding: utf-8 -*-
"""run —— 一题一条命令：出 mm 版 svg → 两道关。

用法（工作区根下）：
    python tools\\run.py 5                 # 第 5 题（一题多图把 q05* 全查一遍）
    python tools\\run.py 5 --only q05_2    # 只跑第二张

第 1 步走 `emit_mm.py`：它按墨迹紧裁、四周加 0.5mm、把 mm 写进根节点，并出 300dpi PNG。
**自检必须查这个紧裁后的 svg**——直接查绘图脚本落的那张原始 svg，四周没有白边，
字母一定报越界（这是训练期踩过的坑：查错了对象，白改一轮）。

两道关都过才算「可发布」，接着 `python tools\\publish.py --paper "<卷名>"` 落桌面。
"""
import glob
import os
import re
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
PY = sys.executable
sys.path.insert(0, TOOLS)

import spec_path  # noqa: E402


def sh(args):
    r = subprocess.run([PY] + args, cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                       errors="replace")
    print(r.stdout.rstrip())
    return r.returncode


def ids_for(q):
    """本题要出的图号：一题一图是 q05；一题多图只出 q05_1、q05_2…

    一题多图时**不要**再定义无号的 `q05()`——那会多出一张整图，发布时还得忽略。
    """
    mod = os.path.join(TOOLS, "q%02d.py" % q)
    if not os.path.exists(mod):
        return []
    src = open(mod, encoding="utf-8").read()
    ks = sorted(set(int(x) for x in re.findall(r"^def q%02d_(\d)\s*\(" % q, src, re.M)))
    if ks:
        return ["q%02d_%d" % (q, k) for k in ks]
    if re.search(r"^def q%02d\s*\(" % q, src, re.M):
        return ["q%02d" % q]
    return []


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
    if not a:
        print(__doc__)
        return 1
    q = int(a[0])
    ids = ids_for(q)
    if not ids:
        print("!! 没有 tools\\q%02d.py，先 python tools\\newq.py %d 生成骨架" % (q, q))
        return 1
    if only:
        ids = [i for i in ids if i == only.replace("-", "_")]
    if not ids:
        print("!! 题 %d 里没有这个图号：%s" % (q, only))
        return 1

    print("== 1/3 出图（紧裁＋mm 头） %s" % " ".join(ids))
    if sh([os.path.join(TOOLS, "emit_mm.py")] + ids) != 0:
        return 1
    svgs = [os.path.join(ROOT, "figs", "final", i + ".svg") for i in ids]
    miss = [s for s in svgs if not os.path.exists(s)]
    if miss:
        print("!! 没有出 %s" % "、".join(os.path.basename(m) for m in miss))
        return 1

    bad = 0
    for svg in svgs:
        print("== 2/3 文字越界（§13.7） %s" % os.path.basename(svg))
        bad |= sh([spec_path.tool("check_text_bounds.py"), svg])
        print("== 3/3 字母间隙与打点（§10.3／§9.1） %s" % os.path.basename(svg))
        bad |= sh([os.path.join(TOOLS, "figcheck.py"), svg])

    print("\n================ 发布前清单 ================")
    print(" 1) 图上只有图形：没有题干、选项、解析、答案、①② 标号")
    print(" 2) 没有多打点（§9.1：几何顶点绝不打点）")
    print(" 3) 比例照原卷（墨迹宽与原卷差 <0.1mm）")
    print("结论：%s" % ("可发布 → python tools\\publish.py --paper \"<卷名>\"" if not bad
                        else "先修，不许发布"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
