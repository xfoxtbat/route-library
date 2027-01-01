import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import candidate as c
from guard import repos, write, sha


class Candidate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(temp.name)
        env = patch.dict(os.environ, BASE_SHA='b'*40, GITHUB_SHA='c'*40,
                         GITHUB_EVENT_NAME='workflow_dispatch', CANDIDATE_REQUEST='')
        env.start()
        self.addCleanup(env.stop)
        self.key = key = 'a'*64
        self.root = root = Path('candidates') / key
        self.status = dict(BASE_SHA='b'*40, GITHUB_SHA='d'*40, request=key,
                           published=False, mode='fresh', items=1, state='HOLD')
        write(root/'status.json', self.status)
        lock = root/'sources.lock.json'
        write(lock, dict(pins={k:'1'*40 for k in repos}, files={'test':'example'}))
        digest = sha(lock.read_bytes())
        self.decision = dict(request=key, reviewer='test', scope='unit test', decisions=[dict(
            items=['test-item'], result='accept', evidence='example data', impact='synthetic delta',
            negative='other targets', tests='unit test only')])
        write('decisions.json', {key:self.decision})
        write('audit/decisions.json', dict(decision=self.decision))
        write('manifest.json', {})
        write('audit/delta.json', dict(request=key, items={'test-item':[]}, sourceLock=digest,
                                         baseline='test', manifest=sha(Path('manifest.json').read_bytes())))
        write('status.json', dict(self.status, GITHUB_SHA='c'*40, mode='candidate', state='REVIEWED'))
        write('receipt.json', dict(GITHUB_SHA='c'*40, BASE_SHA='b'*40, changed=True,
                                  passed=True, lock=digest, baseline='test'))

    def test_roundtrip(self):
        c.execute('prepare', self.key)
        self.assertEqual(Path('sources.lock.json').read_bytes(), (self.root/'sources.lock.json').read_bytes())
        c.execute('verify', self.key)
        write('manifest.json', {'extra':True})
        with self.assertRaises(ValueError):
            c.execute('verify', self.key)

    def test_invalid_inputs(self):
        for key in ('../', 'B'*64, '0'*65, 'a'*63, '1'*64):
            with self.assertRaises(ValueError):
                c.execute('prepare', key)
        for change in [dict(BASE_SHA='d'*40), dict(mode='locked'), dict(items=False), dict(published=True)]:
            write(self.root/'status.json', dict(self.status, **change))
            with self.assertRaises(ValueError):
                c.execute('prepare', self.key)

    def test_hold_and_incomplete_review(self):
        write('decisions.json', {})
        with self.assertRaises(ValueError):
            c.execute('prepare', self.key)
        self.assertFalse(Path('sources.lock.json').exists())
        self.decision['decisions'][0]['items'] = ['wrong']
        write('decisions.json', {self.key:self.decision})
        with self.assertRaises(ValueError):
            c.execute('verify', self.key)

    def test_rewritten_lock(self):
        with (self.root/'sources.lock.json').open('a') as f:
            f.write('\n')
        with self.assertRaises(ValueError):
            c.execute('verify', self.key)

    def test_target_selection(self):
        row = {self.key:self.decision}
        source = [str(self.root/'status.json'), str(self.root/'sources.lock.json')]
        self.assertEqual(c.select({}, row, ['decisions.json'], 'b'*40), self.key)
        self.assertEqual(c.select(row, row, source, 'b'*40), self.key)
        self.assertEqual(c.select({}, row, ['decisions.json', *source], 'b'*40), self.key)
        for old, after, paths in [(row, row, []), (row, {}, ['decisions.json']),
                ({}, {}, source), ({}, {**row, 'd'*64:{}}, source),
                ({}, row, ['candidates/no-id/status.json']),
                ({}, row, ['candidates/'+'e'*64+'/status.json']),
                ({}, {self.key:{}}, source)]:
            with self.assertRaises(ValueError):
                c.select(old, after, paths, 'b'*40)

    def test_push_context(self):
        from unittest.mock import patch
        env = dict(GITHUB_EVENT_NAME='push', GITHUB_REF='refs/heads/main', MODE='candidate',
                   PUSH_BEFORE='d'*40, GITHUB_SHA='c'*40)
        answers = [b'c'*40+b'\n', b'', b'decisions.json\0', b'{}', Path('decisions.json').read_bytes()]
        with patch.dict(os.environ, env), patch('subprocess.check_output', side_effect=answers):
            self.assertEqual(c.pushed('b'*40), self.key)
            with self.assertRaises(ValueError):
                c.execute('prepare', '')
            for bad in (dict(PUSH_BEFORE='0'*40), dict(GITHUB_REF='refs/heads/topic'),
                        dict(GITHUB_EVENT_NAME='pull_request')):
                with patch.dict(os.environ, bad), self.assertRaises(ValueError):
                    c.pushed('b'*40)

    def test_manual_notification_never_authorizes_packaging(self):
        base = 'b'*40
        name = 'd'*64
        path = Path('previous/sources.lock.json')
        write(path, {'locked': True})
        pin = dict(base=base, lock=sha(path.read_bytes()))
        entry = dict(self.decision, request=name, manual_release=pin)
        before = {self.key:self.decision}
        after = {**before, name:entry}
        files = ['decisions.json']
        self.assertTrue(c.manual_only(before, after, files, base))
        self.assertFalse(c.manual_only(before, after, files + ['candidates/x/status.json'], base))
        self.assertFalse(c.manual_only({}, after, files, base))
        self.assertFalse(c.manual_only(before, {name:entry}, files, base))
        self.assertFalse(c.manual_only({}, before, files, base))
        with self.assertRaises(ValueError):
            c.select(before, after, files, base)
        for change in [dict(request=self.key), dict(decisions=[]), dict(scope=''),
                       dict(manual_release=dict(pin, base='c'*40)), dict(manual_release=dict(pin, lock=''))]:
            with self.assertRaises(ValueError):
                c.manual_only(before, {**before, name:dict(entry, **change)}, files, base)
        with self.assertRaises(ValueError):
            c.manual_only({}, {self.key:dict(self.decision, manual_release=pin)}, files, base)
        with patch.dict(os.environ, GITHUB_EVENT_NAME='push', MODE='locked'):
            with self.assertRaises(ValueError):
                c.execute('prepare', '')
        self.assertFalse(Path('distribution').exists())

    def test_disallowed_package(self):
        import release
        for bad in (dict(GITHUB_EVENT_NAME='pull_request'), dict(GITHUB_EVENT_NAME='push', MODE='locked'),
                    dict(GITHUB_EVENT_NAME='push', MODE='candidate', CANDIDATE_REQUEST=''),
                    dict(GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REF='refs/heads/other')):
            with patch.dict(os.environ, dict({'GITHUB_REF':'refs/heads/main'}, **bad)), self.assertRaises(ValueError):
                release.main('package')
            self.assertFalse(Path('distribution').exists())

    def test_metadata_only(self):
        from guard import changed
        old = {'README.md':'r', 'sources.lock.json':'l', 'manifest.json':'m',
               'mapping.json':'g', 'examples/surge.conf':'e', 'reka/A.yaml':'a'}
        self.assertFalse(changed(old, {**old, 'README.md':'new', 'sources.lock.json':'new'}, {}))
        for path in ('manifest.json','mapping.json','examples/surge.conf','reka/A.yaml'):
            new = {**old, path:'new'}
            with self.assertRaises(ValueError):
                changed(old, new, {})
            self.assertTrue(changed(old, new, {'event':'changed'}))

    def test_old_lock(self):
        write('previous/sources.lock.json', {'test': True})
        c.execute('prepare', '')
        self.assertEqual(c.load('sources.lock.json'), {'test': True})
        with self.assertRaises(ValueError):
            c.execute('verify', '')
