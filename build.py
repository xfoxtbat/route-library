import json, re, tarfile, ipaddress, hashlib, sys
from pathlib import Path
from collections import Counter
from fetch import fetch, download
from sources import repos, cn, world
from policy import plan, filters

root='https://raw.githubusercontent.com/xfoxtbat/route-library/release'

def require(ok,msg):
    if not ok: raise ValueError(msg)

SHARED = frozenset('cloudfront.net akamaized.net amazonaws.com azureedge.net azurewebsites.net fastly.net'.split())

def host(s):
    s=s.lower()
    require(1<=len(s)<=253 and all(re.fullmatch(r'[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?',p) for p in s.split('.')),s)
    require(s not in SHARED and s not in 'com net org edu gov co.uk com.cn'.split(),s)
    return s

def domain(s):
    return ('DOMAIN' if s.startswith('=') else 'DOMAIN-SUFFIX',host(s.removeprefix('=')))

def raw(s):
    for line in s.splitlines():
        line=line.strip()
        if line and not line.startswith(('#',';','//')): yield line.split(',')

def collect(pins,inputs,meta):
    rules = {n:set(map(domain,extra)) for n,(_,_,extra) in plan.items()}
    url='https://codeload.github.com/v2fly/domain-list-community/tar.gz/'+pins['dlc']
    pack=Path('.cache',pins['dlc']+'.tgz')
    if not pack.exists(): pack.write_bytes(download(url))
    files={}
    with tarfile.open(pack) as f:
        for entry in f:
            if entry.isfile() and re.fullmatch('[^/]+/data/[^/]+',entry.name):
                require(entry.size<3_000_000,entry.name)
                files[entry.name.split('/')[-1]]=f.extractfile(entry).read().decode()
    skipped=Counter()
    for n,(_,sources,_) in plan.items():
        for src in sources:
            text=files[src]
            meta['dlc/'+src]={'url':f'https://raw.githubusercontent.com/v2fly/domain-list-community/{pins["dlc"]}/data/{src}','sha256':hashlib.sha256(text.encode()).hexdigest()}
            for line in text.splitlines():
                cols=line.split('#')[0].split()
                if not cols: continue
                val=cols[0]
                if val.startswith(('include:','regexp:','keyword:')):
                    skipped[val.split(':')[0]]+=1
                    continue
                if n.startswith('China') and '@!cn' in cols: continue
                if n=='AppleAI' and val=='full:apple-relay.apple.com': continue
                if n=='Apple' and val.endswith('.cn'):
                    rules['AppleLocal'].add(domain(val.replace('full:','=').removeprefix('domain:')))
                    continue
                if n=='Telegram' and val in ('ton.org','toncenter.com','usercontent.dev','contest.com'): continue
                target='ChinaApps' if '@cn' in cols and n in ('PayPal','Steam','Microsoft') else n
                if n=='Google' and '@cn' in cols and val.endswith('.cn'): target='GoogleCN'
                if '.' not in val: continue
                rules[target].add(domain(val.replace('full:','=').removeprefix('domain:')))
    for n,(source,tokens) in {**filters,'ChinaAI':('cn','')}.items():
        for r in raw(inputs[source][0]):
            if r[0] not in ('DOMAIN','DOMAIN-SUFFIX'): continue
            require(len(r)==2,r)
            h=host(r[1]); require('.' in h,h)
            if n=='ChinaAI' and h in ('music.126.net','music.163.com','tencentmusic.com'): continue
            if n!='ChinaAI' and h.endswith('.cn'): continue
            if tokens and not any((t in h if '.' not in t else h==t or h.endswith('.'+t)) for t in tokens.split()): continue
            rules[n].add((r[0],h))
    for n,source in [('China','direct'),('Global','proxy')]:
        for r in raw(inputs[source][0]):
            require(len(r)==2 and r[0] in ('DOMAIN','DOMAIN-SUFFIX'),r)
            if r[1].lower() in SHARED:
                skipped['shared-cdn']+=1
                continue
            rules[n].add((r[0],host(r[1])))
    for typ,v in raw(inputs['telegramcidr'][0]):
        ip=ipaddress.ip_network(v)
        require(ip.is_global and ((typ=='IP-CIDR' and ip.version==4 and ip.prefixlen>=18) or (typ=='IP-CIDR6' and ip.version==6 and ip.prefixlen>=29)),v)
        rules['TelegramIP'].add((typ,str(ip)))
    for src in cn+world:
        for record in raw(inputs[src][0]):
            if record[0] not in ('DOMAIN','DOMAIN-SUFFIX'):
                skipped['comparison:'+record[0]]+=1
    return rules,dict(skipped)


def hits(rules,h):
    pieces=h.split('.')
    options={('DOMAIN',h)} | {('DOMAIN-SUFFIX','.'.join(pieces[i:])) for i in range(len(pieces))}
    return [n for n,pool in rules.items() if not options.isdisjoint(pool)]


def check(rules):
    out={}
    for line in Path('cases.txt').read_text().splitlines():
        if not line or line.startswith('#'): continue
        expected,*hosts=line.split()
        for h in hosts:
            require(h not in out,h)
            if ':' in h or re.fullmatch(r'[0-9.]+',h):
                matches=['TelegramIP'] if any(ipaddress.ip_address(h) in ipaddress.ip_network(x) for _,x in rules['TelegramIP']) else []
            else: matches=hits(rules,h)
            out[h]=matches
            if expected=='NONE':
                require(not matches,[h,expected,matches])
            elif expected.startswith('!'):
                require(not set(expected[1:].split(',')).intersection(matches),[h,expected,matches])
            else: require(matches and expected==matches[0],[h,expected,matches])
    return out

def write(path,body):
    file=Path(path); file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(body,encoding='utf-8')

def save(path,data):
    write(path,json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n')

def publish(rules,inputs,meta,pins,skipped,cases):
    surge=['[Rule]','RULE-SET,LAN,DIRECT,no-resolve']
    lite=surge[:]
    providers={}; mi=['GEOIP,private,DIRECT,no-resolve']
    counts={}; catalog=['# 规则目录','', '按表中顺序使用。可将多个策略占位名映射到同一个组。','', '|顺序|规则集|条目|策略占位|Surge|Mihomo|','|---:|---|---:|---|---|---|']
    previous=Path('previous/report.json')
    old=json.loads(previous.read_text()) if previous.exists() else {}
    exact_overlap=sorted(rules['China'] & rules['Global'])
    require(len(exact_overlap)<500,'check overlap')
    rules['Global'].difference_update(exact_overlap)
    require(check(rules).keys()==cases.keys(),'regression')
    save('audit/matches.json',check(rules))
    save('audit/overlap.json',{h:hits(rules,h)[0] for _,h in exact_overlap})
    for i,(n,items) in enumerate(rules.items(),1):
        count=counts[n]=len(items)
        baseline=old.get('counts',{}).get(n,count)
        require(count>0 and baseline*.75<=count<=baseline*1.35+4,[n,count,baseline])
        require(count>={'Global':20000,'China':90000,'TelegramIP':8}.get(n,1),n)
        if n in ['China','Global'] and old:
            oldrows=set(Path('previous/surge',n+'.list').read_text().splitlines())
            require(len(oldrows ^ {','.join(x) for x in items}) < .08*baseline,n+' high churn')
        sp=plan[n][0]; url=f'{root}/surge/{n}.list'; murl=f'{root}/mihomo/{n}.yaml'
        catalog.append(f'|{i}|{n}|{count}|{sp}|[list]({url})|[yaml]({murl})|')
        rows=[','.join(x) for x in sorted(items)]
        write('surge/'+n+'.list','\n'.join(rows)+'\n')
        write('mihomo/'+n+'.yaml','payload:\n'+''.join('  - '+json.dumps(s)+'\n' for s in rows))
        opt=',no-resolve' if n=='TelegramIP' else ''
        surge.append(f'RULE-SET,{url},{sp}{opt}')
        lite.append(f'RULE-SET,{url},{sp if sp=="DIRECT" else "Proxy"}{opt}')
        providers[n]=dict(type='http',behavior='classical',format='yaml',interval=86400,url=murl,path=f'./route-library/{n}.yaml')
        mi.append(f'RULE-SET,{n},{sp}{opt}')
    save('mapping.json',{n:v[0] for n,v in plan.items()})
    write('CATALOG.md','\n'.join(catalog)+'\n')
    for name,lines in [('surge',surge),('surge-simple',lite)]:
        write('examples/'+name+'.conf','\n'.join(lines+['GEOIP,CN,DIRECT','FINAL,Proxy,dns-failed'])+'\n')
    save('examples/mihomo.yaml',{'rule-providers':providers,'rules':mi+['GEOIP,CN,DIRECT','MATCH,Proxy']})
    comp={}
    for n in cn+world:
        hosts={x[1].lower() for x in raw(inputs[n][0]) if x[0] in ('DOMAIN','DOMAIN-SUFFIX') and len(x)==2 and '.' in x[1]}
        require(hosts,n)
        outcomes=Counter()
        for h in sorted(hosts):
            choices=hits(rules,h)
            result='geo-or-final' if not choices else ('direct' if plan[choices[0]][0]=='DIRECT' else 'policy')
            outcomes[result]+=1
        comp[n]={'hosts':len(hosts),**outcomes}
    save('audit/comparison.json',comp)
    save('sources.lock.json',{'pins':pins,'files':meta})
    report={'counts':counts,'total':sum(counts.values()),'sets':len(counts),'cases':len(cases),'overlap':len(exact_overlap),'skipped':skipped}
    save('report.json',report)
    print(json.dumps(report))

if __name__=='__main__':
    if sys.argv[1:] in (['--help'], ['-h']):
        print('build.py [--locked] | --match HOST [HOST ...]')
        sys.exit(0)
    if sys.argv[1:2] == ['--match'] and len(sys.argv)>2:
        sets={n:{tuple(z.split(',')) for z in Path('surge',n+'.list').read_text().splitlines()} for n in plan}
        for h in sys.argv[2:]:
            m=hits(sets,host(h.rstrip('.')))
            print(h,m,plan[m[0]][0] if m else 'GEOIP / FINAL')
        sys.exit()
    require(sys.argv[1:] in ([], ['--locked']), 'use --help for valid arguments')
    lock=json.loads(Path('sources.lock.json').read_text()) if '--locked' in sys.argv else None
    pins,inputs=fetch(lock['pins'] if lock else None)
    meta={n:v for n,(_,v) in inputs.items()}
    rules,skipped=collect(pins,inputs,meta)
    if lock: require(meta==lock['files'],'locked content changed')
    publish(rules,inputs,meta,pins,skipped,check(rules))
