# -*- coding: utf-8 -*-
"""从 PDF 按 300dpi 裁出原卷配图（含原卷的 A．B．C．D．标号），落到 figs/orig/qNN.png。

裁切框用 `tools/probe_pdf.py` 读到的图片与文字真实坐标（pt）算，不靠目测：
取本题所有配图与选项标号的并集，再向外留 0.5mm。

用法：python tools/make_orig.py [q01 q02 ...]
"""
import os
import sys
import pymupdf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF = os.path.join(BASE, "src", "paper.pdf")
ORIG = os.path.join(BASE, "figs", "orig")
PT_MM = 25.4 / 72.0
DPI = 300
PAD_MM = 0.3

# qid -> (页号, 裁切框 pt)   框由 probe_pdf.py 的量测值算出，注释写明来源
CROPS = {
    # 第 5 题：第 1 页 xref35，三位同学折纸示意图三联，(70.3,439.0)~(476.3,531.8)
    "q05": (0, (70.3, 439.0, 476.3, 531.8)),
    # 第 6 题：第 1 页 xref36，∠AOB 内一点 P，(70.3,629.9)~(166.8,715.3)
    "q06": (0, (70.3, 629.9, 166.8, 715.3)),
    # 第 7 题：第 2 页 xref39，等边△ABC 垂线链，(70.3,95.6)~(171.6,204.3)
    "q07": (1, (70.3, 95.6, 171.6, 204.3)),
    # 第 8 题：第 2 页 xref40，等腰直角△ABC 斜边两点，(70.3,398.0)~(233.0,494.7)
    "q08": (1, (70.3, 398.0, 233.0, 494.7)),
    # 第 12 题：第 2 页 xref41，∠BAD＝∠CAD，(70.3,668.0)~(224.1,755.1)
    "q12": (1, (70.3, 668.0, 224.1, 755.1)),
    # 第 13 题：第 3 页 xref44，Rt△ABC 斜边中点，(70.3,98.6)~(199.7,170.1)
    "q13": (2, (70.3, 98.6, 199.7, 170.1)),
    # 第 14 题：第 3 页 xref45，AB 垂直平分线交 M、N，(70.3,226.6)~(216.0,323.0)
    "q14": (2, (70.3, 226.6, 216.0, 323.0)),
    # 第 17 题：第 3 页 xref46，AD 平分∠BAC，(70.3,424.9)~(179.8,499.0)
    "q17": (2, (70.3, 424.9, 179.8, 499.0)),
    # 第 18 题：第 3 页 xref47，等边△ABC 与 DB⊥BC，(70.3,551.5)~(166.3,668.9)
    "q18": (2, (70.3, 551.5, 166.3, 668.9)),
    # 第 21 题：第 4 页 xref50，ED⊥AB、FC⊥AB，(70.3,227.5)~(173.3,322.1)
    "q21": (3, (70.3, 227.5, 173.3, 322.1)),
    # 第 22 题：第 4 页 xref51，两高 BE、CD 交于 O，(70.3,378.7)~(179.1,467.2)
    "q22": (3, (70.3, 378.7, 179.1, 467.2)),
    # 第 24 题：第 4 页 xref52，锐角△ABC 两高与 F、G，(70.3,636.7)~(168.9,739.6)
    "q24": (3, (70.3, 636.7, 168.9, 739.6)),
    # 第 25 题：第 5 页 xref55，尺规作图三联，(70.3,76.7)~(416.3,176.5)
    "q25": (4, (70.3, 76.7, 416.3, 176.5)),
    # 第 26 题：第 5 页 xref56，勾股拼图四联，(70.3,302.9)~(315.8,449.5)
    "q26": (4, (70.3, 302.9, 315.8, 449.5)),
}


def main(qs):
    os.makedirs(ORIG, exist_ok=True)
    doc = pymupdf.open(PDF)
    for q in qs:
        pg, r = CROPS[q]
        pad = PAD_MM / PT_MM
        rect = pymupdf.Rect(r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad)
        pix = doc[pg].get_pixmap(clip=rect, dpi=DPI, colorspace=pymupdf.csRGB)
        p = os.path.join(ORIG, q + ".png")
        pix.save(p)
        print(q, f"{pix.width}x{pix.height}px",
              f"{pix.width * 25.4 / DPI:.2f}x{pix.height * 25.4 / DPI:.2f}mm")


if __name__ == "__main__":
    main(sys.argv[1:] or sorted(CROPS))


