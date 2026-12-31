"""离线回归。运行 python3 -m unittest -v test_native。"""
import hashlib
import json
import os
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path

import yaml

import native


class NativeTests(unittest.TestCase):
    def setUp(self):
        work = self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd()))
        self.enterContext(chdir(work))
        Path('surge').mkdir()
        self.domains = ['DOMAIN,example.org', 'DOMAIN,on', 'DOMAIN-SUFFIX,example.org']
        self.ips = ['IP-CIDR,192.0.2.0/24', 'IP-CIDR6,2001:db8::/32']
        self.mapping = dict.fromkeys(native.GROUPS, 'Example')
        self.counts = {}
        for name in self.mapping:
            self.put(name, self.ips if name == 'TelegramIP' else self.domains)
        self.metadata()

    def put(self, name, lines):
        Path('surge', name + '.list').write_text(''.join(s + '\n' for s in lines))
        self.counts[name] = len(lines)

    def metadata(self):
        Path('mapping.json').write_text(json.dumps(self.mapping))
        Path('report.json').write_text(json.dumps(dict(
            counts=self.counts, sets=len(self.counts), total=sum(self.counts.values()))))

    def test_round_trip(self):
        manifest = native.run()
        self.assertEqual(manifest['sets'], 47)
        self.assertEqual(len(manifest['resources']), 328)
        self.assertEqual(len(set(native.resource_paths())), 328)
        for rec in manifest['resources']:
            data = Path(rec['path']).read_bytes()
            self.assertEqual(rec['sha256'], hashlib.sha256(data).hexdigest())
            self.assertEqual(rec['no_resolve'], rec['group'] == 'TelegramIP')
            self.assertEqual(sum(rec['semantics'].values()), rec['count'])
        self.assertEqual(manifest, native.run(True))
        self.assertEqual(manifest, native.run())
        self.assertEqual(Path('egern/dns/AppleAI.list').read_text().splitlines(), self.domains)
        self.assertFalse(Path('egern/dns/TelegramIP.list').exists())
        self.assertFalse(Path('mihomo/domain/TelegramIP.yaml').exists())
        self.assertFalse(Path('mihomo/ipcidr/Apple.yaml').exists())
        for name, expected in {
            'egern/rules/AppleAI': {'domain_set': ['example.org', 'on'],
                                     'domain_suffix_set': ['example.org']},
            'egern/rules/TelegramIP': {'no_resolve': True, 'ip_cidr_set': ['192.0.2.0/24'],
                                       'ip_cidr6_set': ['2001:db8::/32']},
            'mihomo/domain/AppleAI': {'payload': ['example.org', 'on', '+.example.org']},
            'mihomo/ipcidr/TelegramIP': {'payload': ['192.0.2.0/24', '2001:db8::/32']},
            'mihomo/TelegramIP': {'payload': self.ips},
            'mihomo/classical/TelegramIP': {'payload': self.ips},
            'reka/TelegramIP': {'payload': [self.ips[0], 'IP-CIDR,2001:db8::/32']},
            'reka/AppleAI': {'payload': self.domains},
        }.items():
            self.assertEqual(yaml.safe_load(Path(name + '.yaml').read_bytes()), expected)

    def test_growth(self):
        first = native.run()
        self.put('AppleAI', self.domains + ['DOMAIN-SUFFIX,new.example'])
        with self.assertRaises(ValueError):
            native.run(True)
        self.metadata()
        second = native.run()
        self.assertEqual(second['total'], first['total'] + 1)
        changed = [x['group'] for x, y in zip(first['resources'], second['resources']) if x != y]
        self.assertEqual(changed, ['AppleAI'] * 7)

    def test_invalid_source(self):
        for line in ('', 'DOMAIN,1.2.3.4', 'DOMAIN,*.example.org', 'DOMAIN,example.org,Other',
                     'DOMAIN,foo..org', 'DOMAIN-KEYWORD,example', self.ips[0]):
            with self.subTest(line=line), self.assertRaises(ValueError):
                self.put('Apple', [line])
                native.source('Apple', 1)
        for lines in ([], self.domains[::-1], self.domains * 2):
            self.put('Apple', lines)
            with self.assertRaises(ValueError):
                native.source('Apple', len(lines))
        for line in ('IP-CIDR,2001:db8::/32', 'IP-CIDR,192.0.2.1/24',
                     'IP-CIDR6,192.0.2.0/24', 'IP-CIDR6,::/129', self.domains[0]):
            self.put('TelegramIP', [line])
            with self.assertRaises(ValueError):
                native.source('TelegramIP', 1)

    def test_preflight(self):
        native.run()
        path = Path('reka/Apple.yaml')
        before = path.read_bytes()
        self.put('Apple', ['DOMAIN,new.example'])
        self.put('YouTube', ['DOMAIN,invalid..example'])
        self.metadata()
        with self.assertRaises(ValueError):
            native.run()
        self.assertEqual(path.read_bytes(), before)

    def test_bad_content(self):
        native.run()
        path = Path('reka/Apple.yaml')
        original = path.read_bytes()
        for data in (b'', b'payload: []', b'payload: [', b'payload: []\n' + original,
                     original.replace(b'DOMAIN-SUFFIX', b'DOMAIN')):
            path.write_bytes(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                native.run(True)
            self.assertEqual(path.read_bytes(), data)
        path.write_bytes(original)
        Path('egern/dns/Apple.list').write_text(self.ips[0] + '\n')
        with self.assertRaises(ValueError):
            native.run(True)
        Path('egern/dns/Apple.list').unlink()
        with self.assertRaises(ValueError):
            native.run(True)
        self.assertFalse(Path('egern/dns/Apple.list').exists())

    def test_decoder(self):
        rows = [('DOMAIN', 'example.org')]
        for data in (b'payload: []', b'payload: [true]', b'payload: [',
                     b'payload: ["DOMAIN-SUFFIX,example.org"]',
                     b'payload: ["DOMAIN,example.org", "DOMAIN,more.example"]'):
            with self.assertRaises(ValueError):
                native.verify(data, rows, 'Reka', 'classical', 'example')
        with self.assertRaises(ValueError):
            native.verify(b'ip_cidr_set: [192.0.2.0/24]', [('IP-CIDR', '192.0.2.0/24')],
                          'Egern', 'rule_set', 'example')

    def test_names(self):
        self.mapping['../other'] = self.mapping.pop('Apple')
        self.counts['../other'] = self.counts.pop('Apple')
        self.metadata()
        with self.assertRaises(ValueError):
            native.run()
        self.assertFalse(Path('other.yaml').exists())
        Path('mapping.json').write_text('{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, '重复'):
            native.run()

    def test_unexpected(self):
        native.run()
        for loc in ('surge/Other.list', 'reka/.extra', 'egern/dns/TelegramIP.list',
                    'mihomo/classical/Unknown.yaml'):
            Path(loc).touch()
            for check in (True, False):
                with self.assertRaises(ValueError):
                    native.run(check)
            Path(loc).unlink()
        Path('mihomo/new').mkdir()
        with self.assertRaises(ValueError):
            native.run(True)

    def test_manifest(self):
        manifest = native.run()
        path = Path('manifest.json')
        path.unlink()
        with self.assertRaises(ValueError):
            native.run(True)
        entries = manifest['resources']
        for replacement in (entries[1:], entries + [entries[0]],
                            [dict(entries[0], path='../other')] + entries[1:],
                            [dict(entries[0], sha256='0' * 64)] + entries[1:]):
            path.write_text(json.dumps(dict(manifest, resources=replacement),
                                       sort_keys=True, indent=2) + '\n')
            with self.assertRaises(ValueError):
                native.run(True)

    def test_links(self):
        native.run()
        target = Path('sentinel')
        target.write_text('ok')
        path = Path('reka/Apple.yaml')
        path.unlink()
        for link in (os.link, os.symlink):
            link(target.resolve(), path)
            with self.assertRaises(ValueError):
                native.run()
            self.assertEqual(target.read_text(), 'ok')
            path.unlink()
        Path('egern/rules').rename('saved')
        Path('egern/rules').symlink_to('../saved')
        with self.assertRaises(ValueError):
            native.run()


if __name__ == '__main__':
    unittest.main()
