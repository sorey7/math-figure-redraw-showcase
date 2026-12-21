# -*- coding: utf-8 -*-
"""一键出图（六关全链）：   python scripts\\出图.py 22

任何一步失败就停下，不往下走、更不许出卡外发：
  1) qNN.py 生成 qNN.svg（字体自检在 Fig() 里，缺字体直接报错）
  2) 符号常量关：lint_sym.py（静态）＋ symcheck.py（动态：直角 1.85／0.18mm）
  3) 方向/版面关：check_text_bounds.py（硬越界 0）＋ figcheck.py --svg --pairs（压线 0）
  4) svg2png.py 转 300dpi PNG
  5) 墨迹级字线间隙：inkgap.py --svg（<0.5mm 退出 1；<1.0mm 软警）
  6) 复制 SVG＋PNG 到 ../figs/final/
  7) 保真闸门：fidelity.py <q>（必须有 scripts\\<q>.meas.json，✗ 退出 1）
  8) 跑 ../tools/cards.py 出「题干＋原图＋重绘＋时间戳＋本票代号」卡片

换机器后先跑一次 `python scripts\\出图.py --check`，只查字体、不出图。
旧版 B 卷参数 `b5` 仍兼容（映射 qb05）；普通卷直接传题号 `22`。
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FINAL = os.path.join(ROOT, "figs", "final")
TOOLS = os.path.join(ROOT, "tools")
PY = sys.executable

sys.path.insert(0, HERE)


def find_tool(name):
    """优先用工程 scripts 里的同名工具；老工程没有时退回坚果云成品仓库。"""
    local = os.path.join(HERE, name)
    if os.path.isfile(local):
        return local
    cands = [
        os.path.join(os.path.dirname(ROOT), "成品仓库",
                     "paper-figure-svg", "scripts", name),
        os.path.join(os.path.dirname(ROOT), "成品仓库",
                     "math-figure-redraw", "scripts", name),
        r"C:\Users\72948\Nutstore\1\wb配图训练\成品仓库\paper-figure-svg\scripts",
    ]
    for c in cands:
        p = c if c.endswith(".py") else os.path.join(c, name)
        if os.path.isfile(p):
            return p
    return local


def run_gate(label, args, fail_msg, code, cwd=HERE, timeout=240):
    print("— %s —" % label)
    r = subprocess.run([PY] + args, cwd=cwd, timeout=timeout)
    if r.returncode:
        print(fail_msg)
        return code
    return 0


def check_fonts():
    """规范 §10.0：四件字体缺一不可，缺了就拒绝出图。"""
    import figlib
    rep = figlib.font_report()
    print("— 字体自检 —")
    ok = True
    for name, path in rep.items():
        if path:
            print("  ✓ %-18s %s" % (name, path))
        else:
            ok = False
            print("  ✗ %-18s 缺！需要文件 %s" % (name, " / ".join(figlib.FONT_REQUIRED[name])))
    if not ok:
        print("\n字体不全，按规范 §10.0 不许出图。装法见 skill 的「字体硬性命令」章。")
        sys.exit(9)
    return rep


def run(arg):
    # 兼容旧 B 卷参数（b5 → qb05）；普通卷直接传题号。
    if str(arg).startswith("b") and str(arg)[1:].isdigit():
        num = int(str(arg)[1:]); q = "qb%02d" % num; card_arg = "b%d" % num
    else:
        num = int(arg); q = "q%02d" % num; card_arg = str(num)
    script = os.path.join(HERE, q + ".py")
    if not os.path.isfile(script):
        print("没有 %s.py，先在 scripts 里新建这道题的脚本。" % q)
        return 2

    print("— 1/8 出 SVG —")
    if subprocess.run([PY, script], cwd=HERE).returncode:
        return 3

    svg = os.path.join(HERE, q + ".svg")
    rc = run_gate("2/8 符号常量关（lint＋symcheck）",
                  [os.path.join(HERE, "lint_sym.py")],
                  "脚本里有符号尺寸字面量（见上），不许出图。", 6, cwd=HERE)
    if rc:
        return rc
    rc = run_gate("2/8 符号常量关（symcheck）",
                  [os.path.join(HERE, "symcheck.py"), svg],
                  "成品 SVG 里直角标记尺寸/线宽不合 MM_RA／MM_LW_THIN，不许出图。", 7)
    if rc:
        return rc

    rc = run_gate("3/8 文字越界关（硬越界必须 0）",
                  [os.path.join(HERE, "check_text_bounds.py"), svg],
                  "文字越出画布，改图后再跑。", 8)
    if rc:
        return rc
    rc = run_gate("3/8 压线关（figcheck --pairs）",
                  [find_tool("figcheck.py"), "--svg", svg, "--pairs"],
                  "有字母压线/字字重叠，改图后再跑。", 9)
    if rc:
        return rc

    print("— 4/8 转 PNG（300dpi）—")
    if subprocess.run([PY, os.path.join(HERE, "svg2png.py"), svg,
                       "--dpi", "300"], cwd=HERE).returncode:
        return 4

    rc = run_gate("5/8 墨迹级字线间隙（inkgap）",
                  [os.path.join(HERE, "inkgap.py"), "--svg", svg],
                  "有字—线墨迹间隙 <0.5mm，改字位后再跑。", 10)
    if rc:
        return rc

    print("— 6/8 复制到 figs/final —")
    os.makedirs(FINAL, exist_ok=True)
    for ext in (".svg", ".png"):
        src = os.path.join(HERE, q + ext)
        if not os.path.isfile(src):
            print("缺 %s，前一步没写出来？" % src)
            return 5
        shutil.copy2(src, os.path.join(FINAL, q + ext))
        print("  → %s" % os.path.join(FINAL, q + ext))

    meas = os.path.join(HERE, q + ".meas.json")
    if not os.path.isfile(meas):
        print("— 7/8 保真闸门 —")
        print("缺 %s：先跑 measure.py %s --orig 量原卷、人核定稿成 .meas.json；六关不许跳过。" % (meas, q))
        return 11
    rc = run_gate("7/8 保真闸门（fidelity.py）",
                  [os.path.join(HERE, "fidelity.py"), q,
                   "--img", os.path.join(FINAL, q + ".png")],
                  "成品与原卷钉值不符（见上 ✗），改图重跑，不许出卡。", 12)
    if rc:
        return rc

    print("— 8/8 出卡片 —")
    cards = os.path.join(TOOLS, "cards.py")
    if not os.path.isfile(cards):
        print("缺 %s：本卷还没配置卡片脚本。" % cards)
        return 13
    return subprocess.run([PY, cards, card_arg], cwd=ROOT).returncode


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    if sys.argv[1] in ("--check", "-c", "check"):
        check_fonts()
        return 0
    check_fonts()
    return run(sys.argv[1])


if __name__ == "__main__":
    sys.exit(main())