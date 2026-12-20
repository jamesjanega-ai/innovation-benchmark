"""Innovation Economics benchmark: single scoring script.

Usage: SEC_USER_AGENT=... python benchmark.py <roster.csv> <industry_ids comma|all> <out_csv> <reads_dir>

Reads SEC EDGAR responses through secfetch (cached, rate-limited, contact header from env only).
Every number in the CSV is computed here. The hosted run calls it through innovation_pipeline.py build.
Environment: LATEST_FY (default 2025) sets the latest of the five fiscal years.
"""
import sys, os, csv, json, re, math, random, statistics, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import secfetch, stmtx

RUN_DATE = dt.date.fromisoformat(os.environ['RUN_DATE']) if os.environ.get('RUN_DATE') else dt.date.today()
LATEST_FY = int(os.environ.get('LATEST_FY') or 2025)
YEARS = list(range(LATEST_FY - 4, LATEST_FY + 1))   # latest five complete fiscal years
T = YEARS[-1]
MIN_PEERS, MIN_RND_DISCLOSERS = 8, 5
H2_FLOOR, H2_RELATIVE_FLOOR = 0.01, 0.5
LEASE_CAPEX = True

TAGS = {
 'revenue': ['Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'RevenueFromContractWithCustomerIncludingAssessedTax', 'RevenuesNetOfInterestExpense', 'RegulatedAndUnregulatedOperatingRevenue', 'SalesRevenueNet', 'SalesRevenueGoodsNet'],
 'gross_profit': ['GrossProfit'],
 'cost_of_revenue': ['CostOfRevenue', 'CostOfGoodsAndServicesSold', 'CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization'],
 'operating_income': ['OperatingIncomeLoss'],
 'rnd': ['ResearchAndDevelopmentExpense', 'ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost', 'ResearchAndDevelopmentExpenseSoftwareExcludingAcquiredInProcessCost'],
 'capex': ['PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsToAcquireProductiveAssets', 'PaymentsToAcquireOtherPropertyPlantAndEquipment'],
 'lease_capex': ['PaymentsToAcquireEquipmentOnLease'],
 'dna': ['DepreciationDepletionAndAmortization', 'DepreciationAmortizationAndAccretionNet', 'DepreciationAndAmortization', 'Depreciation'],
 'claims': ['PolicyholderBenefitsAndClaimsIncurredNet', 'IncurredClaimsPropertyCasualtyAndLiability'],
 'net_income': ['NetIncomeLoss', 'ProfitLoss'],
 'total_expenses': ['CostsAndExpenses', 'OperatingExpenses', 'OperatingCostsAndExpenses'],
 'pretax': ['IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest', 'IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments'],
 'acquisitions': ['PaymentsToAcquireBusinessesNetOfCashAcquired', 'PaymentsToAcquireBusinessesGross', 'PaymentsToAcquireBusinessesAndInterestInAffiliates', 'OtherPaymentsToAcquireBusinesses'],
}
LARGEST = {'revenue', 'capex'}
# Step 4: standard tags outside the line-item table, used only when no table tag reports that year
EXTRA = {
 'capex': ['PaymentsToAcquireOilAndGasPropertyAndEquipment', 'PaymentsToExploreAndDevelopOilAndGasProperties'],
 'acquisitions': ['PaymentsToAcquireOilAndGasProperty', 'PaymentsToAcquireRoyaltyInterestsInMiningProperties'],
}
IFRS = {'revenue': ['Revenue', 'RevenueFromContractsWithCustomers'], 'gross_profit': ['GrossProfit'], 'cost_of_revenue': ['CostOfSales'],
        'operating_income': ['ProfitLossFromOperatingActivities'], 'rnd': ['ResearchAndDevelopmentExpense'],
        'capex': ['PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities', 'PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets'],
        'dna': ['DepreciationAndAmortisationExpense', 'AdjustmentsForDepreciationAndAmortisationExpense'],
        'acquisitions': ['CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinessesClassifiedAsInvestingActivities']}

# Company Facts tags this script reads; secfetch keeps only these in its store.
secfetch.KEEP_TAGS.update(tg for d_ in (TAGS, EXTRA, IFRS) for tags_ in d_.values() for tg in tags_)
secfetch.KEEP_TAGS.update(['InterestAndDividendIncomeOperating', 'InterestIncomeOperating', 'InterestIncomeExpenseNet', 'NoninterestIncome'])

# ---- Step 2: resolution. CIKs from SEC company_tickers.json; overrides from one web search each.
OVERRIDES = {
 'AIQUY': (None, 'no_sec_filings', 'Air Liquide ADR. SEC holds only F-6 ADR registrations, no annual report (10-K, 20-F or 40-F). Not scored.'),
 'VAL': (314808, 'delisted', 'Not in SEC ticker file. Acquired by Transocean (RIG), deal closed Dec 2026. Last annual report: 10-K FY2025.'),
 'DO': (949039, 'delisted', 'Not in SEC ticker file. Diamond Offshore acquired by Noble (NE), Sept 2024. Last annual report: 10-K FY2023.'),
 'CHX': (1723089, 'delisted', 'Not in SEC ticker file. ChampionX acquired by SLB, July 2025. Last annual report: 10-K FY2024.'),
 # widened-set only (industry 2): history sits under prior registrants
 'XOM': (34088, 'us_filer', 'Ticker now maps to ExxonMobil Holdings Corp (CIK 2115436), which holds no annual history; used Exxon Mobil Corp (CIK 34088).'),
 'MRO': (101778, 'delisted', 'Not in SEC ticker file. Marathon Oil acquired by ConocoPhillips (COP), Nov 2024. Last annual report: 10-K FY2023.'),
 'HES': (4447, 'delisted', 'Not in SEC ticker file. Hess acquired by Chevron (CVX), July 2025. Last annual report: 10-K FY2024.'),
 'CTRA': (858470, 'delisted', 'Not in SEC ticker file. Coterra merged with Devon (DVN), May 2026. Last annual report: 10-K FY2025.'),
}
FOREIGN = {'SHEL', 'TTE', 'BP'}
_ov = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overrides.json')
if os.path.exists(_ov):   # per-batch overrides: ticker -> [cik|null, status, note]
    for _k, _v in json.load(open(_ov)).items(): OVERRIDES[_k] = tuple(_v)

# ---- Step 4: statement-step specs (printed statement lines, read from SEC rendered R pages).
IS = r'^(consolidated )?(and combined )?(statements? of (income|operations|earnings)|income statements?)'
CF = r'^(consolidated )?(and combined )?statements? of cash flows?$'
STATEMENT = {
 ('SLB', 'cost_of_revenue'): (['2023', '2025'], IS, r'^Cost of services and sales$', 1, 'sum of printed Cost of services and sales (services + product)'),
 ('HAL', 'cost_of_revenue'): (['2023', '2025'], IS, r'^Cost of services and sales$', 1, 'sum of printed Cost of services and sales (services + product)'),
 ('BKR', 'cost_of_revenue'): (['2023', '2025'], IS, r'^Cost$', 1, 'sum of printed Cost of goods sold and Cost of services sold'),
 ('WFRD', 'cost_of_revenue'): (['2023', '2025'], IS, r'^Cost of (Services and Products|Goods and Services Sold)$', 1, 'sum of printed cost of services and cost of products'),
 ('FTI', 'cost_of_revenue'): (['2023', '2025'], IS, r'^Cost of (lease|product|service) revenue$', 1, 'sum of printed cost of service, product and lease revenue'),
 ('WHD', 'cost_of_revenue'): (['2023', '2025'], IS, r'^Cost of revenue', 1, 'sum of printed cost of product, rental and field service revenue'),
 ('NE', 'cost_of_revenue'): (['2023', '2025'], IS, r'^Cost of services$', 1, 'sum of printed Cost of services (contract drilling + reimbursables)'),
 ('DO', 'cost_of_revenue'): (['2023'], IS, r'^Contract drilling, excluding depreciation$', 1, 'sum of printed contract drilling and reimbursable costs, excl. depreciation'),
 ('WMB', 'cost_of_revenue'): (['2023', '2025'], IS, r'^Cost of Goods and Service, Excluding Depreciation', 1, 'sum of printed product costs (purchased product + shrink gas)'),
 ('NE', 'capex'): (['2023', '2025'], CF, r'^Capital expenditures$', -1, 'printed Capital expenditures'),
 ('NE', 'dna'): (['2023', '2025'], CF, r'^Depreciation and amortization$', 1, 'printed Depreciation and amortization'),
 ('NE', 'acquisitions'): (['2023', '2025'], CF, r'^Cash acquired.*business combinations', -1, 'printed Cash acquired (used) in business combinations; net inflow counted as 0'),
 ('WHD', 'capex'): (['2023', '2025'], CF, r'^Capital expenditures and other$', -1, 'printed Capital expenditures and other'),
 ('COP', 'capex'): (['2023', '2025'], CF + r'|^consolidated statement of cash flows$', r'^Capital expenditures and investments$', -1, 'printed Capital expenditures and investments'),
 ('TPL', 'capex'): (['2023', '2025'], r'statements? of cash flows?$', r'^Purchase of fixed assets$', -1, 'printed Purchase of fixed assets'),
 ('APA', 'revenue'): (['2021', '2023', '2025'], r'^statement of consolidated operations$', r'FIRST:^Total revenues$', 1, 'printed Total revenues (first total line)'),
 ('DO', 'dna'): (['2023'], CF, r'^Depreciation$', 1, 'printed Depreciation'),
}

def load_universe(roster_csv, ids):
    """roster.csv: group_id, sector, gics_industry, gics_industry_group, performance_tier, target, peer_1, peer_2, peer_3
    (one row per target, from gics_pure_play_peers.xlsx). Rows are turned into the peer file's own column order."""
    with open(roster_csv, newline='', encoding='utf-8-sig') as f:
        rows = [(int(r['group_id']), r['sector'], r['gics_industry'], r['gics_industry_group'], r['performance_tier'],
                 r['target'].strip(), r['peer_1'], r['peer_2'], r['peer_3']) for r in csv.DictReader(f) if r.get('group_id')]
    uni, allrows = {}, rows
    for r in rows:
        if r[0] not in ids: continue
        t = r[5].strip(); peers = [p.strip() for p in r[6:9] if p and p.strip()]
        uni[(t, r[0])] = dict(ticker=t, industry_id=r[0], sector=r[1], industry=r[2], industry_group=r[3],
                              role='target', performance_tier=r[4], target_peers=','.join(peers))
    for r in rows:
        if r[0] not in ids: continue
        for p in r[6:9]:
            p = (p or '').strip()
            if p and (p, r[0]) not in uni:
                uni[(p, r[0])] = dict(ticker=p, industry_id=r[0], sector=r[1], industry=r[2], industry_group=r[3],
                                      role='peer', performance_tier='', target_peers='')
    return uni, allrows

def tickers_in(rows, pred):
    out = set()
    for r in rows:
        if pred(r):
            out.add(r[5].strip()); out.update(p.strip() for p in r[6:9] if p and p.strip())
    return out

def resolve(t, tick):
    if t in OVERRIDES:
        c, st, note = OVERRIDES[t]; return c, st, note
    m = tick.get(t.replace('.', '-'))
    if not m: return None, 'no_sec_filings', 'No match in SEC ticker file.'
    return m['cik_str'], ('foreign_filer' if t in FOREIGN else 'us_filer'), ''

def annual(facts, tax, tag):
    d = facts['facts'].get(tax, {}).get(tag)
    if not d: return {}
    unit = 'USD' if 'USD' in d['units'] else next(iter(d['units']))
    out = {}
    for x in d['units'][unit]:
        if x.get('form') not in ('10-K', '10-K/A', '20-F', '20-F/A', '40-F') or 'start' not in x: continue
        s, e = dt.date.fromisoformat(x['start']), dt.date.fromisoformat(x['end'])
        if not 350 <= (e - s).days <= 380: continue
        y = e.year if e.month >= 6 else e.year - 1
        if y not in YEARS: continue
        if y not in out or x['filed'] > out[y]['filed']:
            out[y] = dict(val=x['val'], end=x['end'], filed=x['filed'], accn=x['accn'], unit=unit, tag=tag)
    return out

BANKS = set()
MREIT = set()
CUR_MREIT = [False]
REITS = set()
CUR_REIT = [False]
def bank_revenue(t, cik, lines, extras):
    """Banks and consumer finance: revenue = net interest income + noninterest income (total net revenue); banks tag Revenues or a fee-only line inconsistently.
    Mortgage REITs: keep a reported revenue; otherwise use gross interest income (net interest income is often negative, so it makes no usable denominator)."""
    f = secfetch.get(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json')
    if not f or 'us-gaap' not in f.get('facts', {}): return
    if t in MREIT:
        gi = annual(f, 'us-gaap', 'InterestAndDividendIncomeOperating') or annual(f, 'us-gaap', 'InterestIncomeOperating')
        for y in YEARS:
            if y not in lines['revenue'] and y in gi:
                v = gi[y]['val'] / 1e6
                lines['revenue'][y] = (v, 'reported', 'InterestAndDividendIncomeOperating')
                extras['ends'][('revenue', y)] = gi[y]['end']; extras.setdefault('accn', {})[('revenue', y)] = gi[y]['accn']
                extras['rev_tags'][y] = [v]
        return
    ni, nn = annual(f, 'us-gaap', 'InterestIncomeExpenseNet'), annual(f, 'us-gaap', 'NoninterestIncome')
    for y in YEARS:
        if y in ni and y in nn:
            v = (ni[y]['val'] + nn[y]['val']) / 1e6
            lines['revenue'][y] = (v, 'reported', 'InterestIncomeExpenseNet+NoninterestIncome')
            extras['ends'][('revenue', y)] = ni[y]['end']; extras.setdefault('accn', {})[('revenue', y)] = ni[y]['accn']
            extras['rev_tags'][y] = [v]

def extract(t, cik, statement=True):
    """Ladder: reported tag -> printed statement. Returns {line: {year: (value_usd_m, step, tag)}}, extras."""
    f = secfetch.get(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json')
    lines = {k: {} for k in TAGS}
    extras = {'rev_tags': {}, 'unit': 'USD', 'ends': {}, 'dropped': {}}
    if not f: return lines, extras
    ifrs = 'ifrs-full' in f['facts'] and ('us-gaap' not in f['facts'] or not any(tg in f['facts']['us-gaap'] for tg in TAGS['revenue']))
    for k, tags in TAGS.items():
        if ifrs:
            tags = IFRS.get(k, [])
        tax = 'ifrs-full' if ifrs else 'us-gaap'
        per = [(tg, annual(f, tax, tg)) for tg in tags]
        per = [(tg, a) for tg, a in per if a]
        if not per and not ifrs and 'ifrs-full' in f['facts']:   # IFRS filer that also carries a few us-gaap facts
            tax = 'ifrs-full'
            per = [(tg, annual(f, tax, tg)) for tg in IFRS.get(k, [])]
            per = [(tg, a) for tg, a in per if a]
        for y in YEARS:
            cands = [(a[y]['val'], tg, a[y]) for tg, a in per if y in a]
            if not cands and not ifrs and tax == 'us-gaap':
                for tg in EXTRA.get(k, []):
                    a = annual(f, tax, tg)
                    if y in a: cands = [(a[y]['val'], tg, a[y])]; break
            if not cands: continue
            if k in LARGEST: v, tg, meta = max(cands, key=lambda c: c[0])
            else: v, tg, meta = cands[0]
            lines[k][y] = (v / 1e6, 'reported', tg); extras['ends'][(k, y)] = meta['end']; extras.setdefault('accn', {})[(k, y)] = meta['accn']
            if k == 'revenue': extras.setdefault('rev_c', {})[y] = [(c[0] / 1e6, c[1], c[2]['end']) for c in cands]
            if k == 'revenue': extras['rev_tags'][y] = [c[0] / 1e6 for c in cands]
            extras['unit'] = meta['unit']
    # consistency 1: when gross profit and cost of revenue tie to one revenue tag, use that tag (not the largest)
    for y, cs in extras.get('rev_c', {}).items():
        gp, cr = lines['gross_profit'].get(y), lines['cost_of_revenue'].get(y)
        if len(cs) >= 2 and gp and cr and abs(gp[0] + cr[0]) > 0:
            tie = [c for c in cs if abs(c[0] - (gp[0] + cr[0])) <= 0.005 * abs(gp[0] + cr[0])]
            if tie and lines['revenue'][y][0] != tie[0][0]:
                lines['revenue'][y] = (tie[0][0], 'reported', tie[0][1]); extras['ends'][('revenue', y)] = tie[0][2]
    # consistency 1b: reported gross profit and cost of revenue must tie to revenue; when they do not and one of them
    # comes from a different filing than revenue (a recast year), drop that one (it is on another basis)
    for y in YEARS:
        gp, cr, rv = lines['gross_profit'].get(y), lines['cost_of_revenue'].get(y), lines['revenue'].get(y)
        if gp and cr and rv and abs(gp[0]) > 0 and abs(gp[0] - (rv[0] - cr[0])) > 0.01 * abs(gp[0]):
            ac = extras.get('accn', {})
            ar = ac.get(('revenue', y))
            if ac.get(('gross_profit', y)) != ar and gp[1] == 'reported' and ac.get(('cost_of_revenue', y)) == ar:
                del lines['gross_profit'][y]; extras['dropped'].setdefault(y, []).append('gross_profit')
            elif ac.get(('cost_of_revenue', y)) != ar and ac.get(('gross_profit', y)) == ar:
                del lines['cost_of_revenue'][y]; extras['dropped'].setdefault(y, []).append('cost_of_revenue')
    # consistency 2: a line whose period end differs from revenue's by > 20 days comes from another filing basis (recast, fiscal-year change); drop it
    for y in YEARS:
        if y not in lines['revenue']: continue
        re_ = dt.date.fromisoformat(extras['ends'][('revenue', y)])
        for k in list(lines):
            if k != 'revenue' and y in lines[k] and (k, y) in extras['ends'] and abs((dt.date.fromisoformat(extras['ends'][(k, y)]) - re_).days) > 20:
                del lines[k][y]; extras['dropped'].setdefault(y, []).append(k)
    if LEASE_CAPEX:
        for y, (v, s, tg) in list(lines['lease_capex'].items()):
            if y in lines['capex']:
                c = lines['capex'][y]; lines['capex'][y] = (c[0] + v, c[1], c[2] + '+PaymentsToAcquireEquipmentOnLease')
    if statement:
        for (tk, k), (fys, pat, row_re, sign, label) in STATEMENT.items():
            if tk != t: continue
            vals, srcs = stmtx.series(t, fys, pat, row_re, sign)
            for y, v in vals.items():
                if y in YEARS and y not in lines[k]:
                    v = v / 1e6
                    if k == 'acquisitions': v = max(v, 0.0)
                    lines[k][y] = (v, 'statement', label)
    return lines, extras

INSCOPE = set()
COST_LABEL = r'^(total )?([a-z&,\- ]{0,40} )?costs? of (sales|goods sold|revenues?|products?( sold)?|services?|goods and services( sold)?|operations|merchandise sold|contract revenues?)\b'
IS_PAT = r'(statements?\s+of\s+(consolidated\s+)?(income|operations|earnings)|income\s+statements?|statements?\s+of\s+(income|operations|earnings))'
def generic_cost(t, fil, need_years, rev):
    """Statement step for cost of revenue when the filing tags it only by member: sum the printed cost-of-sales lines.
    A 'Total cost ...' line wins when present. Returns {year: (value_usd_m, 'statement', label)}."""
    out, covered = {}, set()
    for b in sorted(fil, reverse=True):
        if not (set(need_years) - covered): break
        if not {b, b - 1, b - 2} & set(need_years) or b in covered and b - 1 in covered: continue
        rows, url = stmtx.table(t, fil[b]['accession'], IS_PAT)
        covered |= {b, b - 1, b - 2}
        if not rows: continue
        tot = [v for lab, v in rows if re.match(r'^total costs? of', lab, re.I) and v]
        allp, uniq, seen = [], [], set()
        for lab, v in rows:
            if v and re.match(COST_LABEL, lab, re.I) and not re.match(r'^total', lab, re.I):
                allp.append(v)
                if lab.lower() not in seen: seen.add(lab.lower()); uniq.append(v)
        pre = [v for lab, v in rows if v and re.search(r'(income|earnings|profit).*before.*tax', lab, re.I)][:1]
        for y in set(need_years):
            if y in out or y not in rev: continue
            # same basis as the reported revenue: some printed row must equal it (else the filing is pre-recast)
            if not any(abs(v.get(y, 0) / 1e6 - rev[y][0]) <= 0.005 * abs(rev[y][0]) for lab, v in rows if y in v and not re.match(r'^(total )?costs?', lab, re.I)): continue
            # candidates: the printed total; all matching lines (products + services blocks); first line per label (segment blocks repeat rows)
            cands = [(abs(tot[0].get(y, 0)) / 1e6, 'printed total cost of sales')] if tot and y in tot[0] else []
            if not cands:
                cands = [(abs(sum(v.get(y, 0) for v in allp)) / 1e6, 'sum of printed cost-of-sales lines'), (abs(sum(v.get(y, 0) for v in uniq)) / 1e6, 'sum of printed cost-of-sales lines (first block)')]
            bound = rev[y][0] - pre[0][y] / 1e6 if pre and y in pre[0] else None
            for tv, lab2 in cands:
                if tv < 0.10 * abs(rev[y][0]): continue   # a few cost lines, not the cost of revenue (e.g. E&P lease costs)
                if bound is not None and tv > bound * 1.001: continue   # cannot exceed revenue minus pre-tax income
                out[y] = (tv, 'statement', lab2); break
    return out

def filings(cik):
    s = secfetch.get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json')
    r = s['filings']['recent']
    out = {}
    for i in range(len(r['form'])):
        if r['form'][i] in ('10-K', '20-F', '40-F'):
            y = int(r['reportDate'][i][:4]) if int(r['reportDate'][i][5:7]) >= 6 else int(r['reportDate'][i][:4]) - 1
            if y not in out:
                out[y] = dict(form=r['form'][i], accession=r['accessionNumber'][i], period_end=r['reportDate'][i],
                              filing_url=f"https://www.sec.gov/Archives/edgar/data/{cik}/{r['accessionNumber'][i].replace('-', '')}/{r['primaryDocument'][i]}")
    return s, out

# Industries whose filers print no cost of revenue or gross profit (costs shown by nature): operating income is the value metric.
OPINC_INDUSTRIES = {'Air Freight & Logistics', 'Passenger Airlines', 'Marine Transportation', 'Ground Transportation', 'Transportation Infrastructure'}
FIN_INDUSTRIES = {'Banks', 'Consumer Finance', 'Capital Markets', 'Financial Services', 'Mortgage Real Estate Investment Trusts (REITs)'}
def method_class(sector, industry):
    if industry == 'Insurance': return 'insurance'
    if sector == 'Utilities' or industry in OPINC_INDUSTRIES: return 'operating_income'
    if industry in FIN_INDUSTRIES or industry.startswith('Mortgage'): return 'pretax'
    if sector == 'Real Estate': return 'operating_income'
    return 'gross'
def value_metric(L, y, cls='gross'):
    rev = L['revenue'].get(y)
    if not rev: return None, '', ''
    if cls == 'insurance':
        c = L['claims'].get(y)
        return (rev[0] - c[0], 'revenue_minus_claims', c[1]) if c else (None, '', '')
    if cls in ('operating_income', 'pretax'):
        k = 'operating_income' if cls == 'operating_income' else 'pretax'
        o = L[k].get(y)
        if not o and k == 'pretax' and CUR_MREIT[0]:
            o = L['net_income'].get(y)   # REITs pay no income tax: net income stands in for pretax income
            if o: return o[0], 'net_income_proxy', o[1]
        if not o and k == 'operating_income' and CUR_REIT[0]:
            te = L['total_expenses'].get(y)   # equity REITs rarely tag operating income: revenue minus total costs and expenses
            if te: return rev[0] - te[0], 'revenue_minus_total_expenses', te[1]
        return (o[0], k, o[1]) if o else (None, '', '')
    gp = L['gross_profit'].get(y); cr = L['cost_of_revenue'].get(y)
    if gp: return gp[0], 'gross_profit_reported', gp[1]
    if cr: return rev[0] - cr[0], 'revenue_minus_cost_of_revenue', cr[1]
    return None, '', ''

def med(xs): return statistics.median(xs) if xs else None
def pctile(v, xs):
    below = sum(1 for x in xs if x < v); ties = sum(1 for x in xs if x == v)
    return (below + 0.5 * ties) / len(xs) * 100

def conf(parts, cap=None):
    s = sum(parts)
    if cap is not None: s = min(s, cap)
    lvl = 'High' if s >= 8 else 'Medium' if s >= 5 else 'Low'
    return f'{lvl} ({s}/10)'

def recency(period_end):
    if not period_end: return 0
    m = (RUN_DATE - dt.date.fromisoformat(period_end)).days / 30.44
    return 2 if m <= 15 else 1 if m <= 27 else 0

def completeness(n, of=5): return 2 if n >= of else 1 if n >= 3 else 0

def r1(x, d=1): return '' if x is None else round(x, d)

def main(xlsx, ids, out_csv, reads_dir, adjudications=None):
    if ids == 'all':
        with open(xlsx, newline='', encoding='utf-8-sig') as f:
            ids = ','.join(sorted({r['group_id'] for r in csv.DictReader(f)}, key=int))
    ids = [int(i) for i in ids.split(',')]
    uni, allrows = load_universe(xlsx, ids)
    ADJ.clear(); ADJ.update(load_adjudications(adjudications))
    tick = {v['ticker']: v for v in secfetch.get('https://www.sec.gov/files/company_tickers.json').values()}
    # industry group / sector rows for widening
    groups = {r[0]: (r[3], r[1]) for r in allrows}
    cls_by = {r[0]: method_class(r[1], r[2]) for r in allrows}
    CUR = [cls_by[ids[0]]]
    global INSCOPE
    INSCOPE = {t for (t, i) in uni if cls_by[i] == 'gross'}
    ind_name = {r[0]: r[2] for r in allrows}
    BANKS.update(t for (t, i) in uni if ind_name[i] in ('Banks', 'Consumer Finance') or ind_name[i].startswith('Mortgage'))
    MREIT.update(t for (t, i) in uni if ind_name[i].startswith('Mortgage'))
    REITS.update(t for (t, i) in uni if ind_name[i].endswith('REITs') and not ind_name[i].startswith('Mortgage'))
    data = {}  # ticker -> dict
    def get(t, statement=True):
        if t in data: return data[t]
        cik, status, note = resolve(t, tick)
        if cik:
            import ciks; ciks.CIK[t] = cik
        d = dict(cik=cik, filer_status=status, resolve_note=note, lines={k: {} for k in TAGS}, extras={}, fil={}, sub=None)
        if cik:
            d['sub'], d['fil'] = filings(cik)
            d['lines'], d['extras'] = extract(t, cik, statement)
            if t in BANKS: bank_revenue(t, cik, d['lines'], d['extras'])
            if statement and t in INSCOPE and d['fil']:
                L = d['lines']
                need = [y for y in YEARS if y in L['revenue'] and y not in L['cost_of_revenue'] and y not in L['gross_profit']]
                if need:
                    for y, v in generic_cost(t, d['fil'], need, L['revenue']).items(): L['cost_of_revenue'][y] = v
            if status == 'us_filer' and d['fil'] and d['fil'][max(d['fil'])]['form'] in ('20-F', '40-F'):
                d['filer_status'] = 'foreign_filer'
        data[t] = d
        return d
    for (t, i) in uni: get(t)

    def measures(t, cls=None):
        cls = cls or CUR[0]
        d = data[t]; L = d['lines']; m = {}
        CUR_MREIT[0] = t in MREIT
        CUR_REIT[0] = t in REITS
        for y in YEARS:
            rev = L['revenue'].get(y); v, meth, vstep = value_metric(L, y, cls)
            rnd = L['rnd'].get(y)
            m[y] = dict(rev=rev[0] if rev else None, v=v, method=meth,
                        margin=(v / rev[0]) if (v is not None and rev and rev[0]) else None,
                        rnd=rnd[0] if rnd else None,
                        rnd_pct=(rnd[0] / rev[0]) if (rnd and rev and rev[0]) else None)
        return m
    class MView:
        cache = {}
        def __getitem__(self, t):
            k = (t, CUR[0])
            if k not in self.cache: self.cache[k] = measures(t, CUR[0])
            return self.cache[k]
    M = MView()

    # widened sets: industry group, then sector (reported tags only for out-of-scope companies)
    def set_members(level, i):
        g, s = groups[i]
        if level == 'industry': pred = lambda r: r[0] == i
        elif level == 'industry_group': pred = lambda r: r[3] == g
        else: pred = lambda r: r[1] == s
        mem = tickers_in(allrows, pred)
        for t in mem:
            if t not in data:
                get(t)
        return mem

    def peer_stat(i, members_fn, key, need=MIN_PEERS):
        """Return (median, basis, n, values) of a measure, widening when thin."""
        for level in ('industry', 'industry_group', 'sector'):
            mem = set_members(level, i)
            vals = [x for x in (members_fn(t) for t in mem) if x is not None]
            if len(vals) >= need or level == 'sector':
                return med(vals), level, len(vals), vals

    # ---- H1 per year
    rows = []
    def latest_year(t):
        ys = [y for y in YEARS if M[t][y]['rev'] is not None]
        return max(ys) if ys else None
    # yields at T
    def yield_raw(t):
        m = M[t]
        if T not in m or m[T]['v'] is None or m[T - 4]['v'] is None: return None
        rs = [m[y]['rnd'] for y in range(T - 4, T)]
        if any(r is None for r in rs) or sum(rs) <= 0: return None
        return (m[T]['v'] - m[T - 4]['v']) / sum(rs)
    def h2(t):
        L = data[t]['lines']; m = M[t]
        yrs = list(range(T - 4, T)); gaps = []
        if m[T]['rev'] is None or m[T - 4]['rev'] is None:
            return dict(status='missing revenue for %d or %d' % (T - 4, T))
        if all(y not in L['capex'] and y not in L['acquisitions'] for y in yrs):
            return dict(status='no capex or acquisition data')
        growth_capex = acq = 0.0
        for y in yrs:
            c = L['capex'].get(y); dn = L['dna'].get(y); a = L['acquisitions'].get(y)
            if c is None: gaps.append(f'capex {y}')
            if dn is None: gaps.append(f'dna {y}')
            if a is None: gaps.append(f'acquisitions {y}')
            if c is not None:
                growth_capex += max(c[0] - (dn[0] if dn else 0.0), 0.0)
            acq += a[0] if a else 0.0
        if any(m[y]['rev'] is None for y in yrs):
            return dict(status='missing revenue in window')
        inv = growth_capex + acq
        revsum = sum(m[y]['rev'] for y in yrs)
        gain = m[T]['rev'] - m[T - 4]['rev']
        return dict(status='computed', invest=inv, growth_capex=growth_capex, acq=acq,
                    intensity=inv / revsum, gain=gain, yield_=(gain / inv) if inv > 0 else None,
                    gaps='; '.join(gaps) + ('' if not gaps else ' (counted as 0)'))
    H2 = {}
    reads_by = {i: apply_adjudications(merge_reads(reads_dir, i), uni, i) for i in ids}

    for (t, i), u in sorted(uni.items(), key=lambda kv: (kv[0][1], kv[1]['role'] != 'target', kv[0][0])):
        CUR[0] = cls_by[i]
        d = data[t]; L = d['lines']; m = M[t]
        ly = latest_year(t)
        base = dict(run_date=RUN_DATE.isoformat(), ticker=t, company=(d['sub'] or {}).get('name', ''), cik=d['cik'] or '',
                    industry_id=i, sector=u['sector'], industry_group=u['industry_group'], industry=u['industry'],
                    role=u['role'], performance_tier=u['performance_tier'] if u['role'] == 'target' else '',
                    target_peers=u['target_peers'], filer_status=d['filer_status'], resolve_note=d['resolve_note'],
                    sic=(d['sub'] or {}).get('sic', ''))
        years_out = [y for y in YEARS if m[y]['rev'] is not None] or [T]
        # pure-play set
        pp = [t] + u['target_peers'].split(',') if u['role'] == 'target' else []
        for t2 in pp:
            if t2 not in data: get(t2)
        for y in years_out:
            mm = m[y]; f = d['fil'].get(y, {})
            gaps = []
            row = dict(base)
            row.update(fiscal_year=y, period_end=f.get('period_end', ''), form=f.get('form', ''),
                       accession=f.get('accession', ''), filing_url=f.get('filing_url', ''),
                       currency=d['extras'].get('unit', 'USD') if d['cik'] else '')
            steps = []
            for k in ('revenue', 'gross_profit', 'cost_of_revenue', 'rnd', 'capex', 'dna', 'acquisitions'):
                if y in L[k]: steps.append(f'{k}:{L[k][y][1]}')
            row.update(revenue=r1(mm['rev']), cost_of_revenue=r1(L['cost_of_revenue'][y][0]) if y in L['cost_of_revenue'] else '',
                       value_metric=r1(mm['v']), value_method=mm['method'], rnd=r1(mm['rnd']),
                       capex=r1(L['capex'][y][0]) if y in L['capex'] else '', dna=r1(L['dna'][y][0]) if y in L['dna'] else '',
                       acquisitions=r1(L['acquisitions'][y][0]) if y in L['acquisitions'] else '',
                       source_steps='; '.join(steps))
            if d['extras'].get('dropped', {}).get(y): gaps.append('dropped lines from a different period basis than revenue: ' + ','.join(d['extras']['dropped'][y]))
            if mm['rev'] is None:
                gaps.append('no annual revenue in SEC data for this year' if d['cik'] else 'no SEC filings')
            # X
            if mm['margin'] is not None:
                pm, basis, n, _ = peer_stat(i, lambda t2: M[t2][y]['margin'], 'margin')
                row.update(margin_pct=r1(mm['margin'] * 100, 3), peer_margin_pct=r1(pm * 100, 3),
                           x_index=r1(mm['margin'] / pm * 100), peer_basis=basis, peer_n=n)
                if d['extras'].get('unit', 'USD') == 'USD': row['z_usd_m'] = r1(mm['v'])
                else: gaps.append(f"values reported in {d['extras'].get('unit')}; z_usd_m left empty (no FX conversion applied)")
            elif mm['rev'] is not None:
                gaps.append('no gross profit or cost of revenue line')
            # Y
            if mm['rnd_pct'] is not None:
                pr, rb, rn, _ = peer_stat(i, lambda t2: M[t2][y]['rnd_pct'], 'rnd')
                row.update(rnd_pct=r1(mm['rnd_pct'] * 100, 4), rnd_peer_n=rn)
                if rn - 1 < MIN_RND_DISCLOSERS:
                    row['y_method'] = f'fewer than {MIN_RND_DISCLOSERS} peers report R&D at {rb} level'
                else:
                    row.update(peer_rnd_pct=r1(pr * 100, 4), y_index=r1(mm['rnd_pct'] / pr * 100),
                               y_method=f'R&D / revenue vs {rb} median of disclosers')
            elif mm['rev'] is not None:
                row['y_method'] = 'company reports no R&D line'
                gaps.append('no R&D reported')
            # pure play
            if pp:
                pms = [M[t2][y]['margin'] for t2 in pp if M[t2][y]['margin'] is not None]
                prs = [M[t2][y]['rnd_pct'] for t2 in pp if M[t2][y]['rnd_pct'] is not None]
                if mm['margin'] is not None and len(pms) >= 2: row['pp_x_index'] = r1(mm['margin'] / med(pms) * 100)
                if mm['rnd_pct'] is not None and len(prs) >= 2: row['pp_y_index'] = r1(mm['rnd_pct'] / med(prs) * 100)
            # confidence, H1
            rec = recency(d['fil'].get(ly, {}).get('period_end') if ly else None)
            nx = sum(1 for yy in YEARS if m[yy]['margin'] is not None)
            if mm['margin'] is not None:
                dirx = 2 if mm['method'] == 'gross_profit_reported' else 1
                gp, cr = L['gross_profit'].get(y), L['cost_of_revenue'].get(y)
                rt = d['extras']['rev_tags'].get(y, [])
                if gp and cr and abs(gp[0] - (mm['rev'] - cr[0])) <= 0.01 * abs(gp[0]): cor = 2
                elif len(rt) >= 2 and max(rt) - min(rt) <= 0.005 * max(rt): cor = 1
                else: cor = 0
                row['x_conf'] = conf([2, dirx, completeness(nx), cor, rec])
                row['z_conf'] = row['x_conf']
            if row.get('y_index') not in (None, ''):
                ny = sum(1 for yy in YEARS if m[yy]['rnd_pct'] is not None)
                row['y_conf'] = conf([2, 2, completeness(ny), 0, rec])
            # latest-year-only columns
            if y == T:
                yr = yield_raw(t)
                if yr is not None:
                    py, yb, yn, yv = peer_stat(i, yield_raw, 'yield')
                    row.update(yield_raw=r1(yr, 3), peer_yield_raw=r1(py, 3), yield_spread=r1(yr - py, 3),
                               yield_pctile=r1(pctile(yr, yv)))
                    row['yield_conf'] = conf([2, 2 if mm['method'] == 'gross_profit_reported' else 1, 2, 0, rec], cap=4)
                    if yb != 'industry': gaps.append(f'innovation yield scored at {yb} level (n={yn})')
                    if yn < MIN_PEERS: gaps.append(f'thin yield peer set (n={yn} < {MIN_PEERS})')
                elif mm['rnd'] is not None:
                    gaps.append('innovation yield not computed: R&D or value metric missing in a window year')
                h = h2(t); H2[(t, i)] = h
                row['h2_status'] = h['status']
                if h['status'] == 'computed':
                    pi, ib, inn, _ = peer_stat(i, lambda t2: (h2(t2).get('intensity')), 'h2_int')
                    row.update(h2_invest=r1(h['invest']), h2_growth_capex=r1(h['growth_capex']), h2_acq=r1(h['acq']),
                               h2_intensity_pct=r1(h['intensity'] * 100, 2), peer_h2_intensity_pct=r1(pi * 100, 2),
                               h2_gain=r1(h['gain']), h2_gaps=h['gaps'])
                    if h['intensity'] < H2_FLOOR:
                        row['h2_status'] = f'below H2_FLOOR ({H2_FLOOR * 100:.0f}% of revenue)'
                    elif h['intensity'] < H2_RELATIVE_FLOOR * pi:
                        row['h2_status'] = 'below H2_RELATIVE_FLOOR (half the peer median intensity)'
                    elif h['yield_'] is None:
                        row['h2_status'] = 'yield not computable (revenue change or denominator missing)'
                    else:
                        def ok_yield(t2):
                            hh = h2(t2)
                            if hh['status'] != 'computed' or hh['yield_'] is None: return None
                            if hh['intensity'] < H2_FLOOR or hh['intensity'] < H2_RELATIVE_FLOOR * pi: return None
                            return hh['yield_']
                        pyy, hb, hn, hv = peer_stat(i, ok_yield, 'h2')
                        row.update(h2_yield=r1(h['yield_'], 3), peer_h2_yield=r1(pyy, 3), h2_spread=r1(h['yield_'] - pyy, 3),
                                   h2_pctile=r1(pctile(h['yield_'], hv)), h2_peer_n=hn)
                        if hb != 'industry': gaps.append(f'H2 yield scored at {hb} level (n={hn})')
                        nmiss = len([g for g in h['gaps'].split('; ') if g]) if h['gaps'] else 0
                        steps_h2 = [L[k][yy][1] for k in ('capex', 'dna', 'acquisitions') for yy in range(T - 4, T) if yy in L[k]]
                        row['h2_conf'] = conf([2, 2 if all(s == 'reported' for s in steps_h2) else 1,
                                               2 if nmiss == 0 else 1 if nmiss <= 4 else 0, 0, rec])
                # read
                rd = reads_by[i].get(t)
                if rd and u['role'] == 'target':
                    row.update(rd['cols'])
                    hp = row.get('h2_pctile')
                    tp = rd['passed']
                    if hp in ('', None): cc = 'untested'
                    elif (tp >= 4 and hp >= 50) or (tp <= 2 and hp < 50): cc = 'agrees'
                    elif tp == 3: cc = 'untested'
                    else: cc = 'disagrees'
                    row['h2_cross_check'] = cc
                    row['h2_read_conf'] = conf([2, 2 if rd['agree'] == 5 else 1, completeness(rd['determined']),
                                                2 if cc == 'agrees' else 0, rec])
            elif y == ly and ly != T:
                gaps.append(f'latest annual report is FY{ly}; yields computed for FY{T} only')
            row['h3_patent_index'] = ''
            row['gaps'] = '; '.join(gaps)
            rows.append(row)
    for r in rows: r['value_class'] = cls_by[r['industry_id']]
    append_csv(rows, out_csv, set(ids), reads_dir)
    json.dump({'data_tickers': sorted(data), 'widened': sorted(set(data) - {t for t, _ in uni})},
              open(os.path.join(os.path.dirname(out_csv), 'run_meta.json'), 'w'), indent=1)
    return rows

COLUMNS = ('run_date ticker company cik industry_id sector industry_group industry role performance_tier target_peers filer_status resolve_note sic description description_source '
           'fiscal_year period_end form accession filing_url currency '
           'revenue cost_of_revenue value_metric value_method rnd capex dna acquisitions source_steps '
           'margin_pct peer_margin_pct x_index rnd_pct peer_rnd_pct y_index y_method z_usd_m peer_basis peer_n rnd_peer_n pp_x_index pp_y_index '
           'yield_raw peer_yield_raw yield_spread yield_pctile '
           'h2_invest h2_growth_capex h2_acq h2_intensity_pct peer_h2_intensity_pct h2_gain h2_yield peer_h2_yield h2_spread h2_pctile h2_peer_n h2_status h2_gaps '
           'h2_initiative h2_named h2_resourced h2_staged h2_sustained h2_prioritized h2_tests_passed h2_tests_determined h2_read_agreement h2_distance h2_portfolio h2_focus h2_evidence h2_cross_check '
           'h3_patent_index x_conf y_conf z_conf yield_conf h2_conf h2_read_conf gaps').split()

def append_csv(rows, path, ids, reads_dir):
    """Earlier industries stay byte-identical; this batch's rows are added at the bottom.
    Descriptions: descriptions.csv beside this script, then desc_chunk*.json in reads_dir, then approved
    'description' rows from the review sheet (latest wins)."""
    old = []
    if os.path.exists(path):
        with open(path, newline='', encoding='utf-8') as f:
            old = [r for r in csv.DictReader(f) if int(r['industry_id']) not in ids]
    for r in rows: r.pop('value_class', None)
    import glob
    desc = {}
    dpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'descriptions.csv')
    if os.path.exists(dpath):
        with open(dpath, newline='', encoding='utf-8-sig') as f:
            for r in csv.DictReader(f): desc[r['ticker']] = {'text': r['description'], 'source': r['description_source']}
    for p in sorted(glob.glob(os.path.join(reads_dir, 'desc_chunk*.json'))): desc.update(json.load(open(p)))
    for (t, fy), recs in ADJ.items():
        for a in recs:
            if a['field'] == 'description' and a['text']:
                desc[t] = {'text': a['text'], 'source': 'review sheet (%s)' % (a['reviewer'] or 'reviewer')}
    for r in old + rows:
        x = desc.get(r['ticker'])
        if x: r['description'], r['description_source'] = x['text'], x['source']
    write_csv(old + rows, path)

def write_csv(rows, path):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction='raise', quoting=csv.QUOTE_MINIMAL, lineterminator='\n')
        w.writeheader()
        for r in rows: w.writerow({c: r.get(c, '') for c in COLUMNS})

TESTS = ['named', 'resourced', 'staged', 'sustained', 'prioritized']
_PACKED = {}
def merge_reads(d, ind):
    """Merge two independent readers. Disagreement -> 'split', both quotes kept."""
    import glob
    A, B = {}, {}
    packed = os.path.join(d, 'agent_reads.json')     # all industries in one file: {industry: {"A": {...}, "B": {...}}}
    if os.path.exists(packed):
        if packed not in _PACKED: _PACKED[packed] = json.load(open(packed, encoding='utf-8'))
        A.update(_PACKED[packed].get(str(ind), {}).get('A', {})); B.update(_PACKED[packed].get(str(ind), {}).get('B', {}))
    for tag, D in (('A', A), ('B', B)):
        for p in (os.path.join(d, f'reader_{tag}_ind{ind}.json'), os.path.join(d, f'reader_{tag}.json') if ind == 1 else ''):
            if p and os.path.exists(p): D.update(json.load(open(p)))
    out = {}
    for t in set(A) & set(B):
        a, b = A[t], B[t]
        cols, ev, agree, passed, det = {}, [], 0, 0, 0
        for k in TESTS:
            x, y = a['tests'][k], b['tests'][k]
            if x['answer'] == y['answer']:
                ans = x['answer']; agree += 1
                if ans == 'yes':
                    passed += 1
                    ev.append(f"{k}: \"{x['quote'].replace(chr(34), chr(39))}\" ({x['section']})")
                if ans != 'not disclosed': det += 1
            else:
                ans = 'split'
                for tag, z in (('A', x), ('B', y)):
                    if z['answer'] == 'yes': ev.append(f"{k} [{tag}]: \"{z['quote'].replace(chr(34), chr(39))}\" ({z['section']})")
            cols['h2_' + k] = ans
        same = a['initiative'].strip().lower()[:25] == b['initiative'].strip().lower()[:25]
        cols['h2_initiative'] = a['initiative'] if same else f"split: A = {a['initiative']} | B = {b['initiative']}"
        cols.update(h2_tests_passed=passed, h2_tests_determined=det, h2_read_agreement=agree,
                    h2_distance=a['distance'] if a['distance'] == b['distance'] else f"split ({a['distance']}/{b['distance']})",
                    h2_portfolio='; '.join(dict.fromkeys((a.get('portfolio') or [])[:3] + (b.get('portfolio') or [])[:3]))[:400],
                    h2_focus=a['focus'] if a['focus'] == b['focus'] else f"A: {a['focus']} | B: {b['focus']}",
                    h2_evidence=' || '.join(ev))
        out[t] = dict(cols=cols, passed=passed, agree=agree, determined=det,
                      ev_by={k: [e for e in ev if e.startswith(k + ':') or e.startswith(k + ' [')] for k in TESTS},
                      overridden=set())
    return out

# ---- Review sheet: approved rows (innovation_adjudications.csv) override the agent reads, test by test.
ADJ_HEADER = ['ticker', 'fiscal_year', 'field', 'answer', 'value', 'text', 'quote', 'section', 'source_url', 'filing_accession', 'reviewer', 'notes']
H2_FIELDS = ['h2_' + k for k in TESTS] + ['h2_initiative', 'h2_distance', 'h2_focus', 'h2_portfolio']
ADJ = {}
def load_adjudications(path):
    """{(ticker, fiscal_year): [row, ...]} in file order. A row with an unknown answer is skipped."""
    out = {}
    if not path or not os.path.exists(path): return out
    with open(path, newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            r = {k: (r.get(k) or '').strip() for k in ADJ_HEADER}
            if not r['ticker'] or not r['field']: continue
            if r['field'] in ['h2_' + k for k in TESTS] and r['answer'] not in ('yes', 'no', 'not disclosed'): continue
            if r['field'] == 'h2_distance' and r['answer'] not in ('near', 'adjacent', 'far'): continue
            out.setdefault((r['ticker'], r['fiscal_year']), []).append(r)
    return out

def quote25(q):
    w = re.sub(r'\s+', ' ', q.replace('"', "'")).strip().split(' ')
    return ' '.join(w[:25])

def apply_adjudications(reads, uni, ind):
    """Approved review-sheet rows for the latest fiscal year override the agent read, one test at a time.
    A test a person approved counts as agreed. A 'yes' without a quote is ignored."""
    for (t, i), u in uni.items():
        if i != ind or u['role'] != 'target': continue
        recs = [a for a in ADJ.get((t, str(T)), []) if a['field'] in H2_FIELDS]
        if not recs: continue
        rd = reads.get(t) or dict(cols={'h2_' + k: 'not disclosed' for k in TESTS}, passed=0, agree=0, determined=0,
                                  ev_by={k: [] for k in TESTS}, overridden=set())
        rd['cols'] = dict(rd['cols'])
        rd.setdefault('ev_by', {k: [] for k in TESTS}); rd.setdefault('overridden', set())
        for a in recs:
            f = a['field']; who = a['reviewer'] or 'reviewer'
            if f in ['h2_' + k for k in TESTS]:
                k = f[3:]
                if a['answer'] == 'yes' and not a['quote']: continue
                rd['cols'][f] = a['answer']; rd['overridden'].add(k)
                rd['ev_by'][k] = [f'{k}: "{quote25(a["quote"])}" ({a["section"] or "10-K FY%d" % T}) [reviewed {who}]'] if a['answer'] == 'yes' else []
            elif f == 'h2_initiative' and a['text']: rd['cols']['h2_initiative'] = a['text']
            elif f == 'h2_distance': rd['cols']['h2_distance'] = a['answer']
            elif f == 'h2_focus' and a['text']: rd['cols']['h2_focus'] = a['text']
            elif f == 'h2_portfolio' and a['text']:
                old = rd['cols'].get('h2_portfolio') or ''
                rd['cols']['h2_portfolio'] = (old + '; ' if old else '') + a['text']
        ans = [rd['cols'].get('h2_' + k) for k in TESTS]
        rd['passed'] = sum(1 for x in ans if x == 'yes')
        rd['determined'] = sum(1 for x in ans if x in ('yes', 'no'))
        base_agree = sum(1 for k in TESTS if k not in rd['overridden'] and rd['cols'].get('h2_' + k) != 'split' and t in reads)
        rd['agree'] = base_agree + len(rd['overridden'])
        rd['cols'].update(h2_tests_passed=rd['passed'], h2_tests_determined=rd['determined'], h2_read_agreement=rd['agree'],
                          h2_evidence=' || '.join(e for k in TESTS for e in rd['ev_by'].get(k, [])))
        rd['cols'].setdefault('h2_initiative', ''); rd['cols'].setdefault('h2_distance', ''); rd['cols'].setdefault('h2_focus', '')
        reads[t] = rd
    return reads

if __name__ == '__main__':
    main(*sys.argv[1:6])
