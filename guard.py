"""Content commitments for reviewed sources and complete release snapshots."""
import hashlib
import json
import re
import shutil
from pathlib import Path
from sources import repos, paths, cn, world
from policy import plan

HERE = Path('.')
PREV = Path('previous')
AUDITS = 'comparison first-changes matches mixed overlap'.split()
EXTRA = 'inputs preserved build review group-changes'.split()
ROOT = ('LICENSE README.md CATALOG.md build.py fetch.py policy.py sources.py verify.py review.py '
        'reviewed.json cases.txt sources.lock.json report.json mapping.json').split()
NEW = 'guard.py anchors.json release.py coverage.json appleflow.py licenses/AppleFlow.txt'.split()
EXTRA += ['appleflow','delta','decisions']
NEW += ['decisions.json']
MANIFEST = 'snapshot.json'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def load(p):
    return json.loads(Path(p).read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def digest(data):
    return sha(json.dumps(data, sort_keys=True, separators=(',', ':')).encode())


def write(p, obj):
    p = Path(p)
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2)+'\n')


def names(legacy=False):
    out = ROOT + ([] if legacy else NEW)
    out += ['audit/'+a+'.json' for a in AUDITS + ([] if legacy else EXTRA)]
    out += ['examples/surge.conf','examples/surge-simple.conf','examples/mihomo.yaml',
            'licenses/V2Ray.txt','licenses/VPSDance.txt']
    for group in plan:
        out += ['surge/'+group+'.list','mihomo/'+group+'.yaml']
    if not legacy:
        from native import resource_paths
        out += ['native.py','test_native.py','gate.py','test_gate.py','manifest.json','NOTICE.md']
        out += sorted(set(resource_paths())-set(out))
    return sorted(out)


def hashes(root, legacy=False):
    root = root.resolve()
    out = {}
    for name in names(legacy):
        f = root/name
        need(f.is_file() and not f.is_symlink() and not f.parent.is_symlink(), 'missing or linked: '+name)
        out[name] = sha(f.read_bytes())
    for sub in {Path(n).parts[0] for n in out if '/' in n}:
        folder = root/sub
        need(not folder.is_symlink(), 'linked folder: '+sub)
        want = {root/n for n in out if n.startswith(sub+'/')}
        want |= {q for n in want for q in n.parents if folder in q.parents}
        got = set(folder.rglob('*'))
        need(want == got and all(not q.is_symlink() for q in got), 'unexpected files: '+sub)
    return out


def validate_pins(pins):
    need(set(pins)==set(repos) and all(re.fullmatch('[0-9a-f]{40}',v) for v in pins.values()),'invalid pins')
    return pins


def baseline():
    legacy = not (PREV/MANIFEST).exists()
    files = hashes(PREV,legacy)
    if legacy:
        need(digest(files)==load('anchors.json')['legacy'],'unrecognized legacy baseline')
    else:
        need(load(PREV/MANIFEST)==files,'baseline manifest mismatch')
        need(not load(PREV/'audit/review.json')['errors'],'previous review failed')
    report = load(PREV/'report.json')
    counts = report['counts']
    lock = load(PREV/'sources.lock.json')
    if legacy:
        from sources import APPLE_SEED
        need('af' not in lock['pins'],'invalid legacy conversion')
        validate_pins({**lock['pins'],'af':APPLE_SEED})
    else:
        validate_pins(lock['pins'])
    need(set(lock['files'])=={n for k,n in paths if not legacy or k!='af'} | {'dlc/'+n for _,ls,_ in plan.values() for n in ls},
         'previous source set')
    need(report['sets']==len(plan)==47 and set(counts)==set(plan) and
         sum(counts.values())==report['total'],'baseline report')
    for g,n in counts.items():
        need(n>0 and len((PREV/'surge'/(g+'.list')).read_bytes().splitlines())==n, 'baseline count '+g)
    comp = load(PREV/'audit/comparison.json')
    need(set(comp)==set(cn+world) and all(v['hosts']>0 and sum(v.values())==2*v['hosts'] for v in comp.values()),
         'baseline comparison')
    return digest(files),files


def shape(text, dlc):
    # Preserve types, annotations, anchors, unexpected records and multiplicity.
    lines = []
    for i,s in enumerate(text.splitlines(),1):
        if dlc:
            s = s.split('#',1)[0]
        s = s.strip()
        if s and (dlc or not s.startswith(('#',';','//'))):
            lines.append(s)
    return digest(sorted(lines))


def inspect(files,inputs):
    signatures = {'dlc/github':shape(files['github'],True)}
    for name in ('GitHub','Microsoft'):
        signatures['syn/'+name] = shape(inputs[name][0],False)
    anchors = load('anchors.json')
    form = next((k for k,v in anchors['forms'].items() if v==signatures),None)
    issues = []
    if not form:
        issues.append('unapproved typed source shape or mixed migration')
    # Inventory other ignored regexes by selected source as well.
    regex = {}
    selected = {'dlc/'+n:files[n] for _,ls,_ in plan.values() for n in ls}
    selected.update({n:v[0] for n,v in inputs.items()})
    for n,text in selected.items():
        if n in ('dlc/github','GitHub','Microsoft'):
            continue
        matches = sorted(s.strip() for s in text.splitlines()
                         if s.strip().lower().startswith(('regexp:', 'url-regex,')))
        if matches:
            regex[n] = digest(matches)
    if regex not in anchors['otherRegex']:
        issues.append('unapproved regex changes outside protected sources')
    return dict(form=form, signatures=signatures, otherRegex=regex, errors=issues)


# Keep transient status outside the published file list. These are explicitly
# generated files, never delete whole directories in a working copy.
TRANSIENT = ['run.json','approval.json','snapshot.json','pending.json','receipt.json']


def invalidate(names_to_clear):
    for name in names_to_clear:
        f = Path(name)
        need(not f.parent.is_symlink() and not f.is_symlink(), 'linked output: '+name)
        f.unlink(missing_ok=True)


def start():
    invalidate(TRANSIENT+['report.json']+['audit/'+n+'.json' for n in AUDITS+EXTRA])
    write('run.json',{'stage':'building'})


def fail(stage, exc):
    invalidate(['snapshot.json','approval.json'])
    err = {'stage':stage,'failed':True,'error':str(exc)[:1200]}
    write('run.json',err)
    if stage=='build':
        p = Path('audit/build.json')
        report = load(p) if p.exists() else {}
        report.setdefault('errors',[]).append(err['error'])
        write(p,report)


def stage_hash(stage):
    keys = set(names())-{'audit/'+x+'.json' for x in ('review','mixed','first-changes','delta','decisions')}
    return digest({k:sha(Path(k).read_bytes()) for k in sorted(keys)})


def record(stage, base):
    write('run.json',dict(stage=stage,base=base,content=stage_hash(stage)))


def check(stage):
    state = load('run.json')
    need(state.get('stage')==stage and not state.get('failed'), 'wrong phase: '+stage)
    base,files = baseline()
    need(state['base']==base and state['content']==stage_hash(stage),'stale inputs or baseline')
    return base,files


def changed(previous, files, events):
    # A new build or lock alone cannot authorize a subscription package.
    if not events:
        outputs = ('manifest.json', 'mapping.json')
        need(all(previous.get(k)==v for k,v in files.items() if k in outputs or
                 k.startswith(('surge/', 'reka/', 'mihomo/', 'egern/', 'examples/'))),
             'subscriber output changed without reviewed events')
        return False
    return any(previous.get(k)!=v for k,v in files.items() if not k.startswith('audit/'))


def finish(base,previous,errors):
    files = hashes(HERE)
    same = not changed(previous, files, load('audit/delta.json')['items'])
    lock = load('sources.lock.json')
    info = dict(baseline=base,candidate=digest(files),lock=files['sources.lock.json'],
                pins=lock['pins'],changed=not same,passed=not errors)
    write('approval.json',info)
    print(json.dumps(info,sort_keys=True))
    if not errors:
        write(MANIFEST,files)
        write('run.json',{'stage':'complete','candidate':info['candidate']})


def approval(base, previous):
    files = hashes(HERE)
    info = load('approval.json')
    need(load('run.json')=={'stage':'complete','candidate':digest(files)} and
         load(MANIFEST)==files and not load('audit/review.json')['errors'], 'incomplete candidate')
    need(info['passed'] and info['baseline']==base and info['candidate']==digest(files) and
         info['lock']==files['sources.lock.json'] and info['pins']==load('sources.lock.json')['pins'],
         'approval receipt mismatch')
    need(info['changed'] is True and changed(previous, files, load('audit/delta.json')['items']),
         'no release change')
    return info
