from document_generator.utils import latex_text as lt


def test_escape_all_specials_single_pass():
    assert lt.escape(r'a_b & 50% {x} #1 ~^|') == (
        r'a\_b \& 50\% \{x\} \#1 \textasciitilde{}\textasciicircum{}\textbar{}')
    # Backslash must not be re-escaped by later replacements.
    assert lt.escape('\\') == r'\textbackslash{}'
    assert lt.escape('$5') == r'\$5'


def test_escape_tab_becomes_space_and_t_is_untouched():
    out = lt.escape('a\tb texttt', tab_width_cm=0.5)
    assert out == r'a\hspace*{0.5cm}b texttt'


def test_control_characters_removed():
    assert '\r' not in lt.escape('x\ry')
    assert '\x07' not in lt.escape('x\x07y')


def test_math_preserved_and_mis_escaped_rho_restored():
    out = lt.escape_preserving_math('pressure of $p_0=-g \rho_{0} z$. 100% sure')
    assert r'$p_0=-g \rho_{0} z$' in out
    assert r'100\% sure' in out


def test_unbalanced_dollar_is_text():
    assert lt.escape_preserving_math('costs $5') == r'costs \$5'


def test_markup_preserved_contents_escaped():
    src = r'see \textbf{Do not} use \texttt{standard_name}; \url{http://x.org/a_b#c} & more'
    out = lt.escape_preserving_markup(src)
    assert r'\textbf{Do not}' in out
    assert r'\texttt{standard\_name}' in out
    assert r'\url{http://x.org/a_b#c}' in out
    assert r'\& more' in out


def test_label_key_is_safe():
    assert lt.label_key('tab', 'native', 'X Y<z>') == 'tab:native:X-Y-z-'
