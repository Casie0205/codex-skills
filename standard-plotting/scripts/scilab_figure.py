"""Render a standard-plotting Matplotlib figure as an interactive Scilab figure.

The public entry point is :func:`export_scilab_figure`.  It translates the
finished Matplotlib layout with :mod:`scilab_translate`, writes a self-contained
Scilab driver script plus CSV data into a temporary directory, runs the
``WScilex-cli.exe`` of a locally installed Scilab (verified on 2024.1.0 and
2027.0.0) with figure visibility enabled (``visible='on'``), and verifies the
generated file:

* ``<base>.scg``         native interactive figure with pre-placed data tips.

By default only the interactive ``.scg`` is produced; the Matplotlib PNG/SVG
already provide static copies.  Scilab-rendered raster/vector copies
(``<base>.scilab.png`` and ``<base>.scilab.svg``) are only written when
``render_images=True`` is explicitly requested.  The ``.scg`` file uses only
Scilab's built-in serif font so it reopens in a fresh Scilab session without
loading external fonts.  Pre-placed data tips are created after any optional
PNG/SVG export so the static copies stay clean.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

from scilab_translate import (
    AxesSpec,
    FigureSpec,
    LineArtist,
    OverlayHandle,
    OverlaySpec,
    OverlayText,
    PolygonArtist,
    ScatterArtist,
    is_schematic_figure,
    translate_figure,
)

SCILAB_VERSION = "2027.0.0"
SCILAB_TESTED_VERSIONS = ("2024.1.0", "2027.0.0")
_DEFAULT_WINDOWS_PATHS = (
    Path(r"C:\Program Files\scilab-2027.0.0\bin\WScilex-cli.exe"),
    Path(r"C:\Program Files\scilab-2024.1.0\bin\WScilex-cli.exe"),
    Path(r"C:\Program Files (x86)\scilab-2027.0.0\bin\WScilex-cli.exe"),
    Path(r"C:\Program Files (x86)\scilab-2024.1.0\bin\WScilex-cli.exe"),
)
_ENV_KEYS = ("SCILAB_BIN", "SCILAB_EXE", "STANDARD_PLOTTING_SCILAB_BIN")


def _version_key(name: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", name)) or (0,)


def _discovered_scilab_paths() -> list[Path]:
    """Versioned installs under Program Files, newest version first."""
    roots = [os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")]
    found: list[tuple[tuple[int, ...], Path]] = []
    for root in roots:
        base = Path(root) if root else None
        if base is None or not base.is_dir():
            continue
        for directory in base.glob("scilab-*"):
            executable = directory / "bin" / "WScilex-cli.exe"
            if executable.is_file():
                found.append((_version_key(directory.name), executable))
    found.sort(key=lambda item: item[0], reverse=True)
    return [executable for _, executable in found]


class ScilabNotFoundError(RuntimeError):
    """Raised when no usable Scilab executable can be located."""


class ScilabRenderError(RuntimeError):
    """Raised when the headless Scilab run fails or misses an output."""


def find_scilab() -> Path | None:
    """Return the Scilab CLI executable path, or ``None`` when unavailable."""
    for key in _ENV_KEYS:
        value = os.environ.get(key)
        if value and Path(value).is_file():
            return Path(value)
    for candidate in (*_DEFAULT_WINDOWS_PATHS, *_discovered_scilab_paths()):
        if candidate.is_file():
            return candidate
    for name in ("WScilex-cli", "WScilex-cli.exe"):
        located = shutil.which(name)
        if located:
            return Path(located)
    return None


def scilab_available() -> bool:
    return find_scilab() is not None


def scilab_output_paths(output_base: Path) -> list[Path]:
    """Return all potential Scilab sidecar paths for ``output_base``.

    By default :func:`export_scilab_figure` only writes the ``.scg`` entry;
    the ``.scilab.png`` / ``.scilab.svg`` entries are written only when
    ``render_images=True`` is explicitly passed.
    """
    output_base = Path(output_base)
    return [
        output_base.with_suffix(".scilab.png"),
        output_base.with_suffix(".scilab.svg"),
        output_base.with_suffix(".scg"),
    ]


def scilab_enabled(flag: bool | None, figure: Any = None) -> bool:
    """Resolve the policy for the optional Scilab sidecar output.

    Scilab output is off by default.  Only ``flag=True`` or the environment
    variable ``STANDARD_PLOTTING_SCILAB=1`` (also ``on``/``true``/``yes``)
    enables it; ``flag=False`` or ``STANDARD_PLOTTING_SCILAB=0`` explicitly
    disables it.  ``figure`` is accepted for backward compatibility and does
    not affect the default.
    """
    if flag is not None:
        return bool(flag)
    env = os.environ.get("STANDARD_PLOTTING_SCILAB", "").strip().lower()
    if env in {"1", "on", "true", "yes"}:
        return True
    return False


def _num(value: float) -> str:
    value = float(value)
    if not np.isfinite(value):
        raise ValueError(f"non-finite coordinate cannot be sent to Scilab: {value}")
    text = f"{value:.10g}"
    if text == "-0":
        text = "0"
    return text


def _quote(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def _text_expr(text: str, rotate: bool = False) -> str:
    lines = str(text).split("\n")
    if len(lines) == 1:
        return _quote(lines[0])
    # Scilab renders a multi-line string as a column matrix of strings.  A 90
    # degree counter-clockwise rotation puts the first matrix row on the right
    # column, whereas Matplotlib puts the first source line on the left, so
    # the lines are reversed for rotated labels.
    if rotate:
        lines = list(reversed(lines))
    return "[" + "; ".join(_quote(line) for line in lines) + "]"


def _vector(values: list[float]) -> str:
    return "[" + " ".join(_num(v) for v in values) + "]"


def _string_row(labels: list[str]) -> str:
    if not labels:
        return "[]"
    return "[" + " ".join(_quote(label) for label in labels) + "]"


class _Palette:
    """Map RGB triples to Scilab colormap indices (1 is reserved for white)."""

    def __init__(self) -> None:
        self._colors: list[tuple[float, float, float]] = [(1.0, 1.0, 1.0)]
        self._index: dict[tuple[float, float, float], int] = {(1.0, 1.0, 1.0): 1}

    def index(self, color: tuple[float, float, float]) -> int:
        key = tuple(round(float(channel), 4) for channel in color)
        existing = self._index.get(key)
        if existing is not None:
            return existing
        self._colors.append(key)
        self._index[key] = len(self._colors)
        return len(self._colors)

    def emit(self) -> str:
        rows = [" ".join(_num(channel) for channel in color) for color in self._colors]
        return "[" + "; ".join(rows) + "]"


class _ScriptBuilder:
    def __init__(self, spec: FigureSpec, data_dir: Path) -> None:
        self.spec = spec
        self.data_dir = data_dir
        self.palette = _Palette()
        self.lines: list[str] = []
        self._data_index = 0
        self._handle_index = 0
        self._processed: list[AxesSpec] = []
        # Handles used for pre-placed datatips: (variable name, x values, y values).
        self._line_registry: list[tuple[str, np.ndarray, np.ndarray]] = []

    def _csv_file(self, xs: np.ndarray, ys: np.ndarray) -> str:
        path = self.data_dir / f"d{self._data_index}.csv"
        self._data_index += 1
        with path.open("w", encoding="utf-8", newline="\n") as stream:
            for x, y in zip(xs, ys):
                x_text = "nan" if not np.isfinite(x) else repr(float(x))
                y_text = "nan" if not np.isfinite(y) else repr(float(y))
                stream.write(f"{x_text},{y_text}\n")
        return path.as_posix()

    def _load_xy(self, xs: np.ndarray, ys: np.ndarray) -> tuple[str, str]:
        path = self._csv_file(xs, ys)
        matrix = f"__st_m{self._data_index}"
        self.lines.append(f"  {matrix} = csvRead({_quote(path)});")
        return f"{matrix}(:,1)", f"{matrix}(:,2)"

    def _emit_line_axes_artists(self, ax_var: str, ax: AxesSpec) -> None:
        for artist in ax.artists:
            if isinstance(artist, PolygonArtist):
                idx = self.palette.index(artist.fill)
                x_key = " ".join(_num(v) for v in artist.xs)
                y_key = " ".join(_num(v) for v in artist.ys)
                self.lines.append(f"  sca({ax_var});")
                self.lines.append(
                    f"  xfpoly([{x_key}]', [{y_key}]');"
                )
                self.lines.append("  __st_poly = gce();")
                self.lines.append("  __st_poly.fill_mode = 'on';")
                self.lines.append(f"  __st_poly.background = {idx};")
                self.lines.append("  __st_poly.line_mode = 'off';")
            elif isinstance(artist, (LineArtist, ScatterArtist)):
                color_idx = None
                if isinstance(artist, LineArtist):
                    x_col, y_col = self._load_xy(artist.xs, artist.ys)
                    var = f"__st_p{self._handle_index}"
                    self._handle_index += 1
                    self.lines.append(
                        f"  {var} = plot({ax_var}, {x_col}, {y_col});"
                    )
                    color_idx = self.palette.index(artist.color)
                    self.lines.append(f"  {var}.foreground = {color_idx};")
                    if artist.line_style is None:
                        self.lines.append(f"  {var}.line_mode = 'off';")
                    else:
                        self.lines.append(f"  {var}.line_style = {artist.line_style};")
                        self.lines.append(f"  {var}.thickness = {_num(artist.thickness)};")
                    if artist.marker_style is not None:
                        fg = self.palette.index(artist.marker_fg)
                        bg = self.palette.index(artist.marker_bg)
                        self.lines.append(f"  {var}.mark_mode = 'on';")
                        self.lines.append(f"  {var}.mark_style = {artist.marker_style};")
                        self.lines.append(f"  {var}.mark_size_unit = 'point';")
                        self.lines.append(f"  {var}.mark_size = {_num(artist.marker_size)};")
                        self.lines.append(f"  {var}.mark_foreground = {fg};")
                        self.lines.append(f"  {var}.mark_background = {bg};")
                        if artist.marker_style == 0:
                            self.lines.append(f"  {var}.mark_background = {fg};")
                    finite = np.isfinite(artist.xs) & np.isfinite(artist.ys)
                    if finite.sum() >= 2 and artist.line_style is not None:
                        self._line_registry.append((var, artist.xs, artist.ys))
                else:  # ScatterArtist
                    x_col, y_col = self._load_xy(artist.xs, artist.ys)
                    var = f"__st_p{self._handle_index}"
                    self._handle_index += 1
                    self.lines.append(
                        f"  {var} = plot({ax_var}, {x_col}, {y_col});"
                    )
                    self.lines.append(f"  {var}.line_mode = 'off';")
                    fg = self.palette.index(artist.marker_fg)
                    bg = self.palette.index(artist.marker_bg)
                    self.lines.append(f"  {var}.mark_mode = 'on';")
                    self.lines.append(f"  {var}.mark_style = {artist.marker_style};")
                    self.lines.append(f"  {var}.mark_size_unit = 'point';")
                    self.lines.append(f"  {var}.mark_size = {_num(artist.marker_size)};")
                    self.lines.append(f"  {var}.mark_foreground = {fg};")
                    self.lines.append(f"  {var}.mark_background = {bg};")
                    if artist.marker_style == 0:
                        self.lines.append(f"  {var}.mark_background = {fg};")

    def _emit_axes(self, ax: AxesSpec, index: int) -> str:
        self._processed.append(ax)
        var = f"__st_a{index}"
        left, top, width, height = ax.bounds
        self.lines.append(f"  {var} = newaxes();")
        self.lines.append(
            f"  {var}.axes_bounds = [{_num(left)} {_num(top)} {_num(width)} {_num(height)}];"
        )
        self.lines.append(f"  {var}.auto_margins = 'off';")
        self.lines.append(f"  {var}.margins = [0 0 0 0];")
        self.lines.append(f"  {var}.tight_limits = 'on';")
        self.lines.append(f"  {var}.auto_scale = 'off';")
        self.lines.append(f"  {var}.auto_clear = 'off';")
        self.lines.append(f"  {var}.sub_ticks = [0 0];")
        self.lines.append(f"  {var}.font_style = 2;")
        self.lines.append(f"  {var}.font_size = {_num(ax.tick_fontsize * 0.25)};")
        self.lines.append(f"  {var}.fractional_font = 'on';")
        self.lines.append(f"  {var}.thickness = {_num(ax.spine_thickness)};")
        if ax.is_twin:
            self.lines.append(f"  {var}.axes_visible = ['off','on','off'];")
            self.lines.append(f"  {var}.y_location = 'right';")
            self.lines.append(f"  {var}.box = 'off';")
            self.lines.append(f"  {var}.filled = 'off';")
            self.lines.append(f"  {var}.grid = [-1 -1 -1];")
        else:
            self.lines.append(f"  {var}.axes_visible = ['on','on','off'];")
            self.lines.append(f"  {var}.box = 'off';")
            if ax.grid_color is not None and (ax.grid_x or ax.grid_y):
                grid_idx = self.palette.index(ax.grid_color)
                x_color = grid_idx if ax.grid_x else -1
                y_color = grid_idx if ax.grid_y else -1
                self.lines.append(f"  {var}.grid = [{x_color} {y_color} -1];")
                self.lines.append(f"  {var}.grid_style = 1;")
                self.lines.append(f"  {var}.grid_thickness = {_num(ax.grid_thickness)};")
                self.lines.append(f"  {var}.grid_position = 'background';")
            else:
                self.lines.append(f"  {var}.grid = [-1 -1 -1];")
        self._emit_line_axes_artists(var, ax)
        self.lines.append(
            f"  {var}.data_bounds = [{_num(ax.xlim[0])} {_num(ax.ylim[0])}; "
            f"{_num(ax.xlim[1])} {_num(ax.ylim[1])}];"
        )
        # Ticks must be applied after plotting and after data_bounds.
        if ax.x_ticks:
            locations = [loc for loc, _ in ax.x_ticks]
            labels = [label for _, label in ax.x_ticks]
            self.lines.append(
                f"  {var}.x_ticks = tlist(['ticks','locations','labels'], "
                f"{_vector(locations)}, {_string_row(labels)});"
            )
        elif ax.is_twin or not ax.x_ticks:
            self.lines.append(
                f"  {var}.x_ticks = tlist(['ticks','locations','labels'], [], []);"
            )
        if ax.y_ticks:
            locations = [loc for loc, _ in ax.y_ticks]
            labels = [label for _, label in ax.y_ticks]
            self.lines.append(
                f"  {var}.y_ticks = tlist(['ticks','locations','labels'], "
                f"{_vector(locations)}, {_string_row(labels)});"
            )
        return var

    def _emit_overlay(self, ov_var: str = "__st_ov") -> None:
        overlay = self.spec.overlay
        self.lines.append(f"  {ov_var} = newaxes();")
        self.lines.append(f"  {ov_var}.axes_bounds = [0 0 1 1];")
        self.lines.append(f"  {ov_var}.auto_margins = 'off';")
        self.lines.append(f"  {ov_var}.margins = [0 0 0 0];")
        self.lines.append(
            f"  {ov_var}.data_bounds = [0 0; {_num(overlay.width)} {_num(overlay.height)}];"
        )
        self.lines.append(f"  {ov_var}.tight_limits = 'on';")
        self.lines.append(f"  {ov_var}.auto_scale = 'off';")
        self.lines.append(f"  {ov_var}.auto_clear = 'off';")
        self.lines.append(f"  {ov_var}.axes_visible = ['off','off','off'];")
        self.lines.append(f"  {ov_var}.box = 'off';")
        self.lines.append(f"  {ov_var}.filled = 'off';")
        self.lines.append(f"  {ov_var}.grid = [-1 -1 -1];")
        for handle in overlay.handles:
            self._emit_handle(ov_var, handle)
        for text in overlay.texts:
            self._emit_text(ov_var, text)

    def _emit_handle(self, ov_var: str, handle: OverlayHandle) -> None:
        x0, x1, y = handle.x0, handle.x1, handle.y
        if handle.kind == "patch":
            idx = self.palette.index(handle.color)
            half = 1.5
            self.lines.append(f"  sca({ov_var});")
            self.lines.append(
                f"  xfpoly([{_num(x0)} {_num(x1)} {_num(x1)} {_num(x0)}]', "
                f"[{_num(y - half)} {_num(y - half)} {_num(y + half)} {_num(y + half)}]');"
            )
            self.lines.append("  __st_h = gce();")
            self.lines.append("  __st_h.fill_mode = 'on';")
            self.lines.append(f"  __st_h.background = {idx};")
            self.lines.append("  __st_h.line_mode = 'off';")
            return
        # Use xpoly on the overlay axes instead of plot(ov, ...): verified on
        # Scilab 2024.1.0 and 2027.0.0 that plot() on an overlay axes trims the
        # exported PNG with a 1 px dark border (row 0 + last column), while xpoly
        # is clean.
        var = f"__st_h{self._handle_index}"
        self._handle_index += 1
        self.lines.append(f"  sca({ov_var});")
        self.lines.append(
            f"  xpoly([{_num(x0)} {_num(x1)}]', [{_num(y)} {_num(y)}]');"
        )
        self.lines.append(f"  {var} = gce();")
        color_idx = self.palette.index(handle.color)
        self.lines.append(f"  {var}.foreground = {color_idx};")
        if handle.line_style is None:
            self.lines.append(f"  {var}.line_mode = 'off';")
        else:
            self.lines.append(f"  {var}.line_style = {handle.line_style};")
            self.lines.append(f"  {var}.thickness = {_num(handle.thickness)};")
        if handle.marker_style is not None:
            fg = self.palette.index(handle.marker_fg)
            bg = self.palette.index(handle.marker_bg)
            self.lines.append(f"  {var}.mark_mode = 'on';")
            self.lines.append(f"  {var}.mark_style = {handle.marker_style};")
            self.lines.append(f"  {var}.mark_size_unit = 'point';")
            self.lines.append(f"  {var}.mark_size = {_num(handle.marker_size)};")
            self.lines.append(f"  {var}.mark_foreground = {fg};")
            self.lines.append(f"  {var}.mark_background = {bg};")
            if handle.marker_style == 0:
                self.lines.append(f"  {var}.mark_background = {fg};")

    def _emit_text(self, ov_var: str, text: OverlayText) -> None:
        color_idx = self.palette.index(text.color)
        self.lines.append(f"  sca({ov_var});")
        if not text.center and text.angle == 0.0:
            self.lines.append(
                f"  xstring({_num(text.x)}, {_num(text.y)}, {_text_expr(text.text)});"
            )
            self.lines.append("  __st_t = gce();")
            self.lines.append("  __st_t.font_style = 2;")
            self.lines.append(f"  __st_t.font_size = {_num(text.fontsize)};")
            self.lines.append("  __st_t.fractional_font = 'on';")
            self.lines.append(f"  __st_t.font_foreground = {color_idx};")
            return
        self.lines.append(
            f"  xstring(0, 0, {_text_expr(text.text, rotate=text.angle != 0.0)});"
        )
        self.lines.append("  __st_t = gce();")
        self.lines.append("  __st_t.font_style = 2;")
        self.lines.append(f"  __st_t.font_size = {_num(text.fontsize)};")
        self.lines.append("  __st_t.fractional_font = 'on';")
        self.lines.append(f"  __st_t.font_foreground = {color_idx};")
        if text.angle != 0.0:
            self.lines.append(f"  __st_t.font_angle = {_num(text.angle)};")
        self.lines.append("  __st_r = stringbox(__st_t);")
        self.lines.append(
            "  __st_cx = 0.5 * (min(__st_r(1,:)) + max(__st_r(1,:)));"
        )
        self.lines.append(
            "  __st_cy = 0.5 * (min(__st_r(2,:)) + max(__st_r(2,:)));"
        )
        self.lines.append(
            f"  __st_t.data = [{_num(text.x)} - __st_cx, {_num(text.y)} - __st_cy];"
        )

    def build(self, png_path: Path, svg_path: Path, scg_path: Path, datatips: bool,
              render_images: bool = False) -> str:
        spec = self.spec
        self.lines.append("mode(0);")
        self.lines.append("__st_status = 0;")
        self.lines.append("try")
        # Show the Scilab figure window when Scilab export is explicitly enabled.
        self.lines.append("  __st_f = figure('visible', 'on', 'dockable', 'off');")
        self.lines.append("  __st_f.default_axes = 'off';")
        self.lines.append("  delete(__st_f.children);")
        self.lines.append("  __st_f.auto_resize = 'off';")
        self.lines.append(
            f"  __st_f.axes_size = [{spec.width} {spec.height}];"
        )
        self.lines.append("  __st_f.background = 1;")
        # Palette is discovered while emitting artists, so headers that need the
        # palette are inserted after a dry pass over the structure.
        body: list[str] = []
        saved_lines = self.lines
        self.lines = body
        axes_vars = []
        for index, ax in enumerate(spec.axes):
            axes_vars.append(self._emit_axes(ax, index))
        self._emit_overlay()
        keep = " ".join([*axes_vars, "__st_ov"])
        self.lines.append(f"  __st_keep = [{keep}];")
        self.lines.append("  __st_ch = __st_f.children;")
        self.lines.append("  for __st_i = 1:size(__st_ch,1)")
        self.lines.append("    __st_c = __st_ch(__st_i);")
        self.lines.append("    __st_found = %f;")
        self.lines.append("    for __st_j = 1:size(__st_keep,2)")
        self.lines.append("      if __st_c == __st_keep(__st_j) then __st_found = %t; end")
        self.lines.append("    end")
        self.lines.append("    if ~__st_found then delete(__st_c); end")
        self.lines.append("  end")
        if render_images:
            self.lines.append(f"  xs2png(__st_f, {_quote(png_path.as_posix())});")
            self.lines.append(f"  xs2svg(__st_f, {_quote(svg_path.as_posix())});")
        if datatips:
            for var, xs, ys in self._line_registry:
                finite = np.flatnonzero(np.isfinite(xs) & np.isfinite(ys))
                if finite.size < 2:
                    continue
                tip_index = int(finite[finite.size // 2]) + 1
                self.lines.append(
                    f"  try datatipCreate({var}, {tip_index}); catch end"
                )
        # Enable the interactive data-tip handler for the desktop Scilab GUI.
        # In the CLI the handler function is not loaded, so this is best-effort;
        # the strings still persist in the .scg and take effect when the GUI opens it.
        self.lines.append(
            "  try __st_f.event_handler = 'datatipEventhandler'; "
            "__st_f.event_handler_enable = 'on'; "
            "__st_f.info_message = 'Click a data point to show its value'; catch end"
        )
        self.lines.append(f"  xsave({_quote(scg_path.as_posix())});")
        self.lines.append("catch")
        self.lines.append(
            "  mprintf('SCILAB_FIGURE_ERROR: %s\\n', lasterror());"
        )
        self.lines.append("  __st_status = 1;")
        self.lines.append("end")
        self.lines.append("exit(__st_status);")
        # Insert the color map after artist emission discovered every colour.
        header = saved_lines + [
            "  // Color map is emitted after the artists so every colour has an index."
        ]
        palette_map = self.palette.emit()
        script = "\n".join(header) + "\n" + "\n".join(body) + "\n"
        script = script.replace(
            "  // Color map is emitted after the artists so every colour has an index.\n",
            "",
        )
        # Place the colour map right after axes_size/background lines.
        marker = "  __st_f.background = 1;\n"
        script = script.replace(
            marker, marker + f"  __st_f.color_map = {palette_map};\n", 1
        )
        return script


def _hidden_process_options() -> dict[str, Any]:
    """Hide only the Windows console; the Scilab figure window uses visible='on'."""
    if os.name != "nt":
        return {}
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return {
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
        "startupinfo": startupinfo,
    }


def _run_scilab(executable: Path, script_path: Path, timeout: float) -> subprocess.CompletedProcess:
    scihome = Path(tempfile.gettempdir()) / "standard-plotting-scilab-home"
    scihome.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(executable),
        "-quit",
        "-scihome",
        str(scihome),
        "-f",
        str(script_path),
    ]
    return subprocess.run(
        cmd,
        cwd=str(script_path.parent),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        check=False,
        **_hidden_process_options(),
    )


def export_scilab_figure(
    fig: Any,
    output_base: Path,
    *,
    timeout: float = 120.0,
    datatips: bool = True,
    render_images: bool = False,
) -> list[Path]:
    """Write the interactive ``.scg`` for a Matplotlib figure.

    By default only ``<base>.scg`` is written; Scilab is not used to re-render
    PNG/SVG because Matplotlib already outputs those files.  Pass
    ``render_images=True`` to additionally write ``.scilab.png`` and
    ``.scilab.svg``.  Requires a local Scilab install (2024.1.0 or 2027.0.0;
    ``WScilex-cli.exe``) or ``SCILAB_BIN`` pointing to it.  The input figure
    must already have its final layout applied; the translation calls
    ``fig.canvas.draw()``.
    """
    executable = find_scilab()
    if executable is None:
        raise ScilabNotFoundError(
            "Scilab executable not found. Install Scilab 2027.0.0 (or 2024.1.0) or set SCILAB_BIN "
            "to WScilex-cli.exe."
        )
    output_base = Path(output_base)
    output_base.parent.mkdir(parents=True, exist_ok=True)
    png_path, svg_path, scg_path = scilab_output_paths(output_base)
    spec = translate_figure(fig)
    with tempfile.TemporaryDirectory(prefix="standard-plotting-scilab-") as temp:
        workdir = Path(temp)
        builder = _ScriptBuilder(spec, workdir)
        script_text = builder.build(png_path, svg_path, scg_path, datatips, render_images)
        script_path = workdir / "render.sce"
        script_path.write_text(script_text, encoding="utf-8", newline="\n")
        completed = _run_scilab(executable, script_path, timeout)
        output = completed.stdout.decode("utf-8", errors="replace") if completed.stdout else ""
        if completed.returncode != 0 or "SCILAB_FIGURE_ERROR" in output:
            raise ScilabRenderError(
                f"Scilab render failed for {output_base.name} "
                f"(exit {completed.returncode}):\n{output[-2000:]}"
            )
    outputs = [scg_path] if not render_images else [png_path, svg_path, scg_path]
    for path in outputs:
        if not path.is_file() or path.stat().st_size == 0:
            raise ScilabRenderError(f"Scilab did not create a valid output: {path}")
    return outputs
