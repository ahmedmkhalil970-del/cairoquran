# Contact sheets of the photos already added on a branch (compared with main), for a second look by eye,
# plus each file's author and licence as Commons reports them now (review.json).
import functools, json, os, re, subprocess, sys, time, urllib.parse, urllib.request
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
print = functools.partial(print, flush=True)
OUT = 'review'; TH = 'https://upload.wikimedia.org/wikipedia/commons/thumb/'
API = 'https://commons.wikimedia.org/w/api.php'
UA = 'CairoQuranPhotoReview/1.0 (slideshow photo review; github.com/' + os.environ.get('GITHUB_REPOSITORY', 'cairoquran') + ')'

def get(url, tries=4):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30) as r:
                return r.read()
        except Exception as e:
            if a == tries - 1: raise
            time.sleep((15 if getattr(e, 'code', 0) == 429 else 4) * (a + 1))

def entries(js):
    return json.loads(subprocess.run(['node', '-e', 'global.window={};eval(require("fs").readFileSync(0,"utf8"));console.log(JSON.stringify(window.PLACES_DATA))'],
                                     input=js, capture_output=True, text=True).stdout)

def name_of(p):
    if p.startswith('http'): p = p.split('/commons/')[1].replace('thumb/', '')
    return urllib.parse.unquote(p.split('/')[2])

def thumb(p):
    if p.startswith('http'): p = p.split('/commons/')[1].replace('thumb/', '')
    a, b, n = p.split('/')[:3]
    return TH + '%s/%s/%s/330px-%s' % (a, b, n, n)

def font(size):
    f = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    return ImageFont.truetype(f, size) if os.path.exists(f) else ImageFont.load_default()

main = entries(subprocess.run(['git', 'show', 'origin/main:data/places.js'], capture_output=True, text=True).stdout)
cur = entries(open('data/places.js', encoding='utf-8').read())
old = {e['p'] for e in main}
new = [(i, e) for i, e in enumerate(cur) if e['p'] not in old]
if os.environ.get('ONLY_FILE'):   # audit: only the photos listed (one path p per line)
    want = {l.strip() for l in open(os.environ['ONLY_FILE'], encoding='utf-8') if l.strip()}
    new = [(i, e) for i, e in new if e['p'] in want]
os.makedirs(OUT, exist_ok=True)
info = {}
FIRST, LAST = int(os.environ.get('FIRST_SHEET', '1')), int(os.environ.get('LAST_SHEET', '999'))
new = new[(FIRST - 1) * 24:LAST * 24]
titles = [] if os.environ.get('SKIP_META') else sorted({name_of(e['p']) for _, e in new})
for k in range(0, len(titles), 20):
    q = {'action': 'query', 'format': 'json', 'prop': 'imageinfo', 'iiprop': 'size|url|extmetadata', 'iiurlwidth': 330, 'iiextmetadatafilter': 'Artist|LicenseShortName',
         'titles': '|'.join('File:' + t for t in titles[k:k + 20])}
    try: d = json.loads(get(API + '?' + urllib.parse.urlencode(q), tries=6))
    except Exception as ex: print('metadata failed', k, ex); time.sleep(30); continue
    norm = {x['to']: x['from'] for x in (d['query'].get('normalized') or [])}
    for pg in d['query']['pages'].values():
        t = norm.get(pg['title'], pg['title'])[5:]
        ii = (pg.get('imageinfo') or [{}])[0]; m = ii.get('extmetadata') or {}
        txt = lambda v: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', (m.get(v) or {}).get('value', ''))).strip()
        info[t.replace('_', ' ')] = {'thumb': ii.get('thumburl'), 'missing': 'missing' in pg, 'w': ii.get('width'), 'by': txt('Artist')[:100], 'lic': txt('LicenseShortName')}
    time.sleep(3)
rows = []
for i, e in new:
    r = {'i': i, 'k': e['k'], 'c': e['c'], 'p': e['p'], 'by': e['by'], 'lic': e['lic'], 'ar': e['ar'], 'en': e['en']}
    r['commons'] = info.get(name_of(e['p']).replace('_', ' '), {'missing': True})
    rows.append(r)
json.dump(rows, open(os.path.join(OUT, 'review-%02d.json' % FIRST), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
TW, TH2, HEAD, GAP, COLS, PER = 330, 220, 26, 8, 6, 24
f = font(15)
for n in range(0, len(rows), PER):
    num = FIRST + n // PER
    g = rows[n:n + PER]
    img = Image.new('RGB', (COLS * (TW + GAP) + GAP, 4 * (HEAD + TH2 + GAP) + GAP), (12, 14, 30)); d = ImageDraw.Draw(img)
    for j, r in enumerate(g):
        x = GAP + (j % COLS) * (TW + GAP); y = GAP + (j // COLS) * (HEAD + TH2 + GAP)
        d.text((x, y + 4), ('%d %s %s' % (r['i'], r['c'], r['k']))[:38], fill=(232, 194, 122), font=f)
        try:
            t = Image.open(BytesIO(get(r['commons'].get('thumb') or thumb(r['p'])))).convert('RGB'); t.thumbnail((TW, TH2))
            img.paste(t, (x + (TW - t.width) // 2, y + HEAD + (TH2 - t.height) // 2))
        except Exception as ex:
            print('thumb failed', r['i'], ex); d.rectangle([x, y + HEAD, x + TW, y + HEAD + TH2], outline=(200, 60, 60))
        time.sleep(0.3)
    img.save(os.path.join(OUT, 'review-%02d.jpg' % num), quality=82)
    print('sheet', num)
print('entries', len(rows), 'sheets', (len(rows) + PER - 1) // PER)
