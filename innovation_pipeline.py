#!/usr/bin/env python3
"""
innovation_pipeline.py - Innovation Economics benchmark, built from SEC EDGAR, for a hosted run on GitHub.

STAGES (run in this order; the GitHub workflow does it for you)
  python innovation_pipeline.py approved      Read approved rows from the review sheet (APPROVED_ROWS_URL)
                                              and write innovation_adjudications.csv.
  python innovation_pipeline.py text          Read the latest and prior annual report of each target. Find
                                              innovation signals. Store plain text and scan results in cache/.
  python innovation_pipeline.py build         Score every industry with benchmark.py. Write innovation_benchmark.csv,
                                              innovation_candidates.csv and innovation_signals.csv.
  python innovation_pipeline.py site          Write innovation_benchmark.html (one self-contained page).
  python innovation_pipeline.py publish       Write the folder public/ for GitHub Pages.
  python innovation_pipeline.py all           text, build, site, publish.

OPTIONS
  --tickers LLY,DE,NEE      text stage: only these targets.
  --industries 9,25         build stage: only these industries (default: all 74). For tests.
  --rescan                  text stage: run the scanner again on stored text. No download.

ENVIRONMENT
  SEC_USER_AGENT     Required. Organisation and contact e-mail. Kept as a GitHub secret. Never written to a file.
  APPROVED_ROWS_URL  Optional. The review sheet's web-app address with its link key.
  LATEST_FY          Optional. Latest of the five fiscal years. Default 2025.
  REFRESH_FACTS      Optional. "true" downloads the SEC financial data again.

Python 3.9 or later. Standard library only.
"""
import csv, datetime as dt, gzip, json, os, shutil, sys, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import secfetch, scanner          # noqa: E402

CACHE = os.path.join(HERE, 'cache')
ROSTER = os.path.join(HERE, 'roster.csv')
OUT_CSV = os.path.join(HERE, 'innovation_benchmark.csv')
CAND_CSV = os.path.join(HERE, 'innovation_candidates.csv')
SIG_CSV = os.path.join(HERE, 'innovation_signals.csv')
ADJ_CSV = os.path.join(HERE, 'innovation_adjudications.csv')
PAGE = os.path.join(HERE, 'innovation_benchmark.html')
LATEST_FY = int(os.environ.get('LATEST_FY') or 2025)
ADJ_HEADER = ['ticker', 'fiscal_year', 'field', 'answer', 'value', 'text', 'quote', 'section', 'source_url', 'filing_accession', 'reviewer', 'notes']
CAND_HEADER = ['record_id', 'ticker', 'company', 'fiscal_year', 'scanner_type', 'suggested_answer', 'value', 'item', 'section',
               'sentence', 'quote', 'filing_url', 'filing_accession', 'note']
TEST_TYPES = {'h2_named', 'h2_resourced', 'h2_staged', 'h2_prioritized', 'h2_sustained'}
REFERENCE_FIELDS = {'patent_count', 'new_product_revenue_pct', 'rd_headcount'}


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def load_roster():
    rows = read_csv(ROSTER)
    if not rows:
        sys.exit('roster.csv is missing or empty.')
    return rows


def targets(roster, only=None):
    out = []
    for r in roster:
        t = r['target'].strip()
        if t not in out and (only is None or t in only):
            out.append(t)
    return out


# ---------------------------------------------------------------------------------------------
# approved: the review sheet's approved rows
# ---------------------------------------------------------------------------------------------
def stage_approved():
    url = os.environ.get('APPROVED_ROWS_URL', '').strip()
    if not url:
        print('Approved rows: APPROVED_ROWS_URL is not set. innovation_adjudications.csv stays as it is.')
        return
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'innovation-benchmark'})
        with urllib.request.urlopen(req, timeout=90) as r:
            text = r.read().decode('utf-8-sig')
    except Exception as e:
        sys.exit('Approved rows: the review sheet did not answer (%s). Nothing changed.' % str(e)[:120])
    rows = list(csv.reader(text.splitlines()))
    if not rows or [h.strip() for h in rows[0]] != ADJ_HEADER:
        sys.exit('Approved rows: the reply does not have the expected columns. Check the Apps Script deployment '
                 'and the link key. Nothing changed.')
    good = [r for r in rows[1:] if len(r) == len(ADJ_HEADER) and r[0].strip() and r[1].strip() and r[2].strip()]
    with open(ADJ_CSV, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f, lineterminator='\n').writerows([ADJ_HEADER] + good)
    print('Approved rows: wrote %d rows to innovation_adjudications.csv.' % len(good))


# ---------------------------------------------------------------------------------------------
# text: read annual reports and find innovation signals
# ---------------------------------------------------------------------------------------------
def scan_path(cik, accn):
    return os.path.join(CACHE, 'text', '%010d_%s.json' % (cik, accn))


def raw_path(cik, accn):
    return os.path.join(CACHE, 'text_raw', '%010d_%s.txt.gz' % (cik, accn))


def scan_one(t, cik, f, fy, prior, want_desc, rescan=False):
    accn = f['accession']
    path, rpath = scan_path(cik, accn), raw_path(cik, accn)
    if os.path.exists(path) and not rescan:
        s = json.load(open(path, encoding='utf-8'))
        if s.get('scanner') == scanner.SCANNER_VERSION and s.get('prior') == prior:
            return s, 'cached'
    if f['form'].startswith('40-F'):
        s = dict(scanner=scanner.SCANNER_VERSION, ticker=t, cik=cik, fy=fy, form=f['form'], accn=accn, url=f['filing_url'],
                 prior=prior, candidates=[], skipped='FORM_40F_EXHIBITS_NOT_SCANNED')
    else:
        if os.path.exists(rpath):
            with gzip.open(rpath, 'rt', encoding='utf-8') as g:
                text = g.read()
        else:
            if rescan:
                return None, 'no stored text'
            raw = secfetch._download(f['filing_url'])
            if raw is None:
                raise RuntimeError('document not found')
            text = scanner.html_to_text(raw)
            os.makedirs(os.path.dirname(rpath), exist_ok=True)
            with gzip.open(rpath, 'wt', encoding='utf-8') as g:
                g.write(text)
        cands = scanner.scan_text(text, f['form'], prior=prior, want_description=want_desc)
        s = dict(scanner=scanner.SCANNER_VERSION, ticker=t, cik=cik, fy=fy, form=f['form'], accn=accn, url=f['filing_url'],
                 prior=prior, candidates=cands, retrieved=dt.date.today().isoformat())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as g:
        json.dump(s, g)
    return s, 'scanned'


def stage_text(roster, only=None, rescan=False):
    import benchmark as B
    tick = {v['ticker']: v for v in secfetch.get('https://www.sec.gov/files/company_tickers.json').values()}
    desc = {r['ticker'] for r in read_csv(os.path.join(HERE, 'descriptions.csv')) if r.get('description')}
    jobs = []
    for t in targets(roster, only):
        cik, status, note = B.resolve(t, tick)
        if not cik:
            continue
        _, fil = B.filings(cik)
        if not fil:
            continue
        fy = LATEST_FY if LATEST_FY in fil else max(y for y in fil if y <= LATEST_FY) if any(y <= LATEST_FY for y in fil) else None
        if fy is None:
            continue
        jobs.append((t, cik, fil[fy], fy, False, t not in desc))
        if fy - 1 in fil:
            jobs.append((t, cik, fil[fy - 1], fy - 1, True, False))
    log_name = 'text_run_%s.log' % dt.date.today().isoformat()
    log = open(os.path.join(HERE, log_name), 'a', encoding='utf-8')
    done, errors = [0], [0]

    def work(job):
        t, cik, f, fy, prior, want = job
        try:
            s, how = scan_one(t, cik, f, fy, prior, want, rescan)
            msg = s.get('skipped') if s and s.get('skipped') else '%s candidates=%d' % (how, len(s['candidates'])) if s else how
        except SystemExit:
            raise
        except secfetch.Blocked:
            raise
        except Exception as e:
            msg = 'ERROR %s' % str(e)[:100]
            errors[0] += 1
        done[0] += 1
        line = '  %4d/%d  %-6s FY%d %s  %s' % (done[0], len(jobs), t, fy, f['form'], msg)
        log.write(line + '\n'); log.flush()
        if 'ERROR' in msg or done[0] % 25 == 0:
            print(line, flush=True)

    print('Annual-report text: %d filings for %d targets.' % (len(jobs), len({j[0] for j in jobs})), flush=True)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(work, jobs))
    msg = 'Done. %d filings, %d errors. Log: %s' % (len(jobs), errors[0], log_name)
    print(msg); log.write(msg + '\n'); log.close()


# ---------------------------------------------------------------------------------------------
# build: score, then write the candidates and the reference signals
# ---------------------------------------------------------------------------------------------
def prefetch(roster):
    """Download company facts and submissions for every roster ticker, four at a time, under the same speed limit.
    The scoring script then reads them from the store."""
    import benchmark as B
    tick = {v['ticker']: v for v in secfetch.get('https://www.sec.gov/files/company_tickers.json').values()}
    tk = sorted({t.strip() for r in roster for t in (r['target'], r['peer_1'], r['peer_2'], r['peer_3']) if t and t.strip()})
    ciks = sorted({B.resolve(t, tick)[0] for t in tk} - {None})
    urls = [u % c for c in ciks for u in ('https://data.sec.gov/submissions/CIK%010d.json', 'https://data.sec.gov/api/xbrl/companyfacts/CIK%010d.json')]
    errors = []

    def one(u):
        try:
            secfetch.get(u)
        except (SystemExit, secfetch.Blocked):
            raise
        except Exception as e:
            errors.append('%s %s' % (u, str(e)[:80]))
    print('Financial data: %d companies.' % len(ciks), flush=True)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, urls))
    print('Financial data: done. %(downloaded)d downloaded, %(cached)d from the store.' % secfetch.STATS, flush=True)
    for e in errors[:20]:
        print('  not available: ' + e)


def stage_build(industries='all'):
    import benchmark as B
    prefetch(load_roster())
    if os.path.exists(OUT_CSV):
        os.remove(OUT_CSV)
    os.makedirs(os.path.join(CACHE, 'build'), exist_ok=True)
    B.main(ROSTER, industries, OUT_CSV, os.path.join(HERE, 'reads'), ADJ_CSV)
    meta = os.path.join(os.path.dirname(OUT_CSV), 'run_meta.json')
    if os.path.exists(meta):
        shutil.move(meta, os.path.join(CACHE, 'build', 'run_meta.json'))
    rows = read_csv(OUT_CSV)
    names = {r['ticker']: r['company'] for r in rows}
    is_target = {r['ticker'] for r in rows if r['role'] == 'target'}
    # candidates from the stored scan results; the prior report's candidates serve the latest year's read
    scans = {}
    sdir = os.path.join(CACHE, 'text')
    for n in sorted(os.listdir(sdir)) if os.path.isdir(sdir) else []:
        if n.endswith('.json'):
            s = json.load(open(os.path.join(sdir, n), encoding='utf-8'))
            scans.setdefault(s['ticker'], []).append(s)
    out = []
    for t, ss in sorted(scans.items()):
        if t not in is_target:
            continue
        latest = max((s['fy'] for s in ss if not s.get('prior')), default=None)
        for s in sorted(ss, key=lambda s: (s.get('prior', False), s['fy'])):
            read_fy = latest if s.get('prior') else s['fy']
            if read_fy is None:
                continue
            for c in s.get('candidates', []):
                typ = c['type']
                section = '%s FY%d, %s' % (s['form'], s['fy'], c['item'])
                note = 'From the prior annual report: approve as h2_sustained only if the latest report names the same initiative.' if s.get('prior') else ''
                out.append([scanner.record_id(t, s['accn'], typ, c['sentence']), t, names.get(t, ''), read_fy, typ,
                            'yes' if typ in TEST_TYPES else '', c.get('value', ''), c['item'], section, c['sentence'],
                            scanner.quote25(c['sentence']), s['url'], s['accn'], note])
    with open(CAND_CSV, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(CAND_HEADER)
        w.writerows(out)
    sig = [r for r in read_csv(ADJ_CSV) if r.get('field') in REFERENCE_FIELDS]
    with open(SIG_CSV, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['ticker', 'company', 'fiscal_year', 'field', 'value', 'quote', 'section', 'source_url', 'filing_accession', 'reviewer', 'notes'])
        for r in sig:
            w.writerow([r['ticker'], names.get(r['ticker'], ''), r['fiscal_year'], r['field'], r['value'], scanner.quote25(r['quote']),
                        r['section'], r['source_url'], r['filing_accession'], r['reviewer'], r['notes']])
    print('Wrote innovation_benchmark.csv (%d rows), innovation_candidates.csv (%d statements), innovation_signals.csv (%d rows).'
          % (len(rows), len(out), len(sig)))
    print('SEC requests: %(downloaded)d downloaded, %(cached)d from the store.' % secfetch.STATS)


# ---------------------------------------------------------------------------------------------
# site and publish
# ---------------------------------------------------------------------------------------------
def stage_site():
    import subprocess
    if not os.path.exists(OUT_CSV):
        sys.exit('innovation_benchmark.csv is missing. Run the build stage first.')
    rows = read_csv(OUT_CSV)
    yrs = sorted({int(r['fiscal_year']) for r in rows})
    params = {'YEARS': 'FY%d-FY%d' % (yrs[0], yrs[-1]), 'MIN_PEERS': 8, 'MIN_RND_DISCLOSERS': 5, 'H2_FLOOR': '1% of revenue',
              'H2_RELATIVE_FLOOR': 'half the peer median', 'LEASE_CAPEX': 'counted', 'QUAL_SCOPE': 'targets',
              'SCOPE': '%d industries' % len({r['industry_id'] for r in rows})}
    subprocess.run([sys.executable, os.path.join(HERE, 'build_app.py'), OUT_CSV, PAGE, json.dumps(params)], check=True)


def stage_publish():
    pub = os.path.join(HERE, 'public')
    os.makedirs(pub, exist_ok=True)
    for src in (PAGE, OUT_CSV, CAND_CSV):
        if not os.path.exists(src):
            sys.exit('Run the build and site stages before publish (%s is missing).' % os.path.basename(src))
    shutil.copyfile(PAGE, os.path.join(pub, 'index.html'))
    for src in (OUT_CSV, CAND_CSV, SIG_CSV, os.path.join(HERE, 'verify.log')):
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(pub, os.path.basename(src)))
    sdir = os.path.join(CACHE, 'text')                  # scan results travel with the site, so a later run can restore them
    if os.path.isdir(sdir) and os.listdir(sdir):
        with zipfile.ZipFile(os.path.join(pub, 'scan_cache.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
            for n in sorted(os.listdir(sdir)):
                if n.endswith('.json'):
                    z.write(os.path.join(sdir, n), n)
    rows = read_csv(OUT_CSV)
    lat = [r for r in rows if r['fiscal_year'] == str(LATEST_FY)]
    cnt = lambda rs, c: sum(1 for r in rs if r.get(c, '') != '')
    status = {'built': dt.date.today().isoformat(), 'latest_fiscal_year': LATEST_FY, 'rows': len(rows),
              'tickers': len({r['ticker'] for r in rows}), 'industries': len({r['industry_id'] for r in rows}),
              'latest_year_listings': len(lat), 'x_index': cnt(lat, 'x_index'), 'y_index': cnt(lat, 'y_index'),
              'yield_pctile': cnt(lat, 'yield_pctile'), 'h2_pctile': cnt(lat, 'h2_pctile'),
              'h2_read_targets': len({r['ticker'] for r in lat if r['role'] == 'target' and r['h2_tests_determined'] != ''}),
              'reviewed_rows': len(read_csv(ADJ_CSV)), 'candidates': len(read_csv(CAND_CSV))}
    with open(os.path.join(pub, 'last_run.json'), 'w', encoding='utf-8') as f:
        json.dump(status, f, indent=1)
    print('Wrote public/: index.html, innovation_benchmark.csv, innovation_candidates.csv, innovation_signals.csv, last_run.json')
    print('Status: ' + json.dumps(status))


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    if not args or args[0] not in ('approved', 'text', 'build', 'site', 'publish', 'all'):
        sys.exit(__doc__)
    opt = {}
    for i, a in enumerate(argv):
        if a.startswith('--'):
            opt[a] = argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else True
    step = args[0]
    if step == 'approved':
        return stage_approved()
    if step == 'publish':
        return stage_publish()
    if step == 'site':
        return stage_site()
    roster = load_roster()
    if step in ('text', 'all'):
        only = None
        if isinstance(opt.get('--tickers'), str):
            only = {x.strip() for x in opt['--tickers'].split(',') if x.strip()}
        stage_text(roster, only, '--rescan' in opt)
    if step in ('build', 'all'):
        stage_build(opt['--industries'] if isinstance(opt.get('--industries'), str) else 'all')
    if step == 'all':
        stage_site()
        stage_publish()


if __name__ == '__main__':
    main(sys.argv[1:])
