"""Translate an already laid-out Matplotlib figure into a Scilab figure spec.

The translation is read-only with respect to Matplotlib: it inspects the final
axes positions, ticks, labels, artists, legends, and text boxes after
``fig.canvas.draw()`` and records plain Python values.  ``scilab_figure.py``
turns the result into a Scilab script and an interactive ``.scg`` file.

Approximations that cannot be reproduced exactly in Scilab (2024.1.0 / 2027.0.0):

* translucent colours are composited on the white figure background because
  Scilab polylines and patches have no alpha channel;
* marker edge width is not separately controllable; marker size and
  foreground/background colours are mapped to the built-in marker styles;
* custom marker paths and uncommon marker glyphs fall back to the closest
  built-in Scilab marker (see ``MARKER_STYLE``);
* Scilab axis labels and tick labels are placed by Scilab's own layout rather
  than Matplotlib's `labelpad`.

Supported primitives are those of the standard-plotting contract: line plots
(including axhline/axvline), filled spans (axvspan/axhspan), scatter
collections, texts, and legends.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from matplotlib.collections import Collection, PathCollection
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.markers import MarkerStyle
from matplotlib.patches import Patch, Rectangle
from matplotlib.text import Annotation

CANVAS_DPI = 96.0
POINT_TO_PX = CANVAS_DPI / 72.0
FONT_UNIT_PER_PT = 0.25  # calibrated for Scilab's built-in serif (font_style=2)

# Matplotlib marker -> Scilab mark_style (built-in styles 0..20, same on 2024.1.0 / 2027.0.0).
# Styles in MARKER_FILL_BACKGROUND draw their interior with mark_background and
# their outline with mark_foreground; styles in MARKER_FILL_FOREGROUND use the
# foreground colour for both; MARKER_WIRE styles only stroke lines.
MARKER_STYLE = {
    "o": 9,
    "s": 11,
    "^": 6,
    "v": 7,
    ">": 12,
    "<": 13,
    "*": 14,
    ".": 0,
    "+": 1,
    "x": 2,
    "D": 5,
    "d": 5,
    "p": 5,
    "h": 5,
    "P": 1,
    "X": 2,
    "_": 19,
    "|": 20,
}
MARKER_FILL_BACKGROUND = {5, 6, 7, 9, 11, 12, 13, 14}
MARKER_FILL_FOREGROUND = {0, 4}
MARKER_WIRE = {1, 2, 3, 8, 10, 16, 17, 18, 19, 20}

# Measured ink-size correction per Scilab mark_style: at the same nominal
# mark_size (20), Scilab's built-in triangles, stars and diamonds draw a
# smaller glyph than Matplotlib's markers at 20 pt.  Multiply the emitted
# mark_size by these factors so the two renders match visually.
MARKER_SIZE_SCALE = {
    0: 1.12,   # dot
    2: 0.70,   # x
    5: 1.15,   # diamond
    6: 1.27,   # up triangle
    7: 1.27,   # down triangle
    12: 1.44,  # right triangle
    13: 1.44,  # left triangle
    14: 1.27,  # star
}

_LINE_STYLE = {"-": 1, "--": 2, "-.": 4, ":": 7}
_SCATTER_MARKERS = (
    "o", "s", "^", "v", "<", ">", "*", ".", "+", "x",
    "D", "d", "P", "X", "p", "h", "1", "_", "|",
)
_MARKER_REF_CACHE: dict[str, tuple[np.ndarray, float]] = {}


@dataclass
class LineArtist:
    xs: np.ndarray
    ys: np.ndarray
    color: tuple[float, float, float]
    line_style: int | None  # None = no line
    thickness: float
    marker_style: int | None
    marker_size: float
    marker_fg: tuple[float, float, float]
    marker_bg: tuple[float, float, float]
    zorder: float


@dataclass
class PolygonArtist:
    xs: np.ndarray
    ys: np.ndarray
    fill: tuple[float, float, float]
    zorder: float


@dataclass
class ScatterArtist:
    xs: np.ndarray
    ys: np.ndarray
    marker_style: int
    marker_size: float
    marker_fg: tuple[float, float, float]
    marker_bg: tuple[float, float, float]
    zorder: float


@dataclass
class AxesSpec:
    bounds: tuple[float, float, float, float]  # left, top, width, height
    xlim: tuple[float, float]
    ylim: tuple[float, float]
    x_ticks: list[tuple[float, str]]
    y_ticks: list[tuple[float, str]]
    xlabel: str
    ylabel: str
    xlabel_fontsize: float
    ylabel_fontsize: float
    xlabel_center: tuple[float, float] | None  # pixel coordinates from bottom-left
    ylabel_center: tuple[float, float] | None
    tick_fontsize: float
    grid_color: tuple[float, float, float] | None
    grid_thickness: float
    grid_x: bool
    grid_y: bool
    spine_thickness: float
    is_twin: bool
    artists: list[LineArtist | PolygonArtist | ScatterArtist] = field(default_factory=list)


@dataclass
class OverlayText:
    x: float  # pixel from left
    y: float  # pixel from bottom (bottom-left anchor unless centered)
    text: str
    fontsize: float
    color: tuple[float, float, float]
    center: bool = False  # x/y are the box centre instead of the bottom-left corner
    angle: float = 0.0


@dataclass
class OverlayHandle:
    kind: str  # "line" | "marker" | "patch"
    x0: float
    x1: float
    y: float
    color: tuple[float, float, float]
    line_style: int | None
    thickness: float
    marker_style: int | None
    marker_size: float
    marker_fg: tuple[float, float, float]
    marker_bg: tuple[float, float, float]


@dataclass
class OverlaySpec:
    width: float
    height: float
    handles: list[OverlayHandle] = field(default_factory=list)
    texts: list[OverlayText] = field(default_factory=list)


@dataclass
class FigureSpec:
    width: int
    height: int
    axes: list[AxesSpec]
    overlay: OverlaySpec


def _clamp01(value: float) -> float:
    return 0.0 if value < 0.0 else 1.0 if value > 1.0 else float(value)


def _blend_white(r: float, g: float, b: float, alpha: float) -> tuple[float, float, float]:
    a = _clamp01(alpha)
    return (
        round(a * r + (1.0 - a), 4),
        round(a * g + (1.0 - a), 4),
        round(a * b + (1.0 - a), 4),
    )


def _rgba(color: Any) -> tuple[float, float, float, float]:
    try:
        rgba = to_rgba(color)
    except (ValueError, TypeError):
        return (0.0, 0.0, 0.0, 1.0)
    return (float(rgba[0]), float(rgba[1]), float(rgba[2]), float(rgba[3]))


def _resolve_blended(color: Any, alpha: float | None = None) -> tuple[float, float, float]:
    r, g, b, a = _rgba(color)
    if alpha is not None:
        a *= alpha
    return _blend_white(r, g, b, a)


def _line_style_number(linestyle: Any) -> int | None:
    if linestyle is None:
        return None
    if isinstance(linestyle, str):
        if linestyle in ("None", "", " "):
            return None
        if linestyle in _LINE_STYLE:
            return _LINE_STYLE[linestyle]
        return 1
    try:
        if len(linestyle) == 2 and linestyle[0] == 0 and linestyle[1] in ("None", "", None):
            return None
    except TypeError:
        pass
    return 2


def _marker_char(marker: Any) -> str | None:
    if marker is None:
        return None
    try:
        name = MarkerStyle(marker).get_marker()
    except (ValueError, TypeError):
        return None
    if name is None:
        return None
    text = str(name)
    if text in ("None", "", " "):
        return None
    return text


def _marker_reference(name: str) -> tuple[np.ndarray, float]:
    cached = _MARKER_REF_CACHE.get(name)
    if cached is not None:
        return cached
    style = MarkerStyle(name)
    verts = np.asarray(
        style.get_path().transformed(style.get_transform()).vertices, dtype=float
    )
    factor = float(np.max(np.abs(verts))) * 2.0
    result = (verts, factor)
    _MARKER_REF_CACHE[name] = result
    return result


def _marker_mapping(name: str) -> tuple[int, float]:
    char = name if name in MARKER_STYLE else "o"
    _, factor = _marker_reference(char)
    return MARKER_STYLE[char], factor


def _identify_marker_path(vertices: np.ndarray) -> tuple[str, float]:
    for name in _SCATTER_MARKERS:
        reference, factor = _marker_reference(name)
        if reference.shape == vertices.shape and np.allclose(
            reference, vertices, atol=1e-3, rtol=0.0
        ):
            return name, factor
    return "o", 1.0


def _scale_marker_size(style: int, size: float) -> float:
    return float(size) * MARKER_SIZE_SCALE.get(style, 1.0)


def _marker_paint(
    style: int,
    face_rgba: tuple[float, float, float, float],
    edge_rgba: tuple[float, float, float, float],
    alpha: float,
    fallback: tuple[float, float, float],
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    face_alpha = face_rgba[3] * alpha
    edge_alpha = edge_rgba[3] * alpha
    face = _blend_white(*face_rgba[:3], face_alpha) if face_alpha > 0 else None
    edge = _blend_white(*edge_rgba[:3], edge_alpha) if edge_alpha > 0 else None
    if style in MARKER_FILL_FOREGROUND:
        fg = face or edge or fallback
        return fg, fg
    if style in MARKER_WIRE:
        fg = edge or face or fallback
        return fg, fg
    if style in MARKER_FILL_BACKGROUND:
        bg = face if face is not None else (1.0, 1.0, 1.0)
        fg = edge or face or fallback
        return fg, bg
    fg = face or edge or fallback
    return fg, fg


def _extract_ticks(axis: Any, limits: tuple[float, float]) -> list[tuple[float, str]]:
    low, high = limits
    result: list[tuple[float, str]] = []
    for tick in axis.get_major_ticks():
        try:
            location = float(tick.get_loc())
        except (ValueError, TypeError):
            continue
        if not np.isfinite(location):
            continue
        if location < low - 1e-9 or location > high + 1e-9:
            continue
        label = ""
        for candidate in (tick.label1, tick.label2):
            if candidate.get_visible() and candidate.get_text():
                label = candidate.get_text()
                break
        result.append((location, label))
    result.sort(key=lambda item: item[0])
    return result


def _tick_fontsize(axis: Any) -> float:
    for tick in axis.get_major_ticks():
        try:
            return float(tick.label1.get_fontsize())
        except AttributeError:
            continue
    return 8.0


def _line_artist(
    line: Line2D, ax: Any, xlim: tuple[float, float], ylim: tuple[float, float]
) -> LineArtist | None:
    try:
        xs = np.asarray(line.get_xdata(), dtype=float)
        ys = np.asarray(line.get_ydata(), dtype=float)
    except (TypeError, ValueError):
        return None
    if xs.size == 0 or ys.size == 0 or xs.size != ys.size:
        return None
    transform = line.get_transform()
    if transform == ax.get_yaxis_transform():
        xs = np.array([xlim[0], xlim[1]], dtype=float)
        ys = np.full(2, float(ys[0]), dtype=float)
    elif transform == ax.get_xaxis_transform():
        xs = np.full(2, float(xs[0]), dtype=float)
        ys = np.array([ylim[0], ylim[1]], dtype=float)
    if not (np.isfinite(xs).any() and np.isfinite(ys).any()):
        return None
    alpha = line.get_alpha()
    alpha = 1.0 if alpha is None else float(alpha)
    color = _resolve_blended(line.get_color(), alpha)
    line_style = _line_style_number(line.get_linestyle())
    marker = _marker_char(line.get_marker())
    marker_style = None
    marker_size = 0.0
    marker_fg = marker_bg = color
    if marker is not None and float(line.get_markersize()) > 0:
        marker_style, factor = _marker_mapping(marker)
        marker_size = _scale_marker_size(
            marker_style, float(line.get_markersize()) * POINT_TO_PX * factor
        )
        marker_fg, marker_bg = _marker_paint(
            marker_style,
            _rgba(line.get_markerfacecolor()),
            _rgba(line.get_markeredgecolor()),
            alpha,
            color,
        )
    if line_style is None and marker_style is None:
        return None
    return LineArtist(
        xs=xs,
        ys=ys,
        color=color,
        line_style=line_style,
        thickness=max(0.05, float(line.get_linewidth()) * POINT_TO_PX),
        marker_style=marker_style,
        marker_size=marker_size,
        marker_fg=marker_fg,
        marker_bg=marker_bg,
        zorder=float(line.get_zorder()),
    )


def _rect_polygon(
    patch: Rectangle, ax: Any, xlim: tuple[float, float], ylim: tuple[float, float]
) -> tuple[np.ndarray, np.ndarray] | None:
    data_transform = patch.get_data_transform()
    x0, y0 = patch.get_xy()
    width, height = patch.get_width(), patch.get_height()
    if data_transform == ax.get_xaxis_transform():
        xs = (x0, x0 + width)
        ys = (ylim[0], ylim[1])
    elif data_transform == ax.get_yaxis_transform():
        xs = (xlim[0], xlim[1])
        ys = (y0, y0 + height)
    else:
        xs = (x0, x0 + width)
        ys = (y0, y0 + height)
    if not all(np.isfinite([*xs, *ys])):
        return None
    x_arr = np.array([xs[0], xs[1], xs[1], xs[0]], dtype=float)
    y_arr = np.array([ys[0], ys[0], ys[1], ys[1]], dtype=float)
    return x_arr, y_arr


def _scatter_artists(collection: PathCollection) -> list[ScatterArtist]:
    try:
        offsets = np.ma.filled(np.ma.asarray(collection.get_offsets()), np.nan).astype(float)
    except (ValueError, TypeError):
        return []
    if offsets.ndim != 2 or offsets.shape[0] == 0 or offsets.shape[1] < 2:
        return []
    try:
        vertices = np.asarray(collection.get_paths()[0].vertices, dtype=float)
    except (IndexError, ValueError):
        return []
    marker_name, factor = _identify_marker_path(vertices)
    marker_style = MARKER_STYLE[marker_name]
    count = offsets.shape[0]

    def broadcast(values: Any) -> np.ndarray:
        array = np.asarray(values, dtype=float)
        if array.ndim == 0:
            array = array.reshape(1)
        if array.ndim == 1:
            array = array.reshape(-1, 1)
        if array.shape[0] == 1 and count > 1:
            array = np.repeat(array, count, axis=0)
        if array.shape[0] != count:
            array = np.repeat(array[:1], count, axis=0)
        return array

    sizes = broadcast(collection.get_sizes())[:, 0]
    facecolors = broadcast(collection.get_facecolor())[:, :4]
    edgecolors = broadcast(collection.get_edgecolor())[:, :4]
    linewidths = broadcast(collection.get_linewidths())[:, 0]
    alpha = collection.get_alpha()
    alpha = 1.0 if alpha is None else float(alpha)

    groups: dict[tuple[Any, ...], list[int]] = {}
    for index in range(count):
        key = (
            round(float(sizes[index]), 5),
            tuple(float(round(v, 4)) for v in facecolors[index]),
            tuple(float(round(v, 4)) for v in edgecolors[index]),
            float(linewidths[index]) > 0,
        )
        groups.setdefault(key, []).append(index)

    zorder = float(collection.get_zorder())
    artists: list[ScatterArtist] = []
    for key, indices in groups.items():
        size_value, face_tuple, edge_tuple, has_edge = key
        xs = offsets[indices, 0]
        ys = offsets[indices, 1]
        finite = np.isfinite(xs) & np.isfinite(ys)
        if not finite.any():
            continue
        face_rgba = tuple(float(v) for v in face_tuple)
        edge_rgba = tuple(float(v) for v in edge_tuple)
        if not has_edge and face_rgba[3] > 0:
            edge_rgba = face_rgba
        fallback = _blend_white(face_rgba[0], face_rgba[1], face_rgba[2], face_rgba[3] * alpha)
        fg, bg = _marker_paint(marker_style, face_rgba, edge_rgba, alpha, fallback)
        marker_size = _scale_marker_size(
            marker_style, float(np.sqrt(max(size_value, 0.0))) * POINT_TO_PX * factor
        )
        if marker_size <= 0:
            continue
        artists.append(
            ScatterArtist(
                xs=xs[finite],
                ys=ys[finite],
                marker_style=marker_style,
                marker_size=marker_size,
                marker_fg=fg,
                marker_bg=bg,
                zorder=zorder,
            )
        )
    return artists


def _extract_axes(ax: Any) -> AxesSpec:
    position = ax.get_position()
    x0, y0, width, height = position.bounds
    bounds = (float(x0), float(1.0 - (y0 + height)), float(width), float(height))
    xlim = (float(ax.get_xlim()[0]), float(ax.get_xlim()[1]))
    ylim = (float(ax.get_ylim()[0]), float(ax.get_ylim()[1]))
    is_twin = bool(
        ax.yaxis.get_ticks_position() == "right"
        or ax.yaxis.get_label_position() == "right"
    )
    x_ticks = [] if is_twin else _extract_ticks(ax.xaxis, xlim)
    y_ticks = _extract_ticks(ax.yaxis, ylim)

    xlabel = ax.xaxis.label
    ylabel = ax.yaxis.label
    x_text = "" if is_twin else (
        xlabel.get_text() if xlabel.get_visible() and xlabel.get_text().strip() else ""
    )
    y_text = ylabel.get_text() if ylabel.get_visible() and ylabel.get_text().strip() else ""
    xlabel_fs = float(xlabel.get_fontsize()) if x_text else 9.0
    ylabel_fs = float(ylabel.get_fontsize()) if y_text else 9.0
    tick_fs = _tick_fontsize(ax.yaxis) if y_ticks else 8.0
    renderer = ax.figure.canvas.get_renderer()
    figure = ax.figure
    size_px = figure.get_size_inches() * figure.dpi

    def _centre_px(label: Any) -> tuple[float, float] | None:
        box = label.get_window_extent(renderer)
        if box.width <= 0 or box.height <= 0:
            return None
        return (
            float((box.x0 + box.x1) * 0.5) / float(size_px[0]),
            float((box.y0 + box.y1) * 0.5) / float(size_px[1]),
        )

    xlabel_center = _centre_px(xlabel) if x_text else None
    ylabel_center = _centre_px(ylabel) if y_text else None

    grid_x = any(line.get_visible() for line in ax.xaxis.get_gridlines())
    grid_y = any(line.get_visible() for line in ax.yaxis.get_gridlines())
    if is_twin:
        grid_x = grid_y = False
    grid_color = None
    grid_thickness = max(0.05, 0.45 * POINT_TO_PX)
    for lines, enabled in ((ax.xaxis.get_gridlines(), grid_x), (ax.yaxis.get_gridlines(), grid_y)):
        if not enabled:
            continue
        for gridline in lines:
            if not gridline.get_visible():
                continue
            alpha = gridline.get_alpha()
            alpha = 1.0 if alpha is None else float(alpha)
            grid_color = _resolve_blended(gridline.get_color(), alpha)
            grid_thickness = max(0.05, float(gridline.get_linewidth()) * POINT_TO_PX)
            break
        if grid_color is not None:
            break

    visible_spines = [spine for spine in ax.spines.values() if spine.get_visible()]
    spine_thickness = max(
        0.05, float(visible_spines[0].get_linewidth()) * POINT_TO_PX
    ) if visible_spines else max(0.05, 0.8 * POINT_TO_PX)

    artists: list[tuple[float, int, int, Any]] = []
    children = getattr(ax, "_children", None)
    if children is None:
        children = [*ax.get_lines(), *ax.get_patches(), *ax.get_collections()]
    for order, child in enumerate(children):
        if isinstance(child, Line2D):
            artist = _line_artist(child, ax, xlim, ylim)
            if artist is not None:
                artists.append((artist.zorder, order, 0, artist))
        elif isinstance(child, Rectangle):
            face = child.get_facecolor()
            geometry = _rect_polygon(child, ax, xlim, ylim)
            if geometry is not None and face[3] > 0:
                xs, ys = geometry
                artists.append(
                    (
                        float(child.get_zorder()),
                        order,
                        0,
                        PolygonArtist(
                            xs=xs,
                            ys=ys,
                            fill=_blend_white(face[0], face[1], face[2], face[3]),
                            zorder=float(child.get_zorder()),
                        ),
                    )
                )
        elif isinstance(child, PathCollection):
            for index, artist in enumerate(_scatter_artists(child)):
                artists.append((artist.zorder, order, index, artist))
    artists.sort(key=lambda item: (item[0], item[1], item[2]))

    return AxesSpec(
        bounds=bounds,
        xlim=xlim,
        ylim=ylim,
        x_ticks=x_ticks,
        y_ticks=y_ticks,
        xlabel=x_text,
        ylabel=y_text,
        xlabel_fontsize=xlabel_fs,
        ylabel_fontsize=ylabel_fs,
        xlabel_center=xlabel_center,
        ylabel_center=ylabel_center,
        tick_fontsize=tick_fs,
        grid_color=grid_color,
        grid_thickness=grid_thickness,
        grid_x=grid_x,
        grid_y=grid_y,
        spine_thickness=spine_thickness,
        is_twin=is_twin,
        artists=[item[3] for item in artists],
    )


def _legend_entries(
    fig: Any, renderer: Any, width_px: int, height_px: int
) -> tuple[list[OverlayHandle], list[OverlayText]]:
    to_fig = fig.transFigure.inverted()
    handles_out: list[OverlayHandle] = []
    texts_out: list[OverlayText] = []
    legends = list(fig.legends)
    for ax in fig.axes:
        legend = ax.get_legend()
        if legend is not None:
            legends.append(legend)
    for legend in legends:
        legend_handles = getattr(legend, "legend_handles", None)
        if legend_handles is None:
            legend_handles = getattr(legend, "legendHandles", [])
        for handle, text in zip(legend_handles, legend.get_texts()):
            tb = text.get_window_extent(renderer)
            if tb.width > 0 and tb.height > 0:
                tx0, ty0 = to_fig.transform((tb.x0, tb.y0))
                texts_out.append(
                    OverlayText(
                        x=float(tx0) * width_px,
                        y=float(ty0) * height_px,
                        text=text.get_text(),
                        fontsize=float(text.get_fontsize()) * FONT_UNIT_PER_PT,
                        color=_resolve_blended(text.get_color()),
                    )
                )
            try:
                hb = handle.get_window_extent(renderer)
            except (AttributeError, ValueError):
                continue
            if hb.width <= 0 and hb.height <= 0:
                continue
            hx0, hy0 = to_fig.transform((hb.x0, hb.y0))
            hx1, hy1 = to_fig.transform((hb.x1, hb.y1))
            x0_px, x1_px = float(hx0) * width_px, float(hx1) * width_px
            y_px = (float(hy0) + float(hy1)) * 0.5 * height_px
            if isinstance(handle, Line2D):
                alpha = handle.get_alpha()
                alpha = 1.0 if alpha is None else float(alpha)
                color = _resolve_blended(handle.get_color(), alpha)
                line_style = _line_style_number(handle.get_linestyle())
                thickness = max(0.05, float(handle.get_linewidth()) * POINT_TO_PX)
                marker = _marker_char(handle.get_marker())
                marker_style = None
                marker_size = 0.0
                marker_fg = marker_bg = color
                if marker is not None and float(handle.get_markersize()) > 0:
                    marker_style, factor = _marker_mapping(marker)
                    marker_size = _scale_marker_size(
                        marker_style, float(handle.get_markersize()) * POINT_TO_PX * factor
                    )
                    marker_fg, marker_bg = _marker_paint(
                        marker_style,
                        _rgba(handle.get_markerfacecolor()),
                        _rgba(handle.get_markeredgecolor()),
                        alpha,
                        color,
                    )
                if line_style is None and marker_style is None:
                    continue
                handles_out.append(
                    OverlayHandle(
                        kind="line" if line_style is not None else "marker",
                        x0=x0_px,
                        x1=x1_px,
                        y=y_px,
                        color=color,
                        line_style=line_style,
                        thickness=thickness,
                        marker_style=marker_style,
                        marker_size=marker_size,
                        marker_fg=marker_fg,
                        marker_bg=marker_bg,
                    )
                )
            elif isinstance(handle, Patch):
                face = handle.get_facecolor()
                if face[3] > 0:
                    handles_out.append(
                        OverlayHandle(
                            kind="patch",
                            x0=x0_px,
                            x1=x1_px,
                            y=y_px,
                            color=_blend_white(face[0], face[1], face[2], face[3]),
                            line_style=None,
                            thickness=0.0,
                            marker_style=None,
                            marker_size=0.0,
                            marker_fg=(1.0, 1.0, 1.0),
                            marker_bg=(1.0, 1.0, 1.0),
                        )
                    )
    return handles_out, texts_out


def is_schematic_figure(fig: Any) -> bool:
    """Return True when *fig* looks like a schematic rather than a data chart.

    Scilab sidecar output is meant for data plots.  A figure is treated as a
    schematic when a visible axes has its axis decorations turned off
    (``ax.set_axis_off()`` or all spines hidden), or carries hand-drawn
    artists the translator does not reproduce: annotations, non-rectangle
    patches (arrows, polygons, circles), or non-scatter collections.
    Figure-level drawing artists count as schematic too.
    """
    axes = [ax for ax in fig.axes if ax.get_visible()]
    if not axes:
        return True
    for ax in axes:
        if not ax.axison:
            return True
        if not any(spine.get_visible() for spine in ax.spines.values()):
            return True
        for child in getattr(ax, "_children", ()):
            if not child.get_visible():
                continue
            if isinstance(child, Annotation):
                return True
            if isinstance(child, Patch) and not isinstance(child, Rectangle):
                return True
            if isinstance(child, Collection) and not isinstance(child, PathCollection):
                return True
    for container in (fig.patches, fig.lines, fig.artists):
        if any(artist.get_visible() for artist in container):
            return True
    return False


def translate_figure(fig: Any) -> FigureSpec:
    """Inspect a Matplotlib figure and return the Scilab figure specification."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width_in, height_in = fig.get_size_inches()
    width_px = int(round(float(width_in) * CANVAS_DPI))
    height_px = int(round(float(height_in) * CANVAS_DPI))

    axes = [_extract_axes(ax) for ax in fig.axes]

    to_fig = fig.transFigure.inverted()
    texts: list[OverlayText] = []
    candidates: list[Any] = []
    for ax in fig.axes:
        candidates.extend(ax.texts)
        candidates.append(ax.xaxis.get_offset_text())
        candidates.append(ax.yaxis.get_offset_text())
    for text_obj in candidates:
        if not text_obj.get_visible():
            continue
        content = text_obj.get_text()
        if not content or not content.strip():
            continue
        bbox = text_obj.get_window_extent(renderer)
        if bbox.width <= 0 or bbox.height <= 0:
            continue
        bx0, by0 = to_fig.transform((bbox.x0, bbox.y0))
        texts.append(
            OverlayText(
                x=float(bx0) * width_px,
                y=float(by0) * height_px,
                text=content,
                fontsize=float(text_obj.get_fontsize()) * FONT_UNIT_PER_PT,
                color=_resolve_blended(text_obj.get_color()),
            )
        )

    for ax_spec in axes:
        if ax_spec.xlabel and ax_spec.xlabel_center is not None:
            texts.append(
                OverlayText(
                    x=ax_spec.xlabel_center[0] * width_px,
                    y=ax_spec.xlabel_center[1] * height_px,
                    text=ax_spec.xlabel,
                    fontsize=ax_spec.xlabel_fontsize * FONT_UNIT_PER_PT,
                    color=(0.0, 0.0, 0.0),
                    center=True,
                )
            )
        if ax_spec.ylabel and ax_spec.ylabel_center is not None:
            texts.append(
                OverlayText(
                    x=ax_spec.ylabel_center[0] * width_px,
                    y=ax_spec.ylabel_center[1] * height_px,
                    text=ax_spec.ylabel,
                    fontsize=ax_spec.ylabel_fontsize * FONT_UNIT_PER_PT,
                    color=(0.0, 0.0, 0.0),
                    center=True,
                    angle=90.0,
                )
            )

    legend_handles, legend_texts = _legend_entries(fig, renderer, width_px, height_px)
    texts.extend(legend_texts)
    overlay = OverlaySpec(
        width=float(width_px),
        height=float(height_px),
        handles=legend_handles,
        texts=texts,
    )
    return FigureSpec(width=width_px, height=height_px, axes=axes, overlay=overlay)
