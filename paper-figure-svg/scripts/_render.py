# -*- coding: utf-8 -*-
"""备用渲染器：Edge headless 截图 SVG → 按物理尺寸裁剪存 PNG（复刻 svg2png 口径）。
用途：svg2png 子进程在常驻 Edge 环境下偶发不写盘时的兜底；每次重试新建空 profile。
用法：python scripts\\_render.py figs\\final\\q26.svg [--dpi 300]
"""
import os, re, sys, math, time, tempfile, subprocess
from PIL import Image

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CSS = 96 / 25.4
SIZE_RE = re.compile(r'width="([\d.]+)mm"\s+height="([\d.]+)mm"')

def main():
    svg = sys.argv[1]
    dpi = 300
    if "--dpi" in sys.argv:
        dpi = float(sys.argv[sys.argv.index("--dpi") + 1])
    s = open(svg, encoding="utf-8").read()
    m = SIZE_RE.search(s)
    mmw, mmh = float(m.group(1)), float(m.group(2))
    W = max(math.ceil(mmw * CSS) + 2, 640)
    H = max(math.ceil(mmh * CSS) + 2, 480)
    scale = dpi / 96.0
    uri = "file:///" + os.path.abspath(svg).replace("\\", "/").replace(" ", "%20")
    out = os.path.splitext(svg)[0] + ".png"
    shot = os.path.join(tempfile.gettempdir(), "_render_shot.png")

    ok = False
    for _ in range(12):
        if os.path.exists(shot):
            os.remove(shot)
        prof = tempfile.mkdtemp(prefix="_fig_ep_")
        try:
            subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            "--no-sandbox", "--user-data-dir=" + prof,
                            "--screenshot=" + shot, "--window-size=%d,%d" % (W, H),
                            "--force-device-scale-factor=%s" % scale,
                            "--default-background-color=FFFFFFFF", uri],
                           capture_output=True, timeout=90)
        except subprocess.TimeoutExpired:
            pass
        for _ in range(100):
            if os.path.exists(shot) and os.path.getsize(shot) > 0:
                break
            time.sleep(0.2)
        if os.path.exists(shot) and os.path.getsize(shot) > 0:
            ok = True
            break
    if not ok:
        raise SystemExit("!! 备用渲染器也没出图：%s" % svg)

    im = Image.open(shot)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w_px = int(round(mmw * dpi / 25.4))
    h_px = int(round(mmh * dpi / 25.4))
    im = im.crop((0, 0, w_px, h_px))
    im.save(out, dpi=(dpi, dpi))
    bw, bh = im.size
    want, got = mmw / mmh, bw / bh
    if abs(got - want) / want > 0.005:
        raise SystemExit("!! 宽高比不符 SVG %.2f×%.2fmm（比 %.4f）→ PNG %d×%d（比 %.4f）"
                         % (mmw, mmh, want, bw, bh, got))
    print("OK %s  %d×%d px = %.2f×%.2f mm @%.0fdpi" % (out, bw, bh, mmw, mmh, dpi))

if __name__ == "__main__":
    main()
