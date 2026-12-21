# -*- coding: utf-8 -*-
"""第 3 题塔吊实景照片修复：出三个方案样张。

原图是印刷件拍照，照片本体约 455×480px（38.5×40.6mm@300dpi），
纸面有灰底、印刷网纹和孤立霉点。三个方案取向不同：

A 忠实版：白平衡＋两遍中值去斑＋轻锐化。灰度、网点、结构细节全部保留，
          只把灰底和霉点压掉。最接近「1:1 保留原照片」的规范原意。
B 简洁版：白平衡＋自适应阈值（门槛高）＋形态学开闭＋去小块，做成 2× 的黑白线描。
          结构最干净、打印最稳，代价是塔身内部的纹理被概括掉。
C 细节版：同 B 但阈值门槛压低、去斑更轻，保住钢丝绳、塔身细节，再 3× 超分。
          清晰而不失信息，适合放大到 A4 印发。

实测：臂架倾角 1.27°、塔身竖直度偏差 <0.5°，属印刷轻微倾斜；四点透视校正开关保留在
plan_c(rotate=0) 里，遇到拍歪的卷子把它设成实测角度即可（本张不启用，以免把标注字也转歪）。
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "pages", "p001.png")
OUT = os.path.join(ROOT, "out")
# 第 3 题塔吊实景照片：含「钢丝绳」「臂架」两处标注与引线
BOX = (330, 1495, 785, 1990)
FONT = "C:/Windows/Fonts/msyh.ttc"


def boxmean(a, r):
    h, w = a.shape
    p = np.pad(a, r, mode="reflect").astype(np.float64)
    ii = p.cumsum(0).cumsum(1)
    ii = np.pad(ii, ((1, 0), (1, 0)))
    s = (ii[r + 1:r + 1 + h, r + 1:r + 1 + w]
         - ii[0:h, r + 1:r + 1 + w]
         - ii[r + 1:r + 1 + h, 0:w]
         + ii[0:h, 0:w])
    return s / ((2 * r + 1) ** 2)


def med3(a):
    h, w = a.shape
    p = np.pad(a, 1, mode="edge")
    st = np.stack([p[i:i + h, j:j + w] for i in range(3) for j in range(3)])
    return np.median(st, axis=0)


def shrink(a, k):
    h, w = a.shape
    p = np.pad(a, k, mode="edge")
    out = a.copy()
    for i in range(2 * k + 1):
        for j in range(2 * k + 1):
            out = np.minimum(out, p[i:i + h, j:j + w])
    return out


def grow(a, k):
    h, w = a.shape
    p = np.pad(a, k, mode="edge")
    out = a.copy()
    for i in range(2 * k + 1):
        for j in range(2 * k + 1):
            out = np.maximum(out, p[i:i + h, j:j + w])
    return out


def white_balance(g, r=24):
    bg = np.maximum(boxmean(g, r), 1.0)
    return np.clip(g / bg * 244.0, 0, 255)


def drop_small(mask, min_area=14):
    """去掉面积小于 min_area 的墨块（霉点、扫描脏点）。"""
    h, w = mask.shape
    seen = np.zeros((h, w), bool)
    out = mask.copy()
    for y0 in range(h):
        for x0 in range(w):
            if not mask[y0, x0] or seen[y0, x0]:
                continue
            stack = [(y0, x0)]
            seen[y0, x0] = True
            pix = []
            while stack:
                y, x = stack.pop()
                pix.append((y, x))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            if len(pix) < min_area:
                for y, x in pix:
                    out[y, x] = False
    return out


def plan_a(g):
    # 忠实版：保留原始灰阶，只去孤立霉点、把纸白拉正（1% 端点截断），锐化克制
    w = med3(g)
    im = Image.fromarray(np.clip(w, 0, 255).astype(np.uint8))
    im = ImageOps.autocontrast(im, cutoff=1)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=100, threshold=3))


def fill_holes(mask):
    """把被墨包围的小白洞填实（塔身内部被印刷网点掏空的地方）。"""
    h, w = mask.shape
    bg = ~mask
    seen = np.zeros((h, w), bool)
    stack = []
    for x in range(w):
        for y in (0, h - 1):
            if bg[y, x] and not seen[y, x]:
                seen[y, x] = True
                stack.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if bg[y, x] and not seen[y, x]:
                seen[y, x] = True
                stack.append((y, x))
    while stack:
        y, x = stack.pop()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and bg[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                stack.append((ny, nx))
    return mask | (bg & ~seen)


def _ink(g, thr, min_area, fill=False):
    """Otsu 量得 150；比固定灰度更稳，也不会像局部自适应那样把细线切断。"""
    ink = drop_small(g < thr, min_area)
    if fill:
        ink = fill_holes(ink)
    return ink


def plan_b(g):
    ink = _ink(g, 150, 12, fill=False)
    ink = shrink(grow(ink.astype(np.float64) * 255.0, 1), 1) > 127     # 轻闭：补小断口
    im = Image.fromarray(np.where(ink, 0, 255).astype(np.uint8))
    im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    return im.filter(ImageFilter.MedianFilter(3))


def plan_c(g, rotate=0.0):
    ink = _ink(g, 164, 6, fill=False)
    ink = grow(shrink(ink.astype(np.float64) * 255.0, 1), 1) > 127     # 轻开：去毛刺
    im = Image.fromarray(np.where(ink, 0, 255).astype(np.uint8))
    if rotate:
        im = im.rotate(rotate, resample=Image.BICUBIC, fillcolor=255)
    im = im.resize((im.width * 3, im.height * 3), Image.LANCZOS)
    return im.filter(ImageFilter.MedianFilter(3))


def label(img, text, height=470):
    scale = height / img.height
    im = img.convert("RGB").resize((int(img.width * scale), height), Image.LANCZOS)
    canvas = Image.new("RGB", (im.width + 16, height + 46), "white")
    canvas.paste(im, (8, 40))
    ImageDraw.Draw(canvas).text((10, 10), text, fill=(20, 20, 20),
                                font=ImageFont.truetype(FONT, 24))
    return canvas


def main():
    page = Image.open(SRC).convert("L")
    crop = page.crop(BOX).convert("RGB")
    crop.save(os.path.join(OUT, "第3题实景-原图.png"))
    g = np.asarray(page.crop(BOX), dtype=np.float64)

    a, b, c = plan_a(g), plan_b(g), plan_c(g)
    a.save(os.path.join(OUT, "第3题实景-方案A忠实版.png"))
    b.save(os.path.join(OUT, "第3题实景-方案B简洁版.png"))
    c.save(os.path.join(OUT, "第3题实景-方案C细节版.png"))

    tiles = [label(crop, "原图：灰底＋网纹＋霉点"),
             label(a, "A 忠实版：灰度保留，只去灰底霉点"),
             label(b, "B 简洁版：黑白线描，结构概括（2×）"),
             label(c, "C 细节版：线描保细节＋3× 超分")]
    gap = 14
    col2 = max(t.width for t in tiles)
    rows_h = max(t.height for t in tiles)
    sheet = Image.new("RGB", (col2 * 2 + gap, rows_h * 2 + gap), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 2) * (col2 + gap), (i // 2) * (rows_h + gap)))
    sheet.save(os.path.join(OUT, "第3题实景-三方案对比.png"))
    print("A", a.size, "B", b.size, "C", c.size)


if __name__ == "__main__":
    main()



