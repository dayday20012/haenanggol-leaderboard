# 골프존 데이터를 새로 받아 index.html을 다시 만든다. 사용법: python -I scripts/build.py
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'refresh_golfzon.py'), DATA], capture_output=True, text=True, encoding='utf-8')
print(r.stdout.strip()); print(r.stderr.strip(), file=sys.stderr)
if r.returncode != 0 or not r.stdout.startswith('OK'):
    sys.exit('refresh failed; index.html not changed')
d = {n: json.load(open(os.path.join(DATA, n + '.json'), encoding='utf-8')) for n in ['event', 'rounds', 'holes', 'records', 'nasmo']}
s = json.dumps(d, ensure_ascii=False).replace('</', '<' + chr(92) + '/')
body = open(os.path.join(ROOT, 'scripts', 'template.html'), encoding='utf-8').read().replace('/*DATA*/', s)
head = '<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n</head>\n<body>\n'
open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(head + body + '\n</body>\n</html>\n')
print('built index.html')
