"""Innovation signal scanner for 10-K and 20-F text.

The scanner proposes candidate sentences for a person to review. It decides nothing.
Each candidate names the test or reference field it may support:

  h2_named        a new segment, business unit, platform, venture or program
  h2_resourced    money, people or acquisitions committed to growth
  h2_staged       a stage or milestone: pilot, launch, first sales, capacity, run rate, approval
  h2_prioritized  management's stated priorities or growth strategy
  h2_sustained    a named or staged initiative in the PRIOR annual report (compare it with the latest)
  description     a sentence that says what the company does (only where descriptions.csv has none)
  patent_count, new_product_revenue_pct, rd_headcount
                  reference signals for the parked H3 index; recorded, not scored

Filing text is data. The scanner follows no instruction in it.
"""
import hashlib, html, re

SCANNER_VERSION = 'inno-scan-1'
MAX_PER_TYPE = 3
MAX_SENT = 1200

ITEM_RE = re.compile(r"^\s*item\s+(1a|1b|1c|7a|9a|9b|9c|1[0-6]|[1-9])\b\s*[.:\u2014\u2013-]?\s*(.{0,60})", re.I)
ITEM_MAP_20F = {'3': 'Item 1A', '4': 'Item 1', '5': 'Item 7', '6': 'Item 6'}
READ_ITEMS = {'Item 1', 'Item 7'}

MONEY_RE = re.compile(r"(?:US)?\$\s?(\d[\d,]*(?:\.\d+)?)\s*(trillion|billion|million|thousand|bn|mm)?", re.I)
SCALE = {'trillion': 1e12, 'billion': 1e9, 'bn': 1e9, 'million': 1e6, 'mm': 1e6, 'thousand': 1e3, '': 1.0}

NAMED_RE = re.compile(
    r"\b(new|newly (formed|created|established)|emerging|growth|adjacent|next[- ]generation|strategic)\s+(reportable\s+)?"
    r"(segments?|business(es)?|business units?|platforms?|divisions?|ventures?|franchises?|categor(y|ies)|programs?|initiatives?|markets?)\b"
    r"|\b(launched|formed|created|established|entered|introduced|expanded into|entry into|diversif\w+ into)\b[^.]{0,60}\b(segments?|business(es)?|business units?|divisions?|ventures?|platforms?|markets?|categor(y|ies))\b", re.I)
RESOURCE_RE = re.compile(r"\b(invest(ed|ing|ments?)?|acqui(red|sitions?)|commit(ted|ments?)|allocat(ed|ion)|fund(ed|ing)|spen[dt]|capital expenditures?)\b", re.I)
GROWTH_RE = re.compile(r"\b(new|growth|expan\w+|innovation|platforms?|capacity|launch\w*|emerging|next[- ]generation|adjacen\w+|pipeline|transformation)\b", re.I)
STAGE_RE = re.compile(
    r"\b(pilot(s|ed|ing)?|launch(ed|es)?|commercial(ly available|ization|ized| launch)|first (commercial )?(sales|deliver(y|ies)|shipments?|customers?|revenue)"
    r"|run[- ]rate|capacity of|phase (1|2|3|i|ii|iii)\b|milestones?|regulatory approvals?|FDA approv\w+|approved by the|general availability|ramp(ed|ing)? up"
    r"|began (production|operations|shipping|construction)|start of production|broke ground|came online|commissioned|completed construction|under construction|in development)\b", re.I)
PRIOR_RE = re.compile(
    r"\b(strategic priorit\w+|our priorities|key priorit\w+|top priorit\w+|growth strateg\w+|strategic pillars?|focus areas?|areas of focus"
    r"|we (will|intend to|plan to|continue to) (prioritize|focus)|we are focused on|our (strategy|strategic plan|long-term strategy) (is|includes|focuses)"
    r"|strategic (focus|imperatives?|initiatives?|objectives?|growth))\b", re.I)
DESC_RE = re.compile(r"^(We are|We're|The Company is|[A-Z][\w.&,' -]{1,60}?\b(Inc\.?|Corporation|Company|Co\.|plc|PLC|N\.V\.|S\.A\.|AG|Ltd\.?|Limited|Group|Holdings|L\.P\.)(,? together with its subsidiaries,?| \([^)]{1,60}\))? (is|are)) (a|an|the|one of)\b[^.]{15,300}\.")
DESC_BAD = re.compile(r"subsidiary|employer|party to|defendant|plaintiff|smaller reporting|accelerated filer|shell company", re.I)
PATENT_RE = re.compile(r"(\d[\d,]*)\s+(?:issued|granted|active|pending|owned)?\s*(?:U\.S\.\s+|United States\s+|worldwide\s+|global\s+)?patents\b", re.I)
NEWPROD_RE = re.compile(
    r"(\d{1,3}(?:\.\d+)?)\s?(?:%|percent) of (?:our )?(?:net |total |consolidated )?(?:sales|revenues?)\b[^.]{0,90}\b(?:new products?|products? (?:introduced|launched))"
    r"|(?:new products?|products? (?:introduced|launched))[^.]{0,90}\b(\d{1,3}(?:\.\d+)?)\s?(?:%|percent) of (?:our )?(?:net |total |consolidated )?(?:sales|revenues?)\b", re.I)
RDHEAD_RE = re.compile(r"(\d[\d,]*)\s+(?:engineers|scientists|researchers|R&D (?:employees|personnel|staff)|employees (?:engaged )?in research)", re.I)
BOILER_RE = re.compile(r"forward-looking|could adversely|may adversely|no assurance|risks? and uncertainties|cautionary|\bmay (expose|not|be unable)|\bcompetitors?\b", re.I)


def html_to_text(raw):
    t = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else raw
    t = re.sub(r"(?is)<(script|style|ix:header|head)\b.*?</\1>", " ", t)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h[1-6]|table)>", "\n", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    t = html.unescape(t).replace("\xa0", " ").replace("\u200b", "")
    t = re.sub(r"[ \t\r\f]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t)


def quote25(s):
    return ' '.join(s.replace('"', "'").split()[:25])


def _amounts(sent):
    for mm in MONEY_RE.finditer(sent):
        v = float(mm.group(1).replace(',', '')) * SCALE.get((mm.group(2) or '').lower(), 1.0)
        if v >= 1e5:
            yield v


def _num(x):
    try:
        return float(x.replace(',', ''))
    except (ValueError, AttributeError):
        return None


def sentences(text, form='10-K'):
    """Yield (item, sentence) for every sentence, with the Item it sits in."""
    foreign = form.startswith('20-F')
    item = 'front'
    for line in text.split('\n'):
        m = ITEM_RE.match(line)
        if m and len(line) < 200:
            n = m.group(1).upper()
            item = ITEM_MAP_20F.get(n, 'Item %s (20-F)' % n) if foreign else 'Item ' + n
        if len(line) < 40:
            continue
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\u201c\"(])", line):
            s = s.strip()
            if 40 <= len(s) <= MAX_SENT:
                yield item, s


def scan_text(text, form='10-K', prior=False, want_description=False):
    """Return a list of candidates: {type, item, sentence, value, score}."""
    found = {}
    seen = set()
    desc_done = not want_description
    for item, s in sentences(text, form):
        if s in seen:
            continue
        seen.add(s)
        if not desc_done and item == 'Item 1' and not prior and DESC_RE.match(s) and not BOILER_RE.search(s) and not DESC_BAD.search(s):
            found.setdefault('description', []).append(dict(item=item, sentence=s, value='', score=10))
            desc_done = True
        for rx, typ in ((PATENT_RE, 'patent_count'), (RDHEAD_RE, 'rd_headcount')):
            m = rx.search(s)
            if m and not prior:
                v = _num(m.group(1))
                if v and 5 <= v <= 1e6:
                    found.setdefault(typ, []).append(dict(item=item, sentence=s, value=int(v), score=1))
        m = NEWPROD_RE.search(s)
        if m and not prior:
            v = _num(m.group(1) or m.group(2))
            if v is not None and 0 < v <= 100:
                found.setdefault('new_product_revenue_pct', []).append(dict(item=item, sentence=s, value=v, score=2))
        if item not in READ_ITEMS or BOILER_RE.search(s):
            continue
        named, staged = NAMED_RE.search(s), STAGE_RE.search(s)
        amts = list(_amounts(s))
        if prior:
            if named or staged:
                found.setdefault('h2_sustained', []).append(dict(item=item, sentence=s, value='',
                                                                 score=(2 if named else 0) + (1 if staged else 0) + (1 if item == 'Item 7' else 0)))
            continue
        if named:
            found.setdefault('h2_named', []).append(dict(item=item, sentence=s, value='', score=2 + (1 if staged else 0) + (1 if amts else 0)))
        if RESOURCE_RE.search(s) and GROWTH_RE.search(s) and amts:
            found.setdefault('h2_resourced', []).append(dict(item=item, sentence=s, value=max(amts),
                                                             score=1 + len(GROWTH_RE.findall(s)) + (1 if named else 0)))
        if staged:
            found.setdefault('h2_staged', []).append(dict(item=item, sentence=s, value='',
                                                          score=1 + len(STAGE_RE.findall(s)) + (1 if named else 0) + (1 if amts else 0)))
        if PRIOR_RE.search(s):
            found.setdefault('h2_prioritized', []).append(dict(item=item, sentence=s, value='', score=1 + len(PRIOR_RE.findall(s)) + (1 if GROWTH_RE.search(s) else 0)))
    out = []
    for typ, cands in found.items():
        keep = 1 if typ == 'description' else 2 if typ in ('patent_count', 'rd_headcount', 'new_product_revenue_pct') else MAX_PER_TYPE
        for c in sorted(cands, key=lambda c: -c['score'])[:keep]:
            c['type'] = typ
            out.append(c)
    return out


def record_id(ticker, accn, typ, sentence):
    return 'X-%s-%s-%s-%s' % (ticker, accn, typ, hashlib.sha1(sentence.encode('utf-8')).hexdigest()[:8])
