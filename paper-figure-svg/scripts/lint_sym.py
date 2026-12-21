# -*- coding: utf-8 -*-
r"""符号常量 lint（2026-12-16 立，B25 直角标记手写 1.0mm 后补的机器关）。

铁律 30①：直角方块 1.85mm（MM_RA）、实心点 0.55、空心圈 0.75、等长划 1.3 是
纸面绝对值，只从 figlib 常量取。qNN.py 里给 rightangle() 传 s= 字面量
（或先写 sr = MM(1.1) 再传）就是绕过常量表，图幅一放大符号跟着放大。

用法：python scripts\lint_sym.py        # 退出码 1 = 有违规
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BAD = [
    (re.compile(r"rightangle\(.*\bs\s*="), "rightangle() 传了 s= —— 删掉，走默认 MM_RA"),
    (re.compile(r"^\s*sr\s*=\s*MM\("), "sr = MM(...) —— 直角边长字面量，改用 MM_RA／默认"),
]


def main():
    bad = 0
    for fn in sorted(os.listdir(HERE)):
        if not fn.endswith(".py") or not (fn.startswith("q") or fn.startswith("qb")):
            continue
        path = os.path.join(HERE, fn)
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                for rx, why in BAD:
                    if rx.search(line):
                        bad += 1
                        print("%s:%d  %s" % (fn, i, line.strip()))
                        print("    → %s" % why)
    print("符号常量 lint：%s" % ("0 违规" if bad == 0 else "%d 处违规" % bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()