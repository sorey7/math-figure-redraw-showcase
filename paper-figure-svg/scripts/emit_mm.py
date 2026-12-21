# -*- coding: utf-8 -*-
"""物理尺寸出口：把图按「墨迹紧裁 + 四周 0.5mm + width 写 mm」落成 SVG，并出 300dpi PNG。

与旧工程 emit.py 的区别：不再用割线法求 k。
本工程所有题的坐标都用**原卷 300dpi 的像素**当 u，所以 k 是解析值：
    1u = 25.4/300 mm = 0.084666…mm
于是「图上 1u 的线」与「原卷 1px 的线」严格等大，不必迭代，也就没有割线法那
两个除零坑（规范 §23.7 是针对「画布宽≠卷面宽」的场合）。

用法：python tools/emit_mm.py q01 [q02 ...]
"""
import math
import os
import re
import subprocess
import sys
import time
from PIL import Image

import figlib as F

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "figs", "final")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
# 独立 profile 目录：本机 Edge 平时开着，新起 headless 会转发给已运行实例、
# 直接退出且不出截图（旧工程记的「新建 profile 慢」只在每次换新目录时成立，
# 固定复用同一个目录，实测单张 0.77s）。
EDGE_PROFILE = os.path.join(BASE, "out", "_edgeprofile")
DPI = 300
K = 25.4 / DPI            # mm/u，解析值
PAD_MM = 0.5
CSS_PER_MM = 96 / 25.4
SCALE = DPI / 96.0        # 3.125，把 CSS px 拉到 300dpi
F.set_k(K)

MODS = {}                 # qid -> 模块，函数名与题号对应


def load(qid):
    if qid not in MODS:
        MODS[qid] = __import__(qid)
    return MODS[qid]


def render(svg, png, tries=3):
    s = open(svg, encoding="utf-8").read()
    m = re.search(r'width="([\d.]+)mm" height="([\d.]+)mm"', s)
    mmw, mmh = float(m.group(1)), float(m.group(2))
    # 窗口给下限：Edge 无头模式在极小的窗口（实测高 142 CSS px 时）会把 SVG 截成
    # 左上角一小块，只画出 0.1 图的墨迹还以为是紧裁算错。图小的时候窗口也不许小。
    W = max(math.ceil(mmw * CSS_PER_MM) + 2, 640)
    H = max(math.ceil(mmh * CSS_PER_MM) + 2, 480)
    for _ in range(tries):
        if os.path.exists(png):
            os.remove(png)
        try:
            subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            "--no-sandbox",              # 不加会偶发不出图（§23.8）
                            f"--user-data-dir={EDGE_PROFILE}",
                            f"--screenshot={png}", f"--window-size={W},{H}",
                            f"--force-device-scale-factor={SCALE}",
                            "--default-background-color=FFFFFFFF",
                            "file:///" + svg.replace("\\", "/").replace(" ", "%20")],
                           capture_output=True, timeout=90)
        except subprocess.TimeoutExpired:
            pass
        # Edge 的 headless 进程会先退出、截图由子进程稍后落盘（实测晚 0.2~1s），
        # 所以不能以「进程结束」为准，必须轮询文件。
        for _ in range(60):
            if os.path.exists(png) and os.path.getsize(png) > 0:
                break
            time.sleep(0.15)
        if os.path.exists(png):
            break
        time.sleep(0.4)
    im = Image.open(png)
    if im.mode in ("RGBA", "LA", "P"):      # 透明当黑会虚胖（§23.8 第六条）
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, (0, 0), im)
        im = bg
    else:
        im = im.convert("RGB")
    im = im.crop((0, 0, int(round(mmw * DPI / 25.4)), int(round(mmh * DPI / 25.4))))
    im.save(png)
    return im.size


def render_svg(svg, png, dpi=None, tries=3):
    """兼容 B 版脚本写法 render_svg(svg, png, dpi=300)。
    本工程的渲染固定按 DPI 常量（300）落盘，dpi 参数只为接口一致。"""
    return render(svg, png, tries=tries)



_HERE = os.path.dirname(os.path.abspath(__file__))


def _spec_tools():
    """规范库 tools 的位置：包内自带优先（别人机器上没有规范库），否则现找。"""
    if os.path.exists(os.path.join(_HERE, "check_text_bounds.py")):
        return _HERE
    try:
        import spec_path
        return spec_path.tools_dir()
    except Exception:
        return r"C:\Users\sorey\Documents\坚果云的全部文件\wb配图训练\tools"


SPEC_TOOLS = _spec_tools()
if SPEC_TOOLS not in sys.path:
    sys.path.append(SPEC_TOOLS)
from check_text_bounds import text_box as _spec_text_box   # 字宽唯一源（§23.3）

TEXT_TAG = re.compile(r"<text\b([^>]*)>(.*?)</text>", re.S)
ATTR = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')


def text_bbox(svg_text):
    """把每个 <text> 的字身框并进裁剪框。

    只按墨迹裁会把 （） 这类细笔画字的字身让出框外：字形比字身窄，框边看着还
    有余量，实际字的字身已经出框。规范 §13.7 的判据是「字身框离框边 ≥0.5mm」，
    所以出口也得以字身框为准，两边才是一把尺。
    """
    box = None
    for m in TEXT_TAG.finditer(svg_text):
        a = dict(ATTR.findall(m.group(1)))
        body = re.sub(r"<[^>]+>", "", m.group(2))
        body = body.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        size = float(a.get("font-size", 36))
        w, up, dn = _spec_text_box(body, size)
        if "italic" in m.group(1):
            w += 0.03 * size
        x, y = float(a.get("x", 0)), float(a.get("y", 0))
        anc = a.get("text-anchor", "start")
        bx0 = x - w / 2 if anc == "middle" else (x - w if anc == "end" else x)
        cur = (bx0, y - up, bx0 + w, y + dn)
        box = cur if box is None else (min(box[0], cur[0]), min(box[1], cur[1]),
                                       max(box[2], cur[2]), max(box[3], cur[3]))
    return box


def ink_bbox(png, th=190):
    im = Image.open(png).convert("L")
    px = im.load()
    W, H = im.size
    cols = [x for x in range(W) if any(px[x, y] < th for y in range(H))]
    rows = [y for y in range(H) if any(px[x, y] < th for x in range(W))]
    return cols[0], rows[0], cols[-1], rows[-1]


def write_svg(fig, path, bbox=None, pad_u=0.0):
    s = fig.svg()
    if bbox:
        x0, y0, x1, y1 = bbox
        m = PAD_MM / K
        vx, vy = x0 - m, y0 - m
        vw, vh = (x1 - x0) + 2 * m, (y1 - y0) + 2 * m
    else:
        vx, vy = -pad_u, -pad_u
        vw, vh = fig.w + 2 * pad_u, fig.h + 2 * pad_u
    head = (f'width="{F.n(vw * K)}mm" height="{F.n(vh * K)}mm" '
            f'viewBox="{F.n(vx)} {F.n(vy)} {F.n(vw)} {F.n(vh)}"')
    s = re.sub(r'width="[\d.]+mm" height="[\d.]+mm" viewBox="[^"]*"', head, s, count=1)
    s = re.sub(r'<rect width="[\d.]+" height="[\d.]+" fill="#ffffff"\s*/>',
               f'<rect x="{F.n(vx)}" y="{F.n(vy)}" width="{F.n(vw)}" height="{F.n(vh)}" '
               f'fill="#ffffff"/>', s, count=1)
    open(path, "w", encoding="utf-8").write(s)
    return vw * K, vh * K


def emit(qid, verbose=True):
    """画一遍 → 量墨迹（viewBox 先外扩 12%）→ 紧裁 → 写 mm 头 → 出 300dpi PNG。

    qid 支持「一题多图」：`q05` 取模块 q05 的 `q05()`，`q05_1` 取同一模块的 `q05_1()`，
    分别落 `q05.svg`、`q05_1.svg`；发布时后者变成「第5题配图（1）.svg」。
    """
    os.makedirs(OUT, exist_ok=True)
    mod = load(re.sub(r"[-_]\d+$", "", qid))
    fig = getattr(mod, qid.replace("-", "_"))()
    pad = max(fig.w, fig.h) * 0.12
    tmp = os.path.join(OUT, f"_{qid}_m.svg")
    tmp_png = tmp.replace(".svg", ".png")
    write_svg(fig, tmp, pad_u=pad)
    render(tmp, tmp_png)
    x0, y0, x1, y1 = ink_bbox(tmp_png)
    os.remove(tmp)
    os.remove(tmp_png)
    bbox = (x0 - pad, y0 - pad, x1 + 1 - pad, y1 + 1 - pad)
    tb = text_bbox(fig.svg())          # 字身框并进来，与 §13.7 的判据同尺
    if tb:
        bbox = (min(bbox[0], tb[0]), min(bbox[1], tb[1]),
                max(bbox[2], tb[2]), max(bbox[3], tb[3]))
    tb = text_bbox(fig.svg())
    if tb:   # 字身框并进来：只认墨迹会把细笔画的 （） 让出框外
        bbox = (min(bbox[0], tb[0]), min(bbox[1], tb[1]),
                max(bbox[2], tb[2]), max(bbox[3], tb[3]))
    svg = os.path.join(OUT, qid + ".svg")
    png = os.path.join(OUT, qid + ".png")
    mmw, mmh = write_svg(fig, svg, bbox)
    size = render(svg, png)
    bx0, by0, bx1, by1 = ink_bbox(png)
    got_w = (bx1 - bx0 + 1) * 25.4 / DPI
    if verbose:
        print(f'{qid}: 图幅 {mmw:.2f}×{mmh:.2f}mm  墨迹 {got_w:.2f}mm  出图 {size[0]}×{size[1]}px')
    rec = dict(q=qid, mmw=round(mmw, 2), mmh=round(mmh, 2), ink_mm=round(got_w, 2),
               png=[size[0], size[1]])
    # 尺寸总账：出口脚本的产物，§25.4「工作区层」要求落在 figs/final/sizes_mm.json
    import json
    jp = os.path.join(OUT, "sizes_mm.json")
    book = json.load(open(jp, encoding="utf-8")) if os.path.exists(jp) else {}
    book[qid] = rec
    json.dump(book, open(jp, "w", encoding="utf-8"), ensure_ascii=False, indent=1,
              sort_keys=True)
    return rec


if __name__ == "__main__":
    qs = sys.argv[1:]
    for q in qs:
        emit(q)
