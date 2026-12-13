"""Obnova dat mapy zájezdů CK KATU (data.json + fotky).

Zdroje (jen čtení):
  - XML export zájezdů STOVKY (katu.cz/zajezdyxml/data.xml, heslo samostatného subjektu „GitHub“
    s povoleným jen XML exportem, proměnná prostředí STOVKA_XML_KEY),
  - volná místa z veřejné stránky rezervace na katu.cz (atribut max u počtu osob).
Vyprodané termíny export vynechává: termín, který byl v minulých datech a z exportu zmizel,
se ponechá jako „vyprodáno“ (dokud neproběhne). Rezervace ani osobní údaje se nestahují.

Použití: STOVKA_XML_KEY=... python3 tools/update_data.py [složka webu, výchozí = kořen repozitáře]
"""
import io, json, os, re, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapa_config import DEST, DEST_MATCH, PLAN, TRIP_POPIS, FIRST_DAY, VYNECHAT

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get('STOVKA_XML_KEY', '').strip()
if not KEY:
    sys.exit('Chybí STOVKA_XML_KEY (tajemství v GitHubu nebo proměnná prostředí).')
TODAY = datetime.now(ZoneInfo('Europe/Prague')).strftime('%Y-%m-%d')
UA = {'User-Agent': 'katu-mapa-obnova/1.0'}


def get(url, headers=None, timeout=60):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def dt(s):
    return datetime.strptime(s.replace(' ', ''), '%d.%m.%Y').strftime('%Y-%m-%d')


MESICE = ['leden', 'únor', 'březen', 'duben', 'květen', 'červen', 'červenec', 'srpen', 'září', 'říjen', 'listopad', 'prosinec']


def months_label(dates):
    """Orientační doba z termínů: „červen 2027“, „červen a září 2027“, „prosinec 2027 a leden 2028“."""
    seen = []
    for d in dates:
        ym = (int(d[:4]), int(d[5:7]))
        if ym not in seen:
            seen.append(ym)
    seen = seen[:3]
    if len({y for y, _ in seen}) == 1:
        names = [MESICE[m - 1] for _, m in seen]
        return (', '.join(names[:-1]) + ' a ' + names[-1] if len(names) > 1 else names[0]) + f' {seen[0][0]}'
    parts = [f'{MESICE[m - 1]} {y}' for y, m in seen]
    return ', '.join(parts[:-1]) + ' a ' + parts[-1]


def dest_of(name):
    n = name.lower()
    for k, keys in DEST_MATCH:
        if any(s in n for s in keys):
            return k
    return None


def free_seats(term_id):
    for attempt in range(3):
        try:
            h = get(f'https://www.katu.cz/Rezervace?IdTerminu={term_id}&iframe=false', timeout=30).decode('utf-8', 'ignore')
        except Exception:
            time.sleep(2)
            continue
        m = re.search(r'id="pocetOsob_Dospeli"[^>]*max="(\d+)"', h)
        if m:
            return int(m.group(1))
        time.sleep(2)
    return None


def save_photo(url, path):
    from PIL import Image
    im = Image.open(io.BytesIO(get(url))).convert('RGB')
    im.thumbnail((900, 900))
    im.save(path, 'JPEG', quality=72, optimize=True, progressive=True)


# --- export ---
# heslo jde v adrese (tak to STOVKA u XML exportu chce); adresa se nikde nevypisuje
xml = get('https://www.katu.cz/zajezdyxml/data.xml?' + urllib.parse.urlencode({'pass': KEY, 'format': 'stovka'}), timeout=120)
if not xml.lstrip().startswith(b'<?xml') and b'<zajezdy' not in xml[:500]:
    sys.exit('XML export nevrátil data (špatné heslo, nebo vyčerpaný limit 24 stažení za den).')
root = ET.fromstring(xml)
trips, warn, auto_plan, alerts = {}, [], [], []
exported_ids = set()  # všechny budoucí termíny v exportu, i u zájezdů, které se na mapu nedostaly
for z in root.iter('zajezd'):
    if z.attrib.get('IDzajezdu') in VYNECHAT:
        continue
    name = (z.findtext('nazev') or '').strip()
    img = z.find('hotel/image')
    page, terms = None, []
    for t in z.findall('termin'):
        url = t.findtext('url') or ''
        if url.startswith('http'):
            page = url.split('?')[0]
        od = dt(t.attrib['od'])
        if od < FIRST_DAY or od < TODAY:
            continue
        cena = int(t.findtext('cenaod') or 0)
        puv = int(t.findtext('puvodnicena') or cena)
        terms.append(dict(id=t.attrib['IDterminu'], od=od, do=dt(t.attrib['do']), noci=int(t.attrib['pocet_noci']),
                          cena=cena, puvodni=puv if puv > cena else None, volno=None))
    if not terms:
        continue
    exported_ids.update(t['id'] for t in terms)
    if not page:  # zájezd má termín v exportu, ale ještě nemá stránku na webu (např. Albánie) -> „připravujeme“
        key = dest_of(name)
        if key:
            auto_plan.append(dict(dest=key, nazev=name, kdy=months_label(sorted(t['od'] for t in terms))))
        else:
            alerts.append(f'Připravovaný zájezd „{name}“ je v destinaci, kterou mapa nezná, na mapě není. Napiš Claudovi, ať destinaci doplní do tools/mapa_config.py.')
        continue
    key = dest_of(name)
    if not key:
        alerts.append(f'Zájezd „{name}“ je v destinaci, kterou mapa nezná, na mapě není. Napiš Claudovi, ať destinaci doplní do tools/mapa_config.py.')
        continue
    trips[name] = dict(nazev=name, dest=key, url=page, img=img.attrib['src'] if img is not None else None,
                       zid=z.attrib['IDzajezdu'], terminy=terms)

for tr in trips.values():
    for t in tr['terminy']:
        t['volno'] = free_seats(t['id'])
        time.sleep(0.3)

# --- vyprodané: termíny z minulých dat, které z exportu zmizely ---
prev_path = os.path.join(ROOT, 'data.json')
prev = json.load(open(prev_path, encoding='utf-8')) if os.path.exists(prev_path) else {'destinace': {}}
known = exported_ids  # termín, který je v exportu, není vyprodaný, i když zájezd na mapě chybí
newly_sold = []
for dkey, d in prev.get('destinace', {}).items():
    for z in d.get('zajezdy', []):
        for t in z.get('terminy', []):
            if t['id'] in known or t['od'] < TODAY:
                continue
            tr = trips.get(z['nazev'])
            if tr is None:
                tr = trips[z['nazev']] = dict(nazev=z['nazev'], dest=dkey, url=z['url'], img=None, foto=z.get('foto'), terminy=[])
            if not t.get('vyprodano'):
                newly_sold.append(f"{z['nazev']} {t['od']}")
            tr['terminy'].append(dict(id=t['id'], od=t['od'], do=t['do'], noci=t['noci'], cena=None, puvodni=None, volno=0, vyprodano=True))

# --- výstup ---
os.makedirs(os.path.join(ROOT, 'img'), exist_ok=True)
# adresy, ze kterých se fotky stáhly: když se v exportu změní úvodní fotka zájezdu, stáhne se znovu
src_path = os.path.join(ROOT, 'img', 'zdroje.json')
photo_src = json.load(open(src_path, encoding='utf-8')) if os.path.exists(src_path) else {}
out = {'stav': TODAY, 'destinace': {}}
for k, (lab, reg, ll, iso, tag) in DEST.items():
    out['destinace'][k] = dict(key=k, nazev=lab, region=reg, lon=ll[0], lat=ll[1], zeme=iso, popis=tag, zajezdy=[], pripravujeme=[])
for tr in trips.values():
    foto = tr.get('foto')
    if tr.get('zid') and tr.get('img'):
        foto = f"img/{tr['zid']}.jpg"
        if not os.path.exists(os.path.join(ROOT, foto)) or photo_src.get(tr['zid'], tr['img']) != tr['img']:
            try:
                save_photo(tr['img'], os.path.join(ROOT, foto))
                print('FOTKA:', tr['nazev'], '–', tr['img'].rsplit('/', 1)[-1])
            except Exception as e:
                warn.append(f'fotka se nestáhla ({tr["nazev"]}): {e}')
                foto = None
        if foto:
            photo_src[tr['zid']] = tr['img']
    popis = next((v for k, v in TRIP_POPIS.items() if tr['nazev'].startswith(k)), '')
    out['destinace'][tr['dest']]['zajezdy'].append(dict(nazev=tr['nazev'], popis=popis, url=tr['url'], foto=foto,
                                                         terminy=sorted(tr['terminy'], key=lambda t: t['od'])))
published = ' | '.join(tr['nazev'].lower() for tr in trips.values())
# automaticky: zájezdy s termínem v exportu, ale bez stránky na webu (bez ceny, jen orientační měsíc)
for p in auto_plan:
    out['destinace'][p['dest']]['pripravujeme'].append(dict(nazev=p['nazev'], kdy=p['kdy']))
    print('PŘIPRAVUJEME (z exportu):', p['nazev'], '–', p['kdy'])
covered = published + ' | ' + ' | '.join(p['nazev'].lower() for p in auto_plan)
# ručně psané (mapa_config.PLAN): jen dokud zájezd není v exportu ani na webu
for k, name, kdy, match in PLAN:
    if match and match in covered:
        continue  # zájezd už je na webu, „připravujeme“ se skryje samo
    out['destinace'][k]['pripravujeme'].append(dict(nazev=name, kdy=kdy))
for v in out['destinace'].values():
    v['zajezdy'].sort(key=lambda z: z['terminy'][0]['od'])

json.dump(out, open(prev_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(photo_src, open(src_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
n_terms = sum(len(tr['terminy']) for tr in trips.values())
print(f'Stav {TODAY}: {len(trips)} zájezdů, {n_terms} termínů.')
for w in newly_sold:
    print('NOVĚ VYPRODÁNO (nebo zmizelo z exportu):', w)
# upozornění, kvůli kterým má běh skončit jako neúspěšný (GitHub pak pošle e-mail); data se přesto uloží
alerts_path = os.environ.get('ALERTS_FILE')
if alerts_path:
    open(alerts_path, 'w', encoding='utf-8').write('\n'.join(alerts))
for a in alerts:
    print('UPOZORNĚNÍ:', a)
for w in warn:
    print('POZOR:', w)
