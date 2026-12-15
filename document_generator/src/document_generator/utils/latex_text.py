"""Escaping of arbitrary text for safe inclusion in LaTeX source."""

import re

_SPECIAL = {
    '\\': r'\textbackslash{}',
    '&': r'\&',
    '%': r'\%',
    '$': r'\$',
    '#': r'\#',
    '_': r'\_',
    '{': r'\{',
    '}': r'\}',
    '~': r'\textasciitilde{}',
    '^': r'\textasciicircum{}',
    '|': r'\textbar{}',
    '<': r'\textless{}',
    '>': r'\textgreater{}',
}
_SPECIAL_RE = re.compile('|'.join(re.escape(k) for k in _SPECIAL))
_CONTROL_RE = re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')

# Commands that may appear in hand-written JSON descriptions and are passed through verbatim.
_ALLOWED_COMMAND_RE = re.compile(r'\\(textbf|texttt|emph|textit|url)\{[^{}]*\}')


def _clean(text) -> str:
    text = '' if text is None else str(text)
    # Granule metadata sometimes contains control characters (e.g. a raw carriage
    # return where "\r" in "\rho" was mis-escaped upstream); LaTeX cannot typeset them.
    return _CONTROL_RE.sub(' ', text.replace('\r\n', '\n'))


def escape(text, tab_width_cm: float = 0.5) -> str:
    """Escape every LaTeX special character; tabs become horizontal space."""
    text = _SPECIAL_RE.sub(lambda m: _SPECIAL[m.group()], _clean(text))
    return text.replace('\t', rf'\hspace*{{{tab_width_cm}cm}}')


def escape_preserving_math(text, tab_width_cm: float = 0.5) -> str:
    """Escape text but keep balanced ``$...$`` segments as LaTeX math."""
    raw = '' if text is None else str(text).replace('\r\n', '\n')
    parts = raw.split('$')
    if len(parts) % 2 == 0:
        # Unbalanced dollar signs cannot be math; treat everything as text.
        return escape(text, tab_width_cm)
    # Inside math, a carriage return is almost certainly a mis-escaped "\r" (e.g. "\rho"); restore it.
    return '$'.join(
        _clean(part.replace('\r', '\\r')) if i % 2 else escape(part, tab_width_cm)
        for i, part in enumerate(parts)
    )


def escape_preserving_markup(text, tab_width_cm: float = 0.5) -> str:
    """Escape text but keep simple formatting commands (``\\textbf{..}``, ``\\url{..}``, ...).

    Intended for curated inputs such as the attribute-description JSON files,
    which deliberately contain a small amount of LaTeX markup.
    """
    text = _clean(text)
    out, pos = [], 0
    for m in _ALLOWED_COMMAND_RE.finditer(text):
        out.append(escape(text[pos:m.start()], tab_width_cm))
        command, argument = m.group(1), m.group()[len(m.group(1)) + 2:-1]
        if command == 'url':
            out.append(m.group())
        else:
            out.append(rf'\{command}{{{escape(argument, tab_width_cm)}}}')
        pos = m.end()
    out.append(escape(text[pos:], tab_width_cm))
    return ''.join(out)


def label_key(*parts) -> str:
    """Build a LaTeX \\label key from arbitrary strings."""
    return ':'.join(re.sub(r'[^A-Za-z0-9_.-]+', '-', str(p)) for p in parts)
