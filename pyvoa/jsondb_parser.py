"""Parsing of the JSON database descriptions.

``MetaInfo`` reads the description files shipped under ``pyvoa/data/``, one per
database, and answers what is available and what each one declares.
``DataParser`` downloads the datasets a description names, normalises their
columns to pyvoa's own, resolves their locations against the matching geography
and concatenates the result into a single long DataFrame.

Adding a database means adding a JSON file here, not writing python.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import importlib.resources as pkg_resources
import itertools
import json
import os.path
from os import listdir
from os.path import isfile, join

import numpy as np
import pandas as pd

import pyvoa
import pyvoa.geo as coge
from pyvoa.tools import (
  PyvoaError,
  PyvoaInfo,
  PyvoaWarning,
  fill_missing_dates,
  get_live_mode,
  get_local_from_url,
  prioritize_keyword,
  shown_name,
  week_to_date,
)


def sum_rows(frame, keys, intensive=(), weight=None, merged=None):
    """Sum the rows that share their keys, averaging the intensive columns.

    Rows sharing a date and a place are what a merge of locations leaves, as
    well as a source listing one place several times. Counts add up; a rate
    per inhabitant does not, and is averaged weighted by population instead,
    over the rows that have both a value and a weight.

    Parameters
    ----------
    frame : pd.DataFrame
        the rows, numeric but for the keys.
    keys : list of str
        the columns the rows are grouped on, 'date' and 'where'.
    intensive : list of str, optional
        the columns averaged rather than summed where rows were merged.
    weight : pd.Series, optional
        the population of the place each row came from, aligned on frame.
    merged : pd.Series of bool, optional
        the rows a merge folded into another place, aligned on frame. Only
        the groups holding one are averaged: a source listing a place twice
        (owid's East Timor) is summed as it was.

    Returns
    -------
    pd.DataFrame
        one row per group, keys as columns.
    """
    grouped = frame.groupby(keys)
    out = grouped.sum(min_count=1)
    cols = [c for c in intensive if c in frame.columns]
    if cols and weight is not None and merged is not None:
        valid = frame[cols].notna() & weight.notna().to_numpy()[:, None]
        num = frame[cols].mul(weight, axis=0).where(valid)
        den = valid.astype(float).mul(weight, axis=0).where(valid)
        by = [frame[k] for k in keys]
        ratio = num.groupby(by).sum(min_count=1) / den.groupby(by).sum(min_count=1)
        averaged = merged.groupby(by).any()
        if averaged.any():
            out.loc[averaged, cols] = ratio.loc[averaged, cols]
    return out.reset_index()


def carry_merged_totals(frame, part, targets, running):
    """Carry the running totals of each merged part over its country's dates.

    France and its overseas territories do not report on the same days: summed
    as they are, France's total on a day only Guadeloupe reported would be
    Guadeloupe's. A running total holds until its next report, so each part's
    last value is carried forward over the dates the merged country has, before
    the parts are summed. Values of the day (``cur_...``) are not carried.

    Parameters
    ----------
    frame : pd.DataFrame
        the rows, 'where' already set to the country merged into.
    part : pd.Series
        the location each row came from, aligned on frame.
    targets : set of str
        the countries other locations are merged into.
    running : list of str
        the running totals, carried forward.

    Returns
    -------
    tuple
        the frame and its part, aligned, with the rows the carrying added.
    """
    into = frame['where'].isin(targets)
    if not running or not into.any():
        return frame, part
    rest = frame[~into]
    sub = frame[into].assign(part=part[into])
    values = [c for c in sub.columns if c not in ('date', 'where', 'part')]
    sub = sub.groupby(['where', 'date', 'part'])[values].sum(min_count=1).reset_index()
    pieces = []
    for target, group in sub.groupby('where'):
        full = pd.MultiIndex.from_product([sorted(group['date'].dropna().unique()),
                                           group['part'].unique()], names=['date', 'part'])
        group = group.set_index(['date', 'part']).reindex(full)
        group['where'] = target
        group[running] = group[running].groupby(level='part').ffill()
        pieces.append(group.reset_index())
    sub = pd.concat(pieces, ignore_index=True)
    out = pd.concat([rest, sub.drop(columns='part')], ignore_index=True)
    outpart = pd.concat([part[~into], sub['part']], ignore_index=True)
    return out, outpart


class MetaInfo:
  """The catalogue of the databases pyvoa ships.

  Reads the JSON description files under pyvoa/data/, one per database,
  and answers what is available and what a given database declares: its
  geography, its datasets and their urls, and the columns each of them
  carries. Adding a database means adding a file here, not writing code.
  """

  def __init__(self):
        """Describe the epidemiological variables of a database.

        For the database called namedb, returns a dictionary keyed on the
        epidemiological variable, whose values are the new variable name for
        pyvoa's purposes (an empty string by default), a description of the
        variable (an empty string by default, though describing it is strongly
        recommended), the url of the csv the variable is read from, and the url of
        the master page where a general description may be found (an empty string
        by default).
        """
        self.dropdb = []
        self.pdjson = MetaInfo.getallmetadata()

  @staticmethod
  def parsejson(file):
    """Parse the description of the selected database, in json format.

    The json description reads like this::

        "header": "Some Header",
        "geoinfo": {
                    "granularity": "country / region / subregion ",
                    "iso3": "World / Europe /country name / ..."
                    },
        "columns / rows ": [
                {
                        "name":"XXX",
                        "alias":"XXX",
                        "description":"Some description of the variable",
                        "url": "https://XXX",
                        "urlmaster":"https://XXX"
                },
                ...
                ]
        }

    where columns / rows are the ones to keep from the database, 'name' is the
    name of the variable in pyvoa, 'alias' its original name in the database,
    'url' the location of the database and 'urlmaster' an optional master url.
    """
    filename = os.path.basename(file)
    check_file = os.path.isfile(file)

    if check_file:
        sig, msg = 1, ''
        try:
            with open(file, 'r', encoding='utf-8') as fp:
                data = json.load(fp)
                sig, msg = MetaInfo.checkmetadatastructure(data)
                if sig == 0:
                    data = 'Database json description incompatible: '+ msg
        except ValueError as e:
            sig = 0
            data = 'Invalid json file ' + filename + f': {e}'
    else:
        sig = 0
        data = 'This file :' + filename +  ' do not exist'
    return {sig:data}

  @staticmethod
  def getallmetadata():
      """List every valid json file of the json folder.

      Returns
      -------
      dict
          The database name as the key, and the parsed json file as the value,
          or the error if the file does not exist or is not valid. Only valid
          json files are returned.
      """
      #pkg_resources.files(pyvoa).joinpath("data", filename)
      #currentpath=os.getcwd()
      #if os.path.isdir(currentpath+'/json'):
      #  jsp = currentpath+'/json/'
      #elif os.path.isdir(currentpath+'/../json'):
      #      jsp = currentpath+'/../json/'
      #else:
      #      raise PyvoaError('Where the json database description folder is supposed to be ?')
      pathmetadb = str(pkg_resources.files(pyvoa).joinpath("data"))
      onlyfiles = [f for f in listdir(pathmetadb) if isfile(join(pathmetadb, f)) and f.endswith('.json')]
      col = ['name','validejson','parsingjson']
      df = pd.DataFrame(columns = col)
      valide = ''
      for i in onlyfiles:
         name = i.replace('.json','')
         metadata = MetaInfo.parsejson(pathmetadb+"/"+i)
         try:
             meta = metadata[1]
             valide = 'GOOD'
         except KeyError:
             meta = metadata[0]
             valide = 'BAD'
         tmp=pd.DataFrame([[name,valide,meta]],columns=col)
         df = pd.concat([df,tmp],ignore_index=True)
      return df

  def getcurrentmetadata(self,namedb):
      """Return current meta information from the json file i.e from "namedb".json."""
      if namedb:
          line = self.pdjson.loc[self.pdjson.name == namedb]
          if line.empty:
              raise PyvoaError('Unknown database "' + str(namedb) + '". Available '
                  'databases are : ' + ', '.join(sorted(self.pdjson.name)) + '.')
          if line.validejson.values[0] == 'GOOD':
              try:
                  return line.parsingjson.values[0]
              except Exception as e:
                  raise PyvoaError('Database json description incompatible, please check') from e
          else:
            error =  " Database json parsing error:\n" + line.parsingjson.values[0]
            raise PyvoaError(error)
      else:
          raise PyvoaError("Does a Database has been selected ? 🤔")

  def getcurrentmetadatawhich(self,dico):
      """Retrieve the "which" values from the parsed json.

      They are the ones defined by the 'name' keyword in the json file, plus,
      for a wide file, its 'namedata' -- or the 'renamedata' that replaces it.
      """
      which=[]
      for i in dico['datasets']:
        for j in i['columns']:
            if j['name']:
                which.append(j['name'])
        if 'namedata' in i:
                which.append(i['namedata'])
        if 'renamedata' in i:
                which.remove(i['namedata'])
                which.append(i['renamedata'])
      if 'date' in which:
            which = list(filter(('date').__ne__, which))
      if 'where' in which:
            which = list(filter(('where').__ne__, which))
      return which

  @staticmethod
  def checkmetadatastructure(metastructure):
      """Check that the mandatory json metadata keys are present.

      Some metadata are mandatory in the json file; this checks that all of them
      are there.

      Returns
      -------
      list
          A 2D list: sig (1 ok, 0 not good) and the message.
      """

      def test(dico,lm):
          """Report whether every key of lm is present in dico.

          Returns
          -------
          list
              [1, 'validated'] if all are there, else [0, a message
              naming the first one missing].
          """
          sig = 1
          msg = 'pyvoa.json meta structure is validated'
          for i in lm:
              if i not in dico:
                 sig = 0
                 msg = 'Missing in your json file : '+i
          return [sig,msg]

      # each level stops at its first failure: a later dataset or column that
      # passes no longer hides a key missing from an earlier one
      jsonkeys0 = ['geoinfo','datasets']
      sig, msg = test(metastructure,jsonkeys0)
      if sig == 1:
          geoinfokeys = ['granularity','iso3','locationmode']
          sig, msg = test(metastructure['geoinfo'],geoinfokeys)
          if sig == 1:
              datasetskeys = ['urldata','columns']
              for n, i in enumerate(metastructure['datasets']):
                  sig, msg = test(i,datasetskeys)
                  if sig == 0:
                      return [sig, msg+' (dataset '+str(n)+')']
                  columnskeys = ['name']
                  for j in i['columns']:
                      sig,msg = test(j,columnskeys)
                      if sig == 0:
                          return [sig, msg+' (a column of dataset '+str(n)+')']
      return [sig,msg]


class DataParser:
  """One database, parsed from its JSON description into a DataFrame.

  Downloads the datasets the description declares, normalises their
  columns to pyvoa's names, resolves their locations against the matching
  geography, and concatenates the result into a single long DataFrame
  indexed by date and location. The keyword definitions and source urls
  are kept alongside, so that a variable can be traced back to the file
  and the provider it came from.
  """

  def __init__(self, namedb):
        """Load one database and parse it.

        Reads the JSON description of namedb, picks the geography that matches
        its declared granularity -- a GeoManager for a world-wide database, a
        GeoCountry for a national one -- and parses the data straight away, so
        a DataParser is usable as soon as it is built.

        Parameters
        ----------
        namedb : str
            the database name, as listed by MetaInfo.

        Raises
        ------
        PyvoaError
            if the granularity is not one of country, region or
            subregion, or if parsing fails, which usually means the
            upstream file changed shape.
        """
        self.db = namedb
        self.granu_country = False
        self.metadata = MetaInfo().getcurrentmetadata(namedb)
        granularity = self.metadata['geoinfo']['granularity']
        code = self.metadata['geoinfo']['iso3']
        if granularity == 'country': # world wide dba
            self.granu_country = True
            self.geo = coge.GeoManager('name')
        else: # local db
            self.geo = coge.GeoCountry(code)
        try:
            # specific reading of data according to the db
            self.mainpandas = self.get_parsing()
        except PyvoaError:
            # it names the file and the cause already (a download that failed,
            # a column the source no longer has)
            raise
        except Exception as e:
            raise PyvoaError("An error occured while parsing data of "+self.db+". This may be due to a data format modification. "
                "You may contact contact@pyvoa.org . Thanks.") from e

  def merge_populations(self):
        """Return the population of every location the 'merge' key names.

        Both the countries merged into and the locations merged, by the code
        the source uses: the weights of the intensive columns of a merge.

        Returns
        -------
        dict
            code -> population, NaN where none is known.
        """
        if getattr(self, '_merge_populations', None) is None:
            merge = self.metadata.get('merge', {})
            codes = sorted(set(merge) | {s for sources in merge.values() for s in sources})
            pop = coge.GeoInfo().add_field(input=pd.DataFrame({'where': codes}),
                                           field='population', geofield='where')
            self._merge_populations = dict(zip(pop['where'], pop['population']))
        return self._merge_populations

  def get_parsing(self,):
      """Parse the json file loaded by the init function (self.metadata).

      Returns a pandas with the columns 'date', 'where', 'code', 'geometry',
      'from_db' and one column per variable selected in the json file.
      "where" and "code" go through the geo methods, to assure a good
      standardization. Every location of the geography is present on every
      date, with missing values where the source says nothing; 'from_db', a
      bool column, tells the locations the source reports from those it does
      not. A location the
      geometry file lacks carries an empty geometry rather than none. A name
      is the geography's own, as it writes it -- ISO 3166's for a country,
      the geometry file's for a subdivision -- and title-cased only when the
      geography gives it in capitals; a name typed in ``where`` is matched
      regardless of case.

      Two kinds of rows are left out, and said so. Rows that give no location
      at all -- a case whose province the source does not know -- are left out
      with a warning (verbosity 1, the default) giving their number and the
      share of each variable's values they hold: sciensano's, minciencia's
      and ebolardc's, up to a few per cent, so that a sum over the locations
      falls short of the national figure by as much. An identifier that
      matches no location of the geography -- a national total listed among
      the regions, a cruise ship -- is left out and listed at verbosity 2
      (``PyvoaInfo``); ``tests/test_sources.py`` checks every week that no
      location is lost beyond those its ``LEFT_OUT`` declares.
      """
      if 'header' in list(self.metadata.keys()):
          self.dbdescription = self.metadata['header']
      else:
          self.dbdescription = 'No description for DB = ' + self.db
      pandas_db = pd.DataFrame()
      # rows the sources give without any location, left out below
      nowhere_rows, nowhere_share = 0, {}
      locationmode = self.metadata['geoinfo']['locationmode']
      granularity = self.metadata['geoinfo']['granularity']
      place = self.metadata['geoinfo']['iso3']
      debug = None
      if 'debug' in list(self.metadata.keys()):
          debug = self.metadata['debug']
      replace_field = False
      if 'replace' in list(self.metadata.keys()):
          replace_field = self.metadata['replace']
      # 'merge' folds locations the source lists apart into the country they
      # belong to, {"FRA": ["GLP", ...]}: read as {"GLP": "FRA", ...}
      merge_into = {source: target for target, sources in self.metadata.get('merge', {}).items()
                    for source in sources}

      self.url = []
      self.keyword_definition = {}
      self.keyword_url = {}
      pdata = pd.DataFrame()

      gone = []
      for datasets in self.metadata['datasets']:
          url = datasets['urldata']
          if get_live_mode():
              if datasets.get('archiveonly'):
                  # a live source known to be gone: its archive is read, and
                  # the reason is said once for the database, after the loop
                  gone.append(datasets['archiveonly'])
              elif datasets.get('urlparent'):
                  url = datasets['urlparent']
              else:
                  PyvoaWarning('No live source (urlparent) for one dataset of '
                               +self.db+'. Using the archived data instead.')
          # live or not follows the file actually read, never the mode alone:
          # an upstream file, the urlparent in live mode or a urldata with no
          # Zenodo mirror, is read from its provider and kept up to date; a
          # Zenodo file is frozen
          live = 'zenodo.org' not in url
          pdatatemp = pd.DataFrame(datasets['columns'])

          if 'alias' in list(pdatatemp.columns):
             # pdata.alias.fillna(pdata.name, inplace=True)
              pdatatemp["alias"] = pdatatemp["alias"].fillna(pdatatemp["name"])
          else:
              pdatatemp['alias'] = pdatatemp['name']
          if 'description' in list(pdatatemp.columns):
               pdatatemp['description'] = pdatatemp['description'].fillna(value='No description')
          else:
              pdatatemp['description'] = 'No description'

          if 'cumulative' in list(pdatatemp.columns):
             pdatatemp['cumulative'] = pdatatemp['cumulative'].fillna(value=False)
          else:
            pdatatemp['cumulative'] = False

          if 'fillmissing' in list(pdatatemp.columns):
             pdatatemp['fillmissing'] = pdatatemp['fillmissing'].fillna(value=False)
          else:
            pdatatemp['fillmissing'] = False

          if 'intensive' in list(pdatatemp.columns):
             pdatatemp['intensive'] = pdatatemp['intensive'].fillna(value=False)
          else:
            pdatatemp['intensive'] = False

          usecols = pdatatemp.alias.to_list()
          selections = None
          if 'selections' in list(datasets.keys()):
              selections = datasets['selections']
              usecols += list(selections.keys())
          keeplast = None
          if 'keeplast' in list(datasets.keys()):
              # a source that gives one record several times -- europa's
              # regions, twice over for Austria in 2020-2021; minciencia's
              # communes, all of them twice on 8 January 2021; owid's Faroe
              # Islands and East Timor, in two rows that complete each other
              # -- would have it summed below: per place, date and value of
              # these columns, each column keeps the last value given
              keeplast = list(datasets['keeplast'])
              usecols += [c for c in keeplast if c not in usecols]
          dropcolumns = None
          if 'dropcolumns' in list(datasets.keys()):
              dropcolumns = datasets['dropcolumns']
              usecols = None
          separator = ';'
          if 'separator' in list(datasets.keys()):
              separator = datasets['separator']
          na_values = ''
          if 'na_values' in list(datasets.keys()):
              na_values = datasets['na_values']
          names = None
          if 'names' in list(datasets.keys()):
              # csv shipped without any header line, the json gives the columns
              names = datasets['names']
          splitwhere = None
          if 'splitwhere' in list(datasets.keys()):
              # location given as "sub unit, parent unit", only a part of which
              # is the location the database is indexed by
              splitwhere = datasets['splitwhere']
          drop = {}
          if 'drop' in list(datasets.keys()):
              drop=datasets['drop']
          cast = None
          if 'cast' in list(datasets.keys()):
               cast = datasets['cast']
          decimal='.'
          if 'decimal' in list(datasets.keys()):
             decimal=datasets['decimal']
          dateformat = 'mixed'
          if 'dateformat' in list(datasets.keys()):
              # an ambiguous source such as 9/3/2020 must be told it is
              # day-first, which 'mixed' would read as the 3rd of September
              dateformat = datasets['dateformat']
          rename_columns = None
          if 'alias' in list(pdatatemp.columns) and 'name' in list(pdatatemp.columns):
            rename_columns = pdatatemp.set_index('alias')['name'].to_dict()

          kd = pdatatemp.loc[~pdatatemp.name.isin(['where','date'])].set_index('name')['description'].to_dict()
          for k,v in kd.items():
              self.keyword_definition[k]=v
              self.keyword_url[k]=url
          try:
              thewhere=[k for k, v in rename_columns.items() if v == 'where']
              if thewhere:
                  if len(thewhere)>1:
                      raise PyvoaError('Something seral where in your json !')
                  else:
                      if cast:
                          cast.update({thewhere[0]:'str'})
                      else:
                          cast={thewhere[0]:'str'}
              pandas_temp = pd.read_csv(get_local_from_url(url,10000,live=live), sep = separator, usecols = usecols,
              #pandas_temp = pd.read_csv(url, sep = separator, usecols = usecols,
                            keep_default_na = False, na_values = na_values ,
                            header = 0 if names is None else None, names = names,
                            dtype = cast, decimal = decimal,
                            low_memory = False, nrows = debug, comment='#')
              if pdata.empty:
                 pdata = pdatatemp.copy()
              else:
                 pdata=pd.concat([pdata,pdatatemp])
          except PyvoaError:
              # a download that failed has said so already
              raise
          except Exception as e:
              # raise PyvoaError('Something went wrong during the parsing') from e
              # the file and pandas' own words, e.g. "Usecols do not match
              # columns, columns expected but not found: ['deaths']"
              raise PyvoaError(self.db+': cannot read '+url+' : '+type(e).__name__+': '+str(e)+
                  ' . The source may have changed its format: you may tell contact@pyvoa.org .') from e

          if drop and not debug:
              for key,val in drop.items():
                  if key in pandas_temp.columns:
                      if not isinstance(val,list):
                          val=[val]
                      for i in val:
                            pandas_temp = pandas_temp.dropna(subset=[key])
                            pandas_temp = pandas_temp[~(pandas_temp[key].str.startswith(i))]

          if selections:
              for key,val in selections.items():
                  if key in pandas_temp.columns:
                      pandas_temp = pandas_temp.loc[pandas_temp[key] == val]
                      pandas_temp = pandas_temp.drop(columns=key)
                  else:
                      raise PyvoaError("This is weird " + key + " selection went wrong ! ")
          if keeplast is not None:
              # on the rows as the source gives them, before any rule renames
              # or folds a place into another; a row without a place or a
              # date is no record of one
              keys = [a for a, n in rename_columns.items()
                      if n in ('where', 'date') and a in pandas_temp.columns]
              record = keys + keeplast
              again = pandas_temp.duplicated(subset=record, keep=False) \
                  & pandas_temp[keys].notna().all(axis=1)
              if again.any():
                  # a row that leaves a column empty gives it no value
                  last = pandas_temp.loc[again].groupby(record, sort=False, dropna=False) \
                      .last().reset_index()
                  pandas_temp = pd.concat([pandas_temp.loc[~again], last], ignore_index=True)
              pandas_temp = pandas_temp.drop(
                  columns=[c for c in keeplast if c not in rename_columns])
          if replace_field:
             for k,v in replace_field.items():
                 if v =='np.nan':
                    replace_field[k]=np.nan
             pandas_temp = pandas_temp.replace(replace_field)
          pandas_temp = pandas_temp.rename(columns = rename_columns)
          if splitwhere and 'where' in list(pandas_temp.columns):
              pandas_temp['where'] = pandas_temp['where'].astype(str).\
                  str.split(splitwhere.get('separator',',')).\
                  str[splitwhere.get('keep',-1)].str.strip()

          # the locations merged into another are summed with it below, as
          # rows sharing a date and a place; an 'intensive' column, a rate
          # per inhabitant, is averaged weighted by population instead
          intensive, part = [], None
          if merge_into and 'where' in list(pandas_temp.columns) \
                  and pandas_temp['where'].isin(merge_into.keys()).any():
              intensive = [c for c in pdatatemp.loc[pdatatemp['intensive'], 'name']
                           if c in list(pandas_temp.columns)]
              part = pandas_temp['where'].copy()
              pandas_temp['where'] = pandas_temp['where'].replace(merge_into)

          if dropcolumns:
              pandas_temp = pandas_temp.drop(columns=dropcolumns)
          value_name = None
          if "namedata" in list(datasets.keys()):
              value_name = datasets['namedata']
              if "var_name" in list(datasets.keys()):
                   pandas_temp = pandas_temp.melt(id_vars='date',var_name='where',value_name=value_name)
              else:
                  pandas_temp = pandas_temp.melt(id_vars='where',var_name='date',value_name=value_name)
              if "renamedata" in list(datasets.keys()):
                  pandas_temp = pandas_temp.rename(columns={value_name:datasets['renamedata']})
              # a wide file has no column to describe its values: the
              # dataset gives their definition, 'descriptiondata'
              melted = datasets.get('renamedata', value_name)
              self.keyword_definition[melted] = datasets.get('descriptiondata', 'No description')
              self.keyword_url[melted] = url

          if usecols and ('semaine' in usecols or 'week' in usecols):
                 pandas_temp['date'] = [ week_to_date(i) for i in pandas_temp['date']]
                 #cols=[i for i in pandas_temp.columns if i not in ['date','where']]
                 #pandas_temp[cols] = pandas_temp[cols].apply(lambda x: x/7.)

          pandas_temp['date'] = pd.to_datetime(pandas_temp['date'], errors='coerce',format=dateformat)

          if granularity == 'country' and 'where' not in list(pdata.name):
              pandas_temp['where'] = place
          pandas_temp['where'] = pandas_temp['where'].astype('string')

          whereanddate =  ['date','where']
          notwhereanddate =  [ i  for i in list(pandas_temp.columns) if i not in whereanddate ]
          self.available_keywords = notwhereanddate
          pandas_temp[notwhereanddate] = pandas_temp[notwhereanddate].apply(lambda col: pd.to_numeric(col.astype(str).str.replace(",", ".", regex=False), errors="coerce"))
          pandas_temp = pandas_temp[whereanddate+notwhereanddate]
          # a row without a location belongs to none, and the geography join
          # below drops it with whatever it holds: counted here, to be said
          nowhere = pandas_temp['where'].isna() \
              & pandas_temp[notwhereanddate].notna().any(axis=1)
          if nowhere.any():
              nowhere_rows += int(nowhere.sum())
              for c in notwhereanddate:
                  total = pandas_temp[c].abs().sum()
                  if total:
                      nowhere_share[c] = pandas_temp.loc[nowhere, c].abs().sum() / total
          weight, merged = None, None
          if part is not None:
              running = [c for c in notwhereanddate
                         if c.startswith(('tot_', 'total_')) and c not in intensive]
              pandas_temp, part = carry_merged_totals(pandas_temp, part,
                                                      set(merge_into.values()), running)
              weight = part.map(self.merge_populations())
              merged = part.isin(merge_into.keys())
          pandas_temp = sum_rows(pandas_temp, whereanddate, intensive, weight, merged)
          if pandas_db.empty:
              pandas_db = pandas_temp
          else:
              pandas_db = pandas_db.merge(pandas_temp, how = 'outer', on=['where','date'])
          self.url += [url]

      if nowhere_rows:
          # the shares worth saying, the largest first, at least one
          shares = sorted(nowhere_share.items(), key=lambda x: -x[1])
          shares = [x for x in shares if x[1] >= 0.001][:3] or shares[:1]
          rows = f'{nowhere_rows} rows of {self.db} give' if nowhere_rows > 1 \
              else f'1 row of {self.db} gives'
          PyvoaWarning(f'{rows} no location and {"are" if nowhere_rows > 1 else "is"} left out, '
                       'with ' + ', '.join(f'{v:.1%} of the values of {k}' for k, v in shares)
                       + ': a sum over the locations falls short of the national figure '
                       'by as much.')
      if gone:
          PyvoaWarning('The live source of '+self.db+' is gone for '+str(len(gone))+' of its '
                       +str(len(self.metadata['datasets']))+' datasets: '+'; '.join(sorted(set(gone)))
                       +'. They are read from the Zenodo archive instead.')
      pandas_db = fill_missing_dates(pandas_db)
      pandas_db['date'] = pd.to_datetime(pandas_db['date'], format='%d/%m/%Y', errors='coerce').dt.date
      # a source reporting increments says nothing on a day with no new count :
      # such a day is a zero, and filling it here keeps the cumulative sum below
      # from stopping at the first gap
      coltofill = pdata.loc[pdata['fillmissing'], 'name'].to_list()
      if coltofill:
          pandas_db[coltofill] = pandas_db[coltofill].fillna(0)

      coltocumul = pdata.loc[pdata['cumulative'], 'name'].to_list()

      if coltocumul:
          where_conditions = pdata.loc[pdata['name'] == 'where', 'name']
          if not where_conditions.empty:
              wh = where_conditions.values[0]
              pandas_db[coltocumul] = pandas_db.groupby(wh)[coltocumul].cumsum()
          else:
              pandas_db[coltocumul] = pandas_db[coltocumul].apply(pd.to_numeric, errors='coerce')

              pandas_db[coltocumul] = pandas_db[coltocumul].cumsum()

      pandas_db = pandas_db.sort_values(['where','date'])

      self.available_keywords = list(pandas_db.columns)
      if 'date' in self.available_keywords:
          self.available_keywords.remove('date')
      if 'where' in self.available_keywords:
         self.available_keywords.remove('where')
      locationdb = list(pandas_db['where'].unique())
      granularity = self.metadata['geoinfo']['granularity']
      codenamedico = {}
      geopd = pd.DataFrame()
      if granularity == 'country':
        info = coge.GeoInfo()
        g = coge.GeoManager('name')
        if self.metadata['geoinfo']['iso3'] == 'WLD':
            alllocationsgeocode = self.geo.get_GeoRegion().get_countries_from_region('World')
        elif self.metadata['geoinfo']['iso3'] == 'EUR':
            alllocationsgeocode = self.geo.get_GeoRegion().get_countries_from_region('Europe')
        else:
            g = coge.GeoManager('iso3')
            iso=self.metadata['geoinfo']['iso3']
            name=g.to_standard(iso)
            alllocationsgeocode = name[0]
        g = coge.GeoManager('name')
        codenamedico  = g.to_standard(alllocationsgeocode,output='dict',db = self.db)
        geopd=pd.DataFrame({'where':codenamedico.values(),'code':codenamedico.keys()})
        geopd=info.add_field(input=geopd,field='geometry')
      elif granularity == 'subregion':
          geopd = self.geo.get_subregion_list()
          codenamedico = self.geo.get_data().set_index('code_subregion')['name_subregion'].to_dict()
          codenamedico = geopd.set_index('code_subregion')['name_subregion'].to_dict()
          geopd = geopd.rename(columns=({"code_subregion": "code","name_subregion":"where"}))
      elif granularity == 'region':
          geopd = self.geo.get_region_list()
          codenamedico = self.geo.get_data().set_index('code_region')['name_region'].to_dict()
          codenamedico = geopd.set_index('code_region')['name_region'].to_dict()
          geopd = geopd.rename(columns=({"code_region": "code","name_region":"where"}))
      else:
          raise PyvoaError('Not a region nor subregion ... sorry but what is it ?')

      geopd['code'] = geopd['code'].str.upper()
      # the name shown is the geography's own (ISO 3166 for a country, the
      # geometry file's for a subdivision); the matching below compares
      # upper-cased names and codes, whatever the case
      shownname={str(k).upper():v for k,v in codenamedico.items()}
      codenamedico={k.upper():v.upper() for k,v in codenamedico.items()}
      namecodedico={v:k for k,v in codenamedico.items()}

      if locationmode == "code":
          pandas_db = pandas_db.rename(columns={"where": "code"})
          pandas_db['code'] = pandas_db['code'].str.upper()
          unmatched = set(pandas_db['code'].dropna()) - set(geopd['code'])
          pandas_db['where'] = pandas_db['code'].map(codenamedico)
          pandas_db['from_db'] = True
      elif locationmode == "name":
          if granularity == 'country':
              namedb_namegeo = g.to_standard(locationdb,output='dict',db = self.db)
              unmatched = {k for k, v in namedb_namegeo.items()
                           if not v or str(v).upper().strip() not in namecodedico}
              pandas_db['where'] = pandas_db['where'].map(namedb_namegeo)
          pandas_db['where'] = pandas_db['where'].str.upper().str.strip()
          if granularity != 'country':
              unmatched = set(pandas_db['where'].dropna()) - set(namecodedico)
          pandas_db['code'] = pandas_db['where'].map(namecodedico)
          pandas_db['from_db'] = True
      else:
          raise PyvoaError("what locationmode in your json file is supposed to be ?")
      # left out by the join below: the tests' LEFT_OUT ones (national totals,
      # cruise ships...) and, should a source change, any new one
      unmatched = sorted(str(u) for u in unmatched if str(u).strip())
      if unmatched:
          several = len(unmatched) > 1
          PyvoaInfo(f'{len(unmatched)} location{"s" if several else ""} of {self.db} '
                    f'match{"" if several else "es"} none of its geography and '
                    f'{"are" if several else "is"} left out: ' + ', '.join(unmatched[:20])
                    + (' ...' if len(unmatched) > 20 else ''))

      numeric_cols = pandas_db.select_dtypes(include='number').columns.tolist()
      non_numeric_cols = [i for i in pandas_db.columns if i not in numeric_cols]
      # a group with a missing value stays missing, as sum(skipna=False) would
      # do; GroupBy.sum only takes skipna from pandas 3 on, and the floor is 2.1
      keys = [pandas_db[c] for c in non_numeric_cols]
      summed = pandas_db.groupby(keys, dropna=False)[numeric_cols].sum(min_count=1)
      missing = pandas_db[numeric_cols].isna().groupby(keys, dropna=False).any()
      pandas_db = summed.mask(missing).reset_index()
      all_dates = pandas_db['date'].unique()

      cartesian = pd.DataFrame(
              list(itertools.product(all_dates, geopd['code'])),
              columns=['date', 'code']
          )
      cartesian = cartesian.merge(geopd[['code', 'geometry']], on='code', how='left')

      pandas_db = cartesian[['date', 'code', 'geometry']].merge(
            pandas_db,
            on=['date', 'code'],
            how='left'
        )
      pandas_db['where']=pandas_db['code'].map(codenamedico)

      pandas_db = pandas_db[pandas_db['where'] != 'ANTARCTICA']
      # str.title() made "Bouches-Du-Rhône", "Bosnia And Herzegovina" and
      # "Meissen" of the geography's names: they are shown as it gives them,
      # unless it gives them in capitals, as Greece's prefectures
      # pandas_db['where']=pandas_db['where'].str.title()
      pandas_db['where']=pandas_db['code'].map(shownname).map(shown_name)
      # True where the source has the row, NaN where the left merge added it:
      # eq(True) makes that a bool column, where fillna(False) left an object one
      pandas_db['from_db']=pandas_db['from_db'].eq(True)
      self.slocation = list(pandas_db['where'].unique())
      self.dates = list(pandas_db['date'].unique())
      pandas_db = pandas_db.dropna(subset=['geometry'])
      return pandas_db

  def get_db(self,):
     """Return the current covid19 database selected. See get_available_database() for full list."""
     return self.db

  def get_geo(self,):
      """Return the geography object this database is resolved against.

      Returns
      -------
      A GeoManager for a world-wide database, a GeoCountry otherwise.
      """
      return self.geo

  def get_world_boolean(self,):
    """Tell whether this database is world-wide rather than national.

    Returns
    -------
    bool
        True when its granularity is 'country'.
    """
    return self.granu_country

  def get_locations(self,):
      """Return the locations available in the current database.

      Countries, regions or subregions, standardized through the geo methods.
      """
      return self.slocation

  def get_dates(self,):
      """Return all dates available in the current database as datetime format."""
      return self.dates

  def get_available_keywords(self):
      """Return the variables of the database, the default 'which' first.

      See ``tools.prioritize_keyword`` for which one comes first.
      """
      return prioritize_keyword(self.available_keywords)

  def get_url(self):
      """Return all the url which have been parsed for the database selected."""
      return self.url

  def get_keyword_definition(self,which):
      """Return the definition of a variable, as its descriptor gives it.

      Parameters
      ----------
      which : str
          the variable name.

      Returns
      -------
      The definition, or 'No description' when the descriptor gives none.

      Raises
      ------
      PyvoaError
          if which is missing or is not a variable of this
          database.
      """
      if which and which in self.get_available_keywords():
          return self.keyword_definition.get(which, 'No description')
      else:
          raise PyvoaError("Missing which or which not in ",self.get_available_keywords())

  def get_keyword_url(self,which):
      """Return the url the given variable was parsed from.

      Parameters
      ----------
      which : str
          the variable name.

      Returns
      -------
      The url of the file this variable comes from.

      Raises
      ------
      PyvoaError
          if which is missing or is not a variable of this
          database.
      """
      if which and which in self.get_available_keywords():
          return self.keyword_url.get(which)
      else:
          raise PyvoaError("Missing which or which not in ",self.get_available_keywords())

  def get_dbdescription(self):
      """Return available information concerning the db selected."""
      return self.dbdescription

  def get_maingeopandas(self,):
      """Return the parsing of the data + the geometry description as a geopandas."""
      col = list(self.mainpandas.columns)
      reorder = ['date','where','code']
      reorder += [ i for i in col if i not in reorder ]
      self.mainpandas = self.mainpandas[reorder]
      return self.mainpandas
