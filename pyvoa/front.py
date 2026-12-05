"""The user-facing front end of pyvoa.

Defines the ``front`` class and instantiates it once, then exposes every one of
its methods at module level, so that ``import pyvoa.front as pf`` gives direct
access to ``pf.setwhom()``, ``pf.get()``, ``pf.plot()``, ``pf.hist()`` and
``pf.map()``.

The four chart methods share one pipeline, built from stacked decorators:
``input_wrapper`` validates and fills in the keyword arguments,
``input_visuwrapper`` refuses what the chosen backend cannot draw, ``decoget``
casts the result to the requested output type, and ``decoplot`` / ``decohist``
/ ``decomap`` build the figure. Because ``functools.wraps`` carries the
innermost docstring outward, the public contract of each method is documented
on its innermost definition.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

# --- Imports ----------------------------------------------------------
import warnings

warnings.simplefilter(action='ignore', category=FutureWarning)
#warnings.filterwarnings("ignore", category=DeprecationWarning, module='jupyter_client')
#warnings.simplefilter(action="ignore", category=DeprecationWarning, module='jupyter_client')

import ast
import json
import random
import subprocess
from functools import wraps
from importlib import import_module, metadata
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import pyvoa.geo as coge
import pyvoa.geopd_builder as builder
import pyvoa.help as h
from pyvoa._banner import print_banner
from pyvoa.jsondb_parser import MetaInfo
from pyvoa.kwargs_options import InputOption
from pyvoa.tools import (
    PyvoaError,
    PyvoaInfo,
    PyvoaWarning,
    all_or_none_lists,
    convertmercator,
    get_live_mode,
    info,
    kwargs_keystesting,
    kwargs_values_testing,
    prioritize_keyword,
    set_live_mode,
    shown_name,
)

# Aliased, and deliberately so. The loop at the foot of this module copies every
# public method of the singleton onto the module, which overwrites a module
# global of the same name: were these imported under their own names, the
# methods below would call themselves and recurse. setlive() escapes the same
# trap only because set_live_mode() happens to be spelled differently.
from pyvoa.tools import get_verbose_mode as _get_verbose_mode
from pyvoa.tools import set_verbose_mode as _set_verbose_mode
from pyvoa.visualizer import AllVisu


def _git_describe(root):
    """Return ``git describe --tags --always --dirty`` run in ``root``, or ''.

    The command only runs when ``root`` holds a ``.git``, and any failure (git
    missing, a repository git refuses to read, more than five seconds) gives
    ''.
    """
    if not (root / ".git").exists():
        return ""
    try:
        return subprocess.run(
            ["git", "-C", str(root), "describe", "--tags", "--always", "--dirty"],
            capture_output=True, encoding="utf-8", timeout=5, check=True,
            # no console window flashing up on Windows; 0 elsewhere
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip()
    except Exception:
        return ""


def _pip_git_commit(here):
    """Return the git commit and revision pip installed this copy from.

    Read from the ``direct_url.json`` that pip writes into the
    ``.dist-info`` of an installation from a VCS url (PEP 610), and only if
    that ``.dist-info`` describes the very copy whose ``front.py`` is
    ``here`` -- not another pyvoa met earlier on the path.

    Returns
    -------
    tuple of str
        the full commit hash and the revision asked for after ``@`` in the
        url (``''`` when none was), or ``('', '')`` for any other installation.
    """
    try:
        dist = metadata.distribution("pyvoa")
        if Path(dist.locate_file("pyvoa/front.py")).resolve() != here:
            return "", ""
        vcs = json.loads(dist.read_text("direct_url.json") or "{}").get("vcs_info", {})
        if vcs.get("vcs") != "git":
            return "", ""
        return vcs.get("commit_id", ""), vcs.get("requested_revision", "")
    except Exception:
        return "", ""


def getversion():
    """Return the pyvoa version, as ``git describe --tags --always --dirty`` gives it.

    In a git checkout of pyvoa (an editable install, a clone), the answer is
    that of ``git describe --tags --always --dirty`` run at the root of the
    checkout: the last tag, the number of commits since and the abbreviated
    hash, e.g. ``v0.5.0-484-g512aefe``, followed by ``-dirty`` when tracked
    files carry uncommitted changes, or the bare hash when no tag is reachable.
    The command only runs when the directory above the package holds a
    ``.git``, so that a copy installed into some other repository (a virtual
    environment inside a project) does not report that repository's state.

    A copy installed by ``pip install git+https://...`` has no ``.git`` left,
    but pip records the commit it built, which gives ``v0.5.0-g512aefe``:
    ``git describe`` without the number of commits since the tag, which only
    the history could tell. A copy installed from the release tag itself
    (``...pyvoa.git@v0.5.0``) reads ``v0.5.0``.

    Anywhere else (a release from PyPI, a local ``pip install .``, git missing,
    the command failing or taking more than five seconds), it is
    ``pyvoa.__version__``, imported lazily and prefixed with ``v`` like the
    release tags, so that a release reads ``v0.5.0`` whichever way it was
    installed; and ``'unknown'`` if even that fails, rather than raising: a
    broken or partial installation still prints a banner instead of failing
    at import time.

    Returns
    -------
    str
        the ``git describe`` string, else ``v`` and the release number,
        followed by ``-g`` and the commit when pip installed it from git, else
        'unknown'.
    """
    here = Path(__file__).resolve()
    described = _git_describe(here.parent.parent)
    if described:
        return described
    try:
        release = "v" + import_module("pyvoa.__version__").__version__
    except Exception:
        return "unknown"
    commit, requested = _pip_git_commit(here)
    if commit and requested != release:
        return f"{release}-g{commit[:7]}"
    return release

print_banner(getversion())


class front:
    """The user-facing front end of pyvoa.

    Holds the database currently selected, the backend currently chosen and the
    drawing options kept between calls, and exposes the whole library as methods:
    :meth:`setwhom` selects a database, :meth:`get` queries it, :meth:`plot`,
    :meth:`hist` and :meth:`map` draw it, and the ``list*()`` family says what each
    argument accepts.

    The module instantiates this class once and copies every public method onto
    itself, so a user writes ``pf.get(...)`` rather than building a front of their
    own. :meth:`whattodo` prints the whole argument reference in one table.
    """

    def __init__(self):
        """Build the pyvoa front end.

        Instantiates the database catalogue and the keyword-argument catalogue,
        detects which of the three visualisation backends are actually
        installed, and caches the lists the list*() methods answer with. No
        database is selected and no backend is chosen at this point: setwhom()
        and setvis() do that.
        """
        self.meta = MetaInfo()
        self.av = InputOption()
        self.lvisu = list(self.av.d_graphicsinput_args['vis'])
        self.lvisu.sort()
        available_libs = self.av.test_add_graphics_libraries(self.lvisu)
        for lib, available in available_libs.items():
            if not available:
                self.lvisu.remove(lib)
        PyvoaInfo("Available graphical librairies : " + str(self.lvisu))

        self.lwhat = list(self.av.d_batchinput_args['what'])
        self.lplot = list(self.av.d_graphicsinput_args['typeofplot'])
        self.loption = list(self.av.d_batchinput_args['option'])

        self.ltiles = list(self.av.d_graphicsinput_args['tile'])
        self.lprojections = list(self.av.d_graphicsinput_args['projection'])

        self.largument = self.av.listargument
        self.largumentvalue = self.av.listargumentvalue
        self.listviskargskeys = self.av.listviskargskeys

        self.lpop = self.av.lpop

        self.db = ''
        self.gpdbuilder = None
        self.gpdbuilderdata = None
        self.gpdbuildergeo = None
        self.vis = None
        self.allvisu = None
        self.charts = None
        self.namefunction = None
        self._setkwargsvisu = None
        self.batch = False
        self.outcome = None
        self.reload = False

    def whattodo(self,):
        """Return the table of every argument pyvoa accepts, and of its values.

        Puts the selection arguments of :meth:`get`, :meth:`plot`, :meth:`hist`
        and :meth:`map` beside the drawing options, each with the values it
        takes. It is the whole reference the individual ``list*()`` methods
        answer one question of at a time.

        Returns
        -------
        pd.DataFrame
            Indexed by the methods an argument belongs to -- the drawing options
            are gathered under 'setoptvis' -- with the columns 'Arguments' and
            'Available options', sorted by argument name, descending.
        """
        dico1 = {k:str(v) for k,v in self.av.d_batchinput_args.items()}
        dico2 = {k:str(v) for k,v in self.av.d_graphicsinput_args.items()}
        dico2['vis'] = self.lvisu
        def df(d,k):
            """Turn one argument dictionary into a two-column frame.

            Parameters
            ----------
            d : dict
                argument name -> accepted values.
            k : str
                the methods these arguments belong to, used as the index.

            Returns
            -------
            pd.DataFrame
                columns 'Arguments' and 'Available options'.
            """
            m = pd.DataFrame.from_dict(d.items())
            m['index'] = len(m)*[k]
            m=m.set_index('index')
            m.columns = ['Arguments', 'Available options']
            return m
        pd1 = df(dico1,'get, hist, map, plot, ')
        pd1.index = np.where(pd1.Arguments=='dateslider','hist, map', pd1.index)
        pd1.index = np.where(pd1.Arguments=='output','get', pd1.index)
        pd1.index = np.where(pd1.Arguments=='typeofhist','hist',pd1.index)
        pd1.index = np.where(pd1.Arguments=='typeofplot','plot', pd1.index)
        pd2 = df(dico2,'setoptvis')
        pd1=pd.concat([pd1,pd2])
        pd1.index = pd1.index.rename('Methods')
        pd1 = pd1.sort_values(by='Arguments',ascending = False)
        return pd1

    def setlive(self,live=True):
        """Choose where the data are downloaded from.

        By default, pyvoa reads every file from a frozen Zenodo archive, so that
        a given release always returns the same data. Calling setlive(True)
        switches to the live upstream sources, i.e. the 'urlparent' field of the
        json database description files for the epidemiological data.

        The live sources are the most recent ones, but they may have moved,
        changed format or disappeared. Some datasets have no live source
        declared; those keep using the archive and a warning is issued. The
        geographic references (borders, populations, regions) are read from
        the archive in both modes, since a moved upstream page would break
        every database built on them.

        Parameters
        ----------
        live : bool
            True to use the live sources, False for the archive.

        Returns
        -------
        bool
            The data source mode which has been set.
        """
        if live not in [0,1]:
            raise PyvoaError('live must be a boolean ... ')
        previous = get_live_mode()
        set_live_mode(live)
        if get_live_mode() != previous:
            # the currently loaded database comes from the other source, so it
            # must be parsed again by the next setwhom call
            self.db = ''
            self.gpdbuilder = None
            self.gpdbuilderdata = None
            self.gpdbuildergeo = None
            self.allvisu = None
        if get_live_mode():
            PyvoaWarning('Using live upstream data sources. '
                         'Results may change from one day to the next, and some '
                         'sources may be unreachable.')
        else:
            info('Using the archived (Zenodo) data sources.')
        return get_live_mode()

    def getlive(self,):
        """Say whether the live upstream sources are in use.

        Returns
        -------
        bool
            True when the live upstream sources are used, False when the frozen
            Zenodo archive is.
        """
        return get_live_mode()

    def set_verbose_mode(self, v):
        """Set how much pyvoa prints.

        The verbosity is global to the library: it governs info(), verb(),
        PyvoaInfo() and PyvoaWarning() wherever they are called, not only the
        front end.

        Parameters
        ----------
        v : int
            0 to silence everything, 1 for information and warnings, which is
            the default, 2 to add the debug output. At verbosity 2 pandas and
            the standard warnings filter are set back to their default noise;
            below it, both are quietened.

        Returns
        -------
        int
            The verbosity which has been set.

        Raises
        ------
        PyvoaError
            If v is not 0, 1 or 2.
        """
        if v not in (0, 1, 2):
            raise PyvoaError('verbose mode must be 0 (silent), 1 (info) or 2 (debug) ...')
        return _set_verbose_mode(v)

    def get_verbose_mode(self):
        """Return how much pyvoa prints.

        Returns
        -------
        int
            0 if silent, 1 for information and warnings, 2 for debug.
        """
        return _get_verbose_mode()

    def setwhom(self,base,**kwargs):
        """Select the database the following calls read from.

        With ``reload=True``, the default, parses its files, builds its
        geography and saves the result as pickles; with ``reload=False``, reads
        the table, the variables and the locations back from those pickles
        instead, or parses and saves them if this machine has none yet. Either
        way it downloads only what the cache lacks: an archived
        file once and for all, a file read from its provider again once its
        copy is a few hours old (:meth:`setlive`). It then prints the summary
        :meth:`get_echoinfo` gives. Asking for the database already selected is not skipped: it is
        done again, as ``reload`` says. This is the call every other one depends
        on: nothing but :meth:`listwhom` works before it.

        Parsing says what it leaves out. Rows that give no location -- cases
        of no known province, as in ``sciensano`` (1.4 % of Belgium's),
        ``minciencia`` (about 3 %) or ``ebolardc`` -- are left out with a
        warning giving their share of each variable: a sum over the locations
        then falls short of the national figure by as much. Identifiers that
        match no location of the geography -- national totals listed among
        regions, cruise ships, Berlin's districts given beside Berlin -- are
        left out too, and listed with ``set_verbose_mode(2)``.

        Parameters
        ----------
        base : str
            The database to select; :meth:`listwhom` lists them.
        reload : bool, optional
            True, the default, parses the files again, as the cache holds
            them. False reads the pickle of a previous parse instead, without
            parsing; a database never loaded on this machine is parsed then,
            once, as with True, and saved for the next time. That pickle is read back as it was saved, unchecked: one
            saved by an earlier release of pyvoa, or from a stored copy pyvoa
            has since replaced because it was not the archived file, stays as
            it is until a call with ``reload=True``. :meth:`getwhom`
            with ``detailed`` and :meth:`getwhichinfo`, which read what only
            the parser knows, parse it then, once.

        Raises
        ------
        PyvoaError
            If ``reload`` is not a boolean, or if ``base`` is not a database
            pyvoa knows.
        """
        reload = kwargs.get('reload', True)
        self.reload = reload
        self.db = base
        if reload not in [0,1]:
            raise PyvoaError('reload must be a boolean ... ')
        if base not in self.listwhom():
            raise PyvoaError(base + ' is not a supported GPDBuilder. '
                                    'See pyvoa.fron.listwhom() for the full list.')

        # with reload=False the data come from the pickles, which the builder
        # reads back itself: it is not to parse the database again
        self.gpdbuilder  = builder.GPDBuilder(db_name=base, parse=reload)
        self.gpdbuilderdata, self.gpdbuildergeo, self.allvisu = self.gpdbuilder.factory(reload)
        # reload=False parses all the same a database with no pickle on this
        # machine: what follows answers from that parse
        reload = self.gpdbuilder.reload
        self.reload = reload
        if not reload:
            saved = self.gpdbuilder.getsavedlists()
            self.lwhich = saved['listwhich']
            self.lwhere = saved['listwhere']

        self.get_echoinfo({'reload': reload, 'lwhere': self.listwhere(),
                           'lwhich': self.listwhich(), 'mypd': self.gpdbuilderdata})

    def get_echoinfo(self, dico = None):
         """Print a summary of the selected database.

         Reports its catalogue entry, as :meth:`listwhom` gives it -- disease,
         provider, coverage, licence of the data, availability --, the variables it
         offers, a handful of example locations, and the first and last dates
         it covers. Output goes through info(), so it is silent at verbosity
         0. :meth:`setwhom` calls it with what it has just parsed or read back.

         Parameters
         ----------
         dico : dict, optional
             'lwhich', the variables; 'lwhere', the locations, as
             :meth:`listwhere` gives them; 'mypd', the parsed table, whose
             'date' column gives the dates. A 'reload' key is accepted and
             ignored. Left out, the summary is that of the database currently
             selected.

         Raises
         ------
         PyvoaError
             If called without ``dico`` before any database was selected.
         """
         if dico is None:
             if not self.db or self.gpdbuilderdata is None:
                 raise PyvoaError('No database selected yet: see setwhom().')
             dico = {'lwhich': self.listwhich(), 'lwhere': self.listwhere(),
                     'mypd': self.gpdbuilderdata}
         # reload  = dico['reload']
         lwhich  = dico['lwhich']
         lwhere  = dico['lwhere']
         mypd    = dico['mypd']

         info('Few information concernant the selected database : ', self.db)
         # its catalogue entry, from the descriptor (reviewer 4, point 10)
         entry = self._whom_entry(self.meta.getcurrentmetadata(self.db))
         info('Disease : ', entry['disease'])
         info('Provider : ', entry['provider'])
         info('Coverage : ', entry['iso3'] + ', ' + entry['granularity'])
         info('Licence of the data : ', entry['licence'])
         info('Availability : ', entry['availability'])
         info('Available key-words, which ∈', sorted(lwhich))
         if isinstance(lwhere, list):
               sample = random.choices(lwhere, k=min(5, len(lwhere)))
               suffix = ' ...'
         else:
               sample = lwhere
               suffix = ''
         info('Example of where : ', sample, suffix)
         def returndate(mydate):
             d = mydate
             day = d.day
             month = d.month
             year = d.year
             return str(day)+'/'+str(month)+'/'+str(year)
         info('Last date data ',returndate(mypd['date'].max()))
         info('First date data ',returndate(mypd['date'].min()))


    def listwhere(self, cluster_and_not = True):
        """List the locations the current database can be asked for.

        Asks the builder of the selected database, whose ``listwhere`` describes
        what a location is for each granularity; when the database was read
        back from its pickles (``reload=False``), returns the list saved with
        them instead.

        Parameters
        ----------
        cluster_and_not : bool
            If True, the default, return the individual locations *and* the
            clusters -- names standing for a group of locations, such as a
            continent. If False, return the clusters only.

        Returns
        -------
        list of str or str
            The locations, sorted. In a national or sub-national database they
            are written as :meth:`get` writes them: the geography's names, a
            name it gives in capitals title-cased (Greece's prefectures).
        """
        lwhere = None
        if self.reload:
            lwhere = self.gpdbuilder.listwhere(cluster_and_not)
        else:
            lwhere = self.lwhere
            # the pickle keeps both answers; one written before it did holds
            # a single list
            if isinstance(lwhere, dict):
                lwhere = lwhere[bool(cluster_and_not)]
        # the names written as get() writes them: Greece's prefectures, which
        # the geography gives in capitals, title-cased. Only for a national or
        # sub-national database, whose names all come from its geography: a
        # world-wide one lists groupings such as 'OECD' too
        iso3 = self.meta.getcurrentmetadata(self.db)['geoinfo']['iso3']
        if isinstance(lwhere, list) and iso3 not in ('WLD', 'EUR'):
            lwhere = sorted(shown_name(w) for w in lwhere)
        return lwhere

    def help(self,):
        """Print the full pyvoa command reference to the terminal.

        Delegates to pyvoa.help.display_full_help().
        """
        return h.display_full_help()

    def input_wrapper(func):
        """Validate and format the input arguments of a chart method.

        Ensures the arguments are properly formatted and validated before they
        reach the decorated function. Transforms 'where', 'which' and 'option'
        into lists when they are not already, and checks the compatibility of the
        visualisation options with the function asked for ('get', 'plot', 'hist'
        or 'map').

        Parameters
        ----------
        func : function
            The function to be decorated.

        Returns
        -------
        function
            The decorated function, with input handling and validation.

        Raises
        ------
        PyvoaError
            If the input arguments are not properly formatted, or if there are
            compatibility issues between the visualisation options and the
            requested function.
        """
        @wraps(func)
        def wrapper(self,**kwargs):
            """Wrap and format the user input arguments for the geopd_builder class.

            Fills a missing argument with its default value, transforms 'where',
            'which' and 'option' into lists when they are not already, and orders the
            items of 'option'. A frame passed as 'input' is replaced by a copy, so
            the columns added downstream never reach the caller's frame.
            """
            input = kwargs.get('input',pd.DataFrame())
            if not isinstance(input,pd.DataFrame):
                raise PyvoaError('input field must be a pd.DataFrame()!')
            # a copy, so that the caller's frame never gains the columns added here
            input = input.copy()
            if 'input' in kwargs:
                kwargs['input'] = input
            if not input.empty:
                if 'date' not in input or 'where' not in input:
                    raise PyvoaError('input should have date and where columns')
                if len(input.columns)<3:
                    raise PyvoaError('input should have date, where and at least one data column')

            if self.gpdbuilderdata is None and input.empty:
                raise PyvoaError("Does setwhom has been defined ???")

            if func.__name__ == 'get':
                if 'typeofhist' in list(kwargs.keys()) or 'typeofplot' in list(kwargs.keys()):
                    raise PyvoaError("Argument ERROR")
            elif func.__name__ == 'plot':
              if 'typeofhist' in list(kwargs.keys()):
                    raise PyvoaError("Argument ERROR")
            elif func.__name__ == 'hist':
              if 'typeofplot' in list(kwargs.keys()):
                    raise PyvoaError("Argument ERROR")
            elif func.__name__ == 'map':
              if 'typeofhist' in list(kwargs.keys()) or 'typeofplot' in list(kwargs.keys()):
                    raise PyvoaError("Argument ERROR")
            else:
                raise PyvoaError("What function is this "+func.__name__)

            kwargs_keystesting(kwargs,self.largument + self.listviskargskeys,' kwargs keys not recognized ...')

            default = { k:[v[0]] if isinstance(v,list) else v for k,v in self.av.d_batchinput_args.items()}
            default['output'] = default['output'][0]
            default['input'] = kwargs.get('input',pd.DataFrame())
            dicovisu = {k:kwargs.get(k,v[0]) if isinstance(v,list) else kwargs.get(k,v) for k,v in self.av.d_graphicsinput_args.items()}
            for i in self.av.d_graphicsinput_args:
                kwargs_values_testing(
                    dicovisu[i],
                    self.av.d_graphicsinput_args[i],
                    f"value of {i} not correct"
                )
            kwargs['maxlettersdisplayed']=kwargs.get('maxlettersdisplayed',InputOption().d_graphicsinput_args['maxlettersdisplayed'])

            for k in default:
                if k in kwargs and k not in ['when','input']:
                    if isinstance(kwargs[k],list):
                        default[k] = kwargs[k]
                    else:
                        default[k] = [kwargs[k]]
                default['when'] = kwargs.get('when')

            kwargs = {**default, **dicovisu}
            kwargs['what'] = kwargs.get('what',self.lwhat[0])
            kwargs_values_testing(kwargs['what'],self.av.d_batchinput_args['what'],'Bad what values ...')
            if isinstance(kwargs['what'],list):
                kwargs['what'] = kwargs['what'][0]
            kwargs['kwargsuser'] = kwargs.copy()

            if kwargs['where'][0] == '':
                if input.empty:
                    if self.gpdbuilderdata is not None:
                        kwargs['where'] = list(self.gpdbuilderdata['where'].unique())
                else:
                    kwargs['where'] = list(input['where'].unique())

            if not all_or_none_lists(kwargs['where']):
                raise PyvoaError('For coherence all the element in where must have the same type list or not list ...')
            if 'sumall' in kwargs['option']:
                kwargs['option'].remove('sumall')
                kwargs['option'].append('sumall')
                if len(kwargs['which'])>1:
                    raise PyvoaError('sumall option incompatible with multiple variables... please keep only one variable!')

                #if not when:
                #    kwargs['when'] = input.date.min().strftime("%d/%m/%Y")+':'+input.date.max().strftime("%d/%m/%Y")
            if kwargs['which'] == '':
                try:
                    if kwargs['input'].empty:
                        kwargs['which'] = prioritize_keyword(self.listwhich())[0]
                    else:
                        kwargs['which'] =  next(c for c in kwargs['input'].columns if c not in ['where', 'date','code','geometry'])
                except Exception:
                    raise PyvoaError("Don't know which value can be requested")
            if kwargs['input'].empty:
                kwargs['input'] = self.gpdbuilderdata
                transfo = convertmercator(self.gpdbuildergeo)
                kwargs['input'] = pd.merge(kwargs['input'],transfo,how='left')
                kwargs = self.gpdbuilder.get_stats(**kwargs)
                kwargs['input'] = gpd.GeoDataFrame(kwargs['input'],geometry=kwargs['input'].geometry, crs="EPSG:4326")
            else:
                PyvoaInfo("In your DataFrame : the date must be in pd.to_datetime format !")
                if not all(col in input.columns for col in ['date', 'where']):
                    raise PyvoaError("['date', 'where'] must be in your pandas")
                if not all(i in input.columns for i in ['where', 'date']):
                    raise PyvoaError("Minimal requierement for your input pandas : 'where' AND 'date'  must be in the columns name")
                kwargs = builder.GPDBuilder().get_stats(**kwargs)
                self.db = 'in-house data'
                self.allvisu = AllVisu(self.db, kwargs['input'].copy())
            if kwargs['what'] != 'current':
                kwargs['which'] = [ i + ' '+ kwargs['what'] for i in kwargs['which']]
                kwargs['input'] = kwargs['input'].drop(columns=[c for c in kwargs['input'].columns if c.startswith(kwargs['which'][0]) and c ==kwargs['which'][0]+' '+kwargs['what']])
            else:
                kwargs['what'] = kwargs['which'][0]

            columns=list(kwargs['input'].columns)
            which = kwargs['which']
            ext = ' '.join(kwargs['option']).strip()
            d = {i: f"{i} {ext}".strip() for i in kwargs['which']}
            which = list(d.values())
            # 'normalize:...' is the one option the builder writes to a column
            # of its own, '<which> normalize:...'; the others change '<which>'
            # in place. The column handed out is that normalised one when it
            # exists, never the raw count under the normalised name.
            normalize = next((o for o in kwargs['option'] if o.startswith('normalize:')), None)
            source = {}
            for i, target in d.items():
                normed = f"{i} {normalize}" if normalize else None
                source[normed if normed in kwargs['input'].columns else i] = target
            cols_to_drop = [v for v in d.values() if v in kwargs['input'].columns and v not in source]
            kwargs['input'] = kwargs['input'].drop(columns=cols_to_drop)
            kwargs['input'] = kwargs['input'].rename(columns=source)

            if 'from_db' not in columns:
                kwargs['input']['from_db']=True
            tokeep = ['date', 'where']+ (['code'] if 'code' in columns else []) + ['from_db'] + which + (['geometry'] if 'geometry' in columns else [])
            kwargs['input'] = kwargs['input'][tokeep]
            kwargs['which'] = which
            # location names are left whole here: get() hands them out, and the
            # dense map joins its geometry on them. They are cut to
            # 'maxlettersdisplayed' by AllVisu, for the charts only.
            return func(self,**kwargs)
        return wrapper

    def input_visuwrapper(func):
        """Refuse a chart the requested backend cannot draw.

        Checks that the input arguments of the decorated function are compatible
        with the function asked for, in particular that 'hist' and 'map' are given
        a single variable and that a date slider is asked for only under bokeh.

        Parameters
        ----------
        func : function
            The function to be decorated.

        Returns
        -------
        function
            The decorated function, with input handling and validation.

        Raises
        ------
        PyvoaError
            If the input arguments are not properly formatted, or if there are
            compatibility issues between the visualisation options and the
            requested function.
        """
        @wraps(func)
        def inner(self,**kwargs):
            """Refuse a chart the current backend cannot draw.

            Gives each location a colour of its own, from the tab20 cycle, in a
            'color' column the charts draw with; then checks that a backend is
            set, that a date slider is asked for only in bokeh, and that hist()
            and map() are given a single variable.
            """
            wheres = kwargs['input']['where'].unique()
            colors = {w: plt.cm.tab20(i % 20) for i, w in enumerate(wheres)}
            # get() hands 'where' out as a Categorical, whose map() cannot take
            # tuple values: pandas builds a MultiIndex of categories out of them
            kwargs['input']['color'] = kwargs['input']['where'].astype(object).map(colors)
            if self._setkwargsvisu is None:
                raise PyvoaError("vis is not set can you can not use charts functions  ...")
            kwargs['vis'] = self.vis
            if not isinstance(kwargs['typeofmap'],list):
                kwargs['typeofmap'] = [kwargs['typeofmap']]
            if 'get' not in func.__name__:
                z = { **self.getkwargsvisu(), **kwargs }
            if self.getvis() is not None:
                # the date slider moves the date of a histogram, a pie chart or
                # a map. A time series has every date drawn already: plot()
                # used to take the keyword and ignore it
                if z.get('dateslider') and func.__name__ == 'plot':
                    raise PyvoaError("dateslider is available for hist() and map() only, not for plot()")
                if func.__name__ in ['hist','map']:
                    if z['dateslider'] and self.vis != 'bokeh':
                        raise PyvoaError('dateslider available only visu Bokeh')

                    if isinstance(z['which'],list) and len(z['which'])>1:
                        raise PyvoaError("Histo and map available only for ONE variable ...")

                    if func.__name__ == 'map':
                            z.pop('typeofhist')
                            z.pop('typeofplot')
                            z.pop('bins')
                return func(self,**z)
            else:
                PyvoaWarning("Graphics asked can't be displayed, no visualization has been setted")
        return inner

    def decoget(func):
        """Decorate casting the assembled table to the requested output type.

        Reads the 'output' keyword and converts the DataFrame the wrapper built
        into a pandas or geopandas frame, a dict, a list or a numpy array. It
        decorates get() and plot(); hist() and map() do without it.
        """
        @wraps(func)
        def inner(self,**kwargs):
            """Cast the assembled table to the type 'output' asks for.

            Drops the bookkeeping 'from_db' column, falls back to a plain
            pandas frame when there is no geometry to hand out, and orders the
            locations by the value they reach on the last date selected -- the order
            the charts draw in. 'dict', 'list' and 'array' return there and then, so
            that ordering applies to the two frame outputs only.
            """
            output = kwargs.get('output')
            pandy = kwargs.get('input')
            if 'from_db' in pandy.columns:
                pandy=pandy.drop(columns='from_db')
            if 'geometry' not in list(pandy.columns):
                output = 'pandas'
            if isinstance(output,list):
                output=output[0]
            self.setnamefunction(self.get)
            if output == 'pandas':
                def color_df(val):
                    """Return the display colour of one column: date blue, where red."""
                    if val.columns=='date':
                        return 'blue'
                    elif val.columns=='where':
                        return 'red'
                    else:
                        return 'black'
                if 'geometry' in list(pandy.columns):
                    pandy = pandy.drop(columns='geometry')
                casted_data = pandy.copy()
                col=list(pandy.columns)
                mem=f'{pandy[col].memory_usage(deep=True).sum():,}'
                info('Memory usage of all columns: ' + mem + ' bytes')
            elif output == 'geopandas':
                if 'geometry' in list(pandy.columns):
                    casted_data = pandy.copy()
                else:
                    casted_data = pd.merge(pandy, self.gpdbuilder.getwheregeometrydescription(), on='where')
                    casted_data = gpd.GeoDataFrame(casted_data)
            elif output == 'dict':
                pandy=pandy.drop(columns='geometry')
                return pandy.to_dict('split')
            elif output == 'array':
                pandy=pandy.drop(columns='geometry')
                return pandy.to_numpy()
            elif output == 'list':
                pandy=pandy.drop(columns='geometry')
                return pandy.values.tolist()
            else:
                raise PyvoaError('Unknown output.')

            last_rows = casted_data[ casted_data.date == casted_data.date.max() ]
            last_rows = last_rows.sort_values(by=kwargs["which"], ascending=False)
            #where_ordered_bylastvalues = last_rows['where'].tolist()
            where_ordered_bylastvalues = last_rows['where'].drop_duplicates().tolist()
            casted_data['where'] = pd.Categorical(
                casted_data['where'],
                categories = where_ordered_bylastvalues,
                ordered=True
            )
            casted_data = casted_data.sort_values(['where','date']).reset_index(drop=True)
            kwargs['input'] = casted_data.copy()
            return func(self,**kwargs)
        return inner

    @input_wrapper
    @decoget
    def get(self,**kwargs):
        """Query the current database and return the data as a table.

        This is the data-access entry point of pyvoa. It applies the selection
        described by the keyword arguments to the database chosen with
        :meth:`setwhom`, and returns the result in the format asked for by
        ``output``. :meth:`plot`, :meth:`hist` and :meth:`map` take the same
        selection arguments and draw the result instead of returning it.

        A database must have been selected with :meth:`setwhom` beforehand,
        unless a table of your own is passed as ``input``.

        Parameters
        ----------
        where : str or list of str, optional
            The location(s) to select. Defaults to every location the database
            holds; :meth:`listwhere` lists them. A grouping of countries --
            'G20', 'European Union', 'Western Europe' -- stands for its members
            on 1 January 2021, whatever the dates asked for; give the countries
            themselves for another membership. A place is given by its name,
            regardless of case, or by its code: '91' and 'Essonne' select the
            same departement, '2a' and '2A' Corse-du-Sud. In a database of
            subregions a code is a subregion's -- '11' is the Aude, not
            Île-de-France, whose region code it is too; in a database of
            regions, a region's. In a table passed as ``input``, the names are
            those of its 'where' column, compared regardless of case.
        which : str or list of str, optional
            The variable(s) to read. Defaults to the death count when the
            database has one -- the first of 'tot_deaths', 'total_deaths',
            'tot_dc', 'total_dc' and 'tot_dchosp' it offers -- otherwise to
            its first cumulative variable, named ``tot_...`` or ``total_...``,
            in the order :meth:`listwhich` gives, and failing that to the first
            variable of that list.
        what : {'current', 'daily', 'weekly'}, optional
            How the values are reported. Defaults to 'current'; see
            :meth:`listwhat`.
        when : str, optional
            A date as ``dd/mm/yyyy``, or a range as ``dd/mm/yyyy:dd/mm/yyyy``.
            Either side of the range may be left empty. A date on which none
            of the locations has a value is moved, with a warning, to the
            nearest one that has, and a range is cut to them: 'daily' has no
            value on the first date of the data, 'weekly' none over its first
            seven. A range without any is refused.
        option : str or list of str, optional
            One or more of '', 'nonneg', 'smooth7', 'sumall' or
            'normalize:pop...'; see :meth:`listoption`.
        input : pandas.DataFrame, optional
            Read this table instead of the database. It must carry a 'date'
            column, a 'where' column and at least one column of data; a 'code'
            column is kept when there is one, but is not required. Selecting on
            a table of your own sets the current database to 'in-house data'.
            ``when`` cuts it as it cuts a database, and the table itself is
            never modified; a frame returned by :meth:`get` can be passed back.
        output : {'geopandas', 'pandas', 'list', 'dict', 'array'}, optional
            The type to return. Defaults to 'geopandas'; see :meth:`listoutput`.
            A table with no geometry to speak of -- one read from ``input``, or
            a database whose geography could not be resolved -- comes back as a
            plain pandas frame whatever this says.

        Returns
        -------
        pandas.DataFrame or geopandas.GeoDataFrame or list or dict or numpy.ndarray
            The selected data, in the type named by ``output``. The columns are
            'date', 'where', 'code' when the source carries one, then one column
            per variable of ``which``, named after it and suffixed with the
            options applied ('tot_deaths smooth7', say); 'geopandas' adds the
            'geometry' column, and the other four types drop it. 'dict' is a
            ``to_dict('split')``, so it holds 'index', 'columns' and 'data';
            'list' is a list of rows and 'array' the equivalent numpy array.

        Raises
        ------
        PyvoaError
            If no database has been selected and no ``input`` was given, if
            ``input`` is not a DataFrame or lacks its 'date', 'where' or data
            column, if a keyword or one of its values is not recognised, if a
            location asked for in ``where`` is absent from the database, if
            the range ``when`` asks for holds no value, or if ``typeofplot``
            or ``typeofhist`` is passed, both belonging to :meth:`plot` and
            :meth:`hist`.

        Notes
        -----
        The signature above is the one this method answers to, not the one written
        in the source below it: the decorators consume these keyword arguments and
        hand the undecorated body the assembled table. :meth:`whattodo` lists every
        argument together with the values it accepts.

        Location names are returned whole: the cut to ``maxlettersdisplayed``
        is made for the chart labels of :meth:`plot`, :meth:`hist` and
        :meth:`map` only. For the two frame outputs, 'where' is an *ordered*
        ``Categorical``, ranked by the value each location reaches on the last
        date selected, which is the order the charts draw in.

        Computations start from the running totals the sources publish, the
        variables named ``tot_...`` or ``total_...``. A day a source leaves
        empty is filled before anything else, location by location: a running
        total is interpolated linearly between the two values around it, so
        that a missing day, or a source published once a week, shows a steady
        increase rather than a zero followed by a jump, and the total is kept.
        A silence of more than a month is not interpolated, so as not to
        invent a pace over it: the last value is kept, as for any other
        variable. After a location's last published value, that value is
        kept; before its first, there is none.

        'daily' and 'weekly' are then the difference with the day, or the
        week, before: a series has no 'daily' value on its first day and no
        'weekly' value over its first seven. 'smooth7' replaces the series by
        its mean over the seven days ending on each date, with no value over a
        series' first six days, before any difference is taken: ``what='daily',
        option='smooth7'`` is the difference of two successive means, which is
        the mean of the seven daily values ending on the date, a seventh of
        'weekly'. The
        options are applied in the order given, 'sumall' last; 'nonneg'
        redistributes a decrease of a running total over the days before it,
        so as to keep the total. ``when`` is cut last: a value does not depend
        on the range asked for. It is cut to the dates on which one of the
        locations asked for at least has a value of the quantity handed out,
        so that no date comes out without any: ``what='daily'`` starts the
        day after the data, and a histogram or a map of their first date
        shows the day after, with a warning saying so.

        With 'sumall', a location named twice -- by itself and through a
        grouping or a region it belongs to -- counts once, and
        'normalize:...' gives the rate of the group: the count of its
        locations whose population is known, over that population, not a sum
        of rates. A location without a known population is left out of both,
        and a warning names it.
        """
        return kwargs['input']

    def decomap(func):
        """Decorate preparing the geometry a map is drawn from.

        Settles 'typeofmap' against the database: a national one ('not dense'
        by default) may be drawn dense or not, while a world-wide one has no
        such choice and is forced back to None. Then hands the geometry to the
        backend and shows the map it returns.
        """
        @wraps(func)
        def inner(self,**kwargs):
            """Settle 'typeofmap' and hand the geometry to the backend.

            A national geography may be drawn dense, which means swapping in the
            dissolved geometry and titlecasing the location names to match; a
            world-wide one has no such choice.
            """
            input = kwargs.get('input')
            # originalinput = input.copy()
            if 'geometry' not in list(input.columns):
                raise PyvoaError('No geometry inside your pandas, map can not be asked')
            # a location with data but no geometry of its own (Puerto Rico, Curaçao,
            # Lakshadweep, ...) carries an empty one: it is counted, not drawn
            if gpd.GeoSeries(input['geometry']).is_empty.all():
                raise PyvoaError('None of '+', '.join(str(w) for w in input['where'].unique())
                                 +' has a geometry to draw: get() returns its data, map() cannot show it.')
            # where = kwargs.get('where')

            mapoption = kwargs.get('typeofmap',None)
            # a table of one's own may be drawn with no database loaded: then
            # there is no national geography to make dense
            if self.gpdbuilder is not None and isinstance(self.gpdbuilder.gettypeofgeometry(), coge.GeoCountry):
                mapoption = kwargs.get('typeofmap','not dense')
            else:
                #PyvoaWarning('typeofmap not compatible with this db, dummy argument')
                mapoption = None

            if 'output' in kwargs:
                kwargs.pop('output')
            if 'pop' in kwargs:
                kwargs.pop('pop')
            # dateslider = kwargs.get('dateslider', None)

            if mapoption:
                if 'folium' in mapoption:
                    PyvoaWarning('Folium has been removed from this version... but it is still around and could be added easily.')
                    #print(self.av.test_add_graphics_libraries(['folium']))
                    #self.setvis('folium')
                if 'dense' in mapoption:
                    self.gpdbuilder.gettypeofgeometry().set_dense_geometry()
                    new_geo = self.gpdbuilder.geo.get_data()
                    granularity = self.meta.getcurrentmetadata(self.db)['geoinfo']['granularity']
                    new_geo = new_geo.rename(columns={'name_'+granularity:'where'})
                    new_geo['where'] = new_geo['where'].apply(lambda x: x.upper())
                    new_geo = new_geo.set_index('where')['geometry'].to_dict()
                    input['geometry'] = input['where'].apply(lambda x: x.upper()).map(new_geo)
                    # the names stay as the geography gives them (A10.2)
                    # input['where'] = input['where'].apply(lambda x: x.title())
                    kwargs['input'] = input
                else:
                    #if not self.gpdbuilder.gettypeofgeometry().is_exploded_geometry():
                    kwargs['input'] = input
            return func(self,**kwargs)
        return inner

    def decohist(func):
        """Decorate building a histogram and handing it on to be shown.

        Merges the stored drawing options into the call, drops the geometry
        column that bokeh has no use for, and asks the backend for the figure.
        The single-variable rule is enforced earlier, in input_visuwrapper.
        """
        @wraps(func)
        def inner(self,**kwargs):
            """Ask the backend for the histogram and pass it on to be shown.

            Merges the stored drawing options into the call and drops the geometry
            column, which bokeh has no use for. The location histogram of the
            matplotlib-like backends returns a pair, of which only the figure is kept.
            """
            # dateslider = kwargs.get('dateslider')
            typeofhist = kwargs.get('typeofhist')
            if self.getvis() == 'bokeh' and 'geometry' in kwargs['input'].columns:
                kwargs['input'] = kwargs['input'].drop(columns='geometry')
            if kwargs.get('pop'):
              kwargs.pop('pop')
            if self.getvis():
                z = { **self.getkwargsvisu(), **kwargs  }
                if self.getvis() not in ['bokeh'] and typeofhist == 'location' :
                    return func(self,self.allvisu.hist(**z))
                else:
                    return func(self,self.allvisu.hist(**z))
            else:
                raise PyvoaError(" No visualization has been set up !")
        return inner

    @input_wrapper
    @input_visuwrapper
    @decomap
    def map(self,**kwargs):
        """Draw the selected data on a choropleth map.

        Selects data exactly as :meth:`get` does, then renders it geographically
        with the current visualisation backend. Like :meth:`hist`, it takes a
        single variable. :meth:`setvis` must have chosen a backend first, and
        :meth:`setwhom` a database whose geography is known.

        Parameters
        ----------
        where : str or list of str, optional
            The location(s) to select. Defaults to every location the database
            holds; :meth:`listwhere` lists them. A grouping of countries --
            'G20', 'European Union', 'Western Europe' -- stands for its members
            on 1 January 2021, whatever the dates asked for; give the countries
            themselves for another membership. A place is given by its name,
            regardless of case, or by its code: '91' and 'Essonne' select the
            same departement, '2a' and '2A' Corse-du-Sud. In a database of
            subregions a code is a subregion's -- '11' is the Aude, not
            Île-de-France, whose region code it is too; in a database of
            regions, a region's. In a table passed as ``input``, the names are
            those of its 'where' column, compared regardless of case.
        which : str or list of str, optional
            The variable(s) to read. Defaults to the death count when the
            database has one -- the first of 'tot_deaths', 'total_deaths',
            'tot_dc', 'total_dc' and 'tot_dchosp' it offers -- otherwise to
            its first cumulative variable, named ``tot_...`` or ``total_...``,
            in the order :meth:`listwhich` gives, and failing that to the first
            variable of that list.
        what : {'current', 'daily', 'weekly'}, optional
            How the values are reported. Defaults to 'current'; see
            :meth:`listwhat`.
        when : str, optional
            A date as ``dd/mm/yyyy``, or a range as ``dd/mm/yyyy:dd/mm/yyyy``.
            Either side of the range may be left empty. A date on which none
            of the locations has a value is moved, with a warning, to the
            nearest one that has, and a range is cut to them: 'daily' has no
            value on the first date of the data, 'weekly' none over its first
            seven. A range without any is refused.
        option : str or list of str, optional
            One or more of '', 'nonneg', 'smooth7', 'sumall' or
            'normalize:pop...'; see :meth:`listoption`.
        input : pandas.DataFrame, optional
            Read this table instead of the database. It must carry a 'date'
            column, a 'where' column and at least one column of data; a 'code'
            column is kept when there is one, but is not required. Selecting on
            a table of your own sets the current database to 'in-house data'.
            ``when`` cuts it as it cuts a database, and the table itself is
            never modified; a frame returned by :meth:`get` can be passed back.
            Drawn without a database, it needs a 'geometry' column as well,
            as a GeoDataFrame has.
        typeofmap : str or list of str, optional
            How the geography is drawn, among 'not dense', 'dense' and
            'show_values'; :meth:`listmap` lists them. 'show_values' writes
            the value of each location on the map, at a point that always
            lies inside its shape, with three significant figures: plainly
            between 0.001 and 999 (``570``, ``0.0123``), in scientific
            notation otherwise (``5.49×10⁷``), on both backends. A location
            with no value, no geometry of its own, or outside the visible
            extent, is left unlabelled. It combines with the other values in
            a list, as in ``typeofmap=['dense', 'show_values']``.
        tile : {'openstreet', 'esri'}, optional
            The background tiles; :meth:`listtile` lists them. Defaults to
            'openstreet' (OpenStreetMap), the first of them, under bokeh and
            matplotlib alike; 'esri' is Esri's World Street Map. The tiles are
            credited in the bottom right corner of the map
            (``TILE_ATTRIBUTION`` in :mod:`pyvoa.kwargs_options`). A dense
            map is drawn without tiles. A bokeh map
            saved with :meth:`savefig` and opened as a local file shows
            OpenStreetMap's "Access blocked" tiles in some browsers (Firefox):
            such a page sends no Referer, which OpenStreetMap's tile usage
            policy requires. Serve the file instead (``python -m http.server``
            in its directory, then ``http://localhost:8000``), as Jupyter serves
            a notebook, or draw it with ``tile='esri'``.
        projection : {'eckert4', 'mercator'}, optional
            :meth:`listprojection` lists them. Under matplotlib, the
            projection of the map: 'eckert4', the
            default, is equal-area, so that a surface reads as what it is, and
            centred on the data for a national map; the tiles are reprojected
            onto it, and stop at the 180th meridian, beyond which they do not
            exist. 'mercator' is Web Mercator. Bokeh, whose tiles exist in Web
            Mercator only, always draws Mercator and ignores it.
        vis : {'matplotlib', 'bokeh'}, optional
            The backend to draw with; :meth:`listvis` gives the ones actually
            installed.
        title, copyright : str, optional
            The text drawn on the figure.
        mode : {'mouse', 'vline', 'hline'}, optional
            The hover mode.
        guideline : bool, optional
            Whether to draw the guide lines.
        scale : {'linear', 'log'}, optional
            The scale of the value axis. Defaults to 'linear'.
        maxlettersdisplayed : int, optional
            Length past which a location name is cut in the labels, legends and
            tooltips of the chart, followed by '...'; 25 by default, 5 at least.
            Two names cut to the same label keep their full length. The data
            themselves are not affected: :meth:`get` returns the names whole.
        maxcountrydisplayed : int, optional
            How many locations the chart shows at most; 12 by default. The time
            series and the histograms by location keep that many; the pie
            charts and the histograms by value gather the others into a
            'SumOthers' slice, which a pie chart also gives every location
            under 2 % of the total, too thin a slice for its label. With
            matplotlib, a pie chart writes the percentage on the slices of 5 %
            or more, and gives every slice with its percentage in the legend.
            Must be a positive integer.
        pyvoalogo : bool, optional
            Stamp the pyvoa logo on the figure. Defaults to False.
        return_pltaxis : bool, optional
            Under matplotlib, return the axes the chart was drawn on, the
            default, rather than None. The other backends ignore it.
        dateslider : bool, optional
            Add a slider over the dates. Bokeh only.

        Returns
        -------
        object
            Under matplotlib, the axes of the map, or None if
            ``return_pltaxis`` is False; under bokeh, None. Either way the map
            is shown, unless :meth:`setbatch` was called, and kept for
            :meth:`savefig`; a bokeh figure is not returned, so that a notebook
            does not print it a second time.

        Raises
        ------
        PyvoaError
            If no backend has been set up, if ``which`` names more than one
            variable, if ``dateslider`` is asked for outside bokeh, if a keyword
            or one of its values is not recognised, if the range ``when`` asks
            for holds no value, if every value to draw is zero, or if
            ``typeofplot`` or ``typeofhist`` is passed, both belonging to
            :meth:`plot` and :meth:`hist`.

        Notes
        -----
        The signature above is the one this method answers to, not the one written
        in the source below it: the decorators consume these keyword arguments and
        hand the undecorated body the map it has built. :meth:`whattodo` lists every
        argument together with the values it accepts.
        """
        self.setnamefunction(self.map)
        if self.getvis():
            z = {**kwargs , **self.getkwargsvisu()}
            fig = self.allvisu.map(**z)
            #return self.outcome
        else:
            raise PyvoaError(" No visualization has been set up !")
        #fig = self.outcome
        if self.getvis() == 'bokeh':
            from bokeh.io import (
            show,
            )
            if not self.batch:
                show(fig)
        else:
            import matplotlib.pyplot as plt
            if not self.batch:
                plt.show()
        # whatever the backend: savefig() reads self.outcome
        self.outcome = fig
        # a bokeh figure has been shown already: returned as well, a notebook
        # would print its repr ("Tabs(id=...)") under the chart
        if self.getvis() == 'bokeh':
            return None
        return fig

    @input_wrapper
    @input_visuwrapper
    @decohist
    def hist(self,fig):
        """Draw the selected data as a histogram or a pie chart.

        Selects data exactly as :meth:`get` does, then renders it with the current
        visualisation backend instead of returning it. Unlike :meth:`plot`, it
        takes a single variable. :meth:`setvis` must have chosen a backend first,
        and :meth:`setwhom` a database.

        Parameters
        ----------
        where : str or list of str, optional
            The location(s) to select. Defaults to every location the database
            holds; :meth:`listwhere` lists them. A grouping of countries --
            'G20', 'European Union', 'Western Europe' -- stands for its members
            on 1 January 2021, whatever the dates asked for; give the countries
            themselves for another membership. A place is given by its name,
            regardless of case, or by its code: '91' and 'Essonne' select the
            same departement, '2a' and '2A' Corse-du-Sud. In a database of
            subregions a code is a subregion's -- '11' is the Aude, not
            Île-de-France, whose region code it is too; in a database of
            regions, a region's. In a table passed as ``input``, the names are
            those of its 'where' column, compared regardless of case.
        which : str or list of str, optional
            The variable(s) to read. Defaults to the death count when the
            database has one -- the first of 'tot_deaths', 'total_deaths',
            'tot_dc', 'total_dc' and 'tot_dchosp' it offers -- otherwise to
            its first cumulative variable, named ``tot_...`` or ``total_...``,
            in the order :meth:`listwhich` gives, and failing that to the first
            variable of that list.
        what : {'current', 'daily', 'weekly'}, optional
            How the values are reported. Defaults to 'current'; see
            :meth:`listwhat`.
        when : str, optional
            A date as ``dd/mm/yyyy``, or a range as ``dd/mm/yyyy:dd/mm/yyyy``.
            Either side of the range may be left empty. A date on which none
            of the locations has a value is moved, with a warning, to the
            nearest one that has, and a range is cut to them: 'daily' has no
            value on the first date of the data, 'weekly' none over its first
            seven. A range without any is refused.
        option : str or list of str, optional
            One or more of '', 'nonneg', 'smooth7', 'sumall' or
            'normalize:pop...'; see :meth:`listoption`.
        input : pandas.DataFrame, optional
            Read this table instead of the database. It must carry a 'date'
            column, a 'where' column and at least one column of data; a 'code'
            column is kept when there is one, but is not required. Selecting on
            a table of your own sets the current database to 'in-house data'.
            ``when`` cuts it as it cuts a database, and the table itself is
            never modified; a frame returned by :meth:`get` can be passed back.
        typeofhist : {'location', 'value', 'pie'}, optional
            The kind of histogram. Defaults to 'location'; :meth:`listhist` lists
            them. A pie chart takes no negative value, and needs one at least
            that is not zero.
        bins : int, optional
            The number of bins. Defaults to 10.
        orientation : {'horizontal', 'vertical'}, optional
            The direction the bars run in.
        vis : {'matplotlib', 'bokeh'}, optional
            The backend to draw with; :meth:`listvis` gives the ones actually
            installed.
        title, copyright : str, optional
            The text drawn on the figure.
        mode : {'mouse', 'vline', 'hline'}, optional
            The hover mode.
        guideline : bool, optional
            Whether to draw the guide lines.
        scale : {'linear', 'log'}, optional
            The scale of the value axis. Defaults to 'linear'.
        maxlettersdisplayed : int, optional
            Length past which a location name is cut in the labels, legends and
            tooltips of the chart, followed by '...'; 25 by default, 5 at least.
            Two names cut to the same label keep their full length. The data
            themselves are not affected: :meth:`get` returns the names whole.
        maxcountrydisplayed : int, optional
            How many locations the chart shows at most; 12 by default. The time
            series and the histograms by location keep that many; the pie
            charts and the histograms by value gather the others into a
            'SumOthers' slice, which a pie chart also gives every location
            under 2 % of the total, too thin a slice for its label. With
            matplotlib, a pie chart writes the percentage on the slices of 5 %
            or more, and gives every slice with its percentage in the legend.
            Must be a positive integer.
        pyvoalogo : bool, optional
            Stamp the pyvoa logo on the figure. Defaults to False.
        return_pltaxis : bool, optional
            Under matplotlib, return the axes the chart was drawn on, the
            default, rather than None. The other backends ignore it.
        dateslider : bool, optional
            Add a slider over the dates. Bokeh only.

        Returns
        -------
        object
            Under matplotlib, the axes of the chart, or None if
            ``return_pltaxis`` is False; under bokeh, None. Either way the
            chart is shown, unless :meth:`setbatch` was called, and kept for
            :meth:`savefig`; a bokeh figure is not returned, so that a notebook
            does not print it a second time.

        Raises
        ------
        PyvoaError
            If no backend has been set up, if ``which`` names more than one
            variable, if a keyword or one of its values is not recognised, if
            the range ``when`` asks for holds no value, if every value to draw
            is zero, or if ``typeofplot`` is passed, which belongs to
            :meth:`plot`.

        Notes
        -----
        The signature above is the one this method answers to, not the one written
        in the source below it: the decorators consume these keyword arguments and
        hand the undecorated body the figure it has built. :meth:`whattodo` lists every
        argument together with the values it accepts.
        """
        self.setnamefunction(self.hist)
        if self.getvis() == 'bokeh':
            from bokeh.io import (
            show,
            )
            if not self.batch and fig:
                show(fig)
        else:
            import matplotlib.pyplot as plt
            if not self.batch:
                plt.show()
        # whatever the backend: savefig() reads self.outcome
        self.outcome = fig
        # a bokeh figure has been shown already: returned as well, a notebook
        # would print its repr ("Tabs(id=...)") under the chart
        if self.getvis() == 'bokeh':
            return None
        return fig

    def decoplot(func):
        """Decorate preparing the data of a time-series plot.

        Reads 'typeofplot', refuses 'versus' with more than two variables, and
        merges the stored drawing options into the call.
        """
        @wraps(func)
        def inner(self,**kwargs):
            """Ask the backend for the plot and pass it on to be shown.

            Merges the stored drawing options into the call and refuses a 'versus'
            plot of anything but exactly two variables.
            """
            which = kwargs.get('which')
            typeofplot = kwargs.get('typeofplot',self.listplot()[0])
            if kwargs.get('output'):
                kwargs.pop('output')
            if typeofplot == 'versus' and len(which)>2:
                raise PyvoaError(" versus can be used with 2 variables and only 2 !")
            if kwargs.get('pop'):
                kwargs.pop('pop')
            if self.getvis():
                z = {**self.getkwargsvisu(),**kwargs}
                return func(self,self.allvisu.plot(**z))
            else:
                raise PyvoaError(" No visualization has been set up !")
        return inner

    @input_wrapper
    @input_visuwrapper
    @decoget
    @decoplot
    def plot(self,fig):
        """Draw the selected data as a time series.

        Selects data exactly as :meth:`get` does, then renders it with the current
        visualisation backend instead of returning it. :meth:`setvis` must have
        chosen a backend first, and :meth:`setwhom` a database.

        Parameters
        ----------
        where : str or list of str, optional
            The location(s) to select. Defaults to every location the database
            holds; :meth:`listwhere` lists them. A grouping of countries --
            'G20', 'European Union', 'Western Europe' -- stands for its members
            on 1 January 2021, whatever the dates asked for; give the countries
            themselves for another membership. A place is given by its name,
            regardless of case, or by its code: '91' and 'Essonne' select the
            same departement, '2a' and '2A' Corse-du-Sud. In a database of
            subregions a code is a subregion's -- '11' is the Aude, not
            Île-de-France, whose region code it is too; in a database of
            regions, a region's. In a table passed as ``input``, the names are
            those of its 'where' column, compared regardless of case.
        which : str or list of str, optional
            The variable(s) to read. Defaults to the death count when the
            database has one -- the first of 'tot_deaths', 'total_deaths',
            'tot_dc', 'total_dc' and 'tot_dchosp' it offers -- otherwise to
            its first cumulative variable, named ``tot_...`` or ``total_...``,
            in the order :meth:`listwhich` gives, and failing that to the first
            variable of that list.
        what : {'current', 'daily', 'weekly'}, optional
            How the values are reported. Defaults to 'current'; see
            :meth:`listwhat`.
        when : str, optional
            A date as ``dd/mm/yyyy``, or a range as ``dd/mm/yyyy:dd/mm/yyyy``.
            Either side of the range may be left empty. A date on which none
            of the locations has a value is moved, with a warning, to the
            nearest one that has, and a range is cut to them: 'daily' has no
            value on the first date of the data, 'weekly' none over its first
            seven. A range without any is refused.
        option : str or list of str, optional
            One or more of '', 'nonneg', 'smooth7', 'sumall' or
            'normalize:pop...'; see :meth:`listoption`.
        input : pandas.DataFrame, optional
            Read this table instead of the database. It must carry a 'date'
            column, a 'where' column and at least one column of data; a 'code'
            column is kept when there is one, but is not required. Selecting on
            a table of your own sets the current database to 'in-house data'.
            ``when`` cuts it as it cuts a database, and the table itself is
            never modified; a frame returned by :meth:`get` can be passed back.
        typeofplot : {'date', 'compare', 'versus', 'spiral', 'yearly'}, optional
            The kind of plot. Defaults to 'date'; :meth:`listplot` lists them.
            'compare' and 'spiral' are bokeh only, and 'versus' takes exactly two
            variables.
        vis : {'matplotlib', 'bokeh'}, optional
            The backend to draw with; :meth:`listvis` gives the ones actually
            installed.
        title, copyright : str, optional
            The text drawn on the figure.
        mode : {'mouse', 'vline', 'hline'}, optional
            The hover mode.
        guideline : bool, optional
            Whether to draw the guide lines.
        scale : {'linear', 'log'}, optional
            The scale of the value axis. Defaults to 'linear'.
        maxlettersdisplayed : int, optional
            Length past which a location name is cut in the labels, legends and
            tooltips of the chart, followed by '...'; 25 by default, 5 at least.
            Two names cut to the same label keep their full length. The data
            themselves are not affected: :meth:`get` returns the names whole.
        maxcountrydisplayed : int, optional
            How many locations the chart shows at most; 12 by default. The time
            series and the histograms by location keep that many; the pie
            charts and the histograms by value gather the others into a
            'SumOthers' slice, which a pie chart also gives every location
            under 2 % of the total, too thin a slice for its label. With
            matplotlib, a pie chart writes the percentage on the slices of 5 %
            or more, and gives every slice with its percentage in the legend.
            Must be a positive integer.
        pyvoalogo : bool, optional
            Stamp the pyvoa logo on the figure. Defaults to False.
        return_pltaxis : bool, optional
            Under matplotlib, return the axes the chart was drawn on, the
            default, rather than None. The other backends ignore it.
        dateslider : bool, optional
            Not available: a time series draws every date already, and a
            PyvoaError is raised when it is asked for. See :meth:`hist` and
            :meth:`map`.

        Returns
        -------
        object
            Under matplotlib, the axes of the chart, or None if
            ``return_pltaxis`` is False; under bokeh, None. Either way the
            chart is shown, unless :meth:`setbatch` was called, and kept for
            :meth:`savefig`; a bokeh figure is not returned, so that a notebook
            does not print it a second time.

        Raises
        ------
        PyvoaError
            If no backend has been set up, if 'versus' is asked for with other
            than two variables, if a keyword or one of its values is not
            recognised, if the range ``when`` asks for holds no value, if
            ``typeofhist`` is passed, which belongs to :meth:`hist`, or if
            ``dateslider`` is asked for.

        Notes
        -----
        The signature above is the one this method answers to, not the one written
        in the source below it: the decorators consume these keyword arguments and
        hand the undecorated body the figure it has built. :meth:`whattodo` lists every
        argument together with the values it accepts.
        """
        self.setnamefunction(self.plot)
        ''' show plot '''
        if self.getvis() == 'bokeh':
            from bokeh.io import (
            show,
            )
            if not self.batch:
                show(fig)
        else:
            import matplotlib.pyplot as plt
            if not self.batch:
                plt.show()
        # outside the batch test and the backend test, as in map() and hist():
        # savefig() reads self.outcome, and setbatch() must not leave it unset.
        self.outcome = fig
        # a bokeh figure has been shown already: returned as well, a notebook
        # would print its repr ("Tabs(id=...)") under the chart
        if self.getvis() == 'bokeh':
            return None
        return fig

    def setnamefunction(self,name):
        """Record which method produced the last result.

        Parameters
        ----------
        name : callable
            The method being run; only its name is kept. :meth:`savefig` reads it
            back, to refuse to save a table as if it were a figure.
        """
        # self.namefunction = name : it updates the visu + redraws the last chart
        self.namefunction = name.__name__

    def getnamefunction(self,):
        """Return the name of the method that produced the last result.

        Returns
        -------
        str or None
            'get', 'plot', 'hist' or 'map', or None if none has been called yet.
        """
        return self.namefunction

    def listoutput(self,):
        """List the types :meth:`get` can return.

        Returns
        -------
        list of str
            The values 'output' accepts, the first of which is the default.
        """
        return list(self.av.d_batchinput_args['output'])

    def listvis(self,):
        """List the backends the charts can be drawn with.

        Returns
        -------
        list of str
            Those of 'matplotlib' and 'bokeh' that are installed.
        """
        return self.lvisu

    def listmap(self,):
        """List the map types available.

        Returns
        -------
        list
            the values 'typeofmap' accepts. 'folium' is left out: it is
            selected through map(typeofmap='folium') but is not a rendering
            mode of the other backends.
        """
        optmap = [ i for i in list(self.av.d_graphicsinput_args['typeofmap']) if i ]
        if 'folium' in optmap:
            optmap.remove('folium')
        return optmap

    def listwhom(self, detailed = False):
        """List the databases pyvoa ships.

        Parameters
        ----------
        detailed : bool, optional
            If True, describe each database rather than only naming it.
            Defaults to False.

        Returns
        -------
        list of str or pandas.DataFrame
            The database names, sorted; or, if ``detailed``, a DataFrame indexed
            by them, with their 'disease', the 'provider' of their data, their
            'iso3' code, their 'granularity', the 'licence' of their data and
            their 'availability': 'archive and live', 'archive only' or 'live
            only'. These come from the JSON descriptors, so they are listed
            without any network. The variables are not listed: they are only
            known once a database is parsed, see :meth:`listwhich`.

        Notes
        -----
        The licence is the provider's, kept with the Zenodo mirror where there
        is one; it governs reuse of the data, not pyvoa's MIT licence. Some
        restrict it: ``imed`` forbids commercial use, ``ebolardc`` asks for
        permission before republication.
        """
        allpd  = self.meta.getallmetadata()
        namedb = allpd.name.to_list()
        namedb.sort()

        if detailed:
            entries = {}
            for i in namedb:
                mypd = allpd.loc[allpd.name.isin([i])]
                if mypd.validejson.values  == 'GOOD':
                    entries[i] = self._whom_entry(mypd.parsingjson.values[0])
            whom = pd.DataFrame.from_dict(entries, orient='index')
            whom.index.name = 'dbname'
            return whom
        else:
            return namedb

    @staticmethod
    def _whom_entry(meta):
        """Return the catalogue entry of a database, from its JSON description.

        Parameters
        ----------
        meta : dict
            the JSON description of the database.

        Returns
        -------
        dict
            'disease', 'provider', 'iso3', 'granularity', 'licence' and
            'availability': 'live only' without a Zenodo mirror, 'archive
            only' with a dataset dead upstream, 'archive and live' otherwise.
        """
        datasets = meta['datasets']
        if not all('zenodo.org' in d['urldata'] for d in datasets):
            availability = 'live only'
        elif any(d.get('archiveonly') for d in datasets):
            availability = 'archive only'
        else:
            availability = 'archive and live'
        return {'disease': meta.get('disease', ''),
                'provider': meta.get('provider', ''),
                'iso3': meta['geoinfo']['iso3'],
                'granularity': meta['geoinfo']['granularity'],
                'licence': meta.get('licence', ''),
                'availability': availability}

    def listwhat(self,):
        """List the ways a variable can be reported.

        Returns
        -------
        list of str
            The values 'what' accepts: 'current' for the value as the database
            gives it, 'daily' and 'weekly' for its variation over that span,
            with no value over the first day, or the first seven, of a series.
            The notes of :meth:`get` say how the days a source left empty are
            filled.
        """
        return self.lwhat

    def listchart(self,):
        """List the charts the current backend can draw.

        Returns
        -------
        pd.Series
            the plot, histogram and map types supported by the
            backend chosen with setvis(), indexed by method name.

        Raises
        ------
        PyvoaError
            if no backend has been set.
        """
        if self.vis is None:
            raise PyvoaError('Vis has not be set !')
        return self.av.pdcharts[self.vis]

    def listhist(self,):
        """List the histogram types the current backend can draw.

        Returns
        -------
        list of str
            The values 'typeofhist' accepts under the backend chosen with
            :meth:`setvis`.

        Raises
        ------
        PyvoaError
            If no backend has been set.
        """
        if self.vis is None:
            raise PyvoaError('Vis has not be set !')
        self.lhist = self.av.pdcharts[self.vis]['hist']
        self.lhist = ast.literal_eval(self.lhist.split("=", 1)[1])
        return self.lhist

    def listplot(self,):
        """List the plot types the current backend can draw.

        Returns
        -------
        list of str
            The values 'typeofplot' accepts under the backend chosen with
            :meth:`setvis`. They are not the same for every backend: bokeh draws
            'compare' and 'spiral', the others do not.

        Raises
        ------
        PyvoaError
            If no backend has been set.
        """
        if self.vis is None:
            raise PyvoaError('Vis has not be set !')
        self.lplot = self.av.pdcharts[self.vis]['plot']
        self.lplot = ast.literal_eval(self.lplot.split("=", 1)[1])
        return self.lplot

    def listoption(self,):
        """List the transformations 'option' can apply to a variable.

        Returns
        -------
        list of str
            'nonneg', 'smooth7', 'sumall' and the 'normalize:pop...' scales.
            The empty option, which is the default and does nothing, is left out.
            'nonneg' removes the decreases of a running total while keeping the
            total; 'smooth7' is the mean over the seven days ending on each date;
            see the notes of :meth:`get`.
        """
        return [x for x in self.loption if x != '']

    def listargument(self,):
        """List the selection keywords.

        Returns
        -------
        list of str
            The arguments :meth:`get`, :meth:`plot`, :meth:`hist` and :meth:`map`
            all take: 'where', 'option', 'which', 'what', 'when', 'input' and
            'output'. :meth:`listargumentvalue` gives what each one accepts.
        """
        return self.largument

    def listargumentvalue(self,):
        """List the values each selection keyword accepts.

        Returns
        -------
        list
            One entry per keyword of :meth:`listargument`, in the same order.
            A keyword with a fixed set of values -- 'option', 'what', 'output'
            -- carries that set, its default first; one taking free-form input
            -- 'where', 'which', 'when', 'input' -- carries only the empty value
            standing for its default.
        """
        return self.largumentvalue

    def listtile(self,):
        """List the background tiles a map can be drawn on.

        Returns
        -------
        list of str
            The values 'tile' accepts.

        Raises
        ------
        PyvoaError
            If no backend has been set, or if the current backend draws no
            map at all.
        """
        if self.vis is None:
            raise PyvoaError('Vis has not be set !')
        if self.av.pdcharts[self.vis]['map']:
            return self.ltiles
        else:
            raise PyvoaError(self.vis+ ' : has not map function !')

    def listprojection(self,):
        """List the projections a map can be drawn in.

        Returns
        -------
        list of str
            The values 'projection' accepts, the default first: 'eckert4', an
            equal-area projection, then 'mercator'. Under bokeh, whose tiles
            exist in Web Mercator only, a map is always drawn in Mercator, and
            the list is ['mercator'].

        Raises
        ------
        PyvoaError
            If no backend has been set, or if the current backend draws no
            map at all.
        """
        if self.vis is None:
            raise PyvoaError('Vis has not be set !')
        if self.av.pdcharts[self.vis]['map']:
            if self.vis == 'bokeh':
                return ['mercator']
            return self.lprojections
        else:
            raise PyvoaError(self.vis+ ' : has not map function !')

    def listwhich(self):
        """List the variables the current database offers.

        Asks the builder of the selected database; when it was read back from
        its pickles (``reload=False``), returns the list saved with them
        instead.

        Returns
        -------
        list of str
            The values 'which' accepts. Beware that the default of 'which' is
            not necessarily the first of them, as :meth:`get` describes.
        """
        if self.reload:
            return self.gpdbuilder.listwhich()
        else:
            return self.lwhich


    def listpop(self):
        """List the population scales 'option' can normalise by.

        Returns
        -------
        list of str
            The 'normalize:pop' option and its per-100, per-1000, ... variants,
            each dividing the variable by the population of the location at that
            scale.
        """
        return self.lpop

    def getwhom(self, db = None, detailed=False,return_error=True):
        """Return the database currently selected.

        Parameters
        ----------
        db : str, optional
            Print the catalogue entry of this database instead of reporting the
            current one, and return None. Only has an effect together with
            ``detailed``.
        detailed : bool, optional
            Also print the catalogue entry of the database, as
            :meth:`listwhom` gives it: disease, provider, ISO3 code,
            granularity, licence of the data and availability. Defaults to
            False.
        return_error : bool, optional
            Whether the absence of a selected database is an error. True, the
            default, raises; False returns None instead.

        Returns
        -------
        str or None
            The name of the current database.

        Raises
        ------
        PyvoaError
            If no database has been selected and ``return_error`` is True.
        """
        if db:
            if detailed:
                whomlist=self.listwhom(True)
                print(whomlist[whomlist.index == db])
                return None
        else:
            if self.db=='':
                if return_error:
                    raise PyvoaError('Something went wrong ... does a db has been loaded ? (setwhom)')
                else:
                    return None
            if detailed:
                whomlist=self.listwhom(True)
                print(whomlist[whomlist.index==self.db])
            return self.db

    def getdbmetadata(self,db=None):
        """Return the JSON description of a database.

        Parameters
        ----------
        db : str
            the database to describe. Defaults to the one selected
            with setwhom().

        Returns
        -------
        dict
            its metadata -- geography, datasets, urls and columns.

        Raises
        ------
        PyvoaError
            if db is not a known database, or if none was given and
            none has been selected.
        """
        if db:
            if db in self.listwhom():
               return self.meta.getcurrentmetadata(db)
            else:
               raise PyvoaError('Database'+ db +' is not in the pyvoa listing, please have a look')
        elif self.db:
            return self.meta.getcurrentmetadata(self.db)
        else:
            raise PyvoaError('Database has not been defined')

    def getwhichinfo(self, which=None):
        """Describe one variable of the current database, or all of them.

        Parameters
        ----------
        which : str, optional
            The variable to describe. Its definition and the url it was parsed
            from are printed, and nothing is returned. Left out, the description
            of every dataset of the database is returned instead.

        Returns
        -------
        pandas.DataFrame or None
            The description of the database, or None when ``which`` was given.

        Raises
        ------
        PyvoaError
            If ``which`` is not a variable of the current database.
        """
        if which:
            if which in self.listwhich():
                print(self.gpdbuilder.get_parserdb().get_keyword_definition(which))
                print('Parsed from this url:',self.gpdbuilder.get_parserdb().get_keyword_url(which))
            else:
                raise PyvoaError('This value do not exist please check.'+'Available variable so far in this db ' + str(self.listwhich()))
        else:
            df = self.gpdbuilder.get_parserdb().get_dbdescription()
            return df

    def getdatabase(self,):
        """Return the whole database, as parsed, for every location and variable.

        The table :meth:`get` selects from, before any selection: this is the
        raw material, not a query. When the database was read back from its
        pickles (``reload=False``), the table saved with them is returned, with
        a warning.

        Returns
        -------
        pandas.DataFrame
            Every variable of the current database, for every location and date.
        """
        if self.reload:
            return self.gpdbuilder.getdatabase()
        else:
            PyvoaWarning("Pandas pyvoa postprocessing can only be requested when a reload is False")
            return self.gpdbuilderdata

    def setkwargsvisu(self,**kwargs):
        """Keep drawing options to apply to the charts that follow.

        Calling it again adds to the options already kept rather than replacing
        them, and an option given as empty or False is ignored, so that a stored
        value can never be unset this way.

        Parameters
        ----------
        **kwargs
            Any of the drawing options :meth:`whattodo` lists under 'setoptvis'.
        """
        if self._setkwargsvisu:
            for k,v in kwargs.items():
                if v:
                    self._setkwargsvisu[k] = v
        else:
            self._setkwargsvisu = kwargs

    def getkwargsvisu(self,):
        """Return the drawing options set by setkwargsvisu().

        Returns
        -------
        dict
            the stored options, or None if none have been set.
        """
        return self._setkwargsvisu

    def setvis(self,vis=' '):
        """Choose the backend the charts are drawn with.

        :meth:`plot`, :meth:`hist` and :meth:`map` refuse to draw until this has
        been called once.

        Parameters
        ----------
        vis : str
            The backend to draw with. :meth:`listvis` gives the ones actually
            installed, among 'matplotlib' and 'bokeh'.

        Raises
        ------
        PyvoaError
            If that backend is not among the installed ones.

        Notes
        -----
        Under matplotlib, the type of a chart is sized relative to
        ``matplotlib.rcParams['font.size']``, 10 points unless set otherwise:
        setting it scales every text of the chart, legends included.

        Examples
        --------
        >>> pv.setvis('matplotlib')
        """
        if vis not in self.lvisu:
            raise PyvoaError("Sorry but " + vis + " visualisation isn't installed ")
        else:
            self.vis = vis
            PyvoaInfo(f"The visualization has been set correctly to: {vis}")
        self.setkwargsvisu(vis=vis)

    def setbatch(self,):
        """Stop the charts from being shown as they are built.

        In batch mode the chart methods return their figure without displaying
        it, which is what a script writing files rather than driving a notebook
        wants.
        """
        self.batch = True

    def getvis(self,):
        """Return the backend the charts are drawn with.

        Returns
        -------
        str or None
            The backend set by :meth:`setvis`, or None while none has been chosen.
        """
        return self.vis

    def saveoutput(self,**kwargs):
        """Save output to a specified format.

        This method saves a pandas DataFrame to a file in the specified format. It requires a pandas DataFrame to be provided and allows for customization of the save format and file name.

        Parameters
        ----------
        **kwargs
            Keyword arguments that can include:
            - pandas (pd.DataFrame): The DataFrame to save. This is mandatory.
            - saveformat (str): 'excel' or 'csv'. Default is 'excel'.
            - savename (str): The file name, without its extension. Left
            empty, it defaults to 'pyvoa_out', so the file is written as
            pyvoa_out.xlsx or pyvoa_out.csv.

        Raises
        ------
        PyvoaError
            If the provided DataFrame is empty, if mandatory arguments are not provided,
            if the format is neither 'excel' nor 'csv', or if no database has been
            selected yet with setwhom().

        Notes
        -----
        The dates of the table given are written as dd/mm/yyyy strings, and that
        conversion is made on the table itself, not on a copy: the frame you pass
        comes back with its 'date' column turned to text. Pass a copy to keep it
        usable afterwards.
        """
        kwargs_keystesting(kwargs, ['pandas','saveformat','savename'], 'Bad args used in the pyvoa.saveoutput function.')
        pandy = kwargs.get('pandas', pd.DataFrame())
        saveformat = kwargs.get('saveformat', 'excel')
        savename = kwargs.get('savename', '')
        if pandy.empty:
            raise PyvoaError('Pandas to save is mandatory there is not default !')
        else:
            # The writer lives on GPDBuilder, which only exists once a database
            # has been selected. Without this, the call below fails on None with
            # an AttributeError, which is not the library's exception type.
            if self.gpdbuilder is None:
                raise PyvoaError('Something went wrong ... does a db has been loaded ? (setwhom)')
            self.gpdbuilder.saveoutput(pandas=pandy,saveformat=saveformat,savename=savename)

    def savefig(self,name):
        """Save the last chart drawn to a file.

        Parameters
        ----------
        name : str
            The file to write. Under bokeh the chart is an html page and '.html'
            is appended; the other backends write the image format the extension
            asks for, the figure trimmed to its content.

        Raises
        ------
        PyvoaError
            If the last call was :meth:`get`, whose result is a table and belongs
            to :meth:`saveoutput` instead.

        Notes
        -----
        A bokeh map on OpenStreetMap tiles, saved here and opened by double
        click as a local file, may show "Access blocked" tiles instead of the
        map: a page opened as ``file://`` sends no Referer, which
        OpenStreetMap's tile usage policy requires of a browser. Serve it
        (``python -m http.server`` in its directory, then
        ``http://localhost:8000``), or draw the map with ``tile='esri'``.
        """
        if  self.getnamefunction() != 'get':
            if self.getvis() == 'bokeh':
                ''' Not so easy to save a png with bokeh ... error from geckodriver and Chromium
                from bokeh.io import export_png
                try:
                    import bokeh
                except:
                    raise PyvoaError('selenium is needed ... pip install selenium')
                export_png(self.outcome, filename=name)
                '''
                from bokeh.io import save
                from bokeh.resources import CDN

                # the file is named here rather than by output_file(), which
                # sets it for the whole session: the next chart shown would
                # then be written into it, over the one saved
                save(self.outcome, filename=name+'.html', resources=CDN, title='pyvoa')
            else:
                    # bbox_inches='tight': the location histogram puts its
                    # labels outside the axes and the legend to the right of
                    # them, and the default bounding box cuts both off.
                    self.outcome.figure.savefig(name, bbox_inches='tight')
            print('Figure :', name, ' has been saved ')
        else:
            raise PyvoaError('savefig can\'t be used to store a panda DataFrame')

# this trick allow you to do
# import pyvoa.front as pv
# pv.setwhom(...)
# pv.map(...)

__pyvoafront_instance__ = front()

from pyvoa.__version__ import __author__, __email__, __version__

__pyvoafront_instance__.__version__ = __version__
__pyvoafront_instance__.__author__ = __author__
__pyvoafront_instance__.__email__ = __email__

import sys

module = sys.modules[__name__]

for attr_name in dir(__pyvoafront_instance__):
    if not attr_name.startswith("_") and callable(getattr(__pyvoafront_instance__, attr_name)):
        setattr(module, attr_name, getattr(__pyvoafront_instance__, attr_name))
