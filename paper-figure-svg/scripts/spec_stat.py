# -*- coding: utf-8 -*-
r"""规范体检：规模、节占比、数值重复度、作废条款密度。

用法：
    python scripts\spec_stat.py "<规范.md 的绝对路径>"

为什么要这个脚本：2026-12-14 审计发现规范的病是「事件日志」——同一件事留 3~5 个
版本、靠时间线判现行。这类病只能靠数字看：作废条数、同一数值出现次数、附录占比。
凭印象读一遍是看不出来的。
"""
import io
import os
import re
import sys

NUM = ["3.70", "3.2", "0.18mm", "0.55mm", "1.1mm", "0.84mm", "1.85", "0.5mm",
       "1.3mm", "0.7mm", "2.78", "0.25mm"]
MARK = ["作废", "唯一源", "旧", "改为", "起（", "修订", "覆盖 §"]


def main(p):
    src = io.open(p, encoding="utf-8").read()
    lines = src.splitlines()
    cn = len(re.findall(r"[\u4e00-\u9fff]", src))
    print("文件   %s" % os.path.basename(p))
    print("规模   %d 行  %d 字符  中文 %d 字" % (len(lines), len(src), cn))
    print()

    # 节：## 或 数字.数字 开头的行
    secs = []
    for i, ln in enumerate(lines):
        m = re.match(r"^#{2,4}\s*(\S+)", ln) or re.match(r"^(\d+(?:\.\d+)?)\s+\*\*", ln)
        if m:
            secs.append((i, m.group(1)))
    print("标题   %d 个" % len(secs))
    if len(secs) > 1:
        sizes = []
        for j, (i, name) in enumerate(secs):
            end = secs[j + 1][0] if j + 1 < len(secs) else len(lines)
            sizes.append((end - i, name, i + 1))
        sizes.sort(reverse=True)
        print("最长的 8 节：")
        for n, name, ln in sizes[:8]:
            print("   %4d 行   %-22s (第 %d 行起)" % (n, name, ln))
    print()

    print("数值出现次数（重复＝同一个值被写了多遍）：")
    for k in NUM:
        c = src.count(k)
        if c:
            flag = "  <— 高度重复" if c >= 20 else ""
            print("   %-8s %3d 次%s" % (k, c, flag))
    print()
    print("日志式痕迹：")
    for k in MARK:
        print("   %-8s %3d 次" % (k, src.count(k)))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         r"C:\Users\72948\Nutstore\1\wb配图训练\中学数学配图规范-v2.16-2026-12-13.md")
