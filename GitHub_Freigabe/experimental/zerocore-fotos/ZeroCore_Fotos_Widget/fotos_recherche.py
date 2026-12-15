#!/usr/bin/env python3
"""ZeroCore Fotoarchiv: öffentliche Wikimedia-Commons-Bilder mit Quellenangaben."""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

DEST = Path.home() / 'storage' / 'downloads' / 'Fotos'
API = 'https://commons.wikimedia.org/w/api.php'
QUERIES = ['CIA historical photograph', 'intelligence agency historical photograph', 'Bletchley Park historical photograph']
MAX_PER_RUN = 9
USER_AGENT = 'ZeroCorePhotoResearch/0.1 (personal educational archive research)'

def request_json(params):
    url = API + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=35) as r:
        return json.load(r)

def safe_name(s):
    s = re.sub(r'[^\w.\-]+', '_', s, flags=re.UNICODE).strip('_.')
    return s[:110] or 'foto'

def main():
    DEST.mkdir(parents=True, exist_ok=True)
    records = []
    count = 0
    for query in QUERIES:
        print('Suche:', query, flush=True)
        data = request_json({'action':'query','generator':'search','gsrsearch':query+' filetype:bitmap', 'gsrnamespace':6,'gsrlimit':10,'prop':'imageinfo','iiprop':'url|extmetadata|mime','iiurlwidth':1600,'format':'json'})
        pages = data.get('query', {}).get('pages', {})
        for page in pages.values():
            if count >= MAX_PER_RUN:
                break
            infos = page.get('imageinfo', [])
            if not infos:
                continue
            info = infos[0]
            if not info.get('mime','').startswith('image/'):
                continue
            url = info.get('thumburl') or info.get('url')
            if not url or not url.startswith('https://'):
                continue
            title = page.get('title', 'File:foto')
            filename = safe_name(title.replace('File:', '', 1))
            if info.get('thumburl'):
                filename = safe_name(Path(filename).stem) + '_preview.jpg' if info.get('thumbmime','image/jpeg') == 'image/jpeg' else safe_name(Path(filename).stem) + '_preview.png'
            target = DEST / filename
            if target.exists():
                continue
            try:
                req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
                with urllib.request.urlopen(req, timeout=45) as response:
                    if int(response.headers.get('Content-Length','0')) > 12_000_000:
                        print('Übersprungen (zu groß):', title)
                        continue
                    payload = response.read(12_000_001)
                if len(payload) > 12_000_000:
                    print('Übersprungen (zu groß):', title)
                    continue
                target.write_bytes(payload)
                meta = info.get('extmetadata', {})
                def field(k): return meta.get(k, {}).get('value', '')
                records.append({'datei':filename,'titel':title,'suche':query,'dateiseite':info.get('descriptionurl',''),'bild_url':url,'lizenz':field('LicenseShortName'),'lizenz_url':field('LicenseUrl'),'urheber':field('Artist'),'beschreibung_html':field('ImageDescription'),'attribution_html':field('AttributionRequired')})
                count += 1
                print('Gespeichert:', filename, flush=True)
                time.sleep(0.4)
            except Exception as exc:
                print('Download fehlgeschlagen:', title, str(exc), flush=True)
        if count >= MAX_PER_RUN:
            break
    manifest = DEST / ('quellen_' + time.strftime('%Y%m%d_%H%M%S') + '.json')
    manifest.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\nFertig:', count, 'neue Bilder. Ordner:', DEST)
    print('Quellen:', manifest.name)
    print('Lizenz und Namensnennung vor Weiterverwendung prüfen.')

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('Fehler:', exc)
        raise SystemExit(1)
