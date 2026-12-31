"""Bind a reviewed lock to the current source and baseline. No Git writes."""
import os
import re
import shutil
import sys
from pathlib import Path
from guard import approval, baseline, hashes, load, need, sha, write, validate_pins


def context():
    result = {k:os.environ[k] for k in ('GITHUB_SHA','BASE_SHA')}
    need(all(re.fullmatch('[0-9a-f]{40}', v) for v in result.values()), 'invalid Git revision')
    return result


def receipt():
    info = approval(*baseline())
    return {**context(), **info}


def inspect():
    import review
    try:
        review.review()
    except ValueError:
        # A HOLD is a completed inspection, never a successful review or a package.
        pending=load('audit/decisions.json')
        if not (pending['state']=='HOLD' and pending['items']>0 and
                load('audit/review.json')['errors']==['HOLD: complete the delta review'] and
                load('approval.json')['passed'] is False and not Path('snapshot.json').exists() and
                not Path('receipt.json').exists() and os.environ.get('MODE')=='fresh'):
            raise
        write('run.json',dict(stage='review',publishable=False,reason='HOLD'))
        print('::warning::Review pending. Distribution blocked.')
        state='HOLD'
    else:
        state='UNCHANGED'
        if load('approval.json')['changed']:
            write('receipt.json',receipt())
            state='REVIEWED'
    info=load('audit/decisions.json')
    write('status.json', dict(context(),mode=os.environ.get('MODE'),state=state,
        request=info['request'],items=info['items'],published=False))


def main(command):
    if command=='inspect':
        inspect()
    elif command=='receipt':
        write('receipt.json',receipt())
    elif command=='package':
        event = os.environ.get('GITHUB_EVENT_NAME')
        need(os.environ.get('GITHUB_REF')=='refs/heads/main' and
             event in ('workflow_dispatch', 'push'), 'only reviewed main builds')
        if event == 'push':
            import candidate
            key = os.environ.get('CANDIDATE_REQUEST', '')
            need(os.environ.get('MODE') == 'candidate' and key and
                 key == candidate.pushed(context()['BASE_SHA']), 'unexpected push request')
            candidate.execute('verify', key)
        signed=load('receipt.json')
        need(signed==receipt(), 'replay differs from approved build')
        out=Path('distribution')
        out.mkdir()
        for k,v in load('snapshot.json').items():
            target=out/k
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(k,target)
            need(sha(target.read_bytes())==v,'copy failed: '+k)
        need(hashes(out)==load('snapshot.json'), 'incomplete release package')
        shutil.copyfile('snapshot.json',out/'snapshot.json')
    else:
        raise ValueError('expected inspect, receipt or package')


if __name__=='__main__':
    main(sys.argv[1])
