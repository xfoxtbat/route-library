import hashlib, json, os, re, time, urllib.request, urllib.error


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def backoff(err, attempt):
    if err.code not in (403,429):
        if 400 <= err.code < 500: raise err
        return 2 ** attempt
    delay = err.headers.get('Retry-After', '')
    if delay.isdigit(): wait = int(delay)+1
    elif err.headers.get('X-RateLimit-Remaining') == '0':
        wait = max(1, int(err.headers.get('X-RateLimit-Reset') or 0)-int(time.time())+2)
    else: wait = 60 * 2 ** attempt
    if wait > 90: raise ValueError('Rate limit. Postpone until a later run.') from err
    return wait
from concurrent.futures import ThreadPoolExecutor
from sources import Path, repos, paths

def download(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent':'route-library-sync'})
            api = url.startswith('https://api.github.com/repos/')
            if api and os.environ.get('GITHUB_TOKEN'):
                req.add_unredirected_header('Authorization','Bearer '+os.environ['GITHUB_TOKEN'])
            opener = urllib.request.build_opener(NoRedirect())
            with opener.open(req, timeout=30) as r:
                b = r.read(12_000_001)
                if r.status != 200 or not b or len(b)>12_000_000:
                    raise ValueError(url)
                return b
        except urllib.error.HTTPError as exc:
            if attempt==3: raise
            time.sleep(backoff(exc, attempt))
        except (TimeoutError, urllib.error.URLError):
            if attempt==3: raise
            time.sleep(2**attempt)

def resolve():
    return {k:json.loads(download(f'https://api.github.com/repos/{repo}/commits/{branch}'))['sha'] for k,(repo,branch) in repos.items()}

def fetch(pins=None):
    cache = Path('.cache')
    cache.mkdir(exist_ok=True)
    if pins is None:
        pins = resolve()
    def get(item):
        (k,n),path = item
        commit = pins[k]
        if not re.fullmatch('[a-f0-9]{40}',commit): raise ValueError(k)
        url = f'https://raw.githubusercontent.com/{repos[k][0]}/{commit}/{path}'
        file = cache/f'{commit}-{n}'
        if not file.exists():
            data = download(url)
            file.write_bytes(data)
        data=file.read_bytes()
        return n, (data.decode('utf-8-sig'), {'url':url,'sha256':hashlib.sha256(data).hexdigest()})
    with ThreadPoolExecutor(6) as pool:
        return pins, dict(pool.map(get,paths.items()))
