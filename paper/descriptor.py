"""Write Supplementary Material S1, the JSON descriptor of a data resource.

Reviewer 4 of the SoftwareX revision asks for a complete descriptor, its
keys, its validation and the limits of the mechanism (R4.5); reviewer 6
asks how far it generalises (R6.3, R6.4). That reference is section 6 of
``CONTRIBUTING.md``, *The JSON descriptor*, where contributors read it: S1
is that section, with the descriptor of ``measles-usa`` given in full, as
``pyvoa/data/measles-usa.json`` ships it, where the guide shortens two of
its strings. ``make -C paper descriptor`` writes
``paper/supplementary/S1-json-descriptor.md``, and its PDF when pandoc and
lualatex are installed; ``tests/test_paper.py`` fails when the Markdown no
longer follows the guide or the descriptor.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
GUIDE = ICI.parent / 'CONTRIBUTING.md'
EXAMPLE = ICI.parent / 'pyvoa' / 'data' / 'measles-usa.json'
SORTIE = ICI / 'supplementary' / 'S1-json-descriptor.md'
HEADING = '### The JSON descriptor'
TITLE = 'Supplementary Material S1: the JSON descriptor of a data resource'
INTRO = (
    'pyvoa describes each data resource (a *database* in the code and below) '
    'by one JSON file, its descriptor, shipped in `pyvoa/data/`: adding a '
    'resource needs no Python code in most cases. This supplement gives a '
    'complete descriptor, that of `measles-usa` as pyvoa ships it, then every '
    'key the parser reads, the order in which its rules apply, how a '
    'descriptor is validated, and the limits of the mechanism. It is section 6 '
    'of `CONTRIBUTING.md` in the repository, *The JSON descriptor*, written '
    'here by `paper/descriptor.py`; a test fails when the two differ.')
# long lines of code are wrapped in the PDF, not cut at the margin, even
# within a string, which the highlighting puts in a group of its own
WRAP = r"""\usepackage{fvextra}
\DefineVerbatimEnvironment{Highlighting}{Verbatim}{breaklines,breakanywhere,breaknonspaceingroup,commandchars=\\\{\}}
"""
# the widths of the columns of the tables in the PDF: pandoc takes them from
# the dashes of the separator line, which the guide keeps short
WIDTHS = {3: '|' + '-' * 18 + '|' + '-' * 52 + '|' + '-' * 30 + '|',
          2: '|' + '-' * 22 + '|' + '-' * 78 + '|'}


def section(guide):
    """Return the section of the contributing guide on the JSON descriptor.

    Parameters
    ----------
    guide : str
        The text of ``CONTRIBUTING.md``.

    Returns
    -------
    str
        The lines after its heading, up to the next section, stripped.
    """
    start = guide.index(HEADING + '\n') + len(HEADING) + 1
    end = re.compile(r'^#{1,3} ', re.MULTILINE).search(guide, start)
    return guide[start:end.start() if end else len(guide)].strip()


def text():
    """Return Supplementary Material S1, in Markdown.

    Returns
    -------
    str
        The title, a paragraph saying what it is and where it comes from, then
        the section of the guide, its JSON example replaced by the shipped
        descriptor.
    """
    body = section(GUIDE.read_text(encoding='utf-8'))
    example = re.compile(r'```json\n.*?\n```', re.DOTALL)
    if len(example.findall(body)) != 1:
        raise ValueError(f'{GUIDE.name}: one JSON example expected under "{HEADING}"')
    shipped = EXAMPLE.read_text(encoding='utf-8').strip()
    body = example.sub(lambda m: '```json\n' + shipped + '\n```', body)
    return f'# {TITLE}\n\n{INTRO}\n\n{body}\n'


def pdf(source):
    """Write the PDF of S1 next to its Markdown, with pandoc and lualatex.

    Parameters
    ----------
    source : pathlib.Path
        The Markdown file.

    Returns
    -------
    pathlib.Path or None
        The PDF, or None when pandoc or lualatex is missing.
    """
    if not (shutil.which('pandoc') and shutil.which('lualatex')):
        return None
    target = source.with_suffix('.pdf')
    header = source.with_name('.S1-header.tex')
    header.write_text(WRAP, encoding='utf-8')
    wide = source.with_name('.S1-pdf.md')
    wide.write_text(re.sub(r'^\|(?:---\|)+$', lambda m: WIDTHS[m.group().count('|') - 1],
                           source.read_text(encoding='utf-8'), flags=re.MULTILINE),
                    encoding='utf-8')
    try:
        subprocess.run(['pandoc', str(wide), '-o', str(target), '--pdf-engine=lualatex',
                        '-H', str(header), '-V', 'geometry:margin=2cm',
                        '-V', 'mainfont=DejaVu Serif', '-V', 'monofont=DejaVu Sans Mono',
                        '-V', 'fontsize=10pt', '-V', 'colorlinks=true'],
                       check=True)
    finally:
        header.unlink()
        wide.unlink()
    return target


def main():
    """Write S1, Markdown then PDF."""
    SORTIE.parent.mkdir(exist_ok=True)
    SORTIE.write_text(text(), encoding='utf-8')
    print(f'-> {SORTIE.relative_to(ICI.parent)}')
    made = pdf(SORTIE)
    print(f'-> {made.relative_to(ICI.parent)}' if made else
          'no PDF: pandoc and lualatex are needed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
