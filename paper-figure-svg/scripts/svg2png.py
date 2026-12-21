# -*- coding: utf-8 -*-
"""svg2png —— 把交付用的 SVG 按物理尺寸渲染成 PNG。

规矩（2026-12-12 徐老师定）：
  * **PNG 一律由 SVG 直接转**，不重新画图、不另存一份位图源；
  * **尺寸一致**：PNG 像素 = width_mm ÷ 25.4 × dpi（默认 300），与 SVG 的 width/height 严格对应；
  * 渲染走 Edge headless（与 emit_mm.render 同一条通道），支持位图内嵌的 SVG（实景重绘那类）。

用法：
    python scripts\\svg2png.py 图.svg                       # 产出同名 .png
    python scripts\\svg2png.py 图.svg 出.png --dpi 300
    python scripts\\svg2png.py <目录> --out <目录>          # 批量，同名成对
    python scripts\\svg2png.py <目录> --out <目录> --dry    # 只打印清单

判据：转完打印「宽×高 px ＝ 宽×高 mm @300dpi」，宽高比与 SVG 差 >0.5% 即报错。
"""
import math
import os
import re
import subprocess
import sys
import time

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
# 2026-12-14：常驻 Edge 会占用固定 profile 的 mojo 管道（拒绝访问 0x5），
# 改为每次启动新建唯一空目录，根治与日常浏览器的 profile 冲突。
EDGE_PROFILE = __import__("tempfile").mkdtemp(prefix="_fig_ep_")
CSS_PER_MM = 96 / 25.4
DPI = 300
SIZE_RE = re.compile(r'width="([\d.]+)mm"\s+height="([\d.]+)mm"')


def svg_size_mm(svg):
    s = open(svg, encoding="utf-8").read()
    m = SIZE_RE.search(s)
    if not m:
        raise SystemExit("!! SVG 缺 width/height 毫米值：%s" % svg)
    return float(m.group(1)), float(m.group(2))


def render(svg, png, dpi=DPI, tries=3):
    mmw, mmh = svg_size_mm(svg)
    scale = dpi / 96.0
    # 窗口下限与 emit_mm 一致：Edge 无头模式在小窗口下会把图截成左上角一块
    W = max(math.ceil(mmw * CSS_PER_MM) + 2, 640)
    H = max(math.ceil(mmh * CSS_PER_MM) + 2, 480)
    os.makedirs(os.path.dirname(os.path.abspath(png)), exist_ok=True)
    for _ in range(tries):
        if os.path.exists(png):
            os.remove(png)
        # 每次重试新建空 profile：常驻 Edge 会占用固定目录的 mojo 管道（0x5 拒绝访问），
        # 全新目录抢到的概率高，失败即换下一个。
        prof = __import__("tempfile").mkdtemp(prefix="_fig_ep_")
        try:
            subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            "--no-sandbox",
                            "--user-data-dir=%s" % prof,
                            "--screenshot=%s" % png, "--window-size=%d,%d" % (W, H),
                            "--force-device-scale-factor=%s" % scale,
                            "--default-background-color=FFFFFFFF",
                            "file:///" + os.path.abspath(svg).replace("\\", "/").replace(" ", "%20")],
                           capture_output=True, timeout=90)
        except subprocess.TimeoutExpired:
            pass
        for _ in range(100):
            if os.path.exists(png) and os.path.getsize(png) > 0:
                break
            time.sleep(0.2)
        if os.path.exists(png):
            break
        time.sleep(0.4)

    if not os.path.exists(png):
        raise SystemExit("!! Edge 没出图：%s（检查 msedge.exe 路径与 profile 是否被占用）" % svg)

    im = Image.open(png)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w_px = int(round(mmw * dpi / 25.4))
    h_px = int(round(mmh * dpi / 25.4))
    im = im.crop((0, 0, w_px, h_px))
    im.save(png, dpi=(dpi, dpi))

    bw, bh = im.size
    want = mmw / mmh
    got = bw / bh
    if abs(got - want) / want > 0.005:
        raise SystemExit("!! 宽高比不符：SVG %.2f×%.2fmm（比 %.4f）→ PNG %d×%d px（比 %.4f）"
                         % (mmw, mmh, want, bw, bh, got))
    return (bw, bh), (mmw, mmh)


def convert_dir(src, out, dpi=DPI, dry=False):
    os.makedirs(out, exist_ok=True)
    names = sorted(n for n in os.listdir(src) if n.lower().endswith(".svg"))
    if not names:
        raise SystemExit("!! %s 里没有 .svg" % src)
    for n in names:
        s = os.path.join(src, n)
        p = os.path.join(out, n[:-4] + ".png")
        if dry:
            mmw, mmh = svg_size_mm(s)
            print("  %-24s → %-24s  %.2f×%.2fmm ≈ %d×%dpx"
                  % (n, os.path.basename(p), mmw, mmh,
                     round(mmw * dpi / 25.4), round(mmh * dpi / 25.4)))
            continue
        (bw, bh), (mmw, mmh) = render(s, p, dpi)
        print("  %-24s → %-24s  %d×%d px ＝ %.2f×%.2f mm @%ddpi"
              % (n, os.path.basename(p), bw, bh, mmw, mmh, dpi))
    return len(names)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dpi = DPI
    if "--dpi" in sys.argv:
        dpi = int(sys.argv[sys.argv.index("--dpi") + 1])
        args = [a for a in args if a != str(dpi)]
    dry = "--dry" in sys.argv
    if not args:
        print(__doc__)
        return 1
    src = args[0]
    if os.path.isdir(src):
        out = args[1] if len(args) > 1 else src
        n = convert_dir(src, out, dpi, dry)
        print("%s %d 个 PNG → %s" % ("预演" if dry else "已转", n, out))
    else:
        png = args[1] if len(args) > 1 else src[:-4] + ".png"
        if dry:
            mmw, mmh = svg_size_mm(src)
            print("%.2f×%.2fmm ≈ %d×%dpx" % (mmw, mmh, round(mmw * dpi / 25.4), round(mmh * dpi / 25.4)))
            return 0
        (bw, bh), (mmw, mmh) = render(src, png, dpi)
        print("%s  %d×%d px ＝ %.2f×%.2f mm @%ddpi" % (png, bw, bh, mmw, mmh, dpi))
    return 0


if __name__ == "__main__":
    sys.exit(main())
