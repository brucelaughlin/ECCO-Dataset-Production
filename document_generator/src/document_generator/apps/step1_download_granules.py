"""Backwards-compatible wrapper: equivalent to ``ecco-docgen download``."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from document_generator.cli import main  # noqa: E402

if __name__ == '__main__':
    sys.exit(main(['download', *sys.argv[1:]]))
