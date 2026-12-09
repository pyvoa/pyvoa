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

COLUMNS = ['kind', 'resource', 'part', 'source', 'record', 'doi', 'published', 'file',
           'size', 'md5', 'cache']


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
        A summary and one row per resource: its files, its Zenodo records,
        each DOI a link, and their publication dates; the files one by one
        are in the CSV it names.
    """
    data = [r for r in rows if r['kind'] == 'data']
    geo = [r for r in rows if r['kind'] == 'geography']
    live = [r for r in data if not r['record']]
    lines = ['# Supplementary Material S2: the archived files pyvoa reads', '',
             '## In short', '',
             (f"For R2.5 and R4.2: the {len(rows)} files a release of pyvoa reads, "
              f"{len(data)} data files, one per dataset of the descriptors, and "
              f"{len(geo)} reference files of the geographic layer. All are read from "
              "Zenodo records"
              + (f", except the {len(live)} files of `{live[0]['resource']}`, read from "
                 "its provider" if live else '')
              + ". Each archived file is named by its record and its MD5 checksum, which "
              "pyvoa ships and checks on every file it reads from the archive, to detect a "
              "corrupted or substituted copy. A record is a snapshot of the provider's file "
              "on the day it was published; a mirror refreshed for a release gets a new "
              "record, the earlier one staying available."), '',
             '## By resource', '',
             '| Resource | Files | Zenodo record | Published |',
             '|---|---:|---|---|']
    groups = {}
    for r in rows:
        key = (r['resource'], '') if r['kind'] == 'data' else ('geographic layer', r['record'])
        groups.setdefault(key, []).append(r)
    order = sorted(k for k in groups if k[0] != 'geographic layer')
    order += sorted((k for k in groups if k[0] == 'geographic layer'),
                    key=lambda k: -len(groups[k]))
    for key in order:
        rs = groups[key]
        r = next((x for x in rs if x['record']), None)
        if r is None:
            record, published = 'none: read from its provider', ''
        else:
            record = (f"[{r['record']}](https://doi.org/{r['doi']})" if r['doi']
                      else r['record'])
            published = r.get('published', '')
        name = key[0] if key[0] == 'geographic layer' else f'`{key[0]}`'
        lines.append(f"| {name} | {len(rs)} | {record} | {published} |")
    lines += ['', '## Data file', '',
              ('- `S2-archive-manifest.csv`: one row per file: its kind and resource, its '
               'original address, its record, DOI and publication date, its name in the '
               'record, its size and its MD5 checksum, as Zenodo gives them; '
               '`pyvoa/archive.json` holds the same checksums.'), '']
    return '\n'.join(lines)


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
