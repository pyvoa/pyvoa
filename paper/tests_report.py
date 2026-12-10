"""Report the tests of a release: Supplementary Material S5.

Reviewers of the SoftwareX revision ask for the results of the tests of the
release the paper describes: their number, categories, platforms, versions
of Python and of the dependencies, failures and coverage, in a report that
outlives the continuous integration (R1.5, R2.1, R3.5, R4.6, R6.8). GitHub
keeps the logs of a run for 90 days only; this script reads, through the
GitHub API, the run of the CI on the commit of the release, and keeps what
they say in ``paper/supplementary/S5-tests.json``:

- the run: its id, address, commit, the tag at that commit, its date;
- every job: its runner and operating system, the versions of Python,
  pandas, geopandas and numpy it installed, how long it took, its outcome,
  and the line pytest ends on (passed, skipped, expected failures,
  deselected...), with the coverage the job printed;
- the coverage of each module of ``pyvoa/``, from the ``coverage.xml`` a job
  uploads;
- with ``--checkout``, a checkout of the release: the tests it holds,
  module by module, in the offline selection and under ``-m network``, as
  ``pytest --collect-only`` lists them there.

``S5-tests.md`` is written from that JSON, and ``--md`` writes it again
without reading GitHub; ``tests/test_paper.py`` checks that the Markdown
follows the JSON and that the figures section 3 of the paper gives are its
own. Reading the logs needs a token: ``GITHUB_TOKEN`` (any token that can
read the repository). Standard library only: the consistency job of the CI
imports it with pytest alone.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
https://pyvoa.org/
"""

import argparse
import io
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
REPORT = ICI / 'supplementary' / 'S5-tests.json'
SORTIE = ICI / 'supplementary' / 'S5-tests.md'
# the offline and network suites measured together, once, on a local machine
NETWORK = ICI / 'supplementary' / 'S5-coverage-network.json'
API = 'https://api.github.com/repos/pyvoa/pyvoa'
# the packages whose version each job installed is reported
PACKAGES = ['pandas', 'geopandas', 'numpy']
# a GitHub log line starts with its time stamp
STAMP = re.compile(r'^\d{4}-\d\d-\d\dT[\d:.]+Z ?')
OUTCOMES = ['passed', 'failed', 'errors', 'skipped', 'xfailed', 'xpassed', 'deselected', 'rerun',
            'warnings']


# --------------------------------------------------------------------------
# reading GitHub
# --------------------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Stop at a redirection, which ``get`` follows without the token."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Follow no redirection, so that it comes back as an HTTPError."""
        return


def get(url, token):
    """Return the body of ``url`` from the GitHub API.

    A log or an artefact is a redirection to a signed address of another
    host, which is followed without sending the token there.
    """
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'pyvoa-paper',
               'X-GitHub-Api-Version': '2022-11-28'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(urllib.request.Request(url, headers=headers), timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308):
            raise
        location = e.headers['Location']
    with urllib.request.urlopen(urllib.request.Request(location, headers={'User-Agent': 'pyvoa-paper'}),
                                timeout=300) as r:
        return r.read()


def lines(log):
    """Return the lines of a job's log without their time stamps."""
    return [STAMP.sub('', x) for x in log.splitlines()]


def outcome(log):
    """Return the counts of the last line pytest ended on, its duration and the line itself."""
    final = None
    for x in lines(log):
        m = re.search(r'\b(\d+ (?:passed|failed|errors?|skipped|deselected|xfailed)\b.*?) in '
                      r'([\d.]+)s\b', x)
        if m:
            final = m
    if final is None:
        return None
    counts = {k: 0 for k in OUTCOMES}
    for n, what in re.findall(r'(\d+) (\w+)', final.group(1)):
        what = {'error': 'errors', 'warning': 'warnings'}.get(what, what)
        if what in counts:
            counts[what] = int(n)
    return {'counts': counts, 'seconds': float(final.group(2)), 'line': final.group(0).strip('= ')}


def system(log):
    """Return the operating system the runner reports at the top of the log."""
    xs = lines(log)
    for k, x in enumerate(xs):
        if x.startswith('##[group]Operating System'):
            words = []
            for y in xs[k + 1:]:
                if y.startswith('##['):
                    break
                words.append(y.strip())
            return ' '.join(words[:2])
    return None


def versions(log):
    """Return the versions of Python and of ``PACKAGES`` the job installed.

    Read, by decreasing priority, from the ``conda list`` of a conda job,
    from what ``uv`` installed (``+ pandas==2.1.1``), then from pip's last
    *Successfully installed* line; Python from setup-python, or conda.
    """
    xs = lines(log)
    found = {}
    m = next((re.search(r'Successfully set up CPython \(([\d.]+)\)', x) for x in xs
              if 'Successfully set up CPython' in x), None)
    if m:
        found['python'] = m.group(1)
    pip = [x for x in xs if x.startswith('Successfully installed ')]
    for p in PACKAGES:
        for x in pip:
            m = re.search(rf'(?:^|\s){p}-([\d.]+)(?:\s|$)', x)
            if m:
                found[p] = m.group(1)
        for x in xs:
            m = re.match(rf'\s*\+ {p}==([\d.]+)\s*$', x)
            if m:
                found[p] = m.group(1)
    for x in xs:
        m = re.match(r'(python|pandas|geopandas|numpy)\s+(\d[\w.]*)\s+\S+(\s+\S+)?\s*$', x)
        if m:
            found[m.group(1)] = m.group(2)
    return {k: found.get(k) for k in ['python'] + PACKAGES}


def coverage_total(log):
    """Return the TOTAL line of the coverage the job printed: statements, missed, percent."""
    for x in lines(log):
        m = re.match(r'TOTAL\s+(\d+)\s+(\d+)\s+(\d+)%', x)
        if m:
            return {'statements': int(m.group(1)), 'missed': int(m.group(2)),
                    'percent': int(m.group(3))}
    return None


def coverage_modules(xml):
    """Return the line coverage of each file of a ``coverage.xml``."""
    out = {}
    for c in ET.fromstring(xml).iter('class'):
        hits = [int(x.get('hits')) for x in c.iter('line')]
        out[c.get('filename')] = {'statements': len(hits),
                                  'missed': sum(1 for h in hits if h == 0)}
    return dict(sorted(out.items()))


def kind(name):
    """Return what a job of the workflow does, from its name."""
    if name.startswith('pytest -m network'):
        return 'network'
    if 'live sources' in name:
        return 'live'
    if name.startswith('pytest ('):
        return 'offline'
    return 'check'


def collect(checkout, python):
    """Return the tests of a checkout, module by module, offline and under ``-m network``.

    ``python -m pytest`` from the checkout imports the pyvoa of the
    checkout, the folder it is run from coming first on the path.
    """
    def ids(*options):
        r = subprocess.run([python, '-m', 'pytest', '--collect-only', '-q', '-p', 'no:cacheprovider',
                            *options], cwd=checkout, capture_output=True, text=True, check=True)
        return [x for x in r.stdout.splitlines() if '::' in x]
    out = {}
    for selection, options in (('offline', ()), ('network', ('-m', 'network'))):
        for test in ids(*options):
            module = test.split('::')[0]
            out.setdefault(module, {'offline': 0, 'network': 0})[selection] += 1
    for module, entry in out.items():
        source = (Path(checkout) / module).read_text(encoding='utf-8')
        m = re.match(r'\s*(?:"""|\'\'\')\s*([^\n]*?)\s*(?:"""|\'\'\')?\s*$', source.split('\n', 1)[0])
        entry['about'] = m.group(1) if m else None
    return dict(sorted(out.items()))


def reasons(checkout, python):
    """Return the tests the offline suite of a checkout skips, or expects to fail, and why.

    The offline suite is run there with ``-rsx``, which ends on one line per
    such test; the CI logs give their number only.
    """
    r = subprocess.run([python, '-m', 'pytest', '-q', '-rsx', '-p', 'no:cacheprovider'],
                       cwd=checkout, capture_output=True, text=True, check=False)
    out = []
    for x in r.stdout.splitlines():
        m = re.match(r'SKIPPED \[\d+\] ([^:]+):\d+: (.*)$', x)
        if m:
            out.append({'outcome': 'skipped', 'test': m.group(1), 'reason': m.group(2)})
        m = re.match(r'XFAIL (\S+) - (.*)$', x)
        if m:
            out.append({'outcome': 'xfailed', 'test': m.group(1), 'reason': m.group(2)})
    return out


def fetch(run, token, checkout=None, python=sys.executable):
    """Read the run ``run`` of the CI and return the report of S5."""
    r = json.loads(get(f'{API}/actions/runs/{run}', token))
    tag = subprocess.run(['git', '-C', str(ICI.parent), 'describe', '--tags', '--exact-match',
                          r['head_sha']], capture_output=True, text=True, check=False).stdout.strip()
    report = {'run': {'id': r['id'], 'url': r['html_url'], 'workflow': r['name'],
                      'event': r['event'], 'branch': r['head_branch'], 'commit': r['head_sha'],
                      'tag': tag or None, 'date': r['run_started_at'],
                      'conclusion': r['conclusion']}}
    jobs = json.loads(get(f'{API}/actions/runs/{run}/jobs?per_page=100', token))['jobs']
    report['jobs'] = []
    for j in sorted(jobs, key=lambda j: (['offline', 'network', 'live', 'check'].index(kind(j['name'])),
                                         j['name'])):
        log = get(f"{API}/actions/jobs/{j['id']}/logs", token).decode('utf-8', 'replace')
        report['jobs'].append({
            'name': j['name'], 'kind': kind(j['name']), 'runner': (j.get('labels') or [None])[0],
            'system': system(log), 'versions': versions(log),
            'started': j['started_at'], 'completed': j['completed_at'],
            'conclusion': j['conclusion'], 'pytest': outcome(log),
            'coverage': coverage_total(log)})
    report['coverage'] = {}
    arts = json.loads(get(f'{API}/actions/runs/{run}/artifacts', token))['artifacts']
    for a in sorted(arts, key=lambda a: a['name']):
        if a['name'].startswith('coverage-'):
            z = zipfile.ZipFile(io.BytesIO(get(a['archive_download_url'], token)))
            xml = next(n for n in z.namelist() if n.endswith('.xml'))
            report['coverage'][a['name']] = coverage_modules(z.read(xml))
    if checkout:
        report['tests'] = collect(checkout, python)
        report['not_passed'] = reasons(checkout, python)
    return report


# --------------------------------------------------------------------------
# the figures, and the Markdown
# --------------------------------------------------------------------------

def totals(report):
    """Return the figures the paper states: tests, configurations, coverage, network tests.

    Every offline job must agree on the tests that pass, and every network
    job; a figure that differs between two jobs is returned as None.
    """
    def same(values):
        values = set(values)
        return values.pop() if len(values) == 1 else None
    off = [j for j in report['jobs'] if j['kind'] == 'offline']
    net = [j for j in report['jobs'] if j['kind'] == 'network']
    cov = [j['coverage']['percent'] for j in off if j['coverage']]
    return {'offline_passed': same(j['pytest']['counts']['passed'] for j in off if j['pytest']),
            'configurations': len(off),
            'coverage_min': min(cov) if cov else None, 'coverage_max': max(cov) if cov else None,
            'network_passed': same(j['pytest']['counts']['passed'] for j in net if j['pytest']),
            'network_jobs': len(net),
            'jobs': len(report['jobs']),
            'succeeded': sum(j['conclusion'] == 'success' for j in report['jobs'])}


def minutes(job):
    """Return how long a job took, in minutes, from its start and end times."""
    import datetime

    def t(x):
        return datetime.datetime.fromisoformat(x.replace('Z', '+00:00'))
    return (t(job['completed']) - t(job['started'])).total_seconds() / 60


# what a test that does not pass in the release stands for, said for a reader
# rather than as pytest gives its reason
EXPLAINED = {
    'tests/test_paper.py': ('the check of Supplementary Material S4, which was measured '
                            'after the tag, on the published wheel'),
    'tests/test_paper.py::test_within_softwarex_word_limit': (
        'a check of the length of this manuscript, expected to fail until its final '
        'version'),
}
# the modules of the tag that open on no docstring of their own
ABOUT = {
    'tests/test_front.py': ('the user interface on small in-house tables with known values: '
                            'the transformations of Section 2.2 (missing days, `daily`, '
                            '`weekly`, `smooth7`, `nonneg`, `sumall`), the dates without a '
                            'value, `where` and `which`, the catalogue'),
}


def text(report):
    """Return S5 as Markdown.

    Parameters
    ----------
    report : dict
        The JSON this script writes: ``run``, ``jobs``, ``coverage`` and,
        when a checkout was given, ``tests``.

    Returns
    -------
    str
        A summary, the outcome of each job, the tests module by module and
        the coverage module by module; the versions of each job and the
        line pytest ended it on are in the JSON it names.
    """
    r, t = report['run'], totals(report)
    net = network_coverage()
    release = (f"pyvoa {r['tag'].lstrip('v')} (tag `{r['tag']}`)" if r['tag']
               else f"commit `{r['commit'][:7]}`")
    coverage = (f"{t['coverage_min']} %" if t['coverage_min'] == t['coverage_max']
                else f"{t['coverage_min']} to {t['coverage_max']} %")
    out = ['# Supplementary Material S5: the tests of the release', '',
           '## In short', '',
           (f"For R1.5, R2.1, R3.5, R4.6, R6.8 and E.1: the continuous integration of "
            f"{release}, run [{r['id']}]({r['url']}) on its commit, {r['date'][:10]}; "
            f"{t['succeeded']} of its {t['jobs']} jobs succeeded. GitHub deletes the logs of "
            "a run after 90 days: this page keeps what they say."), '',
           (f"- **Offline suite**: {t['offline_passed']} tests pass on each of "
            f"{t['configurations']} configurations (Linux, macOS, Windows, conda, Python 3.10 "
            f"to 3.14, the lowest declared dependencies), with a line coverage of {coverage} "
            "where it is measured"
            + (f" ({network_total(net)} % with the network tests, measured once on a local "
               "machine)" if net else '')
            + ". Network access is refused to these tests."),
           (f"- **Network tests**: {t['network_passed']} tests pass in each of "
            f"{t['network_jobs']} jobs, with the newest and the lowest declared "
            "dependencies: they build the geography and check every resource against its "
            "source files (Supplementary Material S3)."),
           ('- **Live sources**: the same comparison on the providers\' current files. '
            '**Checks**: lint, consistency of the paper with the code, known '
            'vulnerabilities of the dependencies.')]
    if report.get('not_passed'):
        out += ['', 'In the offline suite, one test does not pass by design in each of these ways:', '']
        out += [f"- {e['outcome']}: {EXPLAINED.get(e['test'], e['reason'])}."
                for e in report['not_passed']]
    oldest = [j for j in report['jobs'] if 'oldest' in j['name'] and j['versions'].get('pandas')]
    out += ['', '## The jobs', '']
    if oldest:
        v = oldest[0]['versions']
        out += [('The jobs run with the newest releases of the dependencies, except the '
                 '*oldest* ones, at the lowest versions pyvoa declares: '
                 + ', '.join(f"{k} {v[k]}" for k in PACKAGES if v.get(k)) + '.'), '']
    out += ['| Job | System | Python | Passed | Failed | Skipped | Xfailed | Coverage | Outcome |',
            '|---|---|---|---:|---:|---:|---:|---:|---|']
    for j in report['jobs']:
        p = j['pytest']
        n = (lambda k, c=p['counts']: str(c[k])) if p else (lambda k: '–')
        python = j['versions']['python'] or '–'
        out.append(f"| {j['name']} | {j['system'] or '–'} | {python} | {n('passed')} | "
                   f"{n('failed')} | {n('skipped')} | {n('xfailed')} | "
                   f"{str(j['coverage']['percent']) + ' %' if j['coverage'] else '–'} | "
                   f"{j['conclusion']} |")
    if report.get('tests'):
        tests = report['tests']
        out += ['', '## The tests, module by module', '',
                ('*Offline*, the default selection; *network*, `pytest -m network`.'), '',
                '| Module | Offline | Network | What it tests |', '|---|---:|---:|---|']
        for m, e in tests.items():
            out.append(f"| `{m}` | {e['offline']} | {e['network']} | "
                       f"{e['about'] or ABOUT.get(m, '–')} |")
        out.append(f"| **total** | **{sum(e['offline'] for e in tests.values())}** | "
                   f"**{sum(e['network'] for e in tests.values())}** | |")
    if report.get('coverage'):
        names = list(report['coverage'])
        files = sorted({f for c in report['coverage'].values() for f in c})

        def pct(e):
            return (f"{100 * (e['statements'] - e['missed']) / e['statements']:.0f}"
                    if e and e['statements'] else '–')
        same = all(len({pct(report['coverage'][x].get(f)) for x in names}) == 1 for f in files)
        pythons = [x.split('-', 1)[1] for x in names]
        cols = names[-1:] if same else names
        heads = ([f'Lines run (%), Python {pythons[0]} to {pythons[-1]}'] if same
                 else [f'Python {p}' for p in pythons])
        if net:
            heads.append('With the network tests (%)')
        out += ['', '## Coverage, module by module', '',
                ('Lines of `pyvoa/` the offline suite runs, from the coverage report of each '
                 'Linux job' + (', the same on every version of Python' if same else '')
                 + '. The geographic layer and the parsing of whole resources run mostly in '
                 'the network tests, whose coverage the continuous integration does not measure.'), '',
                '| Module | Statements | ' + ' | '.join(heads) + ' |',
                '|---|---:|' + '---:|' * len(heads)]
        last = report['coverage'][names[-1]]
        for f in files:
            cells = [pct(report['coverage'][x].get(f)) for x in cols]
            if net:
                cells.append(pct(net['coverage'].get(f)))
            out.append(f"| `{f}` | {last.get(f, {}).get('statements', '–')} | "
                       + ' | '.join(cells) + ' |')
        if net:
            n = net['run']
            out += ['', (f"The last column was measured once on a local machine, not by the "
                         f"continuous integration, on tag `{n['tag']}` ({n['date']}; Python "
                         f"{n['python']}, pandas {n['pandas']}, geopandas {n['geopandas']}, numpy "
                         f"{n['numpy']}): the offline suite and the network tests together, "
                         f"{n['passed']['offline']} and {n['passed']['network']} tests passing, "
                         f"run {network_total(net)} % of the lines of `pyvoa/`.")]
    out += ['', '## Data file', '',
            ('- `S5-tests.json`: the run, and for each job its runner, the versions of Python, '
             'pandas, geopandas and numpy, the line pytest ended it on, its duration and its '
             'coverage, module by module.')]
    if net:
        out.append('- `S5-coverage-network.json`: the local measure with the network tests, '
                   'module by module, with its versions.')
    out.append('')
    return '\n'.join(out)


def network_coverage():
    """Return the coverage measured with the network tests, or None without its file."""
    return json.loads(NETWORK.read_text(encoding='utf-8')) if NETWORK.exists() else None


def network_total(net):
    """Return the line coverage of the whole package in ``net``, in whole percent."""
    c = net['coverage'].values()
    st = sum(e['statements'] for e in c)
    return round(100 * (st - sum(e['missed'] for e in c)) / st)


def main(argv):
    """Read a run of the CI and write S5, or, with ``--md``, write its Markdown again."""
    a = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    a.add_argument('--run', help='the id of the run of the CI on the commit of the release')
    a.add_argument('--checkout', help='a checkout of the release, whose tests are listed')
    a.add_argument('--python', default=sys.executable,
                   help='the python whose pytest lists them (this one)')
    a.add_argument('--md', action='store_true',
                   help='write the Markdown again from the JSON, without reading GitHub')
    args = a.parse_args(argv)
    if not args.md:
        if not args.run:
            a.error('--run is needed, or --md')
        report = fetch(args.run, os.environ.get('GITHUB_TOKEN'), args.checkout, args.python)
        REPORT.write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    report = json.loads(REPORT.read_text(encoding='utf-8'))
    SORTIE.write_text(text(report), encoding='utf-8')
    print(f'-> {REPORT}, {SORTIE}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
