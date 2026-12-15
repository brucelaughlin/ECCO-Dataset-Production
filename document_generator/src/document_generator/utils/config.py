"""Configuration loading, path resolution, and auto-detection of run settings."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
STATIC_CONFIG_FILE = PROJECT_ROOT / 'files_general/resource_files/universal_input/config_static_DoNotModifyMe/config_static.yaml'
USER_CONFIG_FILE = PROJECT_ROOT / 'files_general/resource_files/config_user_ModifyMe/config_user.yaml'

GRID_TYPES = ('native', 'latlon', '1D')
GRANULE_TYPES = ('coordinate', 'variable')
VERSION_RE = re.compile(r'V(\d+)r(\d+)')

USER_DEFAULTS = {
    'url_list_overwrite_switch': False,
    'granule_download_overwrite_switch': False,
    'figure_generation_overwrite_switch': True,
    'num_pdflatex_calls': 2,
}


class ConfigError(Exception):
    """Raised for user-correctable configuration problems."""


def parse_version(text: str) -> tuple[int, int] | None:
    m = VERSION_RE.search(text)
    return (int(m.group(1)), int(m.group(2))) if m else None


def load_yaml(path: Path) -> dict:
    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


@dataclass
class Settings:
    root: Path
    static: dict
    user: dict
    version: str
    granules_dir: Path
    granules: dict = field(default_factory=dict)       # (granule_type, grid_type) -> [Path]
    grid_types: list = field(default_factory=list)
    example_granules: dict = field(default_factory=dict)  # grid_type -> Path

    def path(self, key: str) -> Path:
        return self.root / self.static[key].format(ecco_version_string=self.version)

    def option(self, key: str):
        value = self.user.get(key)
        return USER_DEFAULTS.get(key) if value is None else value

    @property
    def version_number(self) -> int:
        return parse_version(self.version)[0]

    @property
    def release_number(self) -> int:
        return parse_version(self.version)[1]

    def granules_of(self, granule_type: str, grid_type: str) -> list:
        return self.granules.get((granule_type, grid_type), [])

    def active_sections(self) -> list:
        """(granule_type, grid_type) pairs that have granules, in document order."""
        return [(gt, grid) for grid in self.grid_types for gt in GRANULE_TYPES if self.granules_of(gt, grid)]


def _workspace_granules_dir(root: Path, static: dict, version: str) -> Path:
    return root / static['user_generated_granules_dir_relative'].format(ecco_version_string=version)


def _infer_version(root: Path, static: dict, granules_dir: Path | None) -> str:
    from . import utils_general  # local import: utils_general imports this module

    if granules_dir is not None:
        versions = {f'V{v}r{r}' for p in utils_general.find_granule_files(granules_dir)
                    if (vr := parse_version(p.name)) for v, r in [vr]}
        if len(versions) == 1:
            return versions.pop()
        raise ConfigError(f"Could not determine the ECCO version from granule filenames in {granules_dir} "
                          f"(found: {sorted(versions) or 'none'}). Pass --version or set 'ecco_version_string'.")

    version_root = root / static['user_generated_granules_dir_relative'].split('{ecco_version_string}')[0]
    candidates = sorted(d.name for d in version_root.iterdir() if d.is_dir() and VERSION_RE.fullmatch(d.name)) \
        if version_root.is_dir() else []
    with_granules = [v for v in candidates
                     if utils_general.find_granule_files(_workspace_granules_dir(root, static, v))]
    choice = with_granules if with_granules else candidates
    if len(choice) == 1:
        return choice[0]
    raise ConfigError(f"Could not determine which ECCO version to document (candidates: {choice or 'none'}). "
                      f"Pass --version or set 'ecco_version_string' in {USER_CONFIG_FILE.name}.")


def load_settings(version: str | None = None,
                  granules_dir: str | Path | None = None,
                  grid_types: list | None = None,
                  user_overrides: dict | None = None,
                  discover: bool = True) -> Settings:
    """Load both config files, apply overrides, and (optionally) discover granules.

    Precedence for every setting: explicit argument > config_user.yaml > auto-detection.
    """
    from . import utils_general

    static = load_yaml(STATIC_CONFIG_FILE)
    user = load_yaml(USER_CONFIG_FILE) if USER_CONFIG_FILE.is_file() else {}
    user.update({k: v for k, v in (user_overrides or {}).items() if v is not None})

    granules_dir = Path(granules_dir).expanduser().resolve() if granules_dir else None
    version = version or user.get('ecco_version_string') or _infer_version(PROJECT_ROOT, static, granules_dir)
    if not VERSION_RE.fullmatch(str(version)):
        raise ConfigError(f"ECCO version '{version}' is not of the form V#r# (e.g. V4r6).")

    settings = Settings(
        root=PROJECT_ROOT, static=static, user=user, version=str(version),
        granules_dir=granules_dir or _workspace_granules_dir(PROJECT_ROOT, static, str(version)),
    )
    if not discover:
        return settings

    settings.granules = utils_general.discover_granules(settings)
    present = [g for g in GRID_TYPES if settings.granules_of('variable', g) or settings.granules_of('coordinate', g)]
    requested = grid_types or user.get('grid_types_considered')
    if requested:
        unknown = [g for g in requested if g not in GRID_TYPES]
        if unknown:
            raise ConfigError(f"Unknown grid type(s) {unknown}; allowed: {list(GRID_TYPES)}.")
        for g in requested:
            if g not in present:
                log.warning("Grid type '%s' was requested but no %s granules were found; skipping it.", g, g)
        settings.grid_types = [g for g in GRID_TYPES if g in requested and g in present]
    else:
        settings.grid_types = present
    if not settings.grid_types:
        raise ConfigError(f"No granules found in {settings.granules_dir}. "
                          "Run the download step, or place/symlink granule files there (or pass --granules-dir).")

    for grid in settings.grid_types:
        configured = user.get(f'example_granule_{grid}')
        variable_granules = settings.granules_of('variable', grid)
        if configured:
            matches = [p for p in variable_granules if p.name == str(configured).strip()]
            if not matches:
                raise ConfigError(f"example_granule_{grid} = '{configured}' was not found among the {grid} "
                                  f"variable granules in {settings.granules_dir}.")
            settings.example_granules[grid] = matches[0]
        elif variable_granules:
            settings.example_granules[grid] = utils_general.pick_example_granule(
                variable_granules, static.get('example_granule_preferred_products'))

    versions_seen = {VERSION_RE.search(p.name).group() for files in settings.granules.values()
                     for p in files if VERSION_RE.search(p.name)}
    if versions_seen - {settings.version}:
        log.warning("Documenting ECCO %s, but some granule filenames indicate other versions: %s",
                    settings.version, sorted(versions_seen - {settings.version}))

    log.info("ECCO version: %s | granules: %s | grid types: %s", settings.version, settings.granules_dir,
             ', '.join(settings.grid_types))
    for grid, path in settings.example_granules.items():
        log.info("Example %s granule: %s", grid, path.name)
    return settings
