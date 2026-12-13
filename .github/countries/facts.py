"""Basic facts for every country of the photo library, from Wikidata: capital, population (latest figure and its
year), official languages, currency, with Arabic and English labels. Writes out/facts.json for review."""
import json, os, re, time, urllib.parse, urllib.request

UA = {'User-Agent': 'CairoQuranCountries/1.0 (https://cairoquran.com)', 'Accept': 'application/sparql-results+json'}
src = open('data/places.js', encoding='utf-8').read()
codes = re.findall(r'^([A-Z]{2}):\{r:', src.split('window.PLACE_COUNTRIES')[1], re.M)
os.makedirs('out', exist_ok=True)

def sparql(q):
    url = 'https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q)
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return json.loads(r.read())['results']['bindings']
        except Exception as e:
            print('retry', i, e); time.sleep(5 * (i + 1))
    return []

vals = ' '.join('"%s"' % c for c in codes)
rows = sparql('''
SELECT ?code ?item ?itemAr ?itemEn ?cap ?capAr ?capEn ?cur ?curAr ?curEn ?lang ?langAr ?langEn WHERE {
  VALUES ?code { %s }
  ?item wdt:P297 ?code .
  OPTIONAL { ?item wdt:P36 ?cap . OPTIONAL { ?cap rdfs:label ?capAr FILTER(lang(?capAr)="ar") } OPTIONAL { ?cap rdfs:label ?capEn FILTER(lang(?capEn)="en") } }
  OPTIONAL { ?item wdt:P38 ?cur . OPTIONAL { ?cur rdfs:label ?curAr FILTER(lang(?curAr)="ar") } OPTIONAL { ?cur rdfs:label ?curEn FILTER(lang(?curEn)="en") } }
  OPTIONAL { ?item wdt:P37 ?lang . OPTIONAL { ?lang rdfs:label ?langAr FILTER(lang(?langAr)="ar") } OPTIONAL { ?lang rdfs:label ?langEn FILTER(lang(?langEn)="en") } }
  OPTIONAL { ?item rdfs:label ?itemAr FILTER(lang(?itemAr)="ar") } OPTIONAL { ?item rdfs:label ?itemEn FILTER(lang(?itemEn)="en") }
}''' % vals)
pop = sparql('''
SELECT ?code ?pop ?date WHERE {
  VALUES ?code { %s }
  ?item wdt:P297 ?code . ?item p:P1082 ?st . ?st ps:P1082 ?pop . OPTIONAL { ?st pq:P585 ?date }
}''' % vals)
out = {c: dict(item=set(), name=set(), capital=set(), currency=set(), languages=set(), pop=[]) for c in codes}
v = lambda r, k: r[k]['value'] if k in r else ''
for r in rows:
    o = out[v(r, 'code')]
    o['item'].add(v(r, 'item').rsplit('/', 1)[-1]); o['name'].add((v(r, 'itemAr'), v(r, 'itemEn')))
    if v(r, 'cap'): o['capital'].add((v(r, 'capAr'), v(r, 'capEn')))
    if v(r, 'cur'): o['currency'].add((v(r, 'curAr'), v(r, 'curEn')))
    if v(r, 'lang'): o['languages'].add((v(r, 'langAr'), v(r, 'langEn')))
for r in pop:
    out[v(r, 'code')]['pop'].append((v(r, 'date')[:10], float(v(r, 'pop'))))
res = {}
for c, o in out.items():
    p = sorted(o['pop'])[-1] if o['pop'] else None
    res[c] = dict(item=sorted(o['item']), name=sorted(o['name']), capital=sorted(o['capital']), currency=sorted(o['currency']),
                  languages=sorted(o['languages']), population=int(p[1]) if p else None, popYear=p[0][:4] if p else None)
json.dump(res, open('out/facts.json', 'w'), ensure_ascii=False, indent=1)
print(len(res), 'countries;', sum(1 for x in res.values() if not x['item']), 'without a Wikidata item:',
      [c for c, x in res.items() if not x['item']])
