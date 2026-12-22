#!/usr/bin/env python3
"""Read-only performance benchmark of the running local stack.

Only GET pages are timed (after one login); nothing is written to the app. Reports hold
timings and counts only: no URLs, titles, note text or credentials, so they can be shared.

  python3 scripts/benchmark.py --report reports/benchmark-YYYY-MM-DD.json
  python3 scripts/benchmark.py --compare reports/benchmark-YYYY-MM-DD.json   # exit 1 on regression
"""
import argparse
import http.cookiejar
import json
import math
import platform
import re
import statistics
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Slower than baseline only counts when both limits are exceeded, so small jitter is ignored.
RATIO, FLOOR_MS = 1.5, 50
# Stop repeating a page after this long, so slow pages get fewer samples instead of a long run.
PAGE_BUDGET_SECONDS = 3
# A page this slow is timed once: its load time varies far less than the regression limit.
SINGLE_LOAD_MS = 10_000


def compose(*args):
    return subprocess.run(['docker', 'compose', *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def sql(statement):
    return compose('exec', '-T', 'db', 'psql', '-U', 'forgetfulme', '-d', 'forgetfulme', '-tAc', statement)


def summary(samples):
    ordered = sorted(samples)
    return {'p50_ms': round(statistics.median(ordered), 1),
            'p95_ms': round(ordered[math.ceil(len(ordered) * .95) - 1], 1),
            'max_ms': round(ordered[-1], 1), 'samples': len(ordered)}


def sign_in(base, env):
    client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    page = client.open(base + '/login', timeout=30).read().decode()
    token = re.search(r'name="csrf" value="([a-f0-9]+)"', page)[1]
    form = {'csrf': token, 'username': env['ADMIN_USER'], 'password': env['ADMIN_PASSWORD']}
    client.open(base + '/login', urllib.parse.urlencode(form).encode(), timeout=30).close()
    return client


def fetch(client, url):
    started = time.perf_counter()
    with client.open(url, timeout=120) as response:
        size = len(response.read())
        if response.status != 200 or '/login' in response.url:
            raise RuntimeError('Page did not load while signed in')
    return (time.perf_counter() - started) * 1000, size


def repeat(client, url, runs):
    samples, deadline = [], time.perf_counter() + PAGE_BUDGET_SECONDS
    while len(samples) < runs and (not samples or time.perf_counter() < deadline):
        samples.append(fetch(client, url)[0])
    return samples


def scenarios():
    busiest = sql("SELECT (visited_at AT TIME ZONE 'Indian/Maldives')::date FROM browser_visits GROUP BY 1 ORDER BY count(*) DESC,1 LIMIT 1")
    return {
        'health': '/health/ready',
        'overview': '/',
        'history_first_page': '/history',
        'history_last_page': '/history?page=1000000',
        'history_search_common': '/history?q=github',
        'history_search_two_words': '/history?q=docs+github',
        'history_search_no_match': '/history?q=zzqxnomatch',
        'history_date_range': '/history?from=2026-10-01&to=2026-10-31',
        'day_today': '/day',
        'day_busiest': '/day?date=' + (busiest or '2026-10-01'),
        'library_browse': '/library',
        'library_search_common': '/library?q=docker',
        'library_search_two_words': '/library?q=docker+compose',
        'library_search_no_match': '/library?q=zzqxnomatch',
        'vault_health': '/library/health',
        'page_scraping': '/history/capture',
    }


def resources():
    names = compose('ps', '--format', '{{.Name}}').split()
    if subprocess.run(['docker', 'inspect', 'crawl4ai'], capture_output=True).returncode == 0:
        names.append('crawl4ai')
    rows = subprocess.run(['docker', 'stats', '--no-stream', '--format', '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}', *names],
                          check=True, capture_output=True, text=True).stdout.splitlines()
    return {name: {'cpu': cpu, 'memory': memory.split(' / ')[0]} for name, cpu, memory in (row.split('|') for row in rows)}


def dataset():
    keys = ('visits', 'notes', 'captures', 'documents', 'sections', 'database_bytes')
    values = sql("SELECT (SELECT count(*) FROM browser_visits),(SELECT count(*) FROM day_notes),(SELECT count(*) FROM page_captures),"
                 "(SELECT count(*) FROM library_documents),(SELECT count(*) FROM library_chunks),pg_database_size(current_database())")
    return dict(zip(keys, map(int, values.split('|'))))


def captures():
    by_state = dict(line.split('|') for line in sql('SELECT state,count(*) FROM page_captures GROUP BY 1 ORDER BY 1').splitlines())
    finished = int(sql("SELECT count(*) FROM page_captures WHERE fetched_at > now()-interval '1 hour'"))
    return {'states': {state: int(n) for state, n in by_state.items()}, 'saved_last_hour': finished}


def compare(current, baseline):
    """Return regressed scenario names, printing every shared scenario."""
    slower = []
    print(f"\n{'compared with baseline':34}{'before p95':>12}{'now p95':>12}")
    for group in ('pages', 'concurrent'):
        for name, now in current[group].items():
            before = baseline.get(group, {}).get(name)
            if not before:
                continue
            bad = now['p95_ms'] > before['p95_ms'] * RATIO and now['p95_ms'] - before['p95_ms'] > FLOOR_MS
            slower += [f'{group}/{name}'] if bad else []
            print(f"{group + '/' + name:34}{before['p95_ms']:>12,.1f}{now['p95_ms']:>12,.1f}{'  SLOWER' if bad else ''}")
    if current['dataset'] != baseline.get('dataset'):
        print('Note: the amount of stored data differs from the baseline.')
    return slower


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--runs', type=int, default=20, help='most timed requests per page; slow pages stop early (default 20)')
    parser.add_argument('--clients', type=int, default=4, help='parallel clients for the concurrent test (default 4)')
    parser.add_argument('--report', type=Path, help='write the JSON report here')
    parser.add_argument('--compare', type=Path, help='baseline JSON report; exit 1 when a page regressed')
    args = parser.parse_args()
    if args.runs < 5 or not 1 <= args.clients <= 16:
        parser.error('Use at least 5 runs and 1-16 clients')
    baseline = json.loads(args.compare.read_text()) if args.compare else None
    env = dict(line.split('=', 1) for line in (ROOT / '.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
    base = 'http://localhost:' + env.get('HTTP_PORT', '8080')
    client = sign_in(base, env)
    pages = {}
    print(f"{'page':30}{'first':>10}{'p50':>10}{'p95':>10}{'max':>10}{'samples':>9}{'size KB':>9}")
    targets = scenarios()
    for name, path in targets.items():
        first, size = fetch(client, base + path)
        result = {'first_ms': round(first, 1), **summary([first] if first > SINGLE_LOAD_MS else repeat(client, base + path, args.runs)), 'bytes': size}
        pages[name] = result
        print(f"{name:30}{first:>10,.1f}{result['p50_ms']:>10,.1f}{result['p95_ms']:>10,.1f}{result['max_ms']:>10,.1f}{result['samples']:>9}{size / 1024:>9,.0f}", flush=True)
    concurrent = {}
    print(f'\n{args.clients} clients at once')
    for name in ('history_search_common', 'day_busiest', 'library_search_common'):
        started = time.perf_counter()
        with ThreadPoolExecutor(args.clients) as pool:
            batches = pool.map(lambda _: repeat(client, base + targets[name], args.runs), range(args.clients))
            samples = [sample for batch in batches for sample in batch]
        concurrent[name] = {**summary(samples), 'requests_per_second': round(len(samples) / (time.perf_counter() - started), 1)}
        print(f"{name:30}p50 {concurrent[name]['p50_ms']:,.1f}  p95 {concurrent[name]['p95_ms']:,.1f}  {concurrent[name]['requests_per_second']} req/s", flush=True)
    report = {'measured_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'commit': subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
              'method': {'max_runs': args.runs, 'page_budget_seconds': PAGE_BUDGET_SECONDS, 'single_load_over_ms': SINGLE_LOAD_MS, 'clients': args.clients, 'transport': 'localhost through the proxy, new connection per request',
                         'background_workers': 'left running', 'regression_rule': f'p95 over {RATIO}x and more than {FLOOR_MS} ms slower'},
              'environment': {'system': platform.system(), 'machine': platform.machine()},
              'dataset': dataset(), 'pages': pages, 'concurrent': concurrent, 'captures': captures(), 'resources': resources()}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + '\n')
        print(f'\nSaved {args.report}')
    if baseline:
        slower = compare(report, baseline)
        print('\nREGRESSED: ' + ', '.join(slower) if slower else '\nNo regressions.')
        return 1 if slower else 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
