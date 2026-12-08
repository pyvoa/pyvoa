"""Geographical normalisation and country geometries.

``GeoManager`` translates between the naming normalisations of countries, built
on the pycountry module. ``GeoInfo`` adds statistical fields about countries to
a pandas DataFrame. ``GeoRegion`` returns the list of countries of a given
region. ``GeoCountry`` manages the subregions, regions and geometries of a
single country.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import inspect  # for debug purpose
import io
import math
import sys
import warnings
from typing import ClassVar

import bs4
import geopandas as gpd
import numpy as np
import pandas as pd
import pycountry as pc
import pycountry_convert as pcc
import shapely.affinity as sa
import shapely.geometry as sg
import shapely.ops as so

from pyvoa.tools import (
    PyvoaError,
    get_local_from_url,
    get_verbose_mode,
    kwargs_test,
    tostdstring,
    verb,
)

# ---------------------------------------------------------------------
# --- GeoManager class ------------------------------------------------
# ---------------------------------------------------------------------

class GeoManager:
    """GeoManager class for managing geographical data and standardization.

    This class provides functionality to manage geographical regions,
    convert country names to standardized formats, and handle various
    output types. It supports multiple standards for country names and
    integrates with different databases for name translation.

    Attributes
    ----------
    _list_standard : list
        List of supported standard names for countries.
    _list_db : list
        List of supported database names for country name translation.
    _list_output : list
        List of supported output types.
    _standard : str
        Currently used normalization standard.
    """

    _list_standard: ClassVar[list]=['iso2',   # Iso2 standard, default
            'iso3',           # Iso3 standard
            'name',           # Standard name ( != Official, caution )
            'num']            # Numeric standard

    _list_db: ClassVar[list]=[None,'jhu','worldometers','owid','opencovid19national','spfnational','sumeau','mpoxgh','govcy','europa'] # first is default
    _list_output: ClassVar[list]=['list','dict','pandas'] # first is default

    _standard = None # currently used normalisation standard

    def __init__(self,standard=_list_standard[0]):
        """Initialize a GeoManager instance.

        This constructor initializes a GeoManager object, setting the standard
        to a specified value or a default from the _list_standard. It also
        creates a GeoRegion instance for managing geographical data.

        Parameters
        ----------
        standard : optional
            The standard to be set for the GeoManager.
            Defaults to the first element of _list_standard.

        Raises
        ------
        Any relevant exceptions that may arise during initialization or
        setting the standard.
        """
        verb("Init of GeoManager() from "+str(inspect.stack()[1]))
        self.set_standard(standard)
        self._gr=GeoRegion()

    def get_GeoRegion(self):
        """Return the geographical region associated with the instance.

        Returns
        -------
        GeoRegion
            The geographical region (_gr) of the instance.
        """
        return self._gr

    def get_region_list(self):
        """Retrieve a list of regions.

        This method calls the underlying service to obtain a list of regions.

        Returns
        -------
        list
            A list containing the regions.
        """
        return self._gr.get_region_list()

    def get_list_standard(self):
        """Return the standard list.

        This method retrieves the supported list of standard name of countries.

        Returns
        -------
        list
            The standard list. First one is default for the class.
        """
        return self._list_standard

    def get_list_output(self):
        """Return the list output.

        This method retrieves the value of the private attribute `_list_output`.

        Returns
        -------
        list
            The current value of `_list_output`. The first element is the
            the default one
        """
        return self._list_output

    def get_list_db(self):
        """Return the list database.

        This method retrieves the internal list database stored in the instance.

        Returns
        -------
        list
            The list database.
        """
        return self._list_db

    def get_standard(self):
        """Return the standard country names are converted to.

        Returns
        -------
        str
            One of 'iso2', 'iso3', 'name' and 'num', as set at construction or by
            :meth:`set_standard`. The default is 'iso2'.
        """
        return self._standard

    def set_standard(self,standard):
        """Set the working standard type within the GeoManager class.

        This method ensures that the specified standard meets the requirements
        defined by the `get_list_standard()` method. If the provided standard
        is not a string or is not in the list of valid standards, appropriate
        exceptions are raised.

        Parameters
        ----------
        standard : str
            The standard type to be set for the GeoManager.

        Raises
        ------
        PyvoaError
            If the `standard` argument is not a string.
        PyvoaError
            If the `standard` is not managed or recognized.

        Returns
        -------
        str
            The current standard after setting it.
        """
        if not isinstance(standard,str):
            raise PyvoaError('GeoManager error, the standard argument'
                ' must be a string')
        if standard not in self.get_list_standard():
            raise PyvoaError('GeoManager.set_standard error, "'+\
                                    standard+' not managed. Please see '\
                                    'get_list_standard() function')
        self._standard=standard
        return self.get_standard()

    def to_standard(self, w, **kwargs):
        """Convert input location names to standardized forms based on specified parameters.

        Parameters
        ----------
        w : str or list of str
            The location names to be standardized. Can be a single string or a list of strings.
        **kwargs
            Additional keyword arguments.
            - output (str): The format of the output. Options include 'list', 'dict', or 'pandas'. Defaults to the first item from the list of available outputs.
            - db (str): The database to use for translation. Defaults to the first item from the list of available databases.
            - interpret_region (bool): If True, interprets region names and expands them to their corresponding countries. Defaults to False.

        Raises
        ------
        PyvoaError
            If an incorrect output type or incompatible arguments are provided.
        PyvoaError
            If an unknown database is specified.
        PyvoaError
            If the input types are incorrect.
        PyvoaError
            If no country matches the provided key.
        PyvoaError
            If an unexpected error occurs during processing.

        Returns
        -------
        list or dict or pandas.DataFrame: The standardized location names in the specified output format.
        """
        kwargs_test(kwargs,['output','db','interpret_region'],'Bad args used in the to_standard() function.')

        output=kwargs.get('output',self.get_list_output()[0])
        if output not in self.get_list_output():
            raise PyvoaError('Incorrect output type. See get_list_output()'
                ' or help.')

        db=kwargs.get('db',self.get_list_db()[0])
        if db not in self.get_list_db():
            raise PyvoaError('Unknown database "'+db+'" for translation to '
                'standardized location names. See get_list_db() or help.')

        interpret_region=kwargs.get('interpret_region',False)
        if not isinstance(interpret_region,bool):
            raise PyvoaError('The interpret_region argument is a boolean, '
                'not a '+str(type(interpret_region)))

        if interpret_region and output!='list':
            raise PyvoaError('The interpret_region True argument is incompatible '
                'with non list output option.')

        if isinstance(w,str):
            w=[w]
        elif not isinstance(w,list):
            raise PyvoaError('Waiting for str, list of str or pandas'
                'as input of get_standard function member of GeoManager')
        wini=w.copy()
        w=[v.title() for v in w] # capitalize first letter of each name

        # w0=w.copy()

        # the common aliases apply to every name, a database's own on top;
        # a grouping's name stays one when groupings are interpreted:
        # 'Micronesia' is the UN M49 subregion there, the country elsewhere
        regions=self._gr.get_region_list() if interpret_region else []
        w=[v if v in regions else t for v,t in zip(w,self.first_db_translation(w,db))]
        n=[] # will contain standardized name of countries (if possible)

        #for c in w:
        while len(w)>0:
            c=w.pop(0)
            if isinstance(c,int):
                c=str(c)
            elif not isinstance(c,str):
                raise PyvoaError('Locations should be given as '
                    'strings or integers only')
            if (c in self._gr.get_region_list()) and interpret_region:
                # the members of a grouping go through the aliases as well:
                # added after them, 'The Gambia' was left to the fuzzy search
                members=[v.title() for v in self._gr.get_countries_from_region(c)]
                w=self.first_db_translation(members,db)+w
            else:
                if len(c)==0:
                    n1='' #None
                elif c=='Kosovo':
                    # pycountry's fuzzy search answered Serbia
                    raise PyvoaError('Kosovo has no ISO 3166 code: pyvoa leaves it out of '
                        'its databases, as their sources do or as their descriptors drop it.')
                else:
                    try:
                        n0=pc.countries.lookup(c)
                    except LookupError:
                        try:
                            if c.startswith('Owid_'):
                                nf=['owid_*']
                                n1='OWID_*'
                            else:
                                nf=pc.countries.search_fuzzy(c)
                            if len(nf)>1:
                                warnings.warn('Caution. More than one country match the key "'+\
                                c+'" : '+str([ (k.name+', ') for k in nf])+\
                                ', using first one.\n')
                            n0=nf[0]
                        except LookupError:
                            raise PyvoaError('No country match the key "'+c+'". Error.')
                        except Exception as e1:
                            raise PyvoaError('Not managed error '+str(e1)) from e1
                    except Exception as e2:
                        raise PyvoaError('Not managed error '+str(e2)) from e2

                    if n0 != 'owid_*':
                        if self._standard=='iso2':
                            n1=n0.alpha_2
                        elif self._standard=='iso3':
                            n1=n0.alpha_3
                        elif self._standard=='name':
                            n1=n0.name
                        elif self._standard=='num':
                            n1=n0.numeric
                        else:
                            raise PyvoaError('Current standard is '+self._standard+\
                                ' which is not managed. Error.')

                n.append(n1)

        if output=='list':
            return n
        elif output=='dict':
            return dict(zip(wini, n))
        elif output=='pandas':
            return pd.DataFrame([{'inputname':wini,self._standard:n}])
        else:
            return None # should not be here

    def first_db_translation(self,w,db):
        """Generate translations for country names based on the specified database.

        Parameters
        ----------
        w : list
            A list of country names to be translated.
        db : str or None
            The database whose own aliases apply on top of the common ones.
            Those with aliases of their own are:
            - 'jhu': Johns Hopkins University database.
            - 'worldometers': Worldometers database.
            - 'owid': Our World in Data database.

        Returns
        -------
        list
            A list of translated country names corresponding to the input list.
            If a country name does not have a translation in the specified database,
            the original name is returned.

        Notes
        -----
        The common aliases settle the names pycountry would otherwise have to
        guess with its fuzzy search, whatever the database, and a name typed
        in ``where``: those of the sources (jhu's 'Russia'), of the list of the
        world's countries ('State Of Palestine') and of the groupings ('The
        Gambia'), all thirteen guessed right, and common English names
        pycountry refused ('Turkey', 'Ivory Coast', 'Burma') or guessed
        ('Holland', 'Vatican'). 'Congo' stays the Republic of the Congo, as in
        ISO 3166; Kosovo, which ISO 3166 does not list and which pycountry
        guessed as Serbia, is refused by ``to_standard`` (audit of the
        geographic matching, November 2026).
        """
        # Caution : keys need to be in title mode, i.e. first letter capitalized
        translation_dict={
            "Brunei":"BRN",
            "Cote D'Ivoire":"CIV",
            "Falkland Islands":"FLK",
            "Holy See":"VAT",
            "Micronesia":"FSM",
            "Russia":"RUS",
            "Saint Barthelemy":"BLM",
            "Saint Helena":"SHN",
            "Saint Martin":"MAF",
            "São Tomé And Príncipe":"STP",
            "State Of Palestine":"PSE",
            "The Gambia":"GMB",
            "Turks And Caicos":"TCA",
            # common English names that pycountry refused, or guessed, when
            # typed in 'where' (same audit): none is ambiguous
            "Burma":"MMR",
            "Cape Verde":"CPV",
            "Democratic Republic Of Congo":"COD",
            "Democratic Republic Of The Congo":"COD",
            "Dr Congo":"COD",
            "East Timor":"TLS",
            "Holland":"NLD",
            "Ivory Coast":"CIV",
            "Korea, North":"PRK",
            "Korea, South":"KOR",
            "Macedonia":"MKD",
            "Palestine":"PSE",
            "Swaziland":"SWZ",
            "The Bahamas":"BHS",
            "Turkey":"TUR",
            "Uk":"GBR",
            "Vatican":"VAT",
            }
        if db=='jhu':
            translation_dict.update({\
                "Congo (Brazzaville)":"Republic of the Congo",\
                "Congo (Kinshasa)":"COD",\
                "Korea, South":"KOR",\
                "Taiwan*":"Taiwan",\
                "Laos":"LAO",\
                "West Bank And Gaza":"PSE",\
                "Burma":"Myanmar",\
                "Iran":"IRN",\
                "Diamond Princess":"",\
                "Ms Zaandam":"",\
                "Summer Olympics 2020":"",\
                "Micronesia":"FSM",\
                "Winter Olympics 2022":"",\
                "Antarctica":"",\
                "Korea, North":"PRK",\
                    })  # last two are names of boats
        elif db=='worldometers':
            translation_dict.update({\
                "Dr Congo":"COD",\
                "Congo":"COG",\
                "Iran":"IRN",\
                "South Korea":"KOR",\
                "North Korea":"PRK",\
                "Czech Republic (Czechia)":"CZE",\
                "Laos":"LAO",\
                "Sao Tome & Principe":"STP",\
                "Channel Islands":"JEY",\
                "St. Vincent & Grenadines":"VCT",\
                "U.S. Virgin Islands":"VIR",\
                "Saint Kitts & Nevis":"KNA",\
                "Faeroe Islands":"FRO",\
                "Caribbean Netherlands":"BES",\
                "Wallis & Futuna":"WLF",\
                "Saint Pierre & Miquelon":"SPM",\
                "Sint Maarten":"SXM",\
                "Turkey":"TUR",\
                } )
        elif db=='owid':
            translation_dict.update({\
                    "Bonaire Sint Eustatius And Saba":"BES",\
                    "Cape Verde":"CPV",\
                    "Democratic Republic Of Congo":"COD",\
                    "Faeroe Islands":"FRO",\
                    "Laos":"LAO",\
                    "South Korea":"KOR",\
                    "Swaziland":"SWZ",\
                    "United States Virgin Islands":"VIR",\
                    "Iran":"IRN",\
                    "Micronesia (Country)":"FSM",\
                    "Micronesia (country)":"FSM",\
                    "Northern Cyprus":"CYP",\
                    "Curacao":"CUW",\
                    "Vatican":"VAT"
                })
        return [translation_dict.get(k,k) for k in w]

# ---------------------------------------------------------------------
# --- GeoInfo class ---------------------------------------------------
# ---------------------------------------------------------------------

class GeoInfo:
    """GeoInfo class for managing geographical information.

    This class provides methods to retrieve and manipulate geographical data, including country demographics, geographical boundaries, and additional fields related to countries.

    Attributes
    ----------
    _list_field : dict
        A dictionary mapping field names to their respective data sources.
    _data_geometry : pd.DataFrame
        DataFrame containing geographical data.
    _data_population : pd.DataFrame
        DataFrame containing population data.
    _data_flag : pd.DataFrame
        DataFrame containing flag data.
    """

    _list_field: ClassVar[dict]={\
        'continent_code':'pycountry_convert (https://pypi.org/project/pycountry-convert/)',\
        'continent_name':'pycountry_convert (https://pypi.org/project/pycountry-convert/)' ,\
        'country_name':'pycountry_convert (https://pypi.org/project/pycountry-convert/)' ,\
        'population':'https://www.worldometers.info/world-population/population-by-country/',\
        'area':'https://www.worldometers.info/world-population/population-by-country/',\
        'fertility':'https://www.worldometers.info/world-population/population-by-country/',\
        'median_age':'https://www.worldometers.info/world-population/population-by-country/',\
        'urban_rate':'https://www.worldometers.info/world-population/population-by-country/',\
        #'geometry':'https://github.com/johan/world.geo.json/',\
        'geometry':'http://thematicmapping.org/downloads/world_borders.php and https://github.com/johan/world.geo.json/',\
        'region_code_list':'https://en.wikipedia.org/w/index.php?title=List_of_countries_by_United_Nations_geoscheme&oldid=1008989486',\
        #https://en.wikipedia.org/wiki/List_of_countries_by_United_Nations_geoscheme',\
        'region_name_list':'https://en.wikipedia.org/w/index.php?title=List_of_countries_by_United_Nations_geoscheme&oldid=1008989486',\
        #https://en.wikipedia.org/wiki/List_of_countries_by_United_Nations_geoscheme',\
        'capital':'https://en.wikipedia.org/w/index.php?title=List_of_countries_by_United_Nations_geoscheme&oldid=1008989486',\
        #https://en.wikipedia.org/wiki/List_of_countries_by_United_Nations_geoscheme',\
        'flag':'https://github.com/linssen/country-flag-icons/blob/master/countries.json',\
        }

    _data_geometry = pd.DataFrame()
    _data_population = pd.DataFrame()
    _data_flag = pd.DataFrame()

    def __init__(self,gm=0):
        """Initialise a GeoInfo instance.

        This constructor initializes the GeoInfo object. If a GeoManager instance is provided, it is used; otherwise, a new GeoManager is created. The group data is then retrieved from the GeoManager and stored in the instance.

        Parameters
        ----------
        gm : GeoManager, optional
            An instance of GeoManager. Defaults to 0, which triggers the creation of a new GeoManager.

        Attributes
        ----------
        _gm : GeoManager
            The GeoManager instance used by this GeoInfo.
        _grp : pandas.DataFrame
            The group data retrieved from the GeoManager.
        """
        verb("Init of GeoInfo() from "+str(inspect.stack()[1]))
        if gm != 0:
            self._gm=gm
        else:
            self._gm=GeoManager()

        self._grp=self._gm._gr.get_pandas()

    def get_GeoManager(self):
        """Return the GeoManager instance.

        This method retrieves the GeoManager object associated with the current instance.

        Returns
        -------
        GeoManager
            The GeoManager instance.
        """
        return self._gm

    def get_list_field(self):
        """Return a sorted list of the keys from the _list_field dictionary.

        This method retrieves the keys from the _list_field attribute, which is expected to be a dictionary, and returns them as a sorted list.

        Returns
        -------
        list
            A sorted list of keys from the _list_field dictionary.
        """
        return sorted(self._list_field.keys())

    def get_source(self,field=None):
        """Retrieve the source information for a specified field.

        Parameters
        ----------
        field : str, optional
            The name of the field for which to retrieve the source information.
            If None, the method returns the entire list of fields.

        Returns
        -------
        str
            The source information for the specified field, or the entire list of fields if no field is specified.

        Raises
        ------
        PyvoaError
            If the specified field is not a supported field of GeoInfo.

        Examples
        --------
        source_info = get_source('example_field')
        all_fields = get_source()
        """
        if field is None:
            return self._list_field
        elif field not in self.get_list_field():
            raise PyvoaError('The field "'+str(field)+'" is not '
                'a supported field of GeoInfo(). Please see help or '
                'the get_list_field() output.')
        return field+' : '+self._list_field[field]


    def add_field(self,**kwargs):
        """Add specified fields to a pandas DataFrame based on geographical data.

        This method allows the user to add various fields to a given pandas DataFrame, including country-related information such as continent codes, population, area, and more. The function validates input parameters and ensures that the specified fields are supported and do not conflict with existing DataFrame columns unless the overload option is set to True.

        Parameters
        ----------
        **kwargs
            Keyword arguments that can include:
            - field (list or str): The field(s) to add to the DataFrame. Must be valid fields supported by the class.
            - input (pd.DataFrame): The input pandas DataFrame to which fields will be added. Must be a valid DataFrame.
            - geofield (str): The name of the column in the DataFrame that contains geographical identifiers (e.g., country codes).
            - overload (bool): If True, allows overwriting existing fields in the DataFrame. Defaults to False.

        Raises
        ------
        PyvoaError
            If the input DataFrame is not valid or if overload is not a boolean.
        PyvoaError
            If no field is provided, if any specified fields are invalid, or if the geofield is not a valid column in the DataFrame.
        PyvoaError
            If the worldometers database field names have changed and cannot be matched.

        Returns
        -------
        pd.DataFrame
            The modified DataFrame with the specified fields added.

        Notes
        -----
        The 'geometry' field comes from the 2008 TM_WORLD_BORDERS file, which
        predates the dissolution of the Netherlands Antilles: Curaçao, Sint
        Maarten and the Caribbean Netherlands (CUW, SXM, BES) are given an empty
        geometry, so that their data join and are counted, though not drawn.
        """
        # --- kwargs analysis ---

        kwargs_test(kwargs,['field','input','geofield','overload'],
            'Bad args used in the add_field() function.')

        p=kwargs.get('input',None) # the panda
        if not isinstance(p,pd.DataFrame):
            raise PyvoaError('You should provide a valid input pandas'
                ' DataFrame as input. See help.')
        p=p.copy()

        overload=kwargs.get('overload',False)
        if not isinstance(overload,bool):
            raise PyvoaError('The overload option should be a boolean.')

        fl=kwargs.get('field',None) # field list
        if fl is None:
            raise PyvoaError('No field given. See help.')
        if not isinstance(fl,list):
            fl=[fl]
        if not all(f in self.get_list_field() for f in fl):
            raise PyvoaError('All fields are not valid or supported '
                'ones. Please see help of get_list_field()')

        if not overload and not all(f not in p.columns.tolist() for f in fl):
            raise PyvoaError('Some fields already exist in you panda '
                'dataframe columns. You may set overload to True.')

        geofield=kwargs.get('geofield','where')

        if not isinstance(geofield,str):
            raise PyvoaError('The geofield should be given as a '
                'string.')
        if geofield not in p.columns.tolist():
            raise PyvoaError('The geofield "'+geofield+'" given is '
                'not a valid column name of the input pandas dataframe.')

        self._gm.set_standard('iso2')
        countries_iso2=self._gm.to_standard(p[geofield].tolist())
        self._gm.set_standard('iso3')
        countries_iso3=self._gm.to_standard(p[geofield].tolist())

        p['iso2_tmp']=countries_iso2
        p['iso3_tmp']=countries_iso3

        # --- loop over all needed fields ---
        for f in fl:
            if f in p.columns.tolist():
                p=p.drop(f,axis=1)
            # ----------------------------------------------------------
            if f == 'continent_code':
                p[f] = [pcc.country_alpha2_to_continent_code(k) for k in countries_iso2]
            # ----------------------------------------------------------
            elif f == 'continent_name':
                p[f] = [pcc.convert_continent_code_to_continent_name( \
                    pcc.country_alpha2_to_continent_code(k) ) for k in countries_iso2 ]
            # ----------------------------------------------------------
            elif f == 'country_name':
                p[f] = [pcc.country_alpha2_to_country_name(k) for k in countries_iso2]
            # ----------------------------------------------------------
            elif f in ['population','area','fertility','median_age','urban_rate']:
                if self._data_population.empty:

                    field_descr=( (0,'','idx'),
                        (1,'Country','country'),
                        (2,'Population','population'),
                        (6,'Land Area','area'),
                        (8,'Fert','fertility'),
                        (9,'Med','median_age'),
                        (10,'Urban','urban_rate'),
                        ) # containts tuples with position in table, name of column, new name of field

                    # get data with cache ok for about 1 month
                    self._data_population = pd.read_html(get_local_from_url('https://www.worldometers.info/world-population/population-by-country/',30e5) ) [0].iloc[:,[x[0] for x in field_descr]]

                    # test that field order hasn't changed in the db
                    if not all (col.startswith(field_descr[i][1]) for i,col in enumerate(self._data_population.columns) ):
                        raise PyvoaError('The worldometers database changed its field names. '
                            'The GeoInfo should be updated. Please contact developers.')

                    # change field name
                    self._data_population.columns = [x[2] for x in field_descr]

                    # standardization of country name
                    self._data_population['iso3_tmp2']=\
                        self._gm.to_standard(self._data_population['country'].tolist(),\
                        db='worldometers')

                    # Jersey and Guernsey are not in that table: their census
                    # counts of 21 March 2021 (Statistics Jersey, 2021 Census;
                    # States of Guernsey, Rolling Electronic Census), so that
                    # the United Kingdom they are merged into counts them
                    known = set(self._data_population['iso3_tmp2'])
                    channel = pd.DataFrame({'iso3_tmp2': ['JEY', 'GGY'],
                                            'population': [103267, 63463]})
                    self._data_population = pd.concat(
                        [self._data_population, channel[~channel['iso3_tmp2'].isin(known)]],
                        ignore_index=True)

                p=p.merge(self._data_population[["iso3_tmp2",f]],how='left',\
                        left_on='iso3_tmp',right_on='iso3_tmp2',\
                        suffixes=('','_tmp')).drop(['iso3_tmp2'],axis=1)
            # ----------------------------------------------------------
            elif f in ['region_code_list','region_name_list']:

                if f == 'region_code_list':
                    ff = 'region'
                elif f == 'region_name_list':
                    ff = 'region_name'

                p[f]=p.merge(self._grp[['iso3',ff]],how='left',\
                    left_on='iso3_tmp',right_on='iso3',\
                    suffixes=('','_tmp')) \
                    .groupby('iso3_tmp')[ff].apply(list).to_list()
            # ----------------------------------------------------------
            elif f in ['capital']:
                p[f]=p.merge(self._grp[['iso3',f]].drop_duplicates(), \
                    how='left',left_on='iso3_tmp',right_on='iso3',\
                    suffixes=('','_tmp'))[f]

            # ----------------------------------------------------------
            elif f == 'geometry':
                if self._data_geometry.empty:
                    #geojsondatafile = 'https://raw.githubusercontent.com/johan/world.geo.json/master/countries.geo.json'
                    #self._data_geometry = gpd.read_file(get_local_from_url(geojsondatafile,0,'.json'))[["id","geometry"]]
                    #world_geometry_url_zipfile='http://thematicmapping.org/downloads/TM_WORLD_BORDERS_SIMPL-0.3.zip' # too much simplified version ?
                    world_geometry_url_zipfile='https://github.com/coa-project/coadata/raw/main/coastore/TM_WORLD_BORDERS_SIMPL-0.3.zip' # too much simplified version ?
                    # world_geometry_url_zipfile='http://thematicmapping.org/downloads/TM_WORLD_BORDERS-0.3.zip' # too precize version ?
                    self._data_geometry = gpd.read_file('zip://'+get_local_from_url(world_geometry_url_zipfile,0,'.zip'))[['ISO3','geometry']]
                    self._data_geometry.columns=["id_tmp","geometry"]

                    # About some countries not properly managed by this database (south and north soudan)
                    self._data_geometry=pd.concat([self._data_geometry,pd.DataFrame({'id_tmp':'SSD','geometry':None},index=[0])],ignore_index=True)
                    #self._data_geometry=self._data_geometry.append({'id_tmp':'SSD','geometry':None},ignore_index=True) # adding the SSD row
                    for newc in ['SSD','SDN']:
                        newgeo=gpd.read_file(get_local_from_url('https://github.com/johan/world.geo.json/raw/master/countries/'+newc+'.geo.json'))
                        poly=newgeo[newgeo.id==newc].geometry.values[0]
                        self._data_geometry.loc[self._data_geometry.id_tmp==newc,'geometry']=gpd.GeoSeries(poly).values

                    # About countries that we artificially put on the east of the map
                    for newc in ['RUS','FJI','NZL','WSM']:
                        poly=self._data_geometry[self._data_geometry.id_tmp==newc].geometry.values[0]
                        poly=so.unary_union(sg.MultiPolygon([sg.Polygon([(x,y) if x>=0 else (x+360,y) for x,y in p.exterior.coords]) for p in poly.geoms]))
                        self._data_geometry.loc[self._data_geometry.id_tmp==newc,'geometry']=gpd.GeoSeries(poly).values

                    # About countries that we artificially put on the west of the map
                    for newc in ['USA']:
                        poly=self._data_geometry[self._data_geometry.id_tmp==newc].geometry.values[0]
                        poly=so.unary_union(sg.MultiPolygon([sg.Polygon([(x-360,y) if x>=0 else (x,y) for x,y in p.exterior.coords]) for p in poly.geoms]))
                        self._data_geometry.loc[self._data_geometry.id_tmp==newc,'geometry']=gpd.GeoSeries(poly).values

                    # The borders file predates the 2010 dissolution of the Netherlands
                    # Antilles (ANT): Curaçao, Sint Maarten and the Caribbean Netherlands
                    # have no geometry of their own, yet owid, europa and mpoxgh report them
                    self._data_geometry = _append_empty_geometries(
                        gpd.GeoDataFrame(self._data_geometry, geometry='geometry'),
                        [{'id_tmp': c} for c in ['CUW', 'SXM', 'BES']])

                p=p.merge(self._data_geometry,how='left',\
                    left_on='iso3_tmp',right_on='id_tmp',\
                    suffixes=('','_tmp')).drop(['id_tmp'],axis=1)

            # -----------------------------------------------------------
            elif f == 'flag':
                if self._data_flag.empty:
                    self._data_flag = pd.read_json(get_local_from_url('https://github.com/linssen/country-flag-icons/raw/master/countries.json',0))
                    self._data_flag['flag_url']='http:'+self._data_flag['file_url']

                p=p.merge(self._data_flag[['alpha3','flag_url']],how='left',\
                    left_on='iso3_tmp',right_on='alpha3').drop(['alpha3'],axis=1)

        return p.drop(['iso2_tmp','iso3_tmp'],axis=1,errors='ignore')

# ---------------------------------------------------------------------
# --- GeoRegion class -------------------------------------------------
# ---------------------------------------------------------------------

class GeoRegion:
    """Class representing geographical regions and their associated countries.

    This class provides functionality to manage and retrieve information about various geographical regions, including their member countries. It initializes with data sourced from various online references and allows users to query regions, check if a name corresponds to a region, and retrieve lists of countries belonging to specific regions.

    Attributes
    ----------
    _source_dict : dict
        A dictionary containing URLs for various geographical data sources.
    _region_dict : dict
        A dictionary mapping region codes to region names.
    _p_gs : DataFrame
        A pandas DataFrame containing geographical data including country codes and region associations.
    """

    _source_dict: ClassVar[dict]={"UN_M49":"https://en.wikipedia.org/w/index.php?title=UN_M49&oldid=986603718", # pointing the previous correct ref . https://en.wikipedia.org/wiki/UN_M49",\
        "GeoScheme":"https://en.wikipedia.org/w/index.php?title=List_of_countries_by_United_Nations_geoscheme&oldid=1008989486", #pointing the previous correct ref. https://en.wikipedia.org/wiki/List_of_countries_by_United_Nations_geoscheme",
        "European Union":"https://europa.eu/european-union/about-eu/countries/member-countries_en",
        "G7":"https://en.wikipedia.org/wiki/Group_of_Seven",
        "G8":"https://en.wikipedia.org/wiki/Group_of_Eight",
        "G20":"https://en.wikipedia.org/wiki/G20",
        "G77":"https://www.g77.org/doc/members.html",
        "OECD":"https://en.wikipedia.org/wiki/OECD",
        "BRICS":"https://en.wikipedia.org/wiki/BRICS",
        "CELAC":"https://en.wikipedia.org/wiki/Community_of_Latin_American_and_Caribbean_States",
        "CEDEAO":"https://fr.wikipedia.org/wiki/Communaut%C3%A9_%C3%A9conomique_des_%C3%89tats_de_l%27Afrique_de_l%27Ouest",
        "SADC":"https://en.wikipedia.org/wiki/Southern_African_Development_Community",
        "AMU":"https://en.wikipedia.org/wiki/Arab_Maghreb_Union",
        "CEEAC":"https://fr.wikipedia.org/wiki/Communaut%C3%A9_%C3%A9conomique_des_%C3%89tats_de_l%27Afrique_centrale",
        "EAC":"https://en.wikipedia.org/wiki/East_African_Community",
        "CENSAD":"https://en.wikipedia.org/wiki/Community_of_Sahel%E2%80%93Saharan_States",
        "COMESA":"https://www.worlddata.info/trade-agreements/comesa.php",
        "Commonwealth":"https://en.wikipedia.org/wiki/Member_states_of_the_Commonwealth_of_Nations",
        }

    # The groupings once read from web pages, with their membership on
    # 1 January 2021, the reference date of every grouping (see
    # get_countries_from_region); established from the revisions of their
    # Wikipedia pages at that date (audit of November 2026). CEN-SAD's Cabo
    # Verde, Kenya, Liberia and Sao Tome and Principe rest on that revision
    # alone.
    _MEMBERS_2021: ClassVar[dict]={
        'Commonwealth':[
            'ATG','AUS','BGD','BHS','BLZ','BRB','BRN','BWA','CAN','CMR','CYP',
            'DMA','FJI','GBR','GHA','GMB','GRD','GUY','IND','JAM','KEN','KIR',
            'KNA','LCA','LKA','LSO','MDV','MLT','MOZ','MUS','MWI','MYS','NAM',
            'NGA','NRU','NZL','PAK','PNG','RWA','SGP','SLB','SLE','SWZ','SYC',
            'TON','TTO','TUV','TZA','UGA','VCT','VUT','WSM','ZAF','ZMB',
            ],
        'Celac':[
            'ARG','ATG','BHS','BLZ','BOL','BRA','BRB','CHL','COL','CRI','CUB',
            'DMA','DOM','ECU','GRD','GTM','GUY','HND','HTI','JAM','KNA','LCA',
            'MEX','NIC','PAN','PER','PRY','SLV','SUR','TTO','URY','VCT','VEN',
            ],
        'Cedeao':[
            'BEN','BFA','CIV','CPV','GHA','GIN','GMB','GNB','LBR','MLI','NER',
            'NGA','SEN','SLE','TGO',
            ],
        'Sadc':[
            'AGO','BWA','COD','COM','LSO','MDG','MOZ','MUS','MWI','NAM','SWZ',
            'SYC','TZA','ZAF','ZMB','ZWE',
            ],
        'Amu':[
            'DZA','LBY','MAR','MRT','TUN',
            ],
        'Ceeac':[
            'AGO','BDI','CAF','CMR','COD','COG','GAB','GNQ','RWA','STP','TCD',
            ],
        'Eac':[
            'BDI','KEN','RWA','SSD','TZA','UGA',
            ],
        'Censad':[
            'BEN','BFA','CAF','CIV','COM','CPV','DJI','EGY','ERI','GHA','GIN',
            'GMB','GNB','KEN','LBR','LBY','MAR','MLI','MRT','NER','NGA','SDN',
            'SEN','SLE','SOM','STP','TCD','TGO','TUN',
            ],
        'Comesa':[
            'BDI','COD','COM','DJI','EGY','ERI','ETH','KEN','LBY','MDG','MUS',
            'MWI','RWA','SDN','SOM','SWZ','SYC','TUN','UGA','ZMB','ZWE',
            ],
        }

    # _region_dict={}  # moved into __init__: .update() on it mutated state shared by every instance
    _p_gs = pd.DataFrame()

    def __init__(self,):
        """Initialize a GeoRegion instance.

        This constructor fetches and processes geographical region data from various sources, including the United Nations M49 standard and several Wikipedia pages. It populates internal dictionaries and lists with region names, codes, and other relevant information.

        Attributes
        ----------
        _region_dict : dict
            A dictionary mapping region codes to region names.
        _cw : list
            A list of countries that are members of the Commonwealth of Nations.
        _celac : list
            A list of countries that are members of the Community of Latin American and Caribbean States.
        _cedeao : list
            A list of countries that are members of the Economic Community of West African States.
        _sadc : list
            A list of countries that are members of the Southern African Development Community.
        _amu : list
            A list of countries that are members of the Arab Maghreb Union.
        _ceeac : list
            A list of countries that are members of the Economic Community of Central African States.
        _eac : list
            A list of countries that are members of the East African Community.
        _censad : list
            A list of countries that are members of the Community of Sahel–Saharan States.
        _comesa : list
            A list of countries that are members of the Common Market for Eastern and Southern Africa.
        _p_gs : DataFrame
            A DataFrame containing country information including ISO codes, capitals, and region codes.

        Logs:
            Verbose logging of the initialization process is performed, including the calling stack.
        """
        #if 'XK' in self._country_list:
        #    del self._country_list['XK'] # creates bugs in pycountry and is currently a contested country as country


        # --- get the UN M49 information and organize the data in the _region_dict

        verb("Init of GeoRegion() from "+str(inspect.stack()[1]))

        self._region_dict={}

        p_m49=pd.read_html(get_local_from_url(self._source_dict["UN_M49"],0))[1]

        p_m49.columns=['code','region_name']
        p_m49['region_name']=[r.split('(')[0].rstrip().title() for r in p_m49.region_name]  # suppress information in parenthesis in region name
        p_m49.set_index('code')

        self._region_dict.update(p_m49.to_dict('split')['data'])
        self._region_dict.update({  "UE":"European Union",
                                    "G7":"G7",
                                    "G8":"G8",
                                    "G20":"G20",
                                    "OECD":"Oecd",
                                    "BRICS":"Brics",
                                    "CELAC":"Celac",
                                    "CEDEAO":"Cedeao",
                                    "AMU":"Amu",
                                    "CEEAC":"Ceeac",
                                    "EAC":"Eac",
                                    "SADC":"Sadc",
                                    "CENSAD":"Censad",
                                    "COMESA":"Comesa",
                                    "G77":"G77",
                                    "CW":"Commonwealth"
                                    })  # add UE for other analysis

        # --- the groupings once read from web pages take their membership on
        # 1 January 2021 (_MEMBERS_2021): read, the pages gave their state when
        # archived, 2022 to 2026 -- ECOWAS without Mali and Niger, the EAC with
        # the DR Congo and Somalia -- and ECOWAS's was misread, a table of the
        # Commission's presidents adding Burkina Faso and duplicates. The
        # former reads, kept for the record:
        # --- filling cw information
        # p_cw=pd.read_html(get_local_from_url('https://en.wikipedia.org/w/index.php?title=Member_states_of_the_Commonwealth_of_Nations&oldid=1090420488'))
        # self._cw=[w.split('[')[0] for w in p_cw[0]['Country'].to_list()]   # removing wikipedia notes

        # --- filling celac information
        # p_celac=pd.read_html(get_local_from_url('https://en.wikipedia.org/wiki/Community_of_Latin_American_and_Caribbean_States'),\
        #             match='Country')
        # self._celac = ["Bahamas" if x=="Bahamas, The" else x for x in p_celac[0].Country.to_list()[0:-2] ]

        # --- filling cedeao information
        # p_cedeao=pd.read_html(get_local_from_url('https://en.wikipedia.org/wiki/Economic_Community_of_West_African_States'))
        # self._cedeao=["Cabo Verde" if x=="Cape Verde" else "CIV" if x=="Ivory Coast" else x for x in pd.concat([p_cedeao[1][0:-1],p_cedeao[2][0:-1]]).Country.to_list()]

        # --- filling sadc information
        # p_sadc=pd.read_html(get_local_from_url('https://en.wikipedia.org/wiki/Southern_African_Development_Community'))
        # self._sadc=["COD" if x == "DR Congo" else x for x in [w.split('[')[0] for w in p_sadc[2][p_sadc[2].columns[0]].to_list()]]

        # --- filling amu information
        # p_amu=pd.read_html(get_local_from_url('https://en.wikipedia.org/wiki/Arab_Maghreb_Union'))
        # self._amu=p_amu[2].Country.to_list()[0:-1]

        # --- filling ceeac information
        #p_ceeac=pd.read_html(get_local_from_url('https://en.wikipedia.org/wiki/Economic_Community_of_Central_African_States'))
        # p_ceeac=pd.read_html(get_local_from_url('https://en.wikipedia.org/w/index.php?title=Economic_Community_of_Central_African_States&oldid=1285302050'))
        # self._ceeac=["COD" if w == "Democratic Republic of the Congo" else w for w in [x.split('[')[0] for x in p_ceeac[3].Country.to_list()]]

        # --- filling eac information
        # p_eac=pd.read_html(get_local_from_url('https://en.wikipedia.org/wiki/East_African_Community'))
        # self._eac=["COD" if x == "DR Congo" else x for x in p_eac[1].Country.to_list()[0:-1]]

        # --- filling censad information
        # p_censad=pd.read_html(get_local_from_url('https://en.wikipedia.org/wiki/Community_of_Sahel%E2%80%93Saharan_States'))
        # self._censad=["Cabo Verde" if x == "Cape Verde" else "CIV" if x == "Ivory Coast" else x.split('[')[0] for x in p_censad[4][p_censad[4].columns[0]].to_list()[0:-1]]

        # --- filing comesa information
        # p_comesa=pd.read_html(get_local_from_url('https://www.worlddata.info/trade-agreements/comesa.php'))
        # self._comesa=["COD" if x == "Congo (Dem. Republic)" else x for x in p_comesa[0].Country.to_list()]
        self._cw=list(self._MEMBERS_2021['Commonwealth'])
        self._celac=list(self._MEMBERS_2021['Celac'])
        self._cedeao=list(self._MEMBERS_2021['Cedeao'])
        self._sadc=list(self._MEMBERS_2021['Sadc'])
        self._amu=list(self._MEMBERS_2021['Amu'])
        self._ceeac=list(self._MEMBERS_2021['Ceeac'])
        self._eac=list(self._MEMBERS_2021['Eac'])
        self._censad=list(self._MEMBERS_2021['Censad'])
        self._comesa=list(self._MEMBERS_2021['Comesa'])

        # --- get the UnitedNation GeoScheme and organize the data
        p_gs=pd.read_html(get_local_from_url(self._source_dict["GeoScheme"],0))[0]
        p_gs.columns=['country','capital','iso2','iso3','num','m49']
        p_gs=pd.concat([p_gs,pd.DataFrame({'country':'Taiwan','iso2':'TW','iso3':'TWN','num':'158','m49':'030 < 0142 < 001'},index=[0])],ignore_index=True)
        #p_gs=p_gs.append({'country':'Taiwan','iso2':'TW','iso3':'TWN','num':'158','m49':'030 < 0142 < 001'},ignore_index=True)

        idx=[]
        reg=[]
        cap=[]

        for index, row in p_gs.iterrows():
            if row.iso3 != '–' : # meaning a non standard iso in wikipedia UN GeoScheme
                for r in row.m49.replace(" ","").split('<'):
                    idx.append(row.iso3)
                    reg.append(int(r))
                    cap.append(row.capital)
        self._p_gs=pd.DataFrame({'iso3':idx,'capital':cap,'region':reg})
        self._p_gs=self._p_gs.merge(p_m49,how='left',left_on='region',\
                            right_on='code').drop(["code"],axis=1)

    def get_source(self):
        """Return the source dictionary.

        This method retrieves the internal source dictionary associated with the instance.

        Returns
        -------
        dict
            The source dictionary.
        """
        return self._source_dict

    def get_region_list(self):
        """Return a list of regions.

        This method retrieves all the values from the internal region dictionary and returns them as a list.

        Returns
        -------
        list
            A list containing the regions.
        """
        return list(self._region_dict.values())

    def is_region(self,region):
        """Check if the provided region is valid.

        Parameters
        ----------
        region : str
            The region to be checked.

        Raises
        ------
        PyvoaError
            If the provided region is not of type str.

        Returns
        -------
        bool
            True if the region is valid, False otherwise.
        """
        if not isinstance(region,str):
            raise PyvoaError("The given region is not a str type.")

        region=region.title()  # if not properly capitalized

        if region not in self.get_region_list():
            return False
        else :
            return region

    def get_countries_from_region(self,region):
        """Retrieve a list of country codes from a specified region.

        This method checks if the provided region is valid and returns a sorted list of country codes (ISO 3166-1 alpha-3) associated with that region. If the region is not recognized, a PyvoaError is raised.

        Parameters
        ----------
        region : str
            The name of the region for which to retrieve country codes.
            Valid regions include 'European Union', 'G7', 'G8', 'G20',
            'Oecd', 'G77', 'Commonwealth', 'Celac', 'Cedeao', 'Sadc',
            'Amu', 'Ceeac', 'Eac', 'Censad', 'Comesa', and 'Brics'.

        Raises
        ------
        PyvoaError
            If the provided region is unknown.

        Returns
        -------
        list
            A sorted list of country codes corresponding to the specified region.

        Notes
        -----
        Every grouping is its membership on 1 January 2021, in the middle of
        the COVID-19 years most of the data cover: the European Union without
        the United Kingdom, the OECD without Costa Rica (2021), the BRICS
        before their enlargement (2024), ECOWAS with Mali, Niger and Burkina
        Faso (who left it in 2025), the EAC without the DR Congo (2022) and
        Somalia (2024); the G8 is the historical group, with Russia. A query
        on another date passes the countries themselves in ``where``. The UN
        M49 regions and subregions come from the revisions of 2020 and 2021
        that ``_source_dict`` pins.

        Examples: ...
        """
        r = self.is_region(region)
        if not r:
            raise PyvoaError('The given region "'+str(region)+'" is unknown.')
        region=r

        clist=[]

        if region=='European Union':
            clist=['AUT','BEL','BGR','CYP','CZE','DEU','DNK','EST',\
                        'ESP','FIN','FRA','GRC','HRV','HUN','IRL','ITA',\
                        'LTU','LUX','LVA','MLT','NLD','POL','PRT','ROU',\
                        'SWE','SVN','SVK']
        elif region=='G7':
            clist=['DEU','CAN','USA','FRA','ITA','JPN','GBR']
        elif region=='G8':
            clist=['DEU','CAN','USA','FRA','ITA','JPN','GBR','RUS']
        elif region=='G20':
            clist=['ZAF','SAU','ARG','AUS','BRA','CAN','CHN','KOR','USA',\
                'IND','IDN','JPN','GBR','DEU','FRA','ITA','TUR',\
                'MEX','RUS']
        elif region=='Oecd': # OCDE in french
            clist=['DEU','AUS','AUT','BEL','CAN','CHL','COL','KOR','DNK',\
                'ESP','EST','USA','FIN','FRA','GRC','HUN','IRL','ISL','ISR',\
                'ITA','JPN','LVA','LTU','LUX','MEX','NOR','NZL','NLD','POL',\
                'PRT','SVK','SVN','SWE','CHE','GBR','CZE','TUR']
        elif region=='G77':
            clist=['AFG','DZA','AGO','ATG','ARG','AZE','BHS','BHR','BGD','BRB','BLZ',
                'BEN','BTN','BOL','BWA','BRA','BRN','BFA','BDI','CPV','KHM','CMR',
                'CAF','TCD','CHL','CHN','COL','COM','COG','CRI','CIV','CUB','PRK',
                'COD','DJI','DMA','DOM','ECU','EGY','SLV','GNQ','ERI','SWZ','ETH',
                'FJI','GAB','GMB','GHA','GRD','GTM','GIN','GNB','GUY','HTI','HND',
                'IND','IDN','IRN','IRQ','JAM','JOR','KEN','KIR','KWT','LAO','LBN',
                'LSO','LBR','LBY','MDG','MWI','MYS','MDV','MLI','MHL','MRT','MUS',
                'FSM','MNG','MAR','MOZ','MMR','NAM','NRU','NPL','NIC','NER','NGA',
                'OMN','PAK','PAN','PNG','PRY','PER','PHL','QAT','RWA','KNA','LCA',
                'VCT','WSM','STP','SAU','SEN','SYC','SLE','SGP','SLB','SOM','ZAF',
                'SSD','LKA','PSE','SDN','SUR','SYR','TJK','THA','TLS','TGO','TON',
                'TTO','TUN','TKM','UGA','ARE','TZA','URY','VUT','VEN','VNM','YEM',
                'ZMB','ZWE']

        elif region=='Commonwealth':
            clist=self._cw
        elif region=='Celac':
            clist=self._celac
        elif region=='Cedeao':
            clist=self._cedeao
        elif region=='Sadc':
            clist=self._sadc
        elif region=='Amu':
            clist=self._amu
        elif region=='Ceeac':
            clist=self._ceeac
        elif region=='Eac':
            clist=self._eac
        elif region=='Censad':
            clist=self._censad
        elif region=='Comesa':
            clist=self._comesa
        elif region=='Brics':
            clist=['BRA','RUS','IND','CHN','ZAF']
        else:
            clist=self._p_gs[self._p_gs['region_name']==region]['iso3'].to_list()

        return sorted(clist)

    def get_pandas(self):
        """Return the pandas object.

        This method retrieves the pandas object stored in the instance.

        Returns
        -------
        pandas.DataFrame
            The pandas object associated with the instance.
        """
        return self._p_gs


# ---------------------------------------------------------------------
# --- GeoCountryclass -------------------------------------------------
# ---------------------------------------------------------------------

class GeoCountry:
    """A class to handle geographical data for various countries.

    This class provides functionalities to manage and manipulate geographical data for different countries, including retrieving country-specific information, handling geometries, and accessing subregions and regions.

    Attributes
    ----------
    _country_info_dict : dict
        A dictionary mapping country ISO3 codes to their respective data source URLs.
    _source_dict : dict
        A dictionary mapping country ISO3 codes to their respective data sources and additional information.
    """

    # Assuming zip file here
    _country_info_dict: ClassVar[dict] = {'FRA':'https://raw.githubusercontent.com/coa-project/coadata/refs/heads/main/coacache/data.opendatasoft.com_3123822252',\
            #previously 'FRA':'https://data.opendatasoft.com/explore/dataset/georef-france-departement@public/download/?format=geojson&timezone=Europe/Berlin&lang=fr',\
                    #previously https://github.com/coa-project/coadata/raw/main/coastore/public.opendatasoft.com_912711563.zip',\
                    #'USA':'https://alicia.data.socrata.com/api/geospatial/jhnu-yfrj?method=export&format=Original',\
                    'USA':'https://github.com/coa-project/coadata/raw/main/coacache/alicia.data.socrata.com_3337537769.zip',\
                    'ITA':'https://raw.githubusercontent.com/openpolis/geojson-italy/master/geojson/limits_IT_provinces.geojson',\
                    'IND':'https://raw.githubusercontent.com/deldersveld/topojson/master/countries/india/india-states.json',\
                    'DEU':'https://github.com/jgehrcke/covid-19-germany-gae/raw/master/geodata/DE-counties.geojson',\
                    #'ESP':'https://public.opendatasoft.com/explore/dataset/provincias-espanolas/download/?format=shp&timezone=Europe/Berlin&lang=en',\
                    'ESP':'https://github.com/coa-project/coadata/raw/main/coacache/public.opendatasoft.com_598837822.zip',\
                    # missing some counties 'GBR':'https://opendata.arcgis.com/datasets/69dc11c7386943b4ad8893c45648b1e1_0.zip?geometry=%7B%22xmin%22%3A-44.36%2C%22ymin%22%3A51.099%2C%22xmax%22%3A39.487%2C%22ymax%22%3A59.78%2C%22type%22%3A%22extent%22%2C%22spatialReference%22%3A%7B%22wkid%22%3A4326%7D%7D&outSR=%7B%22latestWkid%22%3A27700%2C%22wkid%22%3A27700%7D',\
                    'GBR':'https://github.com/coa-project/coadata/raw/main/coastore/opendata.arcgis.com_3256063640',\
                    # previously (but broken) : https://opendata.arcgis.com/datasets/3a4fa2ce68f642e399b4de07643eeed3_0.geojson',\
                    'BEL':'https://github.com/coa-project/coadata/raw/main/coacache/public.opendatasoft.com_537867990.zip',\
# previously (but not all regions now) 'https://public.opendatasoft.com/explore/dataset/arrondissements-belges-2019/download/?format=shp&timezone=Europe/Berlin&lang=en',\
                    'PRT':'https://github.com/coa-project/coadata/raw/main/coastore/concelhos.zip',\
                    # (simplification of 'https://github.com/coa-project/coadata/raw/main'https://dados.gov.pt/en/datasets/r/59368d37-cbdb-426a-9472-5a04cf30fbe4',\
                    'MYS':'https://stacks.stanford.edu/file/druid:zd362bc5680/data.zip',\
                    'CHL':'http://geonode.meteochile.gob.cl/geoserver/wfs?format_options=charset%3AUTF-8&typename=geonode%3Adivision_comunal_geo_ide_1&outputFormat=SHAPE-ZIP&version=1.0.0&service=WFS&request=GetFeature',\
                    'EUR':'https://github.com/coa-project/coadata/raw/main/coastore/WHO_EUROsmall2.json',\
                    'GRC':'https://github.com/coa-project/coadata/raw/refs/heads/main/coastore/nomoiokxe.zip',\
                    # previously 'GRC':'https://geodata.gov.gr/dataset/6deb6a12-1a54-41b4-b53b-6b36068b8348/resource/3e571f7f-42a4-4b49-8db0-311695d72fa3/download/nomoiokxe.zip',\
                    # previously declared, but never read: the JPN branch fetched the
                    # dataofjapan file below directly, bypassing get_local_from_url
                    #'JPN':'https://raw.githubusercontent.com/piuccio/open-data-jp-prefectures-geojson/master/output/prefectures.geojson',\
                    'JPN':'https://raw.githubusercontent.com/dataofjapan/land/master/japan.geojson',\
                    # health zones ("zones de santé") of the Democratic Republic of the Congo,
                    # the geometry the INSP situation reports of the 2026 Ebola outbreak are indexed by
                    'COD':'https://raw.githubusercontent.com/INRB-UMIE/BDBV2026-Data/main/build/drc_health_zones.geojson',\
                    }

    _source_dict: ClassVar[dict] = {'FRA':{'Basics':_country_info_dict['FRA'],\
                    'Subregion Flags':'http://sticker-departement.com/',\
                    'Region Flags':'https://fr.wikipedia.org/w/index.php?title=R%C3%A9gion_fran%C3%A7aise&oldid=177269957',\
                    'Population':'https://github.com/coa-project/coadata/raw/main/coastore/www.insee.fr_3658796960',\
                    # previously (but sometimes broken : 'https://www.insee.fr/fr/statistiques/4989753?sommaire=4989761'
                    },\
                    'USA':{'Basics':_country_info_dict['USA'],\
                    'Subregion informations':'https://en.wikipedia.org/wiki/List_of_states_and_territories_of_the_United_States'},\
                    'ITA':{'Basics':_country_info_dict['ITA']},\
                    'IND':{'Basics':_country_info_dict['IND']},\
                    'DEU':{'Basics':_country_info_dict['DEU']},\
                    'ESP':{'Basics':_country_info_dict['ESP']},\
                    'GBR':{'Basics':_country_info_dict['GBR'],'Regions':'https://hub.arcgis.com/api/download/v1/items/cfdf077b80ce493e8ac7b8d030d50591/csv?redirect=true&layers=0'},\
                    'BEL':{'Basics':_country_info_dict['BEL']},\
                    'PRT':{'Basics':_country_info_dict['PRT']},\
                    #,'District':'https://raw.githubusercontent.com/JoaoFOliveira/portuguese-municipalities/master/municipalities.json'},\
                    'MYS':{'Basics':_country_info_dict['MYS']},\
                    'CHL':{'Basics':_country_info_dict['CHL']},\
                    'EUR':{'Basics':_country_info_dict['EUR']},\
                    'GRC':{'Basics':_country_info_dict['GRC']},\
                    'JPN':{'Basics':_country_info_dict['JPN']},\
                    'COD':{'Basics':_country_info_dict['COD'],\
                    'Population':'https://raw.githubusercontent.com/INRB-UMIE/BDBV2026-Data/main/build/long/worldpop__pop_count.csv'},\
                    }

    def __init__(self,country=None):
        """Initialize the class with country-specific data.

        Parameters
        ----------
        country : str, optional
            The country code for which to initialize data.
            If None, no country data is loaded. Supported country codes include:
            'FRA' for France, 'USA' for the United States, 'ITA' for Italy,
            'IND' for India, 'DEU' for Germany, 'ESP' for Spain, 'GBR' for the
            United Kingdom, 'BEL' for Belgium, 'PRT' for Portugal, 'MYS' for
            Malaysia, 'CHL' for Chile, 'EUR' for Europe, 'GRC' for Greece,
            'JPN' for Japan and 'COD' for the Democratic Republic of the Congo.

        Raises
        ------
        PyvoaError
            If the provided country code is not supported.

        Attributes
        ----------
        _country_data : GeoDataFrame
            A GeoDataFrame containing geographical
            and demographic data for the specified country.
        _country_data_region : str
            The region data for the country.
        _country_data_subregion : str
            The subregion data for the country.
        _municipality_region : str
            The municipality region data.
        _is_dense_geometry : bool
            Flag indicating if the geometry is dense.
        _is_exploded_geometry : bool
            Flag indicating if the geometry is exploded.
        _is_main_geometry : bool
            Flag indicating if the geometry is the main one.
        _list_translation : dict
            A dictionary mapping subregion codes to
            translation coordinates.
        _list_scale : dict
            A dictionary mapping subregion codes to scale factors.
        _list_center : dict
            A dictionary mapping subregion codes to center
            coordinates.
        """
        self._country=country
        if country is None:
            return

        if country not in self.get_list_countries():
            raise PyvoaError("Country "+str(country)+" not supported. Please see get_list_countries() and help. ")

        self._country_data_region=None
        self._country_data_subregion=None
        self._municipality_region=None
        self._is_dense_geometry=False
        self._is_exploded_geometry=False
        self._is_main_geometry=False

        url=self._country_info_dict[country]
        # country by country, adapt the read file informations

        # --- 'FRA' case ---------------------------------------------------------------------------------------
        if self._country=='FRA':
            #self._country_data = gpd.read_file('zip://'+get_local_from_url(url,0,'.zip'))

            # avoid "Skipping field geo_point_2d: unsupported OGR type: 3" warning
            if get_verbose_mode() < 2:
                sys.stderr = io.StringIO()
            self._country_data = gpd.read_file(get_local_from_url(url,0))
            if get_verbose_mode() < 2:
                sys.stderr = sys.__stderr__

            # adding a flag for subregion (departements)
            self._country_data['flag_subregion']=self._source_dict['FRA']['Subregion Flags']+'img/dept/sticker_plaque_immat_'+\
                self._country_data['dep_code']+'_'+\
                [n.lower() for n in self._country_data['dep_name']]+'_moto.png' # picture of a sticker for motobikes, not so bad...

            # Reading information to get region flags and correct names of regions
            with open(get_local_from_url(self._source_dict['FRA']['Region Flags'],0), 'r', encoding="utf8") as f_reg_flag:
                content_reg_flag = f_reg_flag.read()
            soup_reg_flag = bs4.BeautifulSoup(content_reg_flag,'lxml')
            for img in soup_reg_flag.find_all('img'):  # need to convert <img tags to pyvoa content for pandas_read
                src=img.get('src')
                if src[0] == '/':
                    src='http:'+src
                img.replace_with(src)

            tabs_reg_flag=pd.read_html(io.StringIO(str(soup_reg_flag))) # pandas read the modified html
            metropole=tabs_reg_flag[5][["Logo","Dénomination","Code INSEE[5]"]]  # getting 5th table, and only usefull columns
            ultramarin=tabs_reg_flag[6][["Logo","Dénomination","Code INSEE[5]"]] # getting 6th table
            p_reg_flag=pd.concat([metropole,ultramarin]).rename(columns={"Code INSEE[5]":"code_region",\
                                                                        "Logo":"flag_region",\
                                                                        "Dénomination":"name_region"})

            p_reg_flag=p_reg_flag[pd.notnull(p_reg_flag["code_region"])]  # select only valid rows
            p_reg_flag["name_region"]=[ n.split('[')[0] for n in p_reg_flag["name_region"] ] # remove footnote [k] index from wikipedia
            p_reg_flag["code_region"]=[ str(int(c)).zfill(2) for c in p_reg_flag["code_region"] ] # convert to str for merge the code, adding 1 leading 0 if needed

            self._country_data=self._country_data.merge(p_reg_flag,how='left',\
                    left_on='reg_code',right_on='code_region') # merging with flag and correct names
            # standardize name for region, subregion
            self._country_data.rename(columns={\
                'dep_code':'code_subregion',\
                'dep_name':'name_subregion',\
                #'nom_chf':'town_subregion',\
                },inplace=True)

            # adding population information (departements)
            pop_fra = pd.read_html(get_local_from_url(self._source_dict['FRA']['Population']))[0]
            pop_fra['population_subregion']=pop_fra['Population municipale'].str.replace(r"[ \xa0]","",regex=True).astype(int)
            # En l'absence de Mayotte dans ce document, car le recensement n'a pas eu lieu en phase, ajout à la main
            # En référence à la page pour Mayotte : https://www.insee.fr/fr/statistiques/3291775?sommaire=2120838
            mayotte_df=pd.DataFrame([{'Code département':'976','population_subregion':256518}])
            pop_fra=pd.concat([pop_fra,mayotte_df])
            #pop_fra=pop_fra.append(mayotte_df)
            # Pour les collectivités d'Outremer : https://www.insee.fr/fr/statistiques/4989739?sommaire=4989761
            com_df=pd.DataFrame([{'Code département':'980','population_subregion':(5985+10124+34065+281674+12067)}])
            pop_fra=pd.concat([pop_fra,com_df]).reset_index()
            #pop_fra=pop_fra.append(com_df).reset_index()
            geo_com=self._country_data[self._country_data.code_subregion.isin(['975','977','978','986','987'])][['geometry']] # resp. Saint-Pierre-et-Miquelon, Saint-Barthélemy, Saint-Martin, Wallis et Futuna, Polynésie française
            geo_com['smthing']=0
            geo_com=geo_com.dissolve(by='smthing')['geometry']
            self._country_data=pd.concat([self._country_data,\
            pd.DataFrame([{'code_subregion':'980','name_subregion':'Collectivités d\'outre-mer','code_region':'09','name_region':'Collectivités d\'outre-mer','geometry':geo_com.values[0]}])],ignore_index=True)
            #self._country_data=self._country_data.append(
            #    pd.DataFrame([{'code_subregion':'980','name_subregion':'Collectivités d\'outre-mer','code_region':'09','name_region':'Collectivités d\'outre-mer','geometry':geo_com.values[0]}])).reset_index()
            # Merging
            #self._country_data=self._country_data.append(
            #    pd.DataFrame([{'code_subregion':'980','name_subregion':'Collectivités d\'outre-mer','code_region':'09','name_region':'Collectivités d\'outre-mer','geometry':geo_com.values[0]}])).reset_index()
            # Merging
            self._country_data=self._country_data.merge(pop_fra,left_on='code_subregion',right_on='Code département')
            self._country_data=self._country_data[['geometry','code_subregion','name_subregion','flag_subregion','code_region','name_region','population_subregion']]
            #if needed, define translation for dense geometry
            self._list_translation={'971':(63,23),   # Guadeloupe
                     '972':(63,23), # Martinique
                     '973':(50,35), # Guyane
                     '974':(-51,60), # Réunion
                     '976':(-38,51.5)}  # Mayotte

        # --- 'USA' case ---------------------------------------------------------------------------------------
        elif self._country == 'USA':
            self._country_data = gpd.read_file('zip://'+get_local_from_url(url,0,'.zip')) # under the hypothesis this is a zip file
            self._country_data.rename(columns={\
                'STATE_NAME':'name_subregion',\
                'STATE_ABBR':'code_subregion',\
                'SUB_REGION':'name_region'},\
                inplace=True)
            def abbreviate(s):
                """Build a short code for a US census region name.

                One word gives its first three letters ('Pacific' -> 'PAC'), two words
                the initial of the first plus two letters of the second ('New England'
                -> 'NEN'), and more words their initials ('West North Central' ->
                'WNC'). The upstream file ships no code for these regions.
                """
                words = s.split()
                if len(words) == 1:
                    return s[:3].upper()                          # e.g. "Pacific"           → "PAC"
                elif len(words) == 2:
                    return (words[0][0] + words[1][:2]).upper()   # e.g. "New England"       → "NEN"
                else:
                    return ''.join(w[0] for w in words).upper()   # e.g. "West North Central" → "WNC"
            self._country_data['code_region'] = [abbreviate(s) for s in self._country_data['name_region']]
            self._country_data.drop(['DRAWSEQ','STATE_FIPS'],axis=1,inplace=True)

            # Adding informations from wikipedia
            with open(get_local_from_url(self._source_dict['USA']['Subregion informations'],0), 'r', encoding='utf-8') as f_us:
                content_us = f_us.read()
            soup_us = bs4.BeautifulSoup(content_us,'lxml')
            for img in soup_us.find_all('img'):  # need to convert <img tags to pyvoa content for pandas_read
                src=img.get('src')
                if src[0] == '/':
                    src='http:'+src
                img.replace_with(src)

            h_us=pd.read_html(io.StringIO(str(soup_us))) # pandas read the modified html
            h_us=h_us[1][h_us[1].columns[[0,1,2,5,7]]]
            h_us.columns=['flag_subregion','code_subregion','town_subregion','population_subregion','area_subregion']
            h_us['flag_subregion'] = [ h.split('\xa0')[0] for h in h_us['flag_subregion'] ]
            self._country_data=self._country_data.merge(h_us,how='left',on='code_subregion')
            # the District of Columbia is not a state, hence not in that table:
            # its 2020 census figures, as the states' are (US Census Bureau,
            # population on April 1, 2020; total area in km², as the table's)
            dc = self._country_data['code_subregion'] == 'DC'
            self._country_data.loc[dc, ['town_subregion', 'population_subregion', 'area_subregion']] = \
                ['Washington', 689545., 177.]

            # the states file has no territory, while jhu-usa and covidtracking report
            # them; they get a census region of their own, which the file does not have
            self._country_data = _append_empty_geometries(self._country_data, [
                {'name_subregion': name, 'code_subregion': code,
                 'name_region': 'Territories', 'code_region': 'TER'}
                for name, code in [('Puerto Rico', 'PR'), ('Guam', 'GU'),
                                   ('Virgin Islands', 'VI'),
                                   ('Northern Mariana Islands', 'MP'),
                                   ('American Samoa', 'AS')]])

            # if needed, define some variable for dense / main geometry
            self._list_translation={"AK":(40,-40),"HI":(60,0)}
            self._list_scale={"AK":0.4,"HI":1}
            self._list_center={"AK":(-120,25),"HI":(-130,25)}

        # --- 'ITA' case ---------------------------------------------------------------------------------------
        elif self._country == 'ITA':
            self._country_data = gpd.read_file(get_local_from_url(url,0)) # this is a geojson file
            self._country_data.rename(columns={\
                'prov_name':'name_subregion',\
                'prov_acr':'code_subregion',\
                'reg_name':'name_region',\
                'reg_istat_code':'code_region',\
                },
                inplace=True)
            self._country_data['name_region'] = self._country_data['name_region'].replace({
            'Valle d\'Aosta/Vallée d\'Aoste':'Valle d\'Aosta',
            'Trentino-Alto Adige/Südtirol':'Trentino-Alto Adige', 'Friuli-Venezia Giulia':'Friuli Venezia Giulia'})
            self._country_data.drop(['prov_istat_code_num','reg_istat_code_num','prov_istat_code'],axis=1,inplace=True)

        # --- 'IND' case ---------------------------------------------------------------------------------------
        elif self._country == 'IND':
            self._country_data = gpd.read_file(get_local_from_url(url,0)) # this is a geojson file
            self._country_data.rename(columns={\
                'NAME_1':'name_subregion',\
                'VARNAME_1':'variationname',\
                'HASC_1':'code_subregion',\
                },
                inplace=True)
            self._country_data['name_subregion']= self._country_data['name_subregion'].replace('Orissa','Odisha')
            # Dadra and Nagar Haveli and Daman and Diu were merged into a single union
            # territory in 2020 (ISO 3166-2 IN-DH), the name covid19india reports them under
            dnhdd = self._country_data['code_subregion'].isin(['IN.DN', 'IN.DD'])
            merged = self._country_data[dnhdd].iloc[[0]].copy()
            merged['name_subregion'] = 'Dadra and Nagar Haveli and Daman and Diu'
            merged['code_subregion'] = 'IN.DH'
            merged['variationname'] = ''
            merged['geometry'] = [self._country_data[dnhdd].geometry.union_all()]
            self._country_data = gpd.GeoDataFrame(pd.concat([self._country_data[~dnhdd], merged], ignore_index=True),
                                                  geometry='geometry', crs=self._country_data.crs)
            # Lakshadweep has no geometry in the file
            self._country_data = _append_empty_geometries(self._country_data, [
                {'name_subregion': 'Lakshadweep', 'code_subregion': 'IN.LD', 'variationname': ''}])
            variationname=self._country_data['variationname'].to_list()
            name_subregion=self._country_data['name_subregion'].to_list()
            alllocationvariation=[ i+'|'+j if j != '' else i for i,j in zip(name_subregion,variationname)]
            self._country_data['variation_name_subregion'] = self._country_data['name_subregion'].\
                    replace(name_subregion,alllocationvariation)
            self._country_data['name_region'] = self._country_data['name_subregion']
            self._country_data['code_region'] = self._country_data['code_subregion']
            self._country_data.drop(['ISO','NAME_0','ID_1','TYPE_1','ENGTYPE_1','id'],axis=1,inplace=True)

        # --- 'DEU' case ---------------------------------------------------------------------------------------
        elif self._country == 'DEU':
            self._country_data = gpd.read_file(get_local_from_url(url,0)) # this is a geojson file
            self._country_data.rename(columns={\
                'GEN':'name_subregion',\
                'AGS':'code_subregion',\
                },
                inplace=True)
            # one row per AGS code, and a unique name for every county
            self._country_data = _merge_deu_counties(self._country_data)
            # See https://www.ioer-monitor.de/en/methodology/glossary/o/official-municipality-key-ags/ for decoding information of region code
            self._country_data['code_region'] = (self._country_data.code_subregion.astype(int)//1000).astype(str).str.zfill(2)
            h_deu=pd.read_html(get_local_from_url('https://de.zxc.wiki/wiki/Amtlicher_Gemeindeschl%C3%BCssel',0))[3]
            h_deu['id']=h_deu['#'].str.slice(stop=2)
            h_deu['name_region']=h_deu['country']
            self._country_data=self._country_data.merge(h_deu,how='left',left_on='code_region',right_on='id')
            self._country_data=gpd.GeoDataFrame(self._country_data[['name_subregion','code_subregion','name_region','code_region','geometry']],
                                                geometry='geometry')

        # --- 'ESP' case ---------------------------------------------------------------------------------------
        elif self._country == 'ESP':
            self._country_data = gpd.read_file('zip://'+get_local_from_url(url,0,'.zip'),encoding='utf-8') # this is shapefile file
            self._country_data.rename(columns={\
                'ccaa':'name_region',\
                'cod_ccaa':'code_region',\
                'provincia':'name_subregion',\
                'codigo':'code_subregion'},inplace=True)
            self._country_data.drop(['texto'],axis=1,inplace=True)
            self._country_data.loc[self._country_data['code_subregion']=='15','name_subregion']='La Coruña' # for naming homogeneity

        # --- 'GBR' case ---------------------------------------------------------------------------------------
        elif self._country == 'GBR':
            self._country_data = gpd.read_file(get_local_from_url(url,0))
            reg_england=pd.read_csv(get_local_from_url(self._source_dict['GBR']['Regions'],0))
            reg_adding_dict={
                'E07000245':('E12000006','East of England'), # West Suffolk in East of England
                'E07000244':('E12000006','East of England'), # East Suffolk in East of England
                'E06000059':('E12000009','South West'), # Dorset in South West
                'E06000058':('E12000009','South West'), # Bournemouth, Christchurch and Poole in South West
                'E07000246':('E12000009','South West'), # Somerset West and Taunton in South West
            }
            for k,v in reg_adding_dict.items():
                reg_england=pd.concat([reg_england,pd.DataFrame.from_records([{'LAD18CD':k,'RGN18CD':v[0],'RGN18NM':v[1]}])],ignore_index=True)

            self._country_data=self._country_data.merge(reg_england,how='left',left_on='lad19cd',right_on='LAD18CD')
            self._country_data.rename(columns={\
                'lad19nm':'name_subregion',\
                'lad19cd':'code_subregion',\
                'RGN18CD':'code_region',\
                'RGN18NM':'name_region',\
                },inplace=True)
            self._country_data.loc[self._country_data.code_region.isnull(),'code_region'] = \
                self._country_data[self._country_data.code_region.isnull()].code_subregion.str.slice(stop=1)
            dict_region={\
                'E':'England',\
                'W':'Wales',\
                'S':'Scotland',\
                'N':'Northern Ireland'\
                }
            self._country_data.loc[self._country_data.code_region.isin(list(dict_region.keys())),'name_region'] = \
                [dict_region[x] for x in self._country_data.code_region if x in list(dict_region.keys())]
            self._country_data=self._country_data[['name_subregion','code_subregion','geometry','code_region','name_region']]
            # modifying projection
            self._country_data['geometry']=self._country_data.geometry.to_crs('epsg:4326')
        # --- 'BEL' case --------------------------------------------------------------------------------------------
        elif self._country == 'BEL':
            self._country_data = gpd.read_file('zip://'+get_local_from_url(url,0,'.zip'),encoding='utf-8') # this is shapefile file
            self._country_data = self._country_data.where(pd.notnull(self._country_data), None) # to solve the issue https://github.com/geopandas/geopandas/issues/2783
            self._country_data.rename(columns={\
                'nom_arrondi':'name_subregion',\
                'niscode':'code_subregion',\
                'prov_code':'code_region'},inplace=True)
            p=[]

            for index,row in self._country_data.iterrows():
                if isinstance(row.prov_name_n,str) and row.prov_name_n is not None:
                    p0=row.prov_name_n
                elif isinstance(row.prov_name_f,str) and row.prov_name_f is not None:
                    p0=row.prov_name_f
                else:
                    p0=row.region
                p0=str(p0).title().replace(' ','').replace('(Le)','').replace('(La)','').replace('-','')
                if p0=='RégionDeBruxellesCapitale':
                    p0='Brussels'
                if p0=='Henegouwen':
                    p0='Hainaut'
                p.append(p0)
            self._country_data['name_region']=p
            self._country_data.loc[self._country_data.code_region.isnull(),'code_region']='00000'
            self._country_data=self._country_data[['name_subregion','code_subregion','name_region','code_region','geometry']]
            self._country_data['geometry']=self._country_data.geometry.to_crs('epsg:4326')
        # --- 'PRT' case --------------------------------------------------------------------------------------------
        elif self._country == 'PRT':
            self._country_data = gpd.read_file('zip://'+get_local_from_url(url,0,'.zip'),encoding='utf-8')
            #self._district=pd.read_json(self._source_dict['PRT']['District'])[['name','district']].dropna()

            self._country_data.rename(columns={\
                'NAME_2':'name_subregion',\
                'NAME_1':'name_region',\
                'HASC_2':'code_subregion'},inplace=True)
            self._country_data['code_region']=self._country_data.code_subregion.str.slice(stop=5)
            self._country_data=self._country_data[['name_subregion','code_subregion','name_region','code_region','geometry']]
        # --- 'MYS' case --------------------------------------------------------------------------------------------
        elif self._country == 'MYS':
            self._country_data = gpd.read_file('zip://'+get_local_from_url(url,0,'.zip')).dissolve(by='nam').reset_index()
            self._country_data['name_subregion']=[n.title() for n in self._country_data.nam]
            self._country_data['code_subregion']=self._country_data.name_subregion
            self._country_data['code_region']='MYS'
            self._country_data['name_region']='Malaysia'
            self._country_data['code_subregion']=self._country_data.code_subregion
            # to help the join procedure with current covid data, some translation
            dict_subregion={\
                'Wilayah Persekutuan Labuan':'W.P. Labuan',\
                'Wilayah Persekutuan':'W.P. Kuala Lumpur',\
                }
            self._country_data.loc[self._country_data.code_subregion.isin(list(dict_subregion.keys())),'code_subregion'] = \
                [dict_subregion[x] for x in self._country_data.code_subregion if x in list(dict_subregion.keys())]
            self._country_data=self._country_data[['name_subregion','code_subregion','name_region','code_region','geometry']]
        # --- 'CHL' case --------------------------------------------------------------------------------------------
        elif self._country == 'CHL':
            self._country_data = gpd.read_file('zip://'+get_local_from_url(url,0,'.zip'),encoding='utf-8')
            self._country_data.rename(columns={\
                'NOM_REG':'name_region',\
                'NOM_COM':'name_subregion'},inplace=True)
            # to help the join procedure with current covid data, some translation
            self._country_data['name_subregion'] = self._country_data['name_subregion'].replace({
                'Marchigüe':'Marchihue',
                "O'Higgins":'Ohiggins',
                'Paihuano':'Paiguano'
                })
            # The COD_COMUNA field of the shapefile is four characters wide, so the five
            # digit CUT codes of the regions numbered 10 and above lost their last digit:
            # the nine comunas of the Llanquihue province all read 1010 instead of 10101
            # to 10109, which made code_subregion far from unique. The code is therefore
            # resolved from the comuna name through the CUT table shipped in zenodo geo.
            cut=pd.read_csv(get_local_from_url('https://zenodo.org/records/23047588/files/chl_comuna_codes.csv?content'),dtype=str)
            cut=dict(zip(cut.name_subregion.map(tostdstring),cut.code_subregion,strict=True))
            # 'Zona sin demarcar', the undelimited Campo de Hielo Sur, is no comuna and
            # has no CUT code; it keeps the '00000' the truncated field gave it.
            self._country_data['code_subregion']=[cut.get(tostdstring(n),'00000') for n in self._country_data.name_subregion]
            self._country_data['code_region']=self._country_data.code_subregion.str.slice(stop=2)
            # the shapefile predates the 2018 split of Ñuble out of the Bío-Bío region,
            # which the CUT codes above do take into account
            self._country_data.loc[self._country_data.code_region=='16','name_region']='Región de Ñuble'
            self._country_data=self._country_data[['name_subregion','code_subregion','name_region','code_region','geometry']]
            # the Antártica comuna (12202), the Chilean Antarctic claim, is not in the
            # shapefile, though minciencia reports its cases (the O'Higgins base, 2020)
            self._country_data = _append_empty_geometries(self._country_data, [
                {'name_subregion': 'Antártica', 'code_subregion': '12202',
                 'name_region': 'Región de Magallanes y Antártica Chilena', 'code_region': '12'}])

        # --- 'EUR' case, which is a pseudo country for Europe ---------------------------------------------------------
        elif self._country == 'EUR':
            self._country_data=gpd.read_file(get_local_from_url(url,0))
            self._country_data.rename(columns={\
                'UID':'code_subregion',\
                'RegionName':'name_subregion',\
                'ADM0_ISO3':'code_region',\
                'ADM0_NAME':'name_region',\
                'Population':'population_subregion'},inplace=True)
            self._country_data=self._country_data[['name_subregion','code_subregion','population_subregion','name_region','code_region','geometry']]
            self._country_data.loc[self._country_data.geometry.is_empty,'geometry']=None
            # self._country_data=self._country_data[self._country_data.geometry!=None] to remove subregion without geometry

        # --- 'GRC' case ------------------------------------------------------------------------------------------------
        elif self._country == 'GRC':
            self._country_data=gpd.read_file('zip://'+get_local_from_url(url,0,'.zip')+'!nomoi_okxe',encoding='ISO-8859-7')
            self._country_data.rename(columns={\
                'POP':'population_subregion'},inplace=True)
            self._country_data['name_subregion']=self._country_data.NAME_GR.astype(str).str.slice(start=3)
            self._country_data['code_subregion']=self._country_data.PARENT.astype(str).str.slice(stop=2)
            self._country_data['name_region']=self._country_data['name_subregion']
            self._country_data['code_region']=self._country_data['code_subregion'] # no region info
            self._country_data=self._country_data[['name_subregion','code_subregion','population_subregion','name_region','code_region','geometry']]
            self._country_data=self._country_data.to_crs(epsg=4326)
            # Merge region to fit with the CSV epidemiological data
            ath=['ΔΥΤΙΚΗΣ ΑΤΤΙΚΗΣ', 'ΑΝΑΤΟΛΙΚΗΣ ΑΤΤΙΚΗΣ', 'ΠΕΙΡΑΙΩΣ ΚΑΙ ΝΗΣΩΝ','ΑΘΗΝΩΝ']
            self._country_data.loc[(self._country_data.name_subregion=='ΑΘΗΝΩΝ'),['geometry','population_subregion']]=\
                    self._country_data.loc[self._country_data.name_subregion.isin(ath)].dissolve(aggfunc='sum')[['geometry','population_subregion']].values
            self._country_data = self._country_data.loc[~self._country_data.name_subregion.isin(ath[:-1])]
            changename={'Ο ΟΡΟΣ':'ΑΓΙΟ ΟΡΟΣ','ΑΘΗΝΩΝ':'ΑΤΤΙΚΗΣ'}
            self._country_data.replace({'name_subregion':changename}, inplace=True)
            self._country_data.replace({'name_region':changename}, inplace=True)

        #--- 'JPN' case ----------------------------------------------------------------------------------------
        elif self._country == 'JPN':
            self._country_data = gpd.read_file(get_local_from_url(url,0)) # this is a geojson file
            np_name_subregion_jpn = np.array(['Hokkaido', 'Aomori', 'Iwate', 'Miyagi', 'Akita',\
                                              'Yamagata', 'Fukushima', 'Ibaraki', 'Tochigi',\
                                              'Gunma', 'Saitama','Chiba', 'Tokyo', 'Kanagawa',\
                                              'Niigata', 'Toyama', 'Ishikawa', 'Fukui','Yamanashi',\
                                              'Nagano', 'Gifu', 'Shizuoka', 'Aichi', 'Mie', 'Shiga',\
                                              'Kyoto', 'Osaka', 'Hyogo', 'Nara', 'Wakayama', 'Tottori',\
                                              'Shimane','Okayama', 'Hiroshima', 'Yamaguchi', 'Tokushima',\
                                              'Kagawa', 'Ehime','Kochi', 'Fukuoka', 'Saga', 'Nagasaki',\
                                              'Kumamoto', 'Oita', 'Miyazaki','Kagoshima', 'Okinawa'])
            np_town_subregion_jpn = np.array(['Sapporo','Aomori','Morioka','Sendai','Akita',\
                                              'Yamagata','Fukushima','Mito','Utsunomiya','Maebashi',\
                                              'Saitama','Chiba','Shinjuku','Yokohama','Niigata','Toyama',\
                                              'Kanazawa','Fukui','Kofu','Nagano','Gifu','Shizuoka',\
                                              'Nagoya','Tsu','Otsu','Kyoto','Osaka','Kobe','Nara','Wakayama','Tottori',\
                                              'Matsue','Okayama','Hiroshima','Yamaguchi','Tokushima','Takamatsu',\
                                              'Matsuyama','Kochi','Fukuoka','Saga','Nagasaki','Kumamoto','Oita',\
                                              'Miyazaki','Kagoshima','Naha'])
            np_name_region_jpn = np.array(['Hokkaido']+ 6*['Tohoku'] + 7*['Kanto'] + 9*['Chubu'] + 5*['Chugoku'] + 4*['Shikoku'] + 7*['Kansai'] + 8*['Kyushu'])
            # np_code_region_jpn = np.array(['Hokkaido']+ 6*['Tohoku'] + 7*['Kanto'] + 9*['Chubu'] + 5*['Chugoku'] + 4*['Shikoku'] + 7*['Kansai'] + 8*['Kyushu'])
            np_code_subregion_jpn =np.arange(1,48)
            np_population_subregion_jpn = np.array([5224614,1237984,1210534,2301996,959502, 1068027,
                                        1833152,2867009,1933146,1939110,7344765,6284480,14047594,
                                        9237337,2201272,1034814,1132852,766863,809974,2048011, 1978742,3633202,7542415,1770254,1413610,2578087,
                                        8837685, 5465002, 1324473, 922584, 553407, 671126, 1888432, 2799702, 1342059,719559, 950244, 1344841, 691527, 5135214,
                                        811442, 1312317, 1738301, 1123852, 1069576, 1588256, 1467480])
            np_area_subregion_jpn =np.array([83457.00,9644.55,15278.89,7285.77, 11636.28, 9323.46, 13782.76,  6095.72,
                                 6408.28,6362.33, 3798.08, 5156.61, 2188.67, 2415.86, 12583.83, 4247.61,4185.67, 4189.88,
                                 4465.37,  13562.23, 10621.17, 7780.50,  5165.12, 5777.31, 4017.36, 4613.21, 1899.28, 8396.16, 3691.09, 4726.29, 3507.28, 6707.96, 7113.23, 8479.70
                                 ,6114.09, 4146.74, 1876.55, 5678.33, 7105.16, 4978.51, 2439.65, 4105.47, 7404.79, 6339.74, 7735.99, 9188.82, 2276.49])
            np_flag_subregion_jpn = np.array(
                            ['https://upload.wikimedia.org/wikipedia/commons/2/22/Flag_of_Hokkaido_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/3/30/Flag_of_Aomori_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/a/a9/Flag_of_Iwate_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/c/c7/Flag_of_Miyagi_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/8/84/Flag_of_Akita_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/a/a1/Flag_of_Yamagata_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/4/4b/Flag_of_Fukushima_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/a/a8/Flag_of_Ibaraki_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/d/d5/Flag_of_Tochigi_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/b/ba/Flag_of_Gunma_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/c/cd/Flag_of_Saitama_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/0/0a/Flag_of_Chiba_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/1/15/Flag_of_Tokyo_Metropolis.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/a/a7/Flag_of_Kanagawa_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/c/cb/Flag_of_Niigata_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/1/1d/Flag_of_Toyama_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/6/6a/Flag_of_Ishikawa_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/5/56/Flag_of_Fukui_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/0/00/Flag_of_Yamanashi_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/f/f0/Flag_of_Nagano_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/3/3e/Flag_of_Gifu_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/9/92/Flag_of_Shizuoka_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/0/02/Flag_of_Aichi_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/8/8c/Flag_of_Mie_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/9/99/Flag_of_Shiga_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/0/06/Flag_of_Kyoto_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/5/5a/Flag_of_Osaka_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/7/74/Flag_of_Hyogo_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/0/00/Flag_of_Nara_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/6/6e/Flag_of_Wakayama_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/1/1c/Flag_of_Tottori_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/e/e8/Flag_of_Shimane_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/3/33/Flag_of_Okayama_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/e/ed/Flag_of_Hiroshima_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/b/b9/Flag_of_Yamaguchi_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/a/ac/Flag_of_Tokushima_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/2/29/Flag_of_Kagawa_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/2/2d/Flag_of_Ehime_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/5/50/Flag_of_Kochi_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/7/71/Flag_of_Fukuoka_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/1/18/Flag_of_Saga_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/6/65/Flag_of_Nagasaki_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/f/f7/Flag_of_Kumamoto_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/c/c8/Flag_of_Oita_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/0/0b/Flag_of_Miyazaki_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/c/c5/Flag_of_Kagoshima_Prefecture.svg',
                             'https://upload.wikimedia.org/wikipedia/commons/2/2f/Flag_of_Okinawa_Prefecture.svg'], dtype = object)
            dic_japan = {'name_subregion' : np_name_subregion_jpn,'code_region' : np_name_region_jpn, 'name_region': np_name_region_jpn,\
                         'code_subregion' : np_code_subregion_jpn, 'flag_subregion' : np_flag_subregion_jpn, 'town_subregion' : np_town_subregion_jpn,\
                         'population_subregion' : np_population_subregion_jpn, 'area_subregion' : np_area_subregion_jpn }
            df_japan = pd.DataFrame(data = dic_japan)
            df_japan.index = np.arange(1,48)
            self._country_data = self._country_data.rename(columns = {"id" : "code_subregion"})
            df_final_japan = pd.merge(df_japan,self._country_data, on = ['code_subregion'])
            df_final_japan.drop(columns = ['nam', 'nam_ja'], inplace = True)
            self._country_data = gpd.GeoDataFrame(df_final_japan)
            #code_subregion as to be str to be able to be merged ...
            self._country_data['code_subregion']=self._country_data['code_subregion'].astype(str)

        # --- 'COD' case ---------------------------------------------------------------------------------------
        elif self._country == 'COD':
            # health zones ("zones de santé") of the Democratic Republic of the Congo.
            # The geojson also carries all the epidemiological and contextual data of the
            # source repository as nested properties, which are dropped here : only the
            # geography is the business of this class.
            self._country_data = gpd.read_file(get_local_from_url(url,0)) # this is a geojson file
            self._country_data.rename(columns={\
                'nom':'name_subregion',\
                'zscode':'code_subregion',\
                'province':'name_region',\
                },
                inplace=True)

            # the geojson gives no code for the provinces, but they all are
            # resolved by their ISO 3166-2:CD code through pycountry
            cd_subdivisions={tostdstring(sub.name):sub.code \
                    for sub in pc.subdivisions.get(country_code='CD')}
            self._country_data['code_region']=[cd_subdivisions.get(tostdstring(p),p) \
                    for p in self._country_data['name_region']]

            self._country_data=self._country_data[['name_subregion','code_subregion',\
                    'name_region','code_region','geometry']]

            # WorldPop count, given for every health zone of the country
            pop_cod=pd.read_csv(get_local_from_url(self._source_dict['COD']['Population'],0),\
                    header=None,names=['name_subregion','population_subregion'])
            self._country_data=self._country_data.merge(pop_cod,how='left',on='name_subregion')

    # def get_region_from_municipality(self,lname):
    #     """  Return region list from a municipality list
    #     """
    #     if not isinstance(lname, list):
    #         lname=[lname]
    #     return self._municipality_region.loc[self._municipality_region.name.isin(lname)]['district'].to_list()

    def set_dense_geometry(self):
        """Draw the subregions and regions of the current country densely.

        The overseas parts of a country are translated and scaled to sit beside the
        mainland instead of at their true coordinates, so that the whole country
        fits one readable map. Only France and the USA have such a geometry.

        Raises
        ------
        PyvoaError
            If the main or the exploded geometry has already been chosen, or if the
            current country has no dense geometry.

        Notes
        -----
        The three geometries -- dense, exploded, main -- exclude one another, and
        the choice cannot be undone: build a new GeoCountry to start over.
        """
        if self.is_dense_geometry():
            return

        if self.is_main_geometry():
            raise PyvoaError("You already set the main geometry. Cannot set the dense geometry now.")

        if self.is_exploded_geometry():
            raise PyvoaError("You already set the exploded geometry. Cannot set the dense geometry now.")

        if self.get_country() == 'FRA':
            #.drop(['id_geofla','code_reg','nom_reg','x_chf_lieu','y_chf_lieu','x_centroid','y_centroid','Code département','Nom du département','Population municipale'],axis=1,inplace=True) # removing some column without interest
            # moving artificially (if needed) outre-mer area to be near to metropole for map representations

            tmp = []
            for index, poi in self._country_data.iterrows():
                x=0
                y=0
                w=self._country_data.loc[index,"code_subregion"]
                if w in self._list_translation:
                    x=self._list_translation[w][0]
                    y=self._list_translation[w][1]
                g = sa.translate(self._country_data.loc[index, 'geometry'], xoff=x, yoff=y)
                tmp.append(g)
            self._country_data['geometry']=tmp

            # Remove COM with dense geometry true, too many islands to manage
            #self._country_data=self._country_data[self._country_data.code_subregion!='980']
            self._country_data[self._country_data.code_subregion=='980']
            comdensedata = pack_polygons_grid_by_area(self._country_data[self._country_data.code_subregion=='980'].explode(), gap=0.05, x=-11,y=37,ascending=True)
            self._country_data.loc[self._country_data.code_subregion=='980','geometry'] = sg.MultiPolygon(comdensedata.geometry.values)

        elif self.get_country() == 'USA':
            tmp = []
            for index, poi in self._country_data.iterrows():
                x=0
                y=0
                w=self._country_data.loc[index,"code_subregion"]
                if w in self._list_translation:
                    x=self._list_translation[w][0]
                    y=self._list_translation[w][1]
                    g=sa.scale(sa.translate(self._country_data.loc[index, 'geometry'],xoff=x,yoff=y),\
                                            xfact=self._list_scale[w],yfact=self._list_scale[w],origin=self._list_center[w])
                else:
                    g=self._country_data.loc[index, 'geometry']

                tmp.append(g)
            self._country_data['geometry']=tmp
        else:
            raise PyvoaError("The current country does not have dense geometry support.")

        self._country_data_region = None
        self._country_data_subregion = None
        self._is_dense_geometry = True
        self._is_main_geometry = False

    def set_exploded_geometry(self):
        """Draw the current country densely, and blow up its crowded part.

        Adds to :meth:`set_dense_geometry` a second displacement, of the subregions
        too small and too tightly packed to be readable at the scale of the country
        -- the Paris region, for France, which is the only country this applies to.

        Raises
        ------
        PyvoaError
            If the main or the dense geometry has already been chosen.

        Notes
        -----
        The three geometries -- dense, exploded, main -- exclude one another, and
        the choice cannot be undone: build a new GeoCountry to start over.
        """
        if self.is_main_geometry():
            raise PyvoaError("You already set the main geometry. Cannot set the exploded geometry now.")

        if self.is_dense_geometry():
            raise PyvoaError("You already set the dense geometry. Cannot set the exploded geometry now.")

        if self.is_exploded_geometry():
            return

        self.set_dense_geometry()

        if self.get_country() == 'FRA':
            # Add Ile de France zoom
            idf_translation=(-6.5,-5)
            idf_scale=3
            idf_center=(-1.5,43)
            tmp = []
            for index, poi in self._country_data.iterrows():
                g=self._country_data.loc[index, 'geometry']
                if self._country_data.loc[index,'code_subregion'] in ['75','91','92','93','94','95','77','78']:
                    g2=sa.scale(sa.translate(g,xoff=idf_translation[0],yoff=idf_translation[1]),\
                                            xfact=idf_scale,yfact=idf_scale,origin=idf_center)
                    g=g2 # so.unary_union([g,g2]) # uncomment if you want a copy
                tmp.append(g)
            self._country_data['geometry']=tmp

        self._is_dense_geometry = False
        self._is_main_geometry = False
        self._is_exploded_geometry = True

    def set_main_geometry(self):
        """Draw the mainland of the current country only.

        Drops the overseas subregions from the geography rather than moving them,
        which :meth:`set_dense_geometry` does. Only France and the USA have such a
        geometry.

        Raises
        ------
        PyvoaError
            If the dense or the exploded geometry has already been chosen, or if the
            current country has no main geometry of its own.

        Notes
        -----
        The three geometries -- dense, exploded, main -- exclude one another, and
        the choice cannot be undone: build a new GeoCountry to start over.
        """
        if self.is_main_geometry():
            return

        if self.is_dense_geometry() or self.is_exploded_geometry():
            raise PyvoaError("You already set the dense or exploded geometry. Cannot set the main geometry now.")

        if self.get_country()=='FRA':
            self._country_data = self._country_data[~self._country_data['code_subregion'].isin(self._list_translation.keys())]
            # Remove COM with main geometry true, too many islands to manage
            self._country_data=self._country_data[self._country_data.code_subregion!='980']
        elif self.get_country()=='USA':
            self._country_data = self._country_data[~self._country_data['code_subregion'].isin(self._list_translation.keys())]
        else:
            raise PyvoaError("The current country does not have dense geometry support.")

        self._country_data_region = None
        self._country_data_subregion = None
        self._is_main_geometry = True

    def is_dense_geometry(self):
        """Determine if the geometry is dense.

        Returns
        -------
        bool
            True if the geometry is dense, False otherwise.
        """
        return self._is_dense_geometry

    def is_exploded_geometry(self):
        """Determine if the geometry is exploded.

        Returns
        -------
        bool
            True if the geometry is exploded, False otherwise.
        """
        return self._is_exploded_geometry

    def is_main_geometry(self):
        """Determine if the current geometry is the main geometry.

        Returns
        -------
        bool
            True if the current geometry is the main geometry, False otherwise.
        """
        return self._is_main_geometry

    def get_source(self):
        """Retrieve the source data based on the country.

        If a country is set, it returns the corresponding source from the source dictionary.
        If no country is set, it returns the entire source dictionary.

        Returns
        -------
        dict
            The source data corresponding to the country, or the entire source dictionary if no country is set.
        """
        if self.get_country() is not None:
            return self._source_dict[self.get_country()]
        else:
            return self._source_dict

    def get_country(self):
        """Return the country associated with the instance.

        This method retrieves the value of the private attribute `_country`.

        Returns
        -------
        str
            The country associated with the instance.
        """
        return self._country

    def get_list_countries(self):
        """Return a sorted list of country names.

        This method retrieves the keys from the internal dictionary that contains country information
        and returns them as a sorted list.

        Returns
        -------
        list
            A sorted list of country names.
        """
        return sorted(self._country_info_dict.keys())

    def is_init(self):
        """Determine if the object is initialized based on the country attribute.

        Returns
        -------
        bool
            True if the country is not None, indicating the object is initialized;
            False otherwise.
        """
        return self.get_country() is not None

    def test_is_init(self):
        """Test if the object is initialized.

        This method checks whether the object has been properly initialized.
        If the object is initialized, it returns True. Otherwise, it raises
        a PyvoaError indicating that the country is not set.

        Raises
        ------
        PyvoaError
            If the object is not initialized with a non-empty
            country string.

        Returns
        -------
        bool
            True if the object is initialized, otherwise an exception is raised.
        """
        if self.is_init():
            return True
        else:
            raise PyvoaError("The country is not set. Use a constructor with non empty country string.")

    def get_region_list(self):
        """Retrieve a list of regions along with their geometries.

        This method filters the properties of the object to include only those that
        contain '_region' in their names, and appends the 'geometry' property to the
        list. It then returns the corresponding data for these properties.

        Returns
        -------
        DataFrame
            A DataFrame containing the filtered list of regions and their
        geometries.
        """
        cols=[c for c in self.get_list_properties() if '_region' in c]
        cols.append('geometry')
        return self.get_data(True)[cols]

    def is_region(self,r):
        """Check if a given region exists in the region list.

        Parameters
        ----------
        r : str
            The region to check, which will be standardized before comparison.

        Returns
        -------
        str or bool: The name of the region if it exists in the region list,
        otherwise returns False.
        """
        r=tostdstring(r)
        for i in self.get_region_list().name_region.to_list():
            if tostdstring(i) == r:
                return i
        return False

    def get_subregion_list(self):
        """Retrieve a list of subregion data along with their geometries.

        This method filters the properties of the object to find those that contain
        the substring '_subregion' and appends the 'geometry' property to the list.
        It then returns a DataFrame containing only the selected columns.

        Returns
        -------
        DataFrame
            A DataFrame containing the subregion properties and their
            corresponding geometries.
        """
        cols=[c for c in self.get_list_properties() if '_subregion' in c ]
        cols.append('geometry')
        return self.get_data()[cols]

    def is_subregion(self,r):
        """Determine if a given region is a subregion of the current object.

        Parameters
        ----------
        r : str
            The region code or name to check against the subregions.

        Returns
        -------
        str or bool: The name of the subregion if found, otherwise False.

        Notes
        -----
        This function first converts the input region to a standardized string format.
        It then checks if the standardized input matches any of the names in the subregion list.
        If a match is found, it returns the corresponding name. If no match is found, it checks
        if the input region code corresponds to a single subregion and returns its name if so;
        codes are compared regardless of case ('2A' or '2a').
        """
        r2=tostdstring(r)
        for i in self.get_subregion_list().name_subregion.to_list():
            if tostdstring(i) == r2:
                return i
        # a code, regardless of case ('2A' or '2a')
        # a=self.get_subregion_list()[self.get_subregion_list().code_subregion==r].name_subregion.values
        subs=self.get_subregion_list()
        a=subs[subs.code_subregion.astype(str).str.upper()==str(r).upper()].name_subregion.values
        if a.size == 1:
            return a[0]
        return False

    def get_subregions_from_region(self,**kwargs):
        """Retrieve subregions based on the specified region name or code.

        This method allows you to obtain subregions from a specified region by providing either the region's name or code. The output can be customized to return either the code or name of the subregion.

        Parameters
        ----------
        **kwargs
            Keyword arguments that can include:
            - name (str): The name of the region. Must be provided as a string.
            - code (str): The code of the region. Must be provided as a string.
            - output (str): Specifies the output format. Should be either 'code' or 'name'. Defaults to 'code'.

        Raises
        ------
        PyvoaError
            If both name and code are provided, or if neither is provided.
        PyvoaError
            If the provided name or code is not a string.
        PyvoaError
            If the specified region does not exist for the country.

        Returns
        -------
        str
            The subregion corresponding to the specified region, in the format specified by the output argument.
        """
        kwargs_test(kwargs,['name','code','output'],'Should give either name or code of region. Output can be changed with the output option.')
        code=kwargs.get("code",None)
        name=kwargs.get("name",None)
        out=kwargs.get("output",'code')
        if not (code is None) ^ (name is None):
            raise PyvoaError("Should give either code or name of region, not both.")
        if out not in ['code','name']:
            raise PyvoaError("Should set output either as 'code' or 'name' for subregions.")

        if name is not None:
            if not isinstance(name,str):
                raise PyvoaError("Name should be given as string.")
            name = name.title()
            if name not in self.get_region_list()['name_region'].str.title().to_list():
                raise PyvoaError ("The region "+name+" does not exist for country "+self.get_country()+". See get_region_list().")
            cut=(self.get_data(True)['name_region'].str.title()==name)

        if code is not None:
            if not isinstance(code,str):
                raise PyvoaError("Name should be given as string.")
            if code not in self.get_region_list()['code_region'].to_list():
                raise PyvoaError("The region "+code+" does not exist for country "+self.get_country()+". See get_region_list().")
            cut=(self.get_data(True)['code_region']==code)

        return self.get_data(True)[cut][out+'_subregion'].iloc[0]#to_list()

    def get_subregions_from_list_of_region_names(self,lnames,output='code'):
        """Retrieve subregions for a list of region names.

        Parameters
        ----------
        lnames : list
            A list of region names for which to retrieve subregions.
        output : str, optional
            The format of the output. Defaults to 'code'.

        Raises
        ------
        PyvoaError
            If the provided argument is not a list.

        Returns
        -------
        list
            A list of subregions corresponding to the provided region names.
        """
        if not isinstance(lnames,list):
            raise PyvoaError("Should provide list as argument")
        s=[]
        for r in lnames:
            s=s+self.get_subregions_from_region(name=r,output=output)
        return s

    def get_regions_from_subregion(self,code,output='code'):
        """Retrieve regions associated with a specified subregion code.

        This method checks if the provided subregion code exists and returns a list of regions
        that are linked to that subregion. The output can be either the region codes or the
        region names based on the specified output parameter.

        Parameters
        ----------
        code : str
            The subregion code for which to retrieve associated regions.
        output : str, optional
            The format of the output. Can be 'code' for region codes
            or 'name' for region names. Defaults to 'code'.

        Raises
        ------
        PyvoaError
            If the output option is not 'code' or 'name'.
        PyvoaError
            If the specified subregion code does not exist for the current country.

        Returns
        -------
        list
            A list of unique regions associated with the specified subregion code,
            either as codes or names based on the output parameter.
        """
        if output not in ['code','name']:
            raise PyvoaError('The output option should be "code" or "name" only')

        if code not in self.get_subregion_list()['code_subregion'].to_list():
            raise PyvoaError("The subregion "+code+" does not exist for country "+self.get_country()+". See get_subregion_list().")

        regions=[]
        for k,v in self.get_data(True).iterrows():
            if code in v.code_subregion:
                if output == 'code':
                    regions.append(v.code_region)
                else: # due to first test, that's for sure name
                    regions.append(v.name_region)
        return list(dict.fromkeys(regions))

    def get_regions_from_list_of_subregion_codes(self,lcodes,output='code'):
        """Return a list of regions corresponding to a given list of subregion codes.

        This function takes a list of subregion codes and retrieves the associated regions. The `output` parameter, which defaults to 'code', is passed to the `get_regions_from_subregion` function to determine the format of the returned regions.

        Parameters
        ----------
        lcodes : list
            A list of subregion codes.
        output : str, optional
            The format for the output from `get_regions_from_subregion`. Defaults to 'code'.

        Raises
        ------
        PyvoaError
            If the provided argument is not a list.

        Returns
        -------
        list
            A list of unique regions corresponding to the provided subregion codes.
        """
        if not isinstance(lcodes,list):
            raise PyvoaError("Should provide list as argument")
        s=[]
        for sr in lcodes:
            s=s+self.get_regions_from_subregion(sr,output=output)
        return list(dict.fromkeys(s))

    def get_regions_from_macroregion(self,**kwargs):
        """Retrieve regions from a specified macroregion based on either the region's name or code.

        This method allows the user to obtain a list of regions that belong to a specified macroregion. The user must provide either the name or the code of the region, and can specify the desired output format (either 'code' or 'name').

        Parameters
        ----------
        **kwargs
            Keyword arguments that can include:
            - 'name' (str): The name of the region.
            - 'code' (str): The code of the region.
            - 'output' (str): The desired output format, either 'code' or 'name'. Defaults to 'code'.

        Raises
        ------
        PyvoaError
            If both 'name' and 'code' are provided, or if neither is provided.
        PyvoaError
            If 'output' is not set to either 'code' or 'name'.

        Returns
        -------
        list
            A list of regions associated with the specified macroregion, including the input region.
        """
        kwargs_test(kwargs,['name','code','output'],'Should give either name or code of region. Output can be changed with the output option.')
        code=kwargs.get("code",None)
        name=kwargs.get("name",None)
        out=kwargs.get("output",'code')

        if not (code is None) ^ (name is None):
            raise PyvoaError("Should give either code or name of region, not both.")
        if out not in ['code','name']:
            raise PyvoaError("Should set output either as 'code' or 'name' for subregions.")

        dict_input={k:v for k,v in kwargs.items() if k in ['code','name']}
        r_out=self.get_regions_from_list_of_subregion_codes(self.get_subregions_from_region(**dict_input),output=out)

        # remove the input
        rl=self.get_region_list()
        if code is not None:
            if out=='code':
                input=rl[rl.code_region==code].name_region.item()
            else:
                input=code
        else:
            if out=='name':
                input=name
            else:
                input=rl[rl.name_region==code].code_region.item()

        if input in r_out:
            r_out.remove(input)

        # Append the input in the right position, the macro region should be at the end
        if len(r_out) == 1: # the input is not a macro region but just a region
            r_out.insert(0,input)
        else: # the input is a real macro region
            r_out.append(input)

        return r_out

    def get_list_properties(self):
        """Return the properties the current country geography carries.

        Returns
        -------
        list of str or None
            The column names of the country data, sorted, or None if no country has
            been selected. They are the fields :meth:`add_field` can add.
        """
        if self.test_is_init():
            return sorted(self._country_data.columns.to_list())

    @staticmethod
    def _translate_list(items,frame,from_column,to_column,what):
        """Translate a list through two columns of a frame, position by position.

        The lookup is positional: element i of the result is the translation of element i of `items`, whatever the order of the frame, and a repeated entry is translated as many times as it appears. Every entry is checked before anything is translated, so an unknown one names itself in the error.

        Parameters
        ----------
        items : list
            The values to translate.
        frame : pd.DataFrame
            The data holding both columns.
        from_column : str
            The column `items` is looked up in.
        to_column : str
            The column the result is read from.
        what : str
            'codes' or 'names', used in the error message.

        Returns
        -------
        list
            The translated values, in the order of `items`.

        Raises
        ------
        PyvoaError
            If any entry of `items` is absent from `from_column`.
        """
        translation=dict(zip(frame[from_column],frame[to_column]))
        unknown=[i for i in dict.fromkeys(items) if i not in translation]
        if unknown:
            raise PyvoaError("Some "+what+" do not exist in the country data: "
                             +", ".join(str(u) for u in unknown)+".")
        return [translation[i] for i in items]

    def from_subregion_codes_to_names(self,codes):
        """Convert a list of codes to their corresponding names.

        This method takes a list of codes and returns a list of names that correspond to those codes based on the country data. It checks if the object is initialized before performing the conversion.

        Parameters
        ----------
        codes : list
            A list of codes to be converted to names.

        Returns
        -------
        list
            A list of names corresponding to the provided codes, in the same order, if exist, otherwise PyvoaError
        """
        if type(codes) is not list:
            raise PyvoaError("The input should be a list of codes.")

        if self.test_is_init():
            return self._translate_list(codes,self._country_data,
                                        "code_subregion","name_subregion","codes")


    def from_subregion_names_to_codes(self,names):
        """Convert a list of names to their corresponding codes.

        This method takes a list of names and returns a list of codes that correspond to those names based on the country data. It checks if the object is initialized before performing the conversion.

        Parameters
        ----------
        names : list
            A list of names to be converted to codes.

        Returns
        -------
        list
            A list of codes corresponding to the provided names, in the same order, if they exist, otherwise PyvoaError.
        """
        if type(names) is not list:
            raise PyvoaError("The input should be a list of names.")

        if self.test_is_init():
            return self._translate_list(names,self._country_data,
                                        "name_subregion","code_subregion","names")

    def from_region_names_to_codes(self,names):
        """Convert a list of region names to their corresponding codes.

        This method takes a list of region names and returns a list of codes that correspond to those names based on the country data. It checks if the object is initialized before performing the conversion.

        Parameters
        ----------
        names : list
            A list of region names to be converted to codes.

        Returns
        -------
        list
            A list of codes corresponding to the provided names, in the same order, if they exist, otherwise PyvoaError.
        """
        if type(names) is not list:
            raise PyvoaError("The input should be a list of names.")

        if self.test_is_init():
            return self._translate_list(names,self.get_region_list(),
                                        "name_region","code_region","names")

    def from_region_codes_to_names(self,codes):
        """Convert a list of region codes to their corresponding names.

        This method takes a list of region codes and returns a list of names that correspond to those codes based on the country data. It checks if the object is initialized before performing the conversion.

        Parameters
        ----------
        codes : list
            A list of region codes to be converted to names.

        Returns
        -------
        list
            A list of names corresponding to the provided codes, in the same order, if they exist, otherwise PyvoaError.
        """
        if type(codes) is not list:
            raise PyvoaError("The input should be a list of codes.")

        if self.test_is_init():
            return self._translate_list(codes,self.get_region_list(),
                                        "code_region","name_region","codes")

    def get_data(self,region_version=False):
        """Retrieve country data based on the specified region version.

        This method checks if the class is initialized and retrieves either region-level or subregion-level data from the internal country data. If `region_version` is set to True, it processes the data to include region-specific information, handling special cases for certain countries. If `region_version` is False, it returns subregion-level data.

        Parameters
        ----------
        region_version : bool
            If True, retrieves region-level data; if False, retrieves subregion-level data. Default is False.

        Returns
        -------
        pd.DataFrame
            A DataFrame containing either region-level or subregion-level country data, depending on the value of `region_version`.

        Raises
        ------
        ValueError
            If the class is not initialized or if the data cannot be processed correctly.
        """
        if self.test_is_init():
            if region_version:
                if not isinstance(self._country_data_region,pd.DataFrame): # i.e. is None
                    col_reg=[c for c in self._country_data.columns.tolist() if '_region' in c]
                    col=col_reg.copy()
                    col.append('geometry') # to merge the geometry of subregions
                    for p in self.get_list_properties():
                        if ('_subregion' in p) and pd.api.types.is_numeric_dtype(self._country_data[p]):
                            col.append(p)
                    if 'code_subregion' not in col:
                        col.append('code_subregion') # to get the list of subregion in region
                    if 'name_subregion' not in col:
                        col.append('name_subregion') # to get the list of subregion name in region

                    pr=self._country_data[col].copy()

                    # Country specific management
                    if self.get_country()=='FRA': # manage pseudo 'FRA' regions 'Métropole' and 'Outre-mer'
                        metropole_cut=pr.code_region.astype(int)>=10
                        pr_metropole=pr[metropole_cut].copy()
                        pr_metropole['code_region']='999'
                        pr_metropole['name_region']='Métropole'
                        pr_metropole['flag_region']=''
                        pr_outremer=pr[~metropole_cut].copy()
                        pr_outremer['code_region']='000'
                        pr_outremer['name_region']='Outre-mer'
                        pr_outremer['flag_region']=''

                        pr=pd.concat([pr,pr_metropole],ignore_index=True)
                        pr=pd.concat([pr,pr_outremer],ignore_index=True)
                        #pr=pr.append(pr_metropole,ignore_index=True).append(pr_outremer,ignore_index=True)

                    elif self.get_country()=='ESP' : # manage pseudo 'ESP' regions within and outside continent
                        islands_cut=pr.code_region.isin(['05'])
                        pr_metropole=pr[~islands_cut].copy()
                        pr_metropole['code_region']='99'
                        pr_metropole['name_region']='España peninsular'
                        pr_metropole['flag_region']=''

                        pr_outremer=pr[islands_cut].copy()
                        pr_outremer['code_region']='00'
                        pr_outremer['name_region']='Islas españolas'
                        pr_outremer['flag_region']=''

                        pr=pd.concat([pr,pr_metropole,pr_outremer],ignore_index=True)

                    elif self.get_country()=='PRT' : # manage pseudo 'PRT' regions within and outside continent
                        islands_cut=pr.code_region.isin(['PT.AC','PT.MA'])
                        pr_metropole=pr[~islands_cut].copy()
                        pr_metropole['code_region']='PT.99'
                        pr_metropole['name_region']='Portugal continental'
                        pr_metropole['flag_region']=''

                        pr_outremer=pr[islands_cut].copy()
                        pr_outremer['code_region']='PT.00'
                        pr_outremer['name_region']='Ilhas portuguesas'
                        pr_outremer['flag_region']=''

                        pr=pd.concat([pr,pr_metropole],ignore_index=True)
                        pr=pd.concat([pr,pr_outremer],ignore_index=True)
                        #pr=pr.append(pr_metropole,ignore_index=True).append(pr_outremer,ignore_index=True)

                    elif self.get_country()=='USA':
                        usa_col=pr.columns.tolist()
                        #usa_col.remove('_subregion') # Remove numeric column, if not, the dissolve does not work properly
                        #usa_col.remove('area_subregion') # idem
                        pr=pr[usa_col]

                    elif self.get_country()=='EUR':
                        pr.loc[pr.geometry.isnull(),'geometry']=sg.Point()  # For correct geometry merge
                        pr['geometry'] = pr['geometry'].buffer(0.001) # needed with geopandas 0.10.2' for EUR data only (apparently)

                    pr['code_subregion']=pr.code_subregion.apply(lambda x: [x])
                    pr['name_subregion']=pr.name_subregion.apply(lambda x: [x])

                    self._country_data_region=pr.dissolve(by=col_reg,aggfunc=(lambda x: x.sum())).sort_values(by='code_region').reset_index()
                    for x in ['population','area']:
                        if x+'_subregion' in self._country_data_region.columns:
                            self._country_data_region.rename(columns={x+'_subregion':x+'_region'},inplace=True)

                return self._country_data_region
            else:
                if not isinstance(self._country_data_subregion,pd.DataFrame): #i.e. is None
                    self._country_data_subregion=self._country_data.sort_values(by='code_subregion')
                return self._country_data_subregion

    def add_field(self,**kwargs):
        """Add a field to a pandas DataFrame by merging it with additional data based on specified parameters.

        Parameters
        ----------
        **kwargs
            Keyword arguments that include:
            - input (pd.DataFrame): The input pandas DataFrame to which the field will be added.
            - field (list or str): The field(s) to be added. Can be a single string or a list of strings.
            - input_key (str): The column name in the input DataFrame to join on. Defaults to 'where'.
            - geofield (str): The column name in the additional data to join on. Defaults to 'code_subregion'.
            - region_merging (bool, optional): Indicates whether to merge based on region. Defaults to None, which infers from geofield.
            - overload (bool): If True, allows overwriting existing columns in the input DataFrame. Defaults to False.

        Raises
        ------
        PyvoaError
            If the input DataFrame, input_key, geofield, or overload parameters are of incorrect type.
        PyvoaError
            If the input_key or geofield is not a valid column name in the respective DataFrames, or if the field(s) to be added are not available.

        Returns
        -------
        pd.DataFrame
            A new DataFrame that results from merging the input DataFrame with the additional data based on the specified keys.
        """
        # Test of args
        kwargs_test(kwargs,['input','field','input_key','geofield','geotype','overload'],
            'Bad args used in the add_field() function.')

        # Testing input
        data=kwargs.get('input',None) # the panda
        if not isinstance(data,pd.DataFrame):
            raise PyvoaError('You should provide a valid input pandas'
                ' DataFrame as input. See help.')
        data=data.copy()

        # Testing input_key
        input_key=kwargs.get('input_key','where')
        if not isinstance(input_key,str):
            raise PyvoaError('The input_key should be given as a string.')
        if input_key not in data.columns.tolist():
            raise PyvoaError('The input_key "'+input_key+'" given is '
                'not a valid column name of the input pandas dataframe.')

        # Testing geofield
        geofield=kwargs.get('geofield','code_subregion')
        if not isinstance(geofield,str):
            raise PyvoaError('The geofield should be given as a string.')
        if geofield not in self._country_data.columns.tolist():
            raise PyvoaError('The geofield "'+geofield+'" given is '
                'not a valid column name of the available data. '
                'See get_list_properties() for valid fields.')

        region_merging=kwargs.get('region_merging',None)
        if region_merging is None:
            if '_region' in geofield:
                region_merging=True
            else:
                region_merging=False

        if not isinstance(region_merging,bool):
            raise PyvoaError('The region_mergin key should be boolean. See help.')

        # Testing fields
        prop=kwargs.get('field',None) # field list
        if prop is None:
            raise PyvoaError('No field given. See help.')
        if not isinstance(prop,list):
            prop=[prop] # make the prop input a list if needed

        if not all(isinstance(p, str) for p in prop):
            raise PyvoaError("Each property should be a string whereas "+str(prop)+" is not a list of string.")

        if not all(p in self.get_list_properties() for p in prop):
            raise PyvoaError("The property "+prop+" is not available for country "+self.get_country()+".")

        # Testing overload
        overload=kwargs.get('overload',False)
        if not isinstance(overload,bool):
            raise PyvoaError('The overload option should be a boolean.')

        if not overload and not all(p not in data.columns.tolist() for p in prop):
            raise PyvoaError('Some fields already exist in you panda '
                'dataframe columns. You may set overload to True.')

        if overload:
            for p in prop:
                if p in data.columns.tolist():
                    data.drop(p, axis=1, inplace=True)

        # Is the oject properly initialized ?
        self.test_is_init()

        # Now let's go for merging
        prop.append('code_subregion')
        return data.merge(self.get_data(region_merging)[prop],how='left',left_on=input_key,\
                            right_on=geofield)

# Other Geometrical usefull functions...

def _append_empty_geometries(frame, rows):
    """Append locations that have data but no geometry in the source file.

    A location absent from the geometry file is dropped by the parser, with
    every count it carries, so a total over the country or the world comes out
    short. Such a location is given an empty polygon instead: it is not null,
    so it goes through the joins and the ``dropna`` on the geometry, and it is
    simply not drawn on a map.

    Parameters
    ----------
    frame : GeoDataFrame
        The geography to complete.
    rows : list of dict
        One dict per location, keyed on the columns of ``frame``; a column
        left out is missing for that location.

    Returns
    -------
    GeoDataFrame
        ``frame`` followed by the new locations, in its own crs.
    """
    extra = gpd.GeoDataFrame(rows, geometry=[sg.Polygon()] * len(rows), crs=frame.crs)
    return gpd.GeoDataFrame(pd.concat([frame, extra], ignore_index=True),
                            geometry=frame.geometry.name, crs=frame.crs)

def _merge_deu_counties(frame):
    """Return one row per German county, under a name no other county carries.

    The DE-counties geojson ships some counties in several rows (``GF=2``
    holds the water surface of a coastal or lake county), and 22 Landkreise
    share their ``GEN`` name with the kreisfreie Stadt they surround
    (München, Leipzig, Rostock, ...). Merging on the name, as was done
    before, kept a single code per name and dropped those 22 counties and
    their data. The geometries are therefore merged on the AGS code, and a
    county named like a city is renamed after its type, as in
    ``München (Landkreis)``; the city keeps its bare name.

    Parameters
    ----------
    frame : GeoDataFrame
        The geojson, with ``GEN`` and ``AGS`` already renamed to
        ``name_subregion`` and ``code_subregion``, and its ``BEZ`` column.

    Returns
    -------
    GeoDataFrame
        One row per code, the code without its leading zero.
    """
    frame = frame.copy()
    frame['code_subregion'] = frame['code_subregion'].astype(int).astype(str)
    geometry = frame[['code_subregion', 'geometry']].dissolve(by='code_subregion').reset_index()
    frame = pd.DataFrame(frame.drop(columns='geometry')).drop_duplicates(subset=['code_subregion'])
    homonym = frame['name_subregion'].duplicated(keep=False) & \
        ~frame['BEZ'].isin(['Kreisfreie Stadt', 'Stadtkreis'])
    frame.loc[homonym, 'name_subregion'] = \
        frame.loc[homonym, 'name_subregion'] + ' (' + frame.loc[homonym, 'BEZ'] + ')'
    return gpd.GeoDataFrame(frame.merge(geometry, on='code_subregion'),
                            geometry='geometry', crs=geometry.crs)

def pack_polygons_grid_by_area(gdf, gap=0.0, x=0.0, y=0.0, n_cols=None, ascending=False):
    """
    Place polygons from a GeoDataFrame / GeoSeries into a grid, sorted by area.

    Parameters
    ----------
    gdf : GeoDataFrame or GeoSeries
        Contains Shapely polygons.
    gap : float
        Minimum spacing (in coordinate units) between the bounding boxes
        of polygons, horizontally and vertically.
    x : float
        Additionnal translation in x (default 0.)
    y : float
        Additionnal translation in y (default 0.)
    n_cols : int or None
        Number of columns in the grid.
        If None, compute approx. sqrt(n) for a roughly square grid.
    ascending : bool
        If False (default): largest polygons first.
        If True : smallest polygons first.

    Returns
    -------
    Same type as input (GeoDataFrame or GeoSeries),
    with translated geometries and reindexed by area.
    """
    # Normalize to GeoDataFrame to preserve attributes if any
    input_is_geoseries = isinstance(gdf, gpd.GeoSeries)
    if input_is_geoseries:
        df = gpd.GeoDataFrame(geometry=gdf, crs=gdf.crs)
    else:
        df = gdf.copy()

    # Compute polygon areas and sort
    df["area_tmp__"] = df.geometry.area
    df = df.sort_values("area_tmp__", ascending=ascending).reset_index(drop=True)

    # Compute bounding box sizes
    widths = []
    heights = []
    for geom in df.geometry:
        if geom.is_empty:
            continue
        minx, miny, maxx, maxy = geom.bounds
        widths.append(maxx - minx)
        heights.append(maxy - miny)

    # If all geometries are empty, return the sorted geometries only
    if len(widths) == 0:
        df = df.drop(columns=["area_tmp__"])
        return df.geometry if input_is_geoseries else df

    max_w = max(widths)
    max_h = max(heights)

    # Size of each cell in the grid (max bounding box + gap)
    cell_w = max_w + gap
    cell_h = max_h + gap

    n = len(df)
    if n_cols is None:
        n_cols = math.ceil(math.sqrt(n))  # approx. square grid
    # n_rows = int(math.ceil(n / n_cols))

    new_geoms = []

    for idx, geom in enumerate(df.geometry):
        if geom.is_empty:
            new_geoms.append(geom)
            continue

        # Row and column index in the grid (0-based)
        row = idx // n_cols
        col = idx % n_cols

        # Origin (bottom-left corner) of the grid cell
        cell_x = col * cell_w
        cell_y = row * cell_h

        minx, miny, maxx, maxy = geom.bounds

        # Align the lower-left corner of the bounding box to (cell_x, cell_y)
        dx = cell_x - minx
        dy = cell_y - miny

        new_geom = sa.translate(geom, xoff=dx+x, yoff=dy+y)
        new_geoms.append(new_geom)

    df = df.drop(columns=["area_tmp__"])
    df["geometry"] = new_geoms

    # Return result in the same type as input
    if input_is_geoseries:
        return df.geometry
    else:
        return df
