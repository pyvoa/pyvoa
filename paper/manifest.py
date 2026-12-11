"""Write the manifest of the archived files pyvoa reads (Supplementary Material S2).

S2 opens on the catalogue of the data resources (R2.2, R4.10), which
``catalogue.py`` writes to ``S2-catalogue.csv``; this module gives it in the
Markdown, ahead of the files.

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

CATALOGUE = SORTIE / 'S2-catalogue.csv'
# the acronyms of the providers, which the catalogue names in full elsewhere
ACRONYMS = ('DGS: Direção-Geral da Saúde; DSSG: Data Science for Social Good; INRB/UMIE: '
            'modelling unit of the Institut National de Recherche Biomédicale; INSP: '
            'Institut National de Santé Publique; UKHSA: UK Health Security Agency; '
            "SUM'Eau: French wastewater surveillance network.")
COLUMNS = ['kind', 'resource', 'part', 'source', 'record', 'doi', 'published', 'file',
           'size', 'md5', 'cache']


def catalogue_lines(resources):
    """Return the catalogue of the data resources as Markdown lines.

    Parameters
    ----------
    resources : list of dict
        The rows of ``S2-catalogue.csv``, as ``csv.DictReader`` gives them.

    Returns
    -------
    list of str
        A section with one row per resource and the notes of its columns.
    """
    lines = ['## The data resources', '',
             (f"For R2.2 and R4.10: the {len(resources)} data resources of the release, as "
              "`pf.listwhom(detailed=True)` returns them from the JSON descriptors, without "
              "a network connection, with the period each archived copy covers, as the "
              "README of the release gives it, and the temporal resolution of the records, "
              "measured on the source files. `pf.listwhich()` gives the indicators of the "
              "resource selected, `pf.getwhichinfo()` the definition of each."), '',
             ('| Resource | Disease | Provider | Coverage | Licence | Availability '
              '| Period | Records |'),
             '|---|---|---|---|---|---|---|---|']
    for r in resources:
        cells = [f"`{r['resource']}`", r['disease'], r['provider'],
                 f"{r['iso3']}, {r['granularity']}", r['licence'], r['availability'],
                 r['period'], r['resolution']]
        lines.append('| ' + ' | '.join(c.replace('|', '\\|') for c in cells) + ' |')
    lines += ['',
              ('*Coverage*: the ISO 3166-1 alpha-3 code of the territory (WLD: the world) and '
               'the finest geographic level of the data. *Availability*: archive only, the '
               'provider withdrew all or part of the files; live only, the publisher asks to '
               'be consulted before any republication. *Period*: the dates the archived copy '
               'covers; in live mode, a resource whose provider still publishes goes further. '
               '*Records*: the step between two records of the source files.'), '',
              ACRONYMS, '']
    return lines


def markdown(rows, resources=None):
    """Return S2 as Markdown, from the rows of its CSV and of the catalogue.

    Parameters
    ----------
    rows : list of dict
        The rows of ``S2-archive-manifest.csv``, as ``csv.DictReader`` gives
        them.
    resources : list of dict, optional
        The rows of ``S2-catalogue.csv``; read from that file when omitted,
        and left out when it does not exist.

    Returns
    -------
    str
        A summary, the catalogue of the data resources, and one row per
        resource: its files, its Zenodo records, each DOI a link, and their
        publication dates; the files one by one are in the CSV it names.
    """
    if resources is None and CATALOGUE.exists():
        with open(CATALOGUE, newline='', encoding='utf-8') as f:
            resources = list(csv.DictReader(f))
    data = [r for r in rows if r['kind'] == 'data']
    geo = [r for r in rows if r['kind'] == 'geography']
    live = [r for r in data if not r['record']]
    lines = [('# Supplementary Material S2: the data resources and the archived files '
              'pyvoa reads'), '',
             '## In short', '',
             ((f"For R2.2 and R4.10, the catalogue of the {len(resources)} data resources "
               "of the release; for R2.5 and R4.2, ") if resources else "For R2.5 and R4.2: ")
             + (f"the {len(rows)} files a release of pyvoa reads, "
              f"{len(data)} data files, one per dataset of the descriptors, and "
              f"{len(geo)} reference files of the geographic layer. All are read from "
              "Zenodo records"
              + (f", except the {len(live)} files of `{live[0]['resource']}`, read from "
                 "its provider" if live else '')
              + ". Each archived file is named by its record and its MD5 checksum, which "
              "pyvoa ships and checks on every file it reads from the archive, to detect a "
              "corrupted or substituted copy. A record is a snapshot of the provider's file "
              "on the day it was published; a mirror refreshed for a release gets a new "
              "record, the earlier one staying available."), '']
    lines += catalogue_lines(resources) if resources else []
    lines += ['## The archived files, by resource', '',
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
    lines += ['', '## Data files', '']
    if resources:
        lines.append('- `S2-catalogue.csv`: the catalogue above, one row per data resource.')
    lines += [('- `S2-archive-manifest.csv`: one row per file: its kind and resource, its '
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
