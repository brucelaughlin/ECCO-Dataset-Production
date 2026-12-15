"""Turn NetCDF granules into LaTeX: CDL listings, overview tables, and per-variable tables."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import xarray as xr

from . import cdf_plotter, latex_text, utils_general, utils_json
from .config import Settings

log = logging.getLogger(__name__)

MISSING = 'N/A'


def _esc(settings: Settings, text) -> str:
    return latex_text.escape(text, settings.static['tab_width_cm'])


def _esc_math(settings: Settings, text) -> str:
    return latex_text.escape_preserving_math(text, settings.static['tab_width_cm'])


# ---------------------------------------------------------------------------
# CDL rendering
# ---------------------------------------------------------------------------

def format_attr_value(value) -> str:
    """Render an attribute value the way ``ncdump`` shows it (strings quoted, arrays comma-separated)."""
    if isinstance(value, str):
        return f'"{value}"'
    if isinstance(value, (np.ndarray, list, tuple)):
        return ', '.join(format_attr_value(v) for v in np.ravel(value))
    if isinstance(value, (float, np.floating)):
        return f'{value:g}'
    return str(value)


def cdl_lines(var: xr.DataArray) -> list:
    """CDL declaration plus one line per attribute (alphabetical; ``comment`` omitted), unescaped."""
    lines = [f"{var.dtype} {var.name}({', '.join(map(str, var.dims))})"]
    for key in sorted(var.attrs, key=str.lower):
        if key != 'comment':
            lines.append(f"{var.name}:{key} = {format_attr_value(var.attrs[key])}")
    return lines


def classify_variables(ds: xr.Dataset, is_coord: bool) -> list:
    """Names of the variables that get their own detail table, sorted.

    Variable granules: data variables not flagged ``coverage_content_type = coordinate``.
    Grid-geometry granules: all data variables except cell-bounds arrays.
    """
    names = []
    for name in ds.data_vars:
        var = ds[name]
        if is_coord:
            if 'bnds' not in str(name):
                names.append(str(name))
        elif var.attrs.get('coverage_content_type') != 'coordinate':
            names.append(str(name))
    return sorted(names, key=str.lower)


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

def _name_cell(settings: Settings, name: str) -> str:
    # \seqsplit lets long identifiers wrap at any character instead of overflowing the column.
    return rf'\seqsplit{{{_esc(settings, name)}}}'


def field_table(settings: Settings, ds: xr.Dataset, title: str, grid_type: str, label: str) -> list:
    """Overview longtable of a dataset's coordinates and data variables."""
    def rows(names):
        out = []
        for name in names:
            attrs = ds[name].attrs
            long_name = attrs.get('long_name')
            if long_name is None:
                log.warning("%s: variable '%s' has no long_name attribute.", title, name)
            out.append(f"{_name_cell(settings, name)} & {_esc(settings, long_name or MISSING)} & "
                       rf"{_esc(settings, attrs.get('units', '--none--'))} \\ \hline")
        return out

    lines = [
        r'\begin{longtable}{|m{0.22\textwidth}|m{0.54\textwidth}|>{\raggedright\arraybackslash}m{0.15\textwidth}|}',
        rf'\caption{{Coordinates and variables from {_esc(settings, title)} ({grid_type})}}',
        rf'\label{{{label}}} \\',
        r'\hline \endfirsthead \hline \endhead \hline \endfoot \hline \endlastfoot',
        r'\rowcolor{lightgray} \multicolumn{1}{|c|}{\textbf{Coordinates}} & '
        r'\multicolumn{1}{|c|}{\textbf{Description of data coordinates}} & '
        r'\multicolumn{1}{|c|}{\textbf{Unit}} \\ \hline',
        *rows([str(c) for c in ds.coords]),
        r'\rowcolor{lightgray} \multicolumn{1}{|c|}{\textbf{Variables}} & '
        r'\multicolumn{1}{|c|}{\textbf{Description of data variables}} & '
        r'\multicolumn{1}{|c|}{\textbf{Unit}} \\ \hline',
        *rows([str(v) for v in ds.data_vars]),
        r'\end{longtable}',
        '',
    ]
    return lines


def variable_table(settings: Settings, var: xr.DataArray, title: str, grid_type: str, label: str) -> list:
    """Four-column longtable for a single variable: header row, CDL block, comments."""
    attrs = var.attrs
    name = str(var.name)
    long_name = str(attrs.get('long_name', MISSING))
    cdl = [_esc(settings, line) for line in cdl_lines(var)]
    cdl_block = (cdl[0] + r'\\' + ''.join(rf'\hspace*{{0.5cm}}{line}\\' for line in cdl[1:]))

    full_width = r'p{\dimexpr0.88\textwidth+6\tabcolsep\relax}'
    return [
        r'\begin{longtable}{|m{0.11\textwidth}|m{0.22\textwidth}|m{0.41\textwidth}|>{\raggedright\arraybackslash}m{0.14\textwidth}|}',
        rf'\caption{{{_esc(settings, name)} from {_esc(settings, title)} ({grid_type})}}',
        rf'\label{{{label}}} \\',
        r'\hline \endfirsthead \hline \endhead \hline \endfoot \hline \endlastfoot',
        r'\rowcolor{lightgray} \textbf{Storage} & \textbf{Variable Name} & \textbf{Description} & \textbf{Unit} \\ \hline',
        rf'{_esc(settings, var.dtype)} & {_name_cell(settings, name)} & '
        rf'{_esc(settings, long_name[:1].upper() + long_name[1:])} & {_esc(settings, attrs.get("units", MISSING))} \\ \hline',
        r'\multicolumn{4}{|c|}{\cellcolor{lightgray}\textbf{Common Data format Language (CDL) description}} \\ \hline',
        rf'\multicolumn{{4}}{{|{full_width}|}}{{\raggedright\fontfamily{{lmtt}}\selectfont\footnotesize'
        r'\vspace*{0.15cm}' + cdl_block + r'} \\ \hline',
        r'\rowcolor{lightgray} \multicolumn{4}{|c|}{\textbf{Comments}} \\ \hline',
        rf'\multicolumn{{4}}{{|{full_width}|}}{{\footnotesize ' + _esc_math(settings, attrs.get('comment', MISSING)) + r'} \\ \hline',
        r'\end{longtable}',
        '',
    ]


def example_cdl_table(settings: Settings, grid_type: str) -> None:
    """Write the CDL-style listing of the example granule for one grid type."""
    path = settings.example_granules[grid_type]
    ds = utils_general.open_granule(path, raw=True)
    static = settings.static
    tab = static['tab_char']

    def row(text: str, depth: int, colour: str | None = None) -> list:
        out = [rf'\rowcolor{{{colour}}}'] if colour else []
        out.append(rf"\hangindent={(depth + 1) * static['tab_width_cm']}cm\hangafter1")
        out.append(_esc_math(settings, tab * depth + text) + r'\\')
        return out

    lines = [r'\begin{longtable}{|p{0.95\textwidth}|}',
             *static[f'example_table_first_latex_lines_{grid_type}'],
             rf'\noindent granule: \hfill {_esc(settings, path.name)}\hfill\null \\',
             r'\hline', r'dimensions: \\', r'\hline']
    for dim, size in ds.sizes.items():
        lines += row(f'{dim} = {size}', 1, 'YellowGreen')
    lines += [r'\hline', r'coordinates: \\', r'\hline']
    for name in ds.coords:
        var = ds[name]
        decl, *attr_lines = cdl_lines(var)
        lines += row(decl, 1, 'Apricot')
        lines += [l for a in attr_lines for l in row(a, 2, 'Apricot')]
    lines += [r'\hline', r'data variables: \\', r'\hline']
    for name in ds.data_vars:
        var = ds[name]
        if var.attrs.get('coverage_content_type') == 'coordinate':
            continue
        decl, *attr_lines = cdl_lines(var)
        lines += row(decl, 1)
        lines += [l for a in attr_lines for l in row(a, 2)]
    lines.append(r'\end{longtable}')

    utils_general.write_latex_lines_to_file(lines, settings.path(f'example_{grid_type}_table_tex_file'))
    log.info("Wrote example CDL table for %s (%s)", grid_type, path.name)


def filename_convention_entries(settings: Settings, paths: list) -> list:
    """Example-filename bullet points for the filenames-conventions section."""
    lines = []
    for path in paths:
        with xr.open_dataset(path, decode_cf=False, decode_times=False, decode_coords=False) as ds:
            summary = str(ds.attrs.get('summary', '')).strip()
        first_sentence = summary.split('. ')[0].rstrip('.') + '.' if summary else MISSING
        lines += [r'\par', _esc(settings, path.stem), r'\begin{itemize}',
                  rf'    \item {_esc(settings, first_sentence)}', r'\end{itemize}']
    return lines


def write_filename_conventions(settings: Settings) -> None:
    """Append example filenames (example granules + grid geometry files) to the conventions section."""
    examples = [settings.example_granules[g] for g in settings.grid_types if g in settings.example_granules]
    examples += [p for g in settings.grid_types for p in settings.granules_of('coordinate', g)]
    target = settings.path('input_tex_filenames_conventions')
    with open(target, 'a', encoding='utf-8') as f:
        f.write('\n'.join(filename_convention_entries(settings, examples)) + '\n')


# ---------------------------------------------------------------------------
# Dataset sections
# ---------------------------------------------------------------------------

def match_granule(grouping_key: str, paths: list) -> Path | None:
    """Granule whose product short name equals the grouping's ``filename`` key.

    Exact matching avoids, e.g., ``OCEAN_3D_MOMENTUM_TEND_X`` capturing
    ``OCEAN_3D_MOMENTUM_TEND_X_DISS``. When several granules share a product
    (different dates), the alphabetically first is used.
    """
    for path in paths:
        if utils_general.product_short_name(path.name) == grouping_key:
            return path
    for path in paths:  # legacy keys (e.g. "GRID_GEOMETRY_ECCO") were written as filename prefixes
        if path.name.startswith(grouping_key):
            return path
    return None


def write_section(settings: Settings, granule_type: str, grid_type: str) -> None:
    """Generate the .tex section (and figures) for one (granule type, grid type) pair."""
    is_coord = granule_type == 'coordinate'
    paths = settings.granules_of(granule_type, grid_type)
    groupings = utils_json.load_groupings(settings, granule_type, grid_type)
    figure_dir = settings.path(f'figures_{granule_type}_{grid_type}_dir')
    overwrite = settings.option('figure_generation_overwrite_switch')
    section_title = settings.static['table_section_titles'][f'{granule_type}_{grid_type}']

    lines = [rf'\section{{{_esc(settings, section_title)}}}']
    matched = set()
    for grouping in groupings:
        key = grouping['filename']
        path = match_granule(key, paths)
        if path is None:
            log.debug("Grouping '%s' (%s %s) has no granule; skipped.", key, grid_type, granule_type)
            continue
        matched.add(path)
        ds = utils_general.open_granule(path)
        product = utils_general.product_short_name(path.name) or key

        lines += [
            rf'\subsection{{{_esc(settings, key)}}}',
            r'\subsubsection{Overview}',
            r'\newp',
            _esc(settings, grouping['Introduction']),
            r'\par\medskip',
        ]
        if grouping.get('comment'):
            lines += [_esc(settings, f"Note: {grouping['comment']}"), r'\par\medskip']
        lines += field_table(settings, ds, key, grid_type,
                             latex_text.label_key('tab', grid_type, granule_type, key, 'fields'))
        lines.append(r'\newp')

        for name in classify_variables(ds, is_coord):
            var = ds[name]
            heading = f"{_esc(settings, name)} ({grid_type})"
            lines += [r'\pagebreak', rf'\subsubsection{{{heading}}}']
            lines += variable_table(settings, var, key, grid_type,
                                    latex_text.label_key('tab', grid_type, granule_type, key, name))
            try:
                figure = cdf_plotter.plot_variable(settings, ds, var, path.name, product, grid_type,
                                                   figure_dir / product, overwrite)
            except Exception:
                log.exception("Plotting %s from %s failed; the figure is omitted.", name, path.name)
                figure = None
            if figure is not None:
                lines += [
                    r'\begin{figure}[H]', r'\centering',
                    rf'\includegraphics[width=0.9\textwidth,height=0.75\textheight,keepaspectratio]'
                    rf'{{{figure.relative_to(settings.path("output_figures_dir_relative")).as_posix()}}}',
                    rf'\caption{{{heading}}}',
                    rf"\label{{{latex_text.label_key('fig', grid_type, granule_type, key, name)}}}",
                    r'\end{figure}',
                ]
            lines.append(r'\newpage')
        log.info("  %-45s %d variables", key, len(classify_variables(ds, is_coord)))

    for path in paths:
        if path not in matched:
            log.warning("Granule %s matches no entry in the %s %s groupings file; it is not documented.",
                        path.name, grid_type, granule_type)

    utils_general.write_latex_lines_to_file(lines, settings.path(f'{granule_type}_table_{grid_type}_tex_file'))
