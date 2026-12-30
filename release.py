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


def validate():
    need(os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch' and
         os.environ.get('GITHUB_REF')=='refs/heads/main' and
         os.environ.get('CONFIRM')=='APPROVE', 'explicit main approval required')
    signed = load('reviewed/receipt.json')
    need(signed['passed'] and signed['changed'], 'unready or unchanged')
    for k,value in context().items():
        need(signed[k]==value, 'stale '+k)
    for k in ('candidate','baseline','lock'):
        need(re.fullmatch('[0-9a-f]{64}', signed[k]) and signed[k]==os.environ.get(k.upper()),
             'wrong approval digest: '+k)
    need(signed['baseline']==baseline()[0], 'baseline changed')
    data = Path('reviewed/sources.lock.json').read_bytes()
    need(sha(data)==signed['lock'], 'reviewed lock mismatch')
    need(validate_pins(load('reviewed/sources.lock.json')['pins'])==signed['pins'], 'wrong pins')
    return signed,data


def main(command):
    if command=='receipt':
        write('receipt.json',receipt())
    elif command=='prepare':
        _,data = validate()
        Path('sources.lock.json').write_bytes(data)
    elif command=='package':
        signed,_ = validate()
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
        raise ValueError('expected receipt, prepare or package')


if __name__=='__main__':
    main(sys.argv[1])
