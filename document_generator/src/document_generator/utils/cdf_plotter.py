"""Figure generation for each documented variable."""

from __future__ import annotations

import copy
import logging
from pathlib import Path

import matplotlib

matplotlib.use('Agg')

import cartopy.crs as ccrs  # noqa: E402
import cmocean  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import xarray as xr  # noqa: E402
from mpl_toolkits.axisartist.axislines import AxesZero  # noqa: E402
from PIL import Image  # noqa: E402

from . import utils_general  # noqa: E402
from .config import Settings  # noqa: E402

log = logging.getLogger(__name__)

try:
    import ecco_v4_py as ecco
except ImportError:  # reported when a plot is first needed
    ecco = None

CENTER_X = 0.5
# Variables that are identically zero or NaN in the surface layer; plot the next level instead.
SUBSURFACE_VARIABLES = ('WVEL', 'DRHO')


# ---------------------------------------------------------------------------
# Styling helpers
# ---------------------------------------------------------------------------

def get_colormap(name: str):
    if name in cmocean.cm.cmap_d:
        return copy.copy(cmocean.cm.cmap_d[name])
    return copy.copy(plt.get_cmap(name))


def symmetric_limits(cmin: float, cmax: float, factor: float = 1.0) -> tuple:
    bound = max(abs(cmin), abs(cmax)) * factor
    return -bound, bound


def color_settings(settings: Settings, product: str, var_name: str, data, mark_missing: bool = False) -> tuple:
    """(colormap, cmin, cmax) from the first matching rule in ``plot_colormap_rules``."""
    finite = np.asarray(data, dtype=float)
    finite = finite[np.isfinite(finite)]
    cmin, cmax = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
    cmap_name = settings.static.get('plot_default_colormap', 'jet')

    for rule in settings.static.get('plot_colormap_rules', []):
        if not any(token in product for token in rule['match']):
            continue
        if 'variables' in rule and var_name not in rule['variables']:
            continue
        cmap_name = rule['colormap']
        if 'symmetric_factor' in rule:
            cmin, cmax = symmetric_limits(cmin, cmax, rule['symmetric_factor'])
        if 'limits' in rule:
            cmin, cmax = rule['limits']
        break

    if cmin == cmax:  # constant fields (e.g. masks of a single value) still need a valid range
        cmin, cmax = cmin - 0.5, cmax + 0.5
    cmap = get_colormap(cmap_name)
    if mark_missing:
        # Grey land cells on tile plots; cartopy cannot wrap lat-lon maps when 'bad' is opaque.
        cmap.set_bad(color='dimgray')
    return cmap, cmin, cmax


def select_plot_slice(var: xr.DataArray) -> tuple:
    """First time step and (sub)surface level. Returns (slice, 1-based level or None)."""
    data = var.isel(time=0) if 'time' in var.dims else var
    level = None
    for dim in ('k', 'k_l', 'k_u', 'k_p1', 'Z'):
        if dim in data.dims:
            k = 1 if any(s in str(var.name) for s in SUBSURFACE_VARIABLES) and data.sizes[dim] > 1 else 0
            data = data.isel({dim: k})
            level = k + 1
            break
    return data, level


def add_titles(fig, var: xr.DataArray, title_suffix: str | None, level: int | None,
               footer: str, y_sub: float, y_footer: float) -> None:
    """Bold title above a (possibly multi-line) subtitle whose bottom sits at ``y_sub``."""
    title = str(var.name) + (f' ({title_suffix})' if title_suffix else '')
    subtitle_lines = [str(var.attrs.get('long_name', ''))]
    if level is not None:
        subtitle_lines.append(f'(vertical level = {level})')
    fig.text(CENTER_X, y_sub, '\n'.join(subtitle_lines), ha='center', va='bottom', fontsize=12)
    # Stack the title above however many subtitle lines there are (12 pt font, ~1.3 line spacing).
    line_height = 12 * 1.3 / 72 / fig.get_size_inches()[1]
    fig.text(CENTER_X, y_sub + len(subtitle_lines) * line_height + 0.2 * line_height, title,
             ha='center', va='bottom', weight='bold', fontsize=16)
    fig.text(CENTER_X, y_footer, footer, ha='center', fontsize=11, wrap=True)


def _require_ecco():
    if ecco is None:
        raise ImportError("ecco_v4_py is required for native and lat-lon plots: pip install ecco_v4_py")


# ---------------------------------------------------------------------------
# Plot types
# ---------------------------------------------------------------------------

def _polar_pair_native(ds, data, cmap, cmin, cmax, units):
    _require_ecco()
    for position, lat_lim in ((1, 45), (2, -65)):
        fig, ax, _, cbar, *_ = ecco.plot_proj_to_latlon_grid(
            ds.XC, ds.YC, data, plot_type='pcolormesh', dx=2, dy=2, lat_lim=lat_lim,
            projection_type='stereo', show_colorbar=True, less_output=True, cmap=cmap,
            subplot_grid=[1, 2, position], cmin=cmin, cmax=cmax)
        box, axpos = cbar.ax.get_position(), ax.get_position()
        cbar.ax.set_position([box.x0, axpos.y0, box.width, axpos.height])
        cbar.set_label(units)
    fig = plt.gcf()
    fig.set_size_inches(12, 6)
    return fig


def _polar_pair_latlon(ds, data, cmap, cmin, cmax, units):
    _require_ecco()
    fig = plt.gcf()
    fig.set_size_inches(12, 6)
    for position, projection, lat_lim in ((1, ccrs.NorthPolarStereo(), 45), (2, ccrs.SouthPolarStereo(), -65)):
        ax = plt.subplot(1, 2, position, projection=projection)
        ecco.plot_pstereo(ds.longitude, ds.latitude, data, 4326, cmap=cmap, cmin=cmin, cmax=cmax,
                          show_colorbar=True, colorbar_label=units, ax=ax, lat_lim=lat_lim)
        cax = fig.axes[-1]
        box, axpos = cax.get_position(), ax.get_position()
        cax.set_position([box.x0, axpos.y0, box.width, axpos.height])
    return fig


def _tiles(data, cmap, cmin, cmax, units):
    _require_ecco()
    fig, _ = ecco.plot_tiles(data, cmin=cmin, cmax=cmax, fig_num=0, cmap=cmap, show_colorbar=True,
                             show_tile_labels=False, fig_size=8, cbar_label=units or '',
                             show_cbar_label=bool(units))
    cbar_ax = fig.axes[-1]
    box, axpos = cbar_ax.get_position(), fig.axes[-2].get_position()
    cbar_ax.set_position([box.x0, axpos.y0, box.width, axpos.height * 5])
    # Arrows indicating the local tile x/y orientation.
    arrows = fig.add_axes([0.1, 0.08, 0.75, 0.8], axes_class=AxesZero)
    for direction in ('xzero', 'yzero'):
        arrows.axis[direction].set_axisline_style('-|>')
        arrows.axis[direction].set_visible(True)
    for direction in ('left', 'right', 'bottom', 'top'):
        arrows.axis[direction].set_visible(False)
    arrows.set_xticks([])
    arrows.set_yticks([])
    arrows.set_xlabel('tiles x-axis', fontsize=24)
    arrows.set_ylabel('tiles y-axis', fontsize=24)
    arrows.set_facecolor('none')
    return fig


def _global_map(ds, data, cmap, cmin, cmax, units):
    _require_ecco()
    fig = plt.gcf()
    fig.set_size_inches(12, 6)
    ax = plt.subplot(1, 1, 1, projection=ccrs.Robinson(central_longitude=200))
    _, _, cbar = ecco.plot_global(ds.longitude, ds.latitude, data, data_epsg_code=4326, cmin=cmin, cmax=cmax,
                                  ax=ax, cmap=cmap, show_colorbar=True, colorbar_label=units)
    box, axpos = cbar.ax.get_position(), ax.get_position()
    cbar.ax.set_position([box.x0, axpos.y0, box.width, axpos.height])
    return fig


def _depth_profile(ds, var):
    fig = plt.gcf()
    fig.set_size_inches(8, 9)
    depth = ds[var.dims[0]]
    plt.plot(var.values, depth.values)
    plt.xlabel(f"{var.attrs.get('long_name', var.name)} [{var.attrs.get('units', '')}]")
    plt.ylabel(f"{depth.attrs.get('long_name', depth.name)} [{depth.attrs.get('units', '')}]")
    plt.grid(alpha=0.3)
    return fig


def _line(var):
    var.plot()
    fig = plt.gcf()
    fig.set_size_inches(12, 6)
    return fig


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def plot_variable(settings: Settings, ds: xr.Dataset, var: xr.DataArray, granule_name: str, product: str,
                  grid_type: str, output_dir: Path, overwrite: bool) -> Path | None:
    """Create (or reuse) the figure for one variable. Returns its path, or None if it has no plot."""
    figure_path = Path(output_dir) / f"{str(var.name).replace(' ', '_')}.png"
    if figure_path.exists() and not overwrite:
        return figure_path

    units = var.attrs.get('units', '')
    suffix = utils_general.time_label(granule_name, settings)
    footer = granule_name.removesuffix(settings.static['granule_file_suffix'])
    is_sea_ice = product.startswith('SEA_ICE')
    horizontal = {'tile', 'j', 'i', 'j_g', 'i_g', 'latitude', 'longitude'}
    vertical = {'Z', 'k', 'k_l', 'k_u', 'k_p1'}

    plt.close('all')
    try:
        if not (set(var.dims) & horizontal):
            # Time series (1D products) and vertical profiles (e.g. drF) are line plots.
            if var.ndim == 1 and var.dims[0] in vertical:
                fig = _depth_profile(ds, var)
            elif var.ndim == 1:
                fig = _line(var)
            else:
                log.info("No plot for %s: dimensions %s are not plottable.", var.name, var.dims)
                return None
            add_titles(fig, var, suffix if grid_type == '1D' else None, None, footer, 0.93, -0.02)
        elif 'tile' in var.dims:
            data, level = select_plot_slice(var)
            cmap, cmin, cmax = color_settings(settings, product, str(var.name), data, mark_missing=not is_sea_ice)
            if is_sea_ice:
                fig = _polar_pair_native(ds, data, cmap, cmin, cmax, units)
                add_titles(fig, var, suffix, level, footer, 0.80, 0.13)
            else:
                fig = _tiles(data, cmap, cmin, cmax, units)
                add_titles(fig, var, suffix, level, footer, 0.89, -0.02)
        else:
            data, level = select_plot_slice(var)
            cmap, cmin, cmax = color_settings(settings, product, str(var.name), data)
            if is_sea_ice:
                fig = _polar_pair_latlon(ds, data, cmap, cmin, cmax, units)
                add_titles(fig, var, suffix, level, footer, 0.80, 0.1)
            else:
                fig = _global_map(ds, data, cmap, cmin, cmax, units)
                add_titles(fig, var, suffix, level, footer, 0.86, 0.1)

        figure_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(figure_path, dpi=300, facecolor='w', bbox_inches='tight', pad_inches=0.05)
    finally:
        plt.close('all')

    make_thumbnail(settings, figure_path)
    return figure_path


def make_thumbnail(settings: Settings, figure_path: Path) -> None:
    size = settings.static['thumbnail_size']
    thumb = figure_path.with_name(figure_path.stem + settings.static['thumbnail_path_modifier_string'] + figure_path.suffix)
    with Image.open(figure_path) as image:
        image.thumbnail((size, size), resample=Image.Resampling.BOX)
        image.save(thumb, format='PNG')
