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


def combined(total):
    # 골프존 공식 합산 랭킹 그대로 (세 코스를 모두 친 선수만, 보정치·다라운드 보정 포함)
    return [{'nick': x['nick'], 'rank': x['rank'], 'total': x['final'], 'played': 3} for x in sorted(total or [], key=lambda x: x['rank'])]


def nearest(records):
    # 코스별 니어리스트 1위
    return {x['course']: x for x in records or [] if x['type'] == '니어리스트' and int(x['rank']) == 1}


# 갱신 전 데이터(직전 갱신 결과)를 먼저 읽어 둔다
old_total, old_event, old_records = load('total'), load('event'), load('records')

r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'refresh_golfzon.py'), DATA], capture_output=True, text=True, encoding='utf-8')
print(r.stdout.strip()); print(r.stderr.strip(), file=sys.stderr)
if r.returncode != 0 or not r.stdout.startswith('OK'):
    sys.exit('refresh failed; index.html not changed')

d = {n: load(n) for n in ['event', 'rounds', 'holes', 'records', 'nasmo', 'total']}

# 직전 갱신 대비 변동(합산 톱5 순위, 코스별 니어리스트 1위) 기록
changes = load('changes', [])
ev = {'at': d['event'][0]['updated'], 'since': (old_event or [{}])[0].get('updated', ''), 'moves': [], 'out': [], 'near': []}
if old_total is not None:
    before, after = combined(old_total), combined(d['total'])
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
# 등급 이력: 선수별 (라운드 날짜, 그 라운드 당시 등급)을 누적. 최신 등급이 바뀌면 변동으로 기록
grades = load('grades', {})
latest = lambda L: sorted(L)[-1][1] if L else None
before_g = {k: latest(v) for k, v in grades.items()}
for row in d['rounds']:
    if row.get('grade') and row.get('date'):
        L = grades.setdefault(row['nick'], [])
        if [row['date'], row['grade']] not in L:
            L.append([row['date'], row['grade']]); L.sort()
ev['grade'] = [{'nick': k, 'from': before_g[k], 'to': latest(v), 'date': sorted(v)[-1][0]}
               for k, v in sorted(grades.items()) if before_g.get(k) and latest(v) != before_g[k]]
json.dump(grades, open(os.path.join(DATA, 'grades.json'), 'w', encoding='utf-8'), ensure_ascii=False)
d['grades'] = grades
if ev['moves'] or ev['near'] or ev.get('hio') or ev['grade']:
    changes = (changes + [ev])[-20:]
    print('changes: top%d %s, nearest %d, holeinone %d, grade %d' % (TOP, 'yes' if ev['moves'] else 'no', len(ev['near']), len(ev.get('hio', [])), len(ev['grade'])))
json.dump(changes, open(os.path.join(DATA, 'changes.json'), 'w', encoding='utf-8'), ensure_ascii=False)
d['changes'] = changes

s = json.dumps(d, ensure_ascii=False).replace('</', '<' + chr(92) + '/')
body = open(os.path.join(ROOT, 'scripts', 'template.html'), encoding='utf-8').read().replace('/*DATA*/', s)
head = '<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n</head>\n<body>\n'
open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(head + body + '\n</body>\n</html>\n')
print('built index.html')
