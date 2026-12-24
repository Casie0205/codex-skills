# 代码物理流程图写作规范（draw.io 版）

本文件是 `code-physical-flowchart` 的详细写作参考。核心目标：**图面回答“物理上发生什么、按什么顺序”，详情表回答“物理量是什么、判据多大、代码在哪里”。** 图文件使用 draw.io（`.drawio` 明文 XML），不再使用 Markdown Mermaid。

## 1. 载体选择与交付物

- 有先后顺序、判断分支、超时降级、回环/重建的代码流程 → **draw.io 流程图**（`.drawio`，建议导出 `.svg`）。
- 配套证据层 → `_模块详情.md`，固定三列 `模块 | 物理量 / 判据 | 核心代码位置`。
- 树状分类、知识体系拆解 → 导图；不要用导图硬塞流程。
- 保存位置：项目文档目录（例如 `D:\Doc\<project>\YYMMDD_<topic>_流程图.drawio` 及同名 `_模块详情.md`）；未获明确同意不要把文档写进核心代码仓库。
- 需要网页交互时单独做 HTML/SVG 页面，不要混入 `.drawio` 交付。

## 2. 分层原则

**上层：draw.io 图面**
- 只保留物理主线与行为改变分支，主模块 5–9 个。
- 节点 = 物理动作或物理模块，不是函数名/变量名/文件名；物理符号（如 `γ`、`λ`）可以保留，但需在详情表定义。
- 编号 ①②③…，与 `_模块详情.md` 的行一一对应。
- 节点文字尽量短：第一行模块名；第二行核心物理量或最关键判据；不超过 2–3 行。
- 详细阈值、公式、常量、文件路径、函数名一律下沉到详情表。
- 判断节点用菱形 `rhombus`；主路径实线；异常、降级、超时、重建用虚线 `dashed=1`，并给边加简短条件标签。

**下层：模块详情表**
- 固定三列：`模块 | 物理量 / 判据 | 核心代码位置`。
- `物理量 / 判据` 列以物理直觉为主：输入输出什么量、单位、坐标/参考系、判据的物理意义、失败/降级后果。
- `核心代码位置` 列给仓库相对路径 `路径:起-止行`，必要时附符号名。

## 3. 物理量优先（最重要）

阅读时最直观的是物理量、时间和单位，不是代码参数格式。**所有代码参数都要尽量翻译成物理量/时间**，代码数值放括号里作补充。

### 典型翻译

| 代码形式 | 推荐写法 |
| --- | --- |
| `INIT_ACC_MIN_SAMPLES = 1000`（1 kHz） | `≥1000 点（1 kHz 下约 1 s）` |
| `INIT_ACC_TIMEOUT_SAMPLES = 15000` | `约 15 s 超时降级` |
| `INIT_ACC_LPF_FC = 0.5 Hz`，`FS = 1 kHz` | `0.5 Hz 一阶低通（滤掉步行/高频振动，保留慢变重力）` |
| `ACC_PROJ_TAU_S = 0.72`，200 Hz 包间隔 5 ms | `0.72 s 一阶低通（约 0.22 Hz 截止，5 ms 时 α ≈ 0.0069）` |
| `INIT_ACC_NORM_DEV_THR = 2.0` | `投影重力向量模长与 g 偏差 ≤ 2 m/s²` |
| `D2R(5.0f)` + `0.1f` 保持 | `实际夹角 < 5° 并保持 0.1 s` |
| `MAX_GYRO` | `陀螺 ±2000 dps 饱和（超量程）` |
| `MAX_ACC` | `加速度单轴 > 155 m/s²（约 15.8 g）视为超量程` |
| `ACC_PROJ_GAP_S = 0.05` | `断流 > 50 ms 作废投影历史并重新起种` |
| EWMA `alpha = 0.02`（1 kHz） | `EWMA α = 0.02（约 50 ms 时间常数）` |

### 原则

- 先写物理量/判据的物理含义，再写阈值；不要只写宏名、结构体字段或原始表达式。
- 判据要说明**为什么**：方差小 = 波动能量低；模长接近 g = 排除持续线加速度。
- 对每个数字问一句：“这个数字在物理上意味着多大/多久？”
- 代码量纲（如 `(m/s²)²`、`rad`、`dps`）必须写清，避免读者重新换算。
- 不要只写 `cnt > 15000` 这种代码条件，写成“超过 15000 点（约 15 s）仍未收敛”。

## 4. draw.io 构建与版面规范

### 4.1 XML 结构

`.drawio` 是明文 XML，可脚本生成，也可在桌面版手动调整后继续被脚本处理：

```xml
<mxfile host="app.diagrams.net" type="device" compressed="false">
  <diagram id="page-1" name="流程图">
    <mxGraphModel ... pageWidth="1200" pageHeight="800" background="#ffffff">
      <root>
        <mxCell id="0"/><mxCell id="1" parent="0"/>
        <!-- vertex="1" + mxGeometry x/y/width/height -->
        <!-- edge="1" + source/target + mxGeometry；回绕用 <Array as="points"> -->
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

- 文本用 HTML 标签（`html=1;whiteSpace=wrap;`），换行用 `<br>`；属性内 `&`、`<`、`>` 必须转义为 `&amp;`、`&lt;`、`&gt;`。
- 中文字体统一 `fontFamily=Microsoft YaHei;`。
- 容器（层次/泳道）用浅灰底 `#fbfbfb` + 灰边 `#9a9a9a`，标签放左上角，放置顺序在节点之前（底层）。

### 4.2 推荐样式

| 用途 | 关键样式 |
| --- | --- |
| 普通处理框（蓝） | `rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;strokeWidth=1.5;fontFamily=Microsoft YaHei;fontSize=12;fontColor=#222222;` |
| 判断菱形（蓝） | `rhombus;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;strokeWidth=1.5;fontFamily=Microsoft YaHei;fontSize=11;fontColor=#222222;` |
| 修改/新增框（黄） | 同上，换 `fillColor=#ffe599;strokeColor=#d6b656;` |
| 起始/终止（可选） | `rounded=1;arcSize=50;...` |
| 连线 | `edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;strokeWidth=1.5;strokeColor=#4d4d4d;labelBackgroundColor=#ffffff;fontFamily=Microsoft YaHei;fontSize=11;endArrow=block;endFill=1;` |

- 虚线边：追加 `dashed=1`；边标签用于“是/否”“未达标/继续”“超时/降级”“重建”等条件。
- 需要精确走线时指定 `exitX/exitY/entryX/entryY`（0–1 分数）和 `<Array as="points">` 折点。

### 4.3 布局与检查

- 默认自上而下分层/分带；主链竖向或蛇形，长回绕/重建边沿左侧或右侧预留通道，避免穿过节点与容器标题。
- 含回环的流程不要依赖 DAG 自动布局；显式写坐标与折点，或先在桌面版手动摆好再写入 XML。
- 导出前检查：节点不重叠、文字不裁切、连线尽量少交叉、边标签不压节点和边框、整体在 fit-page 缩放下可读。
- 导出命令：`"<drawio-exe>" -x -f svg -s 1 -o out.svg in.drawio`；Windows 桌面版常见路径 `C:\Program Files\draw.io\draw.io.exe`。也可用 `scripts/export_drawio.py` 自动查找 CLI。
- 把导出的 `.svg`（或临时 `.png`）当作验证快照查看；不要只看 XML 就交付。

## 5. 颜色语义与版本对比

固定语义，避免每个项目自创：

| 角色 | 填充 | 描边 | 含义 |
| --- | --- | --- | --- |
| 蓝框 | `#dae8fc` | `#6c8ebf` | 默认物理模块；版本对比图中表示基线原有逻辑（未改动） |
| 黄框 | `#ffe599` | `#d6b656` | 版本对比图中表示当前版本修改/新增；非对比图默认不用 |
| 中性容器 | `#fbfbfb` | `#9a9a9a` | 仅用于分带/分层框 |
| 连线 | — | `#4d4d4d` | 主路径实线；异常/降级/重建虚线 |

- **单版本流程图**：正常流程与判断都用蓝框；不要随手用黄框。
- **版本对比图**（当前版本 vs 正式/基线版本）：未改动逻辑蓝框，修改/新增黄框；只在少数模块变化时不要整图涂黄，大部分应保持蓝框。
- 一个节点只用一个角色色；同一模块内新旧逻辑混用时应拆成两个节点，或在详情表说明边界。
- 只要出现黄框，图面必须有图例（蓝/黄小色块 + 文字 + 对比的 commit/版本号），例如：`蓝框：正式版本原有逻辑（未改动）；黄框：当前版本修改 / 新增`。
- 颜色只是辅助标记：形状（菱形/矩形）和线型（实线/虚线）本身仍要能把逻辑说清。

## 6. 代码锚点规范

- 格式：`路径:起-止行`，路径用仓库根相对路径。
- 同一单元格多个范围用分号分隔；同一文件可写简写 `:532-575`。
- 行号范围尽量对应一个完整物理动作/判据，不要只标函数声明那一行。
- 文档头记录代码基线 commit（对比图同时记录对比基线 commit）；先按当前 HEAD 核对。
- 旧文档只能当线索：例如 `ATTITUDE_INITIALIZATION.md` §3.2 的 100 点 / 0.2 s 方案在提交 `4ab3404` 已被 0.5 Hz LPF + EWMA 判据替换；以代码为准。
- 行号会随代码漂移，符号名和当前代码才是稳定锚点。

## 7. 展示与交互避坑

- 用 draw.io 桌面版打开 `.drawio` 手动微调；用导出的 `.svg` 预览/分享/评审。
- 不要再把 Mermaid / Markdown 预览当作默认交付格式；不要用 Markmap 画顺序流程。
- `.drawio` 是明文 XML，手动调整后的修改仍是文本，可被后续脚本解析或校验。
- 需要“点节点弹详情面板”的交互时，单独做自包含 HTML/SVG 页面。

## 8. 质量检查

- `.drawio` 为合法 XML、单一 diagram 页；编号节点连续且互联，无悬空边端点。
- 编号物理模块 5–9 个，图面编号与 `_模块详情.md` 表格行一一对应。
- 节点文字物理优先：无函数名、文件路径、变量名；判断节点为菱形；异常/降级/重建为虚线。
- 颜色符合调色板；出现黄框时有图例与对比 commit。
- 详情表三列齐全；每行有物理量解释、判据、代码位置；没有未翻译的裸代码常量。
- 每个 `路径:起-止行` 都存在于当前仓库且行号在文件范围内；文档头有基线 commit。
- 已运行 `scripts/check_anchors.py` 校验，并导出 SVG/PNG 目视检查版面。
- 没有检查过的旧文档结论不要写进交付物。

## 9. 固定工作流

1. 确定范围与基线：入口、输入物理量、输出物理量或可用状态、当前 commit（对比图加基线 commit）。
2. 用 cengine（`explore_flow` / `trace_callees` / `read_definition`）或精确读源码，追踪真实数据流；不按函数调用树切。
3. 压缩包装层，抽出 5–9 个编号物理模块与判据/异常分支。
4. 生成 `.drawio` 图面：编号节点、菱形判断、实/虚线边、图例与版面色。
5. 写 `_模块详情.md` 三列表格：物理量翻译 + `路径:起-止行`。
6. 运行 `scripts/check_anchors.py <flowchart.drawio> --repo-root <repo> --export <svg>`，修正结构/锚点错误；导出 SVG 并目视检查版面。
7. 输出到项目文档目录，报告 `.drawio` / `.svg` / `_模块详情.md` 路径与校验结果。
