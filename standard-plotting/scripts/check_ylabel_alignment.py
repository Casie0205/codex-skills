#!/usr/bin/env python3
"""Regression checks for the standard figure contract.

Covers what can be measured reliably: fixed output width, y-label rotation and
centering, unit presence, label/tick overlap, panel letters, legend clearance,
margins, and missing-glyph warnings. Run after changing ``figure_core``.

Not covered here (verify by eye): PNG/SVG visual identity, legend clipping,
and whether unrelated topics were merged into one figure.
"""

from __future__ import annotations

from contextlib import contextmanager
import os
import re
import struct
import tempfile
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from figure_core import (
    BOTTOM_MARGIN_IN,
    FIGURE_WIDTH_IN,
    MM_PER_INCH,
    add_shared_legend,
    add_subplot_legend,
    create_figure,
    save_figure,
    style_axis,
)

EXPECTED_UNIT = "(m/s)"


def panel_artists(figure, axes) -> list:
    """Return the panel letters drawn by ``style_axis``."""
    letters = []
    for axis in np.ravel(axes):
        for text in axis.texts:
            if text.get_text().startswith("(") and text.get_transform().contains_branch(axis.transAxes):
                letters.append(text)
    return letters


@contextmanager
def _cleared_scilab_env():
    old = os.environ.pop("STANDARD_PLOTTING_SCILAB", None)
    try:
        yield
    finally:
        if old is not None:
            os.environ["STANDARD_PLOTTING_SCILAB"] = old


def assert_output_size(figure, output_dir: Path) -> tuple[int, float]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        with _cleared_scilab_env():
            outputs = save_figure(figure, output_dir / "check")
    for path in outputs:
        assert path.is_file() and path.stat().st_size > 0, path
    png = next(p for p in outputs if p.suffix == ".png")
    svg = next(p for p in outputs if p.suffix == ".svg")
    width_px = struct.unpack(">I", png.read_bytes()[16:20])[0]
    assert width_px in (1653, 1654), f"PNG width {width_px}px"
    svg_width = float(re.search(r'width="([\d.]+)pt"', svg.read_text("utf-8"))[1])
    assert abs(svg_width - 396.850394) < 0.01, f"SVG width {svg_width}pt"

    import scilab_figure
    for path in scilab_figure.scilab_output_paths(output_dir / "check"):
        assert not path.exists(), f"default save_figure wrote Scilab sidecar: {path}"
    return width_px, svg_width


def assert_labels(figure, axes) -> None:
    """Rotation, vertical centering, unit text, and no tick overlap."""
    renderer = figure.canvas.get_renderer()
    for axis in np.ravel(axes):
        label = axis.yaxis.label
        text = label.get_text()
        assert text.strip(), "y-axis label is empty"
        assert EXPECTED_UNIT in text, f"y-axis label {text!r} lacks a unit"

        assert abs(label.get_rotation() - 90.0) < 1e-9, label.get_rotation()
        axes_box = axis.get_window_extent(renderer)
        box = label.get_window_extent(renderer)
        delta = (box.y0 + box.height / 2) - (axes_box.y0 + axes_box.height / 2)
        assert abs(delta) <= 0.5, f"label off by {delta:.3f}px"

        for tick in axis.get_yticklabels():
            if not tick.get_text().strip():
                continue
            assert not box.overlaps(tick.get_window_extent(renderer)), (
                f"y-label overlaps tick {tick.get_text()!r}"
            )


def assert_no_titles(figure, axes) -> None:
    assert figure._suptitle is None, "figure has a suptitle"
    for axis in np.ravel(axes):
        assert axis.get_title() == "", axis.get_title()


def assert_layout(figure) -> None:
    left_px = figure.subplotpars.left * figure.dpi * FIGURE_WIDTH_IN
    assert left_px < 0.16 * figure.dpi * FIGURE_WIDTH_IN, f"left {left_px:.1f}px"
    bottom_in = figure.subplotpars.bottom * figure.get_size_inches()[1]
    assert abs(bottom_in - BOTTOM_MARGIN_IN) < 0.01, bottom_in


def check_shared_legend_rows(row_count: int) -> str:
    figure, axes = create_figure(row_count, legend_scope="figure")
    for row, axis in enumerate(axes[:, 0]):
        axis.plot([0.0, 1.0], [0.0, float(row + 1)])
        style_axis(
            axis,
            ylabel=f"北向速度误差 {row} {EXPECTED_UNIT}",
            xlabel="时间 (s)" if row == row_count - 1 else None,
            panel_letter=chr(ord("a") + row),
        )
    add_shared_legend(
        figure,
        [Line2D([0], [0], color="C0")],
        ["测试序列"],
        legend_columns=1,
    )

    with tempfile.TemporaryDirectory() as temp_dir:
        width_px, svg_width = assert_output_size(figure, Path(temp_dir))

    renderer = figure.canvas.get_renderer()
    assert_labels(figure, axes)
    assert_no_titles(figure, axes)
    assert_layout(figure)

    letters = panel_artists(figure, axes)
    assert len(letters) == row_count, f"{len(letters)} panel letters, expected {row_count}"
    assert all(t.get_fontfamily()[0] == "Times New Roman" for t in letters)

    legend_box = figure.legends[0].get_window_extent(renderer)
    top_box = axes[0, 0].get_window_extent(renderer)
    gap_in = (legend_box.y0 - top_box.y1) / figure.dpi
    assert -0.02 <= gap_in <= 0.15, f"legend gap {gap_in:.3f} in"

    left_px = figure.subplotpars.left * figure.dpi * FIGURE_WIDTH_IN
    plt.close(figure)
    return (
        f"{row_count} row(s) ok: PNG {width_px}px, SVG {svg_width:.3f}pt, "
        f"legend gap {gap_in:.3f} in, left {left_px:.1f}px"
    )


def check_subplot_legends() -> str:
    figure, axes = create_figure(2, legend_scope="subplot")
    for row, axis in enumerate(axes[:, 0]):
        axis.plot([0.0, 1.0], [0.0, float(row + 1)], label="序列甲")
        style_axis(
            axis,
            ylabel=f"位置 {EXPECTED_UNIT}",
            xlabel="时间 (s)" if row == 1 else None,
            panel_letter=chr(ord("a") + row),
        )
        add_subplot_legend(axis, legend_columns=1)

    with tempfile.TemporaryDirectory() as temp_dir:
        assert_output_size(figure, Path(temp_dir))

    renderer = figure.canvas.get_renderer()
    assert_labels(figure, axes)
    assert_no_titles(figure, axes)

    # Each subplot legend must sit above its own axes frame.
    for axis in axes[:, 0]:
        legend = axis.get_legend()
        assert legend is not None, "subplot legend missing"
        gap_in = (legend.get_window_extent(renderer).y0 - axis.get_window_extent(renderer).y1) / figure.dpi
        assert -0.02 <= gap_in <= 0.20, f"subplot legend gap {gap_in:.3f} in"

    plt.close(figure)
    return "subplot legends ok: 2 panels, one legend each"


def check_multi_column() -> str:
    figure, axes = create_figure(2, ncols=2, sharex=False)
    for row in range(2):
        for column in range(2):
            axis = axes[row, column]
            axis.plot([0.0, 1.0], [0.0, float(row + 1)])
            style_axis(
                axis,
                ylabel=f"误差 {EXPECTED_UNIT}",
                xlabel="时间 (s)",
                panel_letter="abcd"[row * 2 + column],
            )

    with tempfile.TemporaryDirectory() as temp_dir:
        assert_output_size(figure, Path(temp_dir))

    assert_labels(figure, axes)
    assert_no_titles(figure, axes)
    letters = panel_artists(figure, axes)
    assert len(letters) == 4, f"{len(letters)} panel letters, expected 4"
    plt.close(figure)
    return "2x2 layout ok: 4 panels, per-panel x-labels, 4 letters"


def check_schematic_skips_scilab() -> str:
    """Default save_figure skips optional Scilab sidecar for data and schematics."""
    from matplotlib.patches import FancyArrowPatch

    figure, axes = create_figure(1, 1, legend_scope="subplot")
    axis = axes[0, 0]
    axis.set_axis_off()
    axis.add_patch(FancyArrowPatch((0.15, 0.5), (0.85, 0.5), arrowstyle="-|>"))

    with tempfile.TemporaryDirectory() as temp_dir:
        base = Path(temp_dir) / "schematic"
        with _cleared_scilab_env():
            outputs = save_figure(figure, base)
        for path in outputs:
            assert path.is_file() and path.stat().st_size > 0, path

        import scilab_figure

        assert not scilab_figure.scilab_enabled(None, figure)
        assert scilab_figure.scilab_enabled(True, figure)
        old = os.environ.get("STANDARD_PLOTTING_SCILAB")
        try:
            os.environ["STANDARD_PLOTTING_SCILAB"] = "1"
            assert scilab_figure.scilab_enabled(None, figure)
        finally:
            if old is None:
                os.environ.pop("STANDARD_PLOTTING_SCILAB", None)
            else:
                os.environ["STANDARD_PLOTTING_SCILAB"] = old

        for path in scilab_figure.scilab_output_paths(base):
            assert not path.exists(), f"default save_figure wrote a Scilab sidecar: {path}"
    plt.close(figure)
    return "Scilab default-off ok: PNG/SVG only; explicit enable still recognized"


def main() -> int:
    for row_count in (1, 2, 3, 4):
        print(check_shared_legend_rows(row_count))
    print(check_subplot_legends())
    print(check_multi_column())
    print(check_schematic_skips_scilab())
    print(f"figure width: {FIGURE_WIDTH_IN * MM_PER_INCH:.2f} mm")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
