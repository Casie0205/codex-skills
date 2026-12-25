# 姿态初始化流程（示例）

> 流程图：`references/example.drawio`（导出 `references/example.svg` 查看）
> 基线：`gimbal_project_cnc_dev` @ `30cda10`（2026-12-18）
> 本文件是配套的 `_模块详情.md` 示例；图面编号 ①–⑦ 与下表逐行对应。

## 模块详情

| 模块 | 物理量 / 判据 | 核心代码位置 |
| --- | --- | --- |
| ① 采集加速度 | 机体系比力 `a_b`（m/s²）；32 kHz 采样 → 7 点滑动平均 → 飞宇系转 vivo 机体系并乘 `GRAVITY` | `Driver/Driver_ICM42688.c:373-433`, `:532-575`；`User/vlib/gimbal_atti.c:246-255` |
| ② 低通滤波 0.5 Hz | 一阶 Butterworth（fc = 0.5 Hz，fs = 1 kHz）；首帧预填缓冲；只取 1.2 ms 内的新鲜样本 | `User/vlib/gimbal_eskf.c:12-19`, `:216-243`；`User/vlib/gimbal_atti.c:20, 343-354` |
| ③ 平稳判据 | EWMA 均值 / 方差（α = 0.02，约 50 ms 时间常数）；三轴方差和 ≤ 0.5 (m/s²)² 且 ‖mean‖ 与 g 偏差 ≤ 3 m/s²，≥ 1000 点（约 1 s）；15 s 超时降级 | `User/vlib/gimbal_eskf.c:245-291`；`User/vlib/math/math_statistics.c:117-135` |
| ④ 重力 → 初始姿态 | `acc_init` = 重力方向均值；最短弧旋转把实测重力方向转到世界 −Z（轴角 → 四元数）；yaw = 0；平行情形特判 | `User/vlib/gimbal_eskf.c:183-213`, `:284-286` |
| ⑤ 滤波器初值落位 | 清初始化期陀螺增量；`nom_sta` / `nom_output` 同写 q0；`n_bg = 0`、误差态清零；初始化 `P/Qi/V` 与环缓；置 `MISALIGNED` | `User/vlib/gimbal_atti.c:354-361`, `:303-326`；`User/vlib/gimbal_eskf.c:296-389` |
| ⑥ 对齐确认 | 1 kHz 四阶段轮转（等效 200 Hz）；叉积残差 < 5° 保持 0.1 s → `ATTI_ALIGNED`；陀螺饱和 → `MISALIGNED`（姿态方差 × 10） | `User/vlib/gimbal_eskf.c:1072-1209`, `:628-698`, `:598-622` |
| ⑦ 输出初始姿态 | `nom_output.n_q` + ZXY 欧拉角；5 kHz 陀螺递推 + 200 Hz 融合回灌；`fusion_health` 可用标志；2 s 无融合 / error 重建 | `User/vlib/gimbal_eskf.c:363-364`, `:1041-1048`；`User/vlib/gimbal_atti.c:389-397`, `:635-638`, `:268-271` |
| ⑧ 降级重对齐 | 陀螺单轴 > ±2000 dps 超量程饱和 → 强制 `MISALIGNED`、姿态方差 ×10，等待重新对齐 | `User/vlib/gimbal_eskf.c:598-622` |

## 写作要点（示例说明）

- 图面只放 7 个物理模块 / 判据和必要的降级分支；阈值细节与代码位置放在下方三列表格。
- ③ 行把 `INIT_ACC_MIN_SAMPLES=1000` 翻译为“≥1000 点（1 kHz 下约 1 s）”。
- ⑥ 行把 `D2R(5.0f)` 与 `0.1f` 翻译为“残差 < 5° 并保持 0.1 s”。
- 图 `.drawio` 中判断节点用菱形，异常/降级/重建用虚线；打开桌面版可继续调整，命令行导出 SVG 供预览。
- 代码基线写入头部；定位使用仓库相对路径，便于后续核对与维护。
