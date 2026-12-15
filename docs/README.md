# Documentation

The documentation is a [Sphinx](https://www.sphinx-doc.org) site in `docs/source/`, styled with the
Read the Docs theme. It covers the dataset-production tools and the document generator
(`docs/source/document_generator/`).

Most document generator pages are not written here. They are pulled in when the site is built:

| Page | Comes from |
|---|---|
| Usage | `document_generator/README.md` |
| Internals | `document_generator/INTERNALS_GUIDE.md` |
| Command-line reference | the argument parser in `document_generator/src/document_generator/cli.py` |
| Code reference | the docstrings in `document_generator/src/document_generator/**` |

So updating the README, the internals guide, or the code updates the docs. There is nothing to copy.

## Build locally

One-time setup, in any Python 3.10+ environment (a separate virtual environment is fine):

    pip install -r docs/requirements.txt

Build, from the repository root:

    sphinx-build -W -b html docs/source docs/build/html

Then open `docs/build/html/index.html` in a browser (on macOS: `open docs/build/html/index.html`).

`-W` turns warnings into errors, the same as the hosted build. If a build fails, read the first warning
it prints, usually a broken link or a docstring formatting problem.

For automatic rebuilds while editing, `pip install sphinx-autobuild` and then run:

    sphinx-autobuild docs/source docs/build/html

This serves the site at http://127.0.0.1:8000 and reloads on every save.

`docs/build/` is git-ignored. Never commit it.

## Publishing on Read the Docs (later)

The repository already holds everything Read the Docs needs:

- `.readthedocs.yaml` (repository root) is the build configuration (OS, Python version, Sphinx
  config path, `fail_on_warning`).
- `docs/requirements.txt` lists the packages it installs.

The hosted build runs the same command as the local build above. If the local build passes with
`-W`, the hosted one will too.

To publish once the changes are merged into the ECCO-GROUP repository:

1. Sign in at https://readthedocs.org with a GitHub account that has admin rights on
   `ECCO-GROUP/ECCO-Dataset-Production`, or ask a repository admin to do these steps.
2. Choose **Add project**, pick `ECCO-GROUP/ECCO-Dataset-Production`, and accept the defaults.
   Read the Docs finds `.readthedocs.yaml` itself.
3. Read the Docs adds a GitHub webhook. From then on, every push to the default branch rebuilds
   the site at `https://<project-name>.readthedocs.io`.
4. Optional: under *Settings → Pull request builds*, enable previews so each pull request gets
   a temporary copy of the site.

No changes to the documentation sources are needed to publish.
