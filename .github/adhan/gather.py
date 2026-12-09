"""Gather adhan recordings from Wikimedia Commons and the Internet Archive for a listening review.
Writes out/<id>.mp3 (first 6 minutes, mono 64 kb/s) and out/candidates.json."""
import json, os, re, subprocess, urllib.parse, urllib.request

UA = {'User-Agent': 'CairoQuranAdhan/1.0 (https://cairoquran.com)'}
OUT = 'out'; os.makedirs(OUT, exist_ok=True)

def get(url, binary=False, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return data if binary else json.loads(data)

cands = {}
# --- Wikimedia Commons ---
for q in ['adhan', 'azan', 'azaan', 'athan', 'call to prayer', 'أذان', 'اذان', 'Masjid al-Haram adhan',
          'Mecca adhan', 'Medina adhan', 'Prophet mosque adhan', 'muezzin', 'ezan', 'Muhammad Rifat']:
    url = ('https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6'
           '&gsrlimit=50&gsrsearch=' + urllib.parse.quote(q + ' filemime:audio') +
           '&prop=imageinfo&iiprop=url|size|mime|extmetadata|metadata')
    try:
        pages = get(url).get('query', {}).get('pages', {})
    except Exception as e:
        print('commons fail', q, e); continue
    for p in pages.values():
        ii = (p.get('imageinfo') or [{}])[0]
        meta = {m['name']: m['value'] for m in (ii.get('metadata') or []) if isinstance(m, dict) and 'name' in m}
        try: dur = float(meta.get('length') or meta.get('playtime_seconds') or 0)
        except Exception: dur = 0
        em = ii.get('extmetadata') or {}
        cands['c%d' % p['pageid']] = dict(src='commons', title=p['title'], url=ii.get('url'), size=ii.get('size'),
            dur=dur, license=em.get('LicenseShortName', {}).get('value', ''),
            artist=re.sub('<[^>]+>', '', em.get('Artist', {}).get('value', ''))[:120],
            desc=re.sub('<[^>]+>', '', em.get('ImageDescription', {}).get('value', ''))[:300],
            page='https://commons.wikimedia.org/wiki/' + urllib.parse.quote(p['title'].replace(' ', '_')))

# --- Internet Archive ---
iaq = '(title:(adhan OR azan OR athan OR azaan OR "call to prayer" OR أذان OR اذان OR الأذان OR الاذان)) AND mediatype:audio'
try:
    docs = get('https://archive.org/advancedsearch.php?q=' + urllib.parse.quote(iaq) +
               '&fl[]=identifier&fl[]=title&fl[]=downloads&rows=80&sort[]=downloads+desc&output=json')['response']['docs']
except Exception as e:
    print('ia search fail', e); docs = []
for d in docs:
    ident = d['identifier']
    try:
        md = get('https://archive.org/metadata/' + ident)
    except Exception as e:
        print('ia md fail', ident, e); continue
    n = 0
    for f in md.get('files', []):
        name = f.get('name', '')
        if not name.lower().endswith('.mp3'):
            continue
        try: dur = float(f.get('length') or 0)
        except Exception:
            m = re.match(r'(\d+):(\d+)', str(f.get('length', ''))); dur = int(m[1]) * 60 + int(m[2]) if m else 0
        if dur and not (8 <= dur <= 420):
            continue
        n += 1
        if n > 10: break
        key = 'a' + re.sub(r'\W', '', ident)[:30] + '_%d' % n
        mdm = md.get('metadata') or {}
        cands[key] = dict(src='archive', title=f"{d.get('title')} / {name}", url=f'https://archive.org/download/{ident}/' + urllib.parse.quote(name),
            size=int(f.get('size') or 0), dur=dur, license=mdm.get('licenseurl', ''), artist=str(mdm.get('creator', ''))[:120],
            desc=str(mdm.get('description', ''))[:300], page='https://archive.org/details/' + ident, downloads=d.get('downloads'))

print(len(cands), 'candidates')
keep = {}
for k, c in cands.items():
    if not c.get('url') or (c.get('size') or 0) > 60e6 or (c['dur'] and not (8 <= c['dur'] <= 420)):
        continue
    raw = os.path.join(OUT, k + '.src')
    try:
        open(raw, 'wb').write(get(c['url'], binary=True, timeout=120))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-t', '360', '-vn', '-ac', '1', '-ar', '44100', '-b:a', '64k',
                        os.path.join(OUT, k + '.mp3')], check=True, timeout=300)
        c['dur'] = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                         os.path.join(OUT, k + '.mp3')], capture_output=True, text=True).stdout.strip() or 0)
        keep[k] = c
    except Exception as e:
        print('dl fail', k, e)
    finally:
        if os.path.exists(raw): os.remove(raw)
    if len(keep) >= 90: break

# --- Arabic transcription of the opening: confirms it is an adhan and finds the first takbeer ---
try:
    from faster_whisper import WhisperModel
    model = WhisperModel('small', device='cpu', compute_type='int8')
    for k, c in keep.items():
        try:
            segs, _ = model.transcribe(os.path.join(OUT, k + '.mp3'), language='ar', beam_size=1, clip_timestamps=[0, 75])
            c['text'] = [[round(s.start, 1), round(s.end, 1), s.text.strip()] for s in segs][:12]
        except Exception as e:
            c['text'] = [str(e)]
except Exception as e:
    print('whisper unavailable', e)

json.dump(keep, open(os.path.join(OUT, 'candidates.json'), 'w'), ensure_ascii=False, indent=1)
print(len(keep), 'kept')
