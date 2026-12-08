"""The matplotlib visualisation backend.

Static charts: the ``date``, ``versus`` and ``yearly`` plots, the three
histogram kinds, and maps. Every figure is created by the ``decomatplotlib``
decorator, which also stamps the pyvoa logo on it when 'pyvoalogo' is True.
Their type is sized relative to matplotlib's ``font.size`` (10 points
unless set otherwise), never in points: setting it in ``matplotlib.rcParams``
scales every text of a chart, the legends and labels of a map included.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import matplotlib.dates as mdates
import matplotlib.image as mpimg
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter
from PIL import Image

from pyvoa.__version__ import __version__
from pyvoa.kwargs_options import TILE_ATTRIBUTION, InputOption
from pyvoa.tools import (
    PIE_LABELSHARE,
    PyvoaError,
    equal_area_projection,
    min_max_range,
    projection_half_extent,
    scientific_label,
)

# the width of the borders of a map, in points
MAP_BORDER = 0.25


class visu_matplotlib:
    """The matplotlib backend, drawing static charts.

    Offers the 'date', 'versus' and 'yearly' plots, the three histogram kinds and
    maps. Every figure is created by the ``decomatplotlib`` decorator, which also
    stamps the pyvoa logo on it when asked to, so the methods here receive the
    axes to draw on rather than making them. Each returns those axes, or None
    when 'return_pltaxis' is False.
    """

    def __init__(self,):
        """Pick the matplotlib backend that suits the environment.

        Chooses the inline backend inside a Jupyter kernel and TkAgg on a plain
        terminal or an IPython console, falling back to TkAgg if the detection
        itself fails. Where Tk cannot load, without a display, the backend
        matplotlib resolved by itself is kept. Doing this at construction keeps
        the choice out of the drawing methods.

        A backend named by the ``MPLBACKEND`` environment variable, matplotlib's
        own way of asking for one, is left alone. Without that, a script
        drawing on Agg (to write png files) or the test suite was switched to
        TkAgg at every chart, and where a display is available each plt.show()
        then opened a window and waited for it to be closed.
        """
        import os

        import matplotlib
        self.av = InputOption()
        def use_tkagg():
            """Switch to TkAgg, or keep matplotlib's own choice if Tk cannot load.

            Without a display (a server, a container, CI) Tk is unavailable and
            matplotlib.use("TkAgg") raises; the backend matplotlib resolved
            by itself (Agg there) still draws, and savefig() still works.
            """
            try:
                matplotlib.use("TkAgg")
            except ImportError:
                pass
        def set_matplotlib_backend():
            """Select the backend: inline under a Jupyter kernel, TkAgg otherwise.

            Nothing is selected when ``MPLBACKEND`` names a backend already:
            the caller has chosen it.
            """
            if os.environ.get("MPLBACKEND"):
                return
            try:
                from IPython import get_ipython
                ipy = get_ipython()
                if ipy is None:
                    # For classic terminal  (python)
                    use_tkagg()
                elif "IPKernelApp" in ipy.config:
                    # For Jupyter notebook
                    matplotlib.use("module://matplotlib_inline.backend_inline")
                else:
                    # Cas IPython shell (ex : ipython en console)
                    use_tkagg()
            except Exception:
                #in other case fallback vers TkAgg (fenêtre graphique)
                use_tkagg()
        set_matplotlib_backend()

    def decomatplotlib(func):
        """Decorate creating the figure every matplotlib chart draws on.

        Builds a 10x5 figure and its axes, sets the title, and, when
        'pyvoalogo' is True (it is False by default), stamps the pyvoa logo
        faintly in the background. The figure, its axes and the pyplot
        module are passed on as the 'fig', 'ax' and 'plt' keyword arguments, so
        the drawing methods only have to draw.
        """
        def wrapper(self, **kwargs):
            """Build the figure, stamp the logo, then call the drawing method."""
            title = kwargs.get('title')
            fig, ax = plt.subplots(1, 1, figsize=(10, 5))
            ax.set_title(title)
            #ax.grid(True)
            # Scale logo to ~15% of figure width
            if kwargs['pyvoalogo']:
                im = mpimg.imread(kwargs['logo'])
                h, w = im.shape[:2]
                logo_width = int(0.40 * fig.get_figwidth() * fig.dpi)
                logo_height = int(logo_width * h / w)  # Maintain aspect ratio
                fig_w, fig_h = fig.get_size_inches() * fig.dpi
                int(fig_w - logo_width - 20)    # 20px margin from right
                yo = int(fig_h - logo_height - 20)   # 20px margin from top
                pil_im = Image.fromarray((im * 255).astype('uint8'))
                im_resized = pil_im.resize((logo_width, logo_height))
                im_resized = np.array(im_resized) / 255.0
                fig.figimage(im_resized, xo=0, yo=0.5*yo, alpha=0.1)

            kwargs['fig'] = fig
            kwargs['ax'] = ax
            kwargs['plt'] = plt
            return func(self, **kwargs)
        return wrapper

    @decomatplotlib
    def matplotlib_date_plot(self,**kwargs):
        """Draw one or more variables against time.

        One line per location and per variable, the variables told apart by
        line style and the locations by colour. Location names arrive already
        cut to 'maxlettersdisplayed' by AllVisu, and the y axis honours the
        'scale' option.

        Parameters
        ----------
        **kwargs
            the drawing arguments, including 'input', 'which', the
            'ax' supplied by decomatplotlib, and optionally 'scale',
            'legend' and 'return_pltaxis'.

        Returns
        -------
        The matplotlib axes the series were drawn on, or None when
        'return_pltaxis' is False.
        """
        input = kwargs.get('input')
        which = kwargs.get('which')
        ax = kwargs['ax']
        where = list(input['where'].unique())
        legend = kwargs.get('legend',None)
        ay_type = kwargs.get('scale',self.av.d_graphicsinput_args['scale'][0])
        return_pltaxis = kwargs.get('return_pltaxis')
        # sizes relative to rcParams['font.size'] (10 by default), which
        # in points never followed it: a figure set to a larger type, as the
        # manuscript's are, kept 8-point legends (reviewer 2, point 10)
        ax.set_xlabel("date")
        ax.set_ylabel(which)
        ax.set_yscale(ay_type)
        ax.grid(True)
        st=['-','--',':']


        for idx, i in enumerate(which):
            df = pd.pivot_table(input, index='date', columns='where', values=i)
            for where in df.columns:
                if legend:
                    label = legend
                else:
                    label = f"{where}"
                if len(which)>1:
                    label =f"{where} — {i}"
                # 'where' arrives already cut to maxlettersdisplayed by AllVisu
                ax.plot(
                    df.index,
                    df[where],
                    label=label,
                    linestyle=st[idx]
                )
        ax.legend(loc="upper right", fontsize='small', title_fontsize='medium', ncol=len(which))
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m/%y'))

        def sci_formatter(x, pos):
            if x == 0:
                return '0'
            exp = int(np.floor(np.log10(abs(x))))
            mantissa = x / 10**exp
            superscripts = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')
            exp_str = str(exp).translate(superscripts)
            mant = round(mantissa, 1)
            if mant == 1:
                return f'10{exp_str}'
            return f'{mant}×10{exp_str}'
        ax.yaxis.set_major_formatter(FuncFormatter(sci_formatter))
        if return_pltaxis:
            return ax

    @decomatplotlib
    def matplotlib_versus_plot(self,**kwargs):
        """Plot one variable against another, rather than against time.

        Takes exactly two variables, the first on the x axis and the second on
        the y axis, one curve per location.

        Parameters
        ----------
        **kwargs
            the drawing arguments, including 'input', 'which' (two
            variables) and the 'ax' supplied by decomatplotlib.

        Returns
        -------
        The matplotlib axes the curves were drawn on, or None when
        'return_pltaxis' is False.
        """
        input = kwargs.get('input')
        which = kwargs.get('which')
        ax = kwargs['ax']
        return_pltaxis = kwargs.get('return_pltaxis')
        loc = list(input['where'].unique())
        ax.set_xlabel(which[0])
        ax.set_ylabel(which[1])
        ax.grid(True)
        leg=[]
        for col in loc:
            pandy=input.loc[input['where']==col]
            ax.plot(pandy[which[0]], pandy[which[1]])
            leg.append(col)
        ax.legend(leg)
        if return_pltaxis:
            return ax

    @decomatplotlib
    def matplotlib_yearly_plot(self,**kwargs):
        """Draw a yearly plot, one curve per calendar year.

        Day of the year on the x axis, months labelled; the number of locations
        displayed at once is capped by 'maxcountrydisplayed' (12 by default).

        Returns
        -------
        The matplotlib axes, or None when 'return_pltaxis' is False.
        """
        input = kwargs.get('input')
        which = kwargs.get('which')
        # title = kwargs.get('title')
        kwargs['plt']
        ax = kwargs['ax']
        return_pltaxis = kwargs.get('return_pltaxis')
        #drop bissextile fine tuning in needed in the future
        input = input.loc[~(input['date'].dt.month.eq(2) & input['date'].dt.day.eq(29))].reset_index(drop=True)
        input = input.copy()
        input.loc[:,'allyears']=input['date'].apply(lambda x : x.year)
        input['allyears'] = input['allyears'].astype(int)

        input.loc[:,'dayofyear']= input['date'].apply(lambda x : x.dayofyear)
        where = input['where'][0]

        d = input.allyears.unique()
        for i in d:
            df = pd.pivot_table(input.loc[input.allyears==i],index='dayofyear', columns='where', values=which)
            ax.plot(df.index,df,label=f'{i} {where}')
        month_starts = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]
        month_labels = ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Jun',
                        'Jul', 'Aoû', 'Sep', 'Oct', 'Nov', 'Déc']

        ax.set_xticks(month_starts)
        ax.set_xticklabels(month_labels)
        ax.set_ylabel(which[0])
        ax.grid(True)
        ax.legend()
        if return_pltaxis:
            return ax

    @decomatplotlib
    def matplotlib_pie(self,**kwargs):
        """Draw a pie chart of one variable across locations.

        The 'maxcountrydisplayed' (12 by default) largest locations get a
        slice each, and AllVisu gathers the others into a 'SumOthers' slice,
        with every location under 2 % of the total, whose percentage would be
        written over its neighbours'. A slice under 5 % of the total
        (PIE_LABELSHARE) has its percentage in the legend only, which lists
        every slice drawn with its share.

        Returns
        -------
        The matplotlib axes, or None when 'return_pltaxis' is False.
        """
        input = kwargs.get('input')
        which = kwargs.get('which')
        title = kwargs.get('title')
        ax = kwargs.get('ax')
        return_pltaxis = kwargs.get('return_pltaxis')
        if kwargs['kwargsuser']['where']==[''] and 'sumall' in kwargs['kwargsuser']['option']:
            input['where'] = 'sum all location'
        input = input.set_index('where')
        if 'colors' in  input.columns:
            color=input['colors']
        else:
            color=kwargs.get('plt').get_cmap('Paired').colors
        # 'colors', not 'color', is what a pandas pie chart reads: under the
        # latter the slices took the default cycle, and the colour of each
        # location and the white of 'SumOthers' were lost. The thin edge keeps
        # the white slice visible.
        # the percentage is written on a slice of PIE_LABELSHARE or more only:
        # the labels of the thinner ones fell over one another
        # ax =  input.plot(kind="pie",y=which, colors=list(color), autopct='%1.1f%%', legend=True,
        ax =  input.plot(kind="pie",y=which, colors=list(color), legend=True,
        autopct=lambda p: f'{p:.1f}%' if p >= 100*PIE_LABELSHARE else '',
        # 0.7 of the radius rather than 0.6, where a slice is wider: the
        # labels of two neighbouring slices of 5 to 9 % touched at 0.6 once
        # the chart was printed at a column's width
        pctdistance=0.7,
        title=title, ylabel='', labeldistance=None,ax=ax,
        wedgeprops={'edgecolor': '#BBBBBB', 'linewidth': 0.5})
        total = input[which].sum()
        labels = [f'{w} ({100*v/total:.1f}%)' for w, v in zip(input.index, input[which])]
        # ax.legend(bbox_to_anchor=(1., 0.9), loc='upper left',title=which)
        ax.legend(labels, bbox_to_anchor=(1., 0.9), loc='upper left',title=which)
        ax.set_title(title)
        if return_pltaxis:
            return ax

    @decomatplotlib
    def matplotlib_horizontal_histo(self,**kwargs):
        """Draw one horizontal bar per location, the largest on top.

        AllVisu has already kept the 'maxcountrydisplayed' (12 by default) largest
        locations at the last date, and cut their names to
        'maxlettersdisplayed'.

        Returns
        -------
        The matplotlib axes, or None when 'return_pltaxis' is False.
        """
        input = kwargs.get('input')
        which = kwargs.get('which')
        title = kwargs.get('title')
        plt = kwargs.get('plt')
        cmap = plt.get_cmap('Paired')
        ax = kwargs.get('ax')
        # fig = kwargs.get('fig')
        legend = kwargs.get('legend',None)
        return_pltaxis = kwargs.get('return_pltaxis')

        if 'color' in  input.columns:
            color=input['color']
        else:
            color=cmap.colors
        ax.barh(input['where'], input[which],color=color,label = legend)
        ax.set_title(title)
        ax.set_xlabel(which)
        ax.grid(True)
        ax.invert_yaxis()
        if return_pltaxis:
            return ax

    @decomatplotlib
    def matplotlib_histo(self, **kwargs):
        """Draw a histogram of one variable across locations.

        Bins the values between the smallest and the largest present, labelling
        the ticks in scientific notation so that the wide ranges epidemiological
        counts span stay readable.

        Parameters
        ----------
        **kwargs
            the drawing arguments, including 'input', 'which',
            optionally 'bins' (10 by default), and the 'ax' and 'plt'
            supplied by decomatplotlib.

        Returns
        -------
        The matplotlib axes the histogram was drawn on, or None when
        'return_pltaxis' is False.

        Raises
        ------
        PyvoaError
            If no location has a value at the date drawn.
        """
        plt = kwargs.get('plt')
        ax = kwargs.get('ax')
        input_df = kwargs.get('input').copy()
        bins = kwargs.get('bins', self.av.d_graphicsinput_args['bins'])
        which = kwargs.get('which')
        return_pltaxis = kwargs.get('return_pltaxis')
        # -------------------------
        # bins
        # -------------------------
        values = input_df[which].dropna()
        if values.empty:
            raise PyvoaError('No value of '+which+' to draw at this date.')
        min_val = values.min()
        max_val = values.max()

        if not bins:
            bins = 11
        if min_val == max_val:
            # one value for every location (a single one under sumall, or
            # only zeros): the edges would all coincide, which pd.cut refuses.
            # Two bins from 0 to that value, as bokeh_histo does.
            bins = 2
            if min_val != 0:
                min_val, max_val = min(0., min_val), max(0., max_val)
            else:
                min_val, max_val = -0.5, 0.5

        edges = np.linspace(min_val, max_val, bins + 1)

        # assign bins
        input_df["bin"] = pd.cut(
            input_df[which],
            bins=edges,
            include_lowest=True
        )

        # pivot: bin x country
        pivot = (
            input_df
            .groupby(["bin", "where"], observed=False)
            .size()
            .unstack(fill_value=0)
            .sort_index()
        )

        countries = pivot.columns
        colors = plt.cm.tab20(np.linspace(0, 1, len(countries)))

        # Position des barres
        x = np.arange(len(pivot))
        bottom = np.zeros(len(pivot))

        for i, country in enumerate(countries):
            ax.bar(
                x,
                pivot[country].values,
                bottom=bottom,
                label=country,
                color=colors[i],
                alpha=0.85
            )
            bottom += pivot[country].values

        # -------------------------
        # Centres des bins
        # -------------------------
        centers = (edges[:-1] + edges[1:]) / 2

        def format_sci(x):
            """Format a positive number as LaTeX scientific notation.

            Returns '' for anything not positive, since the labels are drawn on a
            log-friendly axis where such a value has no place.
            """
            if x <= 0:
                return ""

            exp = int(np.floor(np.log10(x)))
            mant = x / 10**exp
            mant = np.round(mant, 1)

            if mant == 1:
                return rf"$10^{{{exp}}}$"
            else:
                return rf"${mant:g}\times10^{{{exp}}}$"

        # Les positions des ticks correspondent aux positions des barres
        ax.set_xticks(x)
        ax.set_xticklabels([format_sci(c) for c in centers])

        ax.set_xlabel(which)
        ax.set_ylabel("frequency")

        ax.legend(
            bbox_to_anchor=(1.05, 1),
            loc="upper left",
            borderaxespad=0
        )

        ax.grid(True)
        if return_pltaxis:
            return ax

    @decomatplotlib
    def matplotlib_map(self,**kwargs):
        """Draw a choropleth map of one variable.

        Colours each location by its value on a reversed viridis scale, on an
        equal-area Eckert IV projection unless 'projection' asks for
        'mercator' (see ``tools.equal_area_projection``). The
        locations of the geography the source says nothing about ('from_db'
        False) are drawn in pink, with a note saying so. The background tiles
        are those 'tile' names, OpenStreetMap ('openstreet') unless another one
        is asked for, fetched with a pyvoa User-Agent, which OpenStreetMap
        requires, and credited in one short line in the bottom right corner;
        a dense map has none. A location
        without a geometry of its own is counted but not drawn.

        Returns
        -------
        The matplotlib axes, or None when 'return_pltaxis' is False.
        """
        import contextily as cx
        import numpy as np
        from matplotlib.ticker import ScalarFormatter

        # plt.get_cmap, not plt.cm.get_cmap: the latter was removed in
        # matplotlib 3.9, which made every matplotlib map raise.
        cmap = plt.get_cmap("viridis").reversed()
        ax = kwargs.get('ax')
        ax.axis('off')

        input = kwargs.get('input')
        which = kwargs.get('which')
        title = kwargs.get('title')
        tile = kwargs.get('tile')

        typeofmap = kwargs.get('typeofmap')
        show_values = False
        if 'show_values' in typeofmap:
            show_values = True

        return_pltaxis= kwargs.get('return_pltaxis')
        projection = kwargs.get('projection', 'eckert4')
        if 'dense' in typeofmap:
            tile = None
        # The frames arrive labelled EPSG:4326 whatever their units: the world
        # geometries are in Web Mercator metres, the dense country geometries in
        # degrees. Both the minimum extent below and the CRS handed to contextily
        # depend on which one it is, so read it off the extent instead of
        # assuming metres — a 10 km floor is 10 000 degrees on a lon/lat frame,
        # which is what drew metropolitan France as a speck in a world-sized box.
        minx, miny, maxx, maxy = input.total_bounds
        in_degrees = abs(minx) <= 180 and abs(maxx) <= 180 and abs(miny) <= 90 and abs(maxy) <= 90
        data_crs = "EPSG:4326" if in_degrees else "EPSG:3857"
        minimum_extent = 1 if in_degrees else 10_000        # one degree, or 10 km
        # The units the frame is actually in, not Lambert-93: overriding every
        # frame to EPSG:2154 mislabelled both the world and the dense maps.
        input = input.set_crs(data_crs, allow_override=True)
        if projection == 'eckert4':
            # an equal-area map, so that a surface reads as what it is; the
            # basemap tiles are reprojected onto it by contextily
            input = input.set_geometry(equal_area_projection(input.geometry, in_degrees))
            data_crs = input.crs
            minimum_extent = 10_000                         # 10 km
            minx, miny, maxx, maxy = input.total_bounds

        dx = max(maxx - minx, minimum_extent)
        dy = max(maxy - miny, minimum_extent)

        factor = 0.5 if len(input) < 10 else 0.1

        minx -= dx * factor
        maxx += dx * factor
        miny -= dy * factor
        maxy += dy * factor
        if projection == 'eckert4':
            # contextily cannot reproject a frame reaching past the edge of the
            # projection (its corners come back NaN, and so does the tile zoom):
            # the margin stops at that edge, which only a world map reaches
            xhalf, yhalf = projection_half_extent(data_crs)
            minx, maxx = max(minx, -xhalf), min(maxx, xhalf)
            miny, maxy = max(miny, -yhalf), min(maxy, yhalf)
        ax.set_xlim(float(minx), float(maxx))
        ax.set_ylim(float(miny), float(maxy))
        ax.set_aspect('equal')

        #   fig = ax.get_figure()
        #fig.set_figwidth(16)
        #ratio = (maxy - miny) / (maxx - minx)
        #fig.set_figheight(fig.get_figwidth() * ratio)
        # color range
        min_col, max_col = min_max_range(np.nanmin(input[which]), np.nanmax(input[which]))

        # plot
        input_missing = input[
            ~input['from_db'].astype(bool)
            ]
        input = input[
            input['from_db'].astype(bool)
            ]
        # borders of a quarter of a point (MAP_BORDER), the thinnest line
        # publishers advise for print: at 0.2 they fell below it once a map
        # was printed at its size
        if not input_missing.empty:
            plot = input_missing.plot(
                ax=ax,
                color='#FCE4EC',
                edgecolor='black',
                linewidth=MAP_BORDER,
            )
            ax.text(0.5, 0.05, "In pink: no data available",
            ha='center', va='bottom', color='#E91E63', fontsize='medium', transform=ax.transAxes,
            bbox={'facecolor': 'white', 'edgecolor': 'none', 'alpha': 0.8, 'pad': 3})

        plot = input.plot(
            column=which,
            ax=ax,
            legend=True,
            cmap=cmap,
            vmin=min_col,
            vmax=max_col,
            edgecolor='black',
            linewidth=MAP_BORDER,
            legend_kwds={
                'label': which,
                'orientation': "horizontal",
                'pad': 0.01,
                'shrink': 0.5
            }
        )

        # values written on the map
        if show_values:
            # representative_point() is always inside the polygon, unlike the
            # centroid, which can fall outside a concave shape (France with
            # its overseas territories, Norway, Chile...)
            points = input.geometry.representative_point()
            for pt, value in zip(points, input[which]):
                if value is None or np.isnan(value):
                    continue
                # a location without a geometry of its own (owid's continents,
                # the world) has an empty point, whose x and y GEOS refuses
                if pt.is_empty:
                    continue
                # keep only the points inside the visible window
                if not (minx <= pt.x <= maxx and miny <= pt.y <= maxy):
                    continue
                ax.annotate(
                    scientific_label(value),
                    xy=(pt.x, pt.y),
                    ha='center',
                    va='center',
                    fontsize='xx-small',
                    color='black',
                    path_effects=[pe.withStroke(linewidth=1.5, foreground='white')],
                )
        cbar = plot.get_figure().axes[-1]
        formatter = ScalarFormatter(useMathText=True)
        formatter.set_scientific(True)
        formatter.set_powerlimits((-2, 3))

        cbar.xaxis.set_major_formatter(formatter)
        cbar.tick_params(labelsize='small')

        ax.set_axis_off()
        ax.set_title(title)

        # basemap
        if tile is not None:
            if tile == 'openstreet':
                source = cx.providers.OpenStreetMap.Mapnik
                # OpenStreetMap serves a blocked image to a client that does
                # not identify itself
                headers = {"User-Agent": f"pyvoa/{__version__} (+https://github.com/pyvoa/pyvoa)"}
            elif tile == 'esri':
                source = cx.providers.Esri.WorldStreetMap
                headers = None
            # withdrawn: Stamen moved to Stadia Maps and no longer loads here
            #elif tile == 'stamen':
            #    source = cx.providers.Stamen.TonerLite
            # withdrawn: CartoDB displays a request for an API key over the map
            #elif tile == 'positron':
            #    source = cx.providers.CartoDB.PositronNoLabels
            else:
                raise PyvoaError("Don't know what kind of tile it is...")
            # contextily's own credit is the provider's full one, two lines
            # wide for Esri, laid bottom left where it ran over the pink note:
            # a short one goes in the bottom right corner instead, as on a web
            # map, under the note rather than across it
            cx.add_basemap(ax, crs=data_crs, source=source, headers=headers, attribution=False)
            ax.text(0.995, 0.005, TILE_ATTRIBUTION[tile], ha='right', va='bottom',
                fontsize='xx-small', color='#444444', transform=ax.transAxes,
                bbox={'facecolor': 'white', 'edgecolor': 'none', 'alpha': 0.6, 'pad': 1})
        if return_pltaxis:
            return ax
        #return ax
