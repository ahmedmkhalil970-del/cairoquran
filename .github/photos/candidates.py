# Candidate photos for the slideshow, found on Wikimedia Commons without anyone's computer.
# Reads .github/photos/request.tsv (one place per line: c, k, q, en_where, ar_name, ar_where, ar_fact, en_fact, and an
# optional 9th column: the place's Commons category, and 10th: its main photo on Wikidata, e.g. from photo-ideas),
# offers the main photo first, then looks for photos in that category,
# then searches Commons for q, then for the place name k, then in the category Wikidata gives for k; keeps free-licensed
# landscape photos at least 1600 px wide, and writes to out/:
#   candidates.json  every place with its numbered candidates (title, size, author, licence, thumbnail)
#   sheet-NN.jpg     contact sheets: 4 places per sheet, 6 candidates each (24 per sheet), numbered "row.letter"
# Picking is done by eye from the sheets; the chosen "row.letter" lines then become entries in data/places.js.
import html, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

REQ = sys.argv[1] if len(sys.argv) > 1 else '.github/photos/request.tsv'
OUT = 'out'
PER_PLACE, PLACES_PER_SHEET = 5, 5
MIN_W, MIN_RATIO, MAX_RATIO = 1600, 1.2, 2.4
WORKERS = int(os.environ.get('WORKERS', '4'))            # places searched at once (Commons answers 429 if pushed harder)
BUDGET = float(os.environ.get('BUDGET_MIN', '40')) * 60  # stop searching after this long and publish what was found
UA = 'CairoQuranPhotoCandidates/1.0 (slideshow photo search; github.com/' + os.environ.get('GITHUB_REPOSITORY', 'cairoquran') + ')'
API = 'https://commons.wikimedia.org/w/api.php'
# Files already in the library or refused by the auditor: never offered again, even under another place name
try:
    files = lambda t: {urllib.parse.unquote(m).replace('_', ' ') for m in re.findall(r'(?m)(?:^|")[0-9a-f]/[0-9a-f]{2}/([^"/\n]+)', t)}
    USED = files(open('data/places.js', encoding='utf-8').read()) | files(open('.github/photos/audited.txt', encoding='utf-8').read())
except OSError:
    USED = set()
FREE = re.compile(r'^(CC BY(-SA)? [0-9.]+( [A-Za-z]{2,})?|CC0( 1\.0)?|Public domain|PD.*)$', re.I)

# Maps, satellite pictures, documents and the like, known by their file names: never offered
BAD = re.compile(r'(?<![a-z])(maps?|mapa|karte|carte|locator|location|satellite|landsat|sentinel|iss0\d+|sts\d*|nasa|modis|aster|srtm|topographic|'
                 r'coat of arms|logo|flag of|stamps?|diagram|herbarium|specimen|manuscript|document|poster|portrait|engraving|painting|'
                 r'drawing|lithograph|postcard|book|scan|newspaper|plaque|sign|conference|meeting|ceremony|minister|president|visit)(?![a-z])', re.I)

def get(url, tries=6):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=40) as r:
                return r.read()
        except Exception as e:
            if a == tries - 1: raise
            # Commons answers 429 when asked too fast: wait as long as it says, or longer each time
            wait = 4 * (a + 1)
            if getattr(e, 'code', None) == 429:
                after = (e.headers.get('Retry-After') or '') if e.headers else ''
                wait = min(int(after), 120) if after.isdigit() else 15 * (a + 1)
            time.sleep(wait)

def text(v):
    return html.unescape(re.sub(r'<[^>]+>', '', v or '')).strip()

PROPS = {'prop': 'imageinfo', 'iiprop': 'url|size|mime|extmetadata', 'iiurlwidth': 330, 'iiextmetadatafilter': 'Artist|LicenseShortName|Credit'}

def usable(pages):
    out = []
    for pg in pages:
        ii = (pg.get('imageinfo') or [{}])[0]
        w, h = ii.get('width', 0), ii.get('height', 1) or 1
        meta = ii.get('extmetadata') or {}
        lic = text((meta.get('LicenseShortName') or {}).get('value'))
        by = text((meta.get('Artist') or {}).get('value')) or text((meta.get('Credit') or {}).get('value'))
        if ii.get('mime') != 'image/jpeg' or w < MIN_W or not (MIN_RATIO <= w / h <= MAX_RATIO): continue
        if not FREE.match(lic) or re.search(r'\b(NC|ND)\b', lic): continue
        if BAD.search(pg['title'][5:].replace('_', ' ')): continue
        out.append({'title': pg['title'][5:], 'w': w, 'h': h, 'by': re.sub(r'\s+', ' ', by)[:80], 'lic': lic, 'thumb': ii.get('thumburl')})
    return out

BIG = 'filemime:image/jpeg filewidth:>%d' % (MIN_W - 1)   # only usable files, so one request is enough far more often
CALLS = {'n': 0}
def ask(p):
    for a in range(3):
        CALLS['n'] += 1
        d = json.loads(get(API + '?' + urllib.parse.urlencode({'action': 'query', 'format': 'json', 'formatversion': 1, **p})))
        if 'error' not in d: break
        if a == 2: raise Exception(str(d['error'].get('info'))[:200])
        time.sleep(15 * (a + 1))   # "Search is currently too busy"
    return sorted((d.get('query') or {}).get('pages', {}).values(), key=lambda x: x.get('index', 0))

def search(q, cat=None):
    """Up to 50 large photos of one Commons category, or for one text search (Commons puts its quality pictures first)."""
    what = 'incategory:"%s"' % cat.replace('"', '') if cat else q
    return usable(ask({'generator': 'search', 'gsrsearch': what + ' ' + BIG, 'gsrnamespace': 6, 'gsrlimit': 50, **PROPS}))[:PER_PLACE * 3]

def by_category(cats):
    """The photos of several categories in one request: ({category: candidates}, True if the answer was full, so some may be cut)."""
    p = {'generator': 'search', 'gsrsearch': 'incategory:"%s" %s' % ('|'.join(cats), BIG), 'gsrnamespace': 6, 'gsrlimit': 50,
         **PROPS, 'prop': 'imageinfo|categories', 'clcategories': '|'.join('Category:' + c for c in cats), 'cllimit': 500}
    pages = ask(p)
    key = lambda t: t.replace('_', ' ').strip().lower()
    out = {c: [] for c in cats}
    for pg in pages:
        got = usable([pg])
        if not got: continue
        names = {key(c['title'].split(':', 1)[1]) for c in pg.get('categories') or []}
        for c in cats:
            if key(c) in names: out[c].append(got[0])
    return out, len(pages) >= 50

def main_photos(rows):
    """The main photo Wikidata gives each place (10th column), looked up 20 files at a time: {file name: candidate}."""
    names = sorted({r[9].strip().replace('_', ' ') for r in rows if len(r) > 9 and r[9].strip()})
    found = {}
    for i in range(0, len(names), 20):
        p = {'action': 'query', 'format': 'json', 'titles': '|'.join('File:' + n for n in names[i:i + 20]), **PROPS}
        try: d = json.loads(get(API + '?' + urllib.parse.urlencode(p)))
        except Exception as e: print('main photos failed', i, e); continue
        for c in usable((d.get('query') or {}).get('pages', {}).values()): found[c['title']] = c
    CALLS['n'] += (len(names) + 19) // 20
    print('main photos', len(names), 'usable', len(found), flush=True)
    return found
MAIN = {}

WD = 'https://www.wikidata.org/w/api.php'
def wikidata_category(k, country):
    """The Commons category Wikidata records (P373) for the place named k, if its description names the country."""
    d = json.loads(get(WD + '?' + urllib.parse.urlencode({'action': 'wbsearchentities', 'format': 'json', 'language': 'en',
                                                          'type': 'item', 'limit': 7, 'search': k})))
    for hit in d.get('search', []):
        desc = (hit.get('description') or '') + ' ' + (hit.get('label') or '')
        if country and country.lower() not in desc.lower(): continue
        e = json.loads(get(WD + '?' + urllib.parse.urlencode({'action': 'wbgetentities', 'format': 'json', 'ids': hit['id'], 'props': 'claims'})))
        cl = (e.get('entities', {}).get(hit['id'], {}).get('claims') or {}).get('P373') or []
        if cl: return cl[0]['mainsnak']['datavalue']['value']
    return None

def font(size):
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return ImageFont.load_default()

def thumbnails(places):
    """Fetch every thumbnail gently (upload.wikimedia.org answers 429 when pushed), retry the missing ones one at a time,
    then drop candidates whose thumbnail never came, so a sheet has no empty squares and the letters still match."""
    def fetch(u):
        try: return u, get(u, tries=5)
        except Exception: return u, b''
    urls = [c['thumb'] for pl in places for c in pl['candidates'] if c.get('thumb')]
    with ThreadPoolExecutor(3) as ex: thumbs = dict(ex.map(fetch, urls))
    missing = [u for u, b in thumbs.items() if not b]
    for u in missing:   # second pass, slowly; a 250 px thumbnail as a fallback
        time.sleep(2)
        for v in (u, re.sub(r'/330px-', '/250px-', u)):
            try: thumbs[u] = get(v, tries=4); break
            except Exception: pass
    lost = 0
    for pl in places:
        keep = []
        for c in pl['candidates']:
            try: Image.open(BytesIO(thumbs.get(c.get('thumb'), b''))).verify(); keep.append(c)
            except Exception: lost += 1
        pl['candidates'] = keep
    print('thumbnails', len(urls), 'missing after first pass', len(missing), 'dropped', lost)
    return thumbs

def sheets(places, thumbs):
    TW, TH, HEAD, GAP = 330, 220, 30, 8
    f, fs = font(20), font(15)
    groups = [places[i:i + PLACES_PER_SHEET] for i in range(0, len(places), PLACES_PER_SHEET)]
    for n, g in enumerate(groups, 1):
        W = PER_PLACE * (TW + GAP) + GAP
        H = len(g) * (HEAD + TH + GAP) + GAP
        img = Image.new('RGB', (W, H), (12, 14, 30))
        d = ImageDraw.Draw(img)
        for r, pl in enumerate(g):
            y = GAP + r * (HEAD + TH + GAP)
            d.text((GAP, y + 4), '%d  %s · %s  (%s)' % (pl['row'], pl['c'], pl['k'], pl['q']), fill=(232, 194, 122), font=f)
            for j, cand in enumerate(pl['candidates']):
                x = GAP + j * (TW + GAP)
                try:
                    t = Image.open(BytesIO(thumbs[cand['thumb']])).convert('RGB')
                    t.thumbnail((TW, TH))
                    img.paste(t, (x + (TW - t.width) // 2, y + HEAD + (TH - t.height) // 2))
                except Exception:
                    d.rectangle([x, y + HEAD, x + TW, y + HEAD + TH], outline=(120, 40, 40))
                label = '%d.%s  %d' % (pl['row'], 'abcdef'[j], cand['w'])
                d.rectangle([x, y + HEAD, x + 8 + d.textlength(label, font=fs), y + HEAD + 22], fill=(0, 0, 0))
                d.text((x + 4, y + HEAD + 2), label, fill=(255, 255, 255), font=fs)
            if not pl['candidates']:
                d.text((GAP, y + HEAD + 90), 'no candidates', fill=(200, 90, 90), font=f)
        img.save(os.path.join(OUT, 'sheet-%02d.jpg' % n), quality=85)

CATS = {}   # category -> (photos found in the grouped request, True if that answer was full)
def categories(rows, t0, group=4):
    """Ask Commons for the places' own categories, a few at a time: Commons allows only so many requests a minute."""
    cats = list(dict.fromkeys(r[8].strip() for r in rows if len(r) > 8 and r[8].strip() not in ('', '-') and not re.search(r'["|]', r[8])))
    def one(cs):
        if time.time() - t0 > BUDGET: return
        try: got, full = by_category(cs)
        except Exception as e: print('group failed', cs, e, flush=True); return
        for c in cs: CATS[c] = (got[c], full)
    with ThreadPoolExecutor(WORKERS) as ex: list(ex.map(one, [cats[i:i + group] for i in range(0, len(cats), group)]))
    print('categories', len(cats), 'with photos', sum(1 for v in CATS.values() if v[0]), 'after %d s' % (time.time() - t0), flush=True)

def find(i, r, t0):
    c, k, q = r[0], r[1], r[2]
    cat = r[8].strip() if len(r) > 8 and r[8].strip() not in ('', '-') else None
    country = (r[3].split('·')[-1].strip() if len(r) > 3 else '')
    cands, seen = [], set()
    def add(found):
        for x in found:
            if x['title'] not in seen and x['title'] not in USED and len(cands) < PER_PLACE: seen.add(x['title']); cands.append(x)
    if len(r) > 9 and r[9].strip().replace('_', ' ') in MAIN: add([MAIN[r[9].strip().replace('_', ' ')]])   # always first: "row.a"
    enough = 2 if cands else 3         # the place's main photo and one more, or three to choose from
    got, full = CATS.get(cat, ([], True))
    add(got)
    steps = []
    if cat and full: steps.append(('category', lambda: search(None, cat)))   # its photos may have been cut from the shared answer
    steps.append(('query', lambda: search(q)))
    if not cat:   # an idea from Wikidata already carries its category: no need to ask Wikidata again
        steps += [('name', lambda: search(k) if k.lower() != q.lower() else []),
                  ('wikidata', lambda: (lambda w: search(None, w) if w else [])(wikidata_category(k, country)))]
    skipped = False
    for name, fn in steps:
        if len(cands) >= enough or (name != 'category' and cands): break   # a text search only for a place with nothing yet
        if time.time() - t0 > BUDGET: skipped = not cands; break
        try: add(fn())
        except Exception as e: print('search failed', i, name, k, e)
    print('%3d %-3s %-40s %d%s' % (i, c, q[:40], len(cands), ' skipped (time budget)' if skipped else ''), flush=True)
    return {'row': i, 'c': c, 'k': k, 'q': q, 'candidates': cands, **({'skipped': True} if skipped else {})}

def main():
    os.makedirs(OUT, exist_ok=True)
    rows = [l.split('\t') for l in open(REQ, encoding='utf-8').read().strip('\n').split('\n') if l.strip()]
    t0 = time.time()
    MAIN.update(main_photos(rows))
    categories(rows, t0)
    with ThreadPoolExecutor(WORKERS) as ex:
        places = list(ex.map(lambda a: find(a[0], a[1], t0), enumerate(rows)))
    print('searched in %d s with %d requests' % (time.time() - t0, CALLS['n']))
    thumbs = thumbnails(places)
    json.dump(places, open(os.path.join(OUT, 'candidates.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sheets(places, thumbs)
    print('places', len(places), 'with candidates', sum(1 for p in places if p['candidates']),
          'skipped (time budget)', sum(1 for p in places if p.get('skipped')))

main()
