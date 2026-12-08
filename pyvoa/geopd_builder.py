"""Assembly of a parsed database and its geography.

``GPDBuilder`` joins the DataFrame produced by ``pyvoa.jsondb_parser`` to the
matching geography, applies the statistical options a query asks for -- daily
and weekly differences, smoothing, cumulative sums, normalisation by population
-- and hands back one GeoDataFrame together with the visualisation dispatcher
built for it.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import datetime as dt
import difflib
import re

import geopandas as gpd
import numpy as np
import pandas as pd
import pycountry

import pyvoa.geo as coge
import pyvoa.jsondb_parser as parser
from pyvoa.kwargs_options import InputOption
from pyvoa.tools import (
   PyvoaError,
   PyvoaWarning,
   _quiet_chained_assignment,
   dumppkl,
   extract_dates,
   flat_list,
   get_live_mode,
   getnonnegfunc,
   info,
   kwargs_values_testing,
   pklexists,
   readpkl,
   tostdstring,
   verb,
)

_quiet_chained_assignment()


def is_cumulative(name):
    """Return whether a variable is named as a running total.

    pyvoa names its cumulative variables ``tot_...`` or ``total_...``; the
    default ``which`` of ``get()`` rests on the same rule.

    Parameters
    ----------
    name : str
        The name of the variable.

    Returns
    -------
    bool
        True if the name starts with ``tot_`` or ``total_``.
    """
    return str(name).startswith(('tot_', 'total_'))


# the longest gap, in days, over which a running total is interpolated
MAX_INTERPOLATED_GAP = 31


def fill_gaps(values, cumulative):
    """Return one location's series with the days its source left empty filled.

    A running total is interpolated linearly between two published values: a
    day, or a week, that the source skipped then takes its share of the
    increase reported at the end of the gap, instead of an increase of zero
    followed by the whole of it at once, and the total is unchanged. A gap of
    more than ``MAX_INTERPOLATED_GAP`` days is not interpolated: a constant
    pace over months of silence (816 days in one of owid's vaccination series)
    would be invented, so the last value is kept, as for any other variable.
    After its last published value a series keeps that value; before its
    first it has none, as filling backwards gave sumeau's ratio54, measured
    from February 2024, as a constant over the 18 months before.

    Parameters
    ----------
    values : pandas.Series
        The values of one location, in date order, one row a day.
    cumulative : bool
        Whether the series is a running total, see :func:`is_cumulative`.

    Returns
    -------
    pandas.Series
        The series with its gaps filled, on the same index.
    """
    if cumulative and values.dtype.kind in 'fiu' and values.isna().any():
        values = pd.Series(values.to_numpy(dtype=float, na_value=np.nan),
                           index=values.index, name=values.name)
        missing = values.isna()
        # the length of the gap each empty day belongs to
        gap = missing.groupby((~missing).cumsum()).transform('sum')
        interpolated = values.interpolate(limit_area='inside')
        values = interpolated.where(~missing | (gap <= MAX_INTERPOLATED_GAP))
    return values.ffill()


def read_when(when):
    """Return the dates a 'when' argument asks for.

    Parameters
    ----------
    when : str or None
        A date, ``dd/mm/yyyy``, or a range, ``dd/mm/yyyy:dd/mm/yyyy`` with
        either side possibly left empty; see :func:`pyvoa.tools.extract_dates`,
        which checks them.

    Returns
    -------
    tuple or None
        None when no date is asked for, else ``(first, last, single)``: the
        first and last dates as ``pandas.Timestamp``, None for a side of the
        range left empty, and whether a single date was asked for, in which
        case first and last are that date.
    """
    if not when or when == ['']:
        return None
    first, last = extract_dates(when)

    def stamp(day):
        # a Timestamp spans 1678 to 2261: a date beyond is moved anyway
        return pd.Timestamp(min(max(day, dt.date(1678, 1, 1)), dt.date(2261, 12, 31)))

    sides = when.split(':')
    if len(sides) == 1:
        return stamp(last), stamp(last), True
    return (stamp(first) if sides[0] else None,
            stamp(last) if sides[1] else None, False)


def starts_later(dates, data_first, what, options):
    """Return why a quantity has no value on the first dates of the data.

    Parameters
    ----------
    dates : pandas.Series
        The dates on which one location at least has a value of the quantity.
    data_first : pandas.Timestamp
        The first date with data, for the same locations.
    what : str
        'current', 'daily' or 'weekly'.
    options : list of str
        The options applied.

    Returns
    -------
    str
        An aside for the messages of :func:`settle_when` -- " (the data start
        on 16/01/2025, and a series has no 'daily' value on its first day)" --,
        or '' when the quantity starts with the data.
    """
    if dates.empty or pd.isna(data_first) or dates.min() <= data_first:
        return ''
    reasons = []
    if 'smooth7' in options:
        reasons.append("no 'smooth7' value over its first six days")
    if what == 'daily':
        reasons.append("no 'daily' value on its first day")
    elif what == 'weekly':
        reasons.append("no 'weekly' value over its first seven days")
    because = ', and a series has ' + ' and '.join(reasons) if reasons else ''
    return f" (the data start on {data_first:%d/%m/%Y}{because})"


def settle_when(dates, asked, name, why=''):
    """Return the first and last dates of a query, among those with a value.

    A query reads the dates on which one of its locations at least has a
    value of the quantity asked for, which may start after the data do:
    'daily' has no value on the first date, 'weekly' none over the first
    seven. Without a date asked for, the query takes them all. A single date
    outside them is moved to the nearest one, and a range cut to them, with a
    warning; a side of the range left empty is cut without one. A range with
    none of them is refused.

    Parameters
    ----------
    dates : pandas.Series
        The dates on which one location at least has a value.
    asked : tuple or None
        What :func:`read_when` made of 'when'.
    name : str
        The quantity, as get() names its column, for the messages.
    why : str, optional
        Why its values start after the data, see :func:`starts_later`.

    Returns
    -------
    tuple of pandas.Timestamp
        The first and last dates of the query, twice the same for one date.

    Raises
    ------
    PyvoaError
        If the quantity has no value at all, or none over the range asked for.
    """
    if dates.empty:
        raise PyvoaError(f"No value of '{name}' for the locations asked for.")
    first, last = dates.min(), dates.max()
    if asked is None:
        return first, last
    beg, end, single = asked
    day = '%d/%m/%Y'
    if single:
        if beg < first:
            PyvoaWarning(f"No value of '{name}' before {first:{day}}{why}: "
                         f"{first:{day}} is considered.")
            return first, first
        if beg > last:
            PyvoaWarning(f"No value of '{name}' after {last:{day}}: {last:{day}} is considered.")
            return last, last
        return beg, end
    before = end is not None and end < first
    if before or (beg is not None and beg > last):
        if beg is None:
            span = f'up to {end:{day}}'
        elif end is None:
            span = f'from {beg:{day}} on'
        else:
            span = f'from {beg:{day}} to {end:{day}}'
        raise PyvoaError(f"No value of '{name}' {span}{why if before else ''}: "
                         f"its values run from {first:{day}} to {last:{day}}.")
    if beg is None or beg < first:
        if beg is not None:
            PyvoaWarning(f"No value of '{name}' before {first:{day}}{why}: "
                         f"the range starts on {first:{day}}.")
        beg = first
    if end is None or end > last:
        if end is not None:
            PyvoaWarning(f"No value of '{name}' after {last:{day}}: the range ends on {last:{day}}.")
        end = last
    return beg, end


class GPDBuilder:
   """One database, joined to its geography and ready to be queried.

   Built from the name of a database: parses it through
   ``pyvoa.jsondb_parser``, attaches the geometry of the locations it covers,
   and keeps the result as a single GeoDataFrame. :meth:`get_stats` then applies
   to it the statistical options a query asks for -- daily and weekly
   differences, smoothing, cumulative sums, normalisation by population.

   ``front`` builds one of these per database selected with ``setwhom()``; there
   is no reason to build one directly.
   """

   def __init__(self, db_name = None, parse = True):
        """Build the GeoDataFrame of one database.

        Calls the parser for the data, the geography for the locations, and
        the visualisation dispatcher for the charts, so that a GPDBuilder is
        usable as soon as it is built.

        Parameters
        ----------
        db_name : str
            The database to load. With None, nothing is loaded.
        parse : bool
            True, the default, parses the database at once. False leaves it
            unparsed, for ``front.setwhom(reload=False)``, which reads the data
            back from the pickles instead: the parser is then only built if
            something asks for it, through :meth:`get_parserdb` -- as
            :meth:`factory` does when there is no pickle to read.
        """
        if db_name is not None:
            verb("Init of geopd_builder.GPDBuilder()")
            self.db = db_name
            self.currentmetadata = parser.MetaInfo().getcurrentmetadata(db_name)
            self.currentdata = parser.DataParser(db_name) if parse else None
            # self.slocation = self.currentdata.get_locations()
            #self.geo = self.currentdata.get_geo()
            # what DataParser.get_world_boolean() answers, read off the metadata
            # so that it needs no parse
            self.db_world = self.currentmetadata['geoinfo']['granularity'] == 'country'
            self.codisp  = None
            self.code = self.currentmetadata['geoinfo']['iso3']
            self.granularity = self.currentmetadata['geoinfo']['granularity']
            self.namecountry = self.currentmetadata['geoinfo']['iso3']
            self._gi = coge.GeoInfo()
            self.namepkldata = None
            self.namepklgeo = None
            self.reload  = False
            try:
                if self.granularity == 'country':
                       self.geo = coge.GeoManager('name')
                       geopan = gpd.GeoDataFrame()#crs="EPSG:4326")
                       info = coge.GeoInfo()
                       alllocationsgeo = self.geo.get_GeoRegion().get_countries_from_region('world')
                       geopan['where'] = [self.geo.to_standard(c)[0] for c in alllocationsgeo]
                       geopan = info.add_field(field=['geometry'],input=geopan ,geofield='where')
                       geopan = gpd.GeoDataFrame(geopan, geometry=geopan.geometry, crs="EPSG:4326")
                       geopan = geopan[geopan['where'] != 'Antarctica']
                       where_kindgeo = geopan.dropna().reset_index(drop=True)
                else:
                       self.geo = coge.GeoCountry(self.code)
                       if self.granularity == 'region':
                            where_kindgeo = self.geo.get_region_list()[['code_region', 'name_region', 'geometry']]
                            where_kindgeo = where_kindgeo.rename(columns={'name_region': 'where'})
                            if self.code == 'PRT':
                                 tmp = where_kindgeo.rename(columns={'name_region': 'where'})
                                 tmp = tmp.loc[tmp.code_region=='PT.99']
                                 self.boundary_metropole =tmp['geometry'].total_bounds
                            if self.code == 'FRA':
                                 tmp = where_kindgeo.rename(columns={'name_region': 'where'})
                                 tmp = tmp.loc[tmp.code_region=='999']
                                 self.boundary_metropole =tmp['geometry'].total_bounds
                       elif self.granularity == 'subregion':
                            where_kindgeo = self.geo.get_subregion_list()[['code_subregion', 'name_subregion', 'geometry']]
                            where_kindgeo = where_kindgeo.rename(columns={'name_subregion': 'where'})
                       else:
                           raise PyvoaError('What is the granularity of your  database ?')
            except Exception as e:
                raise PyvoaError('What data base are you looking for ?') from e
            self.where_geodescription = where_kindgeo
        else:
            self.db = 'in-house data'
            self.currentdata = None

   def getwheregeometrydescription(self,):
        """Return the geometry of each location, as a 'where'/'geometry' frame."""
        return self.where_geodescription

   def gettypeofgeometry(self):
        """Return the geography object backing this database.

        Returns
        -------
        A GeoManager for a world-wide database, a GeoCountry otherwise.
        front reads its type to decide how to draw a map.
        """
        return self.geo

   def get_available_keywords(self):
       """Return available from the jsondb_parser."""
       return self.get_parserdb().get_available_keywords()

   def factory(self,reload=True):
       """Provide the data, the geometry and the charts of the database.

       The pickles of a database are written and read here, and nowhere else.
       With ``reload=True``, splits the table the parser built into its data
       and its geometry and saves both as pickles in the pyvoa cache -- the
       data with the list :meth:`listwhich` gives and both answers of
       :meth:`listwhere`, the geometry with the description of the locations.
       With ``reload=False``, reads them back instead, without parsing: build
       the GPDBuilder with ``parse=False`` for that. A database never saved on
       this machine -- a first session, a fresh cache -- has no pickle to read:
       it is parsed and saved then, as with ``reload=True``, and
       :attr:`reload` says so afterwards. Either way, builds the
       AllVisu that draws them, and keeps the two lists for
       :meth:`getsavedlists`. A database parsed in live mode has pickles of
       its own (``<db>_live.pkl``), so that ``reload=False`` reads back the
       parse of the mode in force, never the other's.

       Parameters
       ----------
       reload : bool
           True, the default, parses and saves; False reads the saved pickles,
           or parses and saves if there are none.

       Returns
       -------
       tuple
           (the data, without its geometry; one 'where'/'geometry' row per
           location; the AllVisu).
       """
       # the live parse has pickles of its own: shared, a live parse left its
       # data where reload=False read them back in archive mode, unannounced
       # f = self.db+'.pkl'
       f = self.db+('_live' if get_live_mode() else '')+'.pkl'
       self.namepkldata = 'data'+f
       self.namepklgeo  = 'geo'+f
       if not reload and not (pklexists(self.namepkldata) and pklexists(self.namepklgeo)):
          # nothing saved on this machine yet: a script or a notebook asking
          # reload=False for its speed would fail on a fresh installation
          info(f"{self.db} has not been parsed on this machine yet: parsing it now.")
          reload = True
       if reload:
          data, geo=self.split_data_geo(self.get_parserdb().get_maingeopandas())
          datadata = {}
          datadata['listwhich'] = self.listwhich(self.db)
          # both answers, since front.listwhere() takes the flag
          datadata['listwhere'] = {flag: self.listwhere(flag) for flag in (True, False)}
          datadata['data'] = data
          dumppkl(self.namepkldata, datadata)
          geodata = {}
          geodata['geo'] = geo
          geodata['geodescription'] = self.where_geodescription
          dumppkl(self.namepklgeo,geodata)
       else:
          datadata = readpkl(self.namepkldata)
          data = datadata['data']
          geo = readpkl(self.namepklgeo)['geo']
       self.savedlists = {'listwhich': datadata['listwhich'],
                          'listwhere': datadata['listwhere']}

       self.setvisu(self.db,geo)
       self.reload = reload
       return data,geo,self.getvisu()

   def getsavedlists(self):
       """Return the variables and the locations saved with the data.

       What :meth:`listwhich` and :meth:`listwhere` gave when the database was
       parsed, as :meth:`factory` saved or read them back: front answers from
       them when it did not reload.

       Returns
       -------
       dict
           'listwhich', a list; 'listwhere', both answers of
           :meth:`listwhere` keyed on its flag -- or a single list, from a
           pickle saved before both were kept.
       """
       return self.savedlists

   def getpklname(self,geoordata='geo'):
        """Return the name of the pickle the data or the geometry was saved to.

        Parameters
        ----------
        geoordata : str
            'geo', the default, for the geometry pickle, or 'data' for the data
            one.

        Raises
        ------
        PyvoaError
            If ``geoordata`` is neither.
        """
        if geoordata == 'geo':
            return self.namepklgeo
        elif geoordata == 'data':
            return self.namepkldata
        else:
            raise PyvoaError("No geo nor data ... crashed")

   def getdatabase(self):
        """Return the whole database, as parsed, for every location and variable.

        The table :meth:`get` selects from, before any selection: this is the raw
        material, not a query. Its size is reported through info().

        Returns
        -------
        pandas.DataFrame
            Every variable of the current database, for every location and date.
        """
        df = self.get_parserdb().get_maingeopandas()
        mem=f'{df.memory_usage(deep=True).sum():,}'
        info('Memory usage of all columns: ' + mem + ' bytes')
        return df

   @staticmethod
   def split_data_geo(mypyvoageopd):
      """Split a geo DataFrame into its data and its geometry.

      The geometry repeats on every date, which is wasteful to carry around
      and to pickle. Splitting it out leaves one row per location.

      Parameters
      ----------
      mypyvoageopd : gpd.GeoDataFrame
          the full frame.

      Returns
      -------
      tuple
          (data without the geometry column, one 'where'/'geometry'
          row per location).
      """
      data = mypyvoageopd.drop(columns='geometry').reset_index(drop=True)
      geo = mypyvoageopd[['where','geometry']].drop_duplicates(subset=['where']).reset_index(drop=True)
      return data,geo

   def setvisu(self,db_name,wheregeometrydescription):
       """Build the AllVisu that draws the charts of this database.

       Parameters
       ----------
       db_name : str
           The database the charts describe.
       wheregeometrydescription : gpd.GeoDataFrame
           One 'where'/'geometry' row per location.
       """
       import pyvoa.visualizer as output
       self.codisp = output.AllVisu(db_name, wheregeometrydescription)

   def getvisu(self):
       """Return the instance of Display initialized by factory."""
       return self.codisp

   def setgeo(self,geo):
       """Set the geography object used to resolve locations."""
       self.geo = geo

   def getgeo(self):
       """Return the geography object used to resolve locations."""
       return self.geo

   def get_parserdb(self):
       """Return the DataParser holding the parsed database.

       A builder made with ``parse=False`` parses the database here, the first
       time something needs the parser: the full table, the variable
       definitions and urls, or the description of the database.
       """
       if self.currentdata is None and self.db != 'in-house data':
           self.currentdata = parser.DataParser(self.db)
       return self.currentdata


   def get_available_GPDBuilder(self):
        """Return all the available Covid19 GPDBuilder."""
        return self.GPDBuilder_name

   def subregions_deployed(self,listloc,typeloc='subregion'):
        """Expand a list of locations into the individual places it covers.

        A region name is replaced by the subregions it contains, so that a
        selection such as 'Occitanie' becomes the departements below it. A
        code becomes the name of its unit, regardless of case: at subregion
        granularity a subregion's ('11' is the Aude, not Île-de-France), at
        region granularity a region's. Names
        already at the requested level are kept as they are.

        Parameters
        ----------
        listloc : list
            the locations to expand.
        typeloc : str
            the level to expand to, 'subregion' (default) or
            'region'.

        Returns
        -------
        list
            the flattened list of locations.

        Raises
        ------
        PyvoaError
            if an entry is neither a region nor a subregion of this
            database, or if a subregion is asked for at region granularity.
        """
        exploded = []
        for i in listloc:
            if typeloc == 'subregion':
                # a code is read as a subregion's: '11' is the Aude, not
                # Île-de-France, whose region code it is too; the name the
                # geography gives replaces the code, since the selection below
                # compares names
                sub = self.geo.is_subregion(i)
                if sub and tostdstring(sub) != tostdstring(i):
                    tmp = sub
                elif self.geo.is_region(i):
                    i = [self.geo.is_region(i)]
                    tmp = self.geo.get_subregions_from_list_of_region_names(i,output='name')
                elif sub:
                    # tmp = i
                    tmp = sub
                else:
                    raise PyvoaError(i + ': not subregion nor region ... what is it ?')
            elif typeloc == 'region':
                tmp = self.geo.get_region_list()
                codes = tmp.code_region.astype(str).str.upper()

                # if i.isdigit():
                if (codes == i.upper()).any():
                    # a region's code, regardless of case ('PT.LI', 'pt.li')
                    tmp = list(tmp.loc[codes == i.upper()]['name_region'])
                elif self.geo.is_region(i):
                    # the geography's own name: get_regions_from_macroregion
                    # compares it as written, and 'lisboa' brought back
                    # "Portugal continental" with Lisboa
                    # tmp = self.geo.get_regions_from_macroregion(name=i,output='name')
                    tmp = self.geo.get_regions_from_macroregion(name=self.geo.is_region(i),output='name')
                    if self.currentmetadata['geoinfo']['iso3'] in ['USA', 'FRA', 'ESP', 'PRT']:
                        tmp = tmp[:-1]
                else:
                    if self.geo.is_subregion(i):
                        raise PyvoaError(i+ ' is a subregion ... not compatible with a region DB granularity?')
                    else:
                        raise PyvoaError(i + ': not subregion nor region ... what is it ?')
            else:
                raise PyvoaError('Not subregion nor region requested, don\'t know what to do ?')
            if exploded:
                exploded.append(tmp)
            else:
                exploded=[tmp]
        return flat_list(exploded)

   def listwhich(self,dbname=None):
       """List the variables a database offers.

       Parameters
       ----------
       dbname : str, optional
           The database to ask about. Defaults to the one selected with
           :meth:`setwhom`.

       Returns
       -------
       list of str
           The values 'which' accepts, sorted alphabetically. Beware that the
           default of 'which' is not necessarily this first entry: the death
           count comes first when the database has one, see
           ``tools.prioritize_keyword``.

       Raises
       ------
       PyvoaError
           If no database was named and none has been selected.
       """
       if dbname:
           dic = parser.MetaInfo().getcurrentmetadata(dbname)

       elif self.db:
           dic = parser.MetaInfo().getcurrentmetadata(self.db)
       else:
           raise PyvoaError('listwhich for which database ? I am lost ... are you ?')
       return sorted(parser.MetaInfo().getcurrentmetadatawhich(dic))


   def listwhere(self, cluster_and_not = False):
        """List the locations the current database can be asked for.

        What a location is depends on the granularity of the database: the
        countries of a world-wide or European one, the regions or the subregions
        of a national one. Clusters -- the names standing for a group of
        locations, such as a continent, 'European Union' or 'World' -- are
        listed alongside them.

        Parameters
        ----------
        cluster_and_not : bool
            If True, return the individual locations *and* the clusters --
            for a world-wide database, the countries under both their ISO3
            code and their name. If False, the default here (``front.listwhere``
            defaults to True), return the clusters only.

        Returns
        -------
        list of str or str
            The locations, sorted. A database covering a single country is the
            exception: it returns that country's ISO3 code alone, whatever this
            flag says, since there is nothing to choose from.

        Raises
        ------
        PyvoaError
            If no database has been selected, if the selection is a table of your
            own ('in-house data', whose locations are yours to know), or if the
            granularity of the database is not one pyvoa knows.
        """
        if self.db is None or self.db=='in-house data':
            raise PyvoaError("listwhere not available use your own where ... ")
        granularity = parser.MetaInfo().getcurrentmetadata(self.db)['geoinfo']['granularity']
        code = parser.MetaInfo().getcurrentmetadata(self.db)['geoinfo']['iso3']
        coge.GeoManager('name')

        #self.gpdbuilder.geo.GeoManager('iso3')
        def clust():
            """List the clusters of locations this database offers.

            For a single country, the country itself; for a world-wide or European
            database, its regions, plus 'European Union' for the European one.
            """
            if granularity == 'country' and code not in ['WLD','EUR']:
                return  self.gettypeofgeometry().to_standard(code)
            else:
                r = self.gettypeofgeometry().get_region_list()
                if not isinstance(r, list):
                    r=sorted(r['name_region'].to_list())
                r.append(code)
                if code  == 'EUR':
                    r.append('European Union')
                if code  == 'WLD':
                    r.remove('WLD')
                    r.append('World')
                return r

        if granularity == 'country' and code not in ['WLD','EUR']:
            return code

        r=[]
        if cluster_and_not:
            if self.db_world:
                if granularity == 'country' and code not in ['WLD','EUR'] :
                    r =  self.gettypeofgeometry().to_standard(code)
                else:
                    if code == 'WLD':
                        r = self.gettypeofgeometry().get_GeoRegion().get_countries_from_region('World')
                    elif code == 'EUR':
                        r = self.gettypeofgeometry().get_GeoRegion().get_countries_from_region('Europe')
                    else:
                        r = []
                    r += [self.gettypeofgeometry().to_standard(c)[0] for c in r]
                r+=clust()
            else:
                r = clust()
                if granularity == 'subregion':
                    pan = self.gettypeofgeometry().get_subregion_list()
                    r += [x for x in pan.name_subregion.unique() if x not in r]
                elif granularity == 'region':
                    pan = self.gettypeofgeometry().get_region_list()
                    r += [x for x in pan.name_region.unique() if x not in r]
                elif granularity == 'country':
                    r.append(code)
                else:
                    raise PyvoaError('What is the granularity of your DB ?')
                r.remove(code)       
            return sorted(r)
        else:
            return sorted(clust())

   def whereclustered(self,**kwargs):
        """Handle the name and the geometry of a cluster of locations.

        Returns a pandas in which the locations of a cluster have been collapsed:
        their names summed, their values summed or averaged depending on the
        variable, and their geometries merged. Names are compared upper-cased, so
        the comparison is case insensitive.
        """
        input = kwargs.get('input')
        #if 'geometry' not in list(input.columns):
        #    return input

        which = kwargs['which']
        where = kwargs['where']
        option=kwargs.get('option')
        dpop = InputOption().dictpop

        has_normalize = any(o.startswith("normalize:") for o in option)
        has_sumall = "sumall" in option

        if has_sumall and kwargs['typeofmap']=='dense':
            raise PyvoaError("dense + sumall not compatible ...")

        which = kwargs.get('which')
        newpd = pd.DataFrame()
        if not isinstance(where[0],list):
            where = [where]

        if has_sumall:
            for w in where:
                temp = pd.DataFrame()
                if not isinstance(w,list):
                    w=[w]

                if self.db_world:
                    self.geo.set_standard('name')
                    w_s = self.geo.to_standard(w,output='list',interpret_region=True)
                else:
                    w_s = self.subregions_deployed(w,self.granularity)

                temp = input.loc[input['where'].str.upper().isin([x.upper() for x in w_s])].reset_index(drop=True)
                if has_normalize:
                    for idx,i in enumerate(dpop.keys()):
                        if isinstance(which,list):
                            which=which[0]
                        if idx==0:
                            temptemp = self.normbypop(temp,which,i)
                        else:
                            temptemp = pd.merge(temptemp,self.normbypop(temp,which,i),how="outer")
                    temp = temptemp

                temp = gpd.GeoDataFrame(temp, geometry=temp.geometry, crs="EPSG:4326").reset_index(drop=True)
                wherejoined  = ',' .join(flat_list(w))
                code = temp.loc[temp.date==temp.date.max()]['code']
                codejoined  = ',' .join(code)
                if has_normalize:
                    if 'population_subregion' in list(temp.columns):
                        temp=temp.rename(columns={"population_subregion": "population"})
                    population = temp.loc[temp.date==temp.date.max()]['population']
                    populationsum = np.nansum(population)

                # Canada, Chile, Greece, Norway seem to have geometry problems
                # They can be drawn individually but not when 'sumall' is present
                # buffer(0) fixe the problem.
                # only the last date's geometries are joined: repaired on every
                # row, a detailed geography (347 Chilean communes over 285
                # dates) took more memory than the machine had
                # temp["geometry"] = temp["geometry"].buffer(0)
                geometryjoined = temp.loc[temp.date == temp.date.max()]["geometry"].buffer(0).unary_union
                if has_normalize:
                    # the rate of a grouping is the count of the members whose
                    # population is known over that population: a member
                    # without one is left out of both, as normbypop() says.
                    # Its count used to go into the sum alone -- Puerto Rico's,
                    # Guam's... raised jhu-usa's rate by 0.56% (reviewer 4)
                    temp = temp.loc[temp['population'].notna()]
                # a location with no value on a date counts with its last one
                # (Olivier Dadoun, d7197e3: the histograms of sumall), a
                # running total with its value interpolated over a gap
                # temp[which] = temp.groupby('where')[which].ffill()
                for c in ([which] if isinstance(which, str) else which):
                    temp[c] = temp.groupby('where')[c].transform(
                        lambda s, c=c: fill_gaps(s, is_cumulative(c)))
                temp = temp.groupby(['date'])[which].sum(min_count=1).reset_index()
                temp['where'] = len(temp)*[wherejoined]
                temp['code'] = len(temp)*[codejoined]
                temp['geometry'] = len(temp)*[geometryjoined]
                if has_normalize:
                    temp['population'] = len(temp)*[populationsum]
                if newpd.empty:
                    newpd = temp
                else:
                    newpd = pd.concat([newpd,temp])
        else:
            where = flat_list(where)
            if self.db_world:
                where = self.geo.to_standard(where,output='list',interpret_region=True)
            else:
                where = self.subregions_deployed(where,self.granularity)
            newpd = input.loc[input['where'].str.upper().isin([x.upper() for x in where])]
            newpd = gpd.GeoDataFrame(newpd, geometry=newpd.geometry, crs='EPSG:4326').reset_index(drop=True)

        where_geometry_none = newpd[newpd['geometry'].isna()]['where'].unique()
        if where_geometry_none.size>0:
            PyvoaWarning('Those localisation have None geometry, remove them ...:'+str(where_geometry_none))
        newpd = newpd.dropna(subset=['geometry'])
        return newpd

   def get_stats(self,**kwargs):
       """Return the keyword arguments filled in from the input arguments.

       Tests every argument and its values, and applies the options asked for, in
       particular 'nonneg', which redistributes values so as to remove the
       negative ones.

       The days a source left empty are filled first, location by location,
       by :func:`fill_gaps`. The options and the 'daily' and 'weekly'
       differences are then computed over the whole series, and the 'when'
       range, or single date, is only cut at the very end, from the database
       and from a frame passed as 'input' alike: the first days of the range
       keep the days before them to be differenced and smoothed against. The
       first day of a series has no 'daily' value, its first seven no 'weekly'
       one, its first six no 'smooth7' one. 'when' is settled on the dates on
       which one of the locations asked for at least has a value of what is
       handed out (:func:`settle_when`): a date outside them is moved to the
       nearest one, a range cut to them, a range with none refused.
       'normalize:...' writes its rate to a column of its own,
       '<which> normalize:...'.
       """
       defaultargs = InputOption().d_batchinput_args
       # normbypop() names the locations without a population once per call
       self._nopop_warned = None
       option = kwargs.get('option',defaultargs['option'][0])
       kwargs_values_testing(option,defaultargs['option'],'option error ... ')
       output = kwargs['output']
       kwargs_values_testing(output,defaultargs['output'],'output error ...')

       which = kwargs.get('which')
       if not isinstance(which,list):
           which=[which]
       input = kwargs.get('input')
       # what  = kwargs.get('what')
       when  = kwargs.get('when')
       where = kwargs.get('where')
       # a variable the table does not hold is named here, with the closest
       # one there is; it used to surface as a bare KeyError from pandas, as
       # owid's 'gdp_per_capita', which pyvoa calls 'total_gdp_per_capita'
       if kwargs['kwargsuser']['input'].empty:
           available = list(self.listwhich(self.db))
       else:
           available = [c for c in input.columns if c not in ('date', 'where', 'code', 'geometry')]
       unknown = [w for w in flat_list(which) if w not in available]
       if unknown:
           close = {w: difflib.get_close_matches(str(w), available, n=1) for w in unknown}
           hints = [f"'{w}' (did you mean '{c[0]}'?)" if c else f"'{w}'"
                    for w, c in close.items()]
           if kwargs['kwargsuser']['input'].empty:
               where_to_look = ' in ' + str(self.db) + ': listwhich() gives the ones available.'
           else:
               where_to_look = ': your table has ' + ', '.join(map(str, available)) + '.'
           raise PyvoaError('Unknown variable ' + ', '.join(hints) + where_to_look)
       if kwargs['kwargsuser']['input'].empty:
           remove_all_execept_which = [x for x in self.listwhich(self.db) if x not in which]
           input = input.drop(columns=remove_all_execept_which)

       if input.empty:
            available_keywords = self.get_available_keywords()
            kwargs_values_testing(which,available_keywords,'which error ...')
            input = self.get_parserdb().get_maingeopandas()

            #anticolumns = [x for x in available_keywords if x not in which]
            #input = input[which].loc[:,input.columns.isin(anticolumns)]
       date_max_by_where = input.groupby('where')['date'].max()
       if date_max_by_where.nunique() > 1:
            PyvoaWarning(
                "Some 'where' values have different end dates; "
                "the data will be reindexed."
            )

            all_dates = np.sort(input['date'].unique())
            # a value is carried forward, never back: before a location's
            # first date it has no value. Its code, geometry and the like are
            # carried both ways, a row without them being no row at all.
            values = set(flat_list(which))
            if kwargs['kwargsuser']['input'].empty:
                values |= set(self.get_available_keywords())

            def carried(g):
                g = g.droplevel(0).reindex(all_dates)
                for c in g.columns:
                    g[c] = fill_gaps(g[c], c in values and is_cumulative(c))
                labels = [c for c in g.columns if c not in values]
                g[labels] = g[labels].bfill()
                return g

            input = (
                input.set_index(['where', 'date'])
                  .groupby(level=0)
                  .apply(carried)
                  .reset_index()
                  .rename(columns={'index': 'date'})
            )

       if not pd.api.types.is_datetime64_any_dtype(input['date']):
          input['date'] = pd.to_datetime(input['date'], errors='coerce')

       # 'when' is read here and settled at the very end (settle_when), on
       # the dates the quantity asked for has a value: the first date of the
       # data has no 'daily' value, and a single date before it used to be
       # moved at one end only, which left an empty range
       # when_beg_data, when_end_data = input.date.min().date(), input.date.max().date()
       when_asked = read_when(when)

       bypopvalue = None
       #datesunique = list(input.date.unique())
       # The 'when' range, like a single date, is cut at the very end, once
       # 'daily', 'weekly' and 'smooth7' have been computed. Cut here, its
       # first day had no day before it to be differenced against, and its
       # first week was smoothed over the days of the range alone: a steady
       # ten cases a day came out as zero over the first seven days.
       # if when_beg != when_end:
       #     kwargs['input'] = input.loc[(input.date>=when_beg)&(input.date<=when_end)]
       # else:
       kwargs['input'] = input

       # 'input' must be the whole table: the rest reads it, not kwargs
       if kwargs['kwargsuser']['input'].empty:
          input = self.whereclustered(**kwargs)
       else:
          input = kwargs['input'].copy()
          # a table of one's own has no geography to resolve 'where' against:
          # its locations are kept by name, compared upper-cased as
          # whereclustered() does. 'where' was ignored, every location kept.
          asked = [str(w).upper() for w in flat_list(kwargs['where'])]
          known = input['where'].astype(str).str.upper()
          missing = [w for w in flat_list(kwargs['where']) if str(w).upper() not in set(known)]
          if missing:
              raise PyvoaError('Not in your table: '+', '.join(str(w) for w in missing)
                               +'. Its locations are '+', '.join(sorted(input['where'].astype(str).unique()))+'.')
          input = input.loc[known.isin(asked)]

       prefix = ['date', 'where']
       suffix = ['code','geometry']
       # the first date with data for the locations asked for: a quantity
       # that starts later, as 'daily' does, says why (settle_when)
       data_first = input.loc[input[which].notna().any(axis=1), 'date'].min()
       for w in which:
           option = kwargs.get('option',defaultargs['option'][0])
           # a day without a value is filled from the days around it, a
           # running total interpolated, anything else carried forward; the
           # days before a location's first value stay missing (fill_gaps)
           input[w] = input.groupby('where', observed=True)[w].transform(
               fill_gaps, cumulative=is_cumulative(w))

           #kwargs['input'] = input
           #if kwargs['kwargsuser']['input'].empty:
           #       input = self.whereclustered(**kwargs)

           has_normalize = any(o.startswith("normalize:") for o in option)
           has_sumall = "sumall" in option

           if has_sumall and has_normalize:
                normalize = [x for x in option if x.startswith('normalize:')]
                option = [x for x in option if not x.startswith('normalize:')]
                normalize = re.sub(r'normalize:', '', normalize[0])
                option.append('sumallandnormalize:'+normalize)

           concatpd = pd.DataFrame()
           basecolumns=list(input.columns)

           for o in option:
               temppd = input
               if o == 'nonneg':
                   if w.startswith(('cur_idx_', 'cur_tx_')):
                        print('The default option nonneg cannot be used with instantaneous data, such as : ' + w)
                   temppd = getnonnegfunc(temppd, w)
               elif o == 'smooth7':
                    temppd[w] = temppd[w].astype(float)
                    # the first six days of a series have no full week behind
                    # them and no mean. They took the first full week's, which
                    # 'daily' then turned into six days of zero.
                    temppd.loc[:,w] = temppd.groupby(['where'])[w].rolling(7,min_periods=7).mean().reset_index(level=0,drop=True)
                    temppd = temppd.reset_index(drop=True)
               elif o == 'sumall':
                    if 'geometry' in list(temppd.columns):
                        if w.startswith(('cur_idx_', 'cur_tx_')):
                            temppd = temppd.groupby(prefix+suffix).mean().reset_index()
                    else:
                        temppd = temppd.groupby('date').agg(
                            where=('where', lambda x: ','.join(x)), **{w: (w, 'sum')}).reset_index()
               elif o.startswith('normalize:'):
                     temppd = self.normbypop(temppd , w ,o)
                     kwargs['input'] = temppd
                     temppd = self.whereclustered(**kwargs)
                     bypopvalue=o
               elif o.startswith('sumallandnormalize:'):
                    bypop = re.sub(r'sumalland', '', o)
                    dpop = InputOption().dictpop
                    temppd.loc[:,w+' '+bypop]=temppd[w]/temppd['population']*dpop[re.sub(r'normalize:', '', bypop)]
               if concatpd.empty:
                    concatpd = temppd
               elif temppd is not concatpd:
                    # an option that worked on input in place has nothing to
                    # merge: merged with itself, every column it had added came
                    # out twice, _x and _y, and get() then handed out the raw
                    # sum under the name of sumall + normalize
                    concatpd = pd.merge(concatpd, temppd,  how="right", on=basecolumns)

           if not concatpd.empty:
               input = concatpd

           windows = InputOption().windows
           for k,v in windows.items():
               # the first day of a series has nothing to be differenced
               # against, its first seven days for 'weekly': no value. They
               # took the next difference of the same location, a value the
               # source never gave.
               input.loc[:,w+k]  = input.groupby('where')[w].diff(v)
               if bypopvalue is not None:
                  input = self.normbypop(input, w+k ,bypopvalue)

       # 'when' is settled on the dates at least one location has a value of
       # what is handed out, the column front picks: '<which> <what>', or
       # its normalised twin when there is one
       what = kwargs.get('what', 'current')
       if isinstance(what, list):
           what = what[0]
       options = [o for o in flat_list(kwargs.get('option', [''])) if o]
       normalize = next((o for o in options if o.startswith('normalize:')), None)
       served, names = [], []
       for w in which:
           column = w if what == 'current' else w + ' ' + what
           names.append(' '.join([column] + options))
           if normalize and column + ' ' + normalize in input.columns:
               column += ' ' + normalize
           served.append(column)
       valued = input.loc[input[served].notna().any(axis=1), 'date']
       when_beg, when_end = settle_when(valued, when_asked, ', '.join(names),
                                        starts_later(valued, data_first, what, options))
       kwargs['when'] = [when_beg.strftime("%d/%m/%Y")+':'+when_end.strftime("%d/%m/%Y")]
       input = input[(input.date >= when_beg) & (input.date <= when_end)]

       if 'geometry' in input.columns:
         input = gpd.GeoDataFrame(input, geometry=input.geometry, crs='EPSG:4326').reset_index(drop=True)
       if not isinstance(kwargs['which'],list):
           kwargs['which'] = [kwargs['which']]

       if input.empty:
           raise PyvoaError('Data seems to be empty for :'+str(where))

       # uniqwhere=list(input['where'].unique())
       others = sorted([c for c in input.columns if c not in prefix + suffix])
       new_order = prefix + others + suffix
       if 'geometry' not in input.columns:
           new_order.remove('geometry')
       if 'code' not in input.columns:
          new_order.remove('code')
       kwargs['input'] = input[new_order].reset_index(drop=True)
       return kwargs

   def normbypop(self, pandy , val2norm ,bypop):
    """Return a pandas with a normalisation column added by population.

    Can normalise by '100', '1k', '10k', '100k' or '1M', naming the new
    variable accordingly.
    """
    dpop = InputOption().dictpop
    if pandy.empty:
        raise PyvoaError('normbypop problem, your pandas seems to be empty ....')
    value = re.sub(r'normalize:', '', bypop)
    # clust = list(pandy['where'].unique())  # unused since its only reader was dead code

    pop_field='population'

    uniquepandy = pandy.groupby('where').first().reset_index()
    if self.db_world:
        try:
            uniquepandy = self._gi.add_field(input = uniquepandy,field = 'population',overload=True)
        except Exception as e:
            raise PyvoaError('No population is known for the countries of '+self.db
                             +': normalize is not available for it.') from e
        # a country the database merged other locations into counts their
        # inhabitants too: France its overseas territories, the United Kingdom
        # Jersey and Guernsey ('merge' key of the JSON description)
        merge = getattr(self, 'currentmetadata', {}).get('merge', {})
        if merge and 'code' in uniquepandy.columns:
            for target, sources in merge.items():
                parts = self._gi.add_field(input=pd.DataFrame({'where': sources}),
                                           field='population', geofield='where')['population']
                into = uniquepandy['code'].astype(str).str.upper() == target
                uniquepandy.loc[into, 'population'] = uniquepandy.loc[into, 'population'] + parts.sum()
    else:
        if not isinstance(self._gi,coge.GeoCountry) or self._gi.get_country() != self.geo.get_country():
            self._gi = None

        if self._gi is None :
            self._gi = self.geo
        pop_field='population_subregion'
            # regsubreg={i:self.geo.get_subregions_from_region(name=i) for i in clust}
        if self.granularity in ('region', 'subregion'):
            if pop_field not in self._gi.get_list_properties():
                # in the words of the database: its regions or its subregions,
                # and the name of the country rather than its ISO code
                iso3 = self._gi.get_country()
                country = getattr(pycountry.countries.get(alpha_3=iso3), 'name', iso3)
                raise PyvoaError('No population is known for the '+self.granularity+'s of '
                                 +country+' in pyvoa: normalize is not available for '+self.db+'.')
            # the parser upper-cases the codes, while a geography may keep them
            # mixed-case (the INRB health zones of ebolardc: ADqfcJ05GHD), so
            # that a plain join on 'code' found one zone out of 519. Both
            # sides are compared title-cased.
            # uniquepandy = self._gi.add_field(input=uniquepandy, field=pop_field, input_key='code',overload=True)
            geo = self._gi.get_data()[['code_subregion', pop_field]]
            geo = geo.assign(joinkey=geo['code_subregion'].astype(str).str.title())
            uniquepandy = uniquepandy.drop(columns=[pop_field], errors='ignore')
            uniquepandy = uniquepandy.assign(joinkey=uniquepandy['code'].astype(str).str.title()) \
                .merge(geo[['joinkey', pop_field]], how='left', on='joinkey').drop(columns='joinkey')
        else:
            raise PyvoaError('This is not region nor subregion what is it ?!')
    uniquepandy = uniquepandy[['where',pop_field]]
    # the locations asked for that come out without a population: their
    # normalised value is empty, which is said once rather than left silent
    nopop = sorted(uniquepandy.loc[uniquepandy[pop_field].isna(), 'where'].astype(str).unique())
    if nopop and nopop != getattr(self, '_nopop_warned', None):
        PyvoaWarning('No population is known for '+', '.join(nopop)
                     +': their normalised values are left empty, and a sum'
                     +' normalised by population (sumall) leaves them out.')
    self._nopop_warned = nopop
    if pop_field not in pandy.columns:
        pandy = pd.merge(pandy,uniquepandy,on='where',how='outer')
    if not isinstance(val2norm, list):
        val2norm=[val2norm]

    for i in val2norm:
        i+' '+bypop
        pandy.loc[:,i+' '+bypop]=pandy[i]/pandy[pop_field]*dpop[value]
    return pandy

   def saveoutput(self,**kwargs):
       """Save a pyvoa pandas as an output file.

       Parameters
       ----------
       pandas : pd.DataFrame
           The pyvoa pandas to save. Mandatory.
       saveformat : str
           'excel' or 'csv'. Default is 'excel'.
       savename : str
           The file name, without its extension. Default is 'pyvoa_out', hence
           pyvoa_out.xlsx or pyvoa_out.csv.

       Notes
       -----
       The 'date' column is rewritten as dd/mm/yyyy strings in place, on the
       frame given rather than on a copy of it.
       """
       possibleformat=['excel','csv']
       saveformat = 'excel'
       savename = 'pyvoa_out'
       pandyori = ''
       if 'saveformat' in kwargs:
            saveformat = kwargs['saveformat']
       if saveformat not in possibleformat:
           raise PyvoaError('Output option '+saveformat+' is not recognized.')
       if 'savename' in kwargs and kwargs['savename'] != '':
          savename = kwargs['savename']

       if 'pandas' not in kwargs:
          raise PyvoaError('Absolute needed variable : the pandas desired ')
       else:
          pandyori = kwargs['pandas']
       pandy = pandyori
       pandy['date']=pandy['date'].apply(lambda x: x.strftime('%d/%m/%Y'))
       if saveformat == 'excel':
           pandy.to_excel(savename+'.xlsx',index=False, na_rep='NAN')
       elif saveformat == 'csv':
           pandy.to_csv(savename+'.csv', encoding='utf-8', index=False, float_format='%.4f',na_rep='NAN')

   ## https://www.kaggle.com/freealf/estimation-of-rt-from-cases
   def smooth_cases(self,cases):
        """Smooth a daily series with a centred gaussian window.

        Uses a seven-day gaussian window and drops everything up to the last
        zero, so that the series starts where the epidemic is actually under
        way. Used by the Rt estimation below.

        Parameters
        ----------
        cases : pd.Series
            the daily counts.

        Returns
        -------
        pd.Series
            the smoothed counts.
        """
        new_cases = cases

        smoothed = new_cases.rolling(7,
            win_type='gaussian',
            min_periods=1,
            center=True).mean(std=2).round()
            #center=False).mean(std=2).round()

        zeros = smoothed.index[smoothed.eq(0)]
        if len(zeros) == 0:
            idx_start = 0
        else:
            last_zero = zeros.max()
            idx_start = smoothed.index.get_loc(last_zero) + 1
        smoothed = smoothed.iloc[idx_start:]
        new_cases.loc[smoothed.index]

        return smoothed

   # get_posteriors() is called from nowhere: a Bayesian estimate of the
   # reproduction number never wired to any option. Commented out, with the
   # import of scipy it held, which pyvoa does not declare (December 2026).
   # def get_posteriors(self,sr, window=7, min_periods=1):
   #      """Estimate the posterior distribution of the reproduction number Rt.
   #
   #      Bayesian day-by-day update over a grid of possible Rt values, with a
   #      gamma prior and a Poisson likelihood whose rate follows from the
   #      previous day's count and a serial interval of seven days. Adapted from
   #      the kaggle notebook credited above the method.
   #
   #      Parameters
   #      ----------
   #      sr : pd.Series
   #          the smoothed daily counts.
   #      window : int
   #          the smoothing window, kept for signature
   #          compatibility.
   #      min_periods : int
   #          likewise.
   #
   #      Returns
   #      -------
   #      tuple
   #          (posteriors over the Rt grid for each day, the log
   #          likelihood of the series).
   #      """
   #      from scipy import stats as sps
   #      # We create an array for every possible value of Rt
   #      R_T_MAX = 12
   #      r_t_range = np.linspace(0, R_T_MAX, R_T_MAX*100+1)
   #
   #      # Gamma is 1/serial interval
   #      # https://wwwnc.cdc.gov/eid/article/26/6/20-0357_article
   #      GAMMA = 1/7
   #
   #      lam = sr[:-1].values * np.exp(GAMMA * (r_t_range[:, None] - 1))
   #
   #      # Note: if you want to have a Uniform prior you can use the following line instead.
   #      # I chose the gamma distribution because of our prior knowledge of the likely value
   #      # of R_t.
   #
   #      # prior0 = np.full(len(r_t_range), np.log(1/len(r_t_range)))
   #      prior0 = np.log(sps.gamma(a=3).pdf(r_t_range) + 1e-14)
   #
   #      likelihoods = pd.DataFrame(
   #          # Short-hand way of concatenating the prior and likelihoods
   #          data = np.c_[prior0, sps.poisson.logpmf(sr[1:].values, lam)],
   #          index = r_t_range,
   #          columns = sr.index)
   #
   #      # Perform a rolling sum of log likelihoods. This is the equivalent
   #      # of multiplying the original distributions. Exponentiate to move
   #      # out of log.
   #      posteriors = likelihoods.rolling(window,
   #                                   axis=1,
   #                                   min_periods=min_periods).sum()
   #      posteriors = np.exp(posteriors)
   #
   #      # Normalize to 1.0
   #      posteriors = posteriors.div(posteriors.sum(axis=0), axis=1)
   #
   #      return posteriors
