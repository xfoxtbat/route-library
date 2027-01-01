"""Read only reviewed inputs from the checked-out main commit. Never dispatch or push."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
import gate
from guard import load, need, sha, validate_pins


def unique(pairs):
    need(len(dict(pairs)) == len(pairs), 'duplicate field')
    return dict(pairs)


def contract(key, base):
    need(re.fullmatch('[a-f0-9]{64}', key), 'expected a complete request ID')
    folder = Path('candidates') / key
    need(not folder.parent.is_symlink() and not folder.is_symlink(), 'linked candidate')
    def read(name):
        path = folder / name
        need(path.is_file() and not path.is_symlink(), 'missing or linked input')
        return json.loads(path.read_bytes(), object_pairs_hook=unique)
    meta = read('status.json')
    need(meta['request'] == key and meta['BASE_SHA'] == base and meta['mode'] == 'fresh'
         and meta['published'] is False and meta['state'] in ('HOLD', 'REVIEWED')
         and re.fullmatch('[0-9a-f]{40}', meta['GITHUB_SHA'])
         and type(meta['items']) is int and meta['items'] > 0, 'stale or invalid candidate')
    source = read('sources.lock.json')
    need(set(source) == {'pins','files'} and source['files'], 'empty input lock')
    validate_pins(source['pins'])
    decision = json.loads(Path('decisions.json').read_bytes(), object_pairs_hook=unique).get(key)
    need(decision and decision.get('request') == key and decision.get('decisions'),
         'candidate requires a dedicated review')
    need(decision.get('reviewer','').strip() and decision.get('scope','').strip(), 'missing reviewer or scope')
    return meta, folder / 'sources.lock.json', decision


def verify(key, base):
    meta, lock, decision = contract(key, base)
    status = load('status.json')
    delta = load('audit/delta.json')
    receipt = load('receipt.json')
    need(status['BASE_SHA'] == receipt['BASE_SHA'] == base and status['mode'] == 'candidate'
         and status['GITHUB_SHA'] == receipt['GITHUB_SHA'] == os.environ['GITHUB_SHA']
         and status['request'] == delta['request'] == key and status['state'] == 'REVIEWED'
         and status['items'] == meta['items'] == len(delta['items']) and status['published'] is False,
         'rebuilt candidate mismatch')
    need(receipt['passed'] is True and receipt['changed'] is True
         and receipt['lock'] == delta['sourceLock'] == sha(lock.read_bytes())
         and receipt['baseline'] == delta['baseline'] and delta['manifest'] == sha(Path('manifest.json').read_bytes()),
         'receipt mismatch')
    gate.check(delta, decision)
    need(load('audit/decisions.json')['decision'] == decision, 'review evidence mismatch')


def select(before, after, paths, base):
    """Use only newly added or revised approvals and candidate inputs in this push."""
    need(type(before) is dict and type(after) is dict, 'invalid approval index')
    keys = {k for k in after if k not in before or before[k] != after[k]}
    for path in paths:
        if path == 'decisions.json':
            continue
        match = re.fullmatch(r'candidates/([a-f0-9]{64})/(status|sources\.lock)\.json', path)
        need(match, 'unexpected candidate path')
        keys.add(match[1])
    need(len(keys) == 1, 'automatic packaging requires one changed candidate')
    key, = keys
    need(key in after, 'no approval for this candidate')
    need(contract(key, base)[2] == after[key], 'approval differs from checkout')
    return key


def manual_only(before, after, paths, base):
    """Recognize an explicit request to defer packaging. Never select an input lock."""
    if paths != ['decisions.json'] or type(before) is not dict or type(after) is not dict:
        return False
    new = after.keys() - before.keys()
    if len(new) != 1 or any(k not in after or before[k] != after[k] for k in before):
        return False
    key, = new
    doc = after[key]
    if not isinstance(doc, dict) or 'manual_release' not in doc:
        return False
    need(re.fullmatch('[0-9a-f]{64}', key) and doc.get('request') == key, 'bad review key')
    need(not (Path('candidates') / key).exists(), 'conflicting candidate')
    need(doc.get('reviewer','').strip() and doc.get('scope','').strip()
         and doc.get('decisions'), 'missing review')
    need(doc['manual_release'] == {'base': base, 'lock': sha(Path('previous/sources.lock.json').read_bytes())},
         'stale manual review')
    return True


def pushed(base, classify=False):
    import subprocess
    old, new = os.environ['PUSH_BEFORE'], os.environ['GITHUB_SHA']
    need(os.environ.get('GITHUB_EVENT_NAME') == 'push' and
         os.environ.get('GITHUB_REF') == 'refs/heads/main' and
         all(re.fullmatch('[a-f0-9]{40}', s) and s != '0'*40 for s in (old, new)),
         'invalid source of automatic build')
    def git(*args):
        return subprocess.check_output(['git', *args])
    need(git('rev-parse', 'HEAD').decode().strip() == new, 'wrong checkout')
    git('merge-base', '--is-ancestor', old, new)
    def index(rev):
        return json.loads(git('show', rev+':decisions.json'), object_pairs_hook=unique)
    paths = git('diff', '--no-renames', '--name-only', '-z', old, new, '--',
                'decisions.json', 'candidates').decode().split('\0')
    before, after, edited = index(old), index(new), [p for p in paths if p]
    if classify and manual_only(before, after, edited, base):
        return 'manual-only'
    return select(before, after, edited, base)


def execute(command, key):
    base = os.environ['BASE_SHA']
    need(re.fullmatch('[0-9a-f]{40}', base), 'invalid base')
    if command == 'select':
        print(pushed(base, classify=True))
        return
    if os.environ.get('GITHUB_EVENT_NAME') == 'push':
        need(key and os.environ.get('MODE') == 'candidate', 'missing push request')
    if command == 'prepare':
        source = contract(key, base)[1] if key else Path('previous/sources.lock.json')
        target = Path('sources.lock.json')
        need(not target.is_symlink() and not source.is_symlink(), 'linked input lock')
        shutil.copyfile(source, target)
    elif command == 'verify':
        if key:
            verify(key, base)
        else:
            need(load('status.json')['mode'] == 'locked', 'missing request ID')
    else:
        raise ValueError('expected prepare or verify')


if __name__ == '__main__':
    execute(sys.argv[1], os.environ.get('CANDIDATE_REQUEST', ''))
