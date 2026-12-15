#!/usr/bin/env python3
"""Lumÿè Call Tool v0.1: lokale Forschungslinks + rclone/Dropbox + Android-Teilen.
Keine Tokens in diesem Projekt. Keine automatischen Cloud-Uploads.
"""
import argparse
import hashlib
import html
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

APPDIR = Path(__file__).resolve().parent
SITES_PATH = APPDIR / "sites.json"
REMOTE_NAME = os.getenv("LUMYE_RCLONE_REMOTE", "ghostfriend").strip().rstrip(":")
CLOUD_FOLDER = "Zero_Call_Studio/Inbox"
EXPORT_DIR = Path.home() / "storage" / "downloads" / "Lumye_Call_Exports"
VERSION = "0.1.0"


def remote():
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", REMOTE_NAME):
        raise ValueError("Ungültiger rclone-Remote-Name")
    return REMOTE_NAME + ":"


def entries():
    data = json.loads(SITES_PATH.read_text(encoding="utf-8"))
    for x in data:
        parsed = urlparse(x["url"])
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("Nur HTTPS-Webseiten erlaubt")
    return data


def run(args, timeout=60):
    try:
        return subprocess.run(args, text=True, capture_output=True, timeout=timeout,
                              check=False)
    except FileNotFoundError as e:
        raise RuntimeError(f"Programm fehlt: {args[0]}") from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("Zeitlimit erreicht (Netzwerk prüfen)") from e


def check_program(name):
    if not shutil.which(name):
        raise RuntimeError(f"{name} fehlt. In Termux: pkg install {name}")


def require_dropbox():
    check_program("rclone")
    names = run(["rclone", "listremotes"], 12)
    if names.returncode != 0:
        raise RuntimeError((names.stderr or "rclone listremotes fehlgeschlagen").strip())
    if remote() not in names.stdout.splitlines():
        raise RuntimeError(f"Remote {remote()} fehlt. Mit 'rclone config' einrichten.")


def verify_connection():
    require_dropbox()
    p = run(["rclone", "lsd", remote()], 45)
    if p.returncode:
        raise RuntimeError((p.stderr or "Dropbox nicht erreichbar").strip())
    return "Dropbox erreichbar über " + remote()


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def validate_file(path):
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise ValueError("Datei nicht gefunden: " + str(p))
    # Resist accidentally uploading or sharing auth material.
    if p.name.startswith(".") or re.search(r"(?i)(token|password|passwd|secret|credential|\.env|rclone\.conf|private.?key)", p.name):
        raise ValueError("Mögliche Geheimdatei erkannt – Übertragung gesperrt")
    return p


def upload(path):
    file = validate_file(path)
    require_dropbox()
    target = remote() + CLOUD_FOLDER + "/" + file.name
    # --ignore-existing never replaces an existing remote object.
    p = run(["rclone", "copyto", str(file), target, "--ignore-existing"], 300)
    if p.returncode:
        raise RuntimeError((p.stderr or "Upload fehlgeschlagen").strip())
    print("Übertragung fertig oder gleichnamige Datei existiert bereits:", target)
    print("Lokale SHA-256:", sha256(file))
    print("Hinweis: --ignore-existing überschreibt keine vorhandenen Dateien.")


def inbox_list():
    require_dropbox()
    p = run(["rclone", "lsf", remote() + CLOUD_FOLDER, "--files-only"], 45)
    if p.returncode:
        # folder does not exist yet: no need to auto-create it.
        raise RuntimeError((p.stderr or "Dropbox-Ordner noch nicht vorhanden").strip())
    return sorted(x for x in p.stdout.splitlines() if x.strip())


def share_file(path):
    file = validate_file(path)
    check_program("termux-open")
    # ACTION_SEND opens Android sharing; user selects Quick Share themselves.
    proc = run(["termux-open", "--send", "--chooser", str(file)], 20)
    if proc.returncode:
        raise RuntimeError((proc.stderr or "Android-Teilen fehlgeschlagen").strip())
    print("Android-Teilen angefordert. Auf dem Handy 'Quick Share' wählen.")


def safe_filename(name):
    if not name or name in (".", "..") or name.startswith("."):
        raise ValueError("Dateiname ungültig")
    if "/" in name or "\\" in name or any(ord(c) < 32 for c in name):
        raise ValueError("Nur Dateinamen aus der Dropbox-Inbox erlaubt")
    if name.endswith(" "):
        raise ValueError("Ungültiger Dateiname")
    return name


def download_share(name):
    name = safe_filename(name)
    require_dropbox()
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    destination = EXPORT_DIR / name
    if destination.exists():
        raise FileExistsError("Datei existiert lokal bereits, nicht überschrieben: " + str(destination))
    source = remote() + CLOUD_FOLDER + "/" + name
    temp = EXPORT_DIR / (".download_" + hashlib.sha256(name.encode()).hexdigest()[:12])
    if temp.exists():
        raise FileExistsError("Temporärer Dateiname belegt – Abbruch")
    try:
        p = run(["rclone", "copyto", source, str(temp)], 300)
        if p.returncode:
            raise RuntimeError((p.stderr or "Download fehlgeschlagen").strip())
        temp.rename(destination)
    finally:
        if temp.exists():
            temp.unlink()
    print("Heruntergeladen:", destination)
    print("SHA-256:", sha256(destination))
    share_file(destination)


def open_link(key):
    item = next((x for x in entries() if x["id"] == key), None)
    if not item:
        raise ValueError("Unbekannte Website. 'sites' zeigt verfügbare IDs")
    check_program("termux-open")
    p = run(["termux-open", item["url"]], 15)
    if p.returncode:
        raise RuntimeError((p.stderr or "Website konnte nicht geöffnet werden").strip())
    print("Öffne:", item["url"])


def doctor():
    print("Lumÿè Call Tool", VERSION)
    for program in ("python", "rclone", "termux-open"):
        print(f" {program}: {'OK' if shutil.which(program) else 'FEHLT'}")
    try:
        require_dropbox()
        print(" Dropbox-Remote:", remote(), "konfiguriert (ohne Onlineprüfung)")
    except RuntimeError as e:
        print(" Dropbox-Remote:", e)
    print(" Cloud-Ziel:", remote() + CLOUD_FOLDER)
    print(" Projektdateien werden nicht automatisch gesendet.")


def page():
    sites = entries()
    groups = {}
    for s in sites:
        groups.setdefault(s["section"], []).append(s)
    items = []
    for section, group in groups.items():
        items.append('<h2>' + html.escape(section) + '</h2><div class="cards">')
        for s in group:
            items.append('<a class="tile" target="_blank" rel="noopener noreferrer" href="' +
                         html.escape(s["url"], quote=True) + '"><strong>' + html.escape(s["name"]) +
                         '</strong><span>' + html.escape(s["description"]) +
                         '</span><small>WEBSITE ÖFFNEN ↗</small></a>')
        items.append('</div>')
    cmds = [("Dropbox-Verbindung prüfen", "python ~/Zero_Call_Studio/lumye_call_tool.py doctor"),
            ("Dropbox-Inbox zeigen", "python ~/Zero_Call_Studio/lumye_call_tool.py dropbox-ls"),
            ("Datei in Dropbox hochladen", "python ~/Zero_Call_Studio/lumye_call_tool.py upload ~/storage/downloads/MEINE_DATEI.zip"),
            ("Android Quick Share öffnen", "python ~/Zero_Call_Studio/lumye_call_tool.py quickshare ~/storage/downloads/MEINE_DATEI.zip"),
            ("Dropbox-Datei an Quick Share", "python ~/Zero_Call_Studio/lumye_call_tool.py download-share DATEINAME.zip")]
    command_markup = ''.join('<div class="cmd"><span>' + html.escape(label) +
                             '</span><code>' + html.escape(command) + '</code></div>' for label, command in cmds)
    return ('''<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lumÿè Call Tool · Zero-Call Studio</title><style>
:root{font-family:system-ui,sans-serif;color-scheme:dark;background:#0c1120;color:#e5ecfa}
body{max-width:1040px;margin:0 auto;padding:18px} header{padding:24px;background:linear-gradient(125deg,#182e4c,#164e63);border-radius:20px}
h1{margin:0;font-size:clamp(26px,6vw,44px)}p{line-height:1.6;color:#b9c9da}h2{margin-top:30px;font-size:21px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.tile{background:#172334;border:1px solid #304355;border-radius:14px;padding:17px;text-decoration:none;color:#fff;min-height:110px;display:flex;flex-direction:column;gap:9px}
.tile:hover{border-color:#46d9af;transform:translateY(-1px)}.tile span{font-size:14px;color:#aebfd2}.tile small{color:#66e1b8;margin-top:auto}
.cmd{background:#182235;padding:12px 15px;border-radius:12px;margin-bottom:10px;display:flex;flex-direction:column;gap:9px}
code{word-break:break-word;color:#8fe2bd;font-size:13px}footer{padding:28px 0;color:#95a9bd;font-size:13px}
</style><body><header><p>🧬 Lumi und Zero Foundation · lokale Startseite</p>
<h1>Lumÿè Call Tool <span style="color:#81f5cb">v0.1</span></h1>
<p>Web-Forschung 🔭 · Dropbox ☁️ · Android Quick Share 📎</p></header>
<p>Die Forschungsseiten öffnen in deinem Browser. Dropbox und Quick Share bedienst du über die Termux-Befehle unten.</p>''' +
            ''.join(items) + '<h2>Dropbox ↔ Quick Share</h2><p>Bestehende rclone-Verbindung: <b>' +
            html.escape(remote()) + '</b>. Keine Passwörter, Tokens oder API-Schlüssel im Programm gespeichert.</p>' +
            command_markup + '<footer>Nur auf 127.0.0.1 erreichbar. Keine automatischen Uploads · Quick Share im Android-Teilen-Menü auswählen.</footer></body></html>')


def studio(port, no_open=False):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?", 1)[0] not in ("/", "/index.html"):
                self.send_error(404)
                return
            out = page().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(out)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(out)
        def log_message(self, *_args):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{srv.server_port}/"
    print("Zero-Call Studio erreichbar unter:", url, flush=True)
    print("Stoppen mit Strg+C in Termux")
    if not no_open and shutil.which("termux-open"):
        subprocess.Popen(["termux-open", url], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStudio beendet.")
    finally:
        srv.server_close()


def menu():
    while True:
        print("\n💚 Lumÿè Call Tool")
        print("1) Studio-Webseite öffnen   2) Webseiten anzeigen   3) Dropbox testen")
        print("4) Dropbox-Inbox            5) Datei hochladen     6) Quick Share")
        print("7) Dropbox → Quick Share    0) Beenden")
        x = input("Auswahl: ").strip()
        if x == "0": return
        try:
            if x == "1": studio(8765)
            elif x == "2":
                for s in entries(): print(" ",s["id"],"–",s["name"],s["url"])
            elif x == "3": print(verify_connection())
            elif x == "4": print("\n".join(inbox_list()) or "Inbox leer")
            elif x == "5": upload(input("Lokaler Dateipfad: ").strip())
            elif x == "6": share_file(input("Lokaler Dateipfad: ").strip())
            elif x == "7": download_share(input("Dateiname in Dropbox-Inbox: ").strip())
            else: print("Unbekannte Auswahl")
        except (RuntimeError, ValueError, OSError) as e:
            print("Fehler:", e)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Zero-Call Studio / Lumÿè Call Tool")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("menu")
    p = sub.add_parser("studio")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-open", action="store_true")
    sub.add_parser("sites")
    p = sub.add_parser("open"); p.add_argument("site_id")
    sub.add_parser("doctor")
    sub.add_parser("dropbox-test")
    sub.add_parser("dropbox-ls")
    p = sub.add_parser("upload"); p.add_argument("file")
    p = sub.add_parser("quickshare"); p.add_argument("file")
    p = sub.add_parser("download-share"); p.add_argument("name")
    args = parser.parse_args(argv)
    try:
        action = args.action or "menu"
        if action == "menu": menu()
        elif action == "studio": studio(args.port, args.no_open)
        elif action == "sites":
            for x in entries(): print(f"{x['id']:17} {x['name']}: {x['url']}")
        elif action == "open": open_link(args.site_id)
        elif action == "doctor": doctor()
        elif action == "dropbox-test": print(verify_connection())
        elif action == "dropbox-ls": print("\n".join(inbox_list()) or "Inbox leer")
        elif action == "upload": upload(args.file)
        elif action == "quickshare": share_file(args.file)
        elif action == "download-share": download_share(args.name)
    except (ValueError, RuntimeError, OSError) as e:
        print("Fehler:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
