#!/usr/bin/env python3
"""Projektbaum V2: Findet Skripte in Termux und im Android-Speicher; kopiert nur auf Wunsch."""
from pathlib import Path
from collections import Counter
import csv
import hashlib
import os
import re
import shutil
import sys
import unicodedata

HOME = Path.home()
SHARED = HOME / 'storage' / 'shared'
TARGET = (SHARED if SHARED.is_dir() else HOME) / 'Zero_Projektbaum'
IGNORE = {'.git', '.venv', 'venv', '__pycache__', 'site-packages', 'node_modules',
          'build', 'dist', '.gradle', '.idea', '.cache', 'tmp', 'android'}

# Die erste passende Projektkennung bestimmt Projektname UND Thema.
PROJECTS = [
    ('Zero_Music_Studio', '01_Musik_Audio', ('zeromusicstudio', 'zeromusic', 'zeropulse', 'sequencer', 'serummusic')),
    ('Beatz_AI', '01_Musik_Audio', ('beatzai',)),
    ('PoPPi_Arena', '02_Spiele', ('poppiarena', 'poppi', 'holocore')),
    ('Sternatlas', '03_Astronomie_UAP', ('sternatlas', 'starcharts', 'starchart')),
    ('UAP_Medien', '03_Astronomie_UAP', ('uapmedien', 'uapanalyse', 'uap', 'ufo')),
    ('Weltraum_3D', '03_Astronomie_UAP', ('space3d', 'orion3d', 'jupiter3d', 'planetarium')),
    ('Solar_Ray_Lab', '04_Physik_Chemie', ('solarraylab', 'solar_ray', 'solarstrahl')),
    ('Kalium_Ionen', '04_Physik_Chemie', ('kalium', 'ionentransport', 'membranmodul')),
    ('Barrel_PNA', '04_Physik_Chemie', ('barrelpna', 'barrel_pna')),
    ('Lumi_Zero', '07_KI_Sprache', ('lumye', 'lumiundzero', 'lumizero')),
]
THEMES = [
    ('01_Musik_Audio', 'musik music midi beat sequencer synthesizer synth sound audio wav mp3 ogg ton klang drum serum melody rhythm zero_music studio'),
    ('02_Spiele', 'spiel game gaming poppi arena unity godot pygame holocore schere stein papier arcade player level gegner'),
    ('03_Astronomie_UAP', 'astronomie astronomy uap ufo stern star asteroid meteor planet orion jupiter orbit galaxy kosmos cosmos telescope teleskop konstellation weltraum'),
    ('04_Physik_Chemie', 'physik physics chemie chemistry kalium ion ionen membran elektrochemie energie thermodynamik relativitaet quanten photon strahlung masse schwerkraft solarray'),
    ('05_Bild_Video_Messung', 'bild image video foto photo picture frame pixel opencv camera kamera objekt messung track detection vision'),
    ('06_Android_Windows_Termux', 'termux android windows apk exe gradle adb java samsung widget rclone dropbox onedrive shell powershell desktop gui usb'),
    ('07_KI_Sprache', 'kuenstlicheintelligenz kuenstlich ai ki llm gpt chatbot agent voice sprache speech texttospeech tts recognition dialog lumi'),
    ('08_Daten_Visualisierung', 'daten data csv database sqlite pandas numpy diagramm graph chart plot statistik analyze analyse analytics visualisierung'),
    ('09_Automatisierung_Tools', 'automation automatisierung backup archivier zip archive organizer sortieren sort filter helper utils skript script download rename kopieren'),
]

def normalize(value):
    value = unicodedata.normalize('NFKD', str(value)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', value)

def compact(value):
    return normalize(value).replace(' ', '')

def match(text, word):
    word = normalize(word).strip()
    if len(word) <= 3:
        return bool(re.search(r'(?<![a-z0-9])' + re.escape(word) + r'(?![a-z0-9])', text))
    return word in text

def safe_folder(name):
    name = re.sub(r'[^\w.-]+', '_', name, flags=re.UNICODE).strip('._')
    return name[:65] or 'Unbenannt'

def classify(relative, header):
    path_text = normalize(relative)
    path_flat = compact(relative)
    for project, theme, patterns in PROJECTS:
        if any(compact(p) in path_flat for p in patterns):
            return theme, project
    content = normalize(header)
    scores = {theme: sum(5 for w in words.split() if match(path_text, w))
              + sum(1 for w in words.split() if match(content, w))
              for theme, words in THEMES}
    theme = max(scores, key=scores.get)
    if scores[theme] == 0:
        theme = '99_Noch_Zuordnen'
    generic = {'src', 'python', 'scripts', 'skripte', 'code', 'lib', 'modules', 'module', 'app'}
    parent = relative.parent.name if len(relative.parts) > 1 else ''
    if parent and parent.lower() not in generic:
        project = parent
    else:
        project = relative.stem
        project = re.sub(r'(?i)(?:[_.-]v?\d+(?:[_.-]\d+)*)+$', '', project)
        project = re.sub(r'(?i)(?:[_.-](?:main|test|core|helper|utils|final|backup|update|neu))+$', '', project)
    return theme, safe_folder(project)

def sha256(file):
    h = hashlib.sha256()
    with file.open('rb') as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def find_scripts(roots, destination):
    scripts = []
    errors = []
    seen = set()
    for root_name, root in roots:
        if not root.is_dir():
            errors.append(f'Quellordner fehlt oder ist nicht erreichbar: {root}')
            continue
        print(f'Durchsuche {root_name}: {root}', flush=True)
        def onerror(error):
            if len(errors) < 30:
                errors.append(str(error))
        for folder, dirs, files in os.walk(root, followlinks=False, onerror=onerror):
            here = Path(folder)
            kept = []
            for d in sorted(dirs):
                path = here / d
                if d.lower() in IGNORE or path.is_symlink():
                    continue
                try:
                    resolved = path.resolve()
                except OSError:
                    continue
                if resolved == destination or destination in resolved.parents:
                    continue
                kept.append(d)
            dirs[:] = kept
            for fn in sorted(files):
                if not fn.lower().endswith('.py'):
                    continue
                full = here / fn
                if full.is_symlink() or not full.is_file():
                    continue
                try:
                    unique = str(full.resolve())
                except OSError:
                    continue
                if unique in seen:
                    continue
                seen.add(unique)
                scripts.append((root_name, root, full))
    return scripts, errors

def run():
    args = set(sys.argv[1:])
    valid = {'--sort', '--scan', '--help'}
    if args - valid or '--help' in args:
        print('Aufruf: python ~/projektbaum_sortierer_v2.py [--scan | --sort]')
        print('Ohne Option: nur Fundstellen anzeigen; --sort: Kopien anlegen.')
        return 0 if args <= valid else 1
    should_copy = '--sort' in args
    dst = TARGET.resolve()
    roots = [('Termux_Home', HOME.resolve())]
    if SHARED.exists():
        roots.append(('Android_Speicher', SHARED.resolve()))
    else:
        print('HINWEIS: Kein Android-Speicher gefunden. Erst termux-setup-storage ausfuehren.')
    scripts, errors = find_scripts(roots, dst)
    dst.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    rows = []
    listing = ['Fundstellen Python (.py)', '=======================']
    for root_name, root, original in scripts:
        rel = original.relative_to(root)
        try:
            with original.open('r', encoding='utf-8', errors='replace') as fp:
                head = fp.read(10000)
            theme, project = classify(rel, head)
            counts[theme] += 1
            if should_copy:
                fingerprint = sha256(original)
                dest = dst / theme / project / root_name / rel
                if dest.exists() and sha256(dest) != fingerprint:
                    dest = dest.with_name(f'{dest.stem}_{fingerprint[:8]}{dest.suffix}')
                if dest.exists() and sha256(dest) == fingerprint:
                    status = 'bereits_vorhanden'
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(original, dest)
                    status = 'kopiert'
                target_str = str(dest)
                short_hash = fingerprint[:12]
            else:
                status = 'gefunden'
                short_hash = ''
                target_str = ''
            rows.append((theme, project, str(original), target_str, short_hash, status))
            listing.append(f'{theme} / {project} -> {original}')
        except (OSError, PermissionError) as exc:
            errors.append(f'{original}: {exc}')
    listing += ['', f'Gefundene Python-Dateien: {len(rows)}']
    listing += [f'{k}: {v}' for k, v in sorted(counts.items())]
    if errors:
        listing += ['', 'Nicht erreichbare Fundstellen / Fehler:'] + errors
    (dst / 'fundstellen.txt').write_text('\n'.join(listing) + '\n', encoding='utf-8')
    print(f'\nGefundene Python-Dateien: {len(rows)}')
    for theme, count in sorted(counts.items()):
        print(f'  {theme}: {count}')
    print(f'Fundstellen: {dst / "fundstellen.txt"}')
    if should_copy:
        with (dst / 'datei_index.csv').open('w', encoding='utf-8', newline='') as fp:
            writer = csv.writer(fp, delimiter=';')
            writer.writerow(('Thema', 'Projekt', 'Quelle', 'Kopie', 'SHA256_Anfang', 'Status'))
            writer.writerows(rows)
        tree = ['Zero Projektbaum V2', '=================',
                'Quellen: Termux-HOME und Android-Speicher',
                f'Ziel: {dst}', f'Python-Dateien: {len(rows)}', '', 'Themen:']
        tree += [f'  {theme}: {count}' for theme, count in sorted(counts.items())]
        tree += ['', 'Ordnerbaum:']
        for folder, dirs, files in os.walk(dst):
            dirs[:] = sorted(d for d in dirs if d.lower() not in IGNORE)
            level = len(Path(folder).relative_to(dst).parts)
            tree.append('  ' * level + Path(folder).name + '/')
            for name in sorted(files):
                if name.lower().endswith('.py'):
                    tree.append('  ' * (level + 1) + name)
        if errors:
            tree += ['', 'Hinweise:'] + errors
        (dst / 'projektbaum.txt').write_text('\n'.join(tree) + '\n', encoding='utf-8')
        print('Kopien erstellt; Originale unveraendert!')
        print(f'Index: {dst / "datei_index.csv"}')
        print(f'Projektbaum: {dst / "projektbaum.txt"}')
    else:
        print('Noch keine Kopien erstellt. Zum Sortieren --sort anhaengen.')
    if errors:
        print(f'Hinweis: {len(errors)} Verzeichnis- oder Lesefehler. Details in fundstellen.txt')
    print('Hinweis: Skripte innerhalb von ZIP-Dateien werden nicht mitgezaehlt.')
    return 0

if __name__ == '__main__':
    sys.exit(run())
