"""The pipeline steps: workspace setup, download, LaTeX/figure generation, and PDF compilation."""

from __future__ import annotations

import datetime
import filecmp
import logging
import os
import shutil
import subprocess
from pathlib import Path

from . import cdf_extract, utils_general, utils_json
from .config import GRANULE_TYPES, GRID_TYPES, Settings

log = logging.getLogger(__name__)


def init_workspace(settings: Settings) -> None:
    """Create the version-specific directory tree and a ``granules_to_download.txt`` to edit."""
    template = settings.root / settings.static['granules_url_list_template_file']
    url_file = settings.path('granules_url_list_file_relative')
    url_file.parent.mkdir(parents=True, exist_ok=True)

    if not url_file.is_file():
        shutil.copy2(template, url_file)
        log.info("Created %s; add the URLs of granules to download.", url_file)
    elif filecmp.cmp(template, url_file, shallow=False):
        log.info("%s is still the unedited template; leaving it in place.", url_file.name)
    elif settings.option('url_list_overwrite_switch'):
        stamp = datetime.datetime.now().strftime('%Y-%m-%dT%H-%M-%S')
        archived = url_file.with_stem(f'{url_file.stem}_movedOn_{stamp}')
        url_file.rename(archived)
        shutil.copy2(template, url_file)
        log.info("Archived the previous URL list as %s and created a fresh %s.", archived.name, url_file.name)
    else:
        log.info("Keeping existing %s (set url_list_overwrite_switch to replace it).", url_file.name)

    for granule_type in GRANULE_TYPES:
        for grid in GRID_TYPES:
            key = f'{granule_type}_files_{grid}_dir'
            if key in settings.static:
                settings.path(key).mkdir(parents=True, exist_ok=True)
    log.info("Granule directories are ready under %s", settings.path('user_generated_granules_dir_relative'))


def build(settings: Settings) -> None:
    """Generate every LaTeX fragment and figure needed to compile the compendium."""
    utils_general.prepare_templates(settings)

    paths = [p for g in settings.grid_types for t in GRANULE_TYPES for p in settings.granules_of(t, g)]
    utils_json.write_attribute_tables(settings, utils_json.collect_attributes(paths))

    for grid in settings.grid_types:
        if grid in settings.example_granules:
            cdf_extract.example_cdl_table(settings, grid)
    cdf_extract.write_filename_conventions(settings)

    for granule_type, grid in settings.active_sections():
        log.info("Writing %s %s section", grid, granule_type)
        cdf_extract.write_section(settings, granule_type, grid)


def compile_pdf(settings: Settings) -> Path:
    """Run pdflatex (``num_pdflatex_calls`` passes). Raises RuntimeError on failure."""
    if shutil.which('pdflatex') is None:
        raise RuntimeError("pdflatex was not found on PATH; install a TeX distribution (TeX Live, MacTeX, MiKTeX).")
    main_tex = settings.path('compendium_tex_filepath')
    if not main_tex.is_file():
        raise RuntimeError(f"{main_tex} not found; run the build step first.")

    out_dir = settings.root / settings.static['final_compendium_files_dir']
    out_dir.mkdir(parents=True, exist_ok=True)
    jobname = settings.static['compendium_pdf_name'].format(ecco_version_string=settings.version)
    search_path = [settings.path('input_tex_dir_relative'), settings.path('output_component_tex_dir_relative'),
                   settings.root / settings.static['universal_figures_dir'], settings.path('output_figures_dir_relative')]
    env = dict(os.environ, TEXINPUTS=os.pathsep.join(str(p) for p in search_path) + os.pathsep)

    passes = max(1, int(settings.option('num_pdflatex_calls')))
    for n in range(1, passes + 1):
        log.info("pdflatex pass %d/%d", n, passes)
        result = subprocess.run(
            ['pdflatex', '-interaction=nonstopmode', '-halt-on-error', '-file-line-error',
             f'-jobname={jobname}', f'-output-directory={out_dir}', str(main_tex)],
            cwd=main_tex.parent, env=env, capture_output=True, text=True, errors='replace')
        if result.returncode != 0:
            errors = [line for line in result.stdout.splitlines() if line.startswith('!') or ':' in line and ' error' in line.lower()]
            raise RuntimeError("pdflatex failed:\n  " + '\n  '.join(errors[-10:] or result.stdout.splitlines()[-20:])
                               + f"\nFull log: {out_dir / (jobname + '.log')}")

    pdf = out_dir / f'{jobname}.pdf'
    log_text = (out_dir / f'{jobname}.log').read_text(errors='replace')
    for warning in ('multiply defined', 'There were undefined references', 'Rerun to get'):
        if warning in log_text:
            log.warning("LaTeX reported '%s'; see %s", warning, out_dir / f'{jobname}.log')
    log.info("Compendium written to %s", pdf)
    return pdf
