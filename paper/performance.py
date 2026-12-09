"""Measure the time and the memory pyvoa takes: Supplementary Material S4.

Reviewers of the SoftwareX revision ask how fast pyvoa retrieves and processes
the data, and how much memory it needs (R1.2, R6.2, R6.8, E.1). This script
measures it, resource by resource, and writes S4:
``paper/supplementary/S4-performance.json`` (the machine, the versions, every
measurement and their summary) and ``S4-performance.md`` (the tables), which
``tests/test_paper.py`` checks against each other. ``--md`` writes the
Markdown again from the JSON, without measuring.

Each measurement runs in a process of its own, started afresh, so that no
module and no in-memory cache of Python or of pyvoa carries over from one to
the next; the processes run one after the other, never side by side, so that
they do not compete for the cores, the disk or the network. The script is
its own child: ``performance.py --child <step> <resource> <result.json>
<folder>`` runs one measurement and writes it, the parent starts those and
gathers them.

pyvoa keeps its cache in ``~/.cache/pyvoa.data_<user>``, from ``Path.home()``.
Every process is therefore started with ``HOME`` pointing into a working
folder of this script (``--root``), never at the user's own: the user's cache
is neither read nor written. ``MPLCONFIGDIR`` points at one folder of that
working folder, filled once before the first measurement, so that no
measurement pays for matplotlib building its font cache; ``MPLBACKEND`` is
``Agg``.

Steps, for each resource:

``cold``
    An empty cache (a new ``HOME``): ``import pyvoa.front``, then
    ``setwhom(db, reload=True)``, which downloads the geography and the data
    from the Zenodo archive, parses them and saves the pickles. The time and
    the bytes of every download are summed by wrapping
    ``pyvoa.tools._download``.
``parse``
    The cache the last ``cold`` step left, full: ``setwhom(db, reload=True)``
    parses the stored files again, after checking their MD5 against
    ``archive.json``, and saves the pickles again.
``pickles``
    The same cache: ``setwhom(db, reload=False)`` reads the pickles back.
``get``, ``plot-<vis>``, ``hist-<vis>``, ``map-<vis>``
    After an untimed ``setwhom(db, reload=False)``: one call, timed twice in
    the same process (the first call pays for the imports and the caches it
    fills, the second is what a session repeating it sees); for a chart, the
    writing of the file by ``savefig`` is timed apart (a PNG under
    matplotlib, which renders the figure; an HTML page under bokeh, which
    only serialises it: what the browser then draws is not measured).
    ``plot()`` draws the five locations of ``LOCATIONS``; the maps are drawn
    ``typeofmap='dense'``, without background tiles, so that no tile server
    is measured or called.

Memory is the peak resident set size of the process, ``ru_maxrss`` of
``resource.getrusage`` (kibibytes on Linux, bytes on macOS), read after the
import and after each step: it counts every allocation, those of numpy, GEOS,
GDAL and pyogrio included, which ``tracemalloc`` does not see, and it costs
nothing, whereas ``tracemalloc`` slows the allocations it traces several
times over. It is a peak, never lowered: the increase over a step is a lower
bound of what the step needed above what preceded it.

Each measurement also records the CPU time of its process over the step
(``time.process_time``, every thread, user and system): divided by the
elapsed time, it tells a step that computed (near 1, above 1 when a library
uses several threads) from one that waited, for the network or for a core.
Before each process the parent records the load average, and, around it, the
share of time some task of the system waited for a core (the ``some`` line of
``/proc/pressure/cpu``, Linux only): near 0 when the machine was at rest.

Run it on a machine at rest, on mains power: the machine, its power supply
and power profile, the load and the pressure are recorded, so that two runs
can be compared, or set apart. A first load on an empty cache is reported
twice, whole and without its downloads: what the downloads take depends on
the archive and the network, the rest on the machine. Standard library only
at import: the consistency job of the CI imports it with pytest alone.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import argparse
import datetime
import importlib.metadata
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
REPORT = ICI / 'supplementary' / 'S4-performance.json'
SORTIE = ICI / 'supplementary' / 'S4-performance.md'
PYTHON = sys.executable

# small to large, world-wide and sub-national, COVID-19 and measles, all read
# from the Zenodo archive, so that two runs measure the same data
RESOURCES = ['spf', 'owid', 'jhu-usa', 'europa', 'measles-usa']
# the five locations plot() draws: those where the default indicator of the
# resource peaks highest (pyvoa 1.0.0, 5 December 2026), so that every curve
# has values; a name the resource no longer gives is skipped
LOCATIONS = {'spf': ['Paris', 'Val-de-Marne', 'Hauts-de-Seine', 'Rhône', 'Nord'],
             'owid': ['Ecuador', 'France', 'Macao', 'Bolivia, Plurinational State of', 'Peru'],
             'jhu-usa': ['California', 'Texas', 'Florida', 'New York', 'Illinois'],
             'europa': ['Spain', 'Ireland', 'Italy', 'Norway', 'Belgium'],
             'measles-usa': ['South Carolina', 'Texas', 'Pennsylvania', 'Utah', 'Arizona']}
VIS = ['matplotlib', 'bokeh']
CALLS = ['get'] + [f'{c}-{v}' for c in ('plot', 'hist', 'map') for v in VIS]
STEPS = ['cold', 'parse', 'pickles'] + CALLS
# a child that takes longer is stopped and recorded as failed
TIMEOUT = 3600


# --------------------------------------------------------------------------
# child: one measurement in a fresh process
# --------------------------------------------------------------------------

def peak():
    """Return the peak resident set size of this process, in MiB."""
    import resource
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / 2**20 if sys.platform == 'darwin' else r / 2**10


def child(step, db, output, folder):
    """Run one step on one resource and write its result as JSON.

    Parameters
    ----------
    step : str
        One of ``STEPS``.
    db : str
        The data resource.
    output : str
        The JSON file the result is written to.
    folder : str
        Where the charts are saved.
    """
    res = {'step': step, 'resource': db}
    t = time.perf_counter()
    import pyvoa.front as pf
    from pyvoa import tools
    res['import_s'] = time.perf_counter() - t
    res['peak_import_mib'] = peak()

    # the downloads, summed: their share of a cold load, and the throughput
    downloads = {'n': 0, 'bytes': 0, 's': 0.0}
    original = tools._download

    def counted(url, headers):
        t0 = time.perf_counter()
        r = original(url, headers)
        downloads['s'] += time.perf_counter() - t0
        downloads['n'] += 1
        downloads['bytes'] += len(r.content)
        return r
    tools._download = counted

    def timed(f):
        before = peak()
        c0, t0 = time.process_time(), time.perf_counter()
        f()
        return {'s': time.perf_counter() - t0, 'cpu_s': time.process_time() - c0,
                'peak_mib': peak(), 'peak_rise_mib': peak() - before}

    if step in ('cold', 'parse', 'pickles'):
        res['measure'] = timed(lambda: pf.setwhom(db, reload=step != 'pickles'))
        inst = pf.__pyvoafront_instance__
        res['reparsed'] = bool(inst.gpdbuilder.reload) and step == 'pickles'
        data = inst.gpdbuilderdata
        res['size'] = {
            'rows': len(data),
            'locations': int(data['where'].nunique()),
            'indicators': len(pf.listwhich()),
            'first_date': str(data['date'].min())[:10],
            'last_date': str(data['date'].max())[:10],
            'table_mib': float(data.memory_usage(deep=True).sum()) / 2**20,
        }
        if step == 'cold':
            files = [p for p in Path(tools.tmpdir).iterdir() if p.is_file()]
            res['cache'] = {
                'files_downloaded': sum(1 for p in files if not p.name.endswith('.pkl')),
                'mib_downloaded': sum(p.stat().st_size for p in files
                                      if not p.name.endswith('.pkl')) / 2**20,
                'mib_pickles': sum(p.stat().st_size for p in files
                                   if p.name.endswith('.pkl')) / 2**20,
            }
    else:
        pf.setwhom(db, reload=False)
        res['peak_setwhom_mib'] = peak()
        pf.setbatch()
        call, _, vis = step.partition('-')
        if vis:
            t0 = time.perf_counter()
            pf.setvis(vis)
            res['setvis_s'] = time.perf_counter() - t0
        where = pf.listwhere()
        where = [where] if isinstance(where, str) else list(where)
        if call == 'get':
            def f():
                pf.get(what='daily', option='smooth7')
        elif call == 'plot':
            # a few curves, as one draws them: five locations holding values
            chosen = [x for x in LOCATIONS.get(db, []) if x in where] or where[:5]
            res['locations'] = chosen

            def f():
                pf.plot(where=chosen, what='daily', option='smooth7')
        elif call == 'hist':
            def f():
                pf.hist()
        else:
            def f():
                pf.map(typeofmap='dense')
        res['measure'] = timed(f)
        if vis:
            # bokeh appends '.html' itself
            name = Path(folder) / (f'{db}-{step}' + ('.png' if vis == 'matplotlib' else ''))
            res['write'] = timed(lambda: pf.savefig(str(name)))
        res['second'] = timed(f)
    res['downloads'] = downloads
    Path(output).write_text(json.dumps(res, indent=1), encoding='utf-8')


# --------------------------------------------------------------------------
# parent: the machine, the sequence of measurements, the summary
# --------------------------------------------------------------------------

def version(package):
    """Return the installed version of ``package``, or None."""
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return None


def read(path):
    """Return the stripped text of a file of the system, or None if it cannot be read."""
    try:
        return Path(path).read_text(encoding='utf-8').strip()
    except OSError:
        return None


def cpu_stall():
    """Return the seconds some task of the system has waited for a core since boot.

    The ``total`` of the ``some`` line of ``/proc/pressure/cpu`` (Linux 4.20
    and later, microseconds), or None where the system does not give it.
    """
    for line in (read('/proc/pressure/cpu') or '').splitlines():
        if line.startswith('some'):
            return int(line.rsplit('total=', 1)[1]) / 1e6
    return None


def power():
    """Return the power supply, the CPU frequency governor and the power profile (Linux)."""
    supplies = Path('/sys/class/power_supply')
    mains = None
    if supplies.is_dir():
        online = [read(d / 'online') for d in supplies.iterdir()
                  if read(d / 'type') == 'Mains']
        mains = None if not online else any(o == '1' for o in online)
    profile = read('/sys/firmware/acpi/platform_profile')
    if profile is None and shutil.which('powerprofilesctl'):
        profile = subprocess.run(['powerprofilesctl', 'get'], capture_output=True, text=True,
                                 check=False).stdout.strip() or None
    return {'mains': mains,
            'governor': read('/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor'),
            'profile': profile}


def installed():
    """Return where the pyvoa measured comes from: a wheel, an editable checkout, an index."""
    code = ('import importlib.metadata as m, json\n'
            'd = m.distribution("pyvoa")\n'
            'u = json.loads(d.read_text("direct_url.json") or "{}")\n'
            'print(json.dumps({"url": u.get("url"), '
            '"editable": u.get("dir_info", {}).get("editable", False)}))')
    out = subprocess.run([PYTHON, '-I', '-c', code], capture_output=True, text=True, check=False)
    try:
        u = json.loads(out.stdout)
    except ValueError:
        return None
    if not u['url']:
        return 'an index'
    name = u['url'].rstrip('/').rsplit('/', 1)[-1]
    return f"the checkout {name}, editable" if u['editable'] else name


def machine():
    """Return what the measurements depend on: hardware, system, power, versions, load."""
    cpu = platform.processor()
    try:
        for line in Path('/proc/cpuinfo').read_text(encoding='utf-8').splitlines():
            if line.startswith('model name'):
                cpu = line.split(':', 1)[1].strip()
                break
    except OSError:
        pass
    try:
        ram = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30
    except (ValueError, OSError, AttributeError):
        ram = None
    git = subprocess.run(['git', '-C', str(ICI.parent), 'describe', '--tags', '--always', '--dirty'],
                         capture_output=True, text=True, check=False).stdout.strip()
    pyvoa = subprocess.run([PYTHON, '-I', '-c', 'import pyvoa; print(pyvoa.__version__)'],
                           capture_output=True, text=True, check=False).stdout.strip()
    return {
        'date': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'cpu': cpu, 'cores': os.cpu_count(),
        'ram_gib': round(ram, 1) if ram else None,
        'system': platform.platform(),
        'python': platform.python_version(),
        'pyvoa': pyvoa, 'pyvoa_from': installed(), 'git': git,
        'power': power(),
        'packages': {p: version(p) for p in ('pandas', 'geopandas', 'numpy', 'shapely', 'pyogrio',
                                             'pyproj', 'matplotlib', 'bokeh', 'requests')},
        'load_average': os.getloadavg() if hasattr(os, 'getloadavg') else None,
    }


def launch(step, db, home, work, log):
    """Run one measurement in a fresh process with ``HOME=home`` and return its result."""
    output = work / f'{db}-{step}-{time.time_ns()}.json'
    env = dict(os.environ, HOME=str(home), MPLCONFIGDIR=str(work / 'mpl'), MPLBACKEND='Agg',
               PYTHONHASHSEED='0')
    load = os.getloadavg() if hasattr(os, 'getloadavg') else None
    stall = cpu_stall()
    t0 = time.perf_counter()
    with open(log, 'a', encoding='utf-8') as journal:
        journal.write(f'\n===== {db} {step} HOME={home}\n')
        journal.flush()
        try:
            p = subprocess.run([PYTHON, '-I', str(Path(__file__).resolve()), '--child', step, db,
                                str(output), str(work)],
                               env=env, cwd=str(work), stdout=journal, stderr=subprocess.STDOUT,
                               check=False, timeout=TIMEOUT)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = 'timeout'
    total = time.perf_counter() - t0
    if code == 0 and output.exists():
        res = json.loads(output.read_text(encoding='utf-8'))
        output.unlink()
    else:
        res = {'step': step, 'resource': db, 'failed': code}
    res['process_s'] = total
    res['load_before'] = load
    after = cpu_stall()
    res['cpu_pressure'] = None if stall is None or after is None else (after - stall) / total
    print(f'  {db:12} {step:16} ' +
          (f"{res['measure']['s']:8.2f} s  peak {res['measure']['peak_mib']:7.0f} MiB"
           if 'measure' in res else f'FAILED ({code}), see {log}'), flush=True)
    return res


def measure(resources, repetitions, colds, work):
    """Measure every step of every resource and return the list of results."""
    log = work / 'log.txt'
    # matplotlib builds its font cache once, here, not in a measurement
    subprocess.run([PYTHON, '-I', '-c', 'import matplotlib.pyplot'],
                   env=dict(os.environ, MPLCONFIGDIR=str(work / 'mpl'), MPLBACKEND='Agg'),
                   check=True)
    results = []
    for db in resources:
        print(f'{db}:', flush=True)
        warm = None
        for i in range(colds):
            home = work / f'home-{db}-cold{i}'
            if home.exists():
                shutil.rmtree(home)
            home.mkdir()
            res = launch('cold', db, home, work, log)
            res['repetition'] = i
            results.append(res)
            # the last cold cache serves the warm steps, the others go
            if warm is not None:
                shutil.rmtree(warm)
            warm = home
        if warm is None or 'measure' not in results[-1]:
            continue
        # one repetition of each step after the other, rather than all the
        # repetitions of a step in a row: a drift of the machine spreads over
        # every step instead of biasing one
        for i in range(repetitions):
            for step in STEPS[1:]:
                res = launch(step, db, warm, work, log)
                res['repetition'] = i
                results.append(res)
        shutil.rmtree(warm)
    return results


def stats(values):
    """Return the median, the minimum, the maximum and the count of ``values``."""
    if not values:
        return None
    return {'median': statistics.median(values), 'min': min(values), 'max': max(values),
            'n': len(values)}


def summary(results):
    """Summarise the results by resource and step."""
    out = {}
    for r in results:
        if 'measure' not in r:
            s = out.setdefault(r['resource'], {}).setdefault(r['step'], {})
            s['failures'] = s.get('failures', 0) + 1
    for db, step in sorted({(r['resource'], r['step']) for r in results}):
        rs = [r for r in results if r['resource'] == db and r['step'] == step and 'measure' in r]
        if not rs:
            continue
        s = out.setdefault(db, {}).setdefault(step, {})
        s['s'] = stats([r['measure']['s'] for r in rs])
        s['peak_mib'] = stats([r['measure']['peak_mib'] for r in rs])
        s['cpu_ratio'] = stats([r['measure']['cpu_s'] / r['measure']['s'] for r in rs
                                if 'cpu_s' in r['measure']])
        s['load_before'] = stats([r['load_before'][0] for r in rs if r.get('load_before')])
        s['cpu_pressure'] = stats([r['cpu_pressure'] for r in rs
                                   if r.get('cpu_pressure') is not None])
        s['import_s'] = stats([r['import_s'] for r in rs])
        s['peak_import_mib'] = stats([r['peak_import_mib'] for r in rs])
        if 'second' in rs[0]:
            s['second_s'] = stats([r['second']['s'] for r in rs])
        if 'write' in rs[0]:
            s['write_s'] = stats([r['write']['s'] for r in rs])
        if step == 'cold':
            s['download_s'] = stats([r['downloads']['s'] for r in rs])
            s['without_downloads_s'] = stats([r['measure']['s'] - r['downloads']['s'] for r in rs])
            s['mib_downloaded'] = stats([r['downloads']['bytes'] / 2**20 for r in rs])
            s['mib_per_s'] = stats([r['downloads']['bytes'] / 2**20 / r['downloads']['s']
                                    for r in rs if r['downloads']['s'] > 0])
            s['size'] = rs[-1]['size']
            s['cache'] = rs[-1]['cache']
        if step == 'pickles':
            s['reparsed'] = any(r.get('reparsed') for r in rs)
        if step.startswith('plot'):
            s['locations'] = rs[-1].get('locations')
    return out


def fmt(r, digits=2):
    """Format a summary as 'median [min–max]'."""
    if not r:
        return '–'
    if r['n'] == 1:
        return f"{r['median']:.{digits}f}"
    return f"{r['median']:.{digits}f} [{r['min']:.{digits}f}–{r['max']:.{digits}f}]"


def span(values, digits=2):
    """Format the range of ``values`` as 'min–max', or '–' when there is none."""
    values = [v for v in values if v is not None]
    if not values:
        return '–'
    lo, hi = min(values), max(values)
    return f'{lo:.{digits}f}' if f'{lo:.{digits}f}' == f'{hi:.{digits}f}' else f'{lo:.{digits}f}–{hi:.{digits}f}'


def text(report):
    """Return S4 as Markdown.

    Parameters
    ----------
    report : dict
        The JSON this script writes: ``machine``, ``protocol``, ``results``,
        ``summary``.

    Returns
    -------
    str
        The pyvoa measured, the machine and its state, the method, a summary
        by resource that sets the downloads apart, the size of each resource,
        the time and the memory of each step, and how to reproduce it.
    """
    m, p, syn, res = report['machine'], report['protocol'], report['summary'], report['results']
    ok = [r for r in res if 'measure' in r]
    packages = ', '.join(f'{k} {v}' for k, v in m['packages'].items() if v)

    def load(x):
        return ', '.join(f'{v:.2f}' for v in x) if x else 'not recorded'

    def median(e, key):
        return e[key]['median'] if e and e.get(key) else None

    pw = m.get('power') or {}
    supply = {True: 'on mains power', False: 'on battery'}.get(pw.get('mains'), 'power supply not recorded')
    state = [supply]
    if pw.get('governor'):
        state.append(f"CPU frequency governor `{pw['governor']}`")
    if pw.get('profile'):
        state.append(f"power profile `{pw['profile']}`")
    pressure = [r['cpu_pressure'] for r in ok if r.get('cpu_pressure') is not None]
    ratios = {kind: [r['measure']['cpu_s'] / r['measure']['s'] for r in ok
                     if 'cpu_s' in r['measure'] and (r['step'] == 'cold') == (kind == 'cold')]
              for kind in ('cold', 'other')}
    loads = [r['load_before'][0] for r in ok if r.get('load_before')]
    source = f", installed from {m['pyvoa_from']}" if m.get('pyvoa_from') else ''

    out = ['# Supplementary Material S4: execution time and memory', '',
           (f"pyvoa {m['pyvoa']}{source}, measured on {m['date'][:10]} by "
            f"`paper/performance.py` (`{m['git']}`)."), '',
           '## The machine and its state', '',
           (f"{m['cpu']}, {m['cores']} logical cores, {m['ram_gib']} GiB of memory, "
            f"{m['system']}; {', '.join(state)}. Python {m['python']}, {packages}."), '',
           (f"Load average over 1, 5 and 15 minutes: {load(m['load_average'])} at the "
            f"start, {load(m.get('load_average_end'))} at the end; over 1 minute, before "
            f"each process: {span(loads)} (the processes measured count in it too).")]
    if pressure:
        out.append(f"Share of the time some task of the system waited for a core, "
                   f"during each process (`/proc/pressure/cpu`): median "
                   f"{100 * statistics.median(pressure):.1f} %, at most {100 * max(pressure):.1f} %.")
    if ratios['other']:
        out.append(f"CPU time of the process over elapsed time, during the step: "
                   f"{span(ratios['other'])} for the steps on a full cache, "
                   f"{span(ratios['cold'])} for a first load, which waits for the network.")
    out += ['',
            '## The method', '',
            (f"Each step runs in a fresh process, one after the other, with its own "
             f"home folder, so that the cache of pyvoa is the one the step needs: empty "
             f"for `cold`, full for the others. `cold` is repeated {p['cold']} times, "
             f"each on a new empty cache, the other steps {p['repetitions']} times; a "
             f"cell gives the median and, in brackets, the minimum and the maximum. "
             f"Times are in seconds, memory in MiB: the peak resident set size of the "
             f"process (`ru_maxrss`), which counts the allocations of the geospatial "
             f"libraries too."), '',
            ('- `cold`: `setwhom(db, reload=True)` on an empty cache: the geography and '
             'the data downloaded from the Zenodo archive, parsed, the tables saved;'),
            '- `parse`: the same on a full cache: the stored files checked and parsed again;',
            '- `pickles`: `setwhom(db, reload=False)`: the saved tables read back;',
            f"- `get`: `{p['calls']['get']}`;",
            f"- `plot-<vis>`: `{p['calls']['plot']}`, under matplotlib or bokeh;",
            f"- `hist-<vis>`: `{p['calls']['hist']}`;",
            f"- `map-<vis>`: `{p['calls']['map']}`, without background tiles.", '',
            ('For a call, *second call* is the same call again in the same process, and '
             '*writing* the time `savefig` takes: a PNG under matplotlib, which renders '
             'the figure, an HTML page under bokeh, which only serialises it. '
             '*CPU / time* is the CPU time of the process over the elapsed time of the '
             'step: near 1 for a step that computed, below for one that waited.'), '',
            '## Summary', '',
            ('Medians. A first load on an empty cache is set apart in its downloads, '
             'which depend on the archive and the network, and the rest, which depends '
             'on the machine. *A call* is the range of the medians of the first `get`, '
             '`plot`, `hist` and `map`, under both libraries; *peak memory* the highest '
             'median over the steps.'), '',
            ('| Resource | Rows | Downloaded (MiB) | Downloads (s) | Throughput (MiB/s) '
             '| First load without downloads (s) | Parsing again (s) | Reading back (s) '
             '| A call (s) | Peak memory (MiB) |'),
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for db, s in syn.items():
        c = s.get('cold', {})
        if 's' not in c:
            continue
        calls = [median(s.get(k), 's') for k in CALLS]
        peaks = [median(e, 'peak_mib') for e in s.values()]
        out.append(f"| `{db}` | {c['size']['rows']:,} | {median(c, 'mib_downloaded'):.1f} | "
                   f"{median(c, 'download_s'):.2f} | {median(c, 'mib_per_s'):.1f} | "
                   f"{median(c, 'without_downloads_s'):.2f} | "
                   f"{fmt(s.get('parse', {}).get('s')).split(' ')[0]} | "
                   f"{fmt(s.get('pickles', {}).get('s')).split(' ')[0]} | {span(calls)} | "
                   f"{max(v for v in peaks if v is not None):.0f} |")
    out += ['', '## The resources', '',
            '| Resource | Rows | Locations | Indicators | Period | Downloaded (MiB) | Table (MiB) |',
            '|---|---:|---:|---:|---|---:|---:|']
    for db, s in syn.items():
        t = s.get('cold', {}).get('size')
        if t:
            out.append(f"| `{db}` | {t['rows']:,} | {t['locations']} | {t['indicators']} | "
                       f"{t['first_date']} – {t['last_date']} | "
                       f"{s['cold']['cache']['mib_downloaded']:.1f} | {t['table_mib']:.1f} |")
    out += ['', '## Time and memory, step by step', '',
            (f"In every process, `import pyvoa.front` takes "
             f"{span([r['import_s'] for r in ok])} s and leaves a peak of "
             f"{span([r['peak_import_mib'] for r in ok], 0)} MiB, before the step."), '',
            ('| Resource | Step | Time (s) | Downloads (s) | CPU / time | Second call (s) '
             '| Writing (s) | Peak memory (MiB) |'),
            '|---|---|---|---|---|---|---|---|']
    for db, s in syn.items():
        for step in STEPS:
            if step not in s:
                continue
            e = s[step]
            if 's' not in e:
                out.append(f"| `{db}` | {step} | failed ×{e.get('failures')} | | | | | |")
                continue
            note = ''
            if e.get('reparsed'):
                note = ' (parsed again: no saved table)'
            if e.get('failures'):
                note += f" ({e['failures']} failed)"
            out.append(f"| `{db}` | {step} | {fmt(e['s'])}{note} | {fmt(e.get('download_s'))} | "
                       f"{fmt(e.get('cpu_ratio'))} | {fmt(e.get('second_s'))} | "
                       f"{fmt(e.get('write_s'))} | {fmt(e['peak_mib'], 0)} |")
    out += ['', 'The locations `plot()` draws, for each resource:', '']
    out += [f"- `{db}`: " + ', '.join(s['plot-matplotlib']['locations']) + '.'
            for db, s in syn.items() if s.get('plot-matplotlib', {}).get('locations')]
    out += ['', '## Reproducing it', '', '```bash', 'make -C paper performance', '```', '',
            ('About fifteen minutes and 0.9 GiB downloaded from Zenodo for the five '
             'resources; `python paper/performance.py --resources <db> ... --repetitions '
             '<n> --cold <n>` measures fewer, `--md` writes this page again from its '
             'JSON. The user\'s own cache is neither read nor written.'), '']
    return '\n'.join(out)


def main(argv):
    """Measure and write S4, or, with ``--md``, write its Markdown again."""
    if argv[:1] == ['--child']:
        child(*argv[1:5])
        return 0
    a = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    a.add_argument('--resources', nargs='+', default=RESOURCES)
    a.add_argument('--repetitions', type=int, default=5,
                   help='repetitions of each step on a full cache (5)')
    a.add_argument('--cold', type=int, default=3,
                   help='repetitions of the cold load, each on a new empty cache (3)')
    a.add_argument('--root', default=tempfile.gettempdir(),
                   help='where the working folder (the home folders, the log) is created')
    a.add_argument('--output', type=Path, default=REPORT,
                   help='the JSON written; the Markdown goes next to it (S4)')
    a.add_argument('--md', action='store_true',
                   help='write the Markdown again from the JSON, without measuring')
    args = a.parse_args(argv)
    md = args.output.with_suffix('.md')
    if args.md:
        md.write_text(text(json.loads(args.output.read_text(encoding='utf-8'))), encoding='utf-8')
        print(f'-> {md}')
        return 0
    work = Path(tempfile.mkdtemp(prefix='pyvoa-perf-', dir=args.root))
    print(f'Working folder: {work}', flush=True)
    report = {'machine': machine(),
              'protocol': {'resources': args.resources, 'repetitions': args.repetitions,
                           'cold': args.cold, 'locations': LOCATIONS,
                           'calls': {'get': "get(what='daily', option='smooth7')",
                                     'plot': "plot(where=<five locations>, what='daily', option='smooth7')",
                                     'hist': 'hist()',
                                     'map': "map(typeofmap='dense')"},
                           'memory': 'peak resident set size of the process (ru_maxrss)'}}
    t0 = time.perf_counter()
    report['results'] = measure(args.resources, args.repetitions, args.cold, work)
    report['duration_s'] = time.perf_counter() - t0
    report['machine']['load_average_end'] = os.getloadavg() if hasattr(os, 'getloadavg') else None
    report['summary'] = summary(report['results'])
    args.output.write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    md.write_text(text(report), encoding='utf-8')
    print(f"{report['duration_s'] / 60:.1f} min -> {args.output}, {md}; log and charts in {work}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
