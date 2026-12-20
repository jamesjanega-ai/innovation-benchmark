"""Independent check of innovation_benchmark.csv before the site is published.

Usage: python verify_csv.py innovation_benchmark.csv
The last line reads "ERRORS: none" or "ERRORS: <count> (<names>)". The workflow stops on any error.
A failure listed in verify_exceptions.csv (ticker, check, detail, reason) is reported as KNOWN, not as an error.
Each known failure was inspected against the filing; the reason column says what was found.
"""
import csv, os, random, re, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
path = sys.argv[1]
rows = list(csv.DictReader(open(path, encoding='utf-8')))
roster = list(csv.DictReader(open(os.path.join(HERE, 'roster.csv'), encoding='utf-8-sig')))
known = {(r['ticker'], r['check'], r['detail']): r['reason'] for r in csv.DictReader(open(os.path.join(HERE, 'verify_exceptions.csv'), encoding='utf-8-sig'))} \
    if os.path.exists(os.path.join(HERE, 'verify_exceptions.csv')) else {}
res = []


def chk(name, items, detail_ok=''):
    """items: list of (ticker, detail) failures."""
    new = [(t, d) for t, d in items if (t, name, d) not in known]
    old = [(t, d) for t, d in items if (t, name, d) in known]
    res.append(('PASS' if not new else 'FAIL', name, ', '.join('%s %s' % x for x in new) or detail_ok,
                ', '.join('%s %s' % x for x in old)))


f = lambda x: float(x) if x not in ('', None) else None
ids_in = {r['industry_id'] for r in rows}
scope = {t.strip() for r in roster if r['group_id'] in ids_in for t in (r['target'], r['peer_1'], r['peer_2'], r['peer_3']) if t and t.strip()}
keys = [(r['ticker'], r['industry_id'], r['fiscal_year']) for r in rows]
chk('No key repeats', [('', '%s/%s/%s' % k) for k in set(keys) if keys.count(k) > 1] if len(keys) != len(set(keys)) else [], '%d rows' % len(rows))
chk('Every ticker in scope has a row', [(t, '') for t in sorted(scope - {r['ticker'] for r in rows})])
random.seed(1)
bad = []
for r in random.sample(rows, min(20, len(rows))):
    rev, v, rnd = f(r['revenue']), f(r['value_metric']), f(r['rnd'])
    if f(r['x_index']) is not None:
        m = v / rev * 100
        if abs(m - f(r['margin_pct'])) > 5 / abs(rev) + 0.02 or abs(f(r['margin_pct']) / f(r['peer_margin_pct']) * 100 - f(r['x_index'])) > max(0.2, 0.002 * abs(f(r['x_index']))):
            bad.append((r['ticker'], r['fiscal_year'] + ' X'))
    if f(r['y_index']) is not None:
        q = rnd / rev * 100
        if abs(q / f(r['peer_rnd_pct']) * 100 - f(r['y_index'])) > max(0.2, 0.002 * f(r['y_index'])):
            bad.append((r['ticker'], r['fiscal_year'] + ' Y'))
chk('20 random rows recompute X and Y from their own row', bad)
meds = {}
for r in rows:
    if r['peer_basis'] == 'industry' and f(r['x_index']) is not None:
        meds.setdefault((r['industry_id'], r['fiscal_year']), []).append(f(r['x_index']))
chk('Median X per industry-year reads 100', [('industry ' + k[0], 'FY%s median %.1f' % (k[1], statistics.median(v)))
                                              for k, v in meds.items() if abs(statistics.median(v) - 100) > 0.5])
gp = []
for r in rows:
    if r['value_method'] == 'gross_profit_reported' and f(r['cost_of_revenue']) is not None:
        if abs(f(r['value_metric']) - (f(r['revenue']) - f(r['cost_of_revenue']))) > 0.01 * abs(f(r['value_metric'])):
            gp.append((r['ticker'], r['fiscal_year']))
chk('Reported gross profit = revenue - cost within 1%', sorted(set(gp)))
VERIFIED_RAMP = {'LCID', 'RIVN'}
jumps, by = [], {}
for r in rows:
    by.setdefault((r['ticker'], r['industry_id']), []).append(r)
for k, rs in by.items():
    rs = sorted([r for r in rs if f(r['revenue'])], key=lambda r: r['fiscal_year'])
    for a, b in zip(rs, rs[1:]):
        q = f(b['revenue']) / f(a['revenue'])
        if (q > 10 or q < 0.1) and k[0] not in VERIFIED_RAMP:
            jumps.append((k[0], '%s->%s' % (a['fiscal_year'], b['fiscal_year'])))
chk('No revenue moves more than tenfold in a year', sorted(set(jumps)))
nq, long_ = [], []
for r in rows:
    ev = r['h2_evidence']
    for t in ('named', 'resourced', 'staged', 'sustained', 'prioritized'):
        if r['h2_' + t] == 'yes' and not re.search(rf'{t}: "[^"]+" \((10-K|20-F|40-F)[^)]*\)', ev):
            nq.append((r['ticker'], t))
    for q in re.findall(r'"([^"]+)"', ev):
        if len(q.split()) > 25:
            long_.append((r['ticker'], ''))
chk('Every yes carries a quote and a section', nq)
chk('Quotes are 25 words or fewer', sorted(set(long_)))
at = [(os.path.basename(p), '') for p in (path, os.path.join(HERE, 'innovation_candidates.csv'), os.path.join(HERE, 'innovation_signals.csv'))
      if os.path.exists(p) and '@' in open(p, encoding='utf-8').read()]
chk('No @ (e-mail address or contact) in the output files', at)
# anchors: fiscal 2025 figures from the agent instructions
if any(r['fiscal_year'] == '2025' for r in rows) and os.environ.get('SEC_USER_AGENT'):
    import benchmark as B
    if B.T == 2025:
        A = {'GOOGL': (1652044, 'gross'), 'LLY': (59478, 'gross'), 'PGR': (80661, 'insurance'), 'NEE': (753308, 'operating_income')}
        o = {}
        for t, (cik, cls) in A.items():
            L, _ = B.extract(t, cik, statement=False)
            rev = L['revenue'].get(2025)
            v, _, _ = B.value_metric(L, 2025, cls)
            o[t] = dict(rev=rev and round(rev[0]), rnd=L['rnd'].get(2025) and round(L['rnd'][2025][0]), v=None if v is None else round(v),
                        m=round(v / rev[0] * 100, 1) if (v is not None and rev) else None)
        exp = [('GOOGL', 'revenue', o['GOOGL']['rev'], 402836), ('GOOGL', 'R&D', o['GOOGL']['rnd'], 61087), ('GOOGL', 'gross profit', o['GOOGL']['v'], 240301),
               ('LLY', 'gross margin %', o['LLY']['m'], 83.0), ('PGR', 'margin %', o['PGR']['m'], 38.5), ('NEE', 'operating margin %', o['NEE']['m'], 30.2)]
        chk('Anchors hold (fiscal 2025)', [(t, '%s got %s expected %s' % (n, g, w)) for t, n, g, w in exp if g != w], '6 of 6')
for ok, name, d, kn in res:
    print('%s | %s | %s%s' % (ok, name, d, (' | KNOWN: ' + kn) if kn else ''))
fails = [name for ok, name, d, kn in res if ok == 'FAIL']
print('ERRORS: none' if not fails else 'ERRORS: %d (%s)' % (len(fails), '; '.join(fails)))
