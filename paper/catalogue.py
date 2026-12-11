"""Write the catalogue of the data resources, part of Supplementary Material S2.

Reviewer 2 asks for a table of the 23 data resources, in the manuscript or as
supplementary material (R2.2), reviewer 4 for a catalogue discoverable in the
API (R4.10): the catalogue is the output of ``pf.listwhom(detailed=True)``,
read from the JSON descriptors without a network connection, to which it adds
the period each archived copy covers, as the README of the release gives it,
and the temporal resolution of the records, measured on the source files.
``make catalogue`` writes ``supplementary/S2-catalogue.csv`` and the Markdown
of S2 again; ``tests/test_paper.py`` fails when the catalogue no longer
follows ``pf.listwhom(detailed=True)`` or the README.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import csv
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
README = ICI.parent / 'README.md'
CSV = ICI / 'supplementary' / 'S2-catalogue.csv'
LISTWHOM = ['disease', 'provider', 'iso3', 'granularity', 'licence', 'availability']
COLUMNS = ['resource'] + LISTWHOM + ['period', 'resolution']
# The step between two records, measured on the source files by the audit of
# the revision (resolution.py: the step between two values and, for a running
# total, between two changes of value and the weekdays they fall on); every
# resource not listed is daily.
RESOLUTION = {
    'dgs': 'weekly',
    'measles-usa': 'irregular, about weekly',
    'minciencia': 'irregular, twice a week',
    'mpoxgh': 'weekly',
    'owid': ('daily; cases, deaths and excess mortality weekly '
             '(cases and deaths given daily, changing on Sundays only)'),
    'spf': 'daily; tests weekly, reproduction number irregular, about weekly',
    'sumeau': 'weekly',
}


def periods(path=README):
    """Return the period of each resource, as the README of the release gives it.

    Parameters
    ----------
    path : pathlib.Path, optional
        The README, at the root of the repository by default.

    Returns
    -------
    dict
        The text of the column *Period (archived data)*, by resource key.
    """
    lines = path.read_text(encoding='utf-8').splitlines()
    head = next(i for i, ln in enumerate(lines) if ln.startswith('| Key |'))
    column = [c.strip() for c in lines[head].strip('|').split('|')].index(
        'Period (archived data)')
    found = {}
    for ln in lines[head + 2:]:
        if not ln.startswith('|'):
            break
        cells = [c.strip() for c in ln.strip('|').split('|')]
        found[re.sub(r'`', '', cells[0])] = cells[column]
    return found


def rows(whom, period=None):
    """Return the rows of the catalogue, one per data resource.

    Parameters
    ----------
    whom : pandas.DataFrame
        What ``pf.listwhom(detailed=True)`` returns.
    period : dict, optional
        The period of each resource; read from the README when omitted.

    Returns
    -------
    list of dict
        One row per resource, in the order of ``whom``, with the columns of
        ``S2-catalogue.csv``.
    """
    period = periods() if period is None else period
    return [{'resource': db, **{c: str(entry[c]) for c in LISTWHOM},
             'period': period.get(db, ''), 'resolution': RESOLUTION.get(db, 'daily')}
            for db, entry in whom.iterrows()]


def read(path=CSV):
    """Return the rows of ``S2-catalogue.csv``.

    Parameters
    ----------
    path : pathlib.Path, optional
        The catalogue, in ``supplementary/`` by default.

    Returns
    -------
    list of dict
        Its rows, as ``csv.DictReader`` gives them.
    """
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def write(path=CSV):
    """Write the catalogue from ``pf.listwhom(detailed=True)``, then S2 again.

    Parameters
    ----------
    path : pathlib.Path, optional
        The catalogue, in ``supplementary/`` by default.

    Returns
    -------
    bool
        Whether the catalogue changed.
    """
    import pyvoa.front as pf

    new = rows(pf.listwhom(detailed=True))
    changed = not path.exists() or read(path) != new
    if changed:
        with open(path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(new)
    sys.path.insert(0, str(ICI))
    import manifest
    with open(manifest.SORTIE / 'S2-archive-manifest.csv', newline='', encoding='utf-8') as f:
        files = list(csv.DictReader(f))
    (manifest.SORTIE / 'S2-archive-manifest.md').write_text(manifest.markdown(files),
                                                            encoding='utf-8')
    return changed


if __name__ == '__main__':
    changed = write(Path(sys.argv[1]) if len(sys.argv) > 1 else CSV)
    print('catalogue ' + ('written' if changed else 'unchanged'))
