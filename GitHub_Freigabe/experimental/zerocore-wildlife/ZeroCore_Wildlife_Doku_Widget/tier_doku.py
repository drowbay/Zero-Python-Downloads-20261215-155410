#!/usr/bin/env python3
"""ZeroCore Wildlife Doku: Wikimedia Commons image search and metadata archive."""
import json, os, re, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
OUT = HOME / 'storage' / 'downloads' / 'Tierdokumentation'
API = 'https://commons.wikimedia.org/w/api.php'
SEARCHES = [
 ('Kanada', 'wildlife Canada 2025 2026'), ('Alaska', 'wildlife Alaska 2025 2026'),
 ('Arktis', 'Arctic wildlife 2025 2026'), ('Antarktis', 'Antarctica penguins 2025 2026'),
 ('Neuseeland', 'New Zealand wildlife 2025 2026'), ('Australien', 'Australian wildlife 2025 2026'),
 ('Afrika', 'African wildlife 2025 2026'), ('Japan', 'Japan wildlife 2025 2026'),
 ('Korea', 'Korea wildlife 2025 2026'), ('China', 'China wildlife 2025 2026'),
 ('Malediven', 'Maldives marine wildlife 2025 2026'), ('Kanaren', 'Canary Islands wildlife 2025 2026'),
 ('Grönland', 'Greenland wildlife 2025 2026'), ('Island', 'Iceland wildlife 2025 2026'),
 ('Galapagos', 'Galapagos wildlife 2025 2026'), ('Madagaskar', 'Madagascar wildlife 2025 2026'),
 ('Amazonas', 'Amazon rainforest wildlife 2025 2026'),
]
USER_AGENT = 'ZeroCoreWildlifeDoku/0.1 (educational personal photo archive; Wikimedia Commons API)'

def request(params):
    url = API + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)

def clean_html(s):
    return re.sub(r'<[^>]*>', '', s or '').strip()

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    index_path = OUT / 'quellen.json'
    try:
        existing = json.loads(index_path.read_text(encoding='utf-8')) if index_path.exists() else []
        if not isinstance(existing, list): existing = []
    except (ValueError, OSError): existing = []
    seen = {e.get('title') for e in existing if isinstance(e, dict)}
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    count = 0
    # One or two fresh candidates per region, capped to 17 downloads per run.
    for region, query in SEARCHES:
        if count >= 17: break
        print('Suche:', region, flush=True)
        try:
            data = request({'action':'query','generator':'search','gsrsearch':query+' filetype:bitmap',
                'gsrnamespace':6,'gsrlimit':8,'prop':'imageinfo','iiprop':'url|extmetadata|timestamp|size',
                'iiurlwidth':1200,'format':'json','formatversion':2})
            pages = data.get('query', {}).get('pages', [])
            for page in pages:
                title = page.get('title','')
                if title in seen: continue
                info = (page.get('imageinfo') or [{}])[0]
                image_url = info.get('thumburl') or info.get('url')
                if not image_url: continue
                # Avoid large files and unsupported formats.
                ext = urllib.parse.urlparse(image_url).path.lower()
                if not any(ext.endswith(x) for x in ('.jpg','.jpeg','.png','.webp')): continue
                meta = info.get('extmetadata') or {}
                def m(k): return clean_html((meta.get(k) or {}).get('value',''))
                date_taken = m('DateTimeOriginal') or m('DateTime') or None
                # Search is recent-biased; metadata may not establish when image was taken.
                filename = re.sub(r'[^A-Za-z0-9_.-]+','_',title.replace('File:',''))[:85]
                filename = f'{region}_{page.get("pageid",0)}_{filename}'
                target = OUT / filename
                req = urllib.request.Request(image_url, headers={'User-Agent': USER_AGENT})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    ctype = resp.headers.get('Content-Type','')
                    if not ctype.startswith('image/'): continue
                    payload = resp.read(5_000_001)
                if len(payload) > 5_000_000: continue
                target.write_bytes(payload)
                entry = {'region':region,'title':title,'file':filename,
                         'commons_page':info.get('descriptionurl') or 'https://commons.wikimedia.org/wiki/'+urllib.parse.quote(title.replace(' ','_')),
                         'author':m('Artist'),'license':m('LicenseShortName'),'license_url':m('LicenseUrl'),
                         'description':m('ImageDescription')[:500], 'date_taken_if_available':date_taken,
                         'uploaded_at':info.get('timestamp'), 'downloaded_at':today,
                         'note':'Suchbegriff mit 2025/2026; Aufnahmedatum nur soweit in Metadaten belegt.'}
                existing.append(entry); seen.add(title); count += 1
                print('  Gespeichert:', filename, flush=True)
                break
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            print('  Übersprungen:', str(e)[:150], flush=True)
        time.sleep(0.3)
    index_path.write_text(json.dumps(existing,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Fertig: {count} neue Bilder. Ordner: {OUT}')
    print('Bilddatum prüfen: Suchbegriffe allein beweisen keine Aktualität.')

if __name__ == '__main__': main()
