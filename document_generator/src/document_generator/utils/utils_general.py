"""Granule discovery, downloading, filename parsing, and template preparation."""

from __future__ import annotations

import logging
import netrc
import re
from datetime import datetime
from pathlib import Path

import requests
import xarray as xr

from .config import Settings

log = logging.getLogger(__name__)

# Grid-type tokens as they appear in ECCO filenames/URLs, e.g. "_ECCO_V4r6_native_llc0090.nc".
_GRID_TOKEN_RE = re.compile(r'_ECCO_V\d+r\d+_(native|latlon|lat-lon|1D)(?=[_.])', re.IGNORECASE)
_TIME_TOKEN_RE = re.compile(r'_(day_mean|mon_mean|day_snap|mon_snap|snap)(?=[_.])')


def write_latex_lines_to_file(latex_lines: list, output_file) -> None:
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    Path(output_file).write_text('\n'.join(latex_lines) + '\n', encoding='utf-8')


def open_granule(path, raw: bool = False) -> xr.Dataset:
    """Open a granule fully into memory and release the file handle.

    ``raw=True`` disables CF decoding so attribute values (e.g. ``_FillValue``)
    are reported exactly as stored in the file.
    """
    kwargs = dict(decode_times=False, decode_cf=False, decode_coords=False, decode_timedelta=False) if raw else {}
    with xr.open_dataset(path, **kwargs) as ds:
        return ds.load()


# ---------------------------------------------------------------------------
# Filename parsing
# ---------------------------------------------------------------------------

def grid_type_from_name(name: str) -> str | None:
    m = _GRID_TOKEN_RE.search(name)
    if not m:
        return None
    token = m.group(1).lower().replace('-', '')
    return '1D' if token == '1d' else token


def is_coordinate_name(name: str, settings: Settings) -> bool:
    return settings.static['url_coordinate_substring'] in name


def product_short_name(name: str) -> str:
    """Leading upper-case portion of an ECCO filename, e.g. ``OCEAN_TEMPERATURE_SALINITY``."""
    tokens = []
    for token in Path(name).name.split('_'):
        if token == 'ECCO' or not token.isupper():
            break
        tokens.append(token)
    return '_'.join(tokens)


def time_label(name: str, settings: Settings) -> str | None:
    """Human-readable averaging label (e.g. 'Monthly Mean') from the filename's time token."""
    m = _TIME_TOKEN_RE.search(name)
    if not m:
        return None
    for token, label in settings.static.get('plot_title_time_labels', {}).items():
        if token in m.group(1):
            return label
    return None


# ---------------------------------------------------------------------------
# Granule discovery
# ---------------------------------------------------------------------------

def find_granule_files(directory) -> list:
    directory = Path(directory)
    if not directory.exists():
        return []
    return sorted(p for p in directory.rglob('*.nc') if p.is_file() and not p.name.startswith('.'))


def discover_granules(settings: Settings) -> dict:
    """Classify every granule under the granules directory by (granule_type, grid_type).

    Classification uses the ECCO filename convention, so any directory layout works.
    """
    found: dict = {}
    seen_names: dict = {}
    for path in find_granule_files(settings.granules_dir):
        grid = grid_type_from_name(path.name)
        if grid is None:
            log.warning("Skipping %s: grid type (native/latlon/1D) not recognisable from its filename.", path.name)
            continue
        if path.name in seen_names:
            log.warning("Duplicate granule %s (also at %s); using the first.", path, seen_names[path.name])
            continue
        seen_names[path.name] = path
        granule_type = 'coordinate' if is_coordinate_name(path.name, settings) else 'variable'
        found.setdefault((granule_type, grid), []).append(path)
    for key in found:
        found[key].sort(key=lambda p: p.name)
    return found


def pick_example_granule(paths: list, preferred_products: list) -> Path:
    """Choose a granule for the example CDL table.

    The first preferred product present wins; otherwise the granule with the fewest
    data variables (the most compact example), ties broken alphabetically.
    """
    by_product = {product_short_name(p.name): p for p in sorted(paths, reverse=True)}
    for product in preferred_products or []:
        if product in by_product:
            return by_product[product]

    def n_vars(p):
        try:
            with xr.open_dataset(p, decode_cf=False, decode_times=False, decode_coords=False) as ds:
                return len(ds.data_vars) or 10 ** 6
        except Exception:  # unreadable files are never preferred
            return 10 ** 9
    return min(sorted(paths), key=n_vars)


# ---------------------------------------------------------------------------
# Downloading
# ---------------------------------------------------------------------------

def read_url_list(path: Path) -> list:
    urls = []
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            urls.append(line)
    return urls


def download_granules(settings: Settings) -> int:
    """Download every URL in the version's ``granules_to_download.txt``. Returns the number of failures."""
    url_file = settings.path('granules_url_list_file_relative')
    if not url_file.is_file():
        raise FileNotFoundError(f"{url_file} not found; run the 'init' step first.")
    urls = read_url_list(url_file)
    if not urls:
        log.warning("No URLs listed in %s; nothing to download.", url_file)
        return 0

    hostname = settings.static['remote_server_hostname']
    try:
        auth_info = netrc.netrc().authenticators(hostname)
    except (FileNotFoundError, netrc.NetrcParseError) as e:
        raise RuntimeError(f"Could not read ~/.netrc ({e}). See the README for Earthdata login setup.") from e
    if not auth_info:
        raise RuntimeError(f"No entry for {hostname} in ~/.netrc. See the README for Earthdata login setup.")
    login, _, password = auth_info

    failures = 0
    overwrite = settings.option('granule_download_overwrite_switch')
    with requests.Session() as session:
        session.auth = (login, password)
        for url in urls:
            name = Path(url.split('?')[0]).name
            grid = grid_type_from_name(name)
            if grid is None:
                log.error("Cannot tell the grid type of %s from its name; skipping.", url)
                failures += 1
                continue
            granule_type = 'coordinate' if is_coordinate_name(name, settings) else 'variable'
            dir_key = f'{granule_type}_files_{grid}_dir'
            if dir_key not in settings.static:
                log.error("No destination directory configured for %s %s granules (%s); skipping.", grid, granule_type, name)
                failures += 1
                continue
            dest_dir = settings.path(dir_key)
            dest = dest_dir / name
            if dest.exists() and not overwrite:
                log.info("Already present, skipping: %s", name)
                continue
            dest_dir.mkdir(parents=True, exist_ok=True)
            partial = dest.with_suffix(dest.suffix + '.part')
            try:
                with session.get(url, stream=True, timeout=120) as response:
                    response.raise_for_status()
                    with open(partial, 'wb') as fd:
                        for chunk in response.iter_content(chunk_size=1 << 20):
                            fd.write(chunk)
                partial.replace(dest)
                log.info("Downloaded %s", name)
            except requests.exceptions.RequestException as e:
                partial.unlink(missing_ok=True)
                log.error("Failed to download %s: %s", url, e)
                failures += 1
    return failures


# ---------------------------------------------------------------------------
# Template preparation
# ---------------------------------------------------------------------------

def placeholder_map(settings: Settings) -> dict:
    now = datetime.now()
    v, r = settings.version_number, settings.release_number
    return {
        "ISSUE-DATE-placeholder": f"{now.strftime('%B')} {now.day}, {now.year}",
        "V-NUM-r-NUM-PROPER-ENGLISH-UPPERCASE-placeholder": f"Version {v} Release {r}",
        "V-NUM-r-NUM-PROPER-ENGLISH-LOWERCASE-placeholder": f"version {v} release {r}",
        "V-NUM-r-NUM-placeholder": settings.version,
    }


def fill_placeholders(text: str, settings: Settings) -> str:
    for placeholder, value in placeholder_map(settings).items():
        text = text.replace(placeholder, value)
    return text


def prepare_templates(settings: Settings) -> None:
    """Copy the universal LaTeX/JSON templates into the version workspace, filling placeholders.

    The main document and the file-structure section are extended with ``\\input`` lines
    only for the sections that will actually be generated, so the document compiles for
    any combination of grid types.
    """
    static = settings.static
    sections = settings.active_sections()

    for file_type, suffix in (('latex', '.tex'), ('json', '.json')):
        src_dir = settings.root / static[f'{file_type}_template_files']
        dst_dir = settings.path(f'{file_type}_modified_input_files')
        dst_dir.mkdir(parents=True, exist_ok=True)
        for src in sorted(src_dir.iterdir()):
            if not src.is_file() or src.suffix != suffix or src.name.startswith('.'):
                continue
            content = src.read_text(encoding='utf-8')

            if src.name == static['example_tables_tex_file_name']:
                for grid in settings.grid_types:
                    if grid in settings.example_granules:
                        content += ''.join(static['example_tables_tex_file_lines_to_append'][grid])

            if src.name == static['compendium_tex_file_name']:
                for granule_type, grid in sections:
                    content += f"\n\\input{{{Path(static[f'{granule_type}_table_{grid}_tex_file']).name}}}"
                content += "\n\\input{closing_statement.tex}\n\\end{document}\n"

            (dst_dir / src.name).write_text(fill_placeholders(content, settings), encoding='utf-8')
