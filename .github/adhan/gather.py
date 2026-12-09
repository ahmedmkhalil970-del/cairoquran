"""Builds the adhan sounds of the site from their sources on the Internet Archive, for a listening review:
loudness-normalized, mono 64 kb/s MP3, leading silence trimmed, a short fade at the end.
Writes out/adhan-<id>.mp3 and out/sources.json. The takbir clip is the first phrase of the Makkah adhan."""
import json, os, subprocess, urllib.parse, urllib.request

UA = {'User-Agent': 'CairoQuranAdhan/1.0 (https://cairoquran.com)'}
OUT = 'out'; os.makedirs(OUT, exist_ok=True)
SRC = {   # id: (archive item, file name)
    'makkah':     ('adhan_202303', 'adhan-alharam-almakaa.mp3'),
    'madinah':    ('adhan_202303', 'alharam-almudnaa.mp3'),
    'refaat':     ('hasan_20190421', 'اذان المغرب لفضيلة الشيخ محمد رفعت رحمة الله.mp3'),
    'abdulbaset': ('adhan_202303', 'eabd-albasit-eabdalsamad.mp3'),
    'naqshbandi': ('adhan_202303', 'sayid-alnaqshabandaa.mp3'),
    'alafasy':    ('adhan_202303', 'musharaa-bin rashid-aleafasaa.mp3'),
    'tablawi':    ('adhan_202303', 'mahmud-muhamad-altablawi.mp3'),
}
def run(*a): return subprocess.run(a, check=True, capture_output=True, text=True, timeout=600)
def dur(f): return float(run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f).stdout.strip())
info = {}
for k, (item, name) in SRC.items():
    url = f'https://archive.org/download/{item}/' + urllib.parse.quote(name)
    raw = os.path.join(OUT, k + '.src')
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
        open(raw, 'wb').write(r.read())
    tmp = os.path.join(OUT, k + '.wav')
    run('ffmpeg', '-v', 'error', '-y', '-i', raw, '-ac', '1', '-ar', '44100',
        '-af', 'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-16:TP=-1.5:LRA=11', tmp)
    d = dur(tmp)
    run('ffmpeg', '-v', 'error', '-y', '-i', tmp, '-af', f'afade=t=out:st={max(0, d - 1.5):.2f}:d=1.5', '-b:a', '64k', os.path.join(OUT, f'adhan-{k}.mp3'))
    info[k] = dict(item=item, name=name, page=f'https://archive.org/details/{item}', dur=round(dur(os.path.join(OUT, f'adhan-{k}.mp3')), 1))
    if k == 'makkah':   # first phrase: «الله أكبر، الله أكبر», up to the first pause
        out = run('ffmpeg', '-hide_banner', '-i', tmp, '-af', 'silencedetect=n=-35dB:d=0.8', '-f', 'null', '-').stderr
        cut = next((float(l.split('silence_start: ')[1].split()[0]) for l in out.splitlines() if 'silence_start: ' in l and float(l.split('silence_start: ')[1].split()[0]) > 4), 12.0)
        run('ffmpeg', '-v', 'error', '-y', '-i', tmp, '-t', f'{cut + 0.6:.2f}', '-af', f'afade=t=out:st={cut - 0.4:.2f}:d=1.0', '-b:a', '64k',
            os.path.join(OUT, 'adhan-takbir.mp3'))
        info['takbir'] = dict(item=item, name=name + f' (0-{cut:.1f}s)', page=info[k]['page'], dur=round(dur(os.path.join(OUT, 'adhan-takbir.mp3')), 1))
    os.remove(raw); os.remove(tmp)
json.dump(info, open(os.path.join(OUT, 'sources.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps(info, ensure_ascii=False, indent=1))
