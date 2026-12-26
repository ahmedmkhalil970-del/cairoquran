# Place ideas for the slideshow, per country, from Wikidata: landmarks and natural places that have a photo (P18) and a
# Commons category (P373), most-linked first, leaving out places already in data/places.js. Uses the Wikidata search API
# (haswbstatement), not the query service, which is often rate-limited or down. Reads .github/photos/ideas.txt (one
# country code per line, optionally "XX 15" for how many ideas). Writes out/ideas.tsv: c, qid, English label,
# Arabic label, Commons category, sitelinks, kind, the place's main photo (P18).
# .github/photos/seen.txt lists the Wikidata ids already offered (one per line): they are skipped, so every batch goes
# deeper into a country instead of offering the rejected places again. The batch adds the ids of each ideas.tsv to it.
import json, os, re, subprocess, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = 'CairoQuranPhotoIdeas/1.0 (slideshow place ideas; github.com/' + os.environ.get('GITHUB_REPOSITORY', 'cairoquran') + ')'
API = 'https://www.wikidata.org/w/api.php'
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

def api(**p):
    p['format'] = 'json'
    url = API + '?' + urllib.parse.urlencode(p)
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:
            if a == 4: raise
            time.sleep(8 * (a + 1))

js = open('data/places.js', encoding='utf-8').read()
lib = json.loads(subprocess.run(['node', '-e', 'global.window={};eval(require("fs").readFileSync(0,"utf8"));console.log(JSON.stringify(window.PLACES_DATA.map(x=>[x.k,(x.en||[])[0],(x.ar||[])[0]])))'],
                                input=js, capture_output=True, text=True).stdout)
norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()
# Generic words left out when comparing names, so "Mount Mulanje" and "Mulanje Massif" count as one place
GENERIC = set('the of de del la le el al and mount mountain mountains massif lake lac national park reserve nature mosque masjid '
              'great grand old new castle fort fortress palace falls waterfall waterfalls valley wadi bay beach island islands '
              'cave caves gorge canyon river cape bridge tower gate square garden gardens site ruins city'.split())
core = lambda s: ' '.join(w for w in norm(s).split() if w not in GENERIC)
AR_DIAC = re.compile('[\u064B-\u0652\u0670\u0640]')
def ar_core(s):   # Arabic name without diacritics, tatweel, the article and generic words
    s = AR_DIAC.sub('', s or '').replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا').replace('ة', 'ه').replace('ى', 'ي')
    ws = [w[2:] if w.startswith('ال') and len(w) > 4 else w for w in re.split(r'[^\u0621-\u064A]+', s) if w]
    return ' '.join(w for w in ws if w not in {'جبل', 'بحيره', 'جامع', 'مسجد', 'قلعه', 'قصر', 'وادي', 'شلالات', 'شلال', 'حديقه', 'وطنيه', 'جزيره', 'كهف', 'خليج', 'برج', 'باب', 'منتزه', 'محميه'})
have, have_core, have_ar = set(), set(), set()
for row in lib:
    for name in row:
        if not name: continue
        have.add(norm(name))
        if core(name): have_core.add(core(name))
        if ar_core(name): have_ar.add(ar_core(name))
def known(en, ar):
    n, c, a = norm(en), core(en), ar_core(ar)
    if n in have or (len(c) >= 5 and c in have_core) or (a and len(a) > 3 and a in have_ar): return True
    return any(n in h or h in n for h in have if len(h) > 6)
try: SEEN = set(re.findall(r'Q[0-9]+', open('.github/photos/seen.txt', encoding='utf-8').read()))
except OSError: SEEN = set()
PAGES = 8      # at most this many pages of 500 places per country (the search API stops at 10,000)
lines = [l.split() for l in open('.github/photos/ideas.txt', encoding='utf-8') if l.strip() and not l.startswith('#')]
os.makedirs('out', exist_ok=True)
out = ['c\tqid\ten\tar\tcategory\tsitelinks\tkind\timage']
cls_kind = {q: k for q, k in KINDS.items() if k not in SKIP}
PER_KIND = 4   # at most this many ideas of one kind per country, for variety (islands: 2)
def country_ideas(row):
    res_lines = []
    cc, n = row[0].upper(), int(row[1]) if len(row) > 1 else 50
    try:
        hit = api(action='query', list='search', srsearch='haswbstatement:P297=' + cc, srlimit=1)['query']['search']
        country = hit[0]['title'] if hit else None
    except Exception as e:
        raise
    if not country: print('no country item', cc); return res_lines
    ors = '|'.join('P31=' + q for q in cls_kind)
    kept, per, looked = 0, {}, 0
    for page in range(PAGES):
        res = api(action='query', list='search', srlimit=500, sroffset=page * 500, srsort='incoming_links_desc', srprop='',
                  srsearch='haswbstatement:P17=%s haswbstatement:"%s" haswbstatement:P18 haswbstatement:P373' % (country, ors))
        got_ids = [x['title'] for x in res['query']['search']]
        looked += len(got_ids)
        ids = [q for q in got_ids if q not in SEEN]
        for i in range(0, len(ids), 50):     # 50 places at a time, most linked first, until there are enough
            ents = api(action='wbgetentities', ids='|'.join(ids[i:i + 50]), props='labels|claims|sitelinks', languages='en|ar')['entities']
            found = []
            for qid in ids[i:i + 50]:
                e = ents.get(qid) or {}
                cl = e.get('claims') or {}
                val = lambda p: ((cl.get(p) or [{}])[0].get('mainsnak', {}).get('datavalue') or {}).get('value')
                kinds = [cls_kind.get((((c.get('mainsnak') or {}).get('datavalue') or {}).get('value') or {}).get('id')) for c in cl.get('P31') or []]
                kind = next((k for k in kinds if k), '')
                lab = e.get('labels') or {}
                found.append((qid, (lab.get('en') or {}).get('value', ''), (lab.get('ar') or {}).get('value', ''), val('P373'), len(e.get('sitelinks') or {}), kind, val('P18') or ''))
            found.sort(key=lambda x: -x[4])
            for qid, en, ar, cat, links, kind, img in found:
                if kept >= n: break
                if not en or not cat or per.get(kind, 0) >= (2 if kind == 'island' else max(PER_KIND, n // 3)): continue
                if known(en, ar): continue
                per[kind] = per.get(kind, 0) + 1
                res_lines.append('\t'.join([cc, qid, en, ar, cat, str(links), kind, img]))
                kept += 1
            time.sleep(1)
            if kept >= n: break
        if kept >= n or len(got_ids) < 500: break
    print(cc, country, looked, 'found,', kept, 'new', per, flush=True)
    return res_lines
failed = []
def safe(row):
    try: return country_ideas(row)
    except Exception as e: print('failed', row, e, flush=True); failed.append(row[0]); return None
t0 = time.time()
with ThreadPoolExecutor(3) as ex:   # three countries at once; results kept in the order asked
    got = list(ex.map(safe, lines))
for k, row in enumerate(lines):     # a second try, one at a time, for countries refused (usually HTTP 429)
    if got[k] is None:
        time.sleep(20); got[k] = safe(row) or []
for ls in got: out.extend(ls)
print('ideas gathered in %d s' % (time.time() - t0))
open('out/ideas.tsv', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('ideas', len(out) - 1)
