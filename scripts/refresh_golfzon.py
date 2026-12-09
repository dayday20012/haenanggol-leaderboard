import json, os, sys, time, urllib.request, urllib.parse, datetime
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
WTM, TR = 1337296, 1337616
TS = {'A': 2671177, 'B': 2671178, 'C': 2671179}
CN = {'A': '해내다 CC 스카이/마운틴', 'B': '로드힐스 힐스/로드', 'C': '마이다스밸리 청평'}
B = 'https://fairway.golfzon.com/v1/tournament/'
L = 'https://lobby.golfzon.com/v1/dotcom/nasmo/'
CACHE = os.path.join(OUT, 'nasmo_cache.json')
try:
    ncache = json.load(open(CACHE, encoding='utf-8'))
except Exception:
    ncache = {}
nasmo = {}

def raw(url, tries=3):
    req = urllib.request.Request(url, headers={'Origin': 'https://www.golfzon.com', 'Referer': 'https://www.golfzon.com/', 'User-Agent': 'Mozilla/5.0'})
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(2)

def clips(pg, user):
    # 나스모(스윙 영상) 목록. 영상 정보는 바뀌지 않으므로 받은 것은 캐시에 두고 재사용
    seqs = []
    for h in raw(f'{L}tournament/{pg}/{user}') or []:
        for s in (h.get('nasmoSeq'), h.get('tournamentNasmoSeq')):
            if s and str(s) not in seqs:
                seqs.append(str(s))
    out = []
    for s in seqs:
        if s not in ncache:
            try:
                d = raw(L + s)
                ncache[s] = {'h': d['holeNo'], 'club': d.get('clubType') or '', 'carry': round(d.get('carry') or 0),
                             'img': d['imagePath'], 'mov': d['moviePath'], 't': d.get('createAt') or 0}
            except Exception:
                continue
        out.append(ncache[s])
    return sorted(out, key=lambda c: (c['h'], c['t']))

def get(path):
    d = raw(B + path)   # 일시적인 연결 오류는 raw()에서 최대 3번 재시도
    if d.get('status') != 200:
        raise SystemExit('API error ' + path + ' ' + str(d.get('message')))
    return d

summ = get(f'info/{WTM}/summary')['data']
rows, holes, rec, shot_jobs = [], [], [], []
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
        if i.get('userId'):
            shot_jobs.append((c, r['userNickname'], str(r['pgCode']), i['userId'], {x['holeNo']: x['basicPar'] for x in h}))
        try:
            nasmo[c + '|' + r['userNickname']] = clips(r['pgCode'], r['userNo'])
        except Exception as e:
            print('nasmo skip', c, e, file=sys.stderr)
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

# ---------- 공식 합산 랭킹 (세 코스를 모두 친 선수만 집계됨) ----------
total = []
for x in get(f'rank/stroke/total/{TR}?page=1&rows=500&orderType=1&gender=&trCode={TR}')['data'] or []:
    sc3 = [int(v) for v in str(x.get('scores') or '').split(',') if v.strip().lstrip('-').isdigit()]
    rev = x['gradeRevision'] + x['systemRevision'] + x['genderRevision']
    rr = x.get('roundCountRevision') or 0
    total.append({'rank': x['rank'], 'tie': x.get('tieCount') or 1, 'nick': x['userNickname'], 'rounds': x['roundCount'],
                  'scores': sc3, 'raw': x['score'], 'rev': rev, 'rrev': rr, 'final': x['score'] + rev + rr})

# ---------- 샷 기록 (샷맵용) ----------
# 끝난 라운드(pgCode)의 샷 기록은 바뀌지 않으므로 라운드 단위로 캐시. 아이디는 조회에만 쓰고 저장하지 않음
SL = 'https://lobby.golfzon.com/v1/dotcom/scorecard/score/target/'
SCACHE = os.path.join(OUT, 'shots_cache.json')
try:
    scache = json.load(open(SCACHE, encoding='utf-8'))
except Exception:
    scache = {}

def hole_shots(pg, uid, hn):
    L_ = raw(f'{SL}{pg}/course/{urllib.parse.quote(uid)}/record/{hn}/list') or []
    if not L_:
        return {'s': []}
    a = L_[0]
    return {'t': [round(a['teeX'], 2), round(a['teeY'], 2)], 'p': [round(a['holeX'], 2), round(a['holeY'], 2)], 'img': a.get('yardageImage') or '',
            's': [[s['ground'], round(float(s['distance']), 1), round(s['x'], 2), round(s['y'], 2)] for s in L_]}

def round_shots(job):
    c, nick, pg, uid, pars = job
    have = scache.get(pg) or {}
    for hn in pars:
        if str(hn) not in have:
            try:
                have[str(hn)] = hole_shots(pg, uid, hn)
            except Exception:
                pass
    return pg, have

from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(6) as ex:
    for pg, have in ex.map(round_shots, shot_jobs):
        scache[pg] = have
keep = {j[2] for j in shot_jobs}
scache = {k: v for k, v in scache.items() if k in keep}
# 홀별 기준(가장 흔한 티 위치·핀 위치 중앙값·홀맵 이미지)과 선수별 샷
from collections import Counter
from statistics import median
shole, sround = {}, {}
for c, nick, pg, uid, pars in shot_jobs:
    have = scache.get(pg) or {}
    if len(have) < len(pars):
        continue
    sround[c + '|' + nick] = {hn: [v['t']] + [s for s in v['s']] for hn, v in have.items() if v.get('s')}
    for hn, v in have.items():
        if v.get('s'):
            k = c + '|' + hn
            e = shole.setdefault(k, {'par': pars.get(int(hn)), 'img': v['img'], 'tees': [], 'pins': []})
            e['tees'].append(tuple(v['t'])); e['pins'].append(v['p'])
for k, e in shole.items():
    e['T'] = list(Counter(e.pop('tees')).most_common(1)[0][0])
    ps = e.pop('pins'); e['P'] = [round(median(p[0] for p in ps), 2), round(median(p[1] for p in ps), 2)]
shots = {'holes': shole, 'rounds': sround}

now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
ev = [{'name': summ['wtmName'].strip(), 'start': summ['wtmTimeStart'][:10], 'end': summ['wtmTimeEnd'][:10], 'rounds': summ['roundCount'],
       'players': summ['joinCount'], 'hio': summ['holeinoneCount'], 'venue': '우동 센텀 SM24', 'difficulty': 3, 'mulligan': 2, 'concede_m': 1.5,
       'wtm_code': WTM, 'updated': now.strftime('%Y-%m-%d %H:%M')}]
if not rows:
    raise SystemExit('no ranking rows returned; not writing files')
for n, d in [('event', ev), ('rounds', rows), ('holes', holes), ('records', rec), ('nasmo', nasmo), ('nasmo_cache', ncache), ('total', total), ('shots', shots), ('shots_cache', scache)]:
    with open(os.path.join(OUT, n + '.json'), 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
print('OK', now.isoformat(timespec='minutes'), 'rounds', len(rows), 'holes', len(holes), 'records', len(rec), 'nasmo', sum(len(v) for v in nasmo.values()), 'event_rounds', summ['roundCount'])
