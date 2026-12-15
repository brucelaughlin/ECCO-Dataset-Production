"""Backwards-compatible wrapper: equivalent to ``ecco-docgen check [--required-ratio R]``."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from document_generator.cli import main  # noqa: E402

if __name__ == '__main__':
    args = sys.argv[1:]
    if args and not args[0].startswith('-'):
        args = ['--required-ratio', *args]
    sys.exit(main(['check', *args]))
