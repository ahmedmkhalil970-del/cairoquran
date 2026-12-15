# Place ideas for the slideshow, per country, from Wikidata: landmarks and natural places that have a photo (P18) and a
# Commons category (P373), most-documented first (by number of Wikipedia sitelinks), leaving out places already in
# data/places.js. Reads .github/photos/ideas.txt (one country code per line, optionally "XX 60" for how many ideas).
# Writes out/ideas.tsv: c, qid, English label, Arabic label, Commons category, sitelinks, kind.
import json, os, re, subprocess, time, urllib.parse, urllib.request

UA = 'CairoQuranPhotoIdeas/1.0 (slideshow place ideas; github.com/' + os.environ.get('GITHUB_REPOSITORY', 'cairoquran') + ')'
KINDS = {  # Wikidata class: kind
    'Q570116': 'attraction', 'Q32815': 'mosque', 'Q23413': 'castle', 'Q57821': 'fortification', 'Q8502': 'mountain',
    'Q23397': 'lake', 'Q34038': 'waterfall', 'Q46169': 'national park', 'Q40080': 'beach', 'Q839954': 'archaeological site',
    'Q35509': 'cave', 'Q23442': 'island', 'Q39816': 'valley', 'Q150784': 'canyon', 'Q1107656': 'garden', 'Q12280': 'bridge',
    'Q16560': 'palace', 'Q1081138': 'historic site', 'Q8072': 'volcano', 'Q179049': 'nature reserve', 'Q39594': 'bay',
    'Q185113': 'cape', 'Q1197685': 'oasis', 'Q12518': 'tower', 'Q174782': 'square', 'Q3947': 'house', 'Q44613': 'monastery',
    'Q16970': 'church', 'Q44539': 'temple', 'Q1248784': 'airport'}
SKIP = {'church', 'temple', 'house', 'airport'}   # not asked for by default; the batch can still request them by name

def get(url, tries=5):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/sparql-results+json'}), timeout=90) as r:
                return r.read()
        except Exception as e:
            if a == tries - 1: raise
            time.sleep(10 * (a + 1))

js = open('data/places.js', encoding='utf-8').read()
have = json.loads(subprocess.run(['node', '-e', 'global.window={};eval(require("fs").readFileSync(0,"utf8"));console.log(JSON.stringify(window.PLACES_DATA.map(x=>x.k)))'],
                                 input=js, capture_output=True, text=True).stdout)
norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()
have = {norm(k) for k in have}
lines = [l.split() for l in open('.github/photos/ideas.txt', encoding='utf-8') if l.strip() and not l.startswith('#')]
os.makedirs('out', exist_ok=True)
out = ['c\tqid\ten\tar\tcategory\tsitelinks\tkind']
vals = ' '.join('wd:' + q for q, k in KINDS.items() if k not in SKIP)
for row in lines:
    cc, n = row[0].upper(), int(row[1]) if len(row) > 1 else 50
    q = '''SELECT ?item ?en ?ar ?cat ?links ?cls WHERE {
      ?country wdt:P297 "%s" . ?item wdt:P17 ?country ; wdt:P373 ?cat ; wdt:P18 ?img ; wdt:P31 ?cls ; wikibase:sitelinks ?links .
      VALUES ?cls { %s }
      OPTIONAL { ?item rdfs:label ?en FILTER(lang(?en)="en") } OPTIONAL { ?item rdfs:label ?ar FILTER(lang(?ar)="ar") }
    } ORDER BY DESC(?links) LIMIT %d''' % (cc, vals, n * 3)
    try:
        rows = json.loads(get('https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q)))['results']['bindings']
    except Exception as e:
        print('failed', cc, e); continue
    seen, kept = set(), 0
    for r in rows:
        v = lambda k: r[k]['value'] if k in r else ''
        qid, en = v('item').rsplit('/', 1)[-1], v('en')
        if qid in seen or not en or norm(en) in have or any(norm(en) in h or h in norm(en) for h in have if len(h) > 6): continue
        seen.add(qid)
        out.append('\t'.join([cc, qid, en, v('ar'), v('cat'), v('links'), KINDS.get(v('cls').rsplit('/', 1)[-1], '')]))
        kept += 1
        if kept >= n: break
    print(cc, len(rows), 'found,', kept, 'new')
    time.sleep(2)
open('out/ideas.tsv', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('ideas', len(out) - 1)
