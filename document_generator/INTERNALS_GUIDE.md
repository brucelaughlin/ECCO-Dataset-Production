# ECCO Document Generator — Internals Guide

Developer notes on how the generator works and how to change it. For usage, see `README.md`.
For known data problems and the change log, see `project_notes/known_issues_and_changes.pdf`.

## 1. What it does

It takes a set of ECCO NetCDF granules and produces the *ECCO Dataset Catalog and Variable
Compendium*, a LaTeX/PDF document. The document contains attribute reference tables, an example CDL
listing per grid type, and one section per dataset, with an overview table plus a table and figure
for each variable.

Design goal: work with **whatever granules it is given**. The ECCO version, grid types and example
granules are read from the granules; configuration is only for overrides.

## 2. Pipeline

```
granules (any layout)
   │  config.load_settings()  – version, grid types, example granules, granule inventory
   ▼
build    latex_outline.build()
   ├─ utils_general.prepare_templates()   universal templates → version workspace, placeholders filled,
   │                                      \input lines added only for sections that exist
   ├─ utils_json.write_attribute_tables() global/variable attribute tables (approved ∩ present)
   ├─ cdf_extract.example_cdl_table()     one CDL listing per grid type
   ├─ cdf_extract.write_filename_conventions()
   └─ cdf_extract.write_section()         per (granule type, grid type): tables + cdf_plotter figures
   ▼
compile  latex_outline.compile_pdf()      pdflatex × N; non-zero exit status on failure
   ▼
files_general/compendium_compilation_output_files/ECCO_<version>_Dataset_Catalog_and_Variable_Compendium.pdf
```

The other steps are `init` (`latex_outline.init_workspace`: creates the workspace and URL list),
`download` (`utils_general.download_granules`) and `check` (`utils_json.check_attributes`).
All of them are run through `cli.py` (`ecco-docgen <step>`).

## 3. Layout

```
document_generator/
├── src/document_generator/
│   ├── cli.py                 command-line entry point (ecco-docgen)
│   ├── apps/                  old step0–3 scripts, now thin wrappers around cli.main
│   └── utils/
│       ├── config.py          Settings, config loading, auto-detection
│       ├── latex_text.py      LaTeX escaping (the only place text is escaped)
│       ├── utils_general.py   filename parsing, granule discovery, download, template prep
│       ├── utils_json.py      attribute tables, groupings + intro text, attribute check
│       ├── cdf_extract.py     CDL rendering and all per-dataset LaTeX
│       ├── cdf_plotter.py     figures
│       └── latex_outline.py   step orchestration and pdflatex
├── tests/                     pytest unit tests (no granules required)
├── project_notes/             known issues & change log (LaTeX + PDF)
└── files_general/
    ├── resource_files/
    │   ├── config_user_ModifyMe/config_user.yaml                 optional overrides
    │   ├── universal_input/config_static_DoNotModifyMe/config_static.yaml
    │   ├── universal_input/template_files/                      LaTeX + coordinate-grouping templates
    │   ├── universal_input/figures/                             logos
    │   └── version_specific/<V#r#>/
    │       ├── input_and_templates/json/attribute_files/        approved attribute lists (per release)
    │       ├── input_and_templates/json/groupings_variables/    dataset groupings (per release)
    │       ├── input_and_templates/latex/                       generated: filled templates
    │       └── output_and_granules/{granules,output/latex,output/figures}
    └── compendium_compilation_output_files/                     PDF + LaTeX logs
```

## 4. Settings and auto-detection (`config.py`)

`load_settings()` returns a `Settings` object that is passed to everything. Precedence for each
value: **command-line argument > `config_user.yaml` > detection**.

| Value | Detection |
|---|---|
| version | the single `V#r#` that appears in the granule filenames. Without a granules dir: the single version workspace that contains granules. |
| granules | every `*.nc` file under the granules directory, at any depth, classified by filename: the grid token after `_ECCO_V#r#_` gives native/latlon/1D, and `GRID_GEOMETRY` marks coordinate granules |
| grid types | the grid types that have granules |
| example granule | the first match from `example_granule_preferred_products`, else the granule with the fewest data variables |

`Settings.path(key)` resolves a path template from `config_static.yaml`, with the version substituted.
`Settings.option(key)` reads a user option and falls back to `USER_DEFAULTS`.
Problems the user can fix raise `ConfigError`, which the CLI prints without a traceback.

## 5. Matching groupings to granules

A grouping entry's `filename` must **equal** the granule's product short name, which is the leading
run of upper-case tokens in the filename (`utils_general.product_short_name`). For example,
`OCEAN_3D_MOMENTUM_TEND_X_mon_mean_…` gives `OCEAN_3D_MOMENTUM_TEND_X`. Exact matching keeps one
product name from matching another that merely contains it. For legacy keys such as
`GRID_GEOMETRY_ECCO`, a prefix match is used as a fallback.

Granules with no matching grouping are reported as warnings. Groupings with no granule are skipped
silently, since a user may legitimately document a subset of the datasets.

Introductions are composed by `utils_json.introduction_text` from `name`, `frequency` and the
`dataset_text_dict` templates in the static config. Coordinate groupings keep the `Introduction`
written in their template.

## 6. LaTeX escaping (`latex_text.py`)

All text that comes from granules or JSON passes through one of three functions. Each makes a single
pass, so nothing gets escaped twice:

- `escape` — plain text (names, units, long names, CDL lines).
- `escape_preserving_math` — attribute `comment`s, which may contain balanced `$…$` math. Inside math,
  a raw carriage return is turned back into `\r` (see issue D-1).
- `escape_preserving_markup` — the curated attribute JSON, which may use `\textbf`, `\texttt`, `\emph`,
  `\textit` and `\url`.

Long identifiers in table name columns are wrapped with `\seqsplit` (seqsplit package, loaded in
`preamble.tex`).

## 7. CDL rendering

`cdf_extract.cdl_lines(var)` gives the declaration (`float32 THETA(time, k, tile, j, i)`) followed by
one `VAR:attr = value` line per attribute, in alphabetical order, with `comment` omitted. Values are
shown exactly as stored: strings in quotes, numbers with `%g`, and arrays comma-separated. Escaping
happens afterwards, in `variable_table`/`example_cdl_table`.

## 8. Figures (`cdf_plotter.py`)

`plot_variable` picks a plot type from the variable's dimensions:

| Dimensions | Plot |
|---|---|
| contain `tile` | `ecco.plot_tiles` (13-tile LLC90 layout); SEA_ICE products use a polar pair |
| contain `latitude`/`longitude` | `ecco.plot_global`, Robinson centred at 200°; SEA_ICE products use a polar pair |
| one vertical dimension (e.g. `drF`) | depth profile |
| one other dimension (1D products) | line plot |
| anything else | no figure (logged) |

Maps show the first time step and the surface level. `WVEL`/`DRHO*` use level 2, because the surface
layer is empty for them.

- **Title suffix:** read from the filename's time token, via `plot_title_time_labels`
  (e.g. `mon_mean` → "Monthly Mean").
- **Colormaps and limits:** taken from `plot_colormap_rules`. Each rule is matched against the
  *product* short name, optionally restricted to certain `variables`. Change these in the static
  config, not in code.
- **On failure:** a failing plot is logged with a traceback and its figure is left out of the
  document. The build itself continues.

Figures are written to `output/figures/<figures_*_dir>/<PRODUCT>/<VAR>.png`, with a thumbnail next to
each. `\includegraphics` uses paths relative to `output/figures`, which is on `TEXINPUTS`.

## 9. Compilation

`compile_pdf` runs pdflatex from the main `.tex` file's directory, with
`TEXINPUTS = latex inputs : generated fragments : universal figures : output figures :`. It runs
`-interaction=nonstopmode -halt-on-error`. A failure raises with the relevant `!` lines and the log path, and
the CLI exits with code 1. After a successful run it warns about duplicate labels and undefined
references.

## 10. Extending

- **New release:** add `version_specific/<V#r#>/input_and_templates/json/{attribute_files,groupings_variables}/`,
  then run `ecco-docgen all --granules-dir …`.
- **New dataset:** add a grouping entry whose `filename` is the product short name.
- **New approved attribute:** add a record (name first) to the attribute JSON.
- **Plot styling:** edit `plot_colormap_rules` / `plot_title_time_labels` in `config_static.yaml`. For
  layout, edit the `_tiles`/`_global_map`/`_polar_pair_*` helpers.
- **New grid type:** add a filename token in `utils_general._GRID_TOKEN_RE`, add it to `config.GRID_TYPES`,
  then add the static-config keys (`*_files_<grid>_dir`, `groupings_*_<grid>_json_file`, `figures_*_<grid>_dir`,
  `*_table_<grid>_tex_file`, `table_section_titles`, `example_*_<grid>`, `grid_text_<grid>`).
- **Document structure:** edit the LaTeX templates in `universal_input/template_files/latex_template_files/`.

## 11. Tests

`pytest` (from `document_generator/`). The tests cover escaping, CDL rendering, table row alignment,
filename parsing, grouping matching, version/grid detection, intro text, colormap rules and template
preparation. They build tiny synthetic granules, so no real data is needed.
