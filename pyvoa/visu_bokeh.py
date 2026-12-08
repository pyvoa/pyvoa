"""The bokeh visualisation backend.

The most complete of the three backends: the only one offering the ``compare``
and ``spiral`` plots and the date slider, alongside the plots, histograms and
maps the others share. Figures are returned as bokeh objects.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import base64
import bisect
import itertools
from functools import wraps
from pathlib import Path

import numpy as np
import pandas as pd
from bokeh import events
from bokeh.io import export_png, output_notebook
from bokeh.layouts import column, row
from bokeh.models import (
    BasicTicker,
    BasicTickFormatter,
    ColorBar,
    ColumnDataSource,
    CrosshairTool,
    CustomJS,
    CustomJSHover,
    CustomJSTickFormatter,
    DatetimeTickFormatter,
    Div,
    GeoJSONDataSource,
    HoverTool,
    LabelSet,
    Legend,
    LegendItem,
    LinearColorMapper,
    Range1d,
    Row,
    Select,
    Spacer,
    Title,
    Toggle,
    WMTSTileSource,
)
from bokeh.models.layouts import TabPanel, Tabs
from bokeh.palettes import Category10, Category20, Viridis256
from bokeh.plotting import figure
from bokeh.transform import cumsum

from pyvoa.kwargs_options import TILE_ATTRIBUTION, InputOption
from pyvoa.tools import (
    PIE_MINSHARE,
    PyvoaError,
    PyvoaWarning,
    gather_others,
    min_max_range,
    rank_locations,
    scientific_label,
    verb,
)


def safe_output_notebook():
    """Enable bokeh's notebook output, but only inside a notebook.

    Calling output_notebook() from a plain interpreter emits a warning and
    achieves nothing, so the environment is detected first and the failure
    reported through verb() rather than raised.
    """
    try:
        from IPython import get_ipython
        ipy = get_ipython()
        if ipy is not None and 'IPKernelApp' in ipy.config:
            output_notebook()
    except Exception as e:
        verb('Not running inside a notebook, bokeh output_notebook() skipped: '+str(e))
safe_output_notebook()

#output_notebook(hide_banner=True)



class visu_bokeh:
    """The bokeh backend, drawing interactive charts.

    The most complete of the three: it is the only one offering the
    'compare' and 'spiral' plots and the date slider, alongside the plots,
    histograms and maps the others share. Figures are returned as bokeh
    objects and shown in the notebook by front.
    """

    def __init__(self,):
        """Set the colour cycles and the default figure size.

        Category20 gives the twenty colours locations are cycled through, and
        Category10 the five used where fewer are needed.
        """
        self.av = InputOption()
        self.lcolors = Category20[20]
        self.scolors = Category10[5]
        self.figure_height = 400
        self.figure_width = 490
        self.listfigs = None

    @staticmethod
    def rollerJS():
        """Return the hover formatter shared by the bokeh charts.

        Reads pyvoa/js/rollover_callback.js and wraps it in a CustomJSHover, so
        that the tooltip formatting lives in a javascript file rather than in a
        string here.

        Returns
        -------
        CustomJSHover
            the formatter.
        """
        from pathlib import Path
        jsfile = Path(__file__).parent / "js/rollover_callback.js"
        return CustomJSHover(code=jsfile.read_text(encoding="utf-8"))

    @staticmethod
    def timestenformatter():
        """Return the tick formatter of the time series, in ×10 notation.

        A tick is written as its mantissa, to one decimal, times a power of
        ten in superscript (5×10², 1.5×10⁴, or 10³ for a mantissa of 1), and
        0 as 0.

        Returns
        -------
        CustomJSTickFormatter
            the formatter, for the y axis.
        """
        return CustomJSTickFormatter(code="""
            if (tick === 0) return '0';
            const exp = Math.floor(Math.log10(Math.abs(tick)));
            const mantissa = tick / Math.pow(10, exp);
            const superscripts = '⁰¹²³⁴⁵⁶⁷⁸⁹';
            const expStr = exp.toString().split('').map(d => superscripts[parseInt(d)] || d).join('');
            const mant = parseFloat(mantissa.toFixed(1));
            if (mant === 1) return '10' + expStr;
            return mant + '×10' + expStr;
        """)

    @staticmethod
    def pyvoalogo(logo):
        """Read a logo file and return it as a data: URL.

        Embedding the image in the document rather than linking it keeps a
        saved chart self-contained.

        Parameters
        ----------
        logo : str
            path to the png.

        Returns
        -------
        str
            a 'data:image/png;base64,...' URL.
        """
        with open(logo, "rb") as f:
            data = f.read()
        b64 = base64.b64encode(data).decode("utf-8")
        url = f"data:image/png;base64,{b64}"
        return url

    def deco_bokeh(func):
        """Decorate building the bokeh figure a chart is drawn on.

        Gives each location a stable colour from the Category20 cycle, then
        creates the figure and its title, plus the logo watermark when
        'pyvoalogo' is True (an empty spacer otherwise), and passes them on to
        the drawing method.
        """
        @wraps(func)
        def innerdeco_bokeh(self,**kwargs):
            """Assign the location colours, build the figure, then draw."""
            input = kwargs.get('input')
            # the colours decohistomap gave a histogram or a pie chart, one per
            # location over the whole frame, are kept: recomputed here from
            # the order of the rows, they followed the rank at the date drawn,
            # and differed with and without the date slider. A chart that
            # comes without them gets one per location, in order of
            # appearance. The 'SumOthers' slice stays white either way: it is
            # not a location. It is told by its code, which tools.gather_others
            # sets, as it sets its 'where'.
            others = (input['code'].astype(str) == 'SumOthers') if 'code' in input.columns \
                else pd.Series(False, index=input.index)
            if 'colors' not in input.columns or input['colors'].isna().any():
                unique_where = input.loc[~others, 'where'].unique()
                color_map = {w: self.lcolors[i % 20] for i, w in enumerate(unique_where)}
                input['colors'] = input['where'].map(color_map)
            # get() hands 'where' out as a Categorical, and so is the colour
            # mapped from it, which refuses the white below, even on an empty
            # selection
            input['colors'] = input['colors'].astype(object)
            input.loc[others, 'colors'] = '#FFFFFF'
            kwargs['input'] = input
            logo = kwargs['logo']
            kwargs['which']
            title = kwargs['title']
            width  = kwargs.get('width', self.figure_width)
            height = kwargs.get('height',self.figure_height)
            input = kwargs['input']

            dicfig = {}
            dicfig['bokeh_figure_linear']      = figure(x_axis_type='linear', y_axis_type='linear', width=width, height=height)
            dicfig['bokeh_figure_log']         = figure(x_axis_type='log', y_axis_type='linear', width=width, height=height)
            dicfig['bokeh_figure_loglog']      = figure(x_axis_type='log', y_axis_type='log', width=width, height=height)
            dicfig['bokeh_figure_map']         = figure(x_axis_type='mercator', y_axis_type='mercator',width=350, height=350, match_aspect=True)
            dicfig['bokeh_figure_linear_date'] = figure(x_axis_type='datetime', y_axis_type='linear', width=width, height=height)
            dicfig['bokeh_figure_log_date']    = figure(x_axis_type='datetime', y_axis_type='log', width=width, height=height)
            dicfig['bokeh_figure_yearly']      = figure(x_axis_type='linear', y_axis_type='linear',  width=width, height=height)
            dicfig['bokeh_figure_yearly_log']  = figure(x_axis_type='linear', y_axis_type='log',  width=width, height=height)

            logo_url = visu_bokeh.pyvoalogo(logo)

            for key, fig in dicfig.items():
                fig.title = title
                #if (key == "bokeh_figure_map" or func.__name__ == 'bokeh_horizonhisto' or func.__name__ == 'bokeh_pie') and kwargs['dateslider']:
                #    fig.title = title
                #else:
                #    fig.title = title + str(kwargs['kwargsuser']['when'])
                dicfig[key]=fig
            d = Div(text = '<div style="position: absolute; left:-300px; top:100px"><img src=' + logo_url + ' style="width:100px; height:40px; opacity: 0.1"></div>')
            #d = Div(text = '<div style="position: absolute; left:-400px; top:100px"> <p style="background-image: url("+img_girl.jpg+");"> </div>')
            if not kwargs['pyvoalogo']:
                d =  None
            kwargs['watermark'] = d if d is not None else Spacer(width=0, height=0)
            kwargs = { **kwargs, **dicfig }
            return func(self, **kwargs)
        return innerdeco_bokeh

    # no longer used: the map is framed on input.total_bounds, pink locations
    # included, in decodateslider
    #@staticmethod
    #def geosource_bounds(geosource):
    #    """Return the bounding box of every geometry in a GeoJSON source.
    #
    #    Parameters
    #    ----------
    #    geosource : GeoJSONDataSource
    #        the source to measure.
    #
    #    Returns
    #    -------
    #    tuple
    #        (x_min, y_min, x_max, y_max).
    #
    #    Raises
    #    ------
    #    ValueError
    #        if the source holds no usable geometry.
    #    """
    #    from shapely.geometry import shape
    #
    #    data = json.loads(geosource.geojson)
    #    xs, ys = [], []
    #    for feature in data["features"]:
    #        geom_json = feature.get("geometry")
    #        if geom_json is None:
    #            continue
    #        geom = shape(geom_json)
    #        if geom.is_empty:
    #            continue
    #        x_min, y_min, x_max, y_max = geom.bounds
    #        xs.extend([x_min, x_max])
    #        ys.extend([y_min, y_max])
    #    if not xs:
    #        raise ValueError("No valid geometries found in GeoJSONDataSource")
    #    return min(xs), min(ys), max(xs), max(ys)

    @staticmethod
    def bokeh_legend(bkfigure):
        """Make a double-click on the figure hide and show the legend.

        Parameters
        ----------
        bkfigure
            the bokeh figure to attach the callback to.
        """
        from bokeh.models import CustomJS
        toggle_legend_js = CustomJS(args={'leg': bkfigure.legend[0]},
        code="""
        if(leg.visible)
        {
            leg.visible = false;
        }
        else
        {
            leg.visible = true;
        }
        """)
        bkfigure.js_on_event(events.DoubleTap, toggle_legend_js)

    def get_listfigures(self):
        """Return the figures built by the last call."""
        return  self.listfigs

    def set_listfigures(self,fig):
            """Record the figures built, wrapping a single one in a list."""
            if not isinstance(fig,list):
                fig = [fig]
            self.listfigs = fig

    def bokeh_plot(func):
        """Decorate dropping the geometry before a non-map chart is drawn.

        The non-map charts have no use for the geometry column. The location
        names need no work here: AllVisu has already cut them to
        'maxlettersdisplayed'.
        """
        @wraps(func)
        def inner_bokeh_plot(self, **kwargs):
            """Drop the geometry, then draw."""
            input=kwargs['input']
            if 'geometry' in list(input.columns):
                kwargs['input'] = input.drop(columns='geometry')
            return func(self, **kwargs)
        return  inner_bokeh_plot

    ''' PLOT VERSUS '''
    @deco_bokeh
    @bokeh_plot
    def bokeh_versus_plot(self,**kwargs):
        """Create a versus plot according to arguments.

        Parameters
        ----------
        input : pd.DataFrame
            The table the front end assembled: a 'date' column, a 'where' column,
            one column per variable of ``which``, and the 'colors' column
            ``deco_bokeh`` adds.
        which : list
            Exactly two variables, drawn against each other: the first on the x
            axis, the second on the y axis.
        title : str
            The title of the figure.
        mode : {'mouse', 'vline', 'hline'}
            How the hover tool follows the pointer.

        Notes
        -----
        The figures themselves and the logo watermark are not arguments a caller
        provides: ``deco_bokeh`` builds one figure per axis type and passes them in,
        under 'bokeh_figure_linear' and 'bokeh_figure_log'.
        """
        input = kwargs.get('input')
        which = kwargs.get('which')
        mode = kwargs.get('mode')
        panels = []
        cases_custom = visu_bokeh().rollerJS()
        if self.get_listfigures():
            self.set_listfigures([])
        listfigs=[]
        dbokeh_figure = {
            'linear': kwargs.get('bokeh_figure_linear'),
            'log': kwargs.get('bokeh_figure_log')
        }
        dicof={'title':kwargs.get('title')}
        for axis_type in self.av.d_graphicsinput_args['scale']:
            fig = dbokeh_figure[axis_type]
            dicof['x_axis_label'] = which[0]
            dicof['y_axis_label'] = which[1]
            dicof['y_axis_type' ] = axis_type
            fig.xaxis.axis_label = which[0]
            fig.yaxis.axis_label = which[1]
            # both axes carry values here: the ×10 notation of the time series
            fig.xaxis.formatter = visu_bokeh.timestenformatter()
            fig.yaxis.formatter = visu_bokeh.timestenformatter()
            fig.add_tools(HoverTool(
                tooltips=[('where', '@where'), ('date', '@date{%F}'),
                          (which[0], '@{casesx}' + '{custom}'),
                          (which[1], '@{casesy}' + '{custom}')],
                formatters={'where': 'printf', '@{casesx}': cases_custom, '@{casesy}': cases_custom,
                            '@date': 'datetime'}, mode = mode,
                point_policy="snap_to_data"))  # ,PanTool())

            for loc in input['where'].unique():
                pandaloc = input.loc[input['where'] == loc].sort_values(by='date', ascending=True)
                fig.line(x=which[0], y=which[1],
                                 source=ColumnDataSource(pandaloc), legend_label=f"{loc}",
                                 color=pandaloc.colors.iloc[0], line_width=3, hover_line_width=4)

            fig.legend.label_text_font_size = "12px"
            panel = TabPanel(child=Row(fig,kwargs['watermark']), title=axis_type)
            panels.append(panel)
            fig.legend.background_fill_alpha = 0.6

            fig.legend.location = "top_right"
            listfigs.append(fig)
            visu_bokeh().bokeh_legend(fig)
        self.set_listfigures(listfigs)
        tabs = Tabs(tabs=panels)
        return tabs

    ''' DATE PLOT '''
    @deco_bokeh
    @bokeh_plot
    def bokeh_date_plot(self,**kwargs):
        """Create a date plot according to arguments.

        Parameters
        ----------
        input : pd.DataFrame
            The table the front end assembled: a 'date' column, a 'where' column,
            one column per variable of ``which``, and the 'colors' column
            ``deco_bokeh`` adds.
        which : list
            The variable(s) to draw against time, one line per variable and per
            location.
        title : str
            The title of the figure.
        mode : {'mouse', 'vline', 'hline'}
            How the hover tool follows the pointer.
        guideline : bool
            Whether to draw the guide lines.
        scale : {'linear', 'log'}
            The axis type the tab of that name carries.

        Notes
        -----
        The figures themselves and the logo watermark are not arguments a caller
        provides: ``deco_bokeh`` builds one figure per axis type and passes them in,
        under 'bokeh_figure_linear_date' and 'bokeh_figure_log_date'.
        """
        input = kwargs.get('input')
        which = kwargs.get('which')
        mode = kwargs.get('mode')
        guideline = kwargs.get('guideline')
        panels = []
        listfigs = []
        visu_bokeh().rollerJS()
        dbokeh_figure = {
            'linear': kwargs.get('bokeh_figure_linear_date'),
            'log': kwargs.get('bokeh_figure_log_date')
        }
        dicof={'title':kwargs.get('title')}
        legend = kwargs.get('legend', None)

        ay_type = kwargs.get('scale', None)

        if ay_type is None:
            ay_type = [i for i in self.av.d_graphicsinput_args['scale'] if i]
        if not isinstance(ay_type,list):
            ay_type = [ay_type]

        for axis_type in self.av.d_graphicsinput_args['scale']:
            fig = dbokeh_figure[axis_type]
            dicof['x_axis_type'] = 'datetime'
            dicof['y_axis_type'] = axis_type

            r_list=[]
            maxi=-1000
            line_style = ['solid', 'dashed', 'dotted', 'dotdash','dashdot']
            maxi, mini=0, 0
            tooltips=[]
            colors = list(input['colors'].unique())
            for idx,val in enumerate(which):
                fig.yaxis.axis_label = val
                for ldx,loc in enumerate(list(input['where'].unique())):
                    pyvoa = ColumnDataSource(input.loc[input['where'].isin([loc])])
                    if legend:
                        label = legend
                    else:
                        label = f"{loc}"
                        if len(which)>1:
                            label=f"{loc}, {val}"
                    r = fig.line(x = 'date', y = val, source = pyvoa,
                                     line_width = 3,
                                     color=colors[ldx],
                                     legend_label=label,
                                     hover_line_width = 4, name = val, line_dash=line_style[idx])
                    r_list.append(r)
                    maxi=max(maxi,np.nanmax(input[val]))
                    mini=max(mini,np.nanmin(input[val]))
                    tooltips.append([('where', '@where'), ('date', '@date{%F}'), (r.name, '@$name{0,0.0}')])
                    '''
                    if mini <0.01:
                        tooltips.append([('where', '@where'), ('date', '@date{%F}'), (r.name, '@$name')])
                    else:
                        tooltips.append([('where', '@where'), ('date', '@date{%F}'), (r.name, '@$name{0,0.0}')])
                    if isinstance(tooltips,tuple):
                        tooltips = tooltips[0]
                    '''
                # i += 1
            visu_bokeh().rollerJS()

            for i,r in enumerate(r_list):
                label = r.name
                tt = tooltips[i]
                formatters = {'where': 'printf', '@date': 'datetime', '@name':  'numeral'}
                hover=HoverTool(tooltips = tt, formatters = formatters, point_policy = "snap_to_data", mode = mode, renderers=[r])  # ,PanTool())
                fig.add_tools(hover)

                if guideline:
                    cross= CrosshairTool()
                    fig.add_tools(cross)

            if axis_type == 'linear' and maxi < 1e4 :
                fig.yaxis.formatter = BasicTickFormatter(use_scientific=False)
            #fig.legend.title=", ".join(which)
            fig.legend.ncols = len(which)
            fig.legend.visible = True
            fig.legend.background_fill_alpha = 0.6
            fig.legend.click_policy="hide"
            fig.legend.label_text_font_size = '8pt'
            fig.legend.spacing = 5
            fig.legend.location = "top_left"
            panel = TabPanel(child=Row(fig,kwargs['watermark']), title = axis_type)
            panels.append(panel)
            fig.xaxis.formatter = DatetimeTickFormatter(
                days = "%d/%m/%y", months = "%d/%m/%y", years = "%b %Y")
            fig.yaxis.formatter = visu_bokeh.timestenformatter()
            visu_bokeh().bokeh_legend(fig)

            listfigs.append(fig)
        self.set_listfigures(listfigs)
        tabs = Tabs(tabs = panels)
        return tabs

    ''' SPIRAL PLOT '''
    @deco_bokeh
    @bokeh_plot
    def bokeh_spiral_plot(self, **kwargs):
        """Draw one location's series as an Archimedean spiral.

        Each year is one turn, the day of the year giving the angle, so that
        seasonality shows up as alignment between successive turns. The value
        is drawn as a ribbon whose width straddles the baseline. The 29th of
        February is dropped so that a day number means the same date every
        year.

        Parameters
        ----------
        **kwargs
            the drawing arguments, including 'input' (a single
            location) and 'which'.

        Raises
        ------
        PyvoaError
            if the selection holds more than one location.
        """
        input = kwargs.get('input')
        which = kwargs.get('which')
        dicof={'title':kwargs.get('title')}
        dicof['match_aspect']=True

        bokeh_figure = kwargs.get('bokeh_figure_linear')#(x_range=[-borne, borne], y_range=[-borne, borne], **dicof)
        bokeh_figure.xaxis.visible = False
        bokeh_figure.yaxis.visible = False

        if len(input['where'].unique()) > 1 :
            raise PyvoaError('Can only display spiral for ONE location. I took the first one:', input['where'][0])
            input = input.loc[input['where'] == input['where'][0]].copy()
        input["dayofyear"]=input.date.dt.dayofyear
        input['year']=input.date.dt.year
        input['cases'] = input[which]

        K = 2*input[which].max()
        #drop bissextile fine tuning in needed in the future
        input = input.loc[~(input['date'].dt.month.eq(2) & input['date'].dt.day.eq(29))].reset_index(drop=True)
        input["dayofyear_angle"] = input["dayofyear"]*2 * np.pi/365
        input["r_baseline"] = input.apply(lambda x : ((x["year"]-2020)*2 * np.pi + x["dayofyear_angle"])*K,axis=1)
        size_factor = 16
        input["r_cas_sup"] = input.apply(lambda x : x["r_baseline"] + 0.5*x[which]*size_factor,axis=1)
        input["r_cas_inf"] = input.apply(lambda x : x["r_baseline"] - 0.5*x[which]*size_factor,axis=1)

        radius = 200
        polar_norm = radius/input["r_baseline"].max()
        def polar(theta,r,norm=polar_norm):
            """Convert an angle and a radius to x, y, scaled to the figure."""
            x = norm*r*np.cos(theta)
            y = norm*r*np.sin(theta)
            return x,y
        x_base,y_base=polar(input["dayofyear_angle"],input["r_baseline"])
        x_cas_sup,y_cas_sup=polar(input["dayofyear_angle"],input["r_cas_sup"])
        x_cas_inf,y_cas_inf=polar(input["dayofyear_angle"],input["r_cas_inf"])

        xcol,ycol=[],[]
        [ xcol.append([i,j]) for i,j in zip(x_cas_inf,x_cas_sup)]
        [ ycol.append([i,j]) for i,j in zip(y_cas_inf,y_cas_sup)]
        bokeh_figure.patches(xcol,ycol,color='blue',fill_alpha = 0.5)

        pyvoa = ColumnDataSource(data={
        'x': x_base,
        'y': y_base,
        'date': input['date'],
        'cases': input['cases']
        })
        bokeh_figure.line( x = 'x', y = 'y', source = pyvoa, legend_label = which[0] +', '+ input['where'][0],
                        line_width = 3, line_color = 'blue')
        circle = bokeh_figure.scatter(
                x='x',
                y='y',
                size=2,
                color='red',
                marker='circle',
                source=pyvoa
            )

        cases_custom = visu_bokeh().rollerJS()
        hover_tool = HoverTool(tooltips=[('Cases', '@cases{0,0}'), ('date', '@date{%F}')],
                               formatters={'Cases': 'printf', '@{cases}': cases_custom, '@date': 'datetime'},
                               renderers=[circle],
                               point_policy="snap_to_data")
        bokeh_figure.add_tools(hover_tool)

        outer_radius=250
        [bokeh_figure.annular_wedge(
            x=0, y=0, inner_radius=0, outer_radius=outer_radius, start_angle=i*np.pi/6,\
            end_angle=(i+1)*np.pi/6,fill_color=None,line_color='black',line_dash='dotted')
        for i in range(12)]

        label = ['January','February','March','April','May','June','July','August','September','October','November','December']
        xr,yr = polar(np.linspace(0, 2 * np.pi, 13),outer_radius,1)
        bokeh_figure.text(xr[:-1], yr[:-1], label,text_font_size="9pt", text_align="center", text_baseline="middle")

        bokeh_figure.legend.background_fill_alpha = 0.6
        bokeh_figure.legend.location = "top_left"
        bokeh_figure.legend.click_policy="hide"
        panel = TabPanel(child=Row(bokeh_figure,kwargs['watermark']))
        tabs = Tabs(tabs = [panel])
        return tabs

    ''' SCROLLINGMENU PLOT '''
    @deco_bokeh
    @bokeh_plot
    def bokeh_menu_plot(self, **kwargs):
        """Create a date plot with a scrolling menu of locations.

        Requires more than two locations.

        Parameters
        ----------
        input : pd.DataFrame
            The table the front end assembled: a 'date' column, a 'where' column,
            one column per variable of ``which``, and the 'colors' column
            ``deco_bokeh`` adds.
        which : list
            The variable(s) to draw against time. The menu picks the location.
        mode : {'mouse', 'vline', 'hline'}
            How the hover tool follows the pointer.
        guideline : bool
            Whether to draw the guide lines.

        Notes
        -----
        The figures themselves and the logo watermark are not arguments a caller
        provides: ``deco_bokeh`` builds one figure per axis type, titles them and
        passes them in, under 'bokeh_figure_linear_date' and
        'bokeh_figure_log_date'.
        """
        input = kwargs.get('input')
        which= kwargs.get('which')
        guideline = kwargs.get('guideline',self.av.d_graphicsinput_args['guideline'][0])
        # mode = kwargs.get('mode',self.av.d_graphicsinput_args['mode'][0])
        if isinstance(which,list):
            which=which[0]

        dbokeh_figure = {
            'linear': kwargs.get('bokeh_figure_linear_date'),
            'log': kwargs.get('bokeh_figure_log_date')
        }

        uniqloc = list(input['where'].unique())
        uniqloc.sort()
        if 'where' in input.columns and len(uniqloc) < 2:
            raise PyvoaError('What do you want me to do ? You have selected, only one country.'
                               'There is no sens to use this method. See help.')
        input = input[['date', 'where', which]]
        input = input.sort_values(by='where', ascending = True).reset_index(drop=True)

        mypivot = pd.pivot_table(input, index='date', columns='where', values=which)
        column_order = uniqloc
        mypivot = mypivot.reindex(column_order, axis=1)
        source = ColumnDataSource(mypivot)

        filter_data1 = mypivot[[uniqloc[0]]].rename(columns={uniqloc[0]: 'cases'})
        pyvoa1 = ColumnDataSource(filter_data1)

        filter_data2 = mypivot[[uniqloc[1]]].rename(columns={uniqloc[1]: 'cases'})
        pyvoa2 = ColumnDataSource(filter_data2)

        visu_bokeh().rollerJS()
        #hover_tool = HoverTool(tooltips=[(which, '@which{0,0.0}'), ('date', '@date{%F}')],
        #                       formatters={which: 'printf', '@{which}': cases_custom, '@date': 'datetime'},
        #                       mode = mode, point_policy="snap_to_data")  # ,PanTool())

        panels = []
        for axis_type in self.av.d_graphicsinput_args['scale']:
            fig = dbokeh_figure[axis_type]
            # 8.00e+1 otherwise: the ×10 notation of the other time series
            fig.yaxis[0].formatter = visu_bokeh.timestenformatter()
            fig.xaxis.formatter = DatetimeTickFormatter(
                days = "%d/%m/%y", months = "%d/%m/%y", years = "%b %Y")

        #    bokeh_figure.add_tools(hover_tool)
            if guideline:
                cross= CrosshairTool()
                fig.add_tools(cross)
            def add_line(pyvoa, options, init, color, fig=fig):
                """Add one selectable series to the figure.

                Builds the Select widget and the line it drives, wired together by a
                javascript callback so that changing the selection swaps the data
                without a round trip to python.

                Returns
                -------
                tuple
                    (the Select widget, its legend item).
                """
                s = Select(options = options, value = init)
                r = fig.line(x = 'date', y = 'cases', source = pyvoa, line_width = 3, line_color = color)
                li = LegendItem(label = init, renderers = [r])
                s.js_on_change('value', CustomJS(args={'s0': source, 's1': pyvoa, 'li': li},
                                                 code="""
                                            var c = cb_obj.value;
                                            var y = s0.data[c];
                                            s1.data['cases'] = y;
                                            li.label = {value: cb_obj.value};
                                            s1.change.emit();
                                     """))
                return s, li

            s1, li1 = add_line(pyvoa1, uniqloc, uniqloc[0], self.scolors[0])
            s2, li2 = add_line(pyvoa2, uniqloc, uniqloc[1], self.scolors[1])
            fig.add_layout(Legend(items = [li1, li2]))
            fig.yaxis.axis_label = which
            fig.legend.location = 'top_left'
            layout = row(column(row(s1, s2), row(fig)))
            panel = TabPanel(child=Row(layout,kwargs['watermark']), title = axis_type)
            panels.append(panel)

        tabs = Tabs(tabs = panels)
        return tabs

    ''' YEARLY PLOT '''
    @deco_bokeh
    @bokeh_plot
    def bokeh_yearly_plot(self,**kwargs):
        """Create a yearly plot according to arguments.

        Draws every year of the series on the same twelve-month axis, so that the
        seasons can be compared.

        Parameters
        ----------
        input : pd.DataFrame
            The table the front end assembled: a 'date' column, a 'where' column,
            one column per variable of ``which``, and the 'colors' column
            ``deco_bokeh`` adds.
        which : list
            The variable(s) to draw, one curve per year.
        mode : {'mouse', 'vline', 'hline'}
            How the hover tool follows the pointer.
        guideline : bool
            Whether to draw the guide lines.

        Notes
        -----
        The figures themselves and the logo watermark are not arguments a caller
        provides: ``deco_bokeh`` builds one figure per axis type, titles them and
        passes them in, under 'bokeh_figure_yearly' and 'bokeh_figure_yearly_log'.
        """
        input = kwargs['input']
        which = kwargs['which']
        guideline = kwargs.get('guideline',self.av.d_graphicsinput_args['guideline'][0])
        mode = kwargs.get('mode',self.av.d_graphicsinput_args['mode'][0])
        dbokeh_figure = {
            'linear': kwargs.get('bokeh_figure_yearly'),
            'log': kwargs.get('bokeh_figure_yearly_log')
        }

        input = input.loc[input['where'] == input['where'][0]].copy()

        panels = []
        listfigs = []
        visu_bokeh().rollerJS()
        #drop bissextile fine tuning in needed in the future
        input = input.loc[~(input['date'].dt.month.eq(2) & input['date'].dt.day.eq(29))].reset_index(drop=True)
        input.loc[:,'allyears']=input['date'].apply(lambda x : x.year)
        input['allyears'] = input['allyears'].astype(int)
        input.loc[:,'dayofyear']= input['date'].apply(lambda x : x.dayofyear)
        allyears = list(input.allyears.unique())

        for axis_type in self.av.d_graphicsinput_args['scale']:

            fig = dbokeh_figure[axis_type]
            input['cases']=input[which]
            colors = itertools.cycle(self.lcolors)
            for loc in list(input['where'].unique()):
                for year in allyears:
                    df = input.loc[(input['where'] == loc) & (input['date'].dt.year.eq(year))].reset_index(drop=True)
                    if df.empty:
                        continue
                    pyvoa = ColumnDataSource(df)
                    leg = f"{year} {loc}"
                    r = fig.line(
                        x='dayofyear', y='cases', source=pyvoa,
                        color=next(colors), line_width=3,
                        legend_label=leg, hover_line_width=4, name='cases'
                    )
                    #maxi=max(maxi,np.nanmax(pyvoa.data['cases']))

            tooltips = [('where', '@rolloverdisplay'), ('date', '@date{%F}'), ('Cases', '@cases{0,0}')]
            formatters = {'where': 'printf', '@date': 'datetime', '@name': 'printf'}
            hover=HoverTool(tooltips = tooltips, formatters = formatters, point_policy = "snap_to_data", mode = mode)  # ,PanTool())
            fig.add_tools(hover)
            if guideline:
                cross= CrosshairTool()
                fig.add_tools(cross)


            fig.yaxis.formatter = BasicTickFormatter(use_scientific=False)
            fig.yaxis.axis_label = which[0]
            fig.legend.label_text_font_size = "12px"
            panel = TabPanel(child=Row(fig,kwargs['watermark']), title = axis_type)
            panels.append(panel)
            fig.legend.background_fill_alpha = 0.6

            fig.legend.location = "top_left"
            fig.legend.click_policy="hide"

            # minyear = input.date.min().year

            months = pd.date_range("2023-01-01", "2023-12-01", freq="MS")
            month_doys = months.dayofyear
            month_labels = months.strftime("%b")
            fig.xaxis.ticker = list(month_doys)
            fig.xaxis.major_label_overrides = dict(zip(month_doys, month_labels))
            visu_bokeh().bokeh_legend(fig)
            listfigs.append(fig)

        tooltips = [('where', '@rolloverdisplay'), ('date', '@date{%F}'), (r.name, '@$name{0,0.0}')]
        formatters = {'where': 'printf', '@date': 'datetime', '@name': 'printf'}
        hover=HoverTool(tooltips = tooltips, formatters = formatters, point_policy = "snap_to_data", mode = mode, renderers=[r])  # ,PanTool())
        fig.add_tools(hover)
        if guideline:
            cross= CrosshairTool()
            fig.add_tools(cross)
        self.set_listfigures(listfigs)
        tabs = Tabs(tabs = panels)
        return tabs

    ''' VERTICAL HISTO '''
    def decodateslider(func):
        """Decorate adding a date slider to a chart.

        Wires a slider to the figure so the drawn date can be moved through the
        series: maps, histograms by location and pie charts. The chart opens on
        the last date, with the slider at its end, and a histogram or a pie
        chart shows the maxcountrydisplayed locations ranked by value at every
        date, ties by name as ``tools.rank_locations`` ranks them, and a pie
        chart gathers the other locations, and those under
        ``tools.PIE_MINSHARE`` of the total, into a 'SumOthers' slice, as it
        does without the slider. A map holds one shape per location, which the callback colours
        with the value of its own location at the date chosen. The default
        title, which ends on the date, follows the slider, and the colour bar
        labels its ticks from the range of that date: plainly between 0.001
        and 999, over a power of ten otherwise. The histogram by value does
        not go through this decorator and
        ignores the slider. Bokeh only; front refuses 'dateslider' for other
        backends.
        """
        @wraps(func)
        def inner_decodateslider(self, **kwargs):
            """Attach the slider to the figure, then draw."""
            input = kwargs['input']
            dateslider = kwargs.get('dateslider')
            maxcountrydisplayed= kwargs['maxcountrydisplayed']
            which  = kwargs.get('which')
            bokeh_figure_linear = kwargs.get('bokeh_figure_linear')
            bokeh_figure_log = kwargs.get('bokeh_figure_log')
            bokeh_figure_map = kwargs.get('bokeh_figure_map')

            # the map is framed on every location, pink ones included, as the
            # matplotlib map is
            input_all = input
            input_missing = input[
                ~input['from_db'].astype(bool)
                ]
            input = input[
                input['from_db'].astype(bool)
                ]

            if isinstance(which,list):
                which = which[0]
                kwargs['which'] = which

            lhist = ['bokeh_pie','bokeh_horizonhisto']

            ymax = self.figure_height

            if func.__name__ in lhist:
                input = self.addcolumnshisto(input,which,maxcountrydisplayed)
                yrange = Range1d(min(input['bottom']), max(input['top']))

            if func.__name__ == 'bokeh_map':
                input['cases']=input[which]
                input_dates = input.drop(columns='geometry').copy()
                if 'date' in input.columns:
                    # one feature per location, on the last date: the slider
                    # brings the values of the other dates from its frames,
                    # matched on 'where'. Every date with its geometry made
                    # the page hundreds of megabytes long.
                    input = input[input['date'] == input['date'].max()].drop(columns='date')
                geocolumndatasrc = GeoJSONDataSource(geojson = input.to_json())
            else:
                input_dates = input.copy()

            invViridis256 = Viridis256[::-1]
            maxi = float('nan') if input_dates.empty else max(input_dates[which])

            color_mapper = LinearColorMapper(palette = invViridis256, low=0, high=maxi, nan_color='#ffffff')
            color_bar = ColorBar(title=which,color_mapper=color_mapper, label_standoff=4, bar_line_cap='round',
                             border_line_color=None, location=(0, 0), orientation='horizontal',
                             ticker=BasicTicker())

            # The labels are worked out from the ticks drawn, not from the
            # maximum of the first date: the slider moves the range, and a
            # power of ten and one decimal fixed beforehand wrote a small range
            # as 0.0×10³ 0.0×10³ 0.1×10³. As scientific_label() does for the
            # map labels, the ticks are written plainly while the largest lies
            # between 0.001 and 999, and over one power of ten otherwise; the
            # decimals are those the spacing of the ticks needs.
            color_bar.formatter = CustomJSTickFormatter(code="""
                const top = Math.max(...ticks.map(t => Math.abs(t)));
                const exp = (top === 0) ? 0 : Math.floor(Math.log10(top));
                const plain = (exp >= -3 && exp <= 2);
                const scale = plain ? 1 : Math.pow(10, exp);
                const step = ticks.length > 1 ? Math.abs(ticks[1] - ticks[0]) / scale : 1;
                const decimals = step > 0 ? Math.min(6, Math.max(0, -Math.floor(Math.log10(step) + 1e-9))) : 0;
                const val = (tick / scale).toFixed(decimals);
                if (plain) return val;
                return val + "×10" + String(exp).split('').map(d => '⁰¹²³⁴⁵⁶⁷⁸⁹'[d] || '⁻').join('');
            """)
            bokeh_figure_map.add_layout(color_bar, 'below')
            if 'show_values' in kwargs.get('typeofmap'):
                from bokeh.models import CustomJS, LabelSet

                # same coordinates as the patches drawn above (not gdf, which is
                # reprojected only to measure the extent)
                pts = input.geometry.representative_point()
                # with the date slider input_dates holds every date, and a
                # location then appears once per date: the labels give the
                # last one, the date the map opens on
                last_date = input_dates.loc[input_dates['date'] == input_dates['date'].max()]
                labelsrc = ColumnDataSource(data={
                    'x': pts.x.tolist(),
                    'y': pts.y.tolist(),
                    'where': input['where'].tolist(),
                    'label': [scientific_label(v) for v in last_date.set_index('where')[which]
                              .reindex(input['where']).tolist()],
                })
                bokeh_figure_map.add_layout(LabelSet(
                    x='x', y='y', text='label', source=labelsrc,
                    text_align='center', text_baseline='middle',
                    text_font_size='8px', text_color='black',
                    background_fill_color='white', background_fill_alpha=0.6,
                ))

            if dateslider:
                input_dates = input_dates.sort_values(by=['date', 'where'])
                input_dates['date'] = input_dates['date'].dt.strftime("%d/%m/%Y")
                unique_dates = input_dates['date'].drop_duplicates().tolist()
                # unique_where = input_dates['where'].unique().tolist()
                frames = []
                cols = list(input_dates.columns)
                frames = []
                #unique_dates = unique_dates[::-1]

                for d in unique_dates:
                    df_d = rank_locations(input_dates[input_dates['date'] == d], which)
                    df_d = df_d[cols]
                    if df_d.empty:
                        frame = {c: [] for c in cols}
                        frames.append(frame)
                        continue

                    frame = {}
                    for c in list(df_d.columns):
                        if c in df_d.columns:
                            frame[c] = df_d[c].tolist()
                        else:
                            frame[c] = []
                    frames.append(frame)

                # the last date in time: the dates are strings by now, and the
                # max() of '31/08/2026' and '09/10/2026' is the August one
                input_dates = input_dates.loc[input_dates.date==unique_dates[-1]]
                if func.__name__ in lhist:
                    # the chart drawn before the slider moves: the locations
                    # ranked by value and capped, as the slider callback does,
                    # not in alphabetical order with every location stacked
                    # on the maxcountrydisplayed slots
                    if func.__name__ == 'bokeh_pie':
                        # the other locations make one slice, as without the
                        # slider, so that the shares are those of the whole
                        input_dates = gather_others(input_dates, which, maxcountrydisplayed, PIE_MINSHARE)
                    else:
                        input_dates = rank_locations(input_dates, which).head(maxcountrydisplayed)
                    input_dates = self.addcolumnshisto(input_dates,which,maxcountrydisplayed)
                    input_dates = self.addcolumnspie(input_dates,which)
                    yrange = Range1d(min(input_dates['bottom']), max(input_dates['top']))

                columndatasrc = ColumnDataSource(data = input_dates)

                from bokeh.models import CustomJS, Div, Slider
                # the slider starts on the date drawn, the last one
                slider = Slider(start=0, end=max(0, len(frames)-1), value=max(0, len(frames)-1), step=1, title="Date index", width=300)
                date_display = Div(text=f"<b>{unique_dates[0]}</b>", width=300)

                jsfile = Path(__file__).parent / "js/slider_callback.js"
                with open(jsfile, encoding='utf-8') as f:
                    slider_code = f.read()

                # the default title ends on the date drawn, '(09/10/2026)': it
                # follows the slider. A title of the caller's own is left as is.
                # The figures go to the callback, not their Title objects, which
                # the drawing methods replace when they set the title again.
                title = kwargs.get('title') or ''
                last = '(' + unique_dates[-1] + ')'
                titleprefix = title[:-len(last)] if title.endswith(last) else ''
                if func.__name__ == 'bokeh_map':
                    titlefigs = [bokeh_figure_map]
                else:
                    titlefigs = [bokeh_figure_linear, bokeh_figure_log]

                slider_callback = CustomJS(
                        args={
                            'frames': frames,
                            'sourcemap': geocolumndatasrc if func.__name__ == 'bokeh_map' else columndatasrc,
                            'sourcehisto': columndatasrc,
                            'which': which,
                            'dates': unique_dates,
                            'div': date_display,
                            'maxcountrydisplayed': maxcountrydisplayed,
                            'ylabellinear': bokeh_figure_linear.yaxis[0],
                            'ylabellog': bokeh_figure_log.yaxis[0],
                            'ymax': ymax,
                            'color_mapperjs': color_mapper,
                            'titlefigs': titlefigs,
                            'ispie': func.__name__ == 'bokeh_pie',
                            'minshare': PIE_MINSHARE,
                            'titleprefix': titleprefix,
                        },
                        code=slider_code)

                slider.js_on_change('value', slider_callback)
                toggl = Toggle(label='► Play', active=False, button_type="success", height=30, width=70)
                # CustomJS pour démarrer/arrêter l'animation
                jsfile = Path(__file__).parent / "js/animation_callback.js"
                with open(jsfile, encoding='utf-8') as f:
                    animation_code = f.read()
                toggle_callback = CustomJS(args={'slider': slider}, code=animation_code)
                toggl.js_on_change('active', toggle_callback)

                from bokeh.models import Div
                date_display = Div(text=f"<b>{unique_dates[-1]}</b>", width=300)
                # Mettre à jour le Div depuis le slider (JS)
                slider_date_div_cb = CustomJS(args={'div': date_display, 'dates': unique_dates},
                code="""
                  const i = cb_obj.value;
                  div.text = "<b>" + dates[i] + "</b>";
                  """)

                slider.js_on_change('value', slider_date_div_cb)
                controls = column(toggl, slider, date_display)
                kwargs['controls'] = controls
            else:
                input_dates = input_dates.loc[input_dates.date==input_dates.date.max()]
                input_dates = self.addcolumnspie(input_dates,which)
                columndatasrc = ColumnDataSource(data = input_dates)

            if func.__name__ == 'bokeh_map':
                # total_bounds skips the empty geometries
                xmin, ymin, xmax, ymax = input_all.total_bounds
                pad_x,pad_y=0.,0.
                if len(input_all) > 10:
                    pad_x = (xmax - xmin) * 0.05
                    pad_y = (ymax - ymin) * 0.05
                    bokeh_figure_map.x_range.bounds = (xmin - pad_x, xmax + pad_x)
                    bokeh_figure_map.y_range.bounds = (ymin - pad_y, ymax + pad_y)
                else:
                    zoom = 2
                    dx = (xmax - xmin)
                    dy = (ymax - ymin)
                    padding_x = dx * zoom
                    padding_y = dy * zoom
                    xmin -= padding_x
                    xmax += padding_x
                    ymin -= padding_y
                    ymax += padding_y

                bokeh_figure_map.x_range.start = xmin - pad_x
                bokeh_figure_map.x_range.end   = xmax + pad_x
                bokeh_figure_map.y_range.start = ymin - pad_y
                bokeh_figure_map.y_range.end   = ymax + pad_y
                # the frame, not the canvas, gets the ratio of the extent: the
                # colour bar and the note laid out below take their height from
                # the canvas, which squashed the map, and match_aspect does not
                # apply to ranges given explicitly
                # the short side is 350 px, unless that would take the long
                # side past 800 px, which is then held at 800 px
                ratio = (ymax - ymin + 2 * pad_y) / (xmax - xmin + 2 * pad_x)
                short, longest = 350, 800
                stretch = max(ratio, 1 / ratio)
                long_side = min(short * stretch, longest)
                short_side = long_side / stretch
                if ratio < 1:  # wider than tall
                    bokeh_figure_map.frame_width = int(long_side)
                    bokeh_figure_map.frame_height = int(short_side)
                else:          # taller than wide
                    bokeh_figure_map.frame_width = int(short_side)
                    bokeh_figure_map.frame_height = int(long_side)

                _min_col, _max_col = min_max_range(np.nanmin(input_dates[which]),np.nanmax(input_dates[which]))
                if not input_missing.empty:
                    # one pink shape per location, not one per date
                    input_missing=input_missing.drop_duplicates(subset='where').drop(columns='date')
                    geo_missing = GeoJSONDataSource(
                        geojson=input_missing.to_json()
                    )

                    missing_renderer = bokeh_figure_map.patches(
                        'xs',
                        'ys',
                        source=geo_missing,
                        fill_color = '#FCE4EC',
                        line_color='black',
                        line_width=0.2
                    )
                    bokeh_figure_map.add_layout(
                        Title(text="In pink: no data available", text_color='Pink', text_font_size='12px', align='center'),
                        'below'
                    )
                    hover_missing = HoverTool(
                    renderers=[missing_renderer],
                    tooltips=[
                        ("location", "@where"),
                        ("Statut", "No data available"),
                    ],
                    point_policy='follow_mouse',    # recommandé pour les patches
                    )

                    bokeh_figure_map.add_tools(hover_missing)

                main_renderer = bokeh_figure_map.patches('xs', 'ys', source = geocolumndatasrc,
                                fill_color = {'field': 'cases', 'transform': color_mapper},
                                line_color = 'black', line_width = 0.2, fill_alpha = 1)


                kwargs['main_renderer'] = main_renderer
                kwargs['geocolumndatasrc'] = geocolumndatasrc

            if func.__name__ in lhist:
                kwargs['yrange']=yrange

            kwargs['columndatasrc'] = columndatasrc
            kwargs['color_mapper'] = color_mapper
            kwargs['input'] = input

            return func(self, **kwargs)
        return inner_decodateslider

    def value_histo(self, input, which, bins):
        """Bin the values of one date for the histogram by value.

        Parameters
        ----------
        input : pd.DataFrame
            The rows of one date: the locations kept and their 'SumOthers'.
        which : str
            The column holding the value.
        bins : int or None
            The number of bins; 11 when None, 2 when every value is the same.

        Returns
        -------
        pd.DataFrame
            One row per bin: its 'left' and 'right' edges, 'middle_bin', the
            count as 'top', the 'contributors' and the bar colour, the same
            for a bin of a given rank at every date.
        """
        min_val = input[which].min()
        max_val = input[which].max()

        if not bins:
            if len(input[which].unique()) == 1:
                bins = 2
                min_val = 0.
            else:
                bins = 11

        # Dead assignment kept for the record: the bin width is implied by the
        # linspace below, which is what the histogram actually uses.
        # delta = (max_val - min_val) / bins

        interval = np.linspace(
            min_val,
            max_val,
            bins + 1
        )

        contributors = {i: [] for i in range(bins)}

        for i in range(len(input)):
            value = input.iloc[i][which]

            rank = bisect.bisect_right(interval, value) - 1

            if rank < 0:
                rank = 0
            elif rank >= bins:
                rank = bins - 1

            contributors[rank].append(
                str(input.iloc[i]['where'])
            )

        contributors = dict(sorted(contributors.items()))

        lcolors = itertools.cycle(self.lcolors)
        return pd.DataFrame({
                'left': interval[:-1],
                'right': interval[1:],
                'middle_bin': [
                    format((i + j) / 2, ".1f")
                    for i, j in itertools.pairwise(interval)
                ],
                'top': [
                    len(contributors[i])
                    for i in range(bins)
                ],
                'contributors': [
                    ', '.join(contributors[i])
                    for i in range(bins)
                ],
                'colors': [
                    next(lcolors)
                    for _ in range(bins)
                ]
            })

    @deco_bokeh
    def bokeh_histo(self, **kwargs):
        """Create a 1D histogram by value according to arguments.

        With 'dateslider', the histogram of every date is binned beforehand,
        from the locations ``tools.gather_others`` keeps at that date, as
        without the slider; the chart opens on the last date, and the slider
        swaps the bins, the axes and the date of the default title.

        Parameters
        ----------
        input : pd.DataFrame
            The table the front end assembled: a 'date' column, a 'where' column,
            one column per variable of ``which``, and the 'colors' column
            ``deco_bokeh`` adds. One date, the locations kept and their
            'SumOthers', without the slider; every date and location with it.
        which : str
            The variable whose values are binned. The visualizer has already
            reduced a list to its single element by this point.
        bins : int
            The number of bins. Defaults to the value declared in the keyword
            catalogue, ten.
        dateslider : bool
            Add a slider over the dates.
        maxcountrydisplayed : int
            How many locations are binned at a date with the slider, the
            others making 'SumOthers'.

        Notes
        -----
        The figures themselves and the logo watermark are not arguments a caller
        provides: ``deco_bokeh`` builds one figure per axis type and passes them in,
        under 'bokeh_figure_linear' and 'bokeh_figure_loglog'.
        """
        input = kwargs.get('input')
        bins = kwargs.get('bins', self.av.d_graphicsinput_args['bins'])
        which  = kwargs.get('which')
        if isinstance(which,list):
            which = which[0]
        dateslider = kwargs.get('dateslider')

        dfigures = {
                    'linear':kwargs.get('bokeh_figure_linear'),
                    'loglog':kwargs.get('bokeh_figure_loglog')
                    }

        if dateslider:
            days = sorted(input['date'].unique())
            dates = [pd.Timestamp(d).strftime("%d/%m/%Y") for d in days]
            frames = [self.value_histo(
                          gather_others(input[input['date'] == d], which,
                                        kwargs['maxcountrydisplayed']),
                          which, bins)
                      for d in days]
            frame_histo = frames[-1]
        else:
            frame_histo = self.value_histo(input, which, bins)
        source = ColumnDataSource(frame_histo)

        #tooltips = """
        #<div style="width: 400px">
        #<b>Middle value:</b> @middle_bin <br>
        #<b>Contributors:</b> @contributors{safe} <br>
        #</div>
        #"""
        tooltips = """
        <b>Middle value:</b> @middle_bin <br>
        <b>Contributors:</b> @contributors{safe} <br>
        """
        hover_tool = HoverTool(tooltips = tooltips)
        panels = []
        bottom = 0
        _x_axis_type, y_axis_type, axis_type_title = 3 * ['linear']
        axis_t = ["linear", "loglog"]

        for axis_type in axis_t:
            fig = dfigures[axis_type]
            fig.yaxis.axis_label = 'frequency'
            fig.xaxis.axis_label = which
            if axis_type == 'loglog':
                _x_axis_type, y_axis_type = 'log', 'log'
                axis_type_title = 'loglog'

            fig.add_tools(hover_tool)
            fig.x_range = Range1d(frame_histo['left'].iloc[0], frame_histo['right'].iloc[-1])
            fig.y_range = Range1d(0, 1.05 * frame_histo['top'].max())

            if y_axis_type == "log":
                bottom = 0.0001
                fig.y_range = Range1d(0.001, 10 * frame_histo['top'].max())

            fig.quad(source=source, top='top', bottom=bottom, left='left', \
                             right='right', fill_color='colors')
            panel = TabPanel(child=Row(fig,kwargs['watermark']), title=axis_type_title)
            panels.append(panel)
        tabs = Tabs(tabs=panels)

        if dateslider:
            from bokeh.models import CustomJS, Slider

            # the default title ends on the date drawn: it follows the slider
            title = kwargs.get('title') or ''
            last = '(' + dates[-1] + ')'
            titleprefix = title[:-len(last)] if title.endswith(last) else ''
            slider = Slider(start=0, end=max(0, len(frames)-1), value=max(0, len(frames)-1),
                            step=1, title="Date index", width=300)
            date_display = Div(text=f"<b>{dates[-1]}</b>", width=300)
            jsfile = Path(__file__).parent / "js/histo_value_callback.js"
            with open(jsfile, encoding='utf-8') as f:
                slider_code = f.read()
            slider.js_on_change('value', CustomJS(
                args={
                    'frames': [frame.to_dict(orient='list') for frame in frames],
                    'source': source,
                    'dates': dates,
                    'div': date_display,
                    'figlinear': dfigures['linear'],
                    'figlog': dfigures['loglog'],
                    'titleprefix': titleprefix,
                },
                code=slider_code))
            toggl = Toggle(label='► Play', active=False, button_type="success", height=30, width=70)
            jsfile = Path(__file__).parent / "js/animation_callback.js"
            with open(jsfile, encoding='utf-8') as f:
                animation_code = f.read()
            toggl.js_on_change('active', CustomJS(args={'slider': slider}, code=animation_code))
            tabs = column(column(toggl, slider, date_display), tabs)
        return tabs

    ''' VERTICAL HISTO '''
    @deco_bokeh
    @decodateslider
    def bokeh_horizonhisto(self, **kwargs):
        # input = kwargs.get('input')
        """Draw a horizontal bar chart, one bar per location.

        Bars are ranked by value and labelled with it. Only maxcountrydisplayed
        locations are shown at a time, the rest reachable through the widget.

        Parameters
        ----------
        **kwargs
            the drawing arguments, including 'which', the column
            data source, and optionally 'dateslider'.

        Returns
        -------
        The bokeh figure.
        """
        which=kwargs['which']
        columndatasrc = kwargs.get('columndatasrc')
        # which = kwargs.get('which')

        # mode = kwargs.get('mode')
        dateslider = kwargs.get('dateslider')
        controls = kwargs.get('controls', None)
        title = kwargs['title']
        dbokeh_figure = {
            'linear': kwargs.get('bokeh_figure_linear'),
            'log': kwargs.get('bokeh_figure_log')
        }

        new_panels = []

        for axis_type in self.av.d_graphicsinput_args['scale']:
            fig = dbokeh_figure[axis_type]
            fig.y_range = kwargs['yrange']
            fig.xaxis.axis_label = which

            ytick_loc = [int(i) for i in columndatasrc.data['horihistotexty']]
            fig.yaxis[0].ticker = ytick_loc
            label_dict = dict(zip(ytick_loc,[x for x in columndatasrc.data['where']]))

            #if kwargs['kwargsuser']['where']==[''] and 'sumall' in kwargs['kwargsuser']['option']:
            #    label_dict = {ytick_loc[0]:'sum all location'}

            fig.yaxis[0].major_label_overrides = label_dict


            left = 0.01 if axis_type == 'log' else 'left'
            epslion = 0.01 if axis_type == 'log' and min(columndatasrc.data['left']) == 0 else 0.0
            minn = min(columndatasrc.data['left']) + epslion
            maxx = 1.15*max(columndatasrc.data['right'])
            fig.x_range.start = minn
            fig.x_range.end = maxx
            fig.title = title
            fig.quad(
                source=columndatasrc,
                top='top',
                bottom='bottom',
                left=left,
                right='right',
                color='colors',
                line_color='black',
                line_width=1,
                hover_line_width=2,
            )
            '''
            labels = LabelSet(
                x='horihistotextx',
                y='horihistotexty',
                x_offset=5,
                y_offset=-4,
                text='horihistotext',
                source=columndatasrc,
                text_font_size='10px',
                text_color='black'
            )
            fig.add_layout(labels)
            '''
            visu_bokeh().rollerJS()
            hover_tool = HoverTool(
                tooltips=[('where', '@where'), ('cases', '@right{0,0}')]
            )
            fig.add_tools(hover_tool)
            panel = TabPanel(child=Row(fig,kwargs['watermark']), title=axis_type)
            new_panels.append(panel)

        tabs = Tabs(tabs=new_panels)

        if dateslider:
            layout = column(controls, tabs)
            tabs = layout
        return tabs

    def addcolumnshisto(self,mypd,which,maxcountrydisplayed):
        """Add the geometry columns a horizontal bar chart needs.

        Computes each bar's left, right, top and bottom edges, and the position
        and text of its label, so the chart can be drawn from plain rectangles.

        Parameters
        ----------
        mypd : pd.DataFrame
            one row per location.
        which : str
            the column holding the value.
        maxcountrydisplayed : int
            how many bars fit on screen at once.

        Returns
        -------
        pd.DataFrame
            mypd with the drawing columns added.
        """
        ymax = self.figure_height
        mypd['left'] = mypd[which]
        mypd['right'] = mypd[which]
        def _fmt(v):
            """Format a bar label.

            Three significant digits for very large or very small values, two decimals
            otherwise.
            """
            fv = float(v)
            if fv == 0:
                return '0'
            if abs(fv) >= 1.e4 or (abs(fv) > 0 and abs(fv) < 0.01):
                return f'{fv:.3g}'
            return str(round(fv, 2))

        mypd['horihistotext'] = mypd['right'].apply(_fmt)
        mypd['horihistotext'] = [str(i) for i in mypd['horihistotext']]
        mypd['left'] = mypd['left'].apply(lambda x: min(x, 0))
        mypd['right'] = mypd['right'].apply(lambda x: max(x, 0))
        mypd['horihistotextx'] = mypd['right']
        indices = [i % maxcountrydisplayed for i in range(len(mypd))]
        mypd['top'] = [ymax * (maxcountrydisplayed - i) / maxcountrydisplayed + 0.5 * ymax / maxcountrydisplayed for i in indices]
        mypd['bottom'] = [ymax * (maxcountrydisplayed- i) / maxcountrydisplayed- 0.5 * ymax / maxcountrydisplayed for i in indices]
        mypd['horihistotexty'] = mypd['bottom'] + 0.5*ymax/maxcountrydisplayed
        mypd['horihistotextx'] = mypd['right']
        return mypd

    ''' PIE '''
    def addcolumnspie(self,df,column_name):
        """Add the angle columns a pie chart needs.

        Turns each value into its share of the total and into the start and end
        angles of its wedge.

        Parameters
        ----------
        df : pd.DataFrame
            one row per location.
        column_name : str
            the column holding the value.

        Returns
        -------
        pd.DataFrame
            df with 'percentage', 'angle', 'starts' and 'ends'.
        """
        df = df.copy()
        column_sum = df[column_name].sum()
        df['percentage'] = df[column_name]/column_sum

        percentages = [0]  + df['percentage'].cumsum().tolist()
        df['angle'] = (df[column_name]/column_sum)*2 * np.pi
        df['starts'] = [p * 2 * np.pi for p in percentages[:-1]]
        df['ends'] = [p * 2 * np.pi for p in percentages[1:]]
        df['diff'] = (df['ends'] - df['starts'])
        df['middle'] = df['starts']+np.abs(df['ends']-df['starts'])/2.
        df['cos'] = np.cos(df['middle']) * 0.9
        df['sin'] = np.sin(df['middle']) * 0.9

        df['text_size'] = '8pt'

        df['textdisplayed'] = df['where'].str.pad(36, side = "left")
        df['textdisplayed2'] =  ['      '+str(round(100*i,1))+'%' for i in df['percentage']]
        #df.loc[df['diff'] <= np.pi/20,'textdisplayed']=''
        #df.loc[df['diff'] <= np.pi/20,'textdisplayed2']=''
        return df

    @deco_bokeh
    @decodateslider
    def bokeh_pie(self, **kwargs):
        """Create a pie chart according to arguments.

        Parameters
        ----------
        columndatasrc : bokeh.models.ColumnDataSource
            The slices to draw -- one row per location, with its angle, its
            colour and its share -- as the histogram decorator prepared them.
            This chart is given that source rather than the table itself.
        which : str
            The variable whose share each location takes a slice of. The
            visualizer has already reduced a list to its single element here.
        mode : {'mouse', 'vline', 'hline'}
            How the hover tool follows the pointer.
        dateslider : bool
            Whether a slider over the dates is drawn beside the chart.
        controls : bokeh widgets, optional
            The widgets to lay out beside the chart, the date slider among them.

        Notes
        -----
        The figures themselves and the logo watermark are not arguments a caller
        provides: ``deco_bokeh`` builds one figure per axis type and passes them in,
        under 'bokeh_figure_linear'.
        """
        columndatasrc = kwargs.get('columndatasrc')
        fig = kwargs.get('bokeh_figure_linear')
        controls = kwargs.get('controls', None)
        dateslider = kwargs.get('dateslider')
        mode = kwargs.get('mode')
        which=kwargs.get('which')

        # taille et apparence
        fig.height = 450
        fig.width = 450
        fig.x_range = Range1d(-1.1, 1.1)
        fig.y_range = Range1d(-1.1, 1.1)

        for ax in fig.axis:
            ax.visible = False

        fig.xgrid.grid_line_color = None
        fig.ygrid.grid_line_color = None

        fig.wedge(
            x=0, y=0, radius=1.0, line_color='#E8E8E8',
            start_angle=cumsum('angle', include_zero=True),
            end_angle=cumsum('angle'),
            fill_color='colors',
            legend_field='where',
            source=columndatasrc
        )
        fig.legend.visible = False

        labels = LabelSet(
            x=0, y=0,
            text='textdisplayed',
            angle=cumsum('angle', include_zero=True),
            text_font_size="10pt",
            source=columndatasrc
        )
        from bokeh.models import Label
        labeltitre = Label(
            x=0.8, y=0.95,
            text=which,
            text_align="right",
            text_font_size="12px",
            text_font_style="bold",
            text_color="black"
        )

        cases_custom = visu_bokeh().rollerJS()
        # the share of each slice, which the chart itself does not write: its
        # 'percentage' column is a fraction, in the slider's data as well
        hover_tool = HoverTool(
            # tooltips=[('where', '@where'), ('cases', '@right{0,0}')],
            tooltips=[('where', '@where'), ('cases', '@right{0,0}'),
                      ('share', '@percentage{0.0%}')],
            formatters={'where': 'printf', '@{cases}': cases_custom},
            mode=mode, point_policy="snap_to_data"
        )
        fig.add_tools(hover_tool)

        fig.add_layout(labels)
        fig.add_layout(labeltitre)
        #fig.add_layout(labels2)
        fig = Row(fig,kwargs['watermark'])
        if dateslider:
            layout = column(controls, fig)
            return layout
        return fig

    @deco_bokeh
    @decodateslider
    def bokeh_map(self,**kwargs):
        """Draw a choropleth map of one variable.

        Colours each location by its value and, unless the map is drawn dense,
        lays it over the background tiles named by 'tile' ('openstreet' when
        none is named), credited in the bottom right corner. The locations
        the source says nothing about are drawn in pink, and a location
        without a geometry of its own is counted but not drawn. The pyvoa logo is laid over the figure only when
        'pyvoalogo' is True, as on the other charts.

        The map is framed on every location, pink ones included, as the
        matplotlib map is. Its plot frame, not counting the colour bar and the
        notes below it, keeps the proportions of that extent: its short side
        is 350 px, unless the long side would then pass 800 px, which is then
        held at 800 px.

        Parameters
        ----------
        **kwargs
            the drawing arguments, including the GeoJSON source, the
            colour mapper, 'which', 'typeofmap' and 'tile'.

        Returns
        -------
        The bokeh figure holding the map, in a column under the slider when
        'dateslider' is asked for, and in a row with the logo when
        'pyvoalogo' is.
        """
        bokeh_figure = kwargs['bokeh_figure_map']
        tile = kwargs.get('tile',self.av.d_graphicsinput_args['tile'][0])

        if 'dense' not in kwargs['typeofmap']:
            # the credit both tile providers require, in the corner of the
            # map, as the matplotlib map writes it
            wmt = WMTSTileSource(url=visu_bokeh.convert_tile(tile),
                                 attribution=TILE_ATTRIBUTION.get(tile, ''))
            bokeh_figure.add_tile(wmt, retina=True)

        # no logo glyph drawn in the map itself: its x and y are data
        # coordinates, Web Mercator metres on a map, so a logo placed there sat
        # at longitude 0, latitude 0, mostly out of sight. The logo, when
        # 'pyvoalogo' asks for it, is the watermark deco_bokeh builds, laid
        # over the figure as for every other chart.

        dateslider = kwargs.get('dateslider')
        controls = kwargs.get('controls', None)

        bokeh_figure.xaxis.visible = False
        bokeh_figure.yaxis.visible = False
        bokeh_figure.xgrid.grid_line_color = None
        bokeh_figure.ygrid.grid_line_color = None

        bokeh_figure.add_tools(HoverTool(renderers=[kwargs['main_renderer']],tooltips=[('location', '@where'), ('cases', '@cases{0,0}')]))

        out = column(controls, bokeh_figure) if dateslider else bokeh_figure
        if kwargs['pyvoalogo']:
            out = Row(out, kwargs['watermark'])
        return out

    @staticmethod
    def bokeh_savefig(fig,name):
        """Write a bokeh figure to a png file.

        Parameters
        ----------
        fig
            the figure to export.
        name : str
            the destination file name.
        """
        export_png(fig, filename = name)

    @staticmethod
    def convert_tile(tilename):
        """Return tiles url according to folium or bokeh resquested."""
        tile = ''
        if tilename == 'openstreet':
            tile = r'https://tile.openstreetmap.org/{Z}/{X}/{Y}.png'
        elif tilename == 'esri':
            tile = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
        # withdrawn: CartoDB displays a request for an API key over the map
        #elif tilename == 'positron':
        #    tile = 'https://tiles.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png'
        # withdrawn: Stamen moved to Stadia Maps
        #elif tilename == 'stamen':
        #    tile = r'http://tile.stamen.com/toner/{z}/{x}/{y}.png'
        else:
            PyvoaWarning('Don\'t know you tile ...')
        return tile
