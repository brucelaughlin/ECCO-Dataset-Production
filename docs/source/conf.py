# Configuration file for the Sphinx documentation builder.
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# On Read the Docs, link to whichever repository the site is built from (a fork or
# ECCO-GROUP); local builds link to the ECCO-GROUP repository.
_clone_url = os.environ.get('READTHEDOCS_GIT_CLONE_URL',
                            'https://github.com/ECCO-GROUP/ECCO-Dataset-Production.git')
GITHUB_USER, GITHUB_REPO = re.search(r'github\.com[:/]([^/]+)/(.+?)(?:\.git)?/?$', _clone_url).groups()
GITHUB_URL = f'https://github.com/{GITHUB_USER}/{GITHUB_REPO}'
GITHUB_BRANCH = os.environ.get('READTHEDOCS_GIT_IDENTIFIER', 'main')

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

# "Edit on GitHub" link at the top of each page.
html_context = {
    'display_github': True,
    'github_user': GITHUB_USER,
    'github_repo': GITHUB_REPO,
    'github_version': GITHUB_BRANCH,
    'conf_py_path': '/docs/source/',
}

# Lets any page link to the repository with `GitHub repository`_.
rst_epilog = f'\n.. _GitHub repository: {GITHUB_URL}\n'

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


def _fill_github_url(app, pagename, templatename, context, doctree):
    # Pages that include another file set `github_url` with placeholders so their
    # "Edit on GitHub" link opens the included file, in whichever repository is being built.
    url = context.get('meta', {}).get('github_url') if context.get('meta') else None
    if url:
        context['meta'] = dict(context['meta'])
        context['meta']['github_url'] = url.format(user=GITHUB_USER, repo=GITHUB_REPO, branch=GITHUB_BRANCH)


def setup(app):
    app.connect('include-read', _rewrite_readme_links)
    app.connect('html-page-context', _fill_github_url)
