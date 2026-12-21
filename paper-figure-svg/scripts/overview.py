# -*- coding: utf-8 -*-
"""粗览：每页列出题号出现位置与图片 bbox（pt），用于给 make_orig 定位裁切框。"""
import os
import re
import sys
import pymupdf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF = os.path.join(BASE, "src", "paper.pdf")
PT_MM = 25.4 / 72.0
QN = re.compile(r"^\s*(\d{1,2})．")
STOP = re.compile(r"(参考答案|答案与解析|试题解析)")

p0 = int(sys.argv[1]) if len(sys.argv) > 1 else 1
p1 = int(sys.argv[2]) if len(sys.argv) > 2 else 6
doc = pymupdf.open(PDF)
for pg in range(p0 - 1, min(p1, doc.page_count)):
    page = doc[pg]
    print(f"===== page {pg + 1} =====")
    for inf in page.get_image_info(xrefs=True):
        b = inf["bbox"]
        print(f'  IMG xref={inf.get("xref")} ({b[0]:.1f},{b[1]:.1f},{b[2]:.1f},{b[3]:.1f})'
              f' {inf["width"]}x{inf["height"]}px'
              f' {(b[2]-b[0])*PT_MM:.2f}x{(b[3]-b[1])*PT_MM:.2f}mm')
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            t = "".join(s["text"] for s in l["spans"]).strip()
            if not t:
                continue
            m = QN.match(t)
            if m or STOP.search(t):
                x0, y0, x1, y1 = l["bbox"]
                print(f'  Q/{t[:22]!r} at ({x0:.1f},{y0:.1f})-({x1:.1f},{y1:.1f})')
