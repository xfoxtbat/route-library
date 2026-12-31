"""Advisory review order for full-delta-v1. No decision or release authority.

Call generate() after inspection. Use inspect_tree(root) for read-only replay.
Proofs identify one retained DOMAIN-SUFFIX by its one-based line in the
rule event's group in each tree. Counts partition events. The independent
proofs map includes priority events, even removals. No names are copied.
"""
import hashlib
import json
import re
import tempfile
from collections import defaultdict
from pathlib import Path

TIERS = ('priority', 'covered', 'standard')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), 'duplicate JSON key')
    return data


def read(path):
    require(path.is_file() and not path.is_symlink() and not path.parent.is_symlink(),
            'missing or linked input')
    return path.read_bytes()


def load(path):
    return json.loads(read(path), object_pairs_hook=unique)


def parents(host):
    """Include the host itself, then remove exactly one label per step."""
    while host:
        yield host
        host = host.partition('.')[2]


class Tables:
    def __init__(self, root, hashes):
        require(not root.is_symlink(), 'linked tree')
        self.mode = load(root / 'mapping.json')
        lines = read(root / 'examples/surge.conf').decode().splitlines()
        rules = [line.split(',') for line in lines if line.startswith('RULE-SET,https://')]
        self.order = [Path(rule[1]).stem for rule in rules]
        require(self.order and set(self.order) == set(self.mode) and len(self.order) == len(self.mode)
                and all(re.fullmatch('[A-Za-z0-9_-]+', g) for g in self.order)
                and all(len(rule) >= 3 and rule[2] == self.mode[g]
                        for g, rule in zip(self.order, rules)), 'invalid group inventory')
        names = {f'surge/{g}.list' for g in self.order}
        require(names == {k for k in hashes if k.startswith('surge/')} ==
                {'surge/' + p.name for p in (root / 'surge').iterdir()}, 'table set mismatch')
        self.rank = {g: i for i, g in enumerate(self.order)}
        self.rows = {}
        self.exact, self.suffix = defaultdict(dict), defaultdict(dict)
        for group in self.order:
            name = f'surge/{group}.list'
            data = read(root / name)
            require(hashes.get(name) == hashlib.sha256(data).hexdigest(), 'table hash mismatch')
            rows = data.decode().splitlines()
            self.rows[group] = set(rows)
            require(len(self.rows[group]) == len(rows), 'duplicate table entry')
            for number, row in enumerate(rows, 1):
                kind, host = row.split(',')
                if kind in ('IP-CIDR', 'IP-CIDR6'):
                    require(group == 'TelegramIP', 'unexpected network rule')
                    continue
                require(kind in ('DOMAIN', 'DOMAIN-SUFFIX') and all(host.split('.')),
                        'invalid domain rule')
                target = self.exact if kind == 'DOMAIN' else self.suffix
                target[host][group] = number

    def matches(self, host):
        child = set()
        for label in parents(host):
            child.update(self.suffix.get(label, ()))
        return child.union(self.exact.get(host, ())), child

    def first(self, groups):
        if not groups:
            return ['-', '-']
        group = min(groups, key=self.rank.get)
        return [group, self.mode[group]]


def witness(old, new, group, host):
    for label in parents(host):
        a = old.suffix.get(label, {}).get(group)
        b = new.suffix.get(label, {}).get(group)
        if a and b:
            return {'oldLine': a, 'newLine': b}
    return None


def classify(delta, old, new):
    """Rebuild gate.items from the tables, including default child boundaries."""
    require(set(old.order) == set(new.order), 'group set changed')
    expected, reasons, proofs = {}, {}, {}
    suffix_edits, exact_edits = defaultdict(list), defaultdict(list)

    def add(item, *flags):
        key = digest(item)
        require(key not in expected, 'duplicate event')
        expected[key] = item
        reasons[key] = set(flags)
        return key

    if old.order != new.order:
        add(['priority', old.order, new.order], 'order_change')
    for g in old.order:
        if old.mode[g] != new.mode[g]:
            add(['mapping', g, old.mode[g], new.mode[g]], 'mapping_change')
        a, b = old.rows[g], new.rows[g]
        for action, edits in [('added', b - a), ('removed', a - b)]:
            for row in sorted(edits):
                key = add(['rule', g, action, row])
                kind, host = row.split(',')
                if action == 'removed':
                    reasons[key].add('removal')
                if kind in ('IP-CIDR', 'IP-CIDR6'):
                    reasons[key].add('network_change')
                    continue
                proof = witness(old, new, g, host)
                if proof:
                    proofs[key] = proof
                edits_by_host = exact_edits if kind == 'DOMAIN' else suffix_edits
                edits_by_host[host].append((key, g))

    # A suffix also affects more specific named boundaries below it. Scan
    # both trees, including competitors that disappear from the new table.
    labels = old.exact.keys() | old.suffix.keys() | new.exact.keys() | new.suffix.keys()
    for host in labels:
        affected = [edit for label in parents(host) for edit in suffix_edits.get(label, ())]
        for child, (before, after) in enumerate(zip(old.matches(host), new.matches(host))):
            first, last = old.first(before), new.first(after)
            flags = set()
            if first != last:
                flags.add('first_match_change')
                if first[1] != last[1]:
                    flags.add('policy_change')
                kind = ('derived' if child and host not in old.suffix and host not in new.suffix
                        else 'changes')
                add([kind, ('*.' if child else '') + host, first, last], *flags)
            edits = affected if child else affected + exact_edits.get(host, [])
            if not edits:
                continue
            for tree, groups in ((old, before), (new, after)):
                if len({tree.mode[group] == 'DIRECT' for group in groups}) > 1:
                    flags.add('mixed_policy')
            groups = before | after
            for key, group in edits:
                reasons[key].update(flags)
                if groups - {group}:
                    reasons[key].add('cross_group')

    require(expected == delta['items'], 'incomplete or foreign event set')
    tiers = {}
    for key in sorted(expected):
        flags = reasons[key]
        if flags:
            tiers[key] = 'priority'
        elif key in proofs:
            tiers[key] = 'covered'
        else:
            tiers[key] = 'standard'
        if expected[key][0] == 'rule':
            flags.add('retained_suffix' if key in proofs else 'no_retained_suffix')
        reasons[key] = sorted(flags)
    counts = {tier: sum(t == tier for t in tiers.values()) for tier in TIERS}
    require(tiers.keys() == reasons.keys() == delta['items'].keys() and
            proofs.keys() <= tiers.keys() and sum(counts.values()) == len(tiers),
            'incomplete classification')
    return dict(request=delta['request'], tiers=tiers, counts=counts, proofs=proofs, reasons=reasons)


def inspect_tree(root):
    root = Path(root)
    delta = load(root / 'audit/delta.json')
    body = {k: v for k, v in delta.items() if k != 'request'}
    require(set(body) == {'policy', 'baseline', 'sourceLock', 'manifest', 'items'} and
            body['policy'] == 'full-delta-v1' and digest(body) == delta.get('request'),
            'invalid delta request')
    status = load(root / 'status.json')
    require(status['request'] == delta['request'] and status['items'] == len(body['items']),
            'inspection mismatch')
    for field, name in [('sourceLock', 'sources.lock.json'), ('manifest', 'manifest.json')]:
        require(body[field] == hashlib.sha256(read(root / name)).hexdigest(), 'input mismatch')
    previous = root / 'previous'
    snapshot = load(previous / 'snapshot.json')
    require(digest(snapshot) == body['baseline'], 'baseline mismatch')
    for name in ('mapping.json', 'examples/surge.conf'):
        require(snapshot.get(name) == hashlib.sha256(read(previous / name)).hexdigest(),
                'baseline policy mismatch')
    manifest = load(root / 'manifest.json')
    hashes = unique([(row['path'], row['sha256']) for row in manifest['resources']])
    old, new = Tables(previous, snapshot), Tables(root, hashes)
    return classify(delta, old, new)


def generate():
    result = inspect_tree(Path('.'))
    target = Path('impact.json')
    require(not target.is_symlink(), 'linked output')
    with tempfile.TemporaryDirectory(dir='.') as directory:
        temp = Path(directory) / target
        temp.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        temp.replace(target)
    return result


if __name__ == '__main__':
    generate()
