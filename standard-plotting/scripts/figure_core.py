"""Shared Matplotlib layout primitives for reusable figure workflows.

The single source of truth for figure width, typography, panels, legends,
margins, and export. Downstream skills import this module through
``standard_plot_bridge`` instead of keeping their own copy.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

MM_PER_INCH = 25.4
A4_WIDTH_MM = 210.0
FIGURE_WIDTH_IN = (A4_WIDTH_MM * 2.0 / 3.0) / MM_PER_INCH

PANEL_HEIGHT_IN = 1.62
TOP_MARGIN_IN = 0.45
BOTTOM_MARGIN_IN = 0.42
MIN_FIGURE_HEIGHT_IN = 3.2

PANEL_GAP_IN = 0.30
PANEL_GAP_IN_SUBPLOT_LEGEND = 0.34

PROVISIONAL_LEFT = 0.10
RIGHT_MARGIN = 0.985
LEGEND_GAP_IN = 0.04
LABEL_GAP_FRAC = 0.012
WSPACE = 0.30

# ---- 双编码规则：颜色=方案/实体，线型=数据类别 ---------------------------------
# 同一方案在所有类别、所有图中使用同一颜色；同一类别在所有方案中使用同一线型。
# 不能反过来按类别分配颜色或按方案分配线型，否则跨图比较会失去可读性。
SCHEME_COLORS = (
    "#1f77b4",  # 方案 0（通常为主基线/当前方案）
    "#e68613",  # 方案 1（通常为对比方案）
    "#2ca02c",  # 方案 2
    "#9467bd",  # 方案 3
    "#d62728",  # 方案 4
    "#8c564b",  # 方案 5
)
NEUTRAL_COLOR = "#4c4c4c"  # 不属于单一方案的共用/中性曲线
CATEGORY_LINESTYLES = {
    "obs": "-",       # 观测/原始量
    "fused": "--",    # 融合/滤波/估计量
    "weight": "-.",   # 增益/权重 (K, λ)
    "error": ":",     # 误差/差值
}
_CATEGORY_ALIASES = {
    "observation": "obs", "观测": "obs",
    "fusion": "fused", "estimate": "fused", "融合": "fused", "估计": "fused",
    "gain": "weight", "kalman": "weight", "权重": "weight", "增益": "weight",
    "diff": "error", "residual": "error", "误差": "error", "差值": "error",
}


def scheme_color(scheme: int | None) -> str:
    """Return the fixed color for a scheme index (``None`` = shared/neutral)."""
    if scheme is None:
        return NEUTRAL_COLOR
    if isinstance(scheme, bool) or not isinstance(scheme, int):
        raise TypeError("scheme must be an integer index or None (shared/neutral)")
    return SCHEME_COLORS[scheme % len(SCHEME_COLORS)]


def category_linestyle(category: str) -> str:
    """Return the fixed line style for a data category key or Chinese alias."""
    key = _CATEGORY_ALIASES.get(category, category)
    if key not in CATEGORY_LINESTYLES:
        valid = ", ".join(CATEGORY_LINESTYLES)
        raise ValueError(f"unknown category {category!r}; expected one of: {valid}")
    return CATEGORY_LINESTYLES[key]


def series_style(
    scheme: int | None,
    category: str,
    *,
    linewidth: float = 1.0,
) -> dict:
    """Combined plot kwargs: color by scheme, line style by data category."""
    return {
        "color": scheme_color(scheme),
        "linestyle": category_linestyle(category),
        "linewidth": linewidth,
    }


def legend_handle(
    scheme: int | None,
    category: str,
    label: str,
    *,
    linewidth: float = 1.0,
) -> Line2D:
    """Legend proxy line matching :func:`series_style`."""
    return Line2D([0], [0], label=label, **series_style(scheme, category, linewidth=linewidth))


def configure_style() -> None:
    """Apply the shared publication typography."""
    plt.rcParams.update(
        {
            "font.family": ["Times New Roman", "SimSun"],
            "font.size": 9,
            "axes.labelsize": 9,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
            "axes.unicode_minus": False,
            "mathtext.fontset": "stix",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "axes.linewidth": 0.8,
        }
    )


def create_figure(
    nrows: int,
    ncols: int = 1,
    *,
    sharex: bool = True,
    sharey: bool = False,
    legend_scope: Literal["figure", "subplot"] = "figure",
    panel_height_in: float = PANEL_HEIGHT_IN,
) -> tuple[plt.Figure, np.ndarray]:
    """Create a fixed-width figure with vertically stacked panels.

    Every margin and the panel height are in inches. The vertical gap is
    converted to Matplotlib's relative ``hspace`` so the rendered gap equals
    ``PANEL_GAP_IN`` instead of being a fraction of the panel height.

    The left margin starts at ``PROVISIONAL_LEFT``; :func:`save_figure` widens
    it to the measured label width, so never hard-code it here.
    """
    if nrows < 1 or ncols < 1:
        raise ValueError("nrows and ncols must be positive")
    # Applying the style here removes an ordering footgun: a caller that forgets
    # ``configure_style`` would silently render Chinese as missing-glyph boxes.
    configure_style()

    gap_in = (
        PANEL_GAP_IN_SUBPLOT_LEGEND if legend_scope == "subplot" else PANEL_GAP_IN
    )
    height_in = (
        TOP_MARGIN_IN
        + BOTTOM_MARGIN_IN
        + nrows * panel_height_in
        + (nrows - 1) * gap_in
    )
    height_in = max(height_in, MIN_FIGURE_HEIGHT_IN)

    usable_in = height_in - TOP_MARGIN_IN - BOTTOM_MARGIN_IN
    fitted_panel_in = (usable_in - (nrows - 1) * gap_in) / nrows
    hspace = gap_in / fitted_panel_in if nrows > 1 else 0.0

    fig, axes = plt.subplots(
        nrows=nrows,
        ncols=ncols,
        figsize=(FIGURE_WIDTH_IN, height_in),
        sharex=sharex,
        sharey=sharey,
        squeeze=False,
    )
    fig.subplots_adjust(
        left=PROVISIONAL_LEFT,
        right=RIGHT_MARGIN,
        bottom=BOTTOM_MARGIN_IN / height_in,
        top=1.0 - TOP_MARGIN_IN / height_in,
        hspace=hspace,
        wspace=WSPACE,
    )
    return fig, axes


def style_axis(
    ax: plt.Axes,
    *,
    xlabel: str | None = None,
    ylabel: str | None = None,
    panel_letter: str | None = None,
) -> None:
    """Apply ticks, grid, spines, labels, and the panel letter."""
    if xlabel:
        ax.set_xlabel(xlabel, labelpad=4)
    if ylabel:
        ax.set_ylabel(ylabel, labelpad=6)
    ax.tick_params(
        axis="both",
        which="major",
        direction="out",
        length=3.0,
        width=0.8,
        pad=3,
    )
    ax.grid(True, color="0.75", linewidth=0.45, alpha=0.45)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_linewidth(0.8)
    if panel_letter:
        ax.text(
            0.012,
            0.982,
            f"({panel_letter})",
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=9,
            fontfamily="Times New Roman",
            zorder=10,
        )


def add_subplot_legend(ax: plt.Axes, legend_columns: int) -> None:
    """Place one legend directly above a single panel."""
    handles, labels = ax.get_legend_handles_labels()
    if not handles:
        return
    ax.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.015),
        ncol=min(legend_columns, len(handles)),
        frameon=False,
        borderaxespad=0,
        handlelength=2.4,
        columnspacing=1.3,
    )


def add_shared_legend(
    fig: plt.Figure,
    handles: list[Line2D],
    labels: list[str],
    *,
    legend_columns: int | None = None,
) -> None:
    """Place one legend ``LEGEND_GAP_IN`` above the top axes frame.

    The offset is converted from inches so tall multi-panel figures keep the
    same visual gap instead of inheriting a fraction of the figure height.
    """
    if not handles:
        return
    fig.legend(
        handles=handles,
        labels=labels,
        loc="lower center",
        bbox_to_anchor=(
            0.5,
            fig.subplotpars.top + LEGEND_GAP_IN / fig.get_size_inches()[1],
        ),
        ncol=min(legend_columns or len(handles), len(handles)),
        frameon=False,
        borderaxespad=0,
        handlelength=2.4,
        columnspacing=1.3,
    )


def fit_left_margin(fig: plt.Figure) -> float:
    """Widen the left margin to clear the leftmost rendered text.

    Measuring drawn artists beats a fixed fraction: the space actually needed
    depends on tick-label width, scientific-notation offsets, and label length.
    The margin never goes below ``PROVISIONAL_LEFT``.
    """
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width_px = fig.dpi * fig.get_size_inches()[0]

    required = 0.0
    for ax in np.ravel(fig.axes):
        axes_box = ax.get_window_extent(renderer)
        leftmost = axes_box.x0
        candidates = (
            *ax.get_yticklabels(),
            ax.yaxis.label,
            ax.yaxis.get_offset_text(),
        )
        for artist in candidates:
            if not artist.get_visible() or not artist.get_text().strip():
                continue
            box = artist.get_window_extent(renderer)
            if box.width > 0:
                leftmost = min(leftmost, box.x0)
        required = max(required, (axes_box.x0 - leftmost) / width_px)

    left = max(required + LABEL_GAP_FRAC, PROVISIONAL_LEFT)
    if abs(left - fig.subplotpars.left) > 1e-4:
        fig.subplots_adjust(left=left)
        fig.canvas.draw()
    return left


def save_figure(
    fig: plt.Figure,
    output_base: Path,
    *,
    dpi: int = 300,
    scilab: bool | None = None,
) -> list[Path]:
    """Write one SVG and one PNG at the fixed figure width.

    ``bbox_inches`` stays ``None`` on purpose: a tight box would change width.

    By default only the two Matplotlib files are written.  An optional Scilab
    sidecar is written only when explicitly enabled via ``scilab=True`` or
    ``STANDARD_PLOTTING_SCILAB=1`` (see ``scilab_figure.scilab_enabled``):
    the interactive ``<base>.scg``.  Scilab-rendered ``.scilab.svg`` /
    ``.scilab.png`` copies are off by default (use
    ``scilab_figure.export_scilab_figure(..., render_images=True)`` if needed).
    The return value stays ``[PNG, SVG]`` so existing callers keep their
    two-file contract; use ``scilab_figure.scilab_output_paths(output_base)``
    for the sidecar paths.
    """
    output_base = Path(output_base)
    output_base.parent.mkdir(parents=True, exist_ok=True)
    fit_left_margin(fig)

    outputs: list[Path] = []
    for suffix, kwargs in ((".png", {"dpi": dpi}), (".svg", {})):
        path = output_base.with_suffix(suffix)
        fig.savefig(path, bbox_inches=None, pad_inches=0, **kwargs)
        outputs.append(path)

    import sys

    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from scilab_figure import export_scilab_figure, scilab_enabled

    if scilab_enabled(scilab, fig):
        export_scilab_figure(fig, output_base)
    return outputs
