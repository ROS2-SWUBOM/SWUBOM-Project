"""홀드아웃 정답 시트 생성.

정답은 BKC 메타데이터(objective / trigger / obfuscated)만으로 결정한다.
실제 소스 코드를 열어보고 조정하지 않는다 — 조정하는 순간 해당 표본은
튜닝에 사용된 것이 되어 독립 측정 수치로 쓸 수 없다.
"""
import json, os
from collections import Counter

SEL = json.load(open('experiments/bkc_holdout/selection.json'))
ROOT = os.path.expanduser('~/bkc_work/holdout')
IDX = os.path.expanduser('~/bkc/package_index.jsonl')

meta = {}
for line in open(IDX):
    d = json.loads(line)
    purl = d['purl']['value'] or ''
    if not purl.startswith('pkg:pypi'):
        continue
    key = purl.split('/')[1]
    meta[key] = d

NET = {'data exfiltration', 'dropper', 'dropper/loader', 'botnet', 'backdoor'}
SUB = {'dropper', 'dropper/loader', 'backdoor', 'denial of service'}


def expected(d):
    ids = set()
    obj = d['objective']['value'] or []
    if isinstance(obj, str):
        obj = [obj]
    if any(o in NET for o in obj):
        ids.add('suspicious_network_behavior')
    if any(o in SUB for o in obj):
        ids.add('suspicious_subprocess_behavior')
    if d['trigger']['value'] == 'install':
        ids.add('suspicious_subprocess_behavior')
    if d['obfuscated']['value'] is True:
        ids.add('suspicious_obfuscation_behavior')
    return sorted(ids)


fixtures = []
missing = []
for p in SEL['packages']:
    key = '%s@%s' % (p['name'], p['version'])
    d = meta.get(key)
    if d is None:
        missing.append(key)
        continue
    sample_dir = os.path.join(ROOT, '%s-%s' % (p['name'], p['version']))
    pys = sorted(str(os.path.abspath(os.path.join(r, f)))
                 for r, _, fs in os.walk(sample_dir)
                 for f in fs if f.endswith('.py'))
    fixtures.append({
        'name': 'hd_%s' % p['name'].replace('-', '_'),
        'python_files': pys,
        'expected_finding_ids': expected(d),
        'scoring_class': 'malicious',
        'bkc_metadata': {
            'purl': d['purl']['value'],
            'objective': d['objective']['value'],
            'trigger': d['trigger']['value'],
            'obfuscated': d['obfuscated']['value'],
            'conditional': d['conditional']['value'],
            'typo_target': d['typoTarget']['value'],
            'malicious_location': d['locationOfMaliciousSnippet']['value'],
        },
    })

out = {
    'note': ('정답은 BKC 메타데이터만으로 결정했으며 소스 코드 확인 후 '
             '조정하지 않았다. 규칙 동결 상태에서 1회 측정한다.'),
    'seed': SEL['seed'],
    'fixtures': fixtures,
}
with open('experiments/bkc_holdout/ground_truth.json', 'w') as fp:
    json.dump(out, fp, indent=2, ensure_ascii=False)

print('생성 %d종 (메타 없음 %d)' % (len(fixtures), len(missing)))
if missing:
    print('  누락:', missing)
print('.py 총 %d개' % sum(len(f['python_files']) for f in fixtures))
print('')
c = Counter(tuple(f['expected_finding_ids']) for f in fixtures)
for k, v in c.most_common():
    print('  %2d  %s' % (v, ', '.join(k) or '(none)'))
print('')
n0 = [f['name'] for f in fixtures if not f['python_files']]
if n0:
    print('.py 0개:', n0)
