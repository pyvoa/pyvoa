"""Write the manifest of the archived files pyvoa reads (Supplementary Material S2).

Reviewers 2 and 4 of the SoftwareX revision ask what exactly a release reads
when it reproduces its numbers (R2.5, R4.2). Two kinds of file:

* the data: every dataset of every data resource, read from the Zenodo record
  its descriptor names (``urldata``); its source upstream is ``urlparent``.
  A resource without a mirror (``ebolardc``) is listed, without a record;
* the geographic layer: every reference file the geographic classes read
  (geometries, populations, groupings, flags), which ``get_local_from_url``
  takes from the Bulk record of the archive, under the name
  ``<netloc>_<crc32 of the url>``, in place of its original address. They
  are listed by building every geography, as the network test
  ``test_every_geographic_reference_comes_from_the_archive`` does, with
  ``get_local_from_url`` recorded; the files come from the local cache.

The record, its DOI, the size and the MD5 checksum of each file come from the
Zenodo API; each checksum is compared with the copy in the local cache, when
there is one. ``make -C paper manifest`` writes
``paper/supplementary/S2-archive-manifest.csv`` and ``.md``, and
``pyvoa/archive.json``, the checksums the package ships and checks every file
it downloads from the archive against; run it again for a release whose
descriptors or archive record change. ``python -I manifest.py --md`` writes
the Markdown again from the CSV alone, without the network.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import csv
import hashlib
import inspect
import json
import re
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

ICI = Path(__file__).resolve().parent
DATA = ICI.parent / 'pyvoa' / 'data'
SORTIE = ICI / 'supplementary'
ARCHIVE = ICI.parent / 'pyvoa' / 'archive.json'
API = 'https://zenodo.org/api/records/'
COLUMNS = ['kind', 'resource', 'part', 'source', 'record', 'doi', 'file', 'size', 'md5',
           'cache']


def archived_name(url, suffix=''):
    """Return the name a file is archived and cached under, as get_local_from_url builds it.

    Parameters
    ----------
    url : str
        The original address of the file.
    suffix : str, optional
        The suffix get_local_from_url is given ('.zip' for some geometries).

    Returns
    -------
    str
        ``<netloc>_<crc32 of the url><suffix>``.
    """
    return urlparse(url).netloc + '_' + str(zlib.crc32(bytes(url, 'utf-8'))) + suffix


def zenodo_file(url):
    """Return the record id and file name of a Zenodo address.

    Parameters
    ----------
    url : str
        An address of the form ``https://zenodo.org/records/<id>/files/<name>?...``
        or ``https://zenodo.org/api/records/<id>/files/<name>/content``.

    Returns
    -------
    tuple
        The record id and the file name, or (None, None) for another address.
    """
    m = re.match(r'https://zenodo\.org/(?:api/)?records/(\d+)/files/([^?]+?)(?:/content)?(?:\?.*)?$',
                 url)
    return (m.group(1), m.group(2)) if m else (None, None)


def data_files():
    """Return one row per dataset of the shipped descriptors.

    Returns
    -------
    list of dict
        kind, resource, part (the dataset's index), source, record and file.
    """
    rows = []
    for path in sorted(DATA.glob('*.json')):
        meta = json.loads(path.read_text(encoding='utf-8'))
        for k, dataset in enumerate(meta['datasets']):
            record, name = zenodo_file(dataset['urldata'])
            rows.append({'kind': 'data', 'resource': path.stem, 'part': str(k),
                         'source': dataset.get('urlparent', dataset['urldata']),
                         'record': record or '', 'file': name or '',
                         'url': dataset['urldata'], 'suffix': ''})
    return rows


def geographic_files():
    """Return one row per reference file the geographic layer reads.

    Builds every geography with ``pyvoa.geo.get_local_from_url`` recorded,
    from the local cache when it holds the files.

    Returns
    -------
    list of dict
        kind, resource (the class, and the country for GeoCountry), source,
        record and file.
    """
    import pandas as pd

    from pyvoa import geo, tools

    bulk = re.search(r'api/records/(\d+)/files', inspect.getsource(tools.get_local_from_url)).group(1)
    seen = {}
    real = geo.get_local_from_url

    def recorded(url, expiration_time=0, suffix='', live=False):
        caller = next((f.frame.f_locals['self'] for f in inspect.stack()[1:]
                       if isinstance(f.frame.f_locals.get('self'), (geo.GeoManager, geo.GeoInfo,
                                                                    geo.GeoRegion, geo.GeoCountry))),
                      None)
        who = type(caller).__name__ if caller is not None else 'geo'
        if isinstance(caller, geo.GeoCountry):
            who += ' ' + caller.get_country()
        record, name = zenodo_file(url)
        if record is None:
            record, name = bulk, archived_name(url, suffix)
        seen.setdefault(url, {'kind': 'geography', 'resource': who, 'part': '', 'source': url,
                              'record': record, 'file': name, 'url': url, 'suffix': suffix})
        return real(url, expiration_time, suffix, live)

    geo.get_local_from_url = recorded
    try:
        geo.GeoManager()
        info = geo.GeoInfo()
        for field in info.get_list_field():
            info.add_field(input=pd.DataFrame({'where': ['France', 'Italy']}),
                           field=field, geofield='where')
        region = geo.GeoRegion()
        for name in region.get_region_list():
            region.get_countries_from_region(name)
        for code in geo.GeoCountry('FRA').get_list_countries():
            country = geo.GeoCountry(code)
            country.get_data()
            country.get_data(True)
    finally:
        geo.get_local_from_url = real
    return sorted(seen.values(), key=lambda r: (r['resource'], r['source']))


def zenodo_records(ids):
    """Return the metadata and the files of the Zenodo records ``ids``.

    Parameters
    ----------
    ids : iterable of str
        Record ids.

    Returns
    -------
    dict
        record id -> (doi, {file name: (size, md5)}).
    """
    # imported here: tests/test_paper.py reads the descriptors through this
    # module in a job that has pytest alone
    import requests

    def one(record):
        for attempt in range(4):
            meta = requests.get(API + record, timeout=60)
            files = requests.get(API + record + '/files', timeout=60)
            if meta.ok and files.ok:
                break
            # Zenodo answers 429 and 5xx under load: wait and ask again
            time.sleep(5 * (attempt + 1))
        meta.raise_for_status()
        files.raise_for_status()
        entries = {e['key']: (e['size'], e['checksum'].removeprefix('md5:'))
                   for e in files.json()['entries']}
        return record, (meta.json().get('doi', ''), entries)

    # Zenodo tolerates three requests side by side, not more
    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(one, sorted(set(ids))))


def cached_md5(row):
    """Return the MD5 checksum of the cached copy of a file, '' without one.

    The cache names a file as the archive does, from its original address.
    """
    from pyvoa import tools

    name = archived_name(row['url'], row['suffix'])
    for folder in (tools._coacache_folder, tools.tmpdir):
        path = Path(folder) / name if folder else None
        if path is not None and path.exists():
            return hashlib.md5(path.read_bytes()).hexdigest()
    return ''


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
              'its checksum, as Zenodo gives it. Written by `paper/manifest.py`.'), '',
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
    rows = data_files() + geographic_files()
    records = zenodo_records(r['record'] for r in rows if r['record'])
    problems = []
    for row in rows:
        if not row['record']:
            row.update(doi='', size='', md5='', cache='not archived')
            continue
        doi, entries = records[row['record']]
        size, md5 = entries.get(row['file'], ('', ''))
        if not md5:
            problems.append(f"{row['resource']} {row['part']}: {row['file']} not in record "
                            f"{row['record']}")
        local = cached_md5(row)
        row.update(doi=doi, size=size, md5=md5,
                   cache='' if not local else ('same' if local == md5 else 'differs'))
        if local and local != md5:
            problems.append(f"{row['resource']} {row['part']}: cached copy of {row['file']} "
                            f"differs from record {row['record']}")
    SORTIE.mkdir(exist_ok=True)
    with open(SORTIE / 'S2-archive-manifest.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    (SORTIE / 'S2-archive-manifest.md').write_text(markdown(rows), encoding='utf-8')
    files = {f"{r['record']}/{r['file']}": {'md5': r['md5'], 'size': r['size']}
             for r in rows if r['md5']}
    archive = {'about': ('The MD5 checksum of every archived file this release of pyvoa '
                         'reads, by Zenodo record and file name, as Zenodo gives it; pyvoa '
                         'checks each file it downloads from the archive against it. '
                         'Written by paper/manifest.py (make -C paper manifest), with '
                         'Supplementary Material S2 of the paper.'),
               'files': dict(sorted(files.items()))}
    ARCHIVE.write_text(json.dumps(archive, indent=1) + '\n', encoding='utf-8')
    print(f"{len(rows)} files: {sum(r['kind'] == 'data' for r in rows)} datasets, "
          f"{sum(r['kind'] == 'geography' for r in rows)} geographic files, "
          f"{len({r['record'] for r in rows if r['record']})} records; "
          f"{sum(r['cache'] == 'same' for r in rows)} cached copies match their checksum")
    for p in problems:
        print('PROBLEM:', p)
    return not problems


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
