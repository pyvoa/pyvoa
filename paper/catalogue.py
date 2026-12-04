"""Write the rows of the catalogue table of the manuscript from pyvoa itself.

Reviewer 2 asks for a table of the 23 data resources (R2.2), reviewer 4 for
a catalogue discoverable in the API (R4.10): the table of Section 2.1.1 is
the output of ``pf.listwhom(detailed=True)``, read from the JSON descriptors
without a network connection. ``make catalogue`` writes its rows between the
two marker lines of ``main.tex``; the header, the caption and the notes stay
written by hand. ``tests/test_paper.py`` fails when the rows no longer match.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import sys
from pathlib import Path

MAIN = Path(__file__).resolve().parent / 'main.tex'
BEGIN = '% catalogue: rows written by catalogue.py from pf.listwhom(detailed=True)'
END = '% end of catalogue'
# iso3 and granularity share a column, so that the table fits a page
COLUMNS = ['disease', 'provider', ('iso3', 'granularity'), 'licence', 'availability']
SPECIAL = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#',
           '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}',
           '^': r'\textasciicircum{}'}


def latex(text):
    """Return a string with the characters LaTeX reserves escaped.

    Parameters
    ----------
    text : str
        The text of one cell.

    Returns
    -------
    str
        The same text, ready to be typeset.
    """
    return ''.join(SPECIAL.get(c, c) for c in str(text))


def rows(whom):
    """Return the rows of the table, one line of LaTeX per data resource.

    Parameters
    ----------
    whom : pandas.DataFrame
        What ``pf.listwhom(detailed=True)`` returns.

    Returns
    -------
    list of str
        One row per resource, in the order of ``whom``.
    """
    def cell(entry, column):
        if isinstance(column, tuple):
            return ', '.join(latex(entry[c]) for c in column)
        return latex(entry[column])

    return [r'\texttt{' + latex(db) + '} & '
            + ' & '.join(cell(entry, c) for c in COLUMNS) + r' \\'
            for db, entry in whom.iterrows()]


def block(text):
    """Return the lines between the two marker lines of the manuscript.

    Parameters
    ----------
    text : str
        The manuscript.

    Returns
    -------
    list of str
        The rows written there.

    Raises
    ------
    ValueError
        If either marker line is missing.
    """
    lines = text.splitlines()
    start, end = lines.index(BEGIN), lines.index(END)
    return lines[start + 1:end]


def write(path=MAIN):
    """Write the rows of ``pf.listwhom(detailed=True)`` into the manuscript.

    Parameters
    ----------
    path : pathlib.Path, optional
        The manuscript, ``main.tex`` beside this script by default.

    Returns
    -------
    bool
        Whether the rows changed.
    """
    import pyvoa.front as pf

    text = path.read_text(encoding='utf-8')
    new = rows(pf.listwhom(detailed=True))
    if block(text) == new:
        return False
    lines = text.splitlines(keepends=True)
    start = next(i for i, ln in enumerate(lines) if ln.rstrip('\n') == BEGIN)
    end = next(i for i, ln in enumerate(lines) if ln.rstrip('\n') == END)
    lines[start + 1:end] = [r + '\n' for r in new]
    path.write_text(''.join(lines), encoding='utf-8')
    return True


if __name__ == '__main__':
    changed = write(Path(sys.argv[1]) if len(sys.argv) > 1 else MAIN)
    print('catalogue rows ' + ('written' if changed else 'unchanged'))
