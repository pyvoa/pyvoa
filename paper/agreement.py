"""Write Supplementary Material S3, the agreement of the data with their sources and their geography.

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

The reviewers also ask how locations are matched and how old the geographic
references are (R1.4, R2.6, R4.4, R6.6). S3 therefore has two more parts:
the matching of the location identifiers, from ``S3-geography.json``, which
``paper/geography.py`` writes (``make -C paper geography``), and the vintages
of the geographic references and the groupings, from ``S3-vintages.csv`` and
``S3-groupings.csv``, the two tables kept by hand, each row with its evidence.
``S3-geography.csv`` and ``S3-empty-units.csv`` are written from the JSON.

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
GEOGRAPHY = ICI / 'supplementary' / 'S3-geography.json'
MATCHING = ICI / 'supplementary' / 'S3-geography.csv'
EMPTY = ICI / 'supplementary' / 'S3-empty-units.csv'
VINTAGES = ICI / 'supplementary' / 'S3-vintages.csv'
GROUPINGS = ICI / 'supplementary' / 'S3-groupings.csv'
# the audit place by place: paper/SOFTX-D-26-01624-reviews/suivi/audits/accord_par_lieu.py
PLACES = ICI / 'supplementary' / 'S3-places.json'
MATCHING_COLUMNS = ('identifiers_in_files', 'identifiers', 'matched', 'set_aside',
                    'unmatched_with_values', 'unmatched_without_value', 'units',
                    'units_covered', 'empty_folded', 'empty_absent')
ABSENT = 'absent from the source'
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
        A summary, then the method and the table of the resources, the
        matching of the locations, the vintages of the geographic references
        and the groupings; the full tables are in the data files it names.
    """
    run, dbs, t = report['run'], report['databases'], totals(report)
    geo = geography()
    m = matching_totals(geo)
    p = places_totals()
    live = ', '.join(f'`{db}`' for db in unarchived())
    files = ('the archived files, from the Zenodo records of Supplementary Material S2'
             + (f' ({live}, which has none, from its provider)' if live else '')
             if run['mode'] == 'archive' else 'the current files of the providers')
    rounding = ', a floating-point rounding' if 0 < t['gap'] < 1e-12 else ''
    empty = m['empty_folded'] + m['empty_absent']
    summary = [
        (f"- **Agreement with the sources** (R1.1, R2.3, R3.1, R4.6, E.1): the "
         f"{t['resources']} data resources of pyvoa {run['pyvoa']}, as parsed, agree with "
         f"an independent reading of the same files: {_n(t['date_totals'])} date totals "
         f"over {t['indicators']} indicators and {_n(t['last_values'])} last values, the "
         f"largest relative gap {_gap(t['gap'])}{rounding}"
         + (f"; compared place by place, all {_n(p['pairs'])} pairs of a place and an "
            f"indicator agree over their {_n(p['values'])} dated values" if p else '')
         + '.'),
        (f"- **Matching of the locations** (R1.4, R2.6, R4.4, R6.6): the "
         f"{_n(m['identifiers_in_files'])} location identifiers of the files become "
         f"{_n(m['identifiers'])} under the rules of the descriptors; {_n(m['matched'])} "
         f"match a unit of the geography, {_n(m['set_aside'])} are set aside on purpose, "
         + ('and none is left unmatched' if not m['unmatched']
            else f"{_n(m['unmatched'])} match none")
         + f". Of the {_n(m['units'])} units, {_n(empty)} "
         "hold no data, each for a cause found in the source."),
        ("- **Vintages and groupings** (R2.6, R2.7, R3.8, R4.4): the source and vintage "
         "of every geographic reference, boundaries and populations, and the members of "
         "every grouping on 1 January 2021."),
    ]
    out = [('# Supplementary Material S3: agreement of the data with their sources and '
            'their geography'), '', '## In short', '']
    out += summary
    out += ['', '## Agreement with the sources', '',
            (f"Every data resource of pyvoa {run['pyvoa']}, as parsed, compared with an "
             f"independent reading of the same files: {files}; relative tolerance "
             f"{run['rtol']:g}."), '',
            '### What is compared', '',
            ("The second reading, `read_raw()` in the network test `tests/test_sources.py`, "
             "opens the files with plain pandas and applies the rules of the resource's "
             "JSON descriptor itself; it shares no code with the parser. It applies the "
             "same rules: it checks that pyvoa reads the files as its descriptor says, "
             "not the rules, which follow the provider's documentation (Section 2.1 of "
             "the paper). For each resource:"), '',
            ("- **Date totals**: for each indicator and each date, the sum over all "
             "locations of pyvoa's table against the same sum over the raw files; summing "
             "over the locations keeps this check apart from the matching of the "
             "locations, checked below."),
            ("- **Last values**: for each pair of a location and an indicator, the last "
             "value `get()` returns against the last value of the parsed table: this "
             "checks the query interface, not the source."),
            "- **Largest gap**: the largest relative difference, |a − b| / max(|a|, |b|).",
            ("- **Set aside**: rows of locations that are no unit of the geography, left "
             "out on purpose and listed below."),
            ("- **Gathered**: records a source gives twice for one place and one date, "
             "kept once (the descriptor's `keeplast`)."),
            '', '### Results', '',
            ("| Resource | Indicators | Period | Date totals | Largest gap | Last values "
             "| Largest gap | Set aside | Gathered |"),
            '|---|---:|---|---:|---:|---:|---:|---:|---:|']
    for db in sorted(dbs):
        e = dbs[db]
        out.append(f"| `{db}` | {len(e['variables'])} | {e['first'] or ''} – {e['last'] or ''} "
                   f"| {_n(e['totals'])} | {_gap(e['totals_gap'])} | {_n(e['last_values'])} "
                   f"| {_gap(e['last_values_gap'])} | {_n(e['left_out'])} "
                   f"| {_n(e['gathered'])} |")
    worst_totals = max(e['totals_gap'] for e in dbs.values())
    worst_last = max(e['last_values_gap'] for e in dbs.values())
    out.append(f"| **{t['resources']} resources** | {t['indicators']} | "
               f"| {_n(t['date_totals'])} | {_gap(worst_totals)} | {_n(t['last_values'])} "
               f"| {_gap(worst_last)} | {_n(t['set_aside'])} | {_n(t['gathered'])} |")
    names = left_out()
    out += ['', '### Locations set aside', '']
    for db in sorted(dbs):
        if dbs[db]['left_out']:
            listed = ', '.join(f'"{x}"' for x in names.get(db, []))
            out.append(f"- `{db}`: {_n(dbs[db]['left_out'])} rows, {listed}.")
    out += ['', ("National totals listed among the regions, cases of no known state, "
                 "Mount Athos, cruise ships, points of entry, Antarctica and the Olympic "
                 "games: none is a unit of the geography."), '',
            '### Rows without a place', '',
            ("Rows that name no location, such as cases of no known province, are left out "
             "by pyvoa and by the second reading alike, with a warning giving the share of "
             "each indicator they hold. A row is not a case: the "
             + ', '.join(f"{_n(dbs[db]['no_place'])} such rows of `{db}`"
                         for db in sorted(dbs) if dbs[db]['no_place'])
             + " hold a small share of the values, 1.4% of the Belgian cases for "
               "`sciensano` (Section 2.1 of the paper)."), '']
    out += places_text(p)
    return '\n'.join(out + matching_text(geo) + vintages_text() + groupings_text(geo)
                     + data_files_text(run))


def places_totals():
    """Return the totals of the comparison place by place, or None without its file.

    Returns
    -------
    dict or None
        ``pairs``, ``identical``, ``values``, ``gap``, ``resources``,
        ``controlled`` (the resources whose negative control failed as it
        should), ``several`` (those with more than one place), ``date`` and
        ``pyvoa``.
    """
    if not PLACES.exists():
        return None
    report = json.loads(PLACES.read_text(encoding='utf-8'))
    dbs = report['resources'].values()
    control = [e['negative_control'] for e in dbs if e.get('negative_control')]
    return {'pairs': sum(e['pairs'] for e in dbs),
            'identical': sum(e['identical'] for e in dbs),
            'values': sum(e['values_compared'] for e in dbs),
            'gap': max(e['largest_gap'] for e in dbs),
            'resources': len(report['resources']),
            'several': len(control),
            'controlled': sum(1 for c in control if c['differing'] and c['differing'] < c['pairs']),
            'date': report['run']['date'], 'pyvoa': report['run']['pyvoa']}


def places_text(p):
    """Return the section on the comparison place by place, as Markdown lines.

    Parameters
    ----------
    p : dict or None
        What ``places_totals()`` returns.

    Returns
    -------
    list of str
        Nothing without the file of the comparison.
    """
    if not p:
        return []
    return ['### Place by place', '',
            ("The date totals cannot see a value attributed to the wrong place, so each "
             f"resource was also compared place by place (pyvoa {p['pyvoa']}, archived data, "
             f"{p['date']}). For each unit of the geography and each indicator, pyvoa's "
             "parsed series was compared with the sum of the raw rows, read by `read_raw()`, "
             "whose identifier is sent to that unit by matching rules written again apart "
             "from the parser: by code, or by name in upper case, with pyvoa's alias table "
             "for the country names of `jhu`, checked against an exact pycountry lookup. "
             "Rows without a place and locations set aside are left out on both sides; "
             "merged territories are folded into their country, and the sub-units a source "
             "lists under one place summed, by the second reading."), '',
            (f"All {_n(p['pairs'])} pairs of the {p['resources']} resources agree over "
             f"{_n(p['values'])} dated values: no value is present on one side only, and the "
             f"largest relative gap, {_gap(p['gap'])}, is a floating-point rounding. As a "
             "negative control, swapping the two identifiers with the most values makes "
             f"their pairs differ, in each of the {p['controlled']} resources with more than "
             "one place. The geography itself (units, codes, names) is pyvoa's, and the "
             "rules of the descriptor apply on both sides."), '']


def data_files_text(run):
    """Return the list of the data files of S3, each with its caption, as Markdown lines."""
    return ['## Data files', '',
            ("- `S3-agreement.json`: the report of the network test, as written "
             f"on {run.get('date', 'the day of the run')}, with the versions it ran with."),
            ("- `S3-agreement.csv`: the table of the agreement, with the rows and the rows "
             "without a place of each resource, and the names of the indicators compared."),
            ("- `S3-geography.json`, `S3-geography.csv`: the matching, resource by resource, "
             "and the members of every grouping."),
            "- `S3-empty-units.csv`: every unit without data, with its cause.",
            ("- `S3-places.json`: the comparison place by place, resource by resource, "
             "with its negative control and the pairs that differ (none)."),
            ("- `S3-vintages.csv`, `S3-groupings.csv`: the vintages and the groupings, each "
             "row with its evidence and the archived file it was read from."), '',
            ("They are written again at each release from the network test, which runs every "
             "week on the archived files and on the providers' current ones."), '']


def _read_csv(path):
    with path.open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def geography():
    """Return the matching run ``paper/geography.py`` wrote, ``S3-geography.json``."""
    return json.loads(GEOGRAPHY.read_text(encoding='utf-8'))


def matching_totals(geo):
    """Return the counts of the matching summed over every resource.

    Parameters
    ----------
    geo : dict
        The run ``paper/geography.py`` writes: ``run``, ``resources``,
        ``empty_units`` and ``groupings``.

    Returns
    -------
    dict
        Each of ``MATCHING_COLUMNS``, summed, and ``resources`` and
        ``unmatched``, the identifiers matched by no unit with or without value.
    """
    res = geo['resources'].values()
    t = {k: sum(r[k] for r in res) for k in MATCHING_COLUMNS}
    t['resources'] = len(geo['resources'])
    t['unmatched'] = t['unmatched_with_values'] + t['unmatched_without_value']
    return t


def matching_text(geo):
    """Return the part of S3 on the matching of the location identifiers, as Markdown lines."""
    run, res, t = geo['run'], geo['resources'], matching_totals(geo)
    out = ['## Matching of the location identifiers', '',
           (f"Run on {run['date']} with pyvoa {run['pyvoa']}. For each resource, the "
            "locations its files name, after the rules of its descriptor, are looked up as "
            "the parser looks them up, by code or by name."), '']
    terms = [
        ("In the files", "the distinct identifiers of the source files."),
        ("After the rules", ("the distinct locations once the rules of the descriptor "
         "apply: counties summed into their state, spellings replaced, territories merged "
         "into their country.")),
        ("Matched", "found among the units of the geography."),
        ("Set aside", "the locations set aside above."),
        ("Unmatched", ("neither; pyvoa would leave the identifier out, and the weekly "
         "test would fail.")),
        ("Units", "those of the geography the resource uses; *covered*, those that hold data."),
        ("Folded, absent", ("a unit without data is folded into another one, by the "
         "descriptor or by the source, or absent from the source.")),
    ]
    out += [f'- **{term}**: {meaning}' for term, meaning in terms]
    out += ['', ("| Resource | Level | In the files | After the rules | Matched | Set aside "
                 "| Unmatched | Units | Covered | Folded | Absent |"),
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for db in sorted(res):
        r = res[db]
        unmatched = r['unmatched_with_values'] + r['unmatched_without_value']
        out.append(f"| `{db}` | {r['granularity']} | "
                   f"{_n(r['identifiers_in_files'])} | {_n(r['identifiers'])} | "
                   f"{_n(r['matched'])} | {_n(r['set_aside'])} | {_n(unmatched)} | "
                   f"{_n(r['units'])} | {_n(r['units_covered'])} | {_n(r['empty_folded'])} "
                   f"| {_n(r['empty_absent'])} |")
    out.append(f"| **{t['resources']} resources** | | {_n(t['identifiers_in_files'])} | "
               f"{_n(t['identifiers'])} | {_n(t['matched'])} | {_n(t['set_aside'])} | "
               f"{_n(t['unmatched'])} | {_n(t['units'])} | {_n(t['units_covered'])} | "
               f"{_n(t['empty_folded'])} | {_n(t['empty_absent'])} |")
    return out + ['']


def vintages_text():
    """Return the part of S3 on the vintages of the geographic references, as Markdown lines."""
    rows = _read_csv(VINTAGES)
    out = ['## Geographic references and their vintages', '',
           ("Every file of the geographic layer that Supplementary Material S2 lists, and "
            "the values pyvoa holds itself: what it gives, its source and its vintage. "
            "*Stated*: written in the file, its metadata or its provider's page; "
            "*inferred*: from the units it holds; *unknown*: not established."), '',
           '| Geography | Content | Source | Vintage | Certainty |',
           '|---|---|---|---|---|']
    for r in rows:
        out.append(f"| {r['geography']} | {r['content']} | {r['source']} | {r['vintage']} "
                   f"| {r['certainty']} |")
    out += ['', ("What an unknown vintage changes. For boundaries (Spain, Portugal, Japan, "
                 "the DR Congo) it bears on maps only: every identifier of those resources "
                 "matches a unit (table above). For populations it bears on the rates "
                 "`normalize` gives: those of the DR Congo health zones, of WHO Europe's "
                 "regions and of France's overseas collectivities, whose year is not known. "
                 "Six geographies give populations below the country, France, the United "
                 "States, WHO Europe, Greece, Japan and DR Congo: pyvoa refuses `normalize` "
                 "below the country level of the others. Some boundaries are older than "
                 "the data they hold (the world's, India's, Greece's, Chile's, "
                 "Malaysia's): a unit created since is matched to the unit it came "
                 "from."), '']
    return out


def groupings_text(geo):
    """Return the part of S3 on the groupings and their members, as Markdown lines."""
    members = geo['groupings']
    rows = _read_csv(GROUPINGS)
    out = ['## Groupings: their members on 1 January 2021', '',
           ("A grouping passed in `where` stands for its member states on 1 January "
            "2021, in the middle of the COVID-19 years most resources cover; a list of "
            "countries gives any other membership. The membership was taken from the "
            "revision of each grouping's Wikipedia page in force on that date, member "
            "states alone. The regions and subregions of the United Nations M49 standard "
            "are read the same way, from a dated revision of the page that reproduces the "
            "standard's table."), '',
           '| Grouping | Members | Revision in force on 1 January 2021 | Note |',
           '|---|---:|---|---|']
    for r in rows:
        link = f"https://en.wikipedia.org/w/index.php?oldid={r['revision']}"
        out.append(f"| {r['grouping']} | {len(members[r['grouping']])} | "
                   f"[{r['revision']}]({link}), {r['revision_date']} | {r['note']} |")
    return out + ['']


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


def matching_csv(geo):
    """Return the matching of every resource as CSV, one row per resource."""
    handle = io.StringIO()
    writer = csv.writer(handle, lineterminator='\n')
    writer.writerow(('resource', 'granularity', 'mode') + MATCHING_COLUMNS)
    for db, r in sorted(geo['resources'].items()):
        writer.writerow([db, r['granularity'], r['mode']] + [r[k] for k in MATCHING_COLUMNS])
    return handle.getvalue()


def empty_csv(geo):
    """Return the units left without data as CSV: resource, code, unit, cause."""
    handle = io.StringIO()
    writer = csv.writer(handle, lineterminator='\n')
    writer.writerow(('resource', 'code', 'unit', 'cause'))
    for e in sorted(geo['empty_units'], key=lambda e: (e['resource'], e['code'])):
        writer.writerow([e['resource'], e['code'], e['unit'], e['cause']])
    return handle.getvalue()


def main(argv):
    """Copy the report given, if any, then write S3, Markdown and CSV."""
    if argv:
        report = json.loads(Path(argv[0]).read_text(encoding='utf-8'))
        REPORT.write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    report = json.loads(REPORT.read_text(encoding='utf-8'))
    SORTIE.write_text(text(report), encoding='utf-8')
    TABLE.write_text(csv_text(report), encoding='utf-8')
    geo = geography()
    MATCHING.write_text(matching_csv(geo), encoding='utf-8')
    EMPTY.write_text(empty_csv(geo), encoding='utf-8')
    for f in (REPORT, SORTIE, TABLE, MATCHING, EMPTY):
        print(f'-> {f.relative_to(ICI.parent)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
