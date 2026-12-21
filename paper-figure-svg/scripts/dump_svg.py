# -*- coding: utf-8 -*-
"""把 svg 里的线段与文字坐标摊平，用于核对 figcheck 报的压线到底是哪一条线。"""
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = open(os.path.join(BASE, "figs", "final", sys.argv[1] + ".svg"), encoding="utf-8").read()
print(re.search(r"<svg[^>]*>", s).group(0)[:200])
for m in re.finditer(r'<line x1="([\d.-]+)" y1="([\d.-]+)" x2="([\d.-]+)" y2="([\d.-]+)"', s):
    print("line", " ".join(m.groups()))
for m in re.finditer(r'<path d="([^"]*)"', s):
    print("path", m.group(1)[:80])
for m in re.finditer(r'<text x="([\d.-]+)" y="([\d.-]+)"[^>]*>([^<]*)', s):
    print("text", m.group(3), m.group(1), m.group(2))
