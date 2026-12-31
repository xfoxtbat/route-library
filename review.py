"""Compare generated, ordered files with a previous release. No network access."""
import json, sys, re, ipaddress
from collections import defaultdict, Counter
from pathlib import Path
from build import SHARED, require, save
import guard


def read(path):
    return json.loads(path.read_text())


class Index:
    def __init__(self, root):
        self.root = root
        self.exact, self.suffix = defaultdict(list), defaultdict(list)
        self.mode = read(root/'mapping.json')
        lines = (root/'examples/surge.conf').read_text().splitlines()
        self.order = [Path(x.split(',')[1]).stem for x in lines if x.startswith('RULE-SET,https://')]
        require(len(set(self.order)) == len(self.order) == len(self.mode), 'bad group count')
        self.position = dict(zip(self.order,range(len(self.order))))
        self.cidr = []
        for group in self.order:
            for ix, line in enumerate((root/'surge'/(group+'.list')).read_text().splitlines(),1):
                kind, h = line.split(',')
                if kind in ('IP-CIDR','IP-CIDR6'):
                    require(group=='TelegramIP', 'unexpected CIDR')
                    self.cidr.append(str(ipaddress.ip_network(h)))
                    continue
                require(kind in ('DOMAIN','DOMAIN-SUFFIX'), 'unsupported type '+kind)
                require(h.lower().rstrip('.') not in SHARED, 'shared root: '+h)
                dst = self.exact if kind=='DOMAIN' else self.suffix
                dst[h].append((group,h,kind,ix))

    def match(self, h, *, child=False):
        hits = [] if child else list(self.exact.get(h, ()))
        while True:
            hits.extend(self.suffix.get(h, ()))
            if '.' not in h:
                break
            h = h.split('.',1)[1]
        hits.sort(key=lambda x:(self.position[x[0]],x[3]))
        return hits

    def first(self, h, child=False):
        hits = self.match(h,child=child)
        if not hits:
            return ['-', '-']
        name = hits[0][0]
        return [name, self.mode[name]]

    def bases(self):
        return set(self.exact) | set(self.suffix)


def analyze(old,new):
    mixed, changes, derived = {}, {}, {}
    overlap = Counter()
    labels = old.bases() | new.bases()
    for h in sorted(labels):
        hits = new.match(h)
        if hits:
            winner = hits[0][0]
            if len(hits)>1:
                overlap['multi']+=1
            if len({new.mode[row[0]]=='DIRECT' for row in hits})>1:
                mixed[h]=hits
            if len({row[0] for row in hits})>1:
                overlap['multiGroup']+=1
        for child in (False,True):
            a,b=old.first(h,child),new.first(h,child)
            if a!=b:
                if child and h not in old.suffix and h not in new.suffix:
                    derived['*.'+h]=[a,b]
                else:
                    changes[('*.' if child else '')+h]=[a,b]
    return {'oldBases':len(old.bases()),'newBases':len(new.bases()),'checkedBases':len(labels),
            'mixedCount':len(mixed),'counts':dict(overlap),'changes':changes,'derived':derived,
            'cidrAdded':sorted(set(new.cidr)-set(old.cidr)),
            'cidrRemoved':sorted(set(old.cidr)-set(new.cidr))},mixed


def review():
    base,previous=guard.check('verified')
    old, new = Index(Path('previous')), Index(Path('.'))
    out,mixed=analyze(old,new)
    save('audit/first-changes.json',out)
    save('audit/mixed.json',mixed)
    allowed=read(Path('reviewed.json'))
    # A new suffix and its default children are separate review decisions.
    # Derived observations inherit a reviewed ancestor only if outcomes match.
    additions={k:v for k,v in out['changes'].items() if v[0][0]=='-'}
    lock=guard.sha(Path('sources.lock.json').read_bytes())
    key=base+'/'+lock
    accepted=read(Path('coverage.json')).get(key,{})
    unreviewed={k:v for k,v in out['changes'].items()
                if v!=(accepted if k in additions else allowed).get(k)}
    for k,v in out['derived'].items():
        labels=k[2:].split('.')
        if not any(out['changes'].get('*.'+'.'.join(labels[i:]))==v for i in range(1,len(labels))):
            unreviewed[k]=v
    save('pending.json',{'baselineLock':key,'unreviewed':unreviewed,'newCoverage':additions})
    oldcomp=read(Path('previous/audit/comparison.json'))
    comp=read(Path('audit/comparison.json'))
    audit=read(Path('audit/inputs.json'))
    errors=[] if set(oldcomp)==set(comp) else ['source set changed']
    addedRoots=sorted([g,h] for h,rows in new.suffix.items() if '.' not in h
                      for g,_,_,_ in rows if g not in {r[0] for r in old.suffix.get(h,())})
    if addedRoots: errors.append('new single-label suffix: '+str(addedRoots))
    anchor=guard.load('anchors.json')
    trust=audit['trust']
    form=trust['form']
    if trust['errors'] or form not in anchor['forms'] or trust['signatures']!=anchor['forms'][form]:
        errors.append('source shape changed')
    deltas={}
    for k in sorted(comp.keys() & oldcomp.keys()):
        before,after=oldcomp[k]['hosts'],comp[k]['hosts']
        reference=max(before,anchor['comparison'][k])
        reason='literal hosts'
        if k=='GitHub' and form=='new' and after==44 and before in (44,64):
            reason='reviewed typed numeric migration, literal counts only'
        elif after<reference*.75:
            errors.append(f'review shrinking input: {k} {before} -> {after} < {reference*.75}')
        if before!=after:
            deltas[k]=[before,after,reason]
    import gate
    decision=gate.inspect(base, old, new, out)
    # Historic annotations are informational. Only the complete, version-bound review counts.
    if decision['state']=='HOLD':
        errors.append('HOLD: complete the delta review')
    else:
        unreviewed={}
    save('pending.json',dict(baselineLock=key,unreviewed=unreviewed,newCoverage=additions,
                             state=decision['state'], outstanding=decision['items'] if decision['reasons'] else 0))
    if out['cidrAdded'] or out['cidrRemoved']: errors.append('review Telegram CIDR changes')
    summary=dict(derived=len(out['derived']),newCoverage=len(additions),addedRoots=addedRoots,pins=audit['pins'],checked=out['checkedBases'],mixed=len(mixed),
                 changed=len(out['changes']),unreviewed=len(unreviewed),comparison=deltas,errors=errors)
    save('audit/review.json',summary)
    print(json.dumps(summary))
    print('unreviewed',json.dumps(unreviewed))
    guard.finish(base,previous,errors)
    require(not errors,errors)


if __name__=='__main__':
    guard.invalidate(['snapshot.json','approval.json'])
    try:
        review()
    except Exception as exc:
        if Path('approval.json').exists() and not guard.load('approval.json')['passed']:
            guard.write('run.json',{'stage':'review','failed':True,'error':str(exc)[:1200]})
        else:
            guard.fail('review',exc)
        raise
