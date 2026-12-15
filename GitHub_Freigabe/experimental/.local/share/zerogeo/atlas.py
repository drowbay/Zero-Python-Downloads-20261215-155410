#!/usr/bin/env python3
"""ZeroGeo Atlas – Lumi und Zero Foundation. Standard library + curl + tor."""
import csv, io, json, math, os, html, subprocess, time, tempfile, fcntl
from pathlib import Path
from urllib.parse import urlencode
from datetime import datetime

APP = Path.home()/'.local/share/zerogeo'
DEST = Path(os.environ.get('ZEROGEO_OUTPUT', str(Path.home()/'storage/shared/Vorschläge zur Bewegung')))
NASA = 'https://data.nasa.gov/docs/legacy/meteorite_landings/Meteorite_Landings.csv'
CATEGORIES = {
 'Wanderwege': ['way[highway~"^(path|footway|track|steps)$"]', 'relation[route=hiking]'],
 'Unterschlüpfe': ['nwr[amenity=shelter]', 'nwr[tourism~"^(alpine_hut|wilderness_hut)$"]'],
 'Straßen': ['way[highway~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|service|living_street)$"]'],
 'Bahnen': ['way[railway~"^(rail|light_rail|tram|subway|narrow_gauge)$"]', 'nwr[railway=station]'],
 'Städte und Dörfer': ['node[place~"^(city|town|village|hamlet)$"]'],
 'Futterstellen': ['nwr[amenity~"^(feeding_place|game_feeding)$"]'],
 'Wildtiergebiete': ['nwr[protected_area~"^(wildlife|wildlife_refuge|game_land)$"]', 'nwr[leisure=wildlife_hide]'],
 'Schutzgebiete': ['nwr[boundary~"^(protected_area|national_park)$"]', 'nwr[leisure=nature_reserve]'],
 'Einschlagkrater': ['nwr[geological=meteor_crater]'],
}
COLORS = ['#54d69b','#ffc96b','#8c9eae','#df8bf5','#e4eaf0','#ff9279','#4dd3d0','#86b65b','#f5cd52','#72b8ff']

def fetch(url, data=None, timeout=160):
    # -q prevents ~/.curlrc from overriding the explicit proxy. DNS resolves via Tor.
    cmd=['curl','-q','--fail','--silent','--show-error','--location','--proto','=https','--proto-redir','=https',
         '--proxy','socks5h://127.0.0.1:19050','--noproxy','','--connect-timeout','30','--max-time',str(timeout),
         '--max-filesize','60000000','--user-agent','ZeroGeoAtlas/1.0 (personal Termux map; manual queries)']
    if data is not None: cmd += ['--data-urlencode','data='+data]
    p=subprocess.run(cmd+[url],capture_output=True)
    if p.returncode: raise RuntimeError(p.stderr.decode(errors='replace')[-350:])
    return p.stdout

def distance(a,b,c,d):
    p,q=math.radians(a),math.radians(c)
    h=math.sin((q-p)/2)**2+math.cos(p)*math.cos(q)*math.sin(math.radians(d-b)/2)**2
    return 6371*2*math.asin(min(1,math.sqrt(h)))

def feature(e, cat):
    tags=e.get('tags',{})
    lines=[]
    if e.get('geometry'): lines=[e['geometry']]
    elif e.get('members'): lines=[m['geometry'] for m in e['members'] if m.get('geometry')]
    coords=[[[p['lon'],p['lat']] for p in line if 'lon' in p and 'lat' in p] for line in lines]
    coords=[line for line in coords if len(line)>1]
    if coords: geom={'type':'MultiLineString','coordinates':coords}
    elif 'lat' in e: geom={'type':'Point','coordinates':[e['lon'],e['lat']]}
    elif 'center' in e: geom={'type':'Point','coordinates':[e['center']['lon'],e['center']['lat']]}
    else: return None
    return {'type':'Feature','geometry':geom,'properties':dict(tags, category=cat,
            name=tags.get('name',tags.get('ref','Ohne Namen')),
            source=f"https://www.openstreetmap.org/{e['type']}/{e['id']}")}

def meteorites(raw,lat,lon,radius):
    rows=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not rows.fieldnames: raise ValueError('Leere NASA-Datei')
    headers={x.lower().replace(' ','').replace('_',''):x for x in rows.fieldnames}
    def key(*names):
        return next((headers[n] for n in names if n in headers), None)
    lk,ok=key('reclat','latitude'),key('reclong','longitude')
    if not lk or not ok: raise ValueError('NASA-Spalten geändert: keine Koordinatenfelder')
    out=[]
    for row in rows:
        try: a,b=float(row[lk]),float(row[ok])
        except (ValueError,TypeError): continue
        if not(-90<=a<=90 and -180<=b<=180) or (a==0 and b==0): continue
        if distance(lat,lon,a,b)>radius: continue
        out.append({'type':'Feature','geometry':{'type':'Point','coordinates':[b,a]},'properties':{
            'name':row.get(key('name'),'Unbenannt'),'category':'Meteoritenfundorte',
            'year':row.get(key('year'),''),'fall':row.get(key('fall'),''),
            'source':'https://data.nasa.gov/dataset/meteorite-landings',
            'note':'Historischer Fall-/Fundort; Koordinaten teils ungenau. Keine Zusage noch vorhandener Meteoriten.'}})
    return out

def render(features,status,lat,lon,radius,title):
    cats=list(CATEGORIES)+['Meteoritenfundorte']
    esc=lambda x:html.escape(str(x),quote=True)
    def xy(p):
        dx=((p[0]-lon+180)%360-180)*111.32*math.cos(math.radians(lat))
        dy=(p[1]-lat)*111.32
        return 500+dx/radius*470,500-dy/radius*470
    shapes=[]; cards=[]
    for f in features:
        p=f['properties']; idx=cats.index(p['category']); color=COLORS[idx]; geo=f['geometry']
        tip=esc(p.get('name','')+' · '+p['category'])
        if geo['type']=='Point':
            x,y=xy(geo['coordinates']); shape=f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="{color}"/>'
        else:
            shape=''.join('<polyline points="'+' '.join(f'{x:.2f},{y:.2f}' for x,y in map(xy,line))+f'" fill="none" stroke="{color}" stroke-width="2"/>' for line in geo['coordinates'])
        shapes.append(f'<g data-cat="{idx}"><title>{tip}</title>{shape}</g>')
        details=' · '.join(esc(k)+': '+esc(p[k]) for k in ['access','foot','surface','sac_scale','wheelchair','protect_class','protection_title','feeding:for','year','fall','note'] if p.get(k))
        cards.append(f'<article data-cat="{idx}"><b>{esc(p.get("name","Ohne Namen"))}</b><p>{esc(p["category"])}</p><small>{details}</small><p class="source">Quelle: {esc(p.get("source",""))}</p></article>')
    buttons=''.join(f'<label><input type="checkbox" checked onchange="toggle({i},this.checked)"><span style="color:{COLORS[i]}">●</span> {esc(c)}</label>' for i,c in enumerate(cats))
    statuses=''.join(f'<li>{esc(k)}: {esc(v)}</li>' for k,v in status.items())
    return '''<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'"><title>ZeroGeo Atlas</title><style>body{background:#0f1e26;color:#e7f2ef;font:16px system-ui;margin:auto;max-width:1100px;padding:20px}h1{font-size:32px}p,small{line-height:1.5}label{display:inline-block;padding:9px;background:#20353f;margin:3px;border-radius:10px}svg{width:100%;background:#182b33;border-radius:18px;touch-action:manipulation}article{background:#20353f;padding:15px;margin:10px 0;border-radius:14px}.source{overflow-wrap:anywhere;font-size:12px;color:#a8bfc8}details{margin:16px 0}button{padding:10px;border-radius:9px}</style><h1>ZeroGeo Atlas 🌿</h1><p>Lumi und Zero Foundation · Vorschläge zur Bewegung</p>'''+f'<h2>{esc(title)}</h2><p>Umkreis {radius:g} km · {lat:.5f}, {lon:.5f} · {esc(datetime.now().astimezone().isoformat(timespec="minutes"))}</p>'+'''<p>Offline-Übersicht, Norden oben. Keine Navigation, Höhenkarte oder garantierte vollständige Erfassung. Schutzgebietsgrenzen werden als Linien gezeigt; keine gefüllten Flächen. Quelle im Eintrag als Text – diese Datei lädt nichts aus dem Internet.</p>'''+buttons+f'<svg viewBox="0 0 1000 1000" role="img" aria-label="Offline-Übersichtskarte"><text x="20" y="30" fill="white">N ↑</text>{"".join(shapes)}<circle cx="500" cy="500" r="7" fill="white"/><text x="515" y="495" fill="white">Suchzentrum</text></svg><details open><summary>Abrufstatus</summary><ul>{statuses}</ul></details>'+'''<p>OSM: © OpenStreetMap-Mitwirkende, ODbL 1.0 · Meteoriten: NASA / Meteoritical Society, historischer Datensatz. Ein Karteneintrag ist keine Zutritts-, Fütterungs- oder Sammelerlaubnis. Wildtiere nicht anlocken; lokale Beschilderung beachten. Fehlende Zugangsdaten bedeuten „unbekannt“.</p>'''+''.join(cards)+'''<script>function toggle(i,on){document.querySelectorAll('[data-cat="'+i+'"]').forEach(e=>e.style.display=on?'':'none')}</script></html>'''

def main():
    APP.mkdir(parents=True,exist_ok=True)
    with (APP/'run.lock').open('w') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: print('Ein Abruf läuft bereits.'); return
        print('\nZERO GEO · Vorschläge zur Bewegung\n1 Neue Suche   2 Letzte Offline-Karte öffnen')
        if input('Auswahl [1]: ').strip()=='2':
            files=sorted(DEST.glob('*/Karte.html'))
            if files: subprocess.run(['termux-open',str(files[-1])],check=False)
            else: print('Noch keine Karte gespeichert.')
            return
        place=input('Ort weltweit oder Breitengrad,Längengrad [Frankfurt am Main]: ').strip() or 'Frankfurt am Main'
        radius=float(input('Radius in km, 1–15 [3]: ').strip() or '3')
        if not math.isfinite(radius) or not 1<=radius<=15: raise ValueError('Radius muss zwischen 1 und 15 km liegen.')
        DEST.mkdir(parents=True,exist_ok=True)
        print('Tor startet. Alle folgenden Datenabrufe laufen ausschließlich darüber.')
        with tempfile.TemporaryDirectory(prefix='tor-',dir=APP) as td:
            with (APP/'tor.log').open('w') as log:
                proc=subprocess.Popen(['tor','--SocksPort','127.0.0.1:19050','--DataDirectory',td,'--Log','notice stdout'],stdout=log,stderr=log)
                try:
                    for _ in range(120):
                        if proc.poll() is not None: raise RuntimeError('Tor konnte nicht starten. Siehe ~/.local/share/zerogeo/tor.log')
                        if 'Bootstrapped 100%' in (APP/'tor.log').read_text(): break
                        time.sleep(1)
                    else: raise RuntimeError('Tor-Verbindung nach 120 Sekunden nicht bereit. Später erneut versuchen.')
                    if not json.loads(fetch('https://check.torproject.org/api/ip',timeout=45)).get('IsTor'):
                        raise RuntimeError('Tor-Prüfung fehlgeschlagen; Abbruch ohne Direktverbindung.')
                    try:
                        lat,lon=map(float,place.split(','))
                        if not(math.isfinite(lat) and math.isfinite(lon) and -90<=lat<=90 and -180<=lon<=180): raise ValueError()
                    except ValueError:
                        result=json.loads(fetch('https://nominatim.openstreetmap.org/search?'+urlencode({'q':place,'format':'jsonv2','limit':5})))
                        if not result: raise RuntimeError('Ort nicht gefunden. Koordinaten versuchen.')
                        for i,r in enumerate(result,1): print(i,r['display_name'])
                        pick=int(input('Ort wählen [1]: ').strip() or '1')
                        if not 1<=pick<=len(result): raise ValueError('Ungültige Ortsauswahl')
                        r=result[pick-1];lat,lon=float(r['lat']),float(r['lon']);place=r['display_name']
                    stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                    folder=DEST/stamp;folder.mkdir()
                    status={};features=[]
                    def save():
                        (folder/'Daten.geojson').write_text(json.dumps({'type':'FeatureCollection','features':features},ensure_ascii=False),encoding='utf-8')
                        (folder/'Status.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
                        (folder/'Karte.html').write_text(render(features,status,lat,lon,radius,place),encoding='utf-8')
                    for cat,selectors in CATEGORIES.items():
                        print('Lade:',cat,flush=True)
                        query='[out:json][timeout:90];('+''.join(s+f'(around:{int(radius*1000)},{lat},{lon});' for s in selectors)+');out geom;'
                        try:
                            data=json.loads(fetch('https://overpass-api.de/api/interpreter',query))
                            if data.get('remark'): raise RuntimeError(data['remark'])
                            if 'elements' not in data: raise RuntimeError('Ungültige Overpass-Antwort')
                            batch=[f for e in data['elements'] if (f:=feature(e,cat))]
                            features.extend(batch);status[cat]=f'{len(batch)} Einträge'
                        except Exception as e: status[cat]='ABRUF FEHLGESCHLAGEN: '+str(e)
                        save();time.sleep(2)
                    print('Lade historischen Meteoritenkatalog (wird 30 Tage zwischengespeichert).',flush=True)
                    try:
                        cache=APP/'meteorites.csv'
                        if not cache.exists() or time.time()-cache.stat().st_mtime>30*86400:
                            raw=fetch(NASA,timeout=240);batch=meteorites(raw,lat,lon,radius)
                            cache.write_bytes(raw)
                        else: batch=meteorites(cache.read_bytes(),lat,lon,radius)
                        features.extend(batch);status['Meteoritenfundorte']=f'{len(batch)} Einträge im historischen Katalog; Cache vom '+datetime.fromtimestamp(cache.stat().st_mtime).isoformat(timespec='seconds')
                    except Exception as e: status['Meteoritenfundorte']='ABRUF FEHLGESCHLAGEN: '+str(e)
                    save();print('\nGespeichert:',folder)
                    print('Karte.html im Dateimanager öffnen. GeoJSON und Abrufstatus liegen daneben.')
                    if input('Offline-Karte jetzt öffnen? [J/n]: ').lower()!='n': subprocess.run(['termux-open',str(folder/'Karte.html')],check=False)
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                        try: proc.wait(timeout=10)
                        except subprocess.TimeoutExpired: proc.kill();proc.wait()

if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: print('\nAbgebrochen. Bereits gespeicherte Teilergebnisse bleiben erhalten.')
    except Exception as e: print('\nFehler:',e)
