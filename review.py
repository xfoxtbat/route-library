"""Compare generated, ordered files with a previous release. No network access."""
import json, sys, re, ipaddress
from collections import defaultdict, Counter
from pathlib import Path
from build import SHARED, require, save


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
    mixed, changes = {}, {}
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
            if child and h not in old.suffix and h not in new.suffix:
                continue
            a,b=old.first(h,child),new.first(h,child)
            if a!=b:
                changes[('*.' if child else '')+h]=[a,b]
    return {'oldBases':len(old.bases()),'newBases':len(new.bases()),'checkedBases':len(labels),
            'mixedCount':len(mixed),'counts':dict(overlap),'changes':changes,
            'cidrAdded':sorted(set(new.cidr)-set(old.cidr)),
            'cidrRemoved':sorted(set(old.cidr)-set(new.cidr))},mixed


def review():
    old, new = Index(Path('previous')), Index(Path('.'))
    out,mixed=analyze(old,new)
    save('audit/first-changes.json',out)
    save('audit/mixed.json',mixed)
    allowed=read(Path('reviewed.json'))
    # New coverage is reported but does not hold routine updates. A previously
    # classified host switching policies or losing coverage requires review.
    unreviewed = {k:v for k,v in out['changes'].items() if v[0][0]!='-' and v!=allowed.get(k)}
    oldcomp=read(Path('previous/audit/comparison.json'))
    comp=read(Path('audit/comparison.json'))
    require(set(oldcomp)==set(comp), 'source set changed')
    for k,data in comp.items():
        require(data['hosts']>=oldcomp[k]['hosts']*.75,'review shrinking input: '+k)
    print('domain bases',out['checkedBases'],'mixed',len(mixed),'changed boundaries',len(out['changes']), 'unreviewed',len(unreviewed))
    require(not unreviewed, 'review audit/first-changes.json before publication')
    require(not (out['cidrAdded'] or out['cidrRemoved']), 'review Telegram CIDR changes')


if __name__=='__main__':
    review()
