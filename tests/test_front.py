import shutil
import subprocess
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pytest

import pyvoa
import pyvoa.front as pf


@pytest.fixture
def in_house_frame(cache_dir):
    """Return a small in-house frame, and close the figures drawn from it."""
    yield pd.DataFrame({
        'date': pd.to_datetime(['2021-03-17', '2021-03-17',
                                '2021-03-18', '2021-03-18']),
        'where': ['Ain', 'Aisne', 'Ain', 'Aisne'],
        'cur_rea': [1.0, 2.0, 3.0, 4.0],
    })
    plt.close('all')


def test_a_frame_from_get_can_be_plotted_back(in_house_frame):
    z = pf.get(input=in_house_frame, which='cur_rea')
    # get() hands 'where' out as a Categorical, which plot() used to choke on
    assert isinstance(z['where'].dtype, pd.CategoricalDtype)
    pf.setvis('matplotlib')
    pf.plot(input=z, which='cur_rea')


def test_get_and_plot_leave_the_caller_frame_untouched(in_house_frame):
    before = in_house_frame.copy()
    z = pf.get(input=in_house_frame, which='cur_rea')
    pd.testing.assert_frame_equal(in_house_frame, before)
    z_before = z.copy()
    pf.setvis('matplotlib')
    pf.plot(input=z, which='cur_rea')
    pd.testing.assert_frame_equal(z, z_before)


def test_when_cuts_an_in_house_frame(cache_dir):
    days = pd.date_range('2021-03-01', '2021-03-10')
    frame = pd.DataFrame({
        'date': days.repeat(2),
        'where': ['Ain', 'Aisne'] * len(days),
        'cur_rea': range(2 * len(days)),
    })
    z = pf.get(input=frame, which='cur_rea', when='03/03/2021:05/03/2021')
    assert sorted(z['date'].unique()) == list(pd.date_range('2021-03-03', '2021-03-05'))
    # the case first reported: a frame from get(), cut afterwards
    z = pf.get(input=frame, which='cur_rea', option='sumall', what='daily')
    z = pf.get(input=z, when='03/03/2021:05/03/2021')
    assert sorted(z['date'].unique()) == list(pd.date_range('2021-03-03', '2021-03-05'))


@pytest.mark.parametrize('lister', [pf.listtile, pf.listprojection])
def test_map_listers_ask_for_setvis_first(monkeypatch, lister):
    # used to fail on self.av.pdcharts[None] with a bare KeyError
    monkeypatch.setattr(pf.__pyvoafront_instance__, 'vis', None)
    with pytest.raises(pf.PyvoaError, match='Vis has not be set'):
        lister()


@pytest.mark.parametrize('vis', ['matplotlib', 'bokeh'])
def test_plot_refuses_the_dateslider(in_house_frame, vis):
    # a time series draws every date already: plot() used to take the keyword
    # and ignore it
    if vis == 'bokeh':
        pytest.importorskip('bokeh')
    pf.setvis(vis)
    z = pf.get(input=in_house_frame, which='cur_rea')
    with pytest.raises(pf.PyvoaError, match='dateslider'):
        pf.plot(input=z, which='cur_rea', dateslider=True)


def test_where_selects_the_locations_of_an_in_house_frame(in_house_frame):
    # 'where' was ignored for a table of one's own: every location came back
    z = pf.get(input=in_house_frame, which='cur_rea', where='Ain')
    assert list(z['where'].astype(str).unique()) == ['Ain']
    # compared upper-cased, as the locations of a database are
    z = pf.get(input=in_house_frame, which='cur_rea', where=['aisne'])
    assert list(z['where'].astype(str).unique()) == ['Aisne']


def test_sumall_adds_up_the_selected_locations_of_an_in_house_frame(in_house_frame):
    frame = pd.concat([in_house_frame, in_house_frame.assign(
        where='Allier', cur_rea=in_house_frame['cur_rea'] * 10)], ignore_index=True)
    z = pf.get(input=frame, which='cur_rea', where=['Ain', 'Aisne'], option='sumall')
    assert list(z['where'].unique()) == ['Ain,Aisne']
    assert z.set_index('date')['cur_rea sumall'].tolist() == [3.0, 7.0]


@pytest.fixture
def late_frame(cache_dir):
    """Return a frame where Aisne starts reporting four days after Ain."""
    days = pd.date_range('2021-03-01', '2021-03-14')
    yield pd.DataFrame({
        'date': days.repeat(2),
        'where': ['Ain', 'Aisne'] * len(days),
        'cur_rea': [v for d in range(len(days))
                    for v in (float(d + 1), float('nan') if d < 4 else 10.0 * d)],
    })
    plt.close('all')


def test_get_gives_no_value_before_a_series_starts(late_frame):
    # the days before Aisne's first value used to take that first value
    z = pf.get(input=late_frame, which='cur_rea')
    aisne = z[z['where'] == 'Aisne'].set_index('date')['cur_rea']
    assert aisne[:'2021-03-04'].isna().all()
    assert aisne['2021-03-05':].tolist() == [10.0 * d for d in range(4, 14)]
    ain = z[z['where'] == 'Ain'].set_index('date')['cur_rea']
    assert ain.tolist() == [float(d) for d in range(1, 15)]


@pytest.mark.parametrize('kwargs, column, first', [
    ({'what': 'daily'}, 'cur_rea daily', '2021-03-06'),
    ({'what': 'weekly'}, 'cur_rea weekly', '2021-03-12'),
    ({'option': 'smooth7'}, 'cur_rea smooth7', '2021-03-11'),
])
def test_daily_and_smooth7_give_no_value_before_a_series_has_enough_days(
        late_frame, kwargs, column, first):
    # Aisne starts on 5 March: a difference needs the day, or the week, before,
    # a seven-day mean seven days
    z = pf.get(input=late_frame, which='cur_rea', **kwargs)
    aisne = z[z['where'] == 'Aisne'].set_index('date')[column]
    day_before = pd.Timestamp(first) - pd.Timedelta(days=1)
    assert aisne[:day_before].isna().all()
    assert aisne[first:].notna().all()


def test_daily_has_no_value_on_a_series_first_day(late_frame):
    z = pf.get(input=late_frame, which='cur_rea', what='daily')
    aisne = z[z['where'] == 'Aisne'].set_index('date')['cur_rea daily']
    # 40 on 5 March has nothing before it: it used to take the difference of
    # 6 March, a value the source never gave
    assert pd.isna(aisne['2021-03-05'])
    assert aisne['2021-03-06':].tolist() == [10.0] * 9


# ---------------------------------------------------------------------------
# A 'when' outside the dates the quantity asked for has a value on
# ---------------------------------------------------------------------------

@pytest.mark.parametrize('when', ['01/03/2021', '01/01/2020'])
@pytest.mark.parametrize('what, first', [
    ('current', '2021-03-01'), ('daily', '2021-03-02'), ('weekly', '2021-03-08')])
def test_a_date_without_a_value_moves_to_the_first_one_with_one(late_frame, what, first, when):
    # a date before the data was moved at one end of the range only, which
    # left it empty, and the first date of the data has no 'daily' value: a
    # histogram of it came out empty without a word
    z = pf.get(input=late_frame, which='cur_rea', what=what, when=when)
    assert z['date'].unique().tolist() == [pd.Timestamp(first)]
    column = 'cur_rea' if what == 'current' else 'cur_rea ' + what
    assert z[column].notna().any()


@pytest.mark.parametrize('what', ['current', 'daily', 'weekly'])
def test_a_date_after_the_data_moves_to_the_last_one(late_frame, what):
    z = pf.get(input=late_frame, which='cur_rea', what=what, when='01/06/2021')
    assert z['date'].unique().tolist() == [pd.Timestamp('2021-03-14')]


@pytest.mark.parametrize('when', ['01/01/2020:01/06/2020', '01/06/2021:', ':28/02/2021'])
def test_a_range_without_any_value_is_refused(late_frame, when):
    # it came out as 'Data seems to be empty'
    with pytest.raises(pf.PyvoaError, match='its values run from 01/03/2021 to 14/03/2021'):
        pf.get(input=late_frame, which='cur_rea', when=when)


def test_a_range_without_any_daily_value_says_why(late_frame):
    with pytest.raises(pf.PyvoaError, match="no 'daily' value on its first day.*"
                                            "run from 02/03/2021"):
        pf.get(input=late_frame, which='cur_rea', what='daily', when='01/02/2021:01/03/2021')


@pytest.mark.parametrize('when, first, last', [
    ('01/01/2021:10/03/2021', '2021-03-08', '2021-03-10'),
    ('10/03/2021:01/06/2021', '2021-03-10', '2021-03-14'),
    (':10/03/2021', '2021-03-08', '2021-03-10'),
    (None, '2021-03-08', '2021-03-14'),
])
def test_a_range_is_cut_to_the_dates_with_a_value(late_frame, when, first, last):
    z = pf.get(input=late_frame, which='cur_rea', what='weekly', when=when)
    assert (z['date'].min(), z['date'].max()) == (pd.Timestamp(first), pd.Timestamp(last))


def test_the_dates_with_a_value_are_those_of_the_locations_asked_for(late_frame):
    # Aisne starts on 5 March, four days after Ain
    z = pf.get(input=late_frame, which='cur_rea', what='daily', where='Aisne', when='01/03/2021')
    assert z['date'].unique().tolist() == [pd.Timestamp('2021-03-06')]


# ---------------------------------------------------------------------------
# Days a source leaves empty, and the edges of a series or of a 'when' range.
# Expected values worked out by hand.
# ---------------------------------------------------------------------------

DAYS = pd.date_range('2021-03-01', '2021-03-12')


@pytest.fixture
def gap_frame(cache_dir):
    """Return two running totals, one with a missing day, one published weekly.

    Ain gains 10 a day, with no value on 5 March and a correction of -5 on
    9 March. Aisne is published on 1 and 8 March only. Both also carry a
    level, cur_hosp, missing on 5 March.
    """
    nan = float('nan')
    yield pd.DataFrame({
        'date': list(DAYS) * 2,
        'where': ['Ain'] * 12 + ['Aisne'] * 12,
        'tot_x': [10, 20, 30, 40, nan, 60, 70, 80, 75, 85, 95, 105]
                 + [100] + [nan] * 6 + [170] + [nan] * 4,
        'cur_hosp': [5, 6, 7, 8, nan, 10, 11, 12, 13, 14, 15, 16] * 2,
    })
    plt.close('all')


def _series(z, where, column):
    return z[z['where'] == where].set_index('date')[column]


def test_a_running_total_is_interpolated_over_a_missing_day(gap_frame):
    z = pf.get(input=gap_frame, which='tot_x')
    assert _series(z, 'Ain', 'tot_x')['2021-03-05'] == 50.0


def test_a_weekly_running_total_rises_steadily_and_keeps_its_last_value(gap_frame):
    z = pf.get(input=gap_frame, which='tot_x')
    aisne = _series(z, 'Aisne', 'tot_x')
    assert aisne[:'2021-03-08'].tolist() == [100.0 + 10 * d for d in range(8)]
    # after its last published value, nothing is invented: it is kept
    assert aisne['2021-03-09':].tolist() == [170.0] * 4


def test_daily_spreads_a_gap_instead_of_a_zero_and_a_jump(gap_frame):
    z = pf.get(input=gap_frame, which='tot_x', what='daily')
    ain = _series(z, 'Ain', 'tot_x daily')
    # the first date has no 'daily' value, and no location starts later:
    # the table starts the day after
    assert ain.index[0] == pd.Timestamp('2021-03-02')
    assert ain.tolist() == [10.0] * 7 + [-5.0] + [10.0] * 3
    aisne = _series(z, 'Aisne', 'tot_x daily')
    assert aisne['2021-03-02':'2021-03-08'].tolist() == [10.0] * 7
    # the increase is spread, never lost: the daily values add up to the total
    assert ain.sum() == 105.0 - 10.0
    assert aisne.sum() == 170.0 - 100.0


def test_weekly_starts_a_week_into_the_series(gap_frame):
    z = pf.get(input=gap_frame, which='tot_x', what='weekly')
    ain = _series(z, 'Ain', 'tot_x weekly')
    assert ain[:'2021-03-07'].isna().all()
    assert ain['2021-03-08':].tolist() == [70.0, 55.0, 55.0, 55.0, 55.0]


def test_a_level_keeps_its_last_value_over_a_missing_day(gap_frame):
    # cur_hosp is not a running total: it is carried, not interpolated
    z = pf.get(input=gap_frame, which='cur_hosp')
    assert _series(z, 'Ain', 'cur_hosp')['2021-03-05'] == 8.0


def test_nonneg_removes_the_correction_and_keeps_the_total(gap_frame):
    z = pf.get(input=gap_frame, which='tot_x', option='nonneg')
    ain = _series(z, 'Ain', 'tot_x nonneg')
    assert ain.diff().dropna().ge(0).all()
    assert ain.iloc[0] == 10.0 and ain.iloc[-1] == 105.0


@pytest.mark.parametrize('kwargs, column', [
    ({'what': 'daily'}, 'tot_x daily'),
    ({'what': 'weekly'}, 'tot_x weekly'),
    ({'what': 'daily', 'option': 'smooth7'}, 'tot_x daily smooth7'),
    ({'option': 'nonneg'}, 'tot_x nonneg'),
])
def test_a_when_range_cuts_the_values_of_the_whole_series(gap_frame, kwargs, column):
    # a day's value does not depend on the range asked for: the range used to
    # be cut first, and daily + smooth7 then gave zero over its first week
    whole = pf.get(input=gap_frame, which='tot_x', **kwargs)
    cut = pf.get(input=gap_frame, which='tot_x', when='09/03/2021:12/03/2021', **kwargs)
    for where in ('Ain', 'Aisne'):
        expected = _series(whole, where, column)['2021-03-09':]
        pd.testing.assert_series_equal(_series(cut, where, column), expected,
                                       check_freq=False)


def test_daily_smooth7_of_a_steady_series_is_steady_from_the_first_day_of_a_range(cache_dir):
    days = pd.date_range('2021-03-01', '2021-03-31')
    frame = pd.DataFrame({'date': days, 'where': 'Ain',
                          'tot_x': [10.0 * (d + 1) for d in range(len(days))]})
    z = pf.get(input=frame, which='tot_x', what='daily', option='smooth7',
               when='15/03/2021:31/03/2021')
    assert z['tot_x daily smooth7'].tolist() == [10.0] * 17
    # at the start of the series itself, a seven-day mean of daily values
    # needs eight days
    z = pf.get(input=frame, which='tot_x', what='daily', option='smooth7')
    smoothed = z.set_index('date')['tot_x daily smooth7']
    assert smoothed[:'2021-03-07'].isna().all()
    assert smoothed['2021-03-08':].eq(10.0).all()


def test_smooth7_is_taken_on_the_series_before_daily(cache_dir):
    # what the manuscript (Section 2.2) and the notes of get() say: the
    # series is replaced by its seven-day mean, then differenced, which is
    # the seven-day mean of the daily values, a seventh of 'weekly'
    days = pd.date_range('2021-03-01', '2021-03-31')
    daily = [float((7 * d) % 11) for d in range(len(days))]
    frame = pd.DataFrame({'date': days, 'where': 'Ain', 'tot_x': pd.Series(daily).cumsum()})

    def get(**kwargs):
        z = pf.get(input=frame, which='tot_x', **kwargs)
        return z.set_index('date').iloc[:, -1]

    both = get(what='daily', option='smooth7')
    # get() hands out the dates with a value only: the eighth day on
    assert both.index[0] == pd.Timestamp('2021-03-08') and both.notna().all()
    for other in (get(option='smooth7').diff(),
                  get(what='daily').rolling(7).mean(),
                  get(what='weekly') / 7):
        pd.testing.assert_series_equal(both, other.reindex(both.index),
                                       check_names=False, check_freq=False)


@pytest.mark.parametrize('silent, interpolated', [(31, True), (32, False)])
def test_a_running_total_is_interpolated_over_a_month_at_most(cache_dir, silent, interpolated):
    # 10 a day, then a silence of 31 or 32 days, then 10 a day again
    days = pd.date_range('2021-03-01', periods=silent + 4)
    total = [10.0, 20.0] + [float('nan')] * silent + [10.0 * (silent + 3), 10.0 * (silent + 4)]
    frame = pd.DataFrame({'date': days, 'where': 'Ain', 'tot_x': total})
    daily = pf.get(input=frame, which='tot_x', what='daily').set_index('date')['tot_x daily']
    gap = daily[days[2]:days[silent + 2]]
    if interpolated:
        assert gap.tolist() == pytest.approx([10.0] * (silent + 1))
    else:
        # past a month, no pace is invented: the last value is kept, as before
        assert gap.iloc[:-1].eq(0.0).all() and gap.iloc[-1] == 10.0 * (silent + 1)
    assert daily.sum() == total[-1] - total[0]


def test_sumall_adds_the_interpolated_totals(gap_frame):
    z = pf.get(input=gap_frame, which='tot_x', option='sumall')
    total = z.set_index('date')['tot_x sumall']
    assert total['2021-03-05'] == 50.0 + 140.0


def test_sumall_adds_only_the_series_already_started(late_frame):
    z = pf.get(input=late_frame, which='cur_rea', option='sumall')
    total = z.set_index('date')['cur_rea sumall']
    assert total[:'2021-03-04'].tolist() == [1.0, 2.0, 3.0, 4.0]
    assert total['2021-03-05'] == 5.0 + 40.0


def test_which_names_a_variable_an_in_house_frame_lacks(in_house_frame):
    # it used to surface as a bare KeyError from pandas
    with pytest.raises(pf.PyvoaError, match="'cur_rae' \\(did you mean 'cur_rea'\\?\\)"):
        pf.get(input=in_house_frame, which='cur_rae')


def test_where_names_what_an_in_house_frame_lacks(in_house_frame):
    with pytest.raises(pf.PyvoaError, match='Not in your table: Paris'):
        pf.get(input=in_house_frame, which='cur_rea', where=['Ain', 'Paris'])


def test_getversion_is_git_describe_in_a_checkout():
    root = Path(pf.__file__).resolve().parent.parent
    if not (root / '.git').exists() or shutil.which('git') is None:
        pytest.skip('not a git checkout of pyvoa')
    expected = subprocess.run(
        ['git', '-C', str(root), 'describe', '--tags', '--always', '--dirty'],
        capture_output=True, encoding='utf-8', check=True,
    ).stdout.strip()
    assert pf.getversion() == expected


def test_getversion_falls_back_to_the_release_number_without_git(monkeypatch):
    def no_git(*args, **kwargs):
        raise FileNotFoundError('git')
    monkeypatch.setattr(pf.subprocess, 'run', no_git)
    assert pf.getversion() == 'v' + pyvoa.__version__


@pytest.mark.parametrize('requested, expected', [
    ('', '-g512aefe'),
    ('main', '-g512aefe'),
    ('v' + pyvoa.__version__, ''),
])
def test_getversion_names_the_commit_pip_installed_from_git(monkeypatch, requested, expected):
    monkeypatch.setattr(pf, '_git_describe', lambda root: '')
    monkeypatch.setattr(pf, '_pip_git_commit',
                        lambda here: ('512aefe842db700c34334cde9da0fa6159a3aaf8', requested))
    assert pf.getversion() == 'v' + pyvoa.__version__ + expected


class FakeDistribution:
    """Stand in for the importlib.metadata view of an installed pyvoa."""

    def __init__(self, front, direct_url):
        self.front, self.direct_url = front, direct_url

    def locate_file(self, path):
        """Return where the installation keeps ``path``."""
        return self.front

    def read_text(self, name):
        """Return the ``direct_url.json`` pip wrote, or None."""
        return self.direct_url


GIT_URL = '{"url": "https://github.com/pyvoa/pyvoa.git", "vcs_info": {"vcs": "git", %s}}'


@pytest.mark.parametrize('direct_url, expected', [
    (GIT_URL % '"commit_id": "512aefe842db", "requested_revision": "main"', ('512aefe842db', 'main')),
    (GIT_URL % '"commit_id": "512aefe842db"', ('512aefe842db', '')),
    ('{"url": "file:///home/someone/pyvoa", "dir_info": {}}', ('', '')),
    (None, ('', '')),
])
def test_pip_git_commit_reads_direct_url(monkeypatch, tmp_path, direct_url, expected):
    front = tmp_path / 'pyvoa' / 'front.py'
    monkeypatch.setattr(pf.metadata, 'distribution', lambda name: FakeDistribution(front, direct_url))
    assert pf._pip_git_commit(front.resolve()) == expected


def test_pip_git_commit_ignores_another_copy(monkeypatch, tmp_path):
    direct_url = '{"vcs_info": {"vcs": "git", "commit_id": "512aefe842db"}}'
    monkeypatch.setattr(pf.metadata, 'distribution',
                        lambda name: FakeDistribution(tmp_path / 'other' / 'front.py', direct_url))
    assert pf._pip_git_commit((tmp_path / 'pyvoa' / 'front.py').resolve()) == ('', '')


def test_listwhom_detailed_tells_disease_provider_licence_and_availability():
    # read from the descriptors, offline (reviewer 4, point 10; reviewer 2,
    # point 2, for the provider)
    whom = pf.listwhom(detailed=True)
    assert list(whom.columns) == ["disease", "provider", "iso3", "granularity",
                                  "licence", "availability"]
    assert whom.loc["mpoxgh", "disease"] == "mpox"
    assert whom.loc["sumeau", "provider"] == "Santé publique France (SUM'Eau)"
    assert whom.loc["imed", "licence"] == "CC BY-NC 4.0"
    assert whom.loc["ebolardc", "availability"] == "live only"
    assert whom.loc["phe", "availability"] == "archive only"
    assert whom.loc["owid", "availability"] == "archive and live"
    assert (whom[["disease", "provider", "licence"]] != "").all().all()


@pytest.mark.parametrize("verbosity, shown", [(1, True), (0, False)])
def test_the_summary_of_setwhom_gives_the_catalogue_entry(
    monkeypatch, capsys, verbosity, shown,
):
    # the disease and the licence listwhom gives, said when a database is
    # selected, unless pyvoa is silent
    from pyvoa import tools

    front = pf.__pyvoafront_instance__
    monkeypatch.setattr(front, "db", "imed")
    monkeypatch.setattr(tools, "_verbose_mode", verbosity)
    dates = pd.to_datetime(["2020-02-26", "2022-12-20"])
    front.get_echoinfo({"lwhich": ["tot_cases"], "lwhere": ["Achaia"],
                        "mypd": pd.DataFrame({"date": dates})})
    out = capsys.readouterr().out
    for said in ("Disease :  COVID-19", "Provider :  iMEdD Lab", "CC BY-NC 4.0",
                 "Availability :  archive and live"):
        assert (said in out) is shown


def test_setwhom_answers_from_the_parse_when_reload_false_had_to_parse(monkeypatch):
    # with no pickle on this machine, reload=False parses (GPDBuilder.factory):
    # front must then answer from that parse, not from saved lists it lacks
    front = pf.__pyvoafront_instance__
    for name in ("db", "reload", "gpdbuilder", "gpdbuilderdata", "gpdbuildergeo",
                 "allvisu", "lwhich", "lwhere"):
        monkeypatch.setattr(front, name, getattr(front, name, None), raising=False)
    monkeypatch.setattr(front, "get_echoinfo", lambda dico=None: None)

    class Builder:
        def __init__(self, db_name=None, parse=True):
            self.reload = parse

        def factory(self, reload):
            self.reload = True      # nothing saved: parsed instead
            return pd.DataFrame(), None, None

        def listwhich(self):
            return ["from the parse"]

        def listwhere(self, cluster_and_not=True):
            return ["From the parse"]

    monkeypatch.setattr(pf.builder, "GPDBuilder", Builder)
    front.setwhom("dpc", reload=False)
    assert front.reload
    assert front.listwhich() == ["from the parse"]
    assert front.listwhere() == ["From the parse"]
