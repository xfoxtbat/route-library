import hashlib, json, os, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from sources import Path, repos, paths

def download(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent':'route-library-sync'})
            with urllib.request.urlopen(req, timeout=30) as r:
                b = r.read(12_000_001)
                if r.status != 200 or not b or len(b)>12_000_000:
                    raise ValueError(url)
                return b
        except Exception:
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
