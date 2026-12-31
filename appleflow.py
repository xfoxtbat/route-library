"""Core is data only. Do not execute modules or import Full, APNs or CHA."""
from pathlib import Path
from guard import need, digest, write
from sources import APPLE_SEED, AF_FILES

SEED_HASHES = {
    'afSiri':'e13c279fdf377d23848fb51a3452a350730574bf091ef3ec000f7ba959c49d22',
    'afPCC':'f50cf720140bd30ccf8452e4ffc38cc7ef5ab438194253530a888393190da13d',
    'afCore':'135726273da1fa99bd40f8992c6eb9aa1af40e1f04d9e39bcfddb261b15ba6fa',
    'afLicense':'4803344798b735e303ef2ceea920f733b357b50ab1d23f3798762d80e82900cd'
}
REAL_IP = ['guzzoni.apple.com','*.guzzoni.apple.com','*.siri.apple.com','dejavu.apple.com',
           'sequoia.apple.com','*.smoot.apple.com','*.push.apple.com']
# DLC already covers these descendants. Do not silently remove pre-existing coverage.
KEEP_SUFFIX = {'mask.icloud.com','mask-h2.icloud.com','mask-api.icloud.com'}


def upgrade_legacy(lock):
    if 'af' in lock['pins']:
        return lock
    import guard
    need(guard.digest(guard.hashes(Path('previous'),True)) == guard.load('anchors.json')['legacy']
         and lock == guard.load('previous/sources.lock.json'), 'unknown seed input')
    return {'pins':dict(lock['pins'],af=APPLE_SEED),'files':{**lock['files'],**{
        k:dict(sha256=SEED_HASHES[k],url=f'https://raw.githubusercontent.com/Kianuni/AppleFlow/{APPLE_SEED}/{v}')
        for k,v in AF_FILES.items()}}}


def parse_list(text,host):
    out=[]
    for line in text.splitlines():
        r=line.split('//',1)[0].strip()
        if not r or r.startswith('#'):continue
        typ,name=r.split(',')
        need(typ in ('DOMAIN','DOMAIN-SUFFIX') and '.' in name and name==host(name),'unknown AppleFlow rule')
        out.append((typ,name))
    need(out and len(out)==len(set(out)), 'duplicate/empty AppleFlow group')
    return out


def merge(pins,inputs,rules,host):
    need(inputs['afLicense'][0]==Path('licenses/AppleFlow.txt').read_text(), 'AppleFlow license changed')
    siri, pcc = [parse_list(inputs[k][0],host) for k in ('afSiri','afPCC')]
    combined = [','.join((*r,'DIRECT')) for r in siri]+[','.join((*r,'{{{Policy}}}')) for r in pcc]
    raw=[s.strip() for s in inputs['afCore'][0].splitlines() if s.strip() and not s.strip().startswith('#')]
    need(raw==['[General]','skip-proxy = %APPEND% guzzoni.apple.com',
               'always-real-ip = %APPEND% '+', '.join(REAL_IP),'[Rule]']+combined,
         'AppleFlow Core and lists or general directives disagree')
    need(len(siri)==5 and len(pcc)==18 and not ({r[1] for r in siri}&{r[1] for r in pcc}), 'Core structure changed')
    rules['AppleLocal'].update(siri)
    ai=rules['AppleAI']
    ai.update(pcc)
    redundant=sorted(h for typ,h in ai if typ=='DOMAIN' and ('DOMAIN-SUFFIX',h) in ai)
    need(set(redundant)==KEEP_SUFFIX|{'apple-relay.cloudflare.com','apple-relay.fastly-edge.com'}, 'new Apple overlap')
    for h in redundant:ai.remove(('DOMAIN',h))
    need(ai=={('DOMAIN-SUFFIX' if h in KEEP_SUFFIX else typ,h) for typ,h in pcc}, 'unexpected PCC scope')
    write('audit/appleflow.json',dict(pin=pins['af'],siri=siri,pcc=pcc,coreMatched=True,
        preservedLegacySuffixes=sorted(KEEP_SUFFIX),removedRedundantExact=redundant,
        appSettingsOnly=dict(realIP=REAL_IP,skipProxy=['guzzoni.apple.com']),
        policyDigest=digest([siri,pcc,REAL_IP,sorted(KEEP_SUFFIX)])))
