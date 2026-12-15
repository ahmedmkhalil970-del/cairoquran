# Place ideas for the slideshow, per country, from Wikidata: landmarks and natural places that have a photo (P18) and a
# Commons category (P373), most-documented first (by number of Wikipedia sitelinks), leaving out places already in
# data/places.js. Reads .github/photos/ideas.txt (one country code per line, optionally "XX 60" for how many ideas).
# Writes out/ideas.tsv: c, qid, English label, Arabic label, Commons category, sitelinks, kind.
import json, os, re, subprocess, time, urllib.parse, urllib.request

UA = 'CairoQuranPhotoIdeas/1.0 (slideshow place ideas; github.com/' + os.environ.get('GITHUB_REPOSITORY', 'cairoquran') + ')'
KINDS = {  # Wikidata class: kind (specific places that make one good photo; no cities, regions or large islands)
    'Q570116': 'attraction', 'Q32815': 'mosque', 'Q23413': 'castle', 'Q57821': 'fortification', 'Q57831': 'fortress',
    'Q16560': 'palace', 'Q162875': 'mausoleum', 'Q132834': 'madrasa', 'Q190107': 'caravanserai', 'Q48356': 'minaret',
    'Q53060': 'gate', 'Q12280': 'bridge', 'Q174782': 'square', 'Q12518': 'tower', 'Q39715': 'lighthouse',
    'Q1081138': 'historic site', 'Q839954': 'archaeological site', 'Q1107656': 'garden', 'Q44613': 'monastery',
    'Q8502': 'mountain', 'Q23397': 'lake', 'Q34038': 'waterfall', 'Q46169': 'national park', 'Q179049': 'nature reserve',
    'Q40080': 'beach', 'Q35509': 'cave', 'Q39816': 'valley', 'Q150784': 'canyon', 'Q8072': 'volcano', 'Q39594': 'bay',
    'Q185113': 'cape', 'Q1197685': 'oasis', 'Q35666': 'glacier', 'Q177380': 'hot spring', 'Q187223': 'lagoon',
    'Q45776': 'fjord', 'Q150784': 'canyon', 'Q2042028': 'ravine', 'Q23442': 'island',
    'Q16970': 'church', 'Q44539': 'temple'}
SKIP = {'church', 'temple'}   # not asked for by default; the batch can still request them by name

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
# One country per query (big countries made grouped queries fail), paced: the query service may allow one a minute.
PER_KIND = 4   # at most this many ideas of one kind per country, for variety (islands: 2)
for cc, n in [(r[0].upper(), int(r[1]) if len(r) > 1 else 50) for r in lines]:
    q = '''SELECT ?item ?en ?ar ?cat ?links ?cls WHERE {
      ?country wdt:P297 "%s" . ?item wdt:P17 ?country ; wdt:P31 ?cls . VALUES ?cls { %s }
      ?item wdt:P373 ?cat ; wdt:P18 ?img ; wikibase:sitelinks ?links .
      OPTIONAL { ?item rdfs:label ?en FILTER(lang(?en)="en") } OPTIONAL { ?item rdfs:label ?ar FILTER(lang(?ar)="ar") }
    } ORDER BY DESC(?links) LIMIT %d''' % (cc, vals, max(60, n * 10))
    rows = None
    for attempt in range(4):
        try:
            rows = json.loads(get('https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q), tries=1))['results']['bindings']
            break
        except Exception as e:
            print('retry', cc, e); time.sleep(40)
    if rows is None: print('failed', cc); time.sleep(62); continue
    seen, kept, kinds = set(), 0, {}
    for r in rows:
        v = lambda k: r[k]['value'] if k in r else ''
        qid, en = v('item').rsplit('/', 1)[-1], v('en')
        kind = KINDS.get(v('cls').rsplit('/', 1)[-1], '')
        if qid in seen or not en or kinds.get(kind, 0) >= (2 if kind == 'island' else PER_KIND): continue
        if norm(en) in have or any(norm(en) in h or h in norm(en) for h in have if len(h) > 6): continue
        seen.add(qid); kinds[kind] = kinds.get(kind, 0) + 1
        out.append('\t'.join([cc, qid, en, v('ar'), v('cat'), v('links'), kind]))
        kept += 1
        if kept >= n: break
    print(cc, len(rows), 'found,', kept, 'new', kinds)
    time.sleep(62)
open('out/ideas.tsv', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('ideas', len(out) - 1)
