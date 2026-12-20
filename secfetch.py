"""Cached, rate-limited SEC client for the innovation benchmark.

- The contact header comes only from the environment variable SEC_USER_AGENT. It is never written to a file.
- Speed: one request each 0.2 s (5 a second), under the 8-a-second rule and the SEC ceiling of 10.
- A 403 or 429 answer stops all requests for ten minutes. Then the client goes on at half speed.
  A second block stops the run. The client never changes its name or address to get round a block.
- Every answer is stored in cache/sec/, keyed by the address. A later run reads the store first.
- Company Facts files are large. The store keeps only the tags the scoring script reads, and only
  annual-report facts, so the GitHub cache stays small.
- REFRESH_FACTS=true downloads data.sec.gov files (company facts, submissions) and the ticker file again,
  once in each run. Filing documents never change, so the store keeps them.
"""
import os, time, hashlib, json, urllib.request, urllib.error, gzip, threading

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get('SEC_CACHE_DIR') or os.path.join(HERE, 'cache', 'sec')
REFRESH = os.environ.get('REFRESH_FACTS', '').strip().lower() == 'true'
_last = [0.0]
_gap = [0.2]
_blocks = [0]
_refreshed = set()
_lock = threading.Lock()
KEEP_TAGS = set()          # filled by benchmark.py: the tags it reads from Company Facts
ANNUAL_FORMS = {'10-K', '10-K/A', '20-F', '20-F/A', '40-F', '40-F/A', '10-KT', '10-KT/A'}
STATS = {'downloaded': 0, 'cached': 0}


class Blocked(Exception):
    pass


def _trim(data):
    """Keep only the Company Facts tags and annual-report facts that the scoring script reads."""
    try:
        j = json.loads(data)
    except ValueError:
        return data
    facts = j.get('facts', {})
    out = {}
    for tax, tags in facts.items():
        out[tax] = {}
        for tag, body in tags.items():
            if KEEP_TAGS and tag not in KEEP_TAGS:
                continue
            units = {u: [x for x in xs if x.get('form') in ANNUAL_FORMS] for u, xs in body.get('units', {}).items()}
            out[tax][tag] = {'units': units}
    j['facts'] = out
    return json.dumps(j, separators=(',', ':')).encode()


def _fresh_needed(url):
    return REFRESH and url not in _refreshed and ('data.sec.gov' in url or url.endswith('company_tickers.json'))


def _download(url):
    ua = os.environ.get('SEC_USER_AGENT', '').strip()
    if not ua:
        raise SystemExit('SEC_USER_AGENT is empty. Add the repository secret SEC_USER_AGENT.')
    for attempt in range(4):
        with _lock:                      # one shared clock for all threads
            wait = _gap[0] - (time.time() - _last[0])
            if wait > 0:
                time.sleep(wait)
            _last[0] = time.time()
        req = urllib.request.Request(url, headers={'User-Agent': ua, 'Accept-Encoding': 'gzip'})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
                if r.headers.get('Content-Encoding') == 'gzip':
                    body = gzip.decompress(body)
                STATS['downloaded'] += 1
                return body
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (403, 429):
                _blocks[0] += 1
                if _blocks[0] > 1:
                    raise Blocked('SEC answered %d twice. The run stops. Try again later.' % e.code)
                print('SEC answered %d. All requests stop for ten minutes, then go on at half speed.' % e.code, flush=True)
                time.sleep(600)
                _gap[0] *= 2
                continue
            if e.code >= 500 and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            raise
    raise RuntimeError('No answer from ' + url)


def get(url, binary=False):
    key = hashlib.sha256(url.encode()).hexdigest()
    p = os.path.join(CACHE, key)
    if os.path.exists(p) and not _fresh_needed(url):
        data = open(p, 'rb').read()
        STATS['cached'] += 1
    else:
        data = _download(url)
        if data is None:
            return None
        if '/api/xbrl/companyfacts/' in url:
            data = _trim(data)
        os.makedirs(CACHE, exist_ok=True)
        with open(p + '.part', 'wb') as f:
            f.write(data)
        os.replace(p + '.part', p)
        _refreshed.add(url)
    if binary:
        return data
    if url.endswith('.json'):
        return json.loads(data)
    return data.decode('utf-8', 'replace')
