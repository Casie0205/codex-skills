"""Runnable reference for both legend modes.

Copy this file, replace the synthetic series with real data, and keep the
layout calls unchanged.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from figure_core import (
    add_shared_legend,
    add_subplot_legend,
    create_figure,
    legend_handle,
    save_figure,
    scheme_color,
    series_style,
    style_axis,
)


def draw_with_subplot_legends(output_dir: Path) -> list[Path]:
    time_s = np.linspace(0.0, 120.0, 240)
    figure, axes = create_figure(3, legend_scope="subplot")
    axes = axes[:, 0]

    panel_series = [
        [
            ("东向位置", "#1f77b4", 2.0 * np.sin(time_s / 18.0)),
            ("北向位置", "#d95f02", 1.4 * np.cos(time_s / 22.0)),
        ],
        [
            ("东向速度", "#1b9e77", 0.20 * np.sin(time_s / 15.0)),
            ("北向速度", "#7570b3", 0.15 * np.cos(time_s / 17.0)),
        ],
        [
            ("横滚角", "#e7298a", 0.8 * np.sin(time_s / 20.0)),
            ("俯仰角", "#66a61e", 0.5 * np.cos(time_s / 24.0)),
        ],
    ]
    ylabels = ["位置 (m)", "速度 (m/s)", "姿态 (deg)"]

    for index, (axis, series, ylabel) in enumerate(
        zip(axes, panel_series, ylabels, strict=True)
    ):
        for label, color, values in series:
            axis.plot(time_s, values, color=color, linewidth=1.2, label=label)
        style_axis(
            axis,
            ylabel=ylabel,
            xlabel="时间 (s)" if index == len(axes) - 1 else None,
            panel_letter=chr(ord("a") + index),
        )
        add_subplot_legend(axis, legend_columns=2)

    outputs = save_figure(figure, output_dir / "subplot_legends")
    plt.close(figure)
    return outputs


def draw_with_shared_legend(output_dir: Path) -> list[Path]:
    time_s = np.linspace(0.0, 120.0, 240)
    figure, axes = create_figure(2, legend_scope="figure")
    axes = axes[:, 0]

    entries = [("主天线", scheme_color(0)), ("副天线", scheme_color(1))]
    series = [
        [0.9 * np.sin(time_s / 19.0), 0.7 * np.cos(time_s / 23.0)],
        [0.18 * np.sin(time_s / 14.0), 0.13 * np.cos(time_s / 16.0)],
    ]
    ylabels = ["位置 (m)", "速度 (m/s)"]

    for index, (axis, panel_values) in enumerate(zip(axes, series, strict=True)):
        for scheme_index, value in enumerate(panel_values):
            axis.plot(time_s, value, **series_style(scheme_index, "fused", linewidth=1.2))
        style_axis(
            axis,
            ylabel=ylabels[index],
            xlabel="时间 (s)" if index == len(axes) - 1 else None,
            panel_letter=chr(ord("a") + index),
        )

    # 共享图例：颜色=方案、线型=类别；这里示例为融合量（虚线）
    handles = [
        legend_handle(index, "fused", label, linewidth=1.2)
        for index, (label, _color) in enumerate(entries)
    ]
    add_shared_legend(
        figure,
        handles,
        [label for label, _ in entries],
        legend_columns=2,
    )

    outputs = save_figure(figure, output_dir / "shared_legend")
    plt.close(figure)
    return outputs


def main() -> int:
    output_dir = Path(__file__).resolve().parent / "output"
    outputs = [
        *draw_with_subplot_legends(output_dir),
        *draw_with_shared_legend(output_dir),
    ]
    for path in outputs:
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Invalid output: {path}")
        print(f"{path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
