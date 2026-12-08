"""Measure how the locations of every data resource match its geography (Supplementary Material S3).

Reviewers of the SoftwareX revision ask how the location identifiers of the
sources are matched, and what is lost on the way (R1.4, R2.6, R4.4, R6.6).
For each data resource, the locations its source files name -- after the
rules of the descriptor (replace, splitwhere, merge), as the second reading of
``tests/test_sources.py`` gives them -- are matched as the parser matches them:

* ``code`` mode: the identifier, upper-cased, among the codes of the geography;
* ``name`` mode, country granularity: through ``GeoManager.to_standard`` and
  the resource's alias table, then among the geography's names;
* ``name`` mode, region or subregion: upper-cased, among the geography's names.

Each identifier is then *matched*, *set aside* (``LEFT_OUT`` of the test:
national totals, cruise ships...) or *unmatched*, which the parser would drop
without a word; an unmatched one is told apart by whether its rows carry any
value. On the side of the geography, the units the resource covers, less the
aggregates pyvoa adds to some geographies; a unit left without data is
*folded* into another one -- by the descriptor's ``merge``, or named by the
source as a province of another country, whose rows the parser sums -- or
*absent* from the source. The members of each grouping, as ``where`` reads
them, are written too.

``make -C paper geography`` parses every resource (a few minutes; from the
cache when it holds the files) and writes
``paper/supplementary/S3-geography.json``, which ``paper/agreement.py``
turns into the geographic part of S3 (``make -C paper geography`` runs both).

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import contextlib
import datetime
import io
import json
import platform
import sys
import warnings
from pathlib import Path

import pandas as pd

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / 'tests'))

from test_sources import (  # noqa: E402
    DATABASES,
    LEFT_OUT,
    _metadata,
    read_raw,
    read_source,
)

import pyvoa.front as pf  # noqa: E402
import pyvoa.geo as coge  # noqa: E402
from pyvoa import __version__  # noqa: E402
from pyvoa.tools import tostdstring  # noqa: E402

SORTIE = ICI / 'supplementary' / 'S3-geography.json'

# pyvoa's own aggregates of regions (GeoCountry.get_data(True)): usable in
# 'where' ("Portugal continental"), but no unit of the geography
PSEUDO = {'PRT': {'PT.99', 'PT.00'}, 'FRA': {'999', '000'}, 'ESP': {'99', '00'}}
# how JHU spells, as a province of another country, a territory ISO names otherwise
OTHERWISE = {'MAC': 'Macau', 'VGB': 'British Virgin Islands', 'MAF': 'St Martin',
             'SXM': 'Sint Maarten', 'PCN': 'Pitcairn Islands'}
# the groupings 'where' takes, under the names the README gives
GROUPINGS = ['European Union', 'G7', 'G8', 'G20', 'OECD', 'G77', 'BRICS', 'Commonwealth',
             'CELAC', 'CEDEAO', 'SADC', 'AMU', 'CEEAC', 'EAC', 'CENSAD', 'COMESA']


def _identifiers(meta, granularity):
    """Return the identifiers the files of a resource name, and the names found elsewhere.

    The second set holds, for a country-level resource, the values of its other
    text columns: a territory a source lists as a province of another country.
    """
    named, elsewhere = set(), set()
    for dataset in meta['datasets']:
        source, alias = read_source(dataset)
        if 'namedata' in dataset and 'var_name' in dataset:
            named |= {c for c in source.columns if alias.get(c) != 'date'}
            continue
        col = next((a for a, n in alias.items() if n == 'where' and a in source.columns), None)
        named |= set(source[col].dropna().astype(str)) if col else {meta['geoinfo']['iso3']}
        if granularity == 'country':
            for other in source.columns.drop(col, errors='ignore'):
                if (not pd.api.types.is_numeric_dtype(source[other])
                        and source[other].nunique() <= 1000):
                    elsewhere |= {tostdstring(x) for x in source[other].dropna().astype(str).unique()}
    return named, elsewhere


def audit(db):
    """Return the matching of one resource: its summary and its units without data.

    Parameters
    ----------
    db : str
        The data resource.

    Returns
    -------
    tuple
        A dict of counts, and the list of the units of its geography left
        without data, each with its cause.
    """
    meta = _metadata(db)
    mode, granularity = meta['geoinfo']['locationmode'], meta['geoinfo']['granularity']
    with contextlib.redirect_stdout(io.StringIO()):
        pf.setwhom(db)
        parsed = pf.getdatabase()
    units = parsed.drop_duplicates('code')
    geo_codes = set(units['code'].astype(str).str.upper())
    geo_names = set(units['where'].astype(str).str.upper())
    covered = set(parsed.loc[parsed.get('from_db', True) == True, 'code']  # noqa: E712
                  .astype(str).str.upper())
    pseudo = PSEUDO.get(meta['geoinfo']['iso3'], set()) if granularity == 'region' else set()
    unit_codes = geo_codes - pseudo
    named, elsewhere = _identifiers(meta, granularity)

    rows = []
    for dataset in meta['datasets']:
        raw, variables = read_raw(dataset, meta)
        values = [v for v in variables if v in raw.columns]
        raw = raw.assign(_value=raw[values].notna().any(axis=1) if values else False)
        rows.append(raw[['where', '_value']])
    raw = pd.concat(rows).dropna(subset=['where'])
    status = {'matched': 0, 'set_aside': 0, 'unmatched_with_values': 0,
              'unmatched_without_value': 0}
    for ident, valued in raw.groupby('where')['_value'].any().items():
        key = str(ident).upper().strip()
        if mode == 'code':
            unit = key if key in geo_codes else None
        elif granularity == 'country':
            try:
                std = coge.GeoManager('name').to_standard(str(ident), output='list', db=db)[0]
                unit = std.upper() if std and std.upper() in geo_names else None
            except Exception:  # a name pyvoa refuses is unmatched
                unit = None
        else:
            unit = key if key in geo_names else None
        if unit is not None:
            status['matched'] += 1
        elif str(ident) in LEFT_OUT.get(db, set()):
            status['set_aside'] += 1
        else:
            status['unmatched_with_values' if valued else 'unmatched_without_value'] += 1

    merged = {c.upper() for parts in meta.get('merge', {}).values() for c in parts}
    upper = {str(b).upper() for b in named}
    names = units.assign(c=units['code'].astype(str).str.upper()).set_index('c')['where'].astype(str)
    empty = []
    for code in sorted(unit_codes - covered):
        name = names.get(code, code)
        if code in merged and code in upper:
            cause = 'folded by the descriptor (merge)'
        elif {tostdstring(name), tostdstring(OTHERWISE.get(code, name))} & elsewhere:
            cause = 'folded into another country, which names it'
        else:
            cause = 'absent from the source'
        empty.append({'resource': db, 'code': code, 'unit': name, 'cause': cause})
    folded = sum(e['cause'] != 'absent from the source' for e in empty)
    summary = {'granularity': granularity, 'mode': mode,
               'identifiers_in_files': len(named), 'identifiers': int(sum(status.values())),
               **status, 'units': len(unit_codes), 'units_covered': len(covered & unit_codes),
               'empty_folded': folded, 'empty_absent': len(empty) - folded}
    return summary, empty


def groupings():
    """Return the members of each grouping, as ``where`` reads it: sorted ISO 3166 codes."""
    manager = coge.GeoManager('iso3')
    return {g: sorted(set(manager.to_standard(g, output='list', interpret_region=True)))
            for g in GROUPINGS}


def main(argv):
    """Audit the resources named, or all of them, and write S3-geography.json."""
    warnings.filterwarnings('ignore')
    dbs = argv or DATABASES
    report = {'run': {'pyvoa': __version__, 'python': platform.python_version(),
                      'date': datetime.date.today().isoformat()},
              'resources': {}, 'empty_units': [], 'groupings': groupings()}
    for db in dbs:
        summary, empty = audit(db)
        report['resources'][db] = summary
        report['empty_units'] += empty
        print(db, summary, flush=True)
    SORTIE.write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'-> {SORTIE.relative_to(ICI.parent)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
