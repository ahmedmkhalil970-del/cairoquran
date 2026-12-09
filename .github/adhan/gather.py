"""Second pass of the adhan review: list every recording in the adhan collections found in the first pass,
search the Internet Archive for Sheikh Muhammad Rifat's adhan, and download those recordings.
Writes out/<id>.mp3 and out/candidates.json (and out/names.txt with every file name seen)."""
import json, os, re, subprocess, urllib.parse, urllib.request

UA = {'User-Agent': 'CairoQuranAdhan/1.0 (https://cairoquran.com)'}
OUT = 'out'; os.makedirs(OUT, exist_ok=True)

def get(url, binary=False, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return data if binary else json.loads(data)

items = ['athan_sound', 'adhan_202303', 'TvQurancom__Athan', 'AdhaN_M_upbymuslem', 'Islamic_Tape34_uP_bY_mUSLEm',
         '90azan90azanmanysoundmp3alazan', 'Athan_586', 'Athan_15', 'Athan_584']
for q in ['رفعت أذان', 'رفعت الأذان', 'رفعت الاذان', 'refaat adhan', 'refaat azan', 'rifat azan', 'rifaat adhan',
          'mohamed refaat', 'muhammad rifat', 'محمد رفعت']:
    try:
        docs = get('https://archive.org/advancedsearch.php?q=' + urllib.parse.quote(q) +
                   '&fl[]=identifier&fl[]=title&rows=40&output=json')['response']['docs']
        for d in docs:
            if d['identifier'] not in items: items.append(d['identifier'])
    except Exception as e:
        print('search fail', q, e)

names, cands = [], {}
RX = re.compile(r'r[ae]+f[ae]*a?t|rifat|rifaat|refat|رفعت', re.I)
for ident in items:
    try:
        md = get('https://archive.org/metadata/' + ident)
    except Exception as e:
        print('md fail', ident, e); continue
    title = str((md.get('metadata') or {}).get('title', ''))
    for f in md.get('files', []):
        name = f.get('name', '')
        if not name.lower().endswith('.mp3'): continue
        names.append(f'{ident}\t{title}\t{name}\t{f.get("length", "")}')
        hay = title + ' ' + name
        is_adhan = re.search(r'adhan|azan|athan|أذان|اذان|الأذان|الاذان', hay, re.I)
        if RX.search(hay) and is_adhan or (RX.search(name) and ident in items[:9]):
            try: dur = float(f.get('length') or 0)
            except Exception: dur = 0
            if dur and dur > 600: continue
            key = 'r' + re.sub(r'\W', '', ident)[:24] + '_' + re.sub(r'\W', '', name)[:24]
            cands[key] = dict(title=f'{title} / {name}', url=f'https://archive.org/download/{ident}/' + urllib.parse.quote(name),
                              page='https://archive.org/details/' + ident)
open(os.path.join(OUT, 'names.txt'), 'w').write('\n'.join(names))
print(len(items), 'items', len(names), 'names', len(cands), 'rifat candidates')
for k, c in list(cands.items())[:40]:
    raw = os.path.join(OUT, k + '.src')
    try:
        open(raw, 'wb').write(get(c['url'], binary=True, timeout=120))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-t', '420', '-vn', '-ac', '1', '-ar', '44100', '-b:a', '64k',
                        os.path.join(OUT, k + '.mp3')], check=True, timeout=300)
        c['dur'] = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                         os.path.join(OUT, k + '.mp3')], capture_output=True, text=True).stdout.strip() or 0)
    except Exception as e:
        print('dl fail', k, e); c['fail'] = str(e)
    finally:
        if os.path.exists(raw): os.remove(raw)
json.dump(cands, open(os.path.join(OUT, 'candidates.json'), 'w'), ensure_ascii=False, indent=1)
