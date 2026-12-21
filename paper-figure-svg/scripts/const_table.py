# -*- coding: utf-8 -*-
"""从 figlib.py 的常量区生成《速查-毫米常量与阈值》的常量表。

为什么有这个脚本：规范 §23.3 与速查表互相声称自己是「唯一源」，实际执行时
被调用的是 `figlib.py` 里的常量。手抄表格必然漂移——2026-12-14 审计发现
§23.3 只覆盖了 9 项，另 16 项（尺寸箭头、连线箭头、等长划、空心圈、角弧、
缝宽、标注间隙、数轴四量）根本没有常量，全靠脚本手写数字。

用法（任意目录）：
    python "<技能目录>\\scripts\\const_table.py"            # 打印 markdown 表
    python "<技能目录>\\scripts\\const_table.py" --write     # 直接回写速查表 §1

回写只替换速查表里「<!-- BEGIN CONST -->」与「<!-- END CONST -->」之间的内容，
其余段落一个字不动。
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# 常量按用途分组，只为排版好看；新常量落在哪组不影响正确性
GROUPS = [
    ("线宽与线型", ["MM_LW", "MM_LW_THIN", "MM_GRID", "MM_SHADE_LW", "MM_SHADE_GAP"]),
    ("箭头（三档，不许混用）", ["MM_ARROW_L", "MM_ARROW_W",
                                "MM_AW_DIM_L", "MM_AW_DIM_W",
                                "MM_AW_FLOW_L", "MM_AW_FLOW_W"]),
    ("坐标系", ["MM_TICK", "MM_DOT", "MM_HOLE"]),
    ("几何标记", ["MM_RA", "MM_EQ", "MM_EQ_OFF", "MM_ARC", "MM_ARC_MIN", "MM_ARC_MAX"]),
    ("数轴（§5 自成一套，不进 §23.3）", ["MM_NL_TICK", "MM_NL_LINE", "MM_NL_DOT", "MM_NL_HOLE"]),
    ("文字", ["MM_FS", "MM_FS_TICK", "MM_FS_SM", "MM_FS_DATA"]),
    ("尺寸标注", ["MM_DIM_PEG", "MM_DIM_TXT"]),
    ("间隙与留白", ["MM_GAP_CURVE", "MM_GAP_SEG", "MM_GAP_AXIS", "MM_GAP_TXT",
                    "MM_JOINT_GAP"]),
]

EXTRA = [("PAD_MM", "输出画布四周留白（pad_svg 加）"),
         ("ARROW_NK", "燕尾凹口深 = 该比例 × 箭头长")]


def scan():
    p = os.path.join(HERE, "figlib.py")
    src = io.open(p, encoding="utf-8").read()
    val, doc = {}, {}
    for m in re.finditer(r"^([A-Z][A-Z0-9_]*)\s*=\s*([\d.]+)\s*(?:#\s*(.*))?$",
                         src, re.M):
        name, v, note = m.group(1), m.group(2), (m.group(3) or "").strip()
        val[name] = float(v)
        doc[name] = note
    return val, doc


def table():
    val, doc = scan()
    out = ["| 常量 | 值（mm） | 说明 |", "|---|---|---|"]
    seen = set()
    for gname, names in GROUPS:
        rows = []
        for n in names:
            if n in val:
                rows.append((n, val[n], doc.get(n, "")))
                seen.add(n)
        if rows:
            out.append(f"| **{gname}** | | |")
            for n, v, d in rows:
                out.append(f"| `{n}` | {v:g} | {d} |")
    for n, d in EXTRA:
        if n in val:
            out.append(f"| `{n}` | {val[n]:g} | {d} |")
            seen.add(n)
    missed = sorted(set(k for k in val if k.startswith("MM_")) - seen)
    if missed:
        out.append("| **未分组（新加的常量忘了归组）** | | |")
        for n in missed:
            out.append(f"| `{n}` | {val[n]:g} | {doc.get(n, '')} |")
    return "\n".join(out)


def write_back(text):
    p = os.path.join(HERE, "..", "references", "速查-毫米常量与阈值.md")
    p = os.path.abspath(p)
    src = io.open(p, encoding="utf-8").read()
    a = "<!-- BEGIN CONST -->"
    b = "<!-- END CONST -->"
    if a not in src or b not in src:
        print("速查表里没有 %s / %s 标记，没法自动回写" % (a, b))
        return 1
    new = re.sub(re.escape(a) + r".*?" + re.escape(b),
                 a + "\n" + text + "\n" + b, src, flags=re.S)
    io.open(p, "w", encoding="utf-8").write(new)
    print("已回写 " + p)
    return 0


if __name__ == "__main__":
    t = table()
    if "--write" in sys.argv:
        sys.exit(write_back(t))
    print(t)
