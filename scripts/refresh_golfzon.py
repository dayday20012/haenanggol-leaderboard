import json, os, sys, urllib.request, datetime
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
WTM, TR = 1337296, 1337616
TS = {'A': 2671177, 'B': 2671178, 'C': 2671179}
CN = {'A': '해내다 CC 스카이/마운틴', 'B': '로드힐스 힐스/로드', 'C': '마이다스밸리 청평'}
B = 'https://fairway.golfzon.com/v1/tournament/'

def get(path):
    req = urllib.request.Request(B + path, headers={'Origin': 'https://www.golfzon.com', 'Referer': 'https://www.golfzon.com/', 'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read().decode('utf-8'))
    if d.get('status') != 200:
        raise SystemExit('API error ' + path + ' ' + str(d.get('message')))
    return d

summ = get(f'info/{WTM}/summary')['data']
rows, holes, rec = [], [], []
for c, ts in TS.items():
    for r in get(f'rank/stroke/course/{ts}?page=1&rows=200&orderType=1&gender=&trCode={TR}&tsCode={ts}')['data']:
        sc = get(f"scorecard/{r['pgCode']}/{r['userNo']}")['data']
        i, h = sc['scorecardInfo'], sc['scorecardHole']
        rev = r['gradeRevision'] + r['systemRevision'] + r['genderRevision']
        par = sum(x['basicPar'] for x in h)
        rows.append({'course': c, 'rank': r['rank'], 'nick': r['userNickname'], 'grade': r['grade'], 'rounds': r['roundCount'],
                     'raw': r['score'], 'grev': r['gradeRevision'], 'rev': rev, 'final': r['score'] + rev,
                     'avgD': i['avgDistance'], 'maxD': i['maxDistance'], 'fw': i['onFairway'], 'gir': i['onGreen'], 'putt': i['avgPutting'],
                     'birdie': sum(1 for x in h if x['score'] == -1), 'eagle': sum(1 for x in h if x['score'] <= -2),
                     'bogey': sum(1 for x in h if x['score'] >= 1), 'mull': sum(x['mulligan'] for x in h),
                     'course_name': CN[c], 'date': i['gameDate'][:16].replace('T', ' '), 'par': par, 'strokes': par + r['score'],
                     'outlier': 1 if r['score'] >= 40 else 0})
        for x in h:
            holes.append({'course': c, 'hole': x['holeNo'], 'par': x['basicPar'], 'nick': r['userNickname'], 'score': x['score']})
    for typ, lab in [(1, '롱기스트'), (2, '니어리스트')]:
        d = get(f'rank/distance/{ts}/{typ}?page=1&rows=20&trCode={TR}&tsCode={ts}')['data'] or {}
        for x in (d.get('ranks') or [])[:3]:
            rec.append({'type': lab, 'course': c, 'where': f"{d['courseName']} {d['holeNo']}H", 'rank': x['rank'], 'nick': x['userNickname'],
                        'value': round(x['distance'], 2), 'unit': 'm', 'date': x['recordDate'][:16].replace('T', ' ')})
    for x in (get(f'rank/multiple-record/{ts}/course/best?page=1&rows=20&trCode={TR}&tsCode={ts}')['data'] or [])[:3]:
        rec.append({'type': '다버디', 'course': c, 'where': '한 라운드', 'rank': x['rank'], 'nick': x['userNickname'], 'value': x['recordCount'], 'unit': '개', 'date': ''})
    for x in (get(f'rank/holeinone/course/{ts}?page=1&rows=50&trCode={TR}&tsCode={ts}').get('data') or []):
        if isinstance(x, dict) and 'holeNo' in x:
            rec.append({'type': '홀인원', 'course': c, 'where': f"{x['holeNo']}번 홀", 'rank': 1, 'nick': x['userNickname'], 'value': x['holeNo'], 'unit': '번 홀', 'date': x['holeinoneDate'][:16].replace('T', ' ')})

now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
ev = [{'name': summ['wtmName'].strip(), 'start': summ['wtmTimeStart'][:10], 'end': summ['wtmTimeEnd'][:10], 'rounds': summ['roundCount'],
       'players': summ['joinCount'], 'hio': summ['holeinoneCount'], 'venue': '우동 센텀 SM24', 'difficulty': 3, 'mulligan': 2, 'concede_m': 1.5,
       'wtm_code': WTM, 'updated': now.strftime('%Y-%m-%d %H:%M')}]
if not rows:
    raise SystemExit('no ranking rows returned; not writing files')
for n, d in [('event', ev), ('rounds', rows), ('holes', holes), ('records', rec)]:
    with open(os.path.join(OUT, n + '.json'), 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
print('OK', now.isoformat(timespec='minutes'), 'rounds', len(rows), 'holes', len(holes), 'records', len(rec), 'event_rounds', summ['roundCount'])
