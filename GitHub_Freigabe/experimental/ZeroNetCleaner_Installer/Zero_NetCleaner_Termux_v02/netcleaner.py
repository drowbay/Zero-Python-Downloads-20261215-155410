#!/usr/bin/env python3
"""Zero NetCleaner — reversible local file quarantine & Dropbox backup for Termux."""
import argparse
import csv
import fcntl
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

APP = "ZERO NETCLEANER v0.2"
ROOT = Path(os.environ.get("ZERO_CLEANER_ROOT", str(Path.home() / "ZeroNetCleaner"))).expanduser().resolve()
INBOX = Path(os.environ.get("ZERO_CLEANER_INBOX", str(Path.home() / "storage/downloads/ZeroNetCleaner_Eingang"))).expanduser().resolve()
BACKUPS = ROOT / "backups"
QUARANTINE = ROOT / "quarantine"
CSV_FILE = BACKUPS / "locked_backup.csv"
LOCK_FILE = BACKUPS / ".manifest.lock"
FIELDS = ["zeit_utc", "ereignis", "vorgang_id", "originalpfad", "sicherungsdatei", "bytes", "sha256", "hinweis"]
MAX_FILES = 3000
MAX_SIZE = 512 * 1024 * 1024  # Don't unexpectedly copy gigantic files.


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init():
    if INBOX == ROOT or ROOT in INBOX.parents or INBOX in ROOT.parents:
        raise RuntimeError("Eingang und Sicherungsverzeichnis duerfen sich nicht ueberlappen.")
    for path in (ROOT, BACKUPS, QUARANTINE, INBOX):
        path.mkdir(parents=True, exist_ok=True)
    if not CSV_FILE.exists():
        with CSV_FILE.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(FIELDS)
            f.flush()
            os.fsync(f.fileno())
        CSV_FILE.chmod(0o400)
    LOCK_FILE.touch(exist_ok=True)
    try:
        LOCK_FILE.chmod(0o600)
        QUARANTINE.chmod(0o700)
        BACKUPS.chmod(0o700)
    except PermissionError:
        pass


@contextmanager
def locked_manifest():
    init()
    with LOCK_FILE.open("r+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def append_event(event, uid, original, stored, size, sha, note=""):
    # The ordinary file is read-only for the user; the owner-controlled script
    # briefly enables writing. This is NOT cryptographic immutability.
    CSV_FILE.chmod(0o600)
    try:
        with CSV_FILE.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([now(), event, uid, str(original), str(stored), size, sha, note])
            f.flush()
            os.fsync(f.fileno())
    finally:
        CSV_FILE.chmod(0o400)


def hash_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def candidates():
    init()
    num = 0
    for root, dirs, files in os.walk(INBOX, topdown=True, followlinks=False):
        dirs[:] = [d for d in sorted(dirs) if not (Path(root)/d).is_symlink()]
        for name in sorted(files):
            item = Path(root)/name
            if item.is_symlink() or not item.is_file():
                continue
            try:
                size = item.stat().st_size
            except OSError:
                continue
            if size > MAX_SIZE:
                print(f"  Uebersprungen (>512 MiB): {item}")
                continue
            yield item, size
            num += 1
            if num >= MAX_FILES:
                print(f"Stopp: mehr als {MAX_FILES} Dateien. Bitte Eingang verkleinern.")
                return


def scan():
    all_items = list(candidates())
    print(f"{APP} | VORSCHAU - nichts wird verschoben\nEingang: {INBOX}")
    for path, size in all_items[:30]:
        print(f"  {size:>10} B  {path.relative_to(INBOX)}")
    if len(all_items) > 30:
        print(f"  ... und {len(all_items) - 30} weitere Dateien")
    print(f"Dateien: {len(all_items)}, Volumen: {sum(s for _,s in all_items):,} Bytes")
    print("Hinweis: Es wird ausschliesslich der ZeroNetCleaner_Eingang verarbeitet.")


def clean():
    with locked_manifest():
        files = list(candidates())
        if not files:
            print("Keine Dateien im Eingang. Es wurde nichts entfernt.")
            return
        ok = errors = 0
        for path, size in files:
            uid = uuid.uuid4().hex
            # No source names in quarantine folder IDs; original basename retained.
            itemdir = QUARANTINE / uid
            dst = itemdir / path.name
            tmp = itemdir / (".partial-" + uuid.uuid4().hex)
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                digest = hash_file(path)
                itemdir.mkdir(mode=0o700)
                append_event("ANGEKUENDIGT", uid, path, dst, size, digest)
                with path.open("rb") as fsrc, tmp.open("xb") as fdst:
                    shutil.copyfileobj(fsrc, fdst, length=1024 * 1024)
                    fdst.flush()
                    os.fsync(fdst.fileno())
                if hash_file(tmp) != digest:
                    raise RuntimeError("Pruefsummenvergleich fehlgeschlagen, Original bleibt erhalten")
                os.replace(tmp, dst)
                # Verify source unchanged before removing, safe if external process touched it.
                if hash_file(path) != digest:
                    append_event("NUR_KOPIERT", uid, path, dst, size, digest, "Quelle veraendert; nicht geloescht")
                    print(f"NUR KOPIERT: {path.name} (Quelldatei geaendert)")
                else:
                    try:
                        path.unlink()
                        append_event("QUARANTAENE", uid, path, dst, size, digest)
                        print(f"GESICHERT: {path.name} -> {uid[:8]}")
                    except OSError as e:
                        append_event("NUR_KOPIERT", uid, path, dst, size, digest, f"Quelle verblieben: {e}")
                        print(f"NUR KOPIERT: {path.name} (Quelle konnte nicht entfernt werden)")
                ok += 1
            except Exception as exc:
                errors += 1
                if tmp.exists():
                    tmp.unlink()
                append_event("FEHLER", uid, path, dst, size, "", str(exc))
                print(f"FEHLER: {path.name}: {exc}")
        print(f"Fertig. Gesicherte Vorgaenge: {ok}, Fehler: {errors}")
        print(f"Manifest (nur lesbar): {CSV_FILE}")
        print(f"Dateiinhalte: {QUARANTINE}")


def read_events():
    init()
    with CSV_FILE.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def eligible_restore():
    # Last event state wins; QUARANTAENE and NUR_KOPIERT can be restored.
    states = {}
    for r in read_events():
        states[r["vorgang_id"]] = r
    return [(uid, r) for uid, r in states.items() if r["ereignis"] in {"QUARANTAENE", "NUR_KOPIERT"} and Path(r["sicherungsdatei"]).exists()]


def restore():
    with locked_manifest():
        rows = eligible_restore()
        if not rows:
            print("Nichts zum Wiederherstellen vorhanden.")
            return
        print("Wiederherstellbare Dateien:")
        for n, (_, row) in enumerate(rows[-25:], start=1):
            print(f" {n:2}. {Path(row['originalpfad']).name} | {row['bytes']} B | {row['vorgang_id'][:8]}")
        subset = rows[-25:]
        choice = input("Nummer zum Wiederherstellen (0 = abbrechen): ").strip()
        if not choice.isdigit() or int(choice) not in range(1, len(subset)+1):
            print("Abgebrochen.")
            return
        uid, row = subset[int(choice)-1]
        src = Path(row["sicherungsdatei"])
        dst = Path(row["originalpfad"])
        if not src.is_file() or src.is_symlink():
            print("Sicherungsdatei nicht gueltig.")
            return
        if hash_file(src) != row["sha256"]:
            print("ACHTUNG: Hash mismatch, Wiederherstellung gestoppt.")
            return
        if dst.exists():
            dst = dst.with_name(dst.name + ".wiederhergestellt_" + uid[:8])
        dst.parent.mkdir(parents=True, exist_ok=True)
        # Copy first and keep quarantine until verified.
        temp = dst.with_name("." + dst.name + ".restorepart")
        try:
            with src.open("rb") as fsrc, temp.open("xb") as fdst:
                shutil.copyfileobj(fsrc, fdst)
                fdst.flush()
                os.fsync(fdst.fileno())
            if hash_file(temp) != row["sha256"]:
                raise RuntimeError("Pruefsumme beim Zurueckkopieren falsch")
            os.replace(temp, dst)
        except Exception:
            temp.unlink(missing_ok=True)
            raise
        # Keep backup file (no destructive rollback). Log separately.
        append_event("WIEDERHERGESTELLT", uid, row["originalpfad"], src, row["bytes"], row["sha256"], f"Kopie unter {dst}")
        print(f"WIEDERHERGESTELLT: {dst} (Quarantaene bleibt erhalten)")


def sync():
    init()
    remote = os.environ.get("ZERO_CLEANER_REMOTE", "ghostfriend:ZeroNetCleaner")
    if ":" not in remote or remote.startswith(":"):
        print("Ungueltiges rclone-Ziel.")
        return 1
    if not shutil.which("rclone"):
        print("rclone fehlt. In Termux: pkg install rclone")
        return 1
    configured = subprocess.run(["rclone", "listremotes"], capture_output=True, text=True)
    if configured.returncode or remote.split(":")[0] + ":" not in configured.stdout.splitlines():
        print(f"Dropbox remote '{remote.split(':')[0]}' nicht vorhanden. Pruefe rclone config.")
        return 1
    print(f"Dropbox-Ziel: {remote}")
    print("Es werden die CSV UND alle gesicherten Dateiinhalte hochgeladen!")
    if input("Upload starten? Tippe JA: ").strip() != "JA":
        print("Abgebrochen, nichts hochgeladen.")
        return 0
    # Only copy: no remote deletions. First transfer files, then manifest.
    for cmd in (["rclone", "copy", str(QUARANTINE), remote + "/quarantine", "--checksum"],
                ["rclone", "copyto", str(CSV_FILE), remote + "/locked_backup.csv"]):
        ret = subprocess.run(cmd)
        if ret.returncode:
            print(f"Dropbox-Upload fehlgeschlagen, Code {ret.returncode}. Lokale Sicherung bleibt erhalten.")
            return ret.returncode
    print(f"Dropbox erfolgreich synchronisiert: {remote}/locked_backup.csv + quarantine/")
    return 0


def status():
    init()
    events = read_events()
    restored = sum(r["ereignis"] == "WIEDERHERGESTELLT" for r in events)
    items = list(candidates())
    q = sum(1 for p in QUARANTINE.iterdir() if p.is_dir())
    print(APP)
    print(f"Eingang: {INBOX} ({len(items)} Dateien)")
    print(f"Quarantaene: {q} Sicherungsverzeichnisse")
    print(f"Wiederherstellungen: {restored}")
    print(f"CSV: {CSV_FILE} (nur lesbar; keine Verschluesselung)")
    print(f"Dropbox remote: {os.environ.get('ZERO_CLEANER_REMOTE', 'ghostfriend:ZeroNetCleaner')}")


def network():
    try:
        socket.getaddrinfo("example.com", 443)
        print("DNS-Aufloesung funktioniert. Das ist KEIN Malware-Scan.")
    except OSError as exc:
        print(f"DNS-Verbindung derzeit nicht nachweisbar: {exc}")


def main():
    p = argparse.ArgumentParser(description=APP)
    p.add_argument("command", choices=["init", "scan", "clean", "restore", "backup", "status", "network"])
    args = p.parse_args()
    try:
        return {"init": init, "scan": scan, "clean": clean, "restore": restore,
                "backup": sync, "status": status, "network": network}[args.command]() or 0
    except (PermissionError, OSError, RuntimeError) as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
