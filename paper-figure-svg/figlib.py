# -*- coding: utf-8 -*-
"""昆山八上第二次月考卷 · 配图重绘的通用图元库（SVG）。

口径按中学数学配图规范 v1.9：
  物理量一律写毫米、由 MM() 按本题 k（mm/u）换算；u 只是坐标单位；
  三档线宽 0.25／0.18／0.16mm；字号 3.82／3.54／3.25mm；箭头 3.0×2.3mm 燕尾；
  题干图只画 given∪implicit，不补 derived（不泄题）；
  先算字再定画布，量测阶段 viewBox 外扩 12%，字界靠脚本查（§13.7）。
几何关系按题干文字优先，原卷只借结构（§0.6）；长度比例仅在文字未给数值时参考。

本库从配图训练-西交大附中八上月考的 figs_xijiao.py 头部抽出（Fig 类与常量一字未改），
各题绘图函数写在各题的 qNN.py 里。
"""
import math, os, re, sys

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "figs")
# 2026-12-13 徐老师定，字体按 MathType「数学样式」八类走（图：字体名称/粗体/斜体）：
#   变量（小写拉丁）  FS Math Type  不粗  斜
#   数字              FS Math Type  不粗  正
#   函数 sin cos log  FS Math Type  不粗  正
#   符号              FS Math Type  不粗  正（MT Extra 只留给 ≌ ∠ ⊙ 这类特殊符号，
#                                            实测它把 > 画成三角，不许拿它画普通关系符）
#   大写英文（顶点）  FS Math Type  粗    斜
#   小写希腊          FS Math Type  粗    斜
#   大写希腊          FS Math Type  粗    正
#   中文              SimSun        不粗  正
# 写法必须是 family="FS Math Type" + font-style="italic"：写成 family="FS Math Type Italic"
# 在 Edge 里匹配不到斜体文件，会静默退回正体（实测 2026-12-13）。
SERIF, CN = "FS Math Type", "SimSun"
SYMBOL = "PM Extra"   # 符号专用字体：MathType 样式表「符号」一行指定的就是它（2026-12-13 核实在本机
                      # `C:\Windows\Fonts\PmExtra.ttf`，1032 字形）。FS Math Type **没有** U+2212 减号、
                      # 也没有 ≤ ≥（实测：混排里写 − 会掉到后备字体），所以关系符一律走 SYMBOL。
MATH_FAMILY_PREFIX = "FS Math"


def is_math_family(family):
    return str(family).startswith(MATH_FAMILY_PREFIX)

# ===================== 落纸物理常量（单位 mm）=====================
# 2026-12-11 用户定：以后所有图一律按「落纸多少毫米」写，由本题 k＝mm/u 换回 u。
# 原因是 u 只是坐标单位、不是物理量：同一句 size=14 在 13 道题上落纸 1.4～3.9mm，
# 差 2.7 倍，就是因为线宽/字号/箭头全都绑在 u 上。改成毫米后，13 题共用一套数，
# 不再逐题试。所有值由 `MM()` 换算，题目代码里不出现裸 u。
MM_LW      = 0.25    # 主体线、坐标轴
MM_LW_THIN = 0.18    # 虚线、辅助线、直角标记
MM_ARROW_L = 3.2     # 箭头长
MM_ARROW_W = 1.7     # 箭头宽：徐老师过第 1 题时说「箭头再瘦一点」，长宽比由 0.77 收到 0.53
ARROW_NK   = 0.22    # 燕尾凹口深 = 0.22 × 箭头长（原卷 x 轴量得 0.19L + 抗锯齿余量）
MM_TICK    = 0.7     # 刻度短线（两轴统一）。2026-12-11 徐老师两次定数：
                     # ①原卷实测 1.69mm，先由 2.7 收到 1.7；②同一张图他说「再短 1mm」，定 0.7mm。
                     # 注意这是**用户定的绝对值**，不是原卷比例：原卷刻度＝单位的 0.276，
                     # 本图 1 单位 4.0mm 时按比例应为 1.1mm。以后遇坐标轴标刻度一律 0.7mm。
MM_DOT     = 0.275   # 实心点半径（直径 0.55mm＝2×0.275；§23.3／§9.1）。依据：原卷第 10 题节点实测 6~7px@300dpi
                     # ＝0.51~0.59mm。v1.8 曾写 0.15（直径 0.3mm），偏小近一半，v1.9 改正（§9.1）。
                     # 注：13 题目前无一题调用 dot()，属潜伏路径，改此值不影响已出图。
MM_RA      = 1.85    # 直角标记边长（§23.3／§9.3）
MM_FS      = 3.70    # 主字号＝题干字号（10.5pt＝五号）。2026-12-12 徐老师定：图内一切文字同值，见规范 §3.5
MM_FS_TICK = 3.70    # 刻度数字：与主字号同值（v2.5 起不再小一档）
MM_FS_SM   = 3.70    # 括号单位、小注、图内汉字：与主字号同值
MM_FS_DATA = 2.78    # 数据文字降档值（＝3.70×0.75）：仅当同图相邻纵向标注间距 <3.9mm 时整图启用，见规范 §3.5.2

KM = [0.2646]        # 本图 mm/u。emit.py 按本题卷面宽注入；0.2646 只是 96dpi 名义值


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

def set_k(k):
    """设置本题的 mm/u（k）。所有 MM() 的落纸量从此按这个 k 换算。"""
    KM[0] = float(k)


def MM(mm):
    """落纸毫米 → 本图 u。物理常量一律走这里，题目里不写裸 u。"""
    return mm / KM[0]


def MM_DASH():
    """虚线节拍：落纸 1.0mm 实、0.75mm 空。传函数而不是字符串，k 变了才对。"""
    return f"{n(MM(1.0))} {n(MM(0.75))}"


def u_of_mm(mm, w_cm, ink_w_u, margin_u=8 / 3):
    """【已废止，仅为旧调用兼容】按「卡片缩放宽度」反算线宽。

    v1.7 及以前用它把落纸毫米换成 u，但它的分母是 sizes.json 里我们自己
    定的画稿宽（中位比卷面大 1.4 倍），所以 13 题落纸各不相同。2026-12-11
    起改用 `MM()`：k 由卷面真实宽度确定，画布自带物理尺寸。勿在新代码里调用。
    """
    return mm / (w_cm * 10.0 / (ink_w_u + 2 * margin_u))


def n(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


class Fig:
    def __init__(self, w, h, bg=True, k=None):
        if k is not None:          # 兼容 B 版脚本写法 Fig(w, h, k=K)
            set_k(k)
        self.w, self.h = w, h
        self.el = []
        self.segs = []             # 本图所有线段（u），label() 用它算字母间隙
        if bg:
            self.el.append(f'<rect width="{n(w)}" height="{n(h)}" fill="#ffffff"/>')

    def line(self, x1, y1, x2, y2, w=None, dash=None, color="#000"):
        w = MM(MM_LW) if w is None else w
        if callable(dash):
            dash = dash()
        self.segs.append((x1, y1, x2, y2))
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.el.append(f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" '
                       f'stroke="{color}" stroke-width="{n(w)}" stroke-linecap="butt"{d}/>')

    def path(self, pts, close=False, w=None, fill="none", dash=None, color="#000"):
        w = MM(MM_LW) if w is None else w
        if callable(dash):
            dash = dash()
        d = "M " + " L ".join(f"{n(x)},{n(y)}" for x, y in pts) + (" Z" if close else "")
        da = f' stroke-dasharray="{dash}"' if dash else ""
        seq = list(pts) + ([pts[0]] if close else [])
        for (x1, y1), (x2, y2) in zip(seq, seq[1:]):
            self.segs.append((x1, y1, x2, y2))
        self.el.append(f'<path d="{d}" fill="{fill}" stroke="{color}" '
                       f'stroke-width="{n(w)}" stroke-linejoin="miter"{da}/>')

    def circle(self, cx, cy, r, w=None, fill="none", dash=None, color="#000"):
        w = MM(MM_LW) if w is None else w
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.el.append(f'<circle cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}" fill="{fill}" '
                       f'stroke="{color}" stroke-width="{n(w)}"{da}/>')

    def dot(self, x, y, r=None, color="#000"):
        r = MM(MM_DOT) if r is None else r
        self.el.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{color}"/>')

    def txt(self, x, y, s, anchor="middle", size=None, italic=False, family=SERIF,
            dx=0, dy=0, color="#000", weight="normal"):
        size = MM(MM_FS) if size is None else size
        st = ' font-style="italic"' if italic else ""
        self.el.append(f'<text x="{n(x + dx)}" y="{n(y + dy)}" font-family="{family}" '
                       f'font-size="{n(size)}" text-anchor="{anchor}" fill="{color}" '
                       f'font-weight="{weight}"{st}>{s}</text>')

    def txt_mm(self, x, y, s, dx=0.0, dy=0.0, **kw):
        """dx/dy 用**落纸毫米**给的版本：位移与 k 无关，换比例不用重算。

        工程里 txt() 的 dx/dy 历史上是 u，动了会连带改旧图，所以不合并；
        新脚本一律用这个（B 机那套脚本的位移本来按 mm 调，迁过来直接对上）。
        """
        return self.txt(x, y, s, dx=MM(dx), dy=MM(dy), **kw)

    def vertex(self, x, y, s, anchor="middle", size=None, dx=0, dy=0, color="#000",
               weight="normal"):
        """几何顶点／点名字母：FS Math Type **斜体、不加粗**（MathType 表里归「大写英文」）。

        判据来自 MathType 的样式设定表（2026-12-13 按原表逐行复核）：`粗体` 列八行里
        **只有「向量」一格打勾**，大写英文、小写希腊、大写希腊、数字、函数、符号、变量
        全空。所以顶点只斜；真要粗（画向量）时显式传 weight="bold"，FS Math Type 没有
        粗体文件，靠渲染器合成 font-weight。点坐标里的数字仍走 txt() 的正体。
        """
        return self.txt(x, y, s, anchor=anchor, size=size, italic=True,
                        family=SERIF, dx=dx, dy=dy, color=color, weight=weight)

    def sym(self, x, y, s, **kw):
        """单个／一串**符号**（− ＝ ＞ ≤ ≥ ± × ÷ 括号 等）：PM Extra 正体。

        MathType 样式表「符号」一行的字体就是 PM Extra，且 FS Math Type 根本没有
        U+2212 与 ≤ ≥ 的字形，所以符号不能沿用正文的 SERIF。
        """
        return self.txt(x, y, s, family=SYMBOL, **kw)

    def txtf(self, x, y, parts, anchor="middle", size=None, family=SERIF,
             dx=0, dy=0, color="#000"):
        """混排文字：parts＝[(文字, 是否斜体), ...]，一次成段。

        公式里字母斜体、数字与运算符正体，用整段 italic 会把 3、+、= 也拉斜，
        这在数学卷上是要挑错的。浏览器按每个 tspan 的前进宽度自然排版，
        不用手工量字距。
        """
        size = MM(MM_FS) if size is None else size
        st = "".join(
            f'<tspan font-style="italic">{s}</tspan>' if it else f"<tspan>{s}</tspan>"
            for s, it in parts)
        self.el.append(f'<text x="{n(x + dx)}" y="{n(y + dy)}" font-family="{family}" '
                       f'font-size="{n(size)}" text-anchor="{anchor}" fill="{color}">{st}</text>')

    def rich(self, x, y, parts, anchor="start", size=None, family=SERIF, color="#000",
             dx=0, dy=0):
        """带下标/上标的混排：parts＝[(文字, 是否斜体, 缩放, 基线偏移em[, 前置间距mm[, 字体]])]

        下标写法 parts=[("y",1,1,0),("2",0,.68,.24),("=x+a",...)]，偏移量以 em 计、
        正为下沉；浏览器按 tspan 前进宽度自动接排，不必手工量字距。
        与 txtf 的分工：txtf 只管「字母斜体/数字正体」，rich 再加「大小与高低」。
        第 5 位可选：该段之前先空多少**落纸毫米**——MathType 里关系符（−、＝）左右
        本来就有空隙，直接接排会粘成 `x2−9`（第 8 题实测）。
        第 6 位可选：该段换字体。**符号段传 SYMBOL（PM Extra）**——FS Math Type 里
        没有 U+2212 与 ≤ ≥，写了会掉到系统后备字体，字形与 MathType 输出不一致。
        """
        size = MM(MM_FS) if size is None else size
        # 相邻同属性片段先合并：拆成多个 tspan 会丢掉字对间距（斜体 kx 会粘成一团）
        seg = []
        for p in parts:
            s, it, sc, sh = p[0], p[1], p[2], p[3]
            gap = p[4] if len(p) > 4 else 0.0
            fam = p[5] if len(p) > 5 else family
            if seg and seg[-1][1] == it and abs(seg[-1][2] - sc) < 1e-9 \
                    and abs(seg[-1][3] - sh) < 1e-9 and abs(seg[-1][4] - gap) < 1e-9 \
                    and seg[-1][5] == fam:
                seg[-1][0] += s
            else:
                seg.append([s, it, sc, sh, gap, fam])
        cur = 0.0
        out = []
        for s, it, sc, sh, gap, fam in seg:
            st = ' font-style="italic"' if it else ""
            ff = "" if fam == family else f' font-family="{fam}"'
            d = "" if abs(sh - cur) < 1e-9 else f' dy="{n((sh - cur) * size)}"'
            cur = sh
            gx = "" if abs(gap) < 1e-9 else f' dx="{n(MM(gap))}"'
            fs = "" if abs(sc - 1) < 1e-9 else f' font-size="{n(size * sc)}"'
            out.append(f"<tspan{gx}{d}{fs}{ff}{st}>{s}</tspan>")
        self.el.append(f'<text x="{n(x + dx)}" y="{n(y + dy)}" font-family="{family}" '
                       f'font-size="{n(size)}" text-anchor="{anchor}" fill="{color}">'
                       + "".join(out) + "</text>")

    def arrow(self, tipx, tipy, ang_deg, L=None, W=None, nk=ARROW_NK, color="#000"):
        """实心三角箭头，底边内凹成燕尾。

        L、W 默认取落纸 3.0×2.3mm；nk 是**凹口占箭头长的比例**（不是绝对 u），
        所以换尺寸时凹口自动跟随，不会出现「箭头变大、凹口还是老的」。
        原卷箭头逐行取最左墨迹量得凹口 3~4px / L 21px ＝ 0.19L，加上抗锯齿
        吃掉底角 1~2px，取 0.22。平底正三角（nk=0）在数学卷上是错的。
        """
        L = MM(MM_ARROW_L) if L is None else L
        W = MM(MM_ARROW_W) if W is None else W
        d = nk * L
        a = math.radians(ang_deg)
        ux, uy = math.cos(a), math.sin(a)
        bx, by = tipx - L * ux, tipy - L * uy
        px, py = -uy, ux
        nx, ny = bx + d * ux, by + d * uy      # 凹口顶点
        self.el.append(f'<path d="M {n(tipx)},{n(tipy)} L {n(bx + px * W / 2)},{n(by + py * W / 2)} '
                       f'L {n(nx)},{n(ny)} L {n(bx - px * W / 2)},{n(by - py * W / 2)} Z" '
                       f'fill="{color}"/>')

    def axis(self, x1, y1, x2, y2, w=None, al=None, aw=None, nk=ARROW_NK):
        """带燕尾箭头的坐标轴。

        轴线退到凹口顶点处收住（back = L - 凹口），否则杆子会把凹口填平成三角。
        al/aw 一般不用给，默认按落纸 3.0×2.3mm。
        """
        w = MM(MM_LW) if w is None else w
        ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
        a = math.radians(ang)
        L = MM(MM_ARROW_L) if al is None else al
        back = L * (1 - nk)
        xe, ye = x2 - back * math.cos(a), y2 - back * math.sin(a)
        self.line(x1, y1, xe, ye, w=w)
        self.arrow(x2, y2, ang, L=L, W=MM(MM_ARROW_W) if aw is None else aw, nk=nk)

    def tick(self, x, y, ang_deg=90, L=None, w=None):
        L = MM(MM_TICK) if L is None else L
        w = MM(MM_LW_THIN) if w is None else w
        a = math.radians(ang_deg)
        self.line(x, y, x + L * math.cos(a), y + L * math.sin(a), w=w)

    def rightangle(self, px, py, ax, ay, bx, by, s=None, w=None):
        s = MM(MM_RA) if s is None else s
        w = MM(MM_LW_THIN) if w is None else w
        def u(x, y):
            d = math.hypot(x - px, y - py)
            return (x - px) / d, (y - py) / d
        u1, u2 = u(ax, ay), u(bx, by)
        p1 = (px + s * u1[0], py + s * u1[1])
        p3 = (px + s * u2[0], py + s * u2[1])
        self.path([p1, (p1[0] + s * u2[0], p1[1] + s * u2[1]), p3], w=w)

    def semi(self, cx, cy, ang, L, side):
        """半圆弧：直径从 (cx,cy) 沿 ang 到端点，弧凸向 side(±1)。
        t∈[0,180]：t=0 在直径远端，t=180 在中心；与十字直径线合成风车叶片。"""
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy * side, ux * side
        mx, my = cx + L / 2 * ux, cy + L / 2 * uy
        pts = []
        for k in range(17):
            t = math.radians(180 * k / 16)
            pts.append((mx + (L / 2) * (math.cos(t) * ux + math.sin(t) * nx),
                        my + (L / 2) * (math.cos(t) * uy + math.sin(t) * ny)))
        self.path(pts)

    def svg(self):
        """输出带物理尺寸的 SVG：width/height 写 mm，viewBox 仍是 u。

        这样文件本身就带落纸尺寸，谁打开、进 Word、转 PDF 都是这个值，
        不再依赖外部缩放表（PNG 的物理尺寸只能靠 dpi 指定，文件本身没有）。
        """
        mmw, mmh = self.w * KM[0], self.h * KM[0]
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(mmw)}mm" '
                f'height="{n(mmh)}mm" viewBox="0 0 {n(self.w)} {n(self.h)}">'
                + "".join(self.el) + "</svg>")

    def save(self, path):
        """兼容 B 版脚本写法 f.save(path)：写到指定路径（目录自动建）。
        工程里原有的等价写法是模块级 figlib.save(f, name)，两者产物相同。"""
        d = os.path.dirname(os.path.abspath(path))
        os.makedirs(d, exist_ok=True)
        open(path, "w", encoding="utf-8").write(pad_svg(self.svg()))
        return path

PAD_MM = 0.5    # 输出画布四周留白（落纸毫米）；旧值是 16u≈4.2mm，一半版面被白边吃掉


def label(fig, x, y, s, ang_deg, gap=1.5, size_mm=None, italic=True, anchor="middle"):
    """把一个字母放在 (x,y) 的 ang 方向、离点 gap 毫米处（§10.3 的手算替代）。

    以前每题的字母 dx/dy 都是在渲染图上来回试出来的，换比例、换字体就得重试，
    这就是反复返工的根源。这里直接把「字形包围盒到线的最短距离」算出来：
    沿 ang 方向推出去，直到盒子的最近边正好离点 gap 毫米，再把基线倒推回去。
    口径与 check_text_bounds / figcheck 一致（同一张 Times 字宽表）。

    ang：0=右、90=下（SVG 的 y 向下），负角向上。
    """
    if SPEC_TOOLS not in sys.path:
        sys.path.append(SPEC_TOOLS)
    import check_text_bounds as CB       # 字宽表唯一源在规范库 tools，不复制副本

    size = MM(MM_FS if size_mm is None else size_mm)
    w, up, dn = CB.text_box(s, size)     # 相对基线
    if anchor == "start":
        left, right = 0.0, w
    elif anchor == "end":
        left, right = -w, 0.0
    else:
        left, right = -w / 2.0, w / 2.0
    top, bot = -up, dn
    hw, hh = (right - left) / 2.0, (up + dn) / 2.0
    ox, oy = (left + right) / 2.0, (top + bot) / 2.0

    a = math.radians(ang_deg)
    ux, uy = math.cos(a), math.sin(a)
    need = MM(gap)

    def box_gap(t):
        """盒心推到 t 时，盒子到本图所有线段的**最短**距离（u）。"""
        cx, cy = x + ux * t, y + uy * t
        best = 1e9
        for x1, y1, x2, y2 in fig.segs:
            vx, vy = x2 - x1, y2 - y1
            L2 = vx * vx + vy * vy
            k = 0.0 if L2 == 0 else max(0.0, min(1.0, ((cx - x1) * vx + (cy - y1) * vy) / L2))
            qx, qy = x1 + k * vx, y1 + k * vy          # 线段上最近点
            dx, dy = abs(qx - cx) - hw, abs(qy - cy) - hh
            best = min(best, math.hypot(max(0.0, dx), max(0.0, dy)))
        return best

    t = 0.0
    while t < MM(14.0) and box_gap(t) < need:       # 最多推到离点 14mm
        t += MM(0.05)
    cx, cy = x + ux * t, y + uy * t        # 盒心
    fig.txt(cx - ox, cy - oy, s, anchor=anchor, size=size, italic=italic)
    return (cx, cy, t)


def pad_svg(s, pad=None):
    """把整幅图（含背景）向外扩 pad，并把所有坐标同步平移 pad。

    v2.4 修：原写法把根节点上的 mm 值当成 u 再乘一次 KM，k 越大幅面越离谱
    （k=5.6 时 29mm 的图被写成 160mm）。现在根节点按 mm 加 pad、viewBox 再折回 u。
    """
    pad_u = MM(PAD_MM) if pad is None else pad
    pad_mm = pad_u * KM[0]

    def root(m):
        w_mm, h_mm = float(m.group(1)) + 2 * pad_mm, float(m.group(2)) + 2 * pad_mm
        return (f'width="{n(w_mm)}mm" height="{n(h_mm)}mm" '
                f'viewBox="0 0 {n(w_mm / KM[0])} {n(h_mm / KM[0])}"')
    s = re.sub(r'width="([\d.]+)mm" height="([\d.]+)mm" viewBox="[^"]*"', root, s, count=1)

    def rect(m):
        w, h = float(m.group(1)) + 2 * pad_u, float(m.group(2)) + 2 * pad_u
        return f'<rect width="{n(w)}" height="{n(h)}" fill="#ffffff"/>'
    s = re.sub(r'<rect width="([\d.]+)" height="([\d.]+)" fill="#ffffff"\s*/>', rect, s, count=1)

    s = re.sub(r'\b(x1|y1|x2|y2|cx|cy|x|y)="(-?[\d.]+)"',
               lambda m: f'{m.group(1)}="{n(float(m.group(2)) + pad_u)}"', s)

    def pathd(m):
        d = re.sub(r'(-?[\d.]+),(-?[\d.]+)',
                   lambda q: f'{n(float(q.group(1)) + pad_u)},{n(float(q.group(2)) + pad_u)}',
                   m.group(1))
        return f'd="{d}"'
    s = re.sub(r'd="([^"]*)"', pathd, s)
    return s


def save(fig, name):
    os.makedirs(BASE, exist_ok=True)
    p = os.path.join(BASE, name + ".svg")
    open(p, "w", encoding="utf-8").write(pad_svg(fig.svg()))
    return p


def smooth(pts, n=8):
    """Catmull–Rom 过点的平滑加密，只在点列上做插值，不改点本身。

    曲线是按原卷量出来的若干锚点，直接连折线会有肉眼可见的棱角；
    这里每段插 n 个点，端点用镜像延长，保证过点且切线连续（§20 量完再画）。
    """
    if len(pts) < 3:
        return list(pts)
    p = list(pts)
    p = [(2 * p[0][0] - p[1][0], 2 * p[0][1] - p[1][1])] + p + \
        [(2 * p[-1][0] - p[-2][0], 2 * p[-1][1] - p[-2][1])]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(tuple(pts[-1]))
    return out
