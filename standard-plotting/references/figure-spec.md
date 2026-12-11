# Standard Plotting Specification

> Status: active | Updated: 2026-12-11 | Target: CPython 3.11+ / Matplotlib 3.8+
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
- [5. 子图布局](#5-子图布局)
- [6. 图例](#6-图例)
- [7. 坐标标题](#7-坐标标题)
- [8. 输出合约](#8-输出合约)
- [9. 验证](#9-验证)
- [10. 禁止模式](#10-禁止模式)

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

## 5. 子图布局

- 默认单列纵向排列；多列时按行优先放置面板字母；
- 面板共用横轴时，只在最下方子图显示横轴标题；
- 每个子图都必须有纵轴标题，并包含单位，例如 `位置 (m)`、`速度 (m/s)`；
- 纵轴标题旋转 90 度，并以其渲染后文字框的中心对齐该子图高度的正中央；
- 纵轴标题横向位置由已渲染刻度与偏移文字的实际边界决定，标题与最左侧文字
  之间保留固定小间距，不得压住刻度数字；
- 每个子图左上角只放 `(a)`、`(b)`、`(c)`；不添加子图标题或整图标题。

`style_axis(ylabel=...)` 依赖 Matplotlib 的 `set_ylabel`，其旋转文字居中与
避让刻度的行为已在 Matplotlib 3.8+ 经回归检查验证；不要再手写一套测量代码。

## 6. 图例

只允许两种模式：

1. 所有子图共用同一图例：放在整张图正上方（`add_shared_legend`）；
2. 子图图例不同：分别放在各子图正上方（`add_subplot_legend`）。

- 图例位于坐标轴外部，无边框，禁止 `loc="best"`；
- 图例是整张图最上方的元素，不得被其他文字遮挡；
- 共享图例使用 `lower center`，锚定最上方坐标轴框的顶边，底边到该框的距离
  为 `0.04 in`（`LEGEND_GAP_IN`）。不要固定在图幅顶部，那会在图例与坐标轴
  之间留下大段空白；
- 子图图例以该子图顶边为锚点，偏移 `1.015` 个子图高度；
- 图例文字优先中文。只有单位、特殊符号，以及不应翻译的模型名或产品名保留
  英文。

## 7. 坐标标题

- 每个独立坐标轴都需要完整的横纵标题；
- 共用横轴时，最下方子图显示横轴标题，其余子图不显示；
- 每个纵向子图显示自己的纵轴标题；
- 每个纵轴标题必须写出单位，且单位与源数据一致；
- 纵轴标题与刻度数字之间保持明显间距。

## 8. 输出合约

每张图输出两个文件：

```text
<output>\<figure_name>.svg
<output>\<figure_name>.png
```

- PNG 默认 300 dpi，SVG 与 PNG 布局一致；
- 不生成 MATLAB `.fig`，也不输出 pickle；
- 不把不同主题拼接在一张图中；
- 用户未明确允许时不得覆盖已有输出；
- 每张图使用独立输出基名。

## 9. 验证

`scripts/check_ylabel_alignment.py` 自动检查第 1、3、4、5、6 项与第 10 项的
尺寸部分。逐条确认：

1. 绘图脚本退出码为 0；
2. SVG 和 PNG 都存在且大小非零；
3. PNG 在 300 dpi 下宽度为 `1653` 或 `1654` px（约 140 mm）；
4. SVG 宽度为 `396.85 pt`；
5. 图例未被裁切，且共享图例底边到最上方坐标轴框不超过 `0.15 in`
   （实际配置值为 `0.04 in`）；
6. 每个子图左上角有字母角标，且没有其他子图标题；
7. 纵轴标题竖向、垂直居中、不压刻度，且包含单位；
8. 纵轴标题渲染文字框中心与对应坐标轴中心的垂直偏差不超过 `0.5 px`；
9. 不存在整图标题；
10. 标准错误中没有缺字、字体回退或布局警告；
11. 左侧和底部没有超过标签与刻度实际需要的空白。

已验证输出：

```text
PNG width: 1653 px at 300 dpi (139.95 mm)
SVG width: 396.850394 pt (140 mm)
```

## 10. 禁止模式

- 为少量简单计数或单个标量单独作图（除非图形能揭示非显然模式）；
- 图例放进子图内部，或使用 `loc="best"`；
- 无必要地使用英文图例；
- 添加整图标题或子图标题；
- 纵轴标题缺少单位；
- 缺少宋体或 Times New Roman；
- 使用 tight bounding box 改变固定宽度；
- 请求 SVG 时只输出 PNG；
- 把多个不相关主题混在一张图中；
- 在各绘图脚本里复制布局常量或重写 `figure_core` 已有函数；
- 未检查导出文件就报告成功。
