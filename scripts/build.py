# 골프존 데이터를 새로 받아 index.html을 다시 만든다. 사용법: python -I scripts/build.py
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
TOP = 5


def load(n, default=None):
    try:
        return json.load(open(os.path.join(DATA, n + '.json'), encoding='utf-8'))
    except Exception:
        return default


def combined(rounds):
    # 페이지의 합산 예상 순위와 같은 규칙: 친 코스 수 많은 순, 같으면 합계 낮은 순
    # 다라운드 보정: 세 코스 라운드 합계 10R -1 · 20R -2 · 30R 이상 -5
    m, n = {}, {}
    for r in rounds:
        m.setdefault(r['nick'], {})[r['course']] = r['final']
        n[r['nick']] = n.get(r['nick'], 0) + int(r['rounds'])
    bonus = lambda k: -5 if n[k] >= 30 else -2 if n[k] >= 20 else -1 if n[k] >= 10 else 0
    rows = [{'nick': k, 'played': len(v), 'total': sum(v.values()) + bonus(k)} for k, v in m.items()]
    rows.sort(key=lambda p: (-p['played'], p['total']))
    for i, p in enumerate(rows):
        p['rank'] = i + 1
    return rows


def nearest(records):
    # 코스별 니어리스트 1위
    return {x['course']: x for x in records or [] if x['type'] == '니어리스트' and int(x['rank']) == 1}


# 갱신 전 데이터(직전 갱신 결과)를 먼저 읽어 둔다
old_rounds, old_event, old_records = load('rounds'), load('event'), load('records')

r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'refresh_golfzon.py'), DATA], capture_output=True, text=True, encoding='utf-8')
print(r.stdout.strip()); print(r.stderr.strip(), file=sys.stderr)
if r.returncode != 0 or not r.stdout.startswith('OK'):
    sys.exit('refresh failed; index.html not changed')

d = {n: load(n) for n in ['event', 'rounds', 'holes', 'records', 'nasmo']}

# 직전 갱신 대비 변동(합산 톱5 순위, 코스별 니어리스트 1위) 기록
changes = load('changes', [])
ev = {'at': d['event'][0]['updated'], 'since': (old_event or [{}])[0].get('updated', ''), 'moves': [], 'out': [], 'near': []}
if old_rounds:
    before, after = combined(old_rounds), combined(d['rounds'])
    if [p['nick'] for p in before[:TOP]] != [p['nick'] for p in after[:TOP]]:
        ob = {p['nick']: p['rank'] for p in before}
        na = {p['nick']: p['rank'] for p in after}
        ev['moves'] = [{'nick': p['nick'], 'from': ob.get(p['nick']), 'to': p['rank'], 'total': p['total'], 'played': p['played']} for p in after[:TOP]]
        ev['out'] = [{'nick': p['nick'], 'from': p['rank'], 'to': na.get(p['nick'])} for p in before[:TOP] if p['nick'] not in {q['nick'] for q in after[:TOP]}]
if old_records is not None:
    nb, nn = nearest(old_records), nearest(d['records'])
    for c in sorted(nn):
        o, n = nb.get(c), nn[c]
        if not o or o['nick'] != n['nick'] or o['value'] != n['value']:
            ev['near'].append({'course': c, 'where': n['where'], 'nick': n['nick'], 'value': n['value'],
                               'prevNick': o['nick'] if o else None, 'prevValue': o['value'] if o else None})
    # 새로 나온 홀인원
    hk = lambda x: (x['course'], x['nick'], x['where'], x['date'])
    seen = {hk(x) for x in old_records if x['type'] == '홀인원'}
    ev['hio'] = [{'course': x['course'], 'nick': x['nick'], 'where': x['where'], 'date': x['date']}
                 for x in d['records'] if x['type'] == '홀인원' and hk(x) not in seen]
if ev['moves'] or ev['near'] or ev.get('hio'):
    changes = (changes + [ev])[-20:]
    print('changes: top%d %s, nearest %d, holeinone %d' % (TOP, 'yes' if ev['moves'] else 'no', len(ev['near']), len(ev.get('hio', []))))
json.dump(changes, open(os.path.join(DATA, 'changes.json'), 'w', encoding='utf-8'), ensure_ascii=False)
d['changes'] = changes

s = json.dumps(d, ensure_ascii=False).replace('</', '<' + chr(92) + '/')
body = open(os.path.join(ROOT, 'scripts', 'template.html'), encoding='utf-8').read().replace('/*DATA*/', s)
head = '<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n</head>\n<body>\n'
open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(head + body + '\n</body>\n</html>\n')
print('built index.html')
