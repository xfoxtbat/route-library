import json, re, tarfile, ipaddress, hashlib, sys
from pathlib import Path
import guard
from collections import Counter
from fetch import fetch, download, resolve
from sources import repos, cn, world
from policy import plan, filters, GITHUB_RESULTS

DLC_RESULTS = r'regexp:^productionresultssa\d+\.blob\.core\.windows\.net$'
SYN_RESULTS = r'URL-REGEX,^https?://productionresultssa\d+\.blob\.core\.windows\.net(?::\d+)?(?:/|$)'

def digest(hosts):
    return hashlib.sha256('\n'.join(sorted(hosts)).encode()).hexdigest()

def comparison(text):
    return {r[1].lower() for r in raw(text) if len(r)==2 and r[0] in ('DOMAIN','DOMAIN-SUFFIX') and '.' in r[1]}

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
    trust=guard.inspect(files,inputs)
    save('audit/inputs.json',dict(pins=pins,trust=trust))
    skipped=Counter()
    migrations={}
    for key,text,pattern in [('dlc/github',files['github'],DLC_RESULTS),
                             ('syn/GitHub',inputs['GitHub'][0],SYN_RESULTS),
                             ('syn/Microsoft',inputs['Microsoft'][0],SYN_RESULTS)]:
        for line_no,line in enumerate(text.splitlines(),1):
            if line.strip()==pattern:
                migrations[key]={'line':line_no,'skipped':pattern}
    for source,_ in [*filters.values(),('cn','')]:
        for record in raw(inputs[source][0]):
            if record[0] not in ('DOMAIN','DOMAIN-SUFFIX'):
                skipped['ai:'+record[0]]+=1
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
    gh=comparison(inputs['GitHub'][0])
    save('audit/inputs.json',dict(pins=pins,skipped=skipped,migrations=migrations,trust=trust,
        githubLiteralDigest=digest(gh), githubWithLegacyDigest=digest(gh | GITHUB_RESULTS),
        githubLegacyMissing=len(GITHUB_RESULTS-gh)))
    require(not trust['errors'],trust['errors'])
    # These policy decisions never contribute to upstream comparison counts.
    from policy import DEFERRED_ADDITIONS, RETAINED_RULES
    impact = {}
    for action, table in [('defer', DEFERRED_ADDITIONS), ('retain', RETAINED_RULES)]:
        for name, exceptions in table.items():
            delta = exceptions & rules[name] if action == 'defer' else exceptions - rules[name]
            impact[action + '/' + name] = sorted(','.join(row) for row in delta)
            if action == 'defer':
                rules[name].difference_update(exceptions)
            else:
                rules[name].update(exceptions)
    import appleflow
    appleflow.merge(pins, inputs, rules, host)
    save('audit/preserved.json', impact)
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
            else: require(matches and matches[0] in expected.split('|'),[h,expected,matches])
    return out

def write(path,body):
    file=Path(path); file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(body,encoding='utf-8')

def save(path,data):
    write(path,json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n')

def publish(rules,inputs,meta,pins,skipped):
    surge=['[Rule]','RULE-SET,LAN,DIRECT,no-resolve']
    lite=surge[:]
    providers={}; mi=['GEOIP,private,DIRECT,no-resolve']
    counts={}; catalog=['# 规则目录','', '按表中顺序使用。可将多个策略占位名映射到同一个组。','', '|顺序|规则集|条目|策略占位|Surge|Mihomo|','|---:|---|---:|---|---|---|']
    previous=Path('previous/report.json')
    old=json.loads(previous.read_text())
    exact_overlap=sorted(rules['China'] & rules['Global'])
    rules['Global'].difference_update(exact_overlap)
    errors=[] if len(exact_overlap)<500 else ['check overlap']
    changes={}
    for n,items in rules.items():
        count=len(items)
        baseline=old['counts'][n]
        if not (count>0 and baseline*.75<=count<=baseline*1.35+4):
            errors.append(f'{n}: {baseline} -> {count}, range {baseline*.75}..{baseline*1.35+4}')
        if count<{'Global':20000,'China':90000,'TelegramIP':8}.get(n,1):
            errors.append(n+' below minimum')
        if n in old.get('counts',{}):
            before=set(Path('previous/surge',n+'.list').read_text().splitlines())
            after={','.join(x) for x in items}
            if before!=after:
                changes[n]=dict(added=sorted(after-before),removed=sorted(before-after))
            if n in ('China','Global') and len(before^after)>=.08*baseline:
                errors.append(n+' high churn')
    summary={n:[len(v['added']),len(v['removed'])] for n,v in changes.items()}
    save('audit/group-changes.json',changes)
    save('audit/build.json',dict(addedRemoved=summary,errors=errors))
    print('group additions/removals',summary,'errors',errors)
    require(not errors,errors)
    cases=check({**rules,'Global':rules['Global'].union(exact_overlap)})
    matches=check(rules)
    require(matches.keys()==cases.keys(),'regression')
    save('audit/matches.json',matches)
    save('audit/overlap.json',{h:hits(rules,h)[0] for _,h in exact_overlap})
    for i,(n,items) in enumerate(rules.items(),1):
        count=counts[n]=len(items)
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
        hosts=comparison(inputs[n][0])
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
    guard.start()
    try:
        base,_=guard.baseline()
        locked='--locked' in sys.argv
        lock=guard.load('sources.lock.json') if locked else None
        if locked:
            require(isinstance(lock,dict) and set(lock)=={'pins','files'},'invalid lock')
            import appleflow
            lock=appleflow.upgrade_legacy(lock)
        pins=guard.validate_pins(lock['pins'] if locked else resolve())
        save('audit/inputs.json',{'pins':pins})
        pins,inputs=fetch(pins)
        print('source pins', pins, flush=True)
        meta={n:v for n,(_,v) in inputs.items()}
        rules,skipped=collect(pins,inputs,meta)
        if lock: require(meta==lock['files'],'locked content changed')
        publish(rules,inputs,meta,pins,skipped)
        import native
        native.run()
        guard.record('built',base)
    except Exception as exc:
        guard.fail('build',exc)
        raise
