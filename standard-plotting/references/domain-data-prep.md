# 项目数据前置处理

本文件只处理"画图之前数据还不是米制量"的情况。绘图规范本身见
[figure-spec.md](figure-spec.md)，不要在这里重复布局或字体要求。

## 原则

绘图 skill 只接收已就绪的列。单位换算、坐标转换、时间基准统一都在**负责该数据
的 skill** 里完成，standard-plotting 不维护第二份转换脚本。

## NavPlot 输出

默认可视化数据源是运行输出目录中的 `ins_insplot.txt`。绘图前先确认列定义：

- 若第 3 至 5 列是纬度、经度、高度，而绘图主题是米制位移或轨迹，必须先使用
  `navplot-coordinate-conversion` skill；
- 转换后使用该 CSV 中的 `elapsed_s`、`east_m`、`north_m`、`up_m` 列绘图；
- 不得把经纬度直接当作 E/N 米制坐标，也不得在绘图脚本里临时做近似换算。

```python
# 错误：直接画经纬度，纵轴单位与标签不符
ax.plot(lat, lon)

# 正确：先由 navplot-coordinate-conversion 生成米制列
ax.plot(east_m, north_m)   # xlabel="东向 (m)", ylabel="北向 (m)"
```

若需要状态着色（固定解、浮点解、单点等），分类列也应在转换阶段一并生成，绘图
脚本只负责取值，不重复实现判定逻辑。
