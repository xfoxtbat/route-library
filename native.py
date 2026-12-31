"""在构建目录执行 python3 native.py 生成并回读，--check 只读复验。

Reka 用 classical / yaml。IP-CIDR 同时接受 IPv4 和 IPv6，IP-CIDR6 是别名。
导出时统一为 IP-CIDR，保留地址和前缀长度，回读时用地址族恢复原类型。
Reka、Mihomo、Surge 的 IP 表在引用端加 no-resolve，Egern 写入集合根键。
Egern DNS 列表只写 DOMAIN 和 DOMAIN-SUFFIX 条件，供 Forward 引用测试。
"""
import argparse
import hashlib
import ipaddress
import json
import re
from collections import Counter
from pathlib import Path

import yaml

GROUPS = tuple('''Apple AppleAI AppleLocal AppleNews AppleTV China ChinaAI ChinaApps
ChinaMedia Claude Copilot Discord Disney Docker Emby Gemini GitHub Global Google
GoogleCN GooglePriority Local Meta Microsoft MicrosoftLocal MicrosoftPriority
Netflix OneDrive OpenAI OtherAI Overseas PayPal PikPak Reddit Riot Speedtest
Spotify Steam Telegram TelegramIP Tesla TestFlight TikTok WeChat Wise X YouTube'''.split())
DOMAINS = {'DOMAIN': 'domain_set', 'DOMAIN-SUFFIX': 'domain_suffix_set'}
NETWORKS = {'IP-CIDR': 'ip_cidr_set', 'IP-CIDR6': 'ip_cidr6_set'}
LABEL = re.compile(r'[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?')
LOADER = getattr(yaml, 'CSafeLoader', yaml.SafeLoader)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'JSON 字段重复')
    return obj


def regular(path):
    require(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1,
            f'缺失或非独立文件 {path}')
    return path


def read_json(name):
    obj = json.loads(regular(Path(name)).read_bytes(), object_pairs_hook=unique)
    require(isinstance(obj, dict), name)
    return obj


def variants(name):
    yield f'surge/{name}.list', 'Surge', 'classical'
    yield f'mihomo/{name}.yaml', 'Mihomo', 'classical'
    yield f'mihomo/classical/{name}.yaml', 'Mihomo', 'classical'
    yield f'reka/{name}.yaml', 'Reka', 'classical'
    yield f'egern/rules/{name}.yaml', 'Egern', 'rule_set'
    if name == 'TelegramIP':
        yield f'mihomo/ipcidr/{name}.yaml', 'Mihomo', 'ipcidr'
    else:
        yield f'mihomo/domain/{name}.yaml', 'Mihomo', 'domain'
        yield f'egern/dns/{name}.list', 'Egern', 'proxy_rule_set'


def resource_paths():
    return sorted(p for name in GROUPS for p, _, _ in variants(name))


def inventory(check):
    # 只沿固定白名单下行。清单里的路径从不用于文件操作。
    files = set(map(Path, resource_paths()))
    dirs = {parent for p in files for parent in p.parents} - {Path('.')}
    for d in sorted(dirs, key=lambda x: len(x.parts)):
        require(not d.is_symlink(), f'目录链接 {d}')
        if not d.exists() and not check:
            continue
        require(d.is_dir(), f'缺少目录 {d}')
        for p in d.iterdir():
            if p not in dirs:
                require(p in files, f'未声明路径 {p}')
                regular(p)
    m = Path('manifest.json')
    if check or m.exists() or m.is_symlink():
        regular(m)


def source(name, count):
    path = regular(Path('surge', name + '.list'))
    lines = path.read_bytes().decode('utf-8').split('\n')
    require(lines.pop() == '' and len(lines) == count > 0, f'行数或换行错误 {path}')
    rows = []
    for i, line in enumerate(lines, 1):
        where = f'{path}:{i}'
        kind, _, value = line.partition(',')
        if name == 'TelegramIP':
            net = ipaddress.ip_network(value)
            require(str(net) == value and '%' not in value and kind == (
                'IP-CIDR' if net.version == 4 else 'IP-CIDR6'), where)
        else:
            require(kind in DOMAINS and 1 <= len(value) <= 253
                    and not re.fullmatch('[0-9.]+', value)
                    and all(LABEL.fullmatch(x) for x in value.split('.')), where)
        row = (kind, value)
        require(not rows or rows[-1] < row, f'重复或顺序错误 {where}')
        rows.append(row)
    return rows


def inputs():
    mapping = read_json('mapping.json')
    report = read_json('report.json')
    counts = report.get('counts')
    require(isinstance(counts, dict) and set(counts) == set(mapping) == set(GROUPS)
            and all(isinstance(x, str) and x.strip() for x in mapping.values()), '分组不符')
    require(all(type(n) is int and n > 0 for n in counts.values())
            and type(report.get('sets')) is int and report['sets'] == len(GROUPS)
            and type(report.get('total')) is int and report['total'] == sum(counts.values()),
            '统计不符')
    return counts


def section(key, values):
    # 输入已限定为 ASCII 域名和规范 CIDR，双引号避免 YAML 隐式类型转换。
    return key + ':\n' + ''.join(f'  - "{v}"\n' for v in values)


def render(rows, client, behavior):
    if behavior == 'rule_set':
        parts = ['no_resolve: true\n'] if rows[0][0] in NETWORKS else []
        for kind, key in {**DOMAINS, **NETWORKS}.items():
            items = [v for k, v in rows if k == kind]
            if items:
                parts.append(section(key, items))
        return ''.join(parts).encode()
    if behavior == 'ipcidr':
        values = (v for _, v in rows)
    elif behavior == 'domain':
        values = (v if k == 'DOMAIN' else '+.' + v for k, v in rows)
    else:
        values = (('IP-CIDR' if client == 'Reka' and k == 'IP-CIDR6' else k) + ',' + v
                  for k, v in rows)
        if client == 'Surge' or behavior == 'proxy_rule_set':
            return ('\n'.join(values) + '\n').encode()
    return section('payload', values).encode()


def network(value):
    return ('IP-CIDR6' if ipaddress.ip_network(value).version == 6 else 'IP-CIDR', value)


def decode(data, client, behavior, ip):
    if client == 'Surge' or behavior == 'proxy_rule_set':
        values = data.decode().splitlines()
    else:
        obj = yaml.load(data, Loader=LOADER)
        require(isinstance(obj, dict) and obj, 'YAML 根必须是非空映射')
        if behavior == 'rule_set':
            keys = {v: k for k, v in (NETWORKS if ip else DOMAINS).items()}
            if ip:
                require(obj.pop('no_resolve', None) is True, '缺少 no_resolve')
            require(obj and obj.keys() <= keys.keys(), 'Egern 集合键错误')
            for key, items in obj.items():
                require(isinstance(items, list) and items, key)
                for item in items:
                    require(isinstance(item, str), key)
                    yield keys[key], item
            return
        require(set(obj) == {'payload'}, '缺少 payload 或存在其他键')
        values = obj['payload']
    require(isinstance(values, list) and values, '空表或格式错误')
    for value in values:
        require(isinstance(value, str), '条目必须是字符串')
        if behavior == 'domain':
            yield ('DOMAIN-SUFFIX', value[2:]) if value.startswith('+.') else ('DOMAIN', value)
        elif behavior == 'ipcidr':
            yield network(value)
        else:
            kind, arg = value.split(',')
            if client == 'Reka' and kind == 'IP-CIDR':
                yield network(arg)
            else:
                require(client != 'Reka' or kind != 'IP-CIDR6', '未归一化的 IPv6')
                yield kind, arg


def verify(data, rows, client, behavior, path):
    ip = rows[0][0] in NETWORKS
    try:
        it = decode(data, client, behavior, ip)
        for idx, row in enumerate(rows, 1):
            require(next(it, None) == row, f'第 {idx} 条不符')
        require(next(it, None) is None, '多余条目')
    except (ValueError, yaml.YAMLError) as error:
        raise ValueError(f'{path} {error}') from error


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def convert(name, count, check):
    rows = source(name, count)
    kinds = dict(Counter(k for k, _ in rows))
    ip = rows[0][0] in NETWORKS
    for relative, client, behavior in variants(name):
        path = Path(relative)
        expected = render(rows, client, behavior)
        if not check and client != 'Surge':
            write(path, expected)
        data = regular(path).read_bytes()
        # 先限定规范字节，拒绝重复键、别名、多文档及任何非规范表示，再实际解析。
        require(data == expected, f'资源内容不符 {relative}')
        verify(data, rows, client, behavior, relative)
        yield dict(group=name, path=relative, client=client, behavior=behavior,
                   format='yaml' if path.suffix == '.yaml' else 'text', count=count,
                   semantics=kinds, no_resolve=ip,
                   no_resolve_at=('root' if client == 'Egern' else 'reference') if ip else None,
                   sha256=hashlib.sha256(data).hexdigest())


def run(check=False):
    counts = inputs()
    inventory(check)
    if not check:
        # 先检查全部源表，避免因末尾的坏表而覆盖部分已有资源。
        for name in GROUPS:
            source(name, counts[name])
    resources = [entry for name in GROUPS for entry in convert(name, counts[name], check)]
    manifest = dict(schema=1, sets=len(counts), total=sum(counts.values()),
                    resources=sorted(resources, key=lambda x: x['path']))
    encoded = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
    path = Path('manifest.json')
    if not check:
        write(path, encoded)
        inventory(True)
    require(read_json('manifest.json') == manifest and path.read_bytes() == encoded,
            'manifest.json 与实际资源不一致')
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='只读检查全部资源')
    try:
        result = run(parser.parse_args().check)
    except (ValueError, OSError, yaml.YAMLError) as exc:
        parser.exit(1, f'native: {exc}\n')
    print('PASS', result['sets'], 'sets', result['total'], 'rules', len(result['resources']), 'resources')
