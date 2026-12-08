"""Write the manifest of the archived files pyvoa reads (Supplementary Material S2).

Reviewers 2 and 4 of the SoftwareX revision ask what exactly a release reads
when it reproduces its numbers (R2.5, R4.2): S2 lists every file a release of
pyvoa reads from the Zenodo archive, the data of each resource and the
reference files of the geographic layer, with its record, DOI and MD5
checksum. The files and their checksums come from
``scripts/archive_manifest.py``, which writes ``pyvoa/archive.json``, the
checksums the package ships: ``make -C paper manifest`` writes both, S2 and
``archive.json``, from the same answers of the Zenodo API, so that they
cannot differ. ``python -I manifest.py --md`` writes the Markdown again from
the CSV alone, without the network.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import csv
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
SORTIE = ICI / 'supplementary'
sys.path.insert(0, str(ICI.parent / 'scripts'))
# the files and their checksums: what pyvoa/archive.json holds; data_files
# is read by tests/test_paper.py through this module
from archive_manifest import (  # noqa: E402
    ARCHIVE,
    checked_rows,
    data_files,  # noqa: F401
    report,
    write_archive,
)

sys.path.remove(str(ICI.parent / 'scripts'))

COLUMNS = ['kind', 'resource', 'part', 'source', 'record', 'doi', 'file', 'size', 'md5',
           'cache']


def _code(x):
    return f'`{x}`' if x else ''


def markdown(rows):
    """Return S2 as Markdown, from the rows of its CSV.

    Parameters
    ----------
    rows : list of dict
        The rows of ``S2-archive-manifest.csv``, as ``csv.DictReader`` gives
        them.

    Returns
    -------
    str
        The table of the files, each DOI a link to its record.
    """
    lines = ['# Supplementary Material S2: the archived files pyvoa reads', '',
             ('Every file a release of pyvoa reads from the Zenodo archive: the data of '
              'each resource (one row per dataset of its descriptor) and the reference '
              'files of the geographic layer. *Source*: the original address of the file; '
              '*record*: the Zenodo record it is read from, its DOI a link to it; *MD5*: '
              'its checksum, as Zenodo gives it. Written by `paper/manifest.py`, '
              'with `pyvoa/archive.json`.'), '',
             '| Kind | Resource | Part | Record | DOI | File | Size | MD5 | Source |',
             '|---|---|---|---|---|---|---:|---|---|']
    for r in rows:
        doi = f"[{r['doi']}](https://doi.org/{r['doi']})" if r['doi'] else ''
        lines.append(f"| {r['kind']} | `{r['resource']}` | {r['part']} | {r['record']} "
                     f"| {doi} | {_code(r['file'])} | {r['size']} | {_code(r['md5'])} "
                     f"| <{r['source']}> |")
    return '\n'.join(lines) + '\n'


def main():
    """Write the manifest, CSV and Markdown, and say what does not match.

    With ``--md``, only write the Markdown again, from the CSV kept.
    """
    if '--md' in sys.argv[1:]:
        with open(SORTIE / 'S2-archive-manifest.csv', newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        (SORTIE / 'S2-archive-manifest.md').write_text(markdown(rows), encoding='utf-8')
        print(f"-> {(SORTIE / 'S2-archive-manifest.md').relative_to(ICI.parent)}")
        return True
    rows, problems = checked_rows()
    SORTIE.mkdir(exist_ok=True)
    with open(SORTIE / 'S2-archive-manifest.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    (SORTIE / 'S2-archive-manifest.md').write_text(markdown(rows), encoding='utf-8')
    write_archive(rows)
    print(f"-> {(SORTIE / 'S2-archive-manifest.md').relative_to(ICI.parent)}, "
          f"{ARCHIVE.relative_to(ICI.parent)}")
    report(rows, problems)
    return not problems


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
