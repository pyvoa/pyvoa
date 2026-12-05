"""Write Supplementary Material S3, the agreement of every data resource with its sources.

Reviewers of the SoftwareX revision ask how the harmonised data were checked
against what the providers publish (R1.1, R2.3, R3.1, R4.6, E.1). The network
test ``tests/test_sources.py`` compares every data resource, as pyvoa parses
it, with an independent reading of the same files, and writes what its
comparisons covered as JSON to the file ``PYVOA_SOURCES_REPORT`` names. S3 is
that report: ``make -C paper agreement REPORT=<file>`` copies it to
``paper/supplementary/S3-agreement.json`` and writes, from it,
``S3-agreement.md`` and ``S3-agreement.csv``; without ``REPORT``, the two are
written again from the JSON already there. ``tests/test_paper.py`` fails when
the Markdown no longer follows the JSON, and when the figures the manuscript
gives differ from it.

Standard library only: the consistency job of the CI runs the paper tests
with pytest alone.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import ast
import csv
import io
import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
TEST = ICI.parent / 'tests' / 'test_sources.py'
REPORT = ICI / 'supplementary' / 'S3-agreement.json'
SORTIE = ICI / 'supplementary' / 'S3-agreement.md'
TABLE = ICI / 'supplementary' / 'S3-agreement.csv'
MANIFEST = ICI / 'supplementary' / 'S2-archive-manifest.csv'
COLUMNS = ('resource', 'indicators', 'first', 'last', 'date_totals', 'date_totals_gap',
           'last_values', 'last_values_gap', 'rows', 'set_aside', 'without_place',
           'given_twice_gathered', 'indicator_names')


def left_out():
    """Return the locations each resource sets aside, as ``test_sources.LEFT_OUT`` lists them.

    Read from the source of the test, so that S3 needs neither pandas nor
    pytest.

    Returns
    -------
    dict
        resource -> the sorted names of the locations it sets aside.
    """
    tree = ast.parse(TEST.read_text(encoding='utf-8'))
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and getattr(node.targets[0], 'id', None) == 'LEFT_OUT'):
            return {db: sorted(names) for db, names in ast.literal_eval(node.value).items()}
    raise LookupError(f'no LEFT_OUT in {TEST}')


def unarchived():
    """Return the resources S2 lists without a Zenodo record: read from their provider."""
    with MANIFEST.open(encoding='utf-8', newline='') as handle:
        return sorted({r['resource'] for r in csv.DictReader(handle)
                       if r['kind'] == 'data' and not r['record']})


def totals(report):
    """Return the figures of a report over every resource.

    Parameters
    ----------
    report : dict
        The report ``tests/test_sources.py`` writes: ``run`` and ``databases``.

    Returns
    -------
    dict
        resources, indicators, date_totals, last_values, rows, set_aside,
        without_place, gathered, and the largest relative gap, ``gap``.
    """
    dbs = report['databases'].values()
    return {
        'resources': len(report['databases']),
        'indicators': sum(len(e['variables']) for e in dbs),
        'date_totals': sum(e['totals'] for e in dbs),
        'last_values': sum(e['last_values'] for e in dbs),
        'rows': sum(e['rows'] for e in dbs),
        'set_aside': sum(e['left_out'] for e in dbs),
        'without_place': sum(e['no_place'] for e in dbs),
        'gathered': sum(e['gathered'] for e in dbs),
        'gap': max(max(e['totals_gap'], e['last_values_gap']) for e in dbs),
    }


def _n(x):
    return f'{x:,}'


def _gap(x):
    return '0' if x == 0 else f'{x:.1e}'


def text(report):
    """Return S3 as Markdown.

    Parameters
    ----------
    report : dict
        The report ``tests/test_sources.py`` writes.

    Returns
    -------
    str
        The method, the table of the resources, the rows set aside, without a
        place or gathered, and how to reproduce it.
    """
    run, dbs, t = report['run'], report['databases'], totals(report)
    when = f" on {run['date']}" if run.get('date') else ''
    python = f" and Python {run['python']}" if run.get('python') else ''
    live = ', '.join(f'`{db}`' for db in unarchived())
    files = ('the archived files, from the Zenodo records of Supplementary Material S2'
             + (f' ({live}, which has none, from its provider)' if live else '')
             if run['mode'] == 'archive' else 'the current files of the providers')
    intro = (f"Every data resource of pyvoa {run['pyvoa']}, as parsed, compared with an "
             f"independent reading of the same files: {files}. Run{when} with pandas "
             f"{run['pandas']}{python}, at a relative tolerance of {run['rtol']:g}. "
             "Written by `paper/agreement.py` from `S3-agreement.json`, the report of "
             "the network test `tests/test_sources.py`; `S3-agreement.csv` holds the "
             "same table.")
    method = (
        "The second reading, `read_raw()` in the test, opens the files a resource "
        "reads with plain pandas and applies the rules of its JSON descriptor itself "
        "(rows dropped or selected, records given twice, replacements, wide files "
        "made long, composite location names split, territories merged into their "
        "country, increments cumulated); it shares no code with the parser. For "
        "each resource:")
    terms = [
        ("Date totals", ("for each indicator and each date both give, the sum over all "
         "locations of pyvoa's table against the same sum over the raw files. Summing "
         "over the locations keeps the check apart from the geographic matching; a "
         "location that stops resolving shows as a gap.")),
        ("Last values", ("for each pair of a location and an indicator, the last value "
         "`get()` returns against the last value of the parsed table.")),
        ("Largest gap", ("the largest relative difference found, |a − b| / max(|a|, |b|); "
         "a comparison fails beyond the relative tolerance (with an absolute one of "
         "1e-9, for values near zero).")),
        ("Rows", ("the rows of the source files, as the selections of the descriptor "
         "leave them.")),
        ("Set aside", ("rows of locations pyvoa leaves out on purpose, listed below; the "
         "raw reading drops them before comparing.")),
        ("Without a place", ("rows that give no location, such as cases of no known "
         "province; pyvoa leaves them out with a warning giving their share, and the "
         "raw reading alike.")),
        ("Gathered", ("records a source gives twice for one place and one date, which "
         "the descriptor's `keeplast` gathers into one, keeping the last value given, "
         "as the raw reading does.")),
    ]
    rounding = ', floating-point rounding' if 0 < t['gap'] < 1e-12 else ''
    results = (f"{t['resources']} resources, {t['indicators']} indicators: "
               f"{_n(t['date_totals'])} date totals and {_n(t['last_values'])} last "
               f"values compared, the largest relative gap {_gap(t['gap'])}{rounding}.")
    head = ("| Resource | Indicators | Period | Date totals | Largest gap | Last values "
            "| Largest gap | Rows | Set aside | Without a place | Gathered |")
    out = ['# Supplementary Material S3: agreement of the data with their sources', '',
           intro, '', '## What is compared', '', method, '']
    out += [f'- **{term}**: {meaning}' for term, meaning in terms]
    out += ['', '## Results', '', results, '', head,
            '|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for db in sorted(dbs):
        e = dbs[db]
        out.append(f"| `{db}` | {len(e['variables'])} | {e['first'] or ''} – {e['last'] or ''} "
                   f"| {_n(e['totals'])} | {_gap(e['totals_gap'])} | {_n(e['last_values'])} "
                   f"| {_gap(e['last_values_gap'])} | {_n(e['rows'])} | {_n(e['left_out'])} "
                   f"| {_n(e['no_place'])} | {_n(e['gathered'])} |")
    worst_totals = max(e['totals_gap'] for e in dbs.values())
    worst_last = max(e['last_values_gap'] for e in dbs.values())
    out.append(f"| **{t['resources']} resources** | {t['indicators']} | "
               f"| {_n(t['date_totals'])} | {_gap(worst_totals)} | {_n(t['last_values'])} "
               f"| {_gap(worst_last)} | {_n(t['rows'])} | {_n(t['set_aside'])} "
               f"| {_n(t['without_place'])} | {_n(t['gathered'])} |")
    names = left_out()
    out += ['', '## Locations set aside', '']
    for db in sorted(dbs):
        if dbs[db]['left_out']:
            listed = ', '.join(f'"{x}"' for x in names.get(db, []))
            out.append(f"- `{db}`: {_n(dbs[db]['left_out'])} rows, {listed}.")
    out += ['', ("National totals listed among the regions (`covid19india`, `imed`), cases "
                 "of no known state (`covid19india`), Mount Athos, a cruise ship and the "
                 "points of entry (`imed`), cruise ships, Antarctica and the Olympic games "
                 "(`jhu`, `jhu-usa`): none is a unit of the geography."), '',
            '## Rows without a place, records gathered', '']
    for db in sorted(dbs):
        e, said = dbs[db], []
        if e['no_place']:
            said.append(f"{_n(e['no_place'])} rows without a place")
        if e['gathered']:
            said.append(f"{_n(e['gathered'])} records given twice, gathered")
        if said:
            out.append(f"- `{db}`: {'; '.join(said)}.")
    out += ['', '## Indicators compared', '']
    out += [f"- `{db}`: " + ', '.join(f'`{v}`' for v in dbs[db]['variables']) + '.'
            for db in sorted(dbs)]
    out += ['', '## Reproducing it', '', '```bash',
            'PYVOA_SOURCES_REPORT=report.json pytest -m network tests/test_sources.py',
            'make -C paper agreement REPORT=report.json', '```', '',
            ("With `PYVOA_SOURCES_LIVE=1`, the test reads the files of the providers "
             "instead of the archive. The weekly job of the continuous integration runs "
             "it both ways and keeps each report as an artefact."), '']
    return '\n'.join(out)


def csv_text(report):
    """Return the table of S3 as CSV, one row per resource."""
    handle = io.StringIO()
    writer = csv.writer(handle, lineterminator='\n')
    writer.writerow(COLUMNS)
    for db, e in sorted(report['databases'].items()):
        writer.writerow([db, len(e['variables']), e['first'], e['last'], e['totals'],
                         e['totals_gap'], e['last_values'], e['last_values_gap'], e['rows'],
                         e['left_out'], e['no_place'], e['gathered'], ';'.join(e['variables'])])
    return handle.getvalue()


def main(argv):
    """Copy the report given, if any, then write S3, Markdown and CSV."""
    if argv:
        report = json.loads(Path(argv[0]).read_text(encoding='utf-8'))
        REPORT.write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    report = json.loads(REPORT.read_text(encoding='utf-8'))
    SORTIE.write_text(text(report), encoding='utf-8')
    TABLE.write_text(csv_text(report), encoding='utf-8')
    for f in (REPORT, SORTIE, TABLE):
        print(f'-> {f.relative_to(ICI.parent)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
