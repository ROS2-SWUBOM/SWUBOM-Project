import json, os, random
from collections import Counter

SEED = 42
N = 25
USED = {'djanga', 'aiohttp-proxies', 'colorslib', 'aryi',
        'importantpackage', 'fakessh', 'bs4tools', 'aiotoolbox'}

rows, seen = [], set()
for line in open(os.path.expanduser('~/bkc/package_index.jsonl')):
    d = json.loads(line)
    purl = d['purl']['value'] or ''
    if not purl.startswith('pkg:pypi'):
        continue
    if d['objective']['status'] != 'manually set':
        continue
    name = purl.split('/')[1].split('@')[0]
    if name in USED or name in seen:
        continue
    ver = purl.split('@')[1]
    if not os.path.isdir(os.path.expanduser('~/bkc/samples/pypi/%s/%s' % (name, ver))):
        continue
    seen.add(name)
    rows.append((name, ver, d))

rows.sort(key=lambda r: r[0])
random.Random(SEED).shuffle(rows)
picked = rows[:N]

print('후보 풀 %d -> 선정 %d (seed=%d)' % (len(rows), len(picked), SEED))
print('')
for f in ['trigger', 'obfuscated', 'conditional', 'injectionComponent']:
    c = Counter(str(d[f]['value']) for _, _, d in picked)
    print('  %-20s %s' % (f, dict(c)))
print('')
for i, (n, v, _) in enumerate(picked, 1):
    print('  %2d. %s@%s' % (i, n, v))

out = {
    'seed': SEED,
    'pool_size': len(rows),
    'selected': N,
    'excluded_round1': sorted(USED),
    'packages': [{'name': n, 'version': v} for n, v, _ in picked],
}
with open('experiments/bkc_holdout/selection.json', 'w') as fp:
    json.dump(out, fp, indent=2, ensure_ascii=False)
print('')
print('저장: experiments/bkc_holdout/selection.json')
