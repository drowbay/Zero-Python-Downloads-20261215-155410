from pathlib import Path
import shutil
import hashlib

root = Path("/storage/emulated/0")
ziel = Path.home() / "zero/archive"
ziel.mkdir(parents=True, exist_ok=True)

muster = ("rtool", "lumye", "call_tool")
dateien = []
fehler = []

def sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

for p in root.rglob("*"):
    try:
        if not p.is_file():
            continue
        if not any(x in str(p).lower() for x in muster):
            continue
        dateien.append(p)
    except (OSError, PermissionError):
        continue

print("Gefundene Dateien:", len(dateien))
print("Archiv:", ziel)
antwort = input("Kopieren starten? (ja/nein): ")

if antwort.lower() != "ja":
    print("Abgebrochen.")
    raise SystemExit

ok = 0

for p in dateien:
    try:
        rel = p.relative_to(root)
        neu = ziel / rel
        neu.parent.mkdir(parents=True, exist_ok=True)

        if neu.exists():
            if sha256(p) == sha256(neu):
                print("Bereits vorhanden:", rel)
                continue
            print("Konflikt, übersprungen:", rel)
            continue

        shutil.copy2(p, neu)

        if sha256(p) != sha256(neu):
            neu.unlink()
            raise ValueError("Hashvergleich fehlgeschlagen")

        ok += 1
        print("OK:", rel)

    except Exception as e:
        fehler.append((str(p), str(e)))

print("\nArchivierung abgeschlossen")
print("Neu kopiert:", ok)
print("Fehler:", len(fehler))

for pfad, meldung in fehler:
    print("FEHLER:", pfad, meldung)
