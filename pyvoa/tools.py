"""Utility functions shared across pyvoa.

A swiss knife of helpers, covering verbose and warning mode management, kwargs
analysis, filling the nan values of a given pandas, date parsing and
validation, and the automatic file caching system.

The ``_verbose_mode`` variable should be set to 0 if no printing output is
needed. The default value is 1, printing information to stdout; the value 2
grants debug level information printing.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import datetime
import datetime as dt
import functools
import hashlib

# testing if pyvoa.ata is available
import importlib
import json
import math
import os.path
import pickle
import re
import shutil
import sys
import time
import uuid
import warnings
from getpass import getuser
from pathlib import Path
from urllib.parse import urlparse
from zlib import crc32

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
import shapely
import shapely.affinity as sa
import shapely.geometry as sg
import shapely.ops as so
import unidecode

_coacache_folder=''
_coacache_module_info = importlib.util.find_spec("coacache")
if _coacache_module_info is not None:
    _coacache_folder = _coacache_module_info.submodule_search_locations[0]

# Verbosity of pyvoa
_verbose_mode = 1 # default

# Data source mode of pyvoa
# False (default) : the frozen Zenodo archive is used for every download, so a
#                   given pyvoa release always returns the very same data.
# True            : the upstream ("live") sources are used instead, i.e. the
#                   'urlparent' field of the json database description files for
#                   the epidemiological data, and the original urls elsewhere.
_live_mode = False

maintmpdir=os.path.join(Path.home(),".cache")
# seconds to connect, and to wait for the next bytes, before a download gives
# up: without it a server that stops answering would hang the session
DOWNLOAD_TIMEOUT=(30,300)
# the pauses, in seconds, before trying again a server that answered it is
# overloaded or failing (429, 5xx), as Zenodo does at times: two more tries
DOWNLOAD_RETRY_PAUSES=(5,20)
OVERLOADED=(429,500,502,503,504)
# the MD5 checksum of every archived file this release reads, by
# '<record>/<file>', as Zenodo gives it; written by paper/manifest.py with
# Supplementary Material S2 of the paper
ARCHIVE_CHECKSUMS=os.path.join(os.path.dirname(os.path.abspath(__file__)),'archive.json')


def _download(url, headers):
    """GET url, trying it again after a pause while it answers 429 or 5xx.

    Parameters
    ----------
    url : str
        the address to fetch.
    headers : dict
        the request headers.

    Returns
    -------
    requests.Response
        the last answer, whatever its status.
    """
    for pause in DOWNLOAD_RETRY_PAUSES:
        answer = requests.get(url, allow_redirects=True, headers=headers, timeout=DOWNLOAD_TIMEOUT)
        if answer.status_code not in OVERLOADED:
            return answer
        verb(f'{url} answered {answer.status_code}: trying again in {pause} s')
        time.sleep(pause)
    return requests.get(url, allow_redirects=True, headers=headers, timeout=DOWNLOAD_TIMEOUT)


def zenodo_file(url):
    """Return the record and the file name of a Zenodo address.

    Parameters
    ----------
    url : str
        an address of the form ``https://zenodo.org/records/<id>/files/<name>?...``
        or ``https://zenodo.org/api/records/<id>/files/<name>/content``.

    Returns
    -------
    tuple
        the record id and the file name, or (None, None) for another address.
    """
    found = re.match(r'https://zenodo\.org/(?:api/)?records/(\d+)/files/([^?]+?)(?:/content)?(?:\?.*)?$',
                     url)
    return (found.group(1), found.group(2)) if found else (None, None)


@functools.cache
def archive_checksums():
    """Return the MD5 checksum of every archived file this release reads.

    Returns
    -------
    dict
        '<record>/<file>' -> MD5 checksum, read from ARCHIVE_CHECKSUMS.
    """
    with open(ARCHIVE_CHECKSUMS, encoding='utf-8') as f:
        return {key: entry['md5'] for key, entry in json.load(f)['files'].items()}


def archived_checksum(url):
    """Return the MD5 checksum this release records for a file of the archive.

    Parameters
    ----------
    url : str
        the address of the file on Zenodo.

    Returns
    -------
    str or None
        the checksum archive_checksums gives for the file; None for a file it
        does not list (another address, a record deposited after the release).
    """
    record, name = zenodo_file(url)
    return archive_checksums().get(f'{record}/{name}') if record else None


def check_archived(url, content):
    """Raise a PyvoaError if a file read from Zenodo is not the one this release names.

    Parameters
    ----------
    url : str
        the address the file was read from.
    content : bytes
        what it returned.

    Raises
    ------
    PyvoaError
        if the MD5 checksum of content differs from the one archive_checksums
        gives for the file. A file it does not list (another address, a record
        deposited after the release) is not checked.
    """
    record, name = zenodo_file(url)
    expected = archived_checksum(url)
    if expected is not None and hashlib.md5(content, usedforsecurity=False).hexdigest() != expected:
        raise PyvoaError('The file '+name+' of Zenodo record '+record+' is not the one this '
            'release of pyvoa reads: its MD5 checksum is not '+expected+'. It is not used. '
            'Try again; should it persist, please report it.')


# the stored copies found to be the archived file in this session, with the
# modification time and the size they had then: a copy is read in full once
_checked_copies = {}


def file_md5(path):
    """Return the MD5 checksum of a file, read by blocks.

    Parameters
    ----------
    path : str
        the file.

    Returns
    -------
    str
        its checksum, in hexadecimal.
    """
    digest = hashlib.md5(usedforsecurity=False)
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def stored_as_archived(url, path):
    """Tell whether the stored copy of a file of the archive is the one this release names.

    A copy is read in full the first time it is asked for in a session, then
    again only once it has been written anew. A file the release does not
    list is not checked.

    Parameters
    ----------
    url : str
        the address of the file on Zenodo.
    path : str
        its copy in the cache.

    Returns
    -------
    bool
        False if the MD5 checksum of the copy differs from the one
        archived_checksum gives for the file, True otherwise.
    """
    expected = archived_checksum(url)
    if expected is None:
        return True
    stat = os.stat(path)
    stamp = (stat.st_mtime_ns, stat.st_size)
    if _checked_copies.get(path) == stamp:
        return True
    if file_md5(path) != expected:
        return False
    _checked_copies[path] = stamp
    return True


tmpdir=os.path.join(maintmpdir,"pyvoa.data"+"_"+getuser())
pklpath=tmpdir

# ----------------------------------------------------
# --- Usefull functions for pyvoa.--------------------
# ----------------------------------------------------
def get_verbose_mode():
    """Return the verbose mode."""
    return _verbose_mode

def _quiet_chained_assignment():
    """Silence the warning of pandas on chained assignment, where it has one.

    pandas 2 warns through the 'mode.chained_assignment' option. pandas 3
    dropped that warning and deprecated the option, with a Pandas4Warning at
    each use, and pandas 4 removes it: setting it then fails, and with it the
    import of pyvoa.
    """
    if int(pd.__version__.split('.')[0]) < 3:
        pd.options.mode.chained_assignment = None  # default='warn'

def set_verbose_mode(v):
    """Set the verbose mode."""
    global _verbose_mode
    _verbose_mode=v
    if (v < 2) :
        _quiet_chained_assignment()

    if (v < 2) :
        warnings.simplefilter("ignore")
    else:
        warnings.simplefilter("default")

    return get_verbose_mode()

def get_live_mode():
    """Say whether the live upstream sources are in use.

    Returns
    -------
    bool
        True when the live upstream sources are used, False when the frozen
        Zenodo archive is.
    """
    return _live_mode

def set_live_mode(live=True):
    """Set the data source mode.

    If live is True, the data files of the databases are downloaded from the
    original upstream sources, which give the most recent data available but
    may have moved, changed format or disappeared. If live is False (default),
    they are read from the frozen Zenodo archive, which guarantees
    reproducible results. The geographic references are read from the archive
    in both modes.
    """
    global _live_mode
    _live_mode = bool(live)
    return get_live_mode()

def printable(text):
    """Return text with what stdout cannot encode replaced by '?'.

    A Windows script whose output goes to a file or a pipe writes in cp1252,
    which has no Greek, no Japanese and no emoji: printing such a message
    raised UnicodeEncodeError, and a PyvoaError then surfaced as that error
    instead of its own. A terminal, a notebook or Linux and macOS write utf-8
    and get the text unchanged.

    Parameters
    ----------
    text : str
        the text about to be written to sys.stdout.

    Returns
    -------
    str
        the same text, each character stdout's encoding lacks made a '?'.
    """
    encoding = getattr(sys.stdout, 'encoding', None) or 'utf-8'
    try:
        return text.encode(encoding, errors='replace').decode(encoding)
    except LookupError:
        return text

def info(*args):
    """Print to stdout, if the verbosity is 1 or more.

    Takes the positional arguments of the builtin print function.
    """
    if _verbose_mode > 0:
        print(printable(' '.join(str(a) for a in args)))

def verb(*args):
    """Print to stdout, if the verbosity is 2 (debug).

    Takes the positional arguments of the builtin print function.
    """
    if _verbose_mode > 1:
        print(printable(' '.join(str(a) for a in args)))

def kwargs_keystesting(given_args, expected_args, error_string):
    """Test that the given kwargs keys are the expected ones.

    Raises
    ------
    PyvoaError
        With error_string, if a key is not expected.
    """
    if not isinstance(given_args,dict):
        raise PyvoaError("kwargs_keystesting error, the given args are not a dict type.")
    if not isinstance(expected_args,list):
        raise PyvoaError("kwargs_keystesting error, the expected args are not a list type")

    bad_kwargs=[a for a in list(given_args.keys()) if a not in expected_args ]
    if len(bad_kwargs) != 0 :
        raise PyvoaError(error_string+' Unrecognized args are '+str(bad_kwargs)+'.')

    return True

def debug(value,message=''):
    """Print a value between two rules, for debugging at the console.

    Unconditional, unlike verb() and info(): it ignores the verbosity, so it
    is meant for temporary use while tracking a problem down, not for output
    the library ships.

    Parameters
    ----------
    value
        whatever is to be shown.
    message : str
        a label printed next to it.
    """
    print("\n------------------------\n")
    print(" ---- " , message ,  " ->>>>>>>>       ",value)
    print("\n------------------------\n")

def kwargs_test(given_args, expected_args, error_string):
    """Test that the given kwargs keys are the expected ones.

    Raises
    ------
    PyvoaError
        With error_string, if a key is not expected.
    """
    if not isinstance(given_args,dict):
        raise PyvoaError("kwargs_test error, the given args are not a dict type.")
    if not isinstance(expected_args,list):
        raise PyvoaError("kwargs_test error, the expected args are not a list type")

    bad_kwargs=[a for a in list(given_args.keys()) if a not in expected_args ]
    if len(bad_kwargs) != 0 :
        raise PyvoaError(error_string+' Unrecognized args are '+str(bad_kwargs)+'.')

    return True

def kwargs_values_testing(given_values, expected_values, error_string):
    """Check if values are in allowed list."""
    if expected_values is None or given_values is None:
        return

    if not isinstance(expected_values, (list, set, tuple)):
        return

    allowed = set(expected_values)

    def check_one_list(vals):
        """Raise PyvoaError naming every value of vals outside allowed."""
        bad = [v for v in vals if v not in allowed]
        if bad:
            raise PyvoaError(
                f"{error_string} unrecognized values {bad}"
            )

    # cas list of list
    if isinstance(given_values, list) and given_values and isinstance(given_values[0], list):
        for sub in given_values:
            check_one_list(sub)

    # cas list simple
    elif isinstance(given_values, list):
        check_one_list(given_values)

    # cas scalaire
    else:
        if given_values not in allowed:
            raise PyvoaError(
                f"{error_string} unrecognized value {given_values}"
            )

def kwargs_keyvaluestesting(given_kargs, expected_kargs, hiddenkeys,error_string):
    """Test that the given kwargs keys and their values are the expected ones.

    Raises
    ------
    PyvoaError
        With error_string, if a key or one of its values is not expected.
    """
    if not isinstance(given_kargs,dict) or not isinstance(expected_kargs,dict):
        raise PyvoaError("kwargs_fulltest error, the given args are not a dict type.")

    bad_kwargs = [a for a in list(given_kargs.keys()) if a not in list(expected_kargs.keys()) ]
    if len(bad_kwargs) != 0 :
        raise PyvoaError(error_string+' Unrecognized args are '+str(bad_kwargs)+'.')
    else:
        if hiddenkeys:
            [expected_kargs.pop(i) for i in hiddenkeys]
            [given_kargs.pop(i) for i in hiddenkeys ]
        for a in list(given_kargs.values()):
            if isinstance(a,list):
                for i in a:
                    expected = [i for i in flat_list(list(expected_kargs.values())) if i != '']
                    print("%%%",expected)
                    if i not in flat_list(expected) and list(expected_kargs.values()):
                        raise PyvoaError(error_string+' %%%Unrecognized argument '+i+'.')
            else:
                if a not in list(expected_kargs.values()):
                    raise PyvoaError(error_string+' Unrecognized argument '+a+'.')
    return True

def tostdstring(s):
    """Standardization of string for country,region or subregion tests."""
    return unidecode.unidecode(' '.join(s.replace('-',' ').split())).upper()

def shown_name(name):
    """Return a place name as pyvoa shows it.

    The geography's own spelling is kept ('Bouches-du-Rhône', 'Meißen'),
    unless the geography gives the name in capitals only, as it does Greece's
    prefectures: such a name is title-cased, so that get() and listwhere()
    write it alike. Anything but a string is returned as it is.

    Parameters
    ----------
    name : str
        a place name, as the geography gives it.

    Returns
    -------
    str
        the name as shown.
    """
    return name.title() if isinstance(name, str) and name.isupper() else name


def shorten_locations(where, maxletters):
    """Cut long location names down to a chart label.

    A name longer than ``maxletters`` keeps its first ``maxletters``
    characters, followed by '...'. Two names cut to the same label keep their
    full length instead, since a chart groups its series by label and would
    otherwise draw two locations as one.

    Parameters
    ----------
    where : pandas.Series
        The location names.
    maxletters : int
        The length past which a name is cut; below 5, 5 is used.

    Returns
    -------
    pandas.Series
        The labels, aligned on ``where``.
    """
    if maxletters < 5:
        PyvoaWarning('Min letter is 5 ...')
        maxletters = 5
    names = pd.Series(pd.unique(where.dropna().astype(str)), dtype=object)
    cut = names.where(names.str.len() <= maxletters, names.str[:maxletters] + '...')
    clash = cut.duplicated(keep=False)
    cut[clash] = names[clash]
    # the labels are unique, so an ordered Categorical keeps its order
    return where.map(dict(zip(names, cut)))

def rank_locations(frame, which):
    """Rank the rows of a frame by decreasing value, ties by location name.

    The histograms and pie charts keep their first locations in this order,
    with or without a date slider: the slider callback ranks a date the same
    way, so that the locations kept at equal values are the same ones. The
    names are compared as strings, whatever the dtype of 'where' (a
    Categorical sorts by its categories), and a missing value comes last.

    Parameters
    ----------
    frame : pandas.DataFrame
        The rows to rank, with a 'where' column.
    which : str
        The column holding the value.

    Returns
    -------
    pandas.DataFrame
        The rows ranked, with a fresh index.
    """
    return frame.sort_values(
        by=[which, 'where'], ascending=[False, True], na_position='last',
        key=lambda c: c.astype(str) if c.name == 'where' else c,
    ).reset_index(drop=True)

# the share of the whole under which a pie chart gathers a location into
# 'SumOthers': below 2 %, a slice is too thin for its label, and the names and
# percentages of the smallest locations were drawn over one another, on both
# backends
PIE_MINSHARE = 0.02
# the share under which a slice keeps its percentage for the legend only:
# the labels of the slices between 2 and 5 % were written over one another
# (reviewer 3 of the SoftwareX revision, point 10)
PIE_LABELSHARE = 0.05

def gather_others(frame, which, keep, minshare=0.):
    """Keep the first locations of one date, and gather the others into 'SumOthers'.

    What a pie chart or a histogram by value draws, with or without a date
    slider: the ``keep`` first locations of :func:`rank_locations` whose
    share of the date's total is at least ``minshare``, then one row
    'SumOthers' summing the others, ranked among them by its value. Its
    'where' and its code are 'SumOthers', on both backends and with or
    without the slider, and its colour is white.

    Parameters
    ----------
    frame : pandas.DataFrame
        The rows of one date, with 'where' and, if any, 'colors'.
    which : str
        The column holding the value.
    keep : int
        How many locations are kept, at most.
    minshare : float, optional
        The share of the total under which a location is gathered whatever
        its rank: :data:`PIE_MINSHARE` for a pie chart, 0 (none) by default.
        It applies only while the total is positive.

    Returns
    -------
    pandas.DataFrame
        The rows kept and, when any location is left over, the 'SumOthers'
        one, ranked; with a ``minshare``, none when the locations left over
        sum to zero.
    """
    ranked = rank_locations(frame, which)
    values = ranked[which].apply(lambda x: x[0] if isinstance(x, list) else x)
    kept = np.arange(len(ranked)) < keep
    total = values.sum()
    if minshare > 0 and total > 0:
        # a missing value compares False, as it is not drawn either
        kept &= (values / total >= minshare).to_numpy()
    top, others = ranked[kept], ranked[~kept]
    total_others = values[~kept].sum()
    # a pie chart draws no empty slice: the locations at zero leave no
    # 'SumOthers' behind them, which wrote a lone 0.0 % on the chart
    if others.empty or (minshare > 0 and total_others == 0):
        return top
    rest = {col: ['SumOthers'] for col in ranked.columns}
    rest[which] = [total_others]
    if 'date' in ranked.columns:
        rest['date'] = [ranked['date'].iloc[0]]
    rest['colors'] = ['#FFFFFF']
    return rank_locations(pd.concat([top, pd.DataFrame(rest)], ignore_index=True), which)

_SUPERSCRIPTS = str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹')

def scientific_label(value, digits=3):
    """Write a value as a map label.

    The value keeps ``digits`` significant figures. Once rounded, a value
    between 0.001 and 999 in magnitude is written plainly, without its
    trailing zeros (``570``, ``4.5``, ``0.0123``); any other is written in
    scientific notation, the power of ten in superscript, ``5.49×10⁷``, the
    way the colour bars of the maps write it.

    Parameters
    ----------
    value : float
        The value to write.
    digits : int, optional
        The number of significant figures; 3 by default.

    Returns
    -------
    str
        The label: '' for a missing value, '0' for zero.
    """
    if value is None or not np.isfinite(value):
        return ''
    if value == 0:
        return '0'
    mantissa, exponent = f"{float(value):.{digits - 1}e}".split('e')
    exponent = int(exponent)
    # on the rounded value: 999.6 rounds to 1.00×10³, out of the plain range
    if -3 <= exponent <= 2:
        return f"{float(mantissa) * 10**exponent:.{digits}g}"
    return mantissa + '×10' + str(exponent).translate(_SUPERSCRIPTS)

def fill_missing_dates(p, date_field='date', loc_field='where',
                       d1=None, d2=None):
    """Fill the input pandas dataframe p with missing dates.

    Every location is given every day between d1 and d2. A day the source
    says nothing about is left missing, never carried over from the day
    before: a column of increments is cumulated afterwards, and forward
    filling the series is ``GPDBuilder.get_stats``'s business. A timezone on
    the dates is dropped first, the dates being calendar days.

    Parameters
    ----------
    p : pandas.DataFrame
        The table, one row per date and location.
    date_field, loc_field : str
        The names of its date and location columns, 'date' and 'where' by
        default.
    d1, d2 : datetime.date, optional
        The first and last days. Default to the first and last dates of p.

    Returns
    -------
    pandas.DataFrame
        The table on the full daily range, a row for every location and day.

    Raises
    ------
    PyvoaError
        If p is not a DataFrame, lacks either column, or d1 is after d2.
    """
    if not isinstance(p, pd.DataFrame):
        raise PyvoaError("Expecting input p as a pandas dataframe.")

    if date_field not in p.columns:
        raise PyvoaError(
            "The date_field is not a proper column of input pandas dataframe."
        )

    if loc_field not in p.columns:
        raise PyvoaError(
            "The loc_field is not a proper column of input pandas dataframe."
        )

    # Nettoyage
    p = p.loc[~p[loc_field].isin([''])].copy()

    # Dates au format datetime
    p[date_field] = pd.to_datetime(p[date_field]).dt.normalize()
    if p[date_field].dt.tz is not None:
        # a source stamped with a timezone (rki is in UTC) would never match
        # the naive daily range built below, and every value would be lost
        p[date_field] = p[date_field].dt.tz_localize(None)
    if d2 is None:
        d2 = p[date_field].max().date()

    if d1 is None:
        d1 = p[date_field].min().date()

    if not all(isinstance(d, datetime.date) for d in [d1, d2]):
        raise PyvoaError("Waiting for dates as datetime.date.")

    if d1 > d2:
        raise PyvoaError("Dates should be ordered as d1<d2.")

    idx = pd.date_range(d1, d2, freq="D")
    pfill = []
    for loc in p[loc_field].unique():
        pp = p.loc[p[loc_field] == loc].copy()
        pp = pp.set_index(date_field)
        pp.index = pd.DatetimeIndex(pp.index)
        # an inserted day stays NaN : propagating the previous value would be
        # wrong for a column of increments (cumulated afterwards by the parser),
        # and the cumulative series are already forward-filled by GPDBuilder.get
        pp = pp.reindex(idx)
        pp[loc_field] = pp[loc_field].fillna(loc)
        pfill.append(pp)
    pfill = pd.concat(pfill)
    pfill = (
        pfill
        .reset_index()
        .rename(columns={'index': date_field})
    )
    return pfill

def check_valid_date(date):
    """Check that a string is a valid date.

    The format is day/month/year, with 2 digits for the day, 2 for the month
    and 4 for the year.
    """
    raise_error=False
    if not isinstance(date,str):
        raise PyvoaError('Expecting date given as string.')

    d=date.split('/')
    if len(d)!=3:
        raise_error=True
    else:
        if len(d[0])!=2 or len(d[1])!=2 or len(d[2])!=4:
            raise_error=True
        else:
            try:
                year=int(d[2])
                month=int(d[1])
                day=int(d[0])
            except ValueError:
                raise_error=True

    if raise_error:
        raise PyvoaError("Not a valid date should be : day/month/year, with 2 digits " \
            "for month or day, 4 digits for year.")

    try:
        return datetime.date(int(year),int(month),int(day))
    except ValueError:
        raise PyvoaError("Check consistancy of the given date. e.g. the day (btw 1 and 31), " \
            "the month (btw 1 and 12) and the year value.")

def extract_dates(when):
    """Extract the date range from a when argument.

    Expects None, or 1 or 2 dates separated by ':', given as a string. Two
    dates must be ordered. A single date is taken as the latest one. With
    None, the oldest date is 01/01/0001 and the newest is today.

    Returns
    -------
    tuple of datetime.date
        The oldest and the newest date.
    """
    #w0=datetime.datetime(1,1,1) # minimal year is 1
    #w1=datetime.datetime.now()
    w0=datetime.date(1,1,1) # minimal year is 1
    w1=datetime.date.today()
    if when and when != ['']:  # when input is not None, assume min and max date
        if not isinstance(when,str):
            raise PyvoaError("Date expected as string.")
        w=when.split(':')

        if len(w)>2 :
            raise PyvoaError("Too many dates given. Expecting 1 or 2 with : as a separator. ")
        if len(w) == 1:
            w1=check_valid_date(w[0])
            return w1,w1
        if len(w) > 1:
            if w[1] != '':
                w1=check_valid_date(w[1])
            if w[0] != '':
                w0=check_valid_date(w[0])

        if w0>w1:
            raise PyvoaError("First date must occur before the second one.")
    return w0, w1

def week_to_date(whenstr):
    """Convert a week to a date.

    Two cases: a rolling week, in the Y-M-D-Y-M-D format, returns the middle
    date; a one-week datum, Wnumber, returns the monday of that week number.
    """
    convertion = 0
    if len(whenstr) == 21:
        firstday = datetime.date(int(whenstr.split('-')[0]),int(whenstr.split('-')[1]),int(whenstr.split('-')[2]))
        lastday  = datetime.date(int(whenstr.split('-')[3]),int(whenstr.split('-')[4]),int(whenstr.split('-')[5]))
        convertion = firstday + (lastday - firstday)/2
    elif len(whenstr) == 10:
        firstday = datetime.date(int(whenstr.split('-')[0]),int(whenstr.split('-')[1]),int(whenstr.split('-')[2]))
        convertion = firstday+datetime.timedelta(days=3)
    elif len(whenstr) == 6:
        year = whenstr[:4]
        week = '-S'+whenstr[4:]
        whenstr = year + week
        convertion = datetime.datetime.strptime(whenstr  + '-1' , "%G-S%V-%u")
    else:
        convertion = datetime.datetime.strptime(whenstr  + '-1' , "%G-S%V-%u")
    return convertion

def exists_from_url(path):
    """Check that the url of a file responds.

    Returns
    -------
    bool
        True if the url answers with an ok status.
    """
    r = requests.head(path)
    return r.status_code == requests.codes.ok

def get_local_from_url(url,expiration_time=0,suffix='',live=False):
    """"Download data from the given url and store it into a local file.

    If the expiration time is 0 (default), the data will never be downloaded anymore if available.
    If the expiration time is < 0, it forces to download the file.
    If the expiration time (in seconds) is lower than time difference between now and last modification
    time of the file, the file is downloaded.

    One may add a suffix to the local filename if known.

    live, False by default, serves the file from the frozen Zenodo record.
    True fetches it from its provider, honouring the expiration time. The
    global live mode is not read here: only the parser of the databases
    follows it, and passes live=True for the data files it reads upstream.
    Every other download, the geographic references above all, comes from
    the archive whatever the mode.

    A download gives up after DOWNLOAD_TIMEOUT (30 s to connect, 300 s
    without receiving anything); a server that answers it is overloaded or
    failing (429, 5xx) is tried twice more, after DOWNLOAD_RETRY_PAUSES. Out
    of live mode, the original url is read only when the archive has no
    copy of the file (404): never because Zenodo is failing, which raises
    instead. An error page is never stored, and a file
    is written aside, under a name of its own, then renamed, so that a
    cut-short write leaves no truncated copy and two downloads of the same
    file at once do not write into each other. A file read from the archive
    is checked against the MD5 checksum this release records for it
    (ARCHIVE_CHECKSUMS): one that differs raises a PyvoaError and is not
    stored. So is a stored copy, the first time it is read in a session,
    since an older release may have stored another file under its name: one
    that differs is downloaded again, with a warning, and never used, even
    when the archive cannot be reached. When the server cannot be reached
    and a copy is stored, that copy is used, with a warning giving its date;
    without one, a PyvoaError is raised, naming the address that failed, the
    archive's when it was read, and the cause (an HTTP status, a timeout).
    """
    # Archived files never change, so they are downloaded once and for all.
    # In live mode the caller's expiration time is honoured, so that upstream
    # updates are eventually seen.
    if not live:
        expiration_time=0

    if not os.path.exists(tmpdir):
        os.makedirs(tmpdir)

    local_base_filename=urlparse(url).netloc+"_"+str(crc32(bytes(url,'utf-8')))+suffix
    local_tmp_filename=os.path.join(tmpdir,local_base_filename)
    # where the archive serves the file from; None for a provider's file
    if 'zenodo.org' in url:
        archived=url
    elif not live:
        archived='https://zenodo.org/api/records/23601685/files/'+local_base_filename+'/content'
    else:
        archived=None

    local_file_exists=False

    if _coacache_folder  != '':
        local_cached_filename=os.path.join(_coacache_folder,local_base_filename)
        local_file_exists=os.path.exists(local_cached_filename)
        local_filename=local_cached_filename

    if os.path.exists(local_tmp_filename):
        if local_file_exists: # prefering the file in tmp if more recent
            if os.path.getmtime(local_tmp_filename) > os.path.getmtime(local_filename):
                local_filename = local_tmp_filename
        else:
            local_file_exists=True
            local_filename=local_tmp_filename

    if expiration_time >=0 and local_file_exists and \
            (expiration_time==0 or time.time()-os.path.getmtime(local_filename)<expiration_time):
        if os.path.getsize(local_filename) < 1000:
            verb('Should use '+local_filename+', but it appears as empty. That\'s why we do not use it.')
        # a copy an older release stored under the archive's name may be
        # another file: a provider's page, read when the archive failed
        elif archived is None or stored_as_archived(archived, local_filename):
            verb('Using locally stored data for '+url+' stored as '+local_filename)
            return local_filename
        else:
            PyvoaWarning('The copy of '+url+' stored as '+local_filename+' is not the file '
                'this release of pyvoa reads from the archive. Downloading it again.')
            # never used, not even when the archive cannot be reached
            local_file_exists=False

    # if not : download the file in tmp area
    cached=local_filename if local_file_exists else None
    local_filename=local_tmp_filename
    try:
        #headers = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_10_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/39.0.2171.95 Safari/537.36'}
        headers = {'User-Agent': 'Wget/1.16.3 (darwin14.3.0)'}
        urlfile = None
        fetched = url
        if not live and 'zenodo.org' not in url:
            verb('Instead of using original URL '+url)
            verb('using zenodo archived file '+archived)
            # urlfile = requests.get(archived, allow_redirects=True,headers=headers,timeout=DOWNLOAD_TIMEOUT)
            # set first, so that an error says the archive failed, not the provider
            fetched = archived
            urlfile = _download(archived, headers)
            # if not urlfile.ok or len(urlfile.content) < 1000:
            if urlfile.status_code == 404 or (urlfile.ok and len(urlfile.content) < 1000):
                # nothing archived under that name, as for a database added
                # after the last archive was published : take the original one
                verb('No archived version of '+url+' . Using the original source.')
                urlfile = None
                fetched = url
            else:
                # Zenodo failing (a 500, a 429 under load) is no reason to read
                # the provider instead: its live page, cached under the
                # archive's name, would stand for the archive for good -- the
                # CI met it, with a population page that has renamed Turkey
                urlfile.raise_for_status()
        if urlfile is None:
            urlfile = _download(url, headers) # adding headers for server which does not accept no browser presentation
            # an error page (a 429 or a 503 of Zenodo under load) must not be
            # cached as if it were the data : in archive mode it would never be
            # downloaded again
            urlfile.raise_for_status()
        # written aside then renamed: a write cut short never leaves a
        # truncated file, which the cache would take for the data for good;
        # aside under a name of its own, so that two processes downloading
        # the same file at once never write into the same one
        # with open(local_filename,'wb') as fp:
        content=urlfile.content
        # the file this release names, or nothing: a file the archive gives
        # with another content is never stored, whatever its origin
        check_archived(fetched, content)
        part=local_filename+'.'+uuid.uuid4().hex+'.part'
        try:
            with open(part,'xb') as fp:
                fp.write(content)
            os.replace(part,local_filename)
        except BaseException:
            # an interrupted write leaves nothing behind, not even aside
            if os.path.exists(part):
                os.remove(part)
            raise
        verb('Download content of '+url+' . Locally stored as cached data in '+local_filename)
    except requests.exceptions.RequestException as failure:
        if local_file_exists and expiration_time >=0 :
            # info('Cannot access to '+url+' . Will use locally stored cached version.')
            # said at the default verbosity, with the date of the copy, since
            # the data may then be older than the user expects
            PyvoaWarning('Cannot reach '+url+' . Using the copy stored on '+
                time.strftime('%Y-%m-%d %H:%M',time.localtime(os.path.getmtime(cached)))+'.')
            return cached
        else:
            # the address that failed and why (a status, a timeout): the
            # archive failing is no internet connection lost
            through='' if fetched==url else ', through its archive '+fetched
            raise PyvoaError('Cannot access to the url '+url+through+' ('+str(failure)+
                '). Please check your internet connection or url path.')
    except PyvoaError:
        raise
    except Exception as e2:
        raise PyvoaError(type(e2).__name__+" : "+str(e2))

    return local_filename

def testsublist(lst1, lst2):
    """Test if lst1 is in lst2 list."""
    test=False
    extract = [el for el in lst1 if el in lst2]
    if len(extract)==len(lst1):
        test=True
    return test

def flat_list(matrix):
     """Flatten list function used in covid19 methods."""
     flatten_matrix = []
     for sublist in matrix:
         if isinstance(sublist,list):
             flatten_matrix.extend(sublist)
         else:
             flatten_matrix.append(sublist)
     return flatten_matrix

def all_or_none_lists(my_list):
    # Vérifie s'il existe au moins une liste dans les éléments
    """Tell whether the elements of my_list are consistently typed.

    True when none of them is a list, or when all of them are; False when
    lists and non-lists are mixed. front uses it on 'where' to refuse a
    selection that mixes single locations and clusters of locations.

    Parameters
    ----------
    my_list : list
        the elements to check.

    Returns
    -------
    bool
        False only for a mixture.
    """
    has_list = any(isinstance(x, list) for x in my_list)
    # Si oui, vérifie que tous les éléments sont des listes
    return not (has_list and not all(isinstance(x, list) for x in my_list))

def getnonnegfunc(mypd,which):
    """From a mypd pandas and a which value return non negative values."""
    if isinstance(which,list):
        raise PyvoaError('getnonnegfunc do not accepte a list ...')
    else:
        reconstructed = pd.DataFrame()
        loc = list(mypd['where'].unique())
        for i in loc:
            mypd[which] = mypd[which].astype(float)
            lpd = mypd.loc[mypd['where']==i]
            whichvalues = lpd[which]
            try:
                y0 = whichvalues.values[0] # integrated offset at t=0
            except IndexError:
                y0 = 0
            if np.isnan(y0):
                y0 = 0
            pa = whichvalues.diff()
            yy = pa.values
            ind = list(pa.index)
            where_nan = np.isnan(yy)
            yy = pa.to_numpy(copy=True)
            yy[where_nan] = 0.
            np.where(yy < 0)[0]
            for kk in np.where(yy < 0)[0]:
                k = int(kk)
                val_to_repart = -yy[k]
                if k < np.size(yy)-1:
                    yy[k] = (yy[k+1]+yy[k-1])/2
                else:
                    yy[k] = yy[k-1]
                val_to_repart = val_to_repart + yy[k]
                s = np.nansum(yy[0:k])
                if not any(i != 0 for i in yy[0:k]) and s == 0:
                    yy[0:k] = 0.
                elif s == 0:
                    yy[0:k] = np.nan*np.ones(k)
                else:
                    yy[0:k] = yy[0:k]*(1-float(val_to_repart)/s)
            whichvalues = whichvalues.copy()
            whichvalues.loc[ind] = np.cumsum(yy)+y0 # do not forget the offset
            lpd.loc[:,which]=whichvalues
            reconstructed = pd.concat([reconstructed,lpd])
    return reconstructed

def return_nonan_dates_pandas(df = None, field = None):
   """Check if for last date all values are nan, if yes check previous date and loop until false."""
   watchdate = df.date.max()
   boolval = True
   j = 0
   while (boolval):
       boolval = df.loc[df.date == (watchdate - dt.timedelta(days=j))][field].dropna().empty
       j += 1
   df = df.loc[df.date <= watchdate - dt.timedelta(days=j - 1)]
   boolval = True
   j = 0
   watchdate = df.date.min()
   while (boolval):
       boolval = df.loc[df.date == (watchdate + dt.timedelta(days=j))][field].dropna().empty
       j += 1
   df = df.loc[df.date >= watchdate + dt.timedelta(days=j - 1)]
   return df


def readpkl(filepkl):
    """Load a pickled object from the pyvoa cache directory.

    Parameters
    ----------
    filepkl
        filename to read (without path)

    Returns
    -------
    Unpickled object

    Raises
    ------
    PyvoaError
        if file doesn't exist or can't be loaded
    """
    if filepkl is None:
        raise PyvoaError("readpkl requires 'filepkl'")

    filepath = os.path.join(pklpath, filepkl)
    verb(f"Attempting to read: {filepath}")

    if not os.path.isfile(filepath):
        raise PyvoaError(f"Pickle file not found: {filepath}. "
                        f"Data hasn't been cached yet.")
    try:
        with open(filepath, 'rb') as f:
            PyvoaInfo(f"Loading cached data. Last update: {time.ctime(os.path.getmtime(filepath))}")
            datab = pickle.load(f)
            return datab
    except Exception as e:
        raise PyvoaError(f"Failed to load pickle file {filepath}: {e!s}")

def pklexists(filepkl):
    """Return whether a pickle is saved in the pyvoa cache directory.

    Parameters
    ----------
    filepkl : str
        The file name, without its path.

    Returns
    -------
    bool
        True if the cache holds a file of that name.
    """
    return os.path.isfile(os.path.join(pklpath, filepkl))

def dumppkl(filepkl,whattodump):
   """Pickle an object into the package cache directory.

   Parameters
   ----------
   filepkl : str
       the file name, created under the cache path.
   whattodump
       the object to pickle.

   Raises
   ------
   PyvoaError
       if either argument is None.
   """
   if filepkl is None or whattodump is None:
        raise PyvoaError("dumppkl requires both 'filepkl' and 'whattodump'")
   if not os.path.exists(pklpath):
       os.makedirs(pklpath)
   filepkl = os.path.join(pklpath,filepkl)
   with open(filepkl, 'wb') as f:
        pickle.dump(whattodump,f)

@staticmethod
def prioritize_keyword(listwhich):
    """Put the default 'which' at the head of a list of variables.

    The default is the death count when there is one: the first of
    'tot_deaths', 'total_deaths', 'tot_dc', 'total_dc' and 'tot_dchosp' (the
    hospital deaths of spf) found in the list.
    Failing that, it is the first cumulative variable, named ``tot_...`` or
    ``total_...``, in the order of the list; and failing that, the first entry.

    Parameters
    ----------
    listwhich : list of str
        The variables; it is not modified.

    Returns
    -------
    list of str
        The same variables, the default first.
    """
    listwhich = listwhich.copy()
    preferred = ['tot_deaths', 'total_deaths', 'tot_dc', 'total_dc', 'tot_dchosp']
    first = next((w for w in preferred if w in listwhich), None)
    if first is None:
        first = next((w for w in listwhich if w.startswith(('tot_', 'total_'))), listwhich[0])
    listwhich.insert(0, listwhich.pop(listwhich.index(first)))
    return listwhich

@staticmethod
def wgs84_to_web_mercator(tuple_xy):
    """Convert a WGS84 coordinate to Web Mercator.

    Parameters
    ----------
    tuple_xy : tuple
        A (longitude, latitude) pair in the crs=EPSG:4326 reference system.

    Returns
    -------
    tuple
        The same point in the Web Mercator format.
    """
    k = 6378137
    x = tuple_xy[0] * (k * np.pi / 180.0)
    if tuple_xy[1] == -90:
        lat = -89.99
    else:
        lat = tuple_xy[1]
    y = np.log(np.tan((90 + lat) * np.pi / 360.0)) * k
    return x, y

_WEB_MERCATOR_RADIUS = 6378137.0

def _web_mercator_to_degrees(coords):
    """Invert Web Mercator on an (n, 2) array of coordinates, without wrapping.

    PROJ brings every longitude back into [-180, 180], which would undo the
    shift GeoInfo gives the countries drawn across the antimeridian; the
    formula keeps 190 degrees at 190.
    """
    lon = np.degrees(coords[:, 0] / _WEB_MERCATOR_RADIUS)
    lat = np.degrees(2 * np.arctan(np.exp(coords[:, 1] / _WEB_MERCATOR_RADIUS)) - np.pi / 2)
    return np.column_stack([lon, lat])

def wrap_antimeridian(geom, lon_0=0):
    """Bring a geometry back within 180 degrees of a central meridian.

    GeoInfo pushes Russia, Fiji, New Zealand and Samoa east of 180 degrees, and
    the USA west of -180, so that a Mercator map does not cut them in two. A
    projection that is not cylindrical wraps a polygon that crosses its own
    antimeridian round the world, drawing a band across the whole map: the
    geometry is cut there instead, and each piece moved back by 360 degrees.

    Parameters
    ----------
    geom : shapely geometry or None
        In degrees.
    lon_0 : float
        The central meridian of the projection, whose antimeridian is
        ``lon_0 + 180``.

    Returns
    -------
    shapely geometry or None
        The same area, within [lon_0 - 180, lon_0 + 180]; an empty or missing
        geometry, and one already within, is returned as it is.
    """
    if geom is None or geom.is_empty:
        return geom
    minx, _, maxx, _ = geom.bounds
    if minx >= lon_0 - 180 and maxx <= lon_0 + 180:
        return geom
    world = sg.box(lon_0 - 180, -90, lon_0 + 180, 90)
    pieces = [geom.intersection(world)]
    for shift in (-360, 360):
        piece = geom.intersection(sa.translate(world, xoff=-shift))
        if not piece.is_empty:
            pieces.append(sa.translate(piece, xoff=shift))
    return so.unary_union([p for p in pieces if not p.is_empty])

def equal_area_projection(geometry, in_degrees):
    """Project geometries onto Eckert IV, an equal-area projection.

    The geometries are brought to degrees and projected onto Eckert IV,
    centred on 0 for a map spanning more than half the world, on the middle of
    the data otherwise, so that a national map is not sheared. That middle is
    taken before any cut, on the geometries as GeoInfo shifts them, which keeps
    a country across 180 degrees contiguous: the USA, Alaska included, centre
    near -127. They are then cut at the antimeridian of that projection (see
    :func:`wrap_antimeridian`).

    Parameters
    ----------
    geometry : geopandas.GeoSeries
        The geometries, whatever crs they are labelled with.
    in_degrees : bool
        True if they are in degrees, False if in Web Mercator metres, as
        ``front.get()`` hands them out.

    Returns
    -------
    geopandas.GeoSeries
        The geometries in Eckert IV metres, with that crs.
    """
    if not in_degrees:
        geometry = geometry.apply(
            lambda g: g if g is None else shapely.transform(g, _web_mercator_to_degrees))
    # now in degrees, whatever crs the series still carries
    geometry = gpd.GeoSeries(geometry).set_crs('EPSG:4326', allow_override=True)
    minx, _, maxx, _ = geometry.total_bounds
    lon_0 = 0 if not np.isfinite(minx) or maxx - minx > 180 else round((minx + maxx) / 2, 1)
    geometry = geometry.apply(lambda g: wrap_antimeridian(g, lon_0))
    return geometry.to_crs(f'+proj=eck4 +lon_0={lon_0} +datum=WGS84 +units=m +no_defs')

def projection_half_extent(crs):
    """Return how far a pseudo-cylindrical projection reaches from its centre.

    Parameters
    ----------
    crs : pyproj.CRS or str
        An Eckert IV crs, as :func:`equal_area_projection` gives; read through
        geopandas, pyproj not being a dependency of its own.

    Returns
    -------
    tuple of float
        (half width, half height): where 180 degrees from the central
        meridian on the equator, and the pole, fall.
    """
    crs = gpd.GeoSeries([], crs=crs).crs
    # read off the projection parameters: crs.to_dict() goes through a PROJ
    # string, and pyproj warns on every map drawn
    operation = crs.coordinate_operation
    lon_0 = next((p.value for p in operation.params
                  if 'longitude' in p.name.lower()), 0) if operation else 0
    edge = gpd.GeoSeries([sg.Point(lon_0 + 180, 0), sg.Point(lon_0, 90)],
                         crs='EPSG:4326').to_crs(crs)
    return abs(edge.iloc[0].x), abs(edge.iloc[1].y)

@staticmethod
def convertmercator(gdf):
    """Work around the bokeh antimeridian tile problem.

    Trick found by dadoun, see
    https://discourse.bokeh.org/t/bokeh-tile-antimeridian-problem/6978.
    """
    rows = []
    for idx, row in gdf.iterrows():
        new_poly = []
        # a location with no geometry of its own carries an empty one, which is
        # falsy : kept as it is, so that it still joins its data
        if row["geometry"] is not None and row["geometry"].is_empty:
            rows.append(row.copy())
        # Convertir les polygones / multipolygones
        elif row["geometry"]:
            for pt in get_polycoords(row):
                if isinstance(pt, tuple):
                    # Un point = tuple (lon, lat)
                    new_poly.append(wgs84_to_web_mercator(pt))
                elif isinstance(pt, list):
                    # Liste de points = ring de polygone
                    shifted = [wgs84_to_web_mercator(p) for p in pt]
                    new_poly.append(sg.Polygon(shifted))
                else:
                    raise TypeError("Unknown geometry element type")

            # Construire la géométrie finale
            if isinstance(new_poly[0], tuple):
                geom = sg.Polygon(new_poly)
            else:
                geom = sg.MultiPolygon(new_poly)

            # Copier toutes les colonnes d’origine
            new_row = row.copy()
            new_row["geometry"] = geom
            rows.append(new_row)

    # Reconstruire un GeoDataFrame complet
    new_gdf = gpd.GeoDataFrame(rows, crs="epsg:3857")
    return new_gdf

@staticmethod
def get_polycoords(geopandasrow):
    """Return the exterior coordinates of a geopandas row.

    Takes a row of a geopandas, as given by ``for index, row in
    geopdwd.iterrows()``.

    Returns
    -------
    tuple or list
        A tuple if the geometry is a Polygon, a list if it is a multipolygon,
        of its exterior.coords.
    """
    geometry = geopandasrow['geometry']
    all = []
    if geometry.geom_type == 'Polygon':
        return list(geometry.exterior.coords)
    if geometry.geom_type == 'MultiPolygon':
        for ea in geometry.geoms:
            all.append(list(ea.exterior.coords))
    return all

@staticmethod
def min_max_range(a_min, a_max):
    """Return a cleverly rounded min and max of the data.

    Useful for a histogram range and for a colormap.
    """
    min_p = 0
    max_p = 0
    if a_min != 0:
        min_p = math.floor(math.log10(math.fabs(a_min)))  # power
    if a_max != 0:
        max_p = math.floor(math.log10(math.fabs(a_max)))

    if a_min == 0:
        if a_max == 0:
            p = 0
        else:
            p = max_p
    else:
        if a_max == 0:
            p = min_p
        else:
            p = max(min_p, max_p)

    if a_min != 0:
        min_r = math.floor(a_min / 10 ** (p - 1)) * 10 ** (p - 1)  # min range rounded
    else:
        min_r = 0

    if a_max != 0:
        max_r = math.ceil(a_max / 10 ** (p - 1)) * 10 ** (p - 1)
    else:
        max_r = 0

    if min_r == max_r:
        if min_r == 0:
            min_r = -1
            max_r = 1
            k = 0
        elif max_r > 0:
            k = 0.1
        else:
            k = -0.1
        max_r = (1 + k) * max_r
        min_r = (1 - k) * min_r

    return (min_r, max_r)


def blinking_centered_text(typemsg, message, blinking=False, text_color="white", bg_color="red"):

    # Détecter l'environnement
    """Display a banner message, centred and coloured.

    Detects the environment and renders accordingly: HTML in a Jupyter
    notebook or in Colab, ANSI escape codes on a plain terminal. This is
    what gives PyvoaError, PyvoaWarning and PyvoaInfo their coloured banner.

    Parameters
    ----------
    typemsg : str
        the heading, such as 'PYVOA Error !'.
    message : str
        the text below it.
    blinking : bool
        whether the banner blinks. Errors do, the rest
        do not.
    text_color : str
        a name from the internal colour map, or a value
        the display understands.
    bg_color : str
        likewise, for the background.
    """
    try:
        import google.colab  # noqa: F401  -- imported only to detect the Colab runtime
        in_colab = True
    except ImportError:
        in_colab = False

    try:
        env_name = get_ipython().__class__.__name__
        is_jupyter = env_name == 'ZMQInteractiveShell'
    except NameError:
        is_jupyter = False

    # --- Jupyter / Colab : affichage HTML ---
    if is_jupyter or in_colab:
        from IPython.display import HTML, display

        color_map = {
            'yellow':  '#B8860B',
            'red':     '#C0392B',
            'green':   '#27AE60',
            'blue':    '#2980B9',
            'white':   '#FFFFFF',
            'black':   '#000000',
            'cyan':    '#17A589',
            'magenta': '#8E44AD',
            'default': '#FFFFFF',
        }

        bg_color_html   = color_map.get(bg_color.lower(),   bg_color)
        text_color_html = color_map.get(text_color.lower(), text_color)
        blink_period = 2 #seconds
        anim = f"animation: blink {blink_period}s step-start infinite;" if blinking else ""

        style = f"""
        <style>
            @keyframes blink {{ 50% {{ opacity: 0; }} }}
        </style>
        <div style="text-align:center; background-color:{bg_color_html};
                    color:{text_color_html}; padding:10px; border-radius:5px;
                    font-weight:bold; {anim}">
            <div>{typemsg}</div>
            <div>{message}</div>
        </div>
        """
        display(HTML(style))

    # --- Terminal : affichage ANSI ---
    else:
        color_codes = {
            'black':   '30', 'red':     '31', 'green': '32', 'yellow': '33',
            'blue':    '34', 'magenta': '35', 'cyan':  '36', 'white':  '37',
            'default': '39',
        }
        bg_codes   = {name: str(int(code) + 10) for name, code in color_codes.items()}
        text_code  = color_codes.get(text_color.lower(), '37')
        bg_code    = bg_codes.get(bg_color.lower(), '41')

        ansi_start = f"\033[5;{text_code};{bg_code}m" if blinking else f"\033[{text_code};{bg_code}m"
        ansi_reset = "\033[0m"

        try:
            columns, _ = shutil.get_terminal_size()
        except Exception:
            columns = 80

        sys.stdout.write(printable(f'{ansi_start}{typemsg.center(columns)}{ansi_reset}\n'))
        sys.stdout.write(printable(f'{ansi_start}{message.center(columns)}{ansi_reset}\n'))

def PyvoaInfo(message):
    """Print an informational banner, if the verbosity is 2 (debug).

    Not an exception, despite the name: it prints and returns. See
    PyvoaError for the one type the library raises.

    Parameters
    ----------
    message : str
        the text to show.
    """
    if get_verbose_mode() > 1:
        blinking_centered_text(
            'PYVOA Info !',
            message,
            blinking=False,
            text_color='black',
            bg_color='blue'
        )

def PyvoaWarning(message):
    """Print a warning banner, if the verbosity is 1 or more.

    Not an exception, despite the name: it prints and returns. See
    PyvoaError for the one type the library raises.

    Parameters
    ----------
    message : str
        the text to show.
    """
    if get_verbose_mode() > 0:
        blinking_centered_text(
            'PYVOA Warning !',
            message,
            blinking=False,
            text_color='black',
            bg_color='yellow'
        )

class PyvoaError(Exception):
    """The single exception type raised by pyvoa.

    Displaying the message is done at construction time, so that the usual
    coloured banner is shown to the end user even when the traceback itself
    is hidden (notebooks, front end helpers). Being a genuine exception, it
    can also be caught and inspected, which the previous implementation
    (a function calling sys.exit) did not allow.
    """

    def __init__(self, *args):
        """Build the error and show its banner at once.

        Parameters
        ----------
        *args
            the parts of the message, joined with spaces.
        """
        message = ' '.join(str(a) for a in args)
        super().__init__(message)
        blinking_centered_text(
            'PYVOA Error !',
            message,
            blinking=True,
            text_color='white',
            bg_color='red'
        )


class dotdict(dict):
    """dot.notation access to dictionary attributes."""

    __getattr__ = dict.get
    __setattr__ = dict.__setitem__
    __delattr__ = dict.__delitem__
