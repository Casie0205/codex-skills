# Standard Plotting Specification

> Status: active | Updated: 2026-12-24 | Target: CPython 3.11+ / Matplotlib 3.8+ (optional Scilab 2024.1.0 / 2027.0.0)
>
> This file is the single source of truth for every numeric limit. `SKILL.md`
> states the rules; this file states the values; `scripts/figure_core.py` is the
> only implementation. When a value changes, change it here and in the code, not
> in prose elsewhere.

## 目录

- [1. 适用范围](#1-适用范围)
- [2. 依赖](#2-依赖)
- [3. 图形尺寸与边距](#3-图形尺寸与边距)
- [4. 字体与样式](#4-字体与样式)
  - [4.1 颜色与线型：方案着色、类别定线型](#41-颜色与线型方案着色类别定线型)
- [5. 子图布局与坐标标题](#5-子图布局与坐标标题)
- [6. 图例](#6-图例)
- [7. 输出合约](#7-输出合约)
- [8. 验证](#8-验证)
- [9. 禁止模式](#9-禁止模式)

## 1. 适用范围

该规范是默认绘图的统一标准，适用于报告、论文、分析、诊断、对比图和阶段性
总结。只有用户明确指定其他视觉系统时才切换。每张图只回答一个视觉问题；多个
不相关主题应分别生成独立图片。文件名和目录负责标识图件内容，图内不添加标题。

与具体项目绑定的数据前置处理（例如 NavPlot 的经纬高转换）不在本规范内，见
[domain-data-prep.md](domain-data-prep.md)。

## 2. 依赖

```python
import matplotlib
matplotlib.use("Agg")          # 必须在导入 pyplot 之前

import matplotlib.pyplot as plt
import numpy as np
```

`figure_core.configure_style()` 统一写入全部 `rcParams`，并由 `create_figure()`
自动调用。不要在绘图脚本里另设字体或字号，否则会出现两套互相覆盖的样式。

### 可选依赖：Scilab 交互图输出

`save_figure()` 在 Matplotlib 的 SVG/PNG 之外，**默认不生成** Scilab 影子图；
只有显式启用（`scilab=True` 或 `STANDARD_PLOTTING_SCILAB=1`）时才生成一套
Scilab 可交互图（见 §7 输出合约）。生成需要本机安装 **Scilab 2024.1.0 或
2027.0.0**（`WScilex-cli.exe`，两版均已验证）。查找顺序：

1. 环境变量 `SCILAB_BIN`、`SCILAB_EXE` 或 `STANDARD_PLOTTING_SCILAB_BIN` 指向的
   `WScilex-cli.exe`；
2. 默认安装路径 `C:\Program Files\scilab-2027.0.0\bin\WScilex-cli.exe`、
   `C:\Program Files\scilab-2024.1.0\bin\WScilex-cli.exe`（以及对应的
   `Program Files (x86)`）；
3. `Program Files` / `Program Files (x86)` 下任意 `scilab-*\bin\WScilex-cli.exe`，
   按版本号从新到旧取第一个；
4. `PATH` 中的 `WScilex-cli`。

开关优先级：`save_figure(..., scilab=True/False)` > 环境变量
`STANDARD_PLOTTING_SCILAB=1/0` > **默认关闭**。未显式启用时，即使本机装有
Scilab，`save_figure()` 也只输出 PNG/SVG，不检查也不调用 Scilab。显式启用后，
Scilab 侧车面向数据绘图（坐标轴、折线、scatter、span、图例、文本）；示意图
（任一可见子图 `set_axis_off()` 或所有边框隐藏、含 `Annotation`、非
`Rectangle` 的 Patch 如箭头/多边形/圆、非 `PathCollection` 的 Collection 如
`fill_between`，或图级绘图 artist）在旧版本中默认跳过，显式 `scilab=True` 或
`STANDARD_PLOTTING_SCILAB=1` 时仍会尝试导出；判定在
`scilab_translate.is_schematic_figure(fig)`。
显式启用时图形窗口使用 **`visible='on'`**（可见窗口）；Windows 下只隐藏命令行
控制台，不隐藏 Scilab 图形窗。生成的 `.scg` 直接以可见图形保存。
未显式启用时不会调用 Scilab，原 SVG/PNG 输出不受影响。
Scilab 渲染失败会抛出 `ScilabRenderError`（含退出码与日志尾部），显式
`scilab=True` 或 `STANDARD_PLOTTING_SCILAB=1` 但找不到程序时抛出
`ScilabNotFoundError`。

## 3. 图形尺寸与边距

A4 宽度 210 mm，图片宽度固定为其 `2/3`：

```text
figure width = 140 mm = 5.5118 in
```

| 参数 | 值 | 含义 |
| --- | --- | --- |
| `FIGURE_WIDTH_IN` | `5.5118 in` | 固定宽度，对应 140 mm |
| `PANEL_HEIGHT_IN` | `1.62 in` | 每个子图的目标高度 |
| `TOP_MARGIN_IN` | `0.45 in` | 顶部留白，容纳共享图例 |
| `BOTTOM_MARGIN_IN` | `0.42 in` | 底部留白，容纳横轴标题 |
| `PANEL_GAP_IN` | `0.30 in` | 共享图例时的子图垂直间距 |
| `PANEL_GAP_IN_SUBPLOT_LEGEND` | `0.34 in` | 子图独立图例时的间距 |
| `MIN_FIGURE_HEIGHT_IN` | `3.2 in` | 单子图时的最小总高度 |
| `WSPACE` | `0.30` | 多列时列间距（子图宽度的比例） |
| `RIGHT_MARGIN` | `0.985` | 右侧边界 |
| `PROVISIONAL_LEFT` | `0.10` | 左侧初始边界，导出时自动扩展 |

高度按 `nrows` 线性计算：

```text
height = TOP + BOTTOM + nrows * PANEL_HEIGHT + (nrows - 1) * GAP
```

单子图时总高度会被抬到 `MIN_FIGURE_HEIGHT_IN`，此时唯一子图的实际高度为
`3.2 - 0.45 - 0.42 = 2.33 in`，高于 `1.62 in` 目标值。这是有意为之：单子图
不应比多子图中的一栏更扁。双子图及以上不受该下限影响，子图高度精确等于
`1.62 in`。

注意两个间距单位不同，容易写错：

- `PANEL_GAP_IN` 是**英寸**，代码把它换算成 Matplotlib 的 `hspace`（子图高度
  的比例）后再传给 `subplots_adjust`。直接写 `hspace=0.30` 会得到约
  `0.49 in`，与规范不符。
- 图例偏移同样以英寸定义，再除以图高换算为 figure 坐标，因此不同高度的图有
  相同的视觉间距。

### 左侧边距自适应

左侧边距不是固定比例。`save_figure()` 会先绘制一次，测量**所有**子图的最左侧
已渲染文字（y 轴标题、刻度文字、科学计数法偏移文字）的左边界，再取所需的最大
值加上 `0.012` 图宽的安全间隙；结果不小于 `PROVISIONAL_LEFT`。

因此不要硬编码左边距，也不要为了"看起来对齐"而统一放大它。宽刻度、长标题、
`1e±6` 这类偏移文字都会自动获得所需空间，且不会被裁切。

禁止 `tight_layout()` 和 `bbox_inches="tight"`，它们会改变 140 mm 宽度。

## 4. 字体与样式

```python
plt.rcParams["font.family"] = ["Times New Roman", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "stix"
```

- 中文使用宋体（SimSun）；英文、数字、单位和角标使用 Times New Roman；
- 坐标标题 9 pt，刻度和图例 8 pt，面板字母 9 pt（Times New Roman）；
- 轴线宽 `0.8`，刻度长 `3.0`、宽 `0.8`、朝外；
- 网格实线，颜色 `0.75` 灰、线宽 `0.45`、透明度 `0.45`，并在数据下方；
- 出现缺字或字体回退警告时不得报告成功。`create_figure()` 会自动应用样式，
  因此绘制中文的脚本无需额外调用 `configure_style()`。

### 4.1 颜色与线型：方案着色、类别定线型

多方案对比图必须使用**双编码**，避免颜色和线型各自混用：

| 编码维度 | 表达内容 | 固定规则 |
| --- | --- | --- |
| 颜色 | 方案 / 实体（哪个算法、传感器、工况或对比臂） | 同一方案在所有类别、所有图中颜色不变；按方案序号从 `SCHEME_COLORS` 取色 |
| 线型 | 数据类别（这是观测、融合、增益还是差值） | 同一类别在所有方案、所有图中线型不变；按类别从 `CATEGORY_LINESTYLES` 取线型 |

类别线型约定：

| 类别键 | 含义 | 线型 |
| --- | --- | --- |
| `obs` | 观测 / 原始量 | 实线 `-` |
| `fused` | 融合 / 滤波 / 估计量 | 虚线 `--` |
| `weight` | 增益 / 权重（K、λ 等） | 点划线 `-.` |
| `error` | 误差 / 差值 / 残差 | 点线 `:` |

方案配色（按方案序号索引，依次使用）：

```text
0  #1f77b4   1  #e68613   2  #2ca02c
3  #9467bd   4  #d62728   5  #8c564b
```

- 同一张图中，同一类别不同方案 → **同线型、不同方案色**（例如方案 A 观测为蓝色实线，方案 B 观测为橙色实线）；
- 同一方案不同类别 → **同颜色、不同类别线型**（例如方案 A 融合为蓝色虚线、增益为蓝色点划线）；
- 一条曲线不属于单个方案（例如多臂共用的观测/真值/激励）时使用中性灰 `#4c4c4c` + 其类别线型；
- 禁止按类别分配颜色（如观测蓝、融合绿、增益红）或按方案分配线型（如方案 A 实线、方案 B 虚线）；
- 必须通过 `figure_core.py` 的 `scheme_color()`、`category_linestyle()`、`series_style()`、`legend_handle()` 取样式，不要在绘图脚本中另写十六进制颜色或线型常量。

## 5. 子图布局与坐标标题

- 默认单列纵向排列；多列时按行优先放置面板字母；
- `sharex=True` 时只在最下方子图显示横轴标题；`sharex=False` 时每个子图都有
  自己的横轴标题；
- 每个子图都有纵轴标题，且必须写出单位，例如 `位置 (m)`、`速度 (m/s)`；
  单位与源数据一致；
- 纵轴标题旋转 90 度，渲染文字框中心对齐该子图高度的正中央，且不压住刻度
  数字（容差见 §8）；
- 纵轴标题横向位置由已渲染刻度与偏移文字的实际边界决定，与最左侧文字之间
  保留固定小间距；
- 每个子图左上角只放 `(a)`、`(b)`、`(c)`；不添加子图标题或整图标题。

`style_axis(ylabel=...)` 依赖 Matplotlib 的 `set_ylabel`，其旋转文字居中与
避让刻度已在 Matplotlib 3.8+ 经回归检查验证；不要再手写一套测量代码。

## 6. 图例

只允许两种模式：

1. 所有子图共用同一图例：放在整张图正上方（`add_shared_legend`）；
2. 子图图例不同：分别放在各子图正上方（`add_subplot_legend`）。

- 图例位于坐标轴外部，无边框，禁止 `loc="best"`；
- 图例是整张图最上方的元素，不得被其他文字遮挡；
- 共享图例使用 `lower center`，锚定最上方坐标轴框的顶边，底边到该框的距离
  为 `0.04 in`（`LEGEND_GAP_IN`）。不要固定在图幅顶部，那会在图例与坐标轴
  之间留下大段空白；
- 子图图例以该子图顶边为锚点，向上偏移子图高度的 `1.5%`
  （`bbox_to_anchor` 的 `1.015`）；
- 图例文字优先中文。只有单位、特殊符号，以及不应翻译的模型名或产品名保留
  英文。

## 7. 输出合约

每张图默认输出两个 Matplotlib 文件；仅在显式启用 Scilab（`scilab=True` 或
`STANDARD_PLOTTING_SCILAB=1`）时另附交互式 `.scg`（默认不生成 Scilab 重渲染的
PNG/SVG；如需可加 `render_images=True`）：

```text
<output>\<figure_name>.svg
<output>\<figure_name>.png
<output>\<figure_name>.scg          # 显式启用 Scilab 时默认唯一产物；可交互原生图
<output>\<figure_name>.scilab.png   # 仅 render_images=True 时
<output>\<figure_name>.scilab.svg   # 仅 render_images=True 时
```

- PNG 默认 300 dpi，SVG 与 PNG 布局一致；
- `save_figure()` 的返回值仍是 `[PNG, SVG]` 两个路径；Scilab 路径用
  `scilab_figure.scilab_output_paths(output_base)` 获取，不改变既有调用方约定；
- 显式启用后默认只生成原生交互 `.scg`（不再用 Scilab 重渲染 PNG/SVG）；
  `render_images=True` 时才另外生成 `.scilab.svg` / `.scilab.png` 副本（`.scg` 仍为原生交互图
  （已预置数据提示 datatip；桌面 Scilab 中可缩放/平移并点击数据点查看数值）；
  图形窗口使用 `visible='on'`；
- Scilab 翻译支持 standard-plotting 的图元：折线（含 axhline/axvline）、
  填充跨度（axvspan/axhspan）、scatter 集合、多行/旋转轴标题、面板字母、
  共享/子图图例、twin 右 y 轴；半透明色合成到白底，marker 边宽不可单独控制，
  字体用 Scilab 内置 serif（中英文均可，重开 `.scg` 不需额外加载字体）；
- 默认情况下（未显式启用 Scilab）所有图（含示意图）只输出 PNG/SVG，不产生
  `.scilab.*`/`.scg` 文件；
- 不生成 MATLAB `.fig`，也不输出 pickle；
- 不把不同主题拼接在一张图中；
- 用户未明确允许时不得覆盖已有输出；`save_figure` 不做存在性检查，
  该守卫由调用方负责（显式启用 Scilab 时调用方的存在性检查也应覆盖
  `.scilab.*`/`.scg` 后缀）；
- 每张图使用独立输出基名。

## 8. 验证

### 自动检查

`scripts/check_ylabel_alignment.py` 运行 1 至 4 行共享图例、双子图独立图例、
2×2 多列三种布局，逐项断言：

1. PNG 与 SVG 都存在且大小非零；
2. PNG 在 300 dpi 下宽度为 `1653` 或 `1654` px（约 140 mm）；
3. SVG 宽度为 `396.850394 pt`；
4. 每个子图都有纵轴标题，文本包含单位串 `(m/s)`；
5. 纵轴标题旋转 90 度，渲染文字框中心与坐标轴中心的垂直偏差不超过 `0.5 px`，
   且不与任何刻度文字重叠；
6. 每个子图左上角都有 `(a)`、`(b)`… 角标，字体为 Times New Roman；
7. 共享图例底边位于最上方坐标轴框之上 `-0.02` 至 `0.15 in` 范围内（配置值
   `0.04 in`）；子图图例同理，上限放宽到 `0.20 in`；
8. 没有整图标题，也没有子图标题；
9. 底部边距等于 `BOTTOM_MARGIN_IN`，左边距小于图宽的 `16%`；
10. 保存过程中任何 `UserWarning`（含缺字、字体回退）都会升级为断言失败。

`check_ylabel_alignment.py` 默认断言每次 `save_figure` 只产生 PNG/SVG，不产生
任何 Scilab 侧车文件（包括数据图与 `set_axis_off()` + 箭头示例子图），并校验
`scilab_enabled(None)` 默认关闭、`scilab=True` 与
`STANDARD_PLOTTING_SCILAB=1` 能显式启用。需要验证 Scilab 输出本身时，可显式
调用 `save_figure(..., scilab=True)` 或
`scilab_figure.export_scilab_figure(fig, output_base)` 并核对
`scilab_output_paths(output_base)`；显式启用时图形窗口为 `visible='on'`。
`.scg` 的交互性（datatip、缩放/平移）需在桌面 Scilab GUI 中打开目视确认。

### 需要人工确认

以下项目脚本测不到，必须目视或额外检查：

- 绘图脚本退出码为 0；
- PNG 与 SVG 外观一致，且图例没有被裁切（脚本只测间距，不比对像素）；
- 多个不相关主题没有被拼进同一张图；
- 输出文件名与目录符合项目约定，未覆盖用户已有文件。

已验证输出：

```text
PNG width: 1653 px at 300 dpi (139.95 mm)
SVG width: 396.850394 pt (140 mm)
```

## 9. 禁止模式

- 为少量简单计数或单个标量单独作图（除非图形能揭示非显然模式）；
- 图例放进子图内部，或使用 `loc="best"`；
- 无必要地使用英文图例；
- 添加整图标题或子图标题；
- 按类别分配颜色、按方案分配线型（违反 §4.1 双编码契约）；
- 纵轴标题缺少单位；
- 缺少宋体或 Times New Roman；
- 使用 tight bounding box 改变固定宽度；
- 请求 SVG 时只输出 PNG；
- 把多个不相关主题混在一张图中；
- 在各绘图脚本里复制布局常量或重写 `figure_core` 已有函数；
- 未检查导出文件就报告成功。
