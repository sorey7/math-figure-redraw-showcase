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

# ===================== 字体硬性自检（规范 §10.0 绝对命令）=====================
# 图内每个字的字体必须取自 MathType 样式表，斜体/粗体逐行照表，中文必须宋体。
# 缺字体时**不许用后备字体凑图**：直接报错，装好字体再出图。
FONT_REQUIRED = {
    "FS Math Type（正体）": ("MixMath.ttf",),
    "FS Math Type（斜体）": ("MixMathItalic.ttf",),
    "PM Extra（符号）":     ("PmExtra.ttf",),
    "SimSun（中文）":       ("simsun.ttc", "simsun.ttf"),
}
_FONT_DIRS = [
    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
]
_font_checked = [False]


class FontMissingError(RuntimeError):
    pass


def font_report():
    """返回 {字体名: 命中的文件绝对路径}；缺的值为 None。"""
    rep = {}
    for name, cands in FONT_REQUIRED.items():
        hit = None
        for fn in cands:
            for d in _FONT_DIRS:
                if not d:
                    continue
                p = os.path.join(d, fn)
                if os.path.isfile(p):
                    hit = p
                    break
            if hit:
                break
        rep[name] = hit
    return rep


def require_fonts(raise_error=True):
    """出图前的强制自检。缺任何一个就抛 FontMissingError 并给安装指引。

    Fig() 首次实例化时自动调用一次；也可在脚本开头手动调 require_fonts()。
    """
    rep = font_report()
    missing = [k for k, v in rep.items() if not v]
    if not missing:
        return rep
    lines = ["缺少出图必需字体，拒绝出图（规范 §10.0）："]
    for k in missing:
        lines.append("  x %s -- 需要文件 %s" % (k, " / ".join(FONT_REQUIRED[k])))
    lines.append("")
    lines.append("装好、复检通过后才许出图：") 
    lines.append("  * FS Math Type / PM Extra：取自 MathType 安装包 <MathType>\\Fonts\\TrueType\\ "
                 "    下的 MixMath.ttf、MixMathItalic.ttf、PmExtra.ttf，复制到 C:\\Windows\\Fonts；")
    lines.append("  * SimSun（宋体）：Windows 自带 simsun.ttc，确认已启用。")
    lines.append("  * 装完重跑脚本，require_fonts() 会自动复检。")
    raise FontMissingError("\n".join(lines))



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

# ===== 2026-12-14 规则审计补齐：这些量此前散在各 qNN.py 里手写 =====
# 病根：§23.3 声称「唯一源」，实际只覆盖了 9 项，另外 16 项没有任何常量，
# 于是每道统计题/数轴题/尺寸题都在脚本里重新敲一遍 1.02、2.5、0.75……
# 敲错一次就是一轮返工。以下每项后注 §号，与 §23.3／§5／§26.9 逐项对齐。
MM_GRID      = 0.24    # 网格线线宽（颜色固定 #BBB，§23.3）
MM_CELL      = 5.00    # 方格纸一格边长（§4.15.1 定值，2026-12-14 徐老师定：
                       #   「以后这种 10 格乘 10 格的虚线框网格，都像现在这个大小固定下来」，
                       #   随即把 4.94 改成整数 5.00，并选「不分格数、格子一律这个大小」）。
                       #   来历：3.70 的 "−5" advance 3.937 + 1.0 余量，取整到 5.00，
                       #   数字在格里各留 0.53。10×10 → 墨迹 50.0 见方，出图 61.8×60.4。
MM_CELL_N    = 10      # 上面那条定值对应的格数（10×10）；格数变了只改 n，u 不动
MM_SHADE_LW  = 0.16    # 旧版阴影 45° 斜线线宽（2026-12-15 起废止，仅 hatch() 旧图兼容）
MM_SHADE_GAP = 1.6     # 旧版阴影 45° 斜线垂直间距（废止；新图用 shade() 浅灰 #D9D9D9 平涂）
MM_HOLE      = 0.75    # 空心圈**外径**（描边走 MM_LW_THIN，§23.3）
MM_EQ        = 1.3     # 等长划长
MM_EQ_OFF    = 0.5     # 等长划距边
MM_ARC       = 3.2     # 角弧常用半径
MM_ARC_MIN   = 2.6     # 角弧半径下限（小角也不许更小）
MM_ARC_MAX   = 4.8     # 角弧半径上限
MM_AW_DIM_L  = 2.5     # 尺寸标注箭头（比坐标轴小一档，§23.3／§9.7）
MM_AW_DIM_W  = 1.25
MM_AW_FLOW_L = 2.6     # 流程图／程序框图连线箭头（§26.9）
MM_AW_FLOW_W = 1.4
MM_DIM_PEG   = 0.8     # 尺寸界线越过标注线的短竖（§23.3；出图包旧写 1.0，已按本表统一）
MM_DIM_TXT   = 1.1     # 尺寸数字到标注线（横向在上、竖向断开）
MM_GAP_CURVE = 1.3     # 标注到曲线的最小间隙（§10.3）
MM_GAP_SEG   = 1.1     # 标注到线段／已知点
MM_GAP_AXIS  = 0.84    # 标注到坐标轴
MM_GAP_TXT   = 0.5     # 标注与标注之间
MM_JOINT_GAP = 0.3     # 承载结构的缝宽下限（§19.3）
# 数轴专用四量：§5 自成一套，**故意不进 §23.3**，也不与坐标系的 0.7／0.55／0.75 互借
MM_NL_TICK   = 1.02    # 刻度短线（朝上）
MM_NL_LINE   = 0.3     # 解集折线
MM_NL_DOT    = 1.2     # 端点实心点直径（＝4 倍线宽）
MM_NL_HOLE   = 1.5     # 端点空心圈外径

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


class Gate:
    """几何闸门：把「能算出来的错」在出图时拦住，不让肉眼当验收器。

    2026-12-14 复盘出来的账：第 7 题（踏板不等大、地面斜线不等距）、
    第 14 题（直角标记尺寸）、第 16 题（箭头与杆脱节两轮），九次返工里
    七次是能用数字判的。判据写在纸上靠人记，就一定会漏；写成断言，画完
    自动跑，漏不掉。

    分工（不许再造第三套检查器）：
      * 字 ↔ 线、字 ↔ 图幅、打点清单 —— figcheck.py（已支持 tspan、有 waive 白名单）
      * 共线／等长／等距／点在内／箭头挂杆 —— 本类
    """

    def __init__(self, fig):
        self.fig = fig
        self.segs = []        # (x1,y1,x2,y2,w)
        self.arrows = []      # (tipx,tipy,ang,L,nk)
        self.polys = []       # (pts, closed)  只收有填充面的
        self.marks = []       # (x,y,r)
        self.rows = []        # (名称, 通过, 说明)
        self.skip = set()

    # ---------------- 登记（图元自动调用，脚本不用管） ----------------
    def seg(self, x1, y1, x2, y2, w):
        self.segs.append((x1, y1, x2, y2, w))

    def arrow(self, tipx, tipy, ang, L, nk):
        self.arrows.append((tipx, tipy, ang, L, nk))

    def poly(self, pts, closed, fill):
        if fill and str(fill).lower() != "none":
            self.polys.append((list(pts), closed))

    def mark(self, x, y, r=0.0):
        self.marks.append((x, y, r))

    # ---------------- 小工具 ----------------
    def mm(self, v):
        """u → 落纸毫米。阈值一律按毫米给，换 k 不用改断言。"""
        return v * KM[0]

    def _add(self, name, ok, detail=""):
        self.rows.append((name, bool(ok), detail))
        return ok

    @staticmethod
    def _pl(px, py, ax, ay, bx, by):
        """点到直线 AB 的距离。"""
        vx, vy = bx - ax, by - ay
        L = math.hypot(vx, vy)
        if L < 1e-12:
            return math.hypot(px - ax, py - ay)
        return abs((px - ax) * vy - (py - ay) * vx) / L

    @staticmethod
    def _pt_seg(px, py, ax, ay, bx, by):
        vx, vy = bx - ax, by - ay
        L2 = vx * vx + vy * vy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
        return math.hypot(px - (ax + t * vx), py - (ay + t * vy))

    @staticmethod
    def _in_poly(px, py, pts):
        """射线法。边界上算在内部。"""
        n, inside = len(pts), False
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if Gate._pt_seg(px, py, x1, y1, x2, y2) < 1e-9:
                return True
            if (y1 > py) != (y2 > py):
                xin = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
                if px < xin:
                    inside = not inside
        return inside

    # ---------------- 断言（脚本里显式调用） ----------------
    def collinear(self, name, pts, tol=0.08):
        """pts 全部共线（第 16 题的箭头轴＝杆、第 14 题的角平分线都靠这条）。"""
        if len(pts) < 3:
            return True
        (ax, ay), (bx, by) = pts[0], pts[1]
        d = max(self._pl(px, py, ax, ay, bx, by) for px, py in pts[2:])
        return self._add(name, self.mm(d) <= tol,
                         f"最远偏轴 {self.mm(d):.3f}mm（上限 {tol}mm）")

    def equal(self, name, a, b, tol=0.10):
        """两段等长（第 7 题两只踏板）。a、b 都是 ((x1,y1),(x2,y2))。"""
        la = math.hypot(a[1][0] - a[0][0], a[1][1] - a[0][1])
        lb = math.hypot(b[1][0] - b[0][0], b[1][1] - b[0][1])
        return self._add(name, self.mm(abs(la - lb)) <= tol,
                         f"两段差 {self.mm(abs(la - lb)):.3f}mm（上限 {tol}mm）")

    def even(self, name, segs, tol=0.10, ang_tol=1.0):
        """一组线段等长且同向（第 7 题地面那一排短斜线）。"""
        if not segs:
            return True
        lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs]
        angs = [math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0 for a, b in segs]
        dl = self.mm(max(lens) - min(lens))
        da = max(angs) - min(angs)
        da = min(da, 180.0 - da)
        return self._add(name, dl <= tol and da <= ang_tol,
                         f"长短差 {dl:.3f}mm（≤{tol}）、方向差 {da:.2f}°（≤{ang_tol}°）")

    def spaced(self, name, pts, along=(1.0, 0.0), tol=0.10):
        """一列点在 along 方向上的相邻间距相等（第 7 题的地面斜线）。"""
        ux, uy = along
        n = math.hypot(ux, uy) or 1.0
        proj = sorted((x * ux + y * uy) / n for x, y in pts)
        gaps = [b - a for a, b in zip(proj, proj[1:])]
        if not gaps:
            return True
        d = self.mm(max(gaps) - min(gaps))
        return self._add(name, d <= tol,
                         f"间距差 {d:.3f}mm（上限 {tol}mm；实测 "
                         + "、".join(f"{self.mm(g):.2f}" for g in gaps) + "）")

    def inside(self, name, pt, poly):
        """点（箭头尖、字盒中心、圆心）落在某个封闭区域里（第 16 题 S1 引线尖）。"""
        return self._add(name, self._in_poly(pt[0], pt[1], poly), "应在区域内")

    def outside(self, name, pt, poly):
        return self._add(name, not self._in_poly(pt[0], pt[1], poly), "应在区域外")

    # ---------------- 自动项（不需要脚本调用） ----------------
    def arrow_shaft(self):
        """每个箭头的杆必须与箭头同轴，且**杆端落在凹口顶点**。

        这是徐老师连提三轮的那条：不要把箭头和箭杆分开做，箭头的对称轴与
        箭杆共线，箭杆的一端是箭头的内凹点。旧写法「杆画到尖端、箭头盖上去」
        凹点也在线上、但杆端越过凹口 2.5mm，肉眼一眼看出脱节——这里就是拦它。
        """
        if "arrow_shaft" in self.skip:
            return
        for i, (tipx, tipy, ang, L, nk) in enumerate(self.arrows, 1):
            a = math.radians(ang)
            ux, uy = math.cos(a), math.sin(a)
            nx, ny = tipx - L * (1 - nk) * ux, tipy - L * (1 - nk) * uy   # 凹口顶点
            ok, best = False, 9e9
            for x1, y1, x2, y2, w in self.segs:
                dx, dy = x2 - x1, y2 - y1
                ln = math.hypot(dx, dy)
                if ln < 1e-9 or abs(dx * uy - dy * ux) / ln > 0.021:      # 1.2° 内算同轴
                    continue
                d = min(math.hypot(x1 - nx, y1 - ny), math.hypot(x2 - nx, y2 - ny))
                best = min(best, d)
                if d <= 0.03 / KM[0]:            # 0.03mm 换成 u
                    ok = True
                    break
            self._add(f"箭头#{i} 杆端落在凹口", ok,
                      f"杆端到凹口 {self.mm(best):.3f}mm（要求 ≤0.03mm 且与箭头同轴）")

    # ---------------- 汇总 ----------------
    def report(self, verbose=True):
        self.arrow_shaft()
        bad = [r for r in self.rows if not r[1]]
        if verbose:
            if not self.rows:
                print("── 几何闸门：本题一条断言都没写（该补：等长／等距／共线／点在内）")
            else:
                print(f"── 几何闸门：{len(self.rows)} 项 / 通过 {len(self.rows) - len(bad)} / "
                      f"失败 {len(bad)}")
                for name, ok, detail in bad:
                    print(f"   ✗ {name}：{detail}")
        try:
            self.fig.gate_bad = len(bad)
        except Exception:
            pass
        return not bad


class Fig:
    def __init__(self, w, h, bg=True, k=None):
        # 规范 §10.0 硬性命令：字体不全不许出图。只在本进程里查一次。
        if not _font_checked[0]:
            require_fonts()
            _font_checked[0] = True
        if k is not None:          # 兼容 B 版脚本写法 Fig(w, h, k=K)
            set_k(k)
        self.w, self.h = w, h
        self.el = []
        self.segs = []             # 本图所有线段（u），label() 用它算字母间隙
        self.gate = Gate(self)     # 几何闸门：图元自动登记，save() 时自检
        self.gate_bad = 0
        if bg:
            self.el.append(f'<rect width="{n(w)}" height="{n(h)}" fill="#ffffff"/>')

    def line(self, x1, y1, x2, y2, w=None, dash=None, color="#000"):
        w = MM(MM_LW) if w is None else w
        if callable(dash):
            dash = dash()
        self.segs.append((x1, y1, x2, y2))
        self.gate.seg(x1, y1, x2, y2, w)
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
            self.gate.seg(x1, y1, x2, y2, w)
        self.gate.poly(pts, close, fill)
        self.el.append(f'<path d="{d}" fill="{fill}" stroke="{color}" '
                       f'stroke-width="{n(w)}" stroke-linejoin="miter"{da}/>')

    def circle(self, cx, cy, r, w=None, fill="none", dash=None, color="#000"):
        w = MM(MM_LW) if w is None else w
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.gate.mark(cx, cy, r)
        self.el.append(f'<circle cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}" fill="{fill}" '
                       f'stroke="{color}" stroke-width="{n(w)}"{da}/>')

    def dot(self, x, y, r=None, color="#000"):
        r = MM(MM_DOT) if r is None else r
        self.gate.mark(x, y, r)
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
        self.gate.arrow(tipx, tipy, ang_deg, L, nk)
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

    def rightangle(self, px, py, ax, ay, bx, by):
        """直角标记（§9.3）：边长 MM_RA=1.85mm、线宽 MM_LW_THIN=0.18mm，纸面绝对值。

        2026-12-16：**不再接受 s／w 参数**（删了，不是改默认）。B25 起四次手写
        字面量（1.0／1.5／2.1／1.1）都是从这个 s=None 的旋钮漏进来的；留着旋钮
        就一定会有人填。违规现在写不出来：传 s= 直接 TypeError。"""
        s = MM(MM_RA)
        w = MM(MM_LW_THIN)
        def u(x, y):
            d = math.hypot(x - px, y - py)
            return (x - px) / d, (y - py) / d
        u1, u2 = u(ax, ay), u(bx, by)
        p1 = (px + s * u1[0], py + s * u1[1])
        p3 = (px + s * u2[0], py + s * u2[1])
        self.path([p1, (p1[0] + s * u2[0], p1[1] + s * u2[1]), p3], w=w)

    def shade(self, pts, color="#D9D9D9", w=None):
        """阴影：浅灰实色平涂（v2.18 §9.6，2026-12-15 徐老师定「阴影不要斜线要灰色」）。
        pts 为闭合区域多边形顶点（u）；不描边，不压轮廓线/字母/刻度。"""
        w = MM(0.02) if w is None else w
        self.path(pts, close=True, fill=color, color=color, w=w)

    def hatch(self, pts, gap=None, w=None, ang=45.0, color="#000"):
        """【已废止，仅旧图兼容】旧版 45° 斜线阴影。

        2026-12-15 徐老师定「阴影不要斜线要灰色」，新图一律用 self.shade(pts)
        浅灰实色平涂（#D9D9D9，§9.6）。本方法只为已验收旧图重放保留，不再用于新题。
        pts 传多边形顶点（u），凸凹都行（按与线族交点的最外两点连线）。
        """
        gap = MM(MM_SHADE_GAP) if gap is None else gap
        w = MM(MM_SHADE_LW) if w is None else w
        a = math.radians(ang)
        dx, dy = math.cos(a), math.sin(a)
        nx, ny = -dy, dx                       # 法向
        proj = [p[0] * nx + p[1] * ny for p in pts]
        lo, hi = min(proj), max(proj)
        if hi - lo < gap * 0.5:
            return
        cnt = max(1, int((hi - lo) / gap))
        start = lo + ((hi - lo) - cnt * gap) / 2.0
        m = len(pts)
        for i in range(cnt + 1):
            c = start + i * gap
            hits = []
            for j in range(m):
                x1, y1 = pts[j]
                x2, y2 = pts[(j + 1) % m]
                d1, d2 = x1 * nx + y1 * ny - c, x2 * nx + y2 * ny - c
                if abs(d2 - d1) < 1e-12:
                    continue
                t = -d1 / (d2 - d1)
                if -1e-9 <= t <= 1 + 1e-9:
                    hits.append((x1 + t * (x2 - x1), y1 + t * (y2 - y1)))
            if len(hits) >= 2:
                hits.sort(key=lambda p: p[0] * dx + p[1] * dy)
                self.line(hits[0][0], hits[0][1], hits[-1][0], hits[-1][1], w=w, color=color)

    def hole(self, cx, cy, d=None, w=None, color="#000"):
        """空心圈：外径默认 0.75mm（§23.3），描边 0.18mm。

        以前每题手写 `circle(r=MM(0.375))`，半径／外径混着用，圈时大时小。
        """
        d = MM(MM_HOLE) if d is None else d
        w = MM(MM_LW_THIN) if w is None else w
        self.circle(cx, cy, d / 2 - w / 2, w=w, fill="#ffffff", color=color)

    def eqmark(self, x1, y1, x2, y2, n=1, side=1, w=None):
        """等长划：在线段中点画 n 道垂直短划，跨过线段（§23.3 长 1.3、距边 0.5）。

        判据：两段等长只靠「看起来一样长」不成立，必须打划；划垂直于被标线段，
        侧别由 side=±1 定，多道时沿线段等距排开。
        """
        w = MM(MM_LW_THIN) if w is None else w
        L = MM(MM_EQ)
        ux, uy = x2 - x1, y2 - y1
        ln = math.hypot(ux, uy) or 1.0
        ux, uy = ux / ln, uy / ln
        nx, ny = -uy * side, ux * side
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        step = MM(MM_EQ_OFF) * 1.6 if n > 1 else 0.0
        for i in range(n):
            o = (i - (n - 1) / 2.0) * step
            cx, cy = mx + ux * o, my + uy * o
            self.line(cx - nx * L / 2, cy - ny * L / 2,
                      cx + nx * L / 2, cy + ny * L / 2, w=w)

    def arc(self, px, py, ax, ay, bx, by, r=None, w=None, seg=24):
        """角弧：以 (px,py) 为心、半径 r，从 PA 方向扫到 PB 方向。

        **用折线逼近，不用 SVG 的 `A` 命令**（§18.9／§24⑤）：两端点＋半径会解出
        两个圆心，Edge 常选中另一个，整条弧翻到图形外面。半径默认 3.2mm，
        小角也不许小于 2.6mm（§23.3）。
        """
        r = MM(MM_ARC) if r is None else r
        w = MM(MM_LW_THIN) if w is None else w
        r = max(r, MM(MM_ARC_MIN))
        r = min(r, MM(MM_ARC_MAX))
        a1 = math.atan2(ay - py, ax - px)
        a2 = math.atan2(by - py, bx - px)
        d = a2 - a1
        while d > math.pi:
            d -= 2 * math.pi
        while d < -math.pi:
            d += 2 * math.pi
        pts = [(px + r * math.cos(a1 + d * i / seg),
                py + r * math.sin(a1 + d * i / seg)) for i in range(seg + 1)]
        self.path(pts, w=w)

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
        工程里原有的等价写法是模块级 figlib.save(f, name)，两者产物相同。
        出图前先跑几何闸门，结论打到 stdout；不合格不拦写盘，但会标红。"""
        self.gate.report()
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
    fig.gate.report()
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
