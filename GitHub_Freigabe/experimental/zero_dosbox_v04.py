#!/usr/bin/env python3
"""Zero Disc Manager v0.4 - Termux: discover, verify and safely copy PS1 discs.
No files are deleted or overwritten. DOSBox is only used for DOS programs.
"""
import os
import re
import json
import shutil
import subprocess
from pathlib import Path

HOME = Path.home()
BASE = HOME / 'ZeroDOS'
DRIVE = BASE / 'drive_c'
DEST = DRIVE / 'PS1_Musikspiel'
CONFIG = BASE / 'settings.json'
EXTS = {'.cue', '.bin', '.iso', '.img', '.chd', '.pbp'}
FILE_RE = re.compile(r'^\s*FILE\s+(?:"([^"]+)"|(\S+))\s+\S+', re.I | re.M)


def setup():
    DEST.mkdir(parents=True, exist_ok=True)
    if not CONFIG.exists():
        CONFIG.write_text(json.dumps({'cycles': 'auto', 'memory': 16}, indent=2))


def roots():
    candidates = [HOME / 'storage/shared', Path('/storage/emulated/0'), HOME / 'storage/downloads', HOME / 'storage/external-1']
    seen = set()
    for p in candidates:
        try:
            key = str(p.resolve())
            if p.is_dir() and key not in seen:
                seen.add(key)
                yield p
        except OSError:
            continue


def scan():
    result = {}
    # os.walk tolerates inaccessible Android directories better than recursive glob
    for root in roots():
        for folder, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            for name in files:
                p = Path(folder) / name
                if p.suffix.lower() in EXTS:
                    try:
                        result[str(p.resolve())] = p
                    except OSError:
                        pass
    return sorted(result.values(), key=lambda p: str(p).casefold())


def choose(items):
    if not items:
        print('Keine Disc-Dateien gefunden. termux-setup-storage ausfuehren und Speicher pruefen.')
        return None
    for i, p in enumerate(items, 1):
        print(f'{i:3} {p}')
    try:
        n = int(input('Dateinummer (0 = Abbruch): ').strip())
        return items[n - 1] if 1 <= n <= len(items) else None
    except ValueError:
        return None


def cue_info(path):
    raw = path.read_bytes()
    for encoding in ('utf-8-sig', 'cp932', 'cp1252'):
        try:
            content = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        content = raw.decode('utf-8', errors='replace')
    return content, [a or b for a, b in FILE_RE.findall(content)]


def resolve_track(cue, name, available):
    rel = Path(name.replace('\\', '/'))
    if rel.is_absolute() or '..' in rel.parts:
        return None
    direct = cue.parent / rel
    if direct.is_file():
        return direct
    # Match case-insensitively in the CUE directory, then all discovered files.
    local = [p for p in cue.parent.iterdir() if p.is_file() and p.name.casefold() == rel.name.casefold()]
    if len(local) == 1:
        return local[0]
    matches = [p for p in available if p.name.casefold() == rel.name.casefold()]
    return matches[0] if len(matches) == 1 else None


def copy_new(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        print('Bereits vorhanden (nicht ueberschrieben):', dst)
        return False
    try:
        with src.open('rb') as fin, dst.open('xb') as fout:
            shutil.copyfileobj(fin, fout, 1024 * 1024)
        print('Kopiert:', dst, f'({dst.stat().st_size} Bytes)')
        return True
    except (OSError, FileExistsError) as e:
        print('Kopierfehler:', e)
        return False


def import_disc(path, available):
    if path.suffix.lower() != '.cue':
        print('Einzeldatei gewaehlt:', path.name)
        if input('In Zielordner kopieren? (j/N): ').strip().lower() == 'j':
            copy_new(path, DEST / path.name)
        return
    try:
        content, refs = cue_info(path)
    except OSError as e:
        print('CUE-Lesefehler:', e)
        return
    if not refs:
        print('Keine FILE-Eintraege in CUE gefunden.')
        return
    tracks = []
    for name in refs:
        source = resolve_track(path, name, available)
        if source:
            print('Track gefunden:', source)
            tracks.append((name, source))
        else:
            print('FEHLT oder nicht eindeutig:', name)
    if len(tracks) != len(refs):
        print('Import gestoppt: Erst fehlende BIN-Dateien finden. Keine unvollstaendige Disc kopiert.')
        return
    # Keep every imported disc isolated; normalize track names to match copied files.
    folder = DEST / path.stem
    new_content = content
    for old_name, src in tracks:
        new_content = re.sub(r'(?im)^(\s*FILE\s+)(?:"' + re.escape(old_name) + r'"|' + re.escape(old_name) + r')(\s+\S+)',
                             lambda m: m.group(1) + '"' + src.name + '"' + m.group(2), new_content)
    print('Ziel:', folder)
    if input('Disc kopieren (Originale bleiben erhalten)? (j/N): ').strip().lower() != 'j':
        return
    for _, src in dict((str(src.resolve()), (name, src)) for name, src in tracks).values():
        copy_new(src, folder / src.name)
    if all((folder / src.name).is_file() and (folder / src.name).stat().st_size == src.stat().st_size for _, src in tracks):
        dst_cue = folder / path.name
        if not dst_cue.exists():
            try:
                with dst_cue.open('x', encoding='utf-8', newline='\n') as f:
                    f.write(new_content)
                print('CUE angepasst und gespeichert:', dst_cue)
            except OSError as e:
                print('CUE konnte nicht geschrieben werden:', e)
        else:
            print('CUE vorhanden; nicht ueberschrieben:', dst_cue)
    else:
        print('Track-Kopie nicht vollstaendig. CUE wurde nicht neu geschrieben.')


def verify():
    cues = sorted(p for p in DEST.rglob('*') if p.is_file() and p.suffix.lower() == '.cue')
    if not cues:
        print('Keine CUE im Zielordner:', DEST)
    for cue in cues:
        print('\nCUE:', cue)
        try:
            _, refs = cue_info(cue)
            for name in refs:
                rel = Path(name.replace('\\', '/'))
                valid = not rel.is_absolute() and '..' not in rel.parts
                track = cue.parent / rel
                print(('OK' if valid and track.is_file() else 'FEHLT') + ': ' + name)
        except OSError as e:
            print('Lesefehler:', e)


def launch_dosbox():
    exe = shutil.which('dosbox') or shutil.which('dosbox-x')
    if not exe:
        print('DOSBox nicht installiert. Das ist kein PlayStation-Emulator.')
        return
    print('DOSBox startet nur DOS-Software, keine PS1-Spiele.')
    subprocess.run([exe, '-c', f'mount c "{DRIVE}"', '-c', 'c:'], check=False)


def install_dosbox():
    """Offer a best-effort package install; never run installation silently."""
    existing = shutil.which('dosbox') or shutil.which('dosbox-x')
    if existing:
        print('DOSBox bereits gefunden:', existing)
        return
    pkg = shutil.which('pkg')
    if not pkg:
        print('Termux-Paketmanager pkg fehlt. Bitte in Termux starten.')
        return
    print('DOSBox benoetigt eine grafische Anzeige, z.B. Termux:X11.')
    print('PS1-Spiele wie Depth laufen NICHT in DOSBox.')
    print('Verfuegbare Pakete werden gesucht ...')
    try:
        result = subprocess.run([pkg, 'search', 'dosbox'], check=False)
        if result.returncode != 0:
            print('Paketsuche fehlgeschlagen. Pruefe Internet und Termux-Repositories.')
            return
        print('Falls kein dosbox-Paket angezeigt wird, fehlt es in deinen Repositories.')
        answer = input('Installation von dosbox versuchen? (j/N): ').strip().lower()
        if answer != 'j':
            print('Keine Installation ausgefuehrt.')
            return
        result = subprocess.run([pkg, 'install', 'dosbox'], check=False)
        if result.returncode != 0:
            print('Installation nicht erfolgreich. Kein automatischer Repository-Wechsel.')
        else:
            print('Installationsbefehl abgeschlossen.')
        exe = shutil.which('dosbox') or shutil.which('dosbox-x')
        print('DOSBox gefunden:' if exe else 'DOSBox weiterhin nicht gefunden:', exe or '')
    except OSError as exc:
        print('Fehler:', exc)


def main():
    setup()
    while True:
        print('\n=== ZERO DISC MANAGER v0.4 ===')
        print('1 - Android-Speicher durchsuchen')
        print('2 - CUE + BIN sicher importieren')
        print('3 - Importierte CUE-Dateien pruefen')
        print('4 - Zielordner anzeigen')
        print('5 - DOSBox starten (nur DOS, nicht PS1)')
        print('6 - DOSBox installieren / pruefen')
        print('0 - Beenden')
        choice = input('Auswahl: ').strip()
        if choice in ('1', '2'):
            print('Suche laeuft ...')
            found = scan()
            print(f'{len(found)} Disc-Dateien gefunden.')
            selected = choose(found)
            if choice == '2' and selected:
                import_disc(selected, found)
        elif choice == '3':
            verify()
        elif choice == '4':
            print(DEST)
        elif choice == '5':
            launch_dosbox()
        elif choice == '6':
            install_dosbox()
        elif choice == '0':
            break
        else:
            print('Ungueltige Auswahl.')


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('\nBeendet.')
