# -*- coding: utf-8 -*-
"""ingest —— 一份试卷进门，换成工作区。

用法：
    python scripts\\ingest.py "D:\\卷子\\某卷.pdf"
    python scripts\\ingest.py "…\\paper.docx" --name "2026-2027学年南京市八年级（上）期中数学"
    python scripts\\ingest.py "…\\某卷.docx" --fresh     # 丢掉旧工作区重建

工作区：%TEMP%\\题目配图-<卷名>\\
    src\\paper.<ext>     原卷，原样拷进来
    src\\paras.json      docx：段落＋内嵌图＋每图落纸尺寸（mm）
    src\\media\\          docx／md：抽出来的图
    src\\pages\\p001.png pdf／图片：300dpi 页面图（图片卷就是原图）
    figs\\orig\\         逐题裁的原卷配图
    figs\\final\\        重绘 svg（qNN.svg；一题多图 qNN-1.svg、qNN-2.svg）
    out\\                页图清单、配图清单
    tools\\              本包 scripts 的副本——所有脚本都把 tools 的上一级当工程根

退出码 0 表示工作区可用；1 表示输入用不了（格式不支持／文件不存在）。
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BAD = re.compile(r'[\\/:*?"<>|\r\n\t]')
DOCX = (".docx", ".doc")
PDF = (".pdf",)
MD = (".md", ".markdown", ".txt")
IMG = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")


def paper_name(path):
    n = os.path.splitext(os.path.basename(path))[0]
    n = BAD.sub("", n).strip()
    return n or "未命名试卷"


def run(args, cwd):
    r = subprocess.run([sys.executable] + args, cwd=cwd, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                       errors="replace")
    print(r.stdout.rstrip())
    return r.returncode


def main():
    a, fresh, name_opt = [], False, ""
    it = sys.argv[1:]
    i = 0
    while i < len(it):
        k = it[i]
        if k == "--fresh":
            fresh = True
            i += 1
            continue
        if k == "--name" and i + 1 < len(it):
            name_opt = it[i + 1]
            i += 2
            continue
        if not k.startswith("--"):
            a.append(k)
        i += 1
    if not a:
        print(__doc__)
        return 1
    srcs = [os.path.abspath(p) for p in a]
    for p in srcs:
        if not os.path.exists(p):
            print("!! 没有这个文件：%s" % p)
            return 1

    name = BAD.sub("", name_opt).strip() or paper_name(srcs[0])
    work = os.path.join(tempfile.gettempdir(), "题目配图-" + name)
    if fresh and os.path.isdir(work):
        shutil.rmtree(work)
    for d in ("src", "src\\media", "src\\pages", "figs\\orig", "figs\\final", "out"):
        os.makedirs(os.path.join(work, d), exist_ok=True)
    # 工具每次都刷新，旧工作区也跟上本版
    shutil.copytree(HERE, os.path.join(work, "tools"), dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    ext0 = os.path.splitext(srcs[0])[1].lower()
    if ext0 in PDF:
        kind = "pdf"
        shutil.copy2(srcs[0], os.path.join(work, "src", "paper.pdf"))
        render_pdf(work)
    elif ext0 in DOCX:
        kind = "docx"
        if ext0 == ".doc":
            print("!! .doc 老格式读不了，请另存为 .docx 或导出 PDF")
            return 1
        shutil.copy2(srcs[0], os.path.join(work, "src", "paper.docx"))
        if run([os.path.join(work, "tools", "extract_paper.py")], work) != 0:
            print("!! 抽卷失败")
            return 1
        run([os.path.join(work, "tools", "list_figs.py")], work)
    elif ext0 in MD:
        kind = "md"
        shutil.copy2(srcs[0], os.path.join(work, "src", "paper.md"))
        pull_md_images(srcs[0], work)
    elif ext0 in IMG:
        kind = "image"
        for i, p in enumerate(srcs, 1):
            dst = os.path.join(work, "src", "pages", "p%03d%s" % (i, os.path.splitext(p)[1].lower()))
            shutil.copy2(p, dst)
    else:
        print("!! 不支持的格式：%s（要 pdf／docx／md／图片）" % ext0)
        return 1

    with open(os.path.join(work, "out", "卷名.txt"), "w", encoding="utf-8") as f:
        f.write(name)
    print("\n卷名：%s   类型：%s" % (name, kind))
    print("工作区：%s" % work)
    print("下一步：在 src\\ 里读原卷、在 figs\\orig\\ 里落裁图，逐题写 tools\\qNN.py")
    return 0


def render_pdf(work):
    import pymupdf
    doc = pymupdf.open(os.path.join(work, "src", "paper.pdf"))
    out = os.path.join(work, "src", "pages")
    print("页数：%d（300dpi 落 p001.png…）" % doc.page_count)
    for i, page in enumerate(doc, 1):
        pix = page.get_pixmap(dpi=300, colorspace=pymupdf.csRGB)
        pix.save(os.path.join(out, "p%03d.png" % i))
    run([os.path.join(work, "tools", "overview.py"), "1", str(doc.page_count)], work)


def pull_md_images(md_path, work):
    import urllib.request
    base = os.path.dirname(md_path)
    text = open(md_path, encoding="utf-8", errors="replace").read()
    links = re.findall(r"!\[[^\]]*\]\(\s*([^)\s]+)", text)
    got = 0
    for j, ln in enumerate(links, 1):
        if ln.startswith(("http://", "https://")):
            dst = os.path.join(work, "src", "media", "img%02d%s" %
                               (j, os.path.splitext(ln.split("?")[0])[1] or ".png"))
            try:
                with urllib.request.urlopen(ln, timeout=30) as r, open(dst, "wb") as f:
                    f.write(r.read())
                got += 1
            except Exception as e:
                print("  !! 下载失败 %s（%s）" % (ln, e))
            continue
        p = ln if os.path.isabs(ln) else os.path.join(base, ln)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(work, "src", "media",
                                         "img%02d%s" % (j, os.path.splitext(p)[1])))
            got += 1
    print("md 里找到 %d 张图，落到 src\\media\\ 的 %d 张" % (len(links), got))


if __name__ == "__main__":
    sys.exit(main())
