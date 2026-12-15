# ECCO Document Generator

Produces the **ECCO Dataset Catalog and Variable Compendium** (PDF) from ECCO NetCDF granules:
attribute reference tables, example CDL listings, and a section per dataset with a table and a
figure for every variable.

The generator adapts to whatever granules it is given. The ECCO version, the grid types
(native, lat-lon, 1D) and the example granules are all read from the granule files, so a
typical run needs no configuration at all.

Known data issues and the change log are in [`project_notes/known_issues_and_changes.pdf`](project_notes/known_issues_and_changes.pdf).
Developer notes are in [`INTERNALS_GUIDE.md`](INTERNALS_GUIDE.md).

## Setup

1. Install a TeX distribution that provides `pdflatex` (TeX Live, MacTeX, or MiKTeX).
2. From this directory, install the package (this also installs `ecco_v4_py` and the other dependencies):

       pip install -e .

   To use a local ECCOv4-py checkout instead of the released version, also run
   `pip install -e /path/to/ECCOv4-py`.
3. To download granules, add your NASA Earthdata login to `~/.netrc`:

       machine urs.earthdata.nasa.gov
           login YOUR_USERNAME
           password YOUR_PASSWORD

## Usage

    ecco-docgen all --granules-dir /path/to/granules

This builds every LaTeX fragment and figure, then compiles the PDF. The granules can be in any
directory layout; their filenames identify the version, grid type, and product. The PDF is written to
`files_general/compendium_compilation_output_files/ECCO_<version>_Dataset_Catalog_and_Variable_Compendium.pdf`.

Without `--granules-dir`, the version's workspace directory is used:
`files_general/resource_files/version_specific/<version>/output_and_granules/granules/`.

### Steps

| Command | What it does |
|---|---|
| `ecco-docgen init --version V4r6` | Creates the workspace for a version and a `granules_to_download.txt` to fill with URLs |
| `ecco-docgen download` | Downloads every URL in `granules_to_download.txt` into the workspace |
| `ecco-docgen build` | Writes the LaTeX fragments and figures |
| `ecco-docgen compile` | Runs `pdflatex` to produce the PDF |
| `ecco-docgen all` | `build` followed by `compile` |
| `ecco-docgen check` | Compares the attributes in the granules with the approved attribute lists |

Useful options (`ecco-docgen --help` lists them all):

- `--grid-types native latlon` documents only these grid types.
- `--reuse-figures` keeps existing figures instead of regenerating them (faster re-runs).
- `--version V4r6` sets the version explicitly. This is needed only when it cannot be detected.
- `-v` shows debug messages.

`python -m document_generator.cli` works in place of `ecco-docgen`. The old
`src/document_generator/apps/step*.py` scripts still work and call the same steps.

### Optional configuration

`files_general/resource_files/config_user_ModifyMe/config_user.yaml` holds optional overrides
(version, grid types, example granules, overwrite behaviour, number of pdflatex passes). Command-line
options take precedence over this file, and the file takes precedence over auto-detection.

## Inputs for a new ECCO release

Each release has its own folder: `files_general/resource_files/version_specific/<version>/input_and_templates/json/`.

- `attribute_files/global_attributes.json` and `attribute_files/variable_attributes.json` hold the
  approved attributes and their descriptions. They may contain simple LaTeX markup:
  `\textbf{}`, `\texttt{}`, `\emph{}`, `\textit{}`, `\url{}`.
- `groupings_variables/groupings_for_{native,latlon,1D}_datasets.json` hold one entry per dataset. The
  `filename` key must equal the product name at the start of the granule filename (e.g.
  `OCEAN_TEMPERATURE_SALINITY`). `name` and `frequency` (e.g. `AVG_DAY, AVG_MON, SNAP` or
  `TIME-INVARIANT`) are used to write the dataset's introduction. An optional `comment` is added as a note.

Granules that match no grouping entry, and attributes missing from the approved lists, are reported
as warnings during `build`.

## Tests

    pip install -e '.[dev]'
    pytest
