"""Command-line interface: ``ecco-docgen <step> [options]``."""

from __future__ import annotations

import argparse
import logging
import sys
import time

from .utils import config, latex_outline, utils_general, utils_json

log = logging.getLogger('document_generator')

STEPS = ('init', 'download', 'build', 'compile', 'all', 'check')


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog='ecco-docgen',
        description="Generate the ECCO Dataset Catalog and Variable Compendium from ECCO NetCDF granules.",
        epilog="Steps: init (create workspace + URL list), download (fetch granules), build (LaTeX + figures), "
               "compile (PDF), all (build + compile), check (compare granule attributes with the approved lists). "
               "Settings not given on the command line come from config_user.yaml, then from the granules themselves.")
    p.add_argument('step', choices=STEPS)
    p.add_argument('--version', dest='ecco_version', metavar='V#r#',
                   help="ECCO version to document, e.g. V4r6 (default: detected from granule filenames)")
    p.add_argument('--granules-dir', metavar='DIR',
                   help="directory containing the granules, in any layout (default: the version's workspace)")
    p.add_argument('--grid-types', nargs='+', choices=config.GRID_TYPES,
                   help="limit the document to these grid types (default: all grid types present)")
    p.add_argument('--reuse-figures', action='store_true', help="keep existing figure files instead of regenerating")
    p.add_argument('--overwrite-downloads', action='store_true', help="re-download granules that already exist")
    p.add_argument('--new-url-list', action='store_true', help="(init) archive and replace an edited granules_to_download.txt")
    p.add_argument('--pdflatex-passes', type=int, metavar='N', help="number of pdflatex passes (default 2)")
    p.add_argument('--required-ratio', type=float, default=0.0,
                   help="(check) only report a missing attribute if more than this fraction of peers carry it")
    p.add_argument('-v', '--verbose', action='store_true', help="show debug messages")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format='%(levelname)-7s %(message)s')
    for noisy in ('matplotlib', 'PIL', 'fontTools', 'urllib3'):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    overrides = {
        'figure_generation_overwrite_switch': False if args.reuse_figures else None,
        'granule_download_overwrite_switch': True if args.overwrite_downloads else None,
        'url_list_overwrite_switch': True if args.new_url_list else None,
        'num_pdflatex_calls': args.pdflatex_passes,
    }
    started = time.time()
    try:
        discover = args.step in ('build', 'all', 'check')
        settings = config.load_settings(version=args.ecco_version, granules_dir=args.granules_dir,
                                        grid_types=args.grid_types, user_overrides=overrides, discover=discover)
        if args.step == 'init':
            latex_outline.init_workspace(settings)
        elif args.step == 'download':
            failures = utils_general.download_granules(settings)
            if failures:
                log.error("%d download(s) failed.", failures)
                return 1
        elif args.step == 'check':
            utils_json.check_attributes(settings, args.required_ratio)
        else:
            if args.step in ('build', 'all'):
                latex_outline.build(settings)
            if args.step in ('compile', 'all'):
                latex_outline.compile_pdf(settings)
    except (config.ConfigError, RuntimeError, FileNotFoundError) as e:
        log.error("%s", e)
        return 1
    log.info("Done in %.0f s.", time.time() - started)
    return 0


if __name__ == '__main__':
    sys.exit(main())
