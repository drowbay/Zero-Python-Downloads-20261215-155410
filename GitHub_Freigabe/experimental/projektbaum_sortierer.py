#!/usr/bin/env python3
"""Sortiert vorhandene Python-Skripte nach Thema und Projekt (nur Kopien)."""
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
SOURCE = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else HOME / 'Zero_Skriptarchiv_v1'
SHARED = HOME / 'storage' / 'shared'
TARGET = (SHARED if SHARED.is_dir() else HOME) / 'Zero_Projektbaum'
IGNORE = {'.git', '.venv', 'venv', '__pycache__', 'site-packages', 'node_modules',
          'build', 'dist', '.gradle', '.idea', '.cache', 'tmp'}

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

def run():
    src = SOURCE.resolve()
    dst = TARGET.resolve()
    if not src.is_dir():
        print(f'QUELLORDNER FEHLT: {src}')
        print('Anderen Ordner angeben: python ~/projektbaum_sortierer.py /pfad/zu/deinen/scripts')
        return 1
    if src == dst:
        print('Quell- und Zielordner duerfen nicht identisch sein!')
        return 1
    dst.mkdir(parents=True, exist_ok=True)
    records = []
    counts = Counter()
    errors = []
    for folder, dirs, files in os.walk(src, followlinks=False):
        here = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in IGNORE and not (here / d).is_symlink()
                         and (here / d).resolve() != dst and dst not in (here / d).resolve().parents)
        for filename in sorted(files):
            original = here / filename
            if original.suffix.lower() != '.py' or original.is_symlink():
                continue
            rel = original.relative_to(src)
            try:
                with original.open('r', encoding='utf-8', errors='ignore') as fp:
                    head = fp.read(10000)
                theme, project = classify(rel, head)
                folder_out = dst / theme / project
                destination = folder_out / rel
                fingerprint = sha256(original)
                if destination.exists() and sha256(destination) != fingerprint:
                    destination = destination.with_name(destination.stem + '_' + fingerprint[:8] + destination.suffix)
                if destination.exists() and sha256(destination) == fingerprint:
                    status = 'schon_da'
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(original, destination)
                    status = 'kopiert'
                records.append((theme, project, str(original), str(destination), fingerprint[:12], status))
                counts[theme] += 1
            except (OSError, PermissionError) as exc:
                errors.append(f'{original}: {exc}')
    with (dst / 'datei_index.csv').open('w', encoding='utf-8', newline='') as fp:
        writer = csv.writer(fp, delimiter=';')
        writer.writerow(('Thema', 'Projekt', 'Quelle', 'Kopie', 'SHA256_Anfang', 'Status'))
        writer.writerows(records)
    lines = ['Zero Projektbaum', '=' * 18, f'Quelle: {src}', f'Ziel: {dst}',
             f'Python-Dateien: {len(records)}', '', 'Themen:']
    lines += [f'  {theme}: {count}' for theme, count in sorted(counts.items())]
    lines += ['', 'Ordnerbaum:']
    for folder, dirs, files in os.walk(dst):
        dirs[:] = sorted(d for d in dirs if d not in IGNORE)
        level = len(Path(folder).relative_to(dst).parts)
        lines.append('  ' * level + Path(folder).name + '/')
        for name in sorted(files):
            if name.endswith('.py'):
                lines.append('  ' * (level + 1) + name)
    if errors:
        lines += ['', 'Nicht lesbare Dateien:'] + errors
    (dst / 'projektbaum.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines[:8 + len(counts)]))
    print(f'\nFERTIG! Originaldateien unveraendert.\nIndex: {dst / "datei_index.csv"}\nBaum: {dst / "projektbaum.txt"}')
    if errors:
        print(f'Warnung: {len(errors)} Datei(en) konnten nicht verarbeitet werden.')
    return 0

if __name__ == '__main__':
    sys.exit(run())
