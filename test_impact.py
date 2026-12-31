"""Run with python3 -m unittest -v test_impact in the source directory."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

import impact


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    if not isinstance(data, str):
        data = json.dumps(data, sort_keys=True)
    path.write_bytes(data.encode())
    return hashlib.sha256(data.encode()).hexdigest()


def tree(root, rows, mode):
    hashes = {'mapping.json': write(root / 'mapping.json', mode)}
    config = ''.join(f'RULE-SET,https://example.org/{g}.list,{mode[g]}\n' for g in rows)
    hashes['examples/surge.conf'] = write(root / 'examples/surge.conf', config)
    for group, rules in rows.items():
        path = f'surge/{group}.list'
        hashes[path] = write(root / path, ''.join(rule + '\n' for rule in rules))
    return hashes


class Impact(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.base = 'DOMAIN-SUFFIX,example.org'
        self.exact = 'DOMAIN,x.example.org'
        self.added = ['rule', 'A', 'added', self.exact]

    def fixture(self, old, new, events, modes=None, targets=None):
        modes = modes or {g: 'DIRECT' for g in old}
        snapshot = tree(self.root / 'previous', old, modes)
        write(self.root / 'previous/snapshot.json', snapshot)
        hashes = tree(self.root, new, targets or modes)
        resources = [dict(path=k, sha256=v) for k, v in hashes.items() if k.startswith('surge/')]
        body = dict(policy='full-delta-v1', baseline=impact.digest(snapshot),
                    sourceLock=write(self.root / 'sources.lock.json', {}),
                    manifest=write(self.root / 'manifest.json', dict(resources=resources)),
                    items={impact.digest(event): event for event in events})
        request = impact.digest(body)
        write(self.root / 'audit/delta.json', dict(body, request=request))
        write(self.root / 'status.json', dict(request=request, items=len(events)))
        return request

    def test_empty(self):
        rows = {'A': [self.base]}
        request = self.fixture(rows, rows, [])
        result = impact.inspect_tree(self.root)
        self.assertEqual(result, dict(request=request, tiers={}, proofs={}, reasons={},
                                      counts=dict(priority=0, covered=0, standard=0)))

    def test_exact_self_and_parent_proofs(self):
        apex = ['rule', 'A', 'added', 'DOMAIN,example.org']
        self.fixture({'A': [self.base]}, {'A': [apex[3], self.exact, self.base]},
                     [self.added, apex])
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        cwd = Path.cwd()
        try:
            os.chdir(self.root)
            result = impact.generate()
            output = Path('impact.json').read_bytes()
            self.assertEqual(json.loads(output), result)
            self.assertNotIn(b'example.org', output)
            self.assertEqual(impact.generate(), result)
            self.assertEqual(Path('impact.json').read_bytes(), output)
        finally:
            os.chdir(cwd)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob('*')
                          if p.is_file() and p.name != 'impact.json'}, before)
        self.assertEqual(result['counts']['covered'], 2)
        for event in (apex, self.added):
            self.assertEqual(result['proofs'][impact.digest(event)], dict(oldLine=1, newLine=3))

    def test_label_boundary(self):
        row = 'DOMAIN,badexample.org'
        events = [['rule', 'A', 'added', row],
                  ['changes', 'badexample.org', ['-', '-'], ['A', 'DIRECT']]]
        self.fixture({'A': [self.base]}, {'A': [self.base, row]}, events)
        result = impact.inspect_tree(self.root)
        self.assertEqual(result['proofs'], {})
        self.assertEqual(result['counts']['priority'], 2)

    def test_removal_keeps_proof(self):
        event = ['rule', 'A', 'removed', self.exact]
        self.fixture({'A': [self.exact, self.base]}, {'A': [self.base]}, [event])
        result = impact.inspect_tree(self.root)
        key = impact.digest(event)
        self.assertEqual(result['tiers'][key], 'priority')
        self.assertIn('removal', result['reasons'][key])
        self.assertIn(key, result['proofs'])

    def test_conflict_below_retained_suffix(self):
        row = 'DOMAIN-SUFFIX,x.example.org'
        event = ['rule', 'A', 'added', row]
        old = {'A': [self.base], 'B': ['DOMAIN,y.x.example.org']}
        new = dict(old, A=[self.base, row])
        for mode in ('Proxy', 'DIRECT'):
            self.fixture(old, new, [event], {'A': 'DIRECT', 'B': mode})
            result = impact.inspect_tree(self.root)
            key = impact.digest(event)
            self.assertEqual(result['tiers'][key], 'priority')
            self.assertIn('cross_group', result['reasons'][key])
            self.assertEqual('mixed_policy' in result['reasons'][key], mode == 'Proxy')
            self.assertIn(key, result['proofs'])

    def test_derived_order_and_mapping(self):
        old = {'A': [self.base], 'B': [self.exact, self.base]}
        new = {'B': old['B'], 'A': old['A']}
        events = [['priority', ['A', 'B'], ['B', 'A']], ['mapping', 'B', 'DIRECT', 'Proxy']]
        for host in ('example.org', '*.example.org', 'x.example.org', '*.x.example.org'):
            kind = 'derived' if host == '*.x.example.org' else 'changes'
            events.append([kind, host, ['A', 'DIRECT'], ['B', 'Proxy']])
        self.fixture(old, new, events, targets={'A': 'DIRECT', 'B': 'Proxy'})
        self.assertEqual(impact.inspect_tree(self.root)['counts']['priority'], 6)
        self.fixture(old, new, events[:-1], targets={'A': 'DIRECT', 'B': 'Proxy'})
        with self.assertRaisesRegex(ValueError, 'event set'):
            impact.inspect_tree(self.root)

    def test_exact_replaces_suffix(self):
        # A new exact rule preserves the apex, but cannot prove suffix coverage.
        row = 'DOMAIN,example.org'
        added = ['rule', 'A', 'added', row]
        events = [added, ['rule', 'A', 'removed', self.base],
                  ['changes', '*.example.org', ['A', 'DIRECT'], ['-', '-']]]
        self.fixture({'A': [self.base]}, {'A': [row]}, events)
        result = impact.inspect_tree(self.root)
        self.assertEqual(result['proofs'], {})
        self.assertEqual(result['tiers'][impact.digest(added)], 'standard')
        self.assertEqual(result['counts'], dict(priority=2, standard=1, covered=0))

    def test_network(self):
        row = 'IP-CIDR,192.0.2.0/24'
        self.fixture({'TelegramIP': []}, {'TelegramIP': [row]},
                     [['rule', 'TelegramIP', 'added', row]])
        self.assertEqual(impact.inspect_tree(self.root)['counts']['priority'], 1)

    def test_missing_and_foreign(self):
        old, new = {'A': [self.base]}, {'A': [self.exact, self.base]}
        for events in ([], [self.added, ['other']], [['rule', 'B', 'added', self.exact]]):
            self.fixture(old, new, events)
            with self.assertRaisesRegex(ValueError, 'event set'):
                impact.inspect_tree(self.root)

    def test_tampering(self):
        rows = {'A': [self.base]}
        for name in ('previous/surge/A.list', 'surge/A.list', 'sources.lock.json',
                     'manifest.json', 'previous/snapshot.json', 'status.json', 'audit/delta.json'):
            self.fixture(rows, rows, [])
            path = self.root / name
            if name in ('audit/delta.json', 'status.json', 'previous/snapshot.json'):
                write(path, dict(impact.load(path), request='wrong'))
            else:
                write(path, 'changed')
            with self.assertRaises(ValueError, msg=name):
                impact.inspect_tree(self.root)
        write(self.root / 'audit/delta.json', '{"items":{},"items":{}}')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            impact.inspect_tree(self.root)


if __name__ == '__main__':
    unittest.main()
