# -*- coding: utf-8 -*-
"""文字越界自检（规范 §13.7）：SVG 里每个 <text> 的字形包围盒是否越出紧裁框。

用法（在工程根下跑，也可以在任何目录下指定文件）：
    python tools/check_text_bounds.py                       # 扫本工程 figs/final/*.svg，没有就 figs/*.svg
    python tools/check_text_bounds.py figs/final/q22.svg     # 指定文件
    python tools/check_text_bounds.py figs/final             # 指定目录，扫其中全部 *.svg

输出两类：
    · 硬越界——包围盒越出紧裁框（viewBox）四边，等于被裁或到了被裁边缘，**必须为 0**；
    · 白边带——还在框内、但离框边不足 0.5mm，只作提示（紧裁留白本来就只有 0.5mm，
      精确估计也难免吃掉几丝，逐条看一眼即可，不算不合格）。
末尾必须打印「扫了 N 个文件」。**扫到 0 个文件等于没跑，直接判失败**——v2.0 的脚本写死了
某个工程的绝对路径、命令行参数不生效，在本工程跑出「合计越界：0」，实际一个文件都没扫，
这是最危险的假通过（§13.7）。

度量口径（Times New Roman 的真实字宽表与字高；规范 §13.7 以本脚本为准，不要手算）：
    上伸  汉字 0.88em；含大写／数字 0.66em；含 b d f h k l t 0.68em；纯小写 0.45em
    下伸  含 g j p q y 0.22em；含汉字 0.12em；其余 0.02em
    字宽  见 WIDTH 表（Times 的 advance，单位 1/1000 em）；汉字与全角 1000
    斜体  另加 0.03em（<tspan> 上的斜体也算）
"""
import glob
import os
import re
import sys

# ---- Times New Roman 字宽（advance，1/1000 em） ---------------------------
WIDTH = {}


def _w(chars, v):
    for c in chars:
        WIDTH[c] = v


_w(" ", 250)
_w("!?", 333)
_w('"', 408)
_w("'", 180)
_w("#$0123456789", 500)
_w("%", 833)
_w("&", 778)
_w("()[]{}", 333)
_w("*", 500)
_w("+<=>", 564)
_w(",", 250)
_w("-", 333)
_w(".", 250)
_w("/\\", 278)
_w(":;", 278)
_w("@", 921)
_w("ABC", 722)          # A 722, B 667, C 667 —— 下面按字母逐个覆盖
_w("DEFI", 611)
_w("GHJKL", 722)
_w("M", 889)
_w("NOQ", 722)
_w("P", 556)
_w("R", 667)
_w("S", 556)
_w("T", 611)
_w("U", 722)
_w("V", 722)
_w("W", 944)
_w("X", 722)
_w("Y", 722)
_w("Z", 611)
_w("^", 469)
_w("_", 500)
_w("`", 333)
_w("a", 444)
_w("b", 500)
_w("c", 444)
_w("d", 500)
_w("e", 444)
_w("f", 333)
_w("g", 500)
_w("h", 500)
_w("i", 278)
_w("j", 278)
_w("k", 500)
_w("l", 278)
_w("m", 778)
_w("n", 500)
_w("o", 500)
_w("p", 500)
_w("q", 500)
_w("r", 333)
_w("s", 389)
_w("t", 278)
_w("u", 500)
_w("v", 500)
_w("w", 722)
_w("x", 500)
_w("y", 500)
_w("z", 444)
_w("|", 200)
_w("~", 541)
# 中数图里常见的其它符号（Times 里没有的按近似值给，宁可略宽）
_w("−×÷±≈≠≡∼∽⊥∥⊙∠△π√∞∈∪∩", 564)
_w("°", 400)
_w("′″·", 250)
_w("≤≥", 564)

# 逐个覆盖大小写里前面 _w 批量写错的那几个
WIDTH["A"], WIDTH["B"], WIDTH["C"] = 722, 667, 667
WIDTH["D"], WIDTH["E"], WIDTH["F"] = 722, 611, 556
WIDTH["G"], WIDTH["H"], WIDTH["I"] = 722, 722, 333
WIDTH["J"], WIDTH["K"], WIDTH["L"] = 389, 722, 611
WIDTH["N"], WIDTH["O"], WIDTH["P"] = 722, 722, 556
WIDTH["Q"], WIDTH["R"], WIDTH["S"] = 722, 667, 556

ASCENDERS = set("bdfhklt")
DESCENDERS = set("gjpqy")
TEXT_TAG = re.compile(r"<text\b([^>]*)>(.*?)</text>", re.S)
ATTR = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
VIEWBOX = re.compile(r'viewBox\s*=\s*"\s*([-\d.]+)[,\s]+([-\d.]+)[,\s]+([-\d.]+)[,\s]+([-\d.]+)\s*"')


def is_cjk(ch):
    return ord(ch) > 0x2E80


def char_w(ch, size):
    if is_cjk(ch):
        return size
    return WIDTH.get(ch, 500) / 1000.0 * size


def text_box(s, size):
    w = sum(char_w(c, size) for c in s)
    if any(is_cjk(c) for c in s):
        up, dn = 0.88 * size, 0.12 * size
    else:
        if any(c.isupper() or c.isdigit() for c in s):
            up = 0.66 * size
        elif any(c in ASCENDERS for c in s):
            up = 0.68 * size
        else:
            up = 0.45 * size
        dn = 0.22 * size if any(c in DESCENDERS for c in s) else 0.02 * size
    return w, up, dn


def frame_of(svg_text):
    """紧裁框：优先 viewBox；没有 viewBox 时退回 <rect> 的 x/y/width/height。"""
    m = VIEWBOX.search(svg_text)
    if m:
        x, y, w, h = (float(g) for g in m.groups())
        return x, y, w, h, "viewBox"
    m = re.search(r'<rect\b[^>]*x="([-\d.]+)"[^>]*y="([-\d.]+)"'
                  r'[^>]*width="([\d.]+)"[^>]*height="([\d.]+)"', svg_text)
    if m:
        x, y, w, h = (float(g) for g in m.groups())
        return x, y, w, h, "rect"
    raise SystemExit("找不到 viewBox，也没有带 x/y/width/height 的 <rect>")


def check(svg, pad_mm=0.5, k=None, quiet=False):
    raw = open(svg, encoding="utf-8").read()
    fx, fy, fw, fh, src = frame_of(raw)
    if k is None:                      # 由根元素的 mm 宽 / viewBox 宽反推 mm/u
        m = re.search(r'width="([\d.]+)mm"', raw)
        k = (float(m.group(1)) / fw) if m and fw else None
    band = (pad_mm / k) if k else 0.0

    hard, soft = [], []
    n_text = 0
    for attrs, body in TEXT_TAG.findall(raw):
        a = dict(ATTR.findall(attrs))
        try:
            x, y = float(a["x"]), float(a["y"])
            size = float(a["font-size"])
        except (KeyError, ValueError):
            continue
        s = re.sub(r"<[^>]+>", "", body).strip()
        if not s:
            continue
        n_text += 1
        w, up, dn = text_box(s, size)
        if "italic" in attrs or "italic" in body:     # <tspan font-style="italic"> 也算
            w += 0.03 * size
        anchor = a.get("text-anchor", "start")
        x0 = x - w / 2 if anchor == "middle" else (x - w if anchor == "end" else x)
        x1, y0, y1 = x0 + w, y - up, y + dn

        over = []
        if x0 < fx:
            over.append(("左", fx - x0))
        if x1 > fx + fw:
            over.append(("右", x1 - (fx + fw)))
        if y0 < fy:
            over.append(("上", fy - y0))
        if y1 > fy + fh:
            over.append(("下", y1 - (fy + fh)))
        if not over:
            near = min(abs(x0 - fx), abs(fx + fw - x1), abs(y0 - fy), abs(fy + fh - y1))
            if band and near < band:
                soft.append((s, near))
            continue
        side, d = max(over, key=lambda t: t[1])
        hard.append((s, x, y, anchor, side, d))

    def mm(v):
        return v * k if k else v

    if not quiet:
        name = os.path.basename(svg)
        head = "%s  框 %s %.1f×%.1fu(=%s)" % (
            name, src, fw, fh, ("%.2f×%.2fmm" % (fw * k, fh * k)) if k else "u")
        if hard:
            print(head + "  硬越界 %d 处" % len(hard))
            for s, x, y, anchor, side, d in hard:
                print("    '%s' @(%.0f,%.0f) anchor=%s：%s溢出 %.2fmm"
                      % (s, x, y, anchor, side, mm(d)))
        elif soft:
            print(head + "  硬越界 0 处；白边带 %d 处：%s" % (
                len(soft), "、".join("%s %.2fmm" % (s, mm(n)) for s, n in soft)))
        else:
            print(head + "  硬越界 0 处，白边带无")
    return len(hard), len(soft), n_text


def main(argv):
    targets = argv[1:]
    if not targets:
        targets = [p for p in ("figs/final", "figs") if os.path.isdir(p)]
        if not targets:
            print("没有指定文件，当前目录下也没有 figs/final 或 figs：扫到 0 个文件，等于没跑（§13.7）")
            return 1
    files = []
    for t in targets:
        if os.path.isdir(t):
            files += sorted(glob.glob(os.path.join(t, "*.svg")))
        elif any(c in t for c in "*?["):
            files += sorted(glob.glob(t))
        else:
            files.append(t)
    files = [f for f in files if f.lower().endswith(".svg")]
    if not files:
        print("扫到 0 个 SVG 文件，等于没跑（§13.7）：", targets)
        return 1

    tot_hard = tot_text = 0
    for f in files:
        if not os.path.exists(f):
            print("缺文件：", f)
            tot_hard += 1
            continue
        h, _s, n = check(f)
        tot_hard += h
        tot_text += n
    print("扫了 %d 个文件、%d 个 text；硬越界合计 %d 处。%s"
          % (len(files), tot_text, tot_hard, "合格" if tot_hard == 0 else "不合格，逐条改"))
    return 0 if tot_hard == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
