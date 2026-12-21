# -*- coding: utf-8 -*-
"""提取原卷：media 全导出、段落按文档顺序列出（文本＋图片＋是否含 OMML 公式），
同时读出每张图在卷面上的放置尺寸（wp:extent，EMU÷36000＝mm，规范 §0.2 第四项输入）。

用法：python tools/extract_paper.py
输出：src/media/*.png、src/paras.json、src/extract_log.txt
"""
import os, json, zipfile, re
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCX = os.path.join(BASE, "src", "paper.docx")
MED = os.path.join(BASE, "src", "media")
os.makedirs(MED, exist_ok=True)

z = zipfile.ZipFile(DOCX)
names = [n for n in z.namelist() if "/media/" in n or n.startswith("media/")]
for nm in names:
    fn = os.path.basename(nm)
    open(os.path.join(MED, fn), "wb").write(z.read(nm))
print("media 文件数:", len(names))

doc = Document(DOCX)
rels = doc.part.rels


def imgs_of(p_el):
    """返回 [(media文件名, 宽mm, 高mm)]，按出现顺序。"""
    out = []
    for blip in p_el.iter(qn("a:blip")):
        rid = blip.get(qn("r:embed"))
        if not (rid and rid in rels):
            continue
        fn = os.path.basename(rels[rid].target_ref)
        out.append([fn, None, None])
    # wp:extent 与 blip 同序出现
    exts = []
    for ext in p_el.iter(qn("wp:extent")):
        cx, cy = int(ext.get("cx")), int(ext.get("cy"))
        exts.append([round(cx / 36000.0, 2), round(cy / 36000.0, 2)])
    for i, e in enumerate(exts):
        if i < len(out):
            out[i][1], out[i][2] = e
    return [tuple(o) for o in out]


order, pidx = [], 0
SKIP = re.compile(r"^\s*(第[一二]卷|数学试卷|注意事项|考生须|本试卷|全卷)")


def walk(el):
    global pidx
    tag = el.tag
    if tag == qn("w:p"):
        p = Paragraph(el, doc)
        txt = p.text.strip()
        im = imgs_of(el)
        has_math = len(list(el.iter(qn("m:oMath")))) > 0
        if txt or im or has_math:
            order.append({"i": pidx, "text": txt, "imgs": [x[0] for x in im],
                          "size_mm": [[x[1], x[2]] for x in im], "math": has_math})
        pidx += 1
    elif tag == qn("w:tbl"):
        for child in el.iterchildren():
            walk(child)


for child in doc.element.body.iterchildren():
    walk(child)

json.dump(order, open(os.path.join(BASE, "src", "paras.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

lines = []
for o in order:
    tag = ("[IMG:" + ",".join(f"{a}({s[0]}x{s[1]}mm)" for a, s in zip(o["imgs"], o["size_mm"])) + "] ") if o["imgs"] else ""
    mt = " [MATH]" if o["math"] else ""
    lines.append(f'{o["i"]:>3} {tag}{mt}{o["text"]}')
open(os.path.join(BASE, "src", "extract_log.txt"), "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))
