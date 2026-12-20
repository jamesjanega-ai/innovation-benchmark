"""Statement-step extractor: sums printed rows in a filing's rendered statement (SEC R pages).
Returns {fiscal_year: value_usd} for 12-month columns only."""
import secfetch, re, html
from ciks import CIK
from stmt import tenks
def _cells(r):
    out = []
    for m in re.finditer(r'<t([dh])([^>]*)>(.*?)</t[dh]>', r, re.S):
        span = re.search(r'colspan="?(\d+)', m.group(2))
        out.append((html.unescape(re.sub(r'<[^>]+>', '', m.group(3))).strip(), int(span.group(1)) if span else 1, m.group(1)))
    return out
def _num(s):
    s = s.replace('$','').replace(',','').strip()
    neg = s.startswith('(')
    s = s.strip('()').strip()
    try: v = float(s)
    except ValueError: return None
    return -v if neg else v
def statement(t, accn, pat, excl=r'parenthetical|comprehensive'):
    base = f'https://www.sec.gov/Archives/edgar/data/{CIK[t]}/{accn.replace("-","")}/'
    fs = secfetch.get(base+'FilingSummary.xml')
    for b in re.findall(r'<Report[ >].*?</Report>', fs, re.S):
        name = re.search(r'<ShortName>(.*?)</ShortName>', b, re.S).group(1)
        fn = re.search(r'<HtmlFileName>(.*?)</HtmlFileName>', b, re.S)
        if fn and re.search(pat, name, re.I) and not re.search(excl, name, re.I):
            h = secfetch.get(base+fn.group(1)).split('</table>')[0]
            return name, base+fn.group(1), [_cells(r) for r in re.findall(r'<tr[^>]*>(.*?)</tr>', h, re.S)]
    return None
def extract(t, accn, pat, row_re, sign=1):
    got = statement(t, accn, pat)
    if not got: return {}, None
    name, url, rows = got
    title = rows[0][0][0]
    scale = 1e6 if 'in Millions' in title.split('shares in')[0] or re.search(r'\$ in Millions', title) else 1e3 if re.search(r'\$ in Thousands', title) else 1
    # build column grid from colspans
    off = rows[0][0][1]
    kinds = []
    for txt, span, _ in rows[0][1:]: kinds += [txt]*span
    cols, p = [], off
    for txt, span, _ in rows[1]:
        if re.search(r'\b(19|20)\d\d$', txt): cols.append((p, kinds[p-off] if p-off < len(kinds) else '', txt))
        p += span
    tot = {}
    first = row_re.startswith('FIRST:')
    if first: row_re = row_re[6:]
    for r in rows[2:]:
        if first and tot: break
        if not r or not re.search(row_re, r[0][0], re.I): continue
        grid = []
        for txt, span, _ in r: grid += [txt] + ['']*(span-1)
        for pos, k, d in cols:
            if '12 Months' not in k or pos >= len(grid): continue
            x = _num(grid[pos])
            if x is None: continue
            y = int(d[-4:])
            tot[y] = tot.get(y, 0) + sign*x*scale
    return tot, url
def series(t, years_filings, pat, row_re, sign=1):
    """Pull from several 10-Ks; later filing wins for overlapping years."""
    out, src = {}, {}
    fil = {rd[:4]: accn for rd, accn, _ in tenks(t)}
    for fy in sorted(years_filings):
        if fy not in fil: continue
        v, url = extract(t, fil[fy], pat, row_re, sign)
        for y, x in v.items(): out[y] = x; src[y] = url
    return out, src
if __name__ == '__main__':
    import sys
    v, s = series(sys.argv[1], sys.argv[2].split(','), sys.argv[3], sys.argv[4])
    print({y: round(x/1e6, 1) for y, x in sorted(v.items())})

MON = {m: i + 1 for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}
def table(t, accn, pat, excl=r'parenthetical|details|policies|tables'):
    """All printed rows of a statement: [(label, {fiscal_bucket: value_usd})], 12-month columns only.
    Bucket = end year if the period ends in June or later, else end year - 1 (same rule as the scorer)."""
    got = statement(t, accn, pat, excl)
    if not got: return [], None
    name, url, rows = got
    title = rows[0][0][0]
    scale = 1e6 if re.search(r'\$ in Millions|In Millions', title, re.I) else 1e3 if re.search(r'\$ in Thousands|In Thousands', title, re.I) else 1
    off = rows[0][0][1]; kinds = []
    for txt, span, _ in rows[0][1:]: kinds += [txt] * span
    cols, p = [], off
    for txt, span, _ in rows[1]:
        m = re.match(r'([A-Za-z]{3})[a-z]*\.? +\d+, +((?:19|20)\d\d)$', txt)
        if m: cols.append((p, kinds[p - off] if p - off < len(kinds) else '', MON[m.group(1).lower()], int(m.group(2))))
        p += span
    out = []
    for r in rows[2:]:
        if not r: continue
        grid = []
        for txt, span, _ in r: grid += [txt] + [''] * (span - 1)
        vals = {}
        for pos, k, mo, yr in cols:
            if '12 Months' not in k or pos >= len(grid): continue
            x = _num(grid[pos])
            if x is not None: vals[yr if mo >= 6 else yr - 1] = x * scale
        out.append((r[0][0], vals))
    return out, url
