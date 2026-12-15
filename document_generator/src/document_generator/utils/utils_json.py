"""Attribute reference tables, dataset groupings, and attribute diagnostics."""

from __future__ import annotations

import json
import logging
from collections import Counter, defaultdict

import xarray as xr

from . import latex_text
from .config import Settings

log = logging.getLogger(__name__)

ATTRIBUTE_TYPES = ('global', 'variable')


def load_json(path) -> list:
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def record_name(record: dict) -> str:
    """Attribute name of a reference record; by convention the first field of each record."""
    return str(next(iter(record.values()))).strip()


# ---------------------------------------------------------------------------
# Attribute inventory
# ---------------------------------------------------------------------------

def collect_attributes(paths: list) -> dict:
    """Return ``{'global': Counter, 'variable': {attr: set(var names)}}`` over all granules.

    The global Counter counts the number of granules carrying each attribute.
    """
    global_counts: Counter = Counter()
    variable_usage: dict = defaultdict(set)
    for path in paths:
        with xr.open_dataset(path, decode_cf=False, decode_times=False, decode_coords=False) as ds:
            global_counts.update(k.strip() for k in ds.attrs)
            for name in ds.variables:
                for k in ds[name].attrs:
                    variable_usage[k.strip()].add(str(name))
    return {'global': global_counts, 'variable': variable_usage}


def write_attribute_tables(settings: Settings, inventory: dict) -> None:
    """Write the global and variable attribute reference tables.

    Rows are taken from the approved attribute JSON files, restricted to the
    attributes that actually occur in the granules being documented.
    """
    static = settings.static
    for attribute_type in ATTRIBUTE_TYPES:
        records = load_json(settings.path(f'{attribute_type}_attributes_json_file'))
        by_name = {record_name(r).lower(): r for r in records}
        present = inventory[attribute_type]

        lines = list(static[f'{attribute_type}_attributes_latex_lines'])
        rowcolor = static[f'{attribute_type}_attribute_rowcolor']
        unlisted = []
        for attribute in sorted(present, key=str.lower):
            record = by_name.get(attribute.lower())
            if record is None:
                unlisted.append(attribute)
                continue
            cells = [latex_text.escape_preserving_markup(v, static['tab_width_cm']) for v in record.values()]
            lines.append(rf'\rowcolor{{{rowcolor}}}')
            lines.append(' & '.join(cells) + r' \\ \hline')
        lines.append(r'\end{longtable}')

        out = settings.path(f'{attribute_type}_attributes_tex_file')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        log.info("Wrote %s attribute table (%d rows)", attribute_type, len(present) - len(unlisted))
        if unlisted:
            log.warning("%d %s attribute(s) found in the granules are not in the approved list %s and were "
                        "left out of the table: %s", len(unlisted), attribute_type,
                        settings.path(f'{attribute_type}_attributes_json_file').name, ', '.join(unlisted))


# ---------------------------------------------------------------------------
# Dataset groupings
# ---------------------------------------------------------------------------

def _join_english(items: list) -> str:
    if len(items) <= 2:
        return ' and '.join(items)
    return ', '.join(items[:-1]) + ', and ' + items[-1]


def introduction_text(grouping: dict, grid_type: str, settings: Settings) -> str:
    """Compose a dataset's introductory paragraph from its grouping entry."""
    texts = settings.static['dataset_text_dict']
    tokens = [t.strip() for t in str(grouping.get('frequency', '')).split(',') if t.strip()]
    verbose = [texts['frequency_dict'][t] for t in texts['frequency_dict'] if t in tokens]

    intro = f"{texts['opening_text']}{grouping['name']}"
    if verbose:
        key = 'time_resolution_single_text' if len(verbose) == 1 else 'time_resolution_multiple_text'
        intro += texts[key].format(frequency_string=_join_english(verbose))
    elif texts.get('time_invariant_frequency_label') in tokens:
        intro += texts['time_resolution_invariant_text']
    else:
        intro += texts['time_resolution_none_text']

    grid_key = f'grid_text_{grid_type}'
    if grid_key in texts:
        intro += texts[grid_key].format(ecco_version_string=settings.version,
                                        version_number=settings.version_number,
                                        release_number=settings.release_number)
    return intro


def load_groupings(settings: Settings, granule_type: str, grid_type: str) -> list:
    """Load the grouping entries for one document section, each with an ``Introduction``."""
    key = f'groupings_{granule_type}_{grid_type}_json_file'
    if key not in settings.static:
        log.warning("No groupings file is configured for %s %s granules; that section is skipped.",
                    granule_type, grid_type)
        return []
    path = settings.path(key)
    if not path.is_file():
        log.error("Groupings file %s not found; the %s %s section is skipped.", path, grid_type, granule_type)
        return []
    groupings = load_json(path)
    for g in groupings:
        if 'filename' not in g or (granule_type == 'variable' and 'name' not in g):
            raise ValueError(f"Grouping entry in {path.name} is missing 'filename'/'name': {g}")
        if granule_type == 'variable' or 'Introduction' not in g:
            g['Introduction'] = introduction_text(g, grid_type, settings)
    return groupings


# ---------------------------------------------------------------------------
# Attribute diagnostics (``ecco-docgen check``)
# ---------------------------------------------------------------------------

def check_attributes(settings: Settings, required_ratio: float = 0.0) -> None:
    """Print how the attributes in the granules compare with the approved attribute lists.

    Reports approved attributes that no granule uses, attributes used but not approved,
    and, per granule, approved attributes it lacks although more than ``required_ratio``
    of granules (global) or variables (variable attributes) carry them.
    """
    paths = [p for files in settings.granules.values() for p in files]
    approved = {t: {record_name(r) for r in load_json(settings.path(f'{t}_attributes_json_file'))}
                for t in ATTRIBUTE_TYPES}
    approved_lower = {t: {a.lower() for a in names} for t, names in approved.items()}

    per_granule = {}
    var_attr_counts: Counter = Counter()
    n_vars = 0
    for path in paths:
        with xr.open_dataset(path, decode_cf=False, decode_times=False, decode_coords=False) as ds:
            variables = {str(v): {k.strip() for k in ds[v].attrs} for v in ds.variables}
            per_granule[path.name] = ({k.strip() for k in ds.attrs}, variables)
            for attrs in variables.values():
                var_attr_counts.update(attrs)
            n_vars += len(variables)
    global_counts = Counter(a for g, _ in per_granule.values() for a in g)

    def section(title):
        print(f"\n{title}\n{'-' * len(title)}")

    print(f"Attribute check: {len(paths)} granules, ECCO {settings.version}, {settings.granules_dir}")
    for t, counts, total in (('global', global_counts, len(paths)), ('variable', var_attr_counts, n_vars)):
        used_lower = {a.lower() for a in counts}
        section(f"Approved {t} attributes used by no granule")
        for a in sorted(approved[t], key=str.lower):
            if a.lower() not in used_lower:
                print(f"  {a}")
        section(f"{t.capitalize()} attributes used but not in the approved list (count of {'granules' if t == 'global' else 'variables'})")
        for a in sorted(counts, key=str.lower):
            if a.lower() not in approved_lower[t]:
                print(f"  {a:40} {counts[a]}/{total}")

    section(f"Per-granule gaps (approved attributes missing although carried by > {required_ratio:.0%} of peers)")
    for name, (global_attrs, variables) in sorted(per_granule.items()):
        missing_global = sorted(a for a in approved['global'] if a in global_counts and a not in global_attrs
                                and global_counts[a] / len(paths) > required_ratio)
        missing_var = defaultdict(list)
        for var, attrs in variables.items():
            for a in approved['variable']:
                if a in var_attr_counts and a not in attrs and var_attr_counts[a] / n_vars > required_ratio:
                    missing_var[a].append(var)
        if missing_global or missing_var:
            print(f"\n  {name}")
            if missing_global:
                print(f"    global: {', '.join(missing_global)}")
            for a in sorted(missing_var):
                print(f"    {a}: {', '.join(sorted(missing_var[a]))}")
