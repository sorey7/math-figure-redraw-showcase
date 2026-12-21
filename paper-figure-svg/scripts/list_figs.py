# -*- coding: utf-8 -*-
"""从 src/paras.json 抽出「哪几道题带图」，写 out/配图清单.md，供逐题过图时勾进度。

选题规则：段落以「N．（x分）」开头，或该段带图；图归属于它前面最近的题号。
"""
import json
import os
import re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = json.load(open(os.path.join(BASE, "src", "paras.json"), encoding="utf-8"))
QN = re.compile(r"^\s*(\d{1,2})．\s*[（(]?\s*(\d{1,2})\s*分")

rows, cur = [], None
STOP = re.compile(r"(参考答案|答案与解析|试题解析|【解答】)")
for o in P:
    if STOP.search(o["text"]):      # docx 后半是答案与试题解析，配图是重复的，不算题干配图
        break
    m = QN.match(o["text"])
    if m:
        cur = dict(no=int(m.group(1)), score=int(m.group(2)), stem=o["text"][:46],
                   imgs=[])
        rows.append(cur)
    if o["imgs"] and cur is not None:
        for fn, s in zip(o["imgs"], o["size_mm"]):
            cur["imgs"].append((fn, s[0], s[1]))

fig = [r for r in rows if r["imgs"]]
ap = os.path.join(BASE, "out", "卷名.txt")
paper = open(ap, encoding="utf-8").read().strip() if os.path.exists(ap) else "本卷"
lines = [f"# {paper} · 配图清单", "",
         f"全卷 {len(rows)} 道题，其中 **{len(fig)} 道带配图**；图尺寸＝docx 的 wp:extent（落纸毫米）。",
         "", "逐题重画，交付物是 `第N题配图.svg`（一题多图加（1）（2））。", ""]
for r in fig:
    for fn, w, h in r["imgs"]:
        lines.append(f'- 第 {r["no"]} 题（{r["score"]} 分）`{fn}` {w}×{h}mm ｜ {r["stem"]}')
lines.append("")
lines.append("## 逐题进度")
lines.append("")
fin = os.path.join(BASE, "figs", "final")
for r in fig:
    hit = [f for f in os.listdir(fin) if re.match(r"^q%02d([-_]\d)?\.svg$" % r["no"], f)] if os.path.isdir(fin) else []
    lines.append(f'- [{"x" if hit else " "}] 第 {r["no"]} 题' + (f'  `{"、".join(sorted(hit))}`' if hit else ''))
open(os.path.join(BASE, "out", "配图清单.md"), "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))

