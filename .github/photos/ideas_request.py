# Turns out/ideas.tsv (from ideas.py) into out/request.tsv for candidates.py: one line per idea with the place's English
# name, a short search (name and country), its Commons category as the 9th column and its main photo as the 10th. The Arabic and English texts are
# left as "-": the batch writes them only for the places it accepts.
import json, subprocess
js = open('data/places.js', encoding='utf-8').read()
names = json.loads(subprocess.run(['node', '-e', 'global.window={};eval(require("fs").readFileSync(0,"utf8"));console.log(JSON.stringify(window.PLACE_COUNTRIES))'],
                                  input=js, capture_output=True, text=True).stdout)
rows = [l.rstrip('\n').split('\t') for l in open('out/ideas.tsv', encoding='utf-8')][1:]
out = []
for r in rows:
    if len(r) < 7: continue
    c, qid, en, ar, cat = r[0], r[1], r[2], r[3], r[4]
    country = (names.get(c) or {}).get('en', c)
    out.append('\t'.join([c, en, en + ' ' + country, country, ar or '-', (names.get(c) or {}).get('ar', '-'), '-', '-', cat, r[7] if len(r) > 7 else '']))
open('out/request.tsv', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('request lines', len(out))
