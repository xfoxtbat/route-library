"""Account for every table edit and first-match boundary. A missing decision never passes."""
from pathlib import Path
from guard import digest, load, write, need, sha


def items(old, new, groups, out):
    result={}
    def add(*parts):
        item=list(parts)
        key=digest(item)
        need(key not in result, 'duplicate decision key')
        result[key]=item
    for name, changes in sorted(groups.items()):
        for action in ('added','removed'):
            for record in changes[action]:
                add('rule',name,action,record)
    for kind in ('changes','derived'):
        for domain,v in out[kind].items():
            add(kind,domain,*v)
    if old.order!=new.order: add('priority',old.order,new.order)
    for k in old.mode:
        if old.mode[k]!=new.mode[k]: add('mapping',k,old.mode[k],new.mode[k])
    return dict(sorted(result.items()))


def request(base,old,new,groups,out):
    # Independently reconstruct the delta so an incomplete report cannot grant a pass.
    actual={}
    for g in old.order:
        name=f'surge/{g}.list'
        a,b=(set((p/name).read_text().splitlines()) for p in (old.root,new.root))
        if a!=b: actual[g]={'added':sorted(b-a),'removed':sorted(a-b)}
    need(actual==groups, 'table delta coverage mismatch')
    events=items(old,new,actual,out)
    body=dict(policy='full-delta-v1',baseline=base,sourceLock=sha(Path('sources.lock.json').read_bytes()),
              manifest=sha(Path('manifest.json').read_bytes()),items=events)
    return dict(body,request=digest(body))


def check(req, review):
    if not req['items']:return True
    need(review.get('request')==req['request'], 'stale review')
    seen=set()
    for batch in review.get('decisions',[]):
        need(batch.get('result')=='accept' and batch.get('items'), 'not accepted')
        for k in ['evidence','impact','negative','tests']:
            need(isinstance(batch.get(k),str) and len(batch[k].strip())>=10, 'incomplete rationale')
        for key in batch['items']:
            need(key in req['items'] and key not in seen,'duplicate or foreign item')
            seen.add(key)
    need(seen==set(req['items']), 'missing decisions')
    return True


def inspect(base, old, new, out):
    req=request(base,old,new,load('audit/group-changes.json'),out)
    write('audit/delta.json',req)
    record=load('decisions.json').get(req['request'],{})
    reasons=[]
    if req['items']:
        try: check(req,record)
        except ValueError as e: reasons.append(str(e))
    detail={'request':req['request'],'items':len(req['items']),
        'state':'HOLD' if reasons else ('REVIEWED' if req['items'] else 'UNCHANGED'),
        'reasons':reasons,'decision':record}
    write('audit/decisions.json',detail)
    return detail
