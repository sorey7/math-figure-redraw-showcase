# -*- coding: utf-8 -*-
"""定位《中学数学配图规范》全文与规范库 tools/。

换机、换坚果云客户端、改目录名都会让写死的路径失效（附录 H·7 的老毛病），
所以一律走这里：先用环境变量 WB_FIG_SPEC，再试几个已知位置，最后在
Documents 下扫一层。找不到就报清楚，不许静默当成"扫了 0 个文件"。
"""
import glob
import os
import re

NAME_RE = re.compile(r"中学数学配图规范-v(\d+)\.(\d+)-")

CANDIDATES = [
    os.environ.get("WB_FIG_SPEC", ""),
    # 按"当前用户的家"推，换机就不用改这份表（2026-12-14 家里机 72948 上曾因
    # 只写死了 sorey 的路径而直接报"找不到规范"，tools 全挂）
    os.path.join(os.path.expanduser("~"), "Nutstore", "1", "wb配图训练"),
    os.path.join(os.path.expanduser("~"), "Documents", "坚果云的全部文件", "wb配图训练"),
    os.path.join(os.path.expanduser("~"), "Documents", "wb配图训练"),
    r"C:\Users\sorey\Documents\坚果云的全部文件\wb配图训练",
    r"C:\Users\sorey\Nutstore\1\wb配图训练",
    r"C:\Users\sorey\Documents\wb配图训练",
]


def root():
    """规范库根目录（含 中学数学配图规范-v*.md 的那一层）。"""
    for c in CANDIDATES:
        if c and os.path.isdir(c) and glob.glob(os.path.join(c, "中学数学配图规范-v*.md")):
            return c
    for c in glob.glob(os.path.join(os.path.expanduser("~"), "Documents", "**",
                                    "中学数学配图规范-v*.md"), recursive=True):
        return os.path.dirname(c)
    raise SystemExit("找不到《中学数学配图规范》：设环境变量 WB_FIG_SPEC 指向规范库根目录。")


def _ver(path):
    m = NAME_RE.search(os.path.basename(path))
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def spec():
    """现行版全文（根目录里版本号最高的那份）。"""
    files = glob.glob(os.path.join(root(), "中学数学配图规范-v*.md"))
    if not files:
        raise SystemExit("规范库根目录里没有 中学数学配图规范-v*.md：%s" % root())
    return max(files, key=_ver)


def tools_dir():
    d = os.path.join(root(), "tools")
    if not os.path.isdir(d):
        raise SystemExit("规范库里没有 tools/：%s" % d)
    return d


def tool(name):
    """判据脚本的路径：**包内自带优先**（分享给别人的机器上没有规范库），其次规范库。"""
    here = os.path.dirname(os.path.abspath(__file__))
    local = os.path.join(here, name)
    if os.path.exists(local):
        return local
    p = os.path.join(tools_dir(), name)
    if not os.path.exists(p):
        raise SystemExit("包内没有 %s，规范库 tools/ 里也没有" % name)
    return p


if __name__ == "__main__":
    print("root :", root())
    print("spec :", spec())
    print("tools:", tools_dir())
