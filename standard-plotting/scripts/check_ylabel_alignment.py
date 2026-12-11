#!/usr/bin/env python3
"""Regression checks for the standard figure contract.

Verifies the properties users actually see: fixed width, y-label centering,
legend clearance, and absence of excess left/bottom whitespace. Run after any
change to ``figure_core``.
"""

from __future__ import annotations

import re
import struct
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from figure_core import (
    BOTTOM_MARGIN_IN,
    FIGURE_WIDTH_IN,
    MM_PER_INCH,
    add_shared_legend,
    create_figure,
    save_figure,
    style_axis,
)


def check_rows(row_count: int) -> None:
    figure, axes = create_figure(row_count, legend_scope="figure")
    for row, axis in enumerate(axes[:, 0]):
        axis.plot([0.0, 1.0], [0.0, float(row + 1)])
        style_axis(
            axis,
            ylabel=f"北向速度误差 {row} (m/s)",
            panel_letter=chr(ord("a") + row),
        )
    add_shared_legend(
        figure,
        [Line2D([0], [0], color="C0")],
        ["测试序列"],
        legend_columns=1,
    )

    with tempfile.TemporaryDirectory() as temp_dir:
        outputs = save_figure(figure, Path(temp_dir) / "check")
        for path in outputs:
            assert path.is_file() and path.stat().st_size > 0, path
        png = next(p for p in outputs if p.suffix == ".png")
        svg = next(p for p in outputs if p.suffix == ".svg")
        width_px = struct.unpack(">I", png.read_bytes()[16:20])[0]
        assert width_px in (1653, 1654), f"PNG width {width_px}px"
        svg_width = float(re.search(r'width="([\d.]+)pt"', svg.read_text("utf-8"))[1])
        assert abs(svg_width - 396.850394) < 0.01, f"SVG width {svg_width}pt"

    renderer = figure.canvas.get_renderer()

    # 1. y-label rotation and vertical centering
    for axis in axes[:, 0]:
        label = axis.yaxis.label
        assert abs(label.get_rotation() - 90.0) < 1e-9, label.get_rotation()
        axes_box = axis.get_window_extent(renderer)
        box = label.get_window_extent(renderer)
        delta = (box.y0 + box.height / 2) - (axes_box.y0 + axes_box.height / 2)
        assert abs(delta) <= 0.5, f"{row_count}-row label off by {delta:.3f}px"

    # 2. shared legend sits just above the top axes frame
    legend = figure.legends[0]
    legend_box = legend.get_window_extent(renderer)
    top_box = axes[0, 0].get_window_extent(renderer)
    gap_in = (legend_box.y0 - top_box.y1) / figure.dpi
    assert -0.02 <= gap_in <= 0.15, f"legend gap {gap_in:.3f} in"

    # 3. no excess left whitespace beyond the measured requirement
    left_px = figure.subplotpars.left * figure.dpi * FIGURE_WIDTH_IN
    assert left_px < 0.16 * figure.dpi * FIGURE_WIDTH_IN, f"left {left_px:.1f}px"

    # 4. bottom margin matches the documented value
    bottom_in = figure.subplotpars.bottom * figure.get_size_inches()[1]
    assert abs(bottom_in - BOTTOM_MARGIN_IN) < 0.01, bottom_in

    # 5. no figure or panel titles
    assert figure._suptitle is None
    for axis in np.ravel(axes):
        assert axis.get_title() == "", axis.get_title()

    print(
        f"{row_count} rows ok: PNG {width_px}px, SVG {svg_width:.3f}pt, "
        f"legend gap {gap_in:.3f} in, left margin {left_px:.1f} px"
    )
    plt.close(figure)


def main() -> int:
    for row_count in (1, 2, 3, 4):
        check_rows(row_count)
    print(f"figure width: {FIGURE_WIDTH_IN * MM_PER_INCH:.2f} mm")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
