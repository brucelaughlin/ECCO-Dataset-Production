# Configuration file for the Sphinx documentation builder.
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Import the packages from source so the docs build without installing them.
sys.path.insert(0, str(REPO_ROOT / 'src'))
sys.path.insert(0, str(REPO_ROOT / 'document_generator' / 'src'))

# -- Project information -----------------------------------------------------

project = 'ECCO Dataset Production'
copyright = '2025, California Institute of Technology'
author = 'Duncan Bark, Ian Fenty, Jose Gonzales, Odilon Houndegnonto, Greg Moore, Bruce Laughlin'
release = '1.0'

# -- General configuration ---------------------------------------------------

extensions = [
    'sphinx_rtd_theme',
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.intersphinx',
    'sphinxarg.ext',
    'myst_parser',
]

source_suffix = {'.rst': 'restructuredtext', '.md': 'markdown'}
templates_path = ['_templates']
exclude_patterns = []

# Heavy runtime dependencies are not needed to render the API pages.
autodoc_mock_imports = ['ecco_v4_py', 'cartopy', 'cmocean', 'xmitgcm', 'xgcm', 'boto3']
autodoc_member_order = 'bysource'
myst_heading_anchors = 3

intersphinx_mapping = {
    'python': ('https://docs.python.org/3', None),
    'xarray': ('https://docs.xarray.dev/en/stable', None),
}
# -- Options for HTML output -------------------------------------------------

html_theme = 'sphinx_rtd_theme'

# The document generator README is written for GitHub; point its links at the
# equivalent pages of this site when it is included.
_README_LINKS = {
    # A download link, relative to docs/source/document_generator/; Sphinx copies the PDF into the site.
    '](project_notes/known_issues_and_changes.pdf)':
        '](<path:../../../document_generator/project_notes/known_issues_and_changes.pdf>)',
    '](INTERNALS_GUIDE.md)': '](internals.md)',
}


def _rewrite_readme_links(app, relative_path, parent_docname, content):
    if relative_path.name == 'README.md' and relative_path.parent.name == 'document_generator':
        for old, new in _README_LINKS.items():
            content[0] = content[0].replace(old, new)


def setup(app):
    app.connect('include-read', _rewrite_readme_links)
