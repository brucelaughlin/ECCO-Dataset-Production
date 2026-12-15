"""Backwards-compatible wrapper: equivalent to ``ecco-docgen compile``."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from document_generator.cli import main  # noqa: E402

if __name__ == '__main__':
    sys.exit(main(['compile', *sys.argv[1:]]))
