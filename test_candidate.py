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
        env = patch.dict(os.environ, BASE_SHA='b'*40, GITHUB_SHA='c'*40)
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

    def test_old_lock(self):
        write('previous/sources.lock.json', {'test': True})
        c.execute('prepare', '')
        self.assertEqual(c.load('sources.lock.json'), {'test': True})
        with self.assertRaises(ValueError):
            c.execute('verify', '')
