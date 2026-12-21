# 脚本接口口径（动代码前先读这一页）

只讲接口怎么对，不讲怎么画。画法在 `references\中学数学配图规范-v2.4-2026-12-12.md`。

## 0 全流程四条命令

```powershell
python "<包目录>\scripts\ingest.py" "D:\卷子\某卷.pdf"      # 进门，打印工作区
python tools\newq.py 5                                      # 生成 tools\q05.py 骨架
python tools\run.py 5                                       # 画 → 渲染 → 两关
python tools\publish.py --paper "<卷名>"                     # 落桌面
```

前一条在工作区外跑（它就是建工作区的），后三条在工作区根下跑。

## 1 坐标系：SVG 口径，y 向下

`figlib` 的坐标原点在左上、y 越大越靠下。数学题按 y 向上的习惯算点位会整张翻转。
点位映射只翻一次，顶点落了画布就不要再过映射。

## 2 比例尺 k：mm 每单位

```python
F.set_k(K)                 # K = 25.4/300，即「1u = 原卷 1 像素」
MM(0.25)                   # 0.25mm 对应多少 u
```

脚本里不写裸 u。改 k 只改图幅，不改线宽与字号。

## 3 文字

```python
fig.txt_mm(x, y, "A", dx=0.8, dy=-1.2)   # dx/dy 单位毫米；y 是基线
fig.txtf([("A", 1), ("(2,3)", 0)])       # 字母斜体＋数字正体混排
```

## 4 字母位置：用 `label()`，不要手调

```python
F.label(fig, *A2, "A", -90)          # 朝某方向推到「盒到所有线 ≥1.5mm」
```

- **先画完线再放字母**（它只避已经画过的线段）。
- 默认 gap 1.5mm；规范 1.1 达标、0.5 硬底线。

## 5 落纸

```python
fig.save("figs/final/q05.svg")       # 一题多图：q05-1.svg、q05-2.svg
```

`pad_svg()` 四周加 0.5mm 白边并平移坐标；根节点的 mm 只在这换算一次。

## 6 渲染

`emit_mm` 用 headless Edge 按 mm 尺寸出 300dpi PNG，png 像素数 = u 数。窗口有 640×480 下限。

交付用的 PNG 由 `svg2png.py` 从**落盘的 SVG** 再转一次（保证与交付的 SVG 完全同源）：

```powershell
python "<包目录>\scripts\svg2png.py" 图.svg                  # 同名 .png
python "<包目录>\scripts\svg2png.py" <目录> --out <目录>     # 批量
```

像素 = `width_mm ÷ 25.4 × 300`；宽高比与 SVG 差 >0.5% 直接报错。

## 7 自检两道关

```powershell
python "<包目录>\scripts\check_text_bounds.py" figs\final   # 硬越界必须 0
python tools\figcheck.py figs\final                          # 压线必须 0 处
```

目录级运行才看得到「扫了 N 个文件」，N 要和 `figs\final` 里的 SVG 数一致。

## 8 发布

```powershell
python tools\publish.py --paper "某卷" --dry   # 先看清单
python tools\publish.py --paper "某卷"         # 落桌面
```

`q05.svg → SVG\第5题配图.svg ＋ PNG\第5题配图.png`；`q05-1.svg → …（1）.svg∕.png`。
PNG 由刚落盘的 SVG 当场转出，不重新画。同一题两种命名并存会报错跳过，先改名再跑。
目标文件夹已存在只更新同名，不删旧件，末尾报「SVG 新增／覆盖，PNG 新增／覆盖」。

## 9 换卷要改的地方

| 文件 | 改什么 |
|---|---|
| `tools\make_orig.py` | `CROPS`（题号→页号＋裁切框 pt），框值用 `overview.py` 量的 bbox |
| `tools\newq.py` | 不改；骨架参数在生成的 `qNN.py` 里调 |
| `tools\qNN.py` | 每题一份，几何与字母 |
| `tools\list_figs.py` | 不改；卷名读 `out\卷名.txt` |

`figlib.py`／`emit_mm.py`／`figcheck.py`／`check_text_bounds.py`／`spec_path.py`／`publish.py`／
`ingest.py` 是纯工具，换卷不动。

## 10 文件清单

| 文件 | 作用 |
|---|---|
| `ingest.py` | 整卷进门：pdf→300dpi 页图、docx→段落与内嵌图、md／图片归档；建工作区 |
| `extract_paper.py` | docx 抽正文＋内嵌图＋每图落纸尺寸 |
| `list_figs.py` | 出 `out\配图清单.md`（哪几道题带图、逐题进度） |
| `overview.py` | 逐页量图 bbox 与题号行位置，用来写 `CROPS` |
| `make_orig.py` | 按 `CROPS` 从 PDF 裁原卷配图，落 `figs\orig\qNN.png` |
| `seg.py` | 按列空白切子图并放大（一题多图量块宽） |
| `newq.py` | 生成 `tools\qNN.py` 骨架 |
| `figlib.py` | 图元库：`Fig`、`MM`、线／弧／箭头／刻度／直角／点／文字、`label`、`pad_svg` |
| `emit_mm.py` | 出口：紧裁、写 mm 头、出 300dpi PNG、记 `sizes_mm.json` |
| `figcheck.py` | 字母间隙与打点自检（1.1／1.0／0.5 三档） |
| `verify_data.py` | 读数类图的统计量反解关：读数表 JSON → 五项统计量逐项比对，退出码 0 才算过；`-v` 自动反解定位错处 |
| `check_text_bounds.py` | 文字盒越界（硬越界必须 0） |
| `spec_path.py` | 定位判据脚本（包内优先，其次规范库，不写死路径） |
| `run.py` | 一题一条命令：画 → 两关 → 「可发布」 |
| `publish.py` | 落桌面：`题目配图-<卷名>\第N题配图.svg` |
| `dump_svg.py` | 摊平 svg 的线与文字坐标（定位压线用） |
