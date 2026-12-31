import json
from pathlib import Path
from build import check, require, root, plan

def read(name): return json.loads(Path(name).read_text())
import guard

guard.invalidate(['snapshot.json','approval.json'])
try:
    base,_=guard.check('built')
    report=read('report.json')
    mi=read('examples/mihomo.yaml')
    rows=Path('examples/surge.conf').read_text().splitlines()
    brief=Path('examples/surge-simple.conf').read_text().splitlines()
    require(rows[-2:]==['GEOIP,CN,DIRECT','FINAL,Proxy,dns-failed'],'fallback')
    require(mi['rules'][-2:]==['GEOIP,CN,DIRECT','MATCH,Proxy'],'match')
    require(set(mi['rule-providers'])==set(plan)==set(report['counts']),'categories')
    rules={}
    for idx,(n,(p,_,_)) in enumerate(plan.items()):
        a=Path('surge',n+'.list').read_text().splitlines()
        b=Path('mihomo',n+'.yaml').read_text().splitlines()
        require(b[0]=='payload:' and a==[json.loads(s.removeprefix('  - ')) for s in b[1:]],n)
        require(len(set(a))==len(a)==report['counts'][n],n)
        rules[n]={tuple(s.split(',')) for s in a}
        opt=',no-resolve' if n=='TelegramIP' else ''
        prefix=f'RULE-SET,{root}/surge/{n}.list,'
        require(rows[idx+2]==prefix+p+opt,n)
        require(brief[idx+2]==prefix+('DIRECT' if p=='DIRECT' else 'Proxy')+opt,n)
        require(mi['rules'][idx+1]==f'RULE-SET,{n},{p}{opt}',n)
        require(mi['rule-providers'][n]['url']==f'{root}/mihomo/{n}.yaml',n)
    require(check(rules)==read('audit/matches.json'),'replay')
    require(not (rules['China']&rules['Global']),'duplicates')
    require(len(read('audit/comparison.json'))>40,'audit')
    print('PASS',len(rules),'sets',sum(map(len,rules.values())),'records',report['cases'],'cases')
    import native
    manifest=native.run(check=True)
    print('Native resources',len(manifest['resources']))
    guard.record('verified',base)
except Exception as exc:
    guard.fail('verify',exc)
    raise
