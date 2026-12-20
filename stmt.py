"""Print a filing's printed income statement / cash flow (from SEC's rendered R pages) as text."""
import secfetch, sys, re, html
from ciks import CIK
def tenks(t):
    s = secfetch.get(f'https://data.sec.gov/submissions/CIK{CIK[t]:010d}.json')['filings']['recent']
    return [(s['reportDate'][i], s['accessionNumber'][i], s['primaryDocument'][i]) for i in range(len(s['form'])) if s['form'][i]=='10-K']
def report(t, accn, pat):
    base = f'https://www.sec.gov/Archives/edgar/data/{CIK[t]}/{accn.replace("-","")}/'
    fs = secfetch.get(base+'FilingSummary.xml')
    blocks = re.findall(r'<Report[ >].*?</Report>', fs, re.S)
    reps = [(re.search(r'<ShortName>(.*?)</ShortName>', b, re.S).group(1), (re.search(r'<HtmlFileName>(.*?)</HtmlFileName>', b, re.S) or [None,None])[1]) for b in blocks]
    reps = [r for r in reps if r[1]]
    for name, fn in reps:
        if re.search(pat, name, re.I) and not re.search(r'parenthetical|comprehensive', name, re.I):
            h = secfetch.get(base+fn)
            h = h.split('</table>')[0]
            rows = re.findall(r'<tr[^>]*>(.*?)</tr>', h, re.S)
            print(f'--- {t} {accn} {name}')
            for r in rows:
                cells = [html.unescape(re.sub(r'<[^>]+>','',c)).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S)]
                cells = [c for c in cells if c]
                if cells: print(' | '.join(cells)[:200])
            return
if __name__ == '__main__':
    t, which, pat = sys.argv[1], sys.argv[2], sys.argv[3]
    for rd, accn, doc in tenks(t):
        if rd[:4] in which.split(','): report(t, accn, pat)
