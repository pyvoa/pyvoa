"""Write pyvoa/archive.json, the checksums of the archived files pyvoa reads.

A release of pyvoa reads two kinds of file from the Zenodo archive:

* the data: every dataset of every data resource, read from the Zenodo record
  its descriptor names (``urldata``); its source upstream is ``urlparent``.
  A resource without a mirror (``ebolardc``) has no row with a record;
* the geographic layer: every reference file the geographic classes read
  (geometries, populations, groupings, flags), which ``get_local_from_url``
  takes from the Bulk record of the archive, under the name
  ``<netloc>_<crc32 of the url>``, in place of its original address. They
  are listed by building every geography, as the network test
  ``test_every_geographic_reference_comes_from_the_archive`` does, with
  ``get_local_from_url`` recorded; the files come from the local cache.

The record, its DOI, the size and the MD5 checksum of each file come from the
Zenodo API (network); each checksum is compared with the copy in the local
cache, when there is one. ``python -I scripts/archive_manifest.py`` writes
``pyvoa/archive.json``, the checksums the package ships and checks every file
it downloads from the archive against. Run it again whenever a ``urldata`` or
the Bulk record of ``pyvoa/tools.py`` changes: ``tests/test_tools.py`` fails
on an archived file a descriptor reads without its checksum.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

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

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'pyvoa' / 'data'
ARCHIVE = ROOT / 'pyvoa' / 'archive.json'
API = 'https://zenodo.org/api/records/'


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
        record id -> (doi, publication date, {file name: (size, md5)}).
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
        data = meta.json()
        return record, (data.get('doi', ''),
                        data.get('metadata', {}).get('publication_date', ''), entries)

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


def checked_rows():
    """Return every archived file read, with its record's checksum, and the problems.

    Returns
    -------
    tuple
        The rows (kind, resource, part, source, record, file, and doi,
        published, the publication date of the record, size, md5, cache:
        'same', 'differs', '' without a cached copy, or 'not archived'), and
        the list of what does not match.
    """
    rows = data_files() + geographic_files()
    records = zenodo_records(r['record'] for r in rows if r['record'])
    problems = []
    for row in rows:
        if not row['record']:
            row.update(doi='', published='', size='', md5='', cache='not archived')
            continue
        doi, published, entries = records[row['record']]
        size, md5 = entries.get(row['file'], ('', ''))
        if not md5:
            problems.append(f"{row['resource']} {row['part']}: {row['file']} not in record "
                            f"{row['record']}")
        local = cached_md5(row)
        row.update(doi=doi, published=published, size=size, md5=md5,
                   cache='' if not local else ('same' if local == md5 else 'differs'))
        if local and local != md5:
            problems.append(f"{row['resource']} {row['part']}: cached copy of {row['file']} "
                            f"differs from record {row['record']}")
    return rows, problems


def write_archive(rows):
    """Write pyvoa/archive.json from the rows of checked_rows().

    Parameters
    ----------
    rows : list of dict
        The rows, with their record, file, size and md5.
    """
    files = {f"{r['record']}/{r['file']}": {'md5': r['md5'], 'size': r['size']}
             for r in rows if r['md5']}
    archive = {'about': ('The MD5 checksum of every archived file this release of pyvoa '
                         'reads, by Zenodo record and file name, as Zenodo gives it; pyvoa '
                         'checks each file it downloads from the archive against it. '
                         'Written by scripts/archive_manifest.py.'),
               'files': dict(sorted(files.items()))}
    ARCHIVE.write_text(json.dumps(archive, indent=1) + '\n', encoding='utf-8')


def report(rows, problems):
    """Print what was written and what does not match.

    Parameters
    ----------
    rows : list of dict
        The rows of checked_rows().
    problems : list of str
        Its problems.
    """
    print(f"{len(rows)} files: {sum(r['kind'] == 'data' for r in rows)} datasets, "
          f"{sum(r['kind'] == 'geography' for r in rows)} geographic files, "
          f"{len({r['record'] for r in rows if r['record']})} records; "
          f"{sum(r['cache'] == 'same' for r in rows)} cached copies match their checksum")
    for p in problems:
        print('PROBLEM:', p)


def main():
    """Write pyvoa/archive.json and say what does not match.

    Returns
    -------
    bool
        True when every file is in its record, and every cached copy matches.
    """
    rows, problems = checked_rows()
    write_archive(rows)
    print(f'-> {ARCHIVE.relative_to(ROOT)}')
    report(rows, problems)
    return not problems


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
