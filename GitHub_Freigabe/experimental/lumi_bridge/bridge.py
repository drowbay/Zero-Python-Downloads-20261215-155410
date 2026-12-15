#!/usr/bin/env python3
"""Lumi Link Bridge: allowlisted HTTPS fetch + rclone cloud file exchange.

All transfers are user-initiated; no daemon, remote execution or background polling.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
PROVIDER_TYPES = {"dropbox": "dropbox", "google": "drive", "microsoft": "onedrive"}


class BridgeError(Exception):
    pass


def valid_filename(raw: str) -> str:
    if (not NAME_RE.fullmatch(raw) or raw in {".", ".."}
            or ".." in raw or raw.endswith(".")):
        raise BridgeError("Ungültiger Dateiname (nur A-Z, a-z, 0-9, Punkt, _ und -; kein '..').")
    return raw


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Bridge:
    def __init__(self, root: Path = ROOT, config: dict | None = None):
        self.root = root
        self.config = config if config is not None else json.loads((root / "config.json").read_text("utf-8"))
        self.locker = root / "locker"
        if self.locker.is_symlink():
            raise BridgeError("Locker darf kein symbolischer Link sein.")
        self.locker.mkdir(mode=0o700, exist_ok=True)
        if not self.locker.is_dir():
            raise BridgeError("Locker ist kein Ordner.")
        self.max_bytes = int(self.config["max_file_bytes"])
        if self.max_bytes < 1 or self.max_bytes > 100_000_000:
            raise BridgeError("max_file_bytes muss zwischen 1 und 100000000 liegen.")
        folder = self.config["cloud_folder"]
        if not isinstance(folder, str) or not NAME_RE.fullmatch(folder) or ".." in folder:
            raise BridgeError("cloud_folder muss ein einfacher Ordnername sein.")
        self.folder = folder

    def path(self, name: str, *, must_exist: bool = False) -> Path:
        valid_filename(name)
        path = self.locker / name
        if path.is_symlink():
            raise BridgeError("Symbolische Links sind nicht zugelassen.")
        if must_exist and (not path.is_file() or path.stat().st_size > self.max_bytes):
            raise BridgeError("Datei fehlt oder überschreitet das Größenlimit.")
        if path.exists() and not path.is_file():
            raise BridgeError("Ziel ist keine reguläre Datei.")
        return path

    def audit(self, action: str, name: str, *, provider: str | None = None, host: str | None = None):
        entry = {"time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "action": action, "file": name}
        if provider:
            entry["provider"] = provider
        if host:
            entry["host"] = host
        with (self.root / "audit.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def check_url(self, url: str) -> str:
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError as exc:
            raise BridgeError("Ungültige HTTPS-Adresse.") from exc
        if (parts.scheme != "https" or not parts.hostname or port not in (None, 443)
                or parts.username is not None or parts.password is not None or parts.fragment):
            raise BridgeError("Nur HTTPS auf Port 443, ohne Zugangsdaten/URL-Fragment, ist erlaubt.")
        host = parts.hostname.lower().rstrip(".")
        allow = self.config.get("allowed_hosts", [])
        if host not in allow:
            raise BridgeError(f"Host '{host}' steht nicht in allowed_hosts.")
        # Reject IP literals and names that map to private/loopback/link-local/etc.
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise BridgeError("IP-Adressen sind nicht erlaubt; nur freigegebene Hostnamen.")
        if not re.fullmatch(r"[a-z0-9.-]+", host) or ".." in host:
            raise BridgeError("Ungültiger Hostname.")
        # NOTE: DNS is checked before connecting. This is defence in depth, not a
        # complete defence against DNS rebinding. Whitelist only trusted domains.
        if not self.config.get("use_tor", False):
            try:
                resolved = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            except OSError as exc:
                raise BridgeError(f"DNS-Auflösung fehlgeschlagen: {exc}") from exc
            if not resolved:
                raise BridgeError("Keine DNS-Adressen gefunden.")
            for result in resolved:
                addr = ipaddress.ip_address(result[4][0])
                if not addr.is_global:
                    raise BridgeError("Host verweist auf eine nichtöffentliche IP-Adresse.")
        return host

    def download(self, url: str, filename: str, *, overwrite: bool = False):
        import requests
        host = self.check_url(url)
        target = self.path(filename)
        if target.exists() and not overwrite:
            raise BridgeError("Datei existiert bereits. Nur mit --overwrite überschreiben.")
        session = requests.Session()
        session.trust_env = False
        if self.config.get("use_tor", False):
            proxy = self.config.get("tor_proxy", "socks5h://127.0.0.1:9050")
            if proxy != "socks5h://127.0.0.1:9050":
                raise BridgeError("Tor-Proxy muss socks5h://127.0.0.1:9050 sein.")
            session.proxies.update({"http": proxy, "https": proxy})
        temporary = None
        try:
            with session.get(url, stream=True, timeout=(10, 30), allow_redirects=False) as response:
                if response.status_code in range(300, 400):
                    raise BridgeError("Weiterleitungen sind gesperrt; Zieladresse einzeln freigeben.")
                response.raise_for_status()
                try:
                    declared_size = int(response.headers.get("Content-Length", "0"))
                except ValueError:
                    declared_size = 0
                if declared_size > self.max_bytes:
                    raise BridgeError("Datei laut Server größer als konfiguriertes Limit.")
                total = 0
                with tempfile.NamedTemporaryFile(mode="wb", dir=self.locker, prefix=".incoming_", delete=False) as out:
                    temporary = Path(out.name)
                    for chunk in response.iter_content(chunk_size=65536):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > self.max_bytes:
                            raise BridgeError("Download ist größer als konfiguriertes Limit.")
                        out.write(chunk)
            os.replace(temporary, target)
            self.audit("download", filename, host=host)
            print(f"Download OK: {filename} | {total} Bytes | SHA256 {sha256(target)}")
        except requests.RequestException as exc:
            raise BridgeError(f"HTTPS-Download fehlgeschlagen: {exc.__class__.__name__}") from exc
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            session.close()

    def remote(self, provider: str) -> str:
        if provider not in PROVIDER_TYPES:
            raise BridgeError("Nur dropbox, google oder microsoft sind freigegeben.")
        remotes = self.config.get("cloud_remotes", {})
        remote = remotes.get(provider, "")
        if not isinstance(remote, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,49}", remote):
            raise BridgeError(f"Remote für {provider} in config.json fehlt/ist ungültig.")
        return remote

    def rclone(self, *args: str, capture: bool = False) -> str:
        if not shutil.which("rclone"):
            raise BridgeError("rclone fehlt. Unter Termux: pkg install rclone; macOS: brew install rclone")
        command = ["rclone", *args]
        try:
            result = subprocess.run(command, check=True, text=True, capture_output=True, timeout=180)
        except subprocess.TimeoutExpired as exc:
            raise BridgeError("rclone-Zeitlimit (180 Sekunden) überschritten.") from exc
        except subprocess.CalledProcessError as exc:
            # Avoid printing tool stderr since it can contain sensitive provider details.
            raise BridgeError(f"rclone schlug fehl (Exit-Code {exc.returncode}). Bitte rclone config prüfen.") from exc
        return result.stdout.strip() if capture else ""

    def require_remote(self, provider: str) -> str:
        remote = self.remote(provider)
        configured = self.rclone("listremotes", capture=True).splitlines()
        if f"{remote}:" not in configured:
            raise BridgeError(f"rclone-Remote '{remote}' fehlt. Bitte zuerst 'rclone config' ausführen.")
        # Ensure a configured remote matches its advertised provider, not an arbitrary backend.
        backend = self.rclone("config", "show", remote, capture=True)
        match = re.search(r"(?m)^type\s*=\s*(\S+)\s*$", backend)
        if not match or match.group(1) != PROVIDER_TYPES[provider]:
            raise BridgeError(f"Remote '{remote}' ist nicht vom erwarteten Typ {PROVIDER_TYPES[provider]}.")
        return remote

    def cloud_path(self, provider: str, filename: str | None = None) -> str:
        remote = self.require_remote(provider)
        return f"{remote}:{self.folder}" + (f"/{valid_filename(filename)}" if filename else "")

    def upload(self, filename: str, *, provider: str, overwrite: bool = False):
        source = self.path(filename, must_exist=True)
        destination = self.cloud_path(provider, filename)
        args = ["copyto", str(source), destination, "--max-transfer", str(self.max_bytes) + "b", "--retries", "1", "--low-level-retries", "1"]
        if not overwrite:
            args.append("--ignore-existing")
        self.rclone(*args)
        self.audit("upload", filename, provider=provider)
        print(f"Upload-Aufruf OK: {filename} -> {provider}/{self.folder} (vorhandenes Ziel wird {'ersetzt' if overwrite else 'nicht überschrieben'})")

    def cloud_list(self, provider: str):
        remote_path = self.cloud_path(provider)
        output = self.rclone("lsf", remote_path, "--files-only", "--max-depth", "1", capture=True)
        names = [n for n in output.splitlines() if NAME_RE.fullmatch(n) and ".." not in n]
        print("\n".join(names) if names else "Keine zulässigen Dateien gefunden.")

    def cloud_download(self, filename: str, *, provider: str, overwrite: bool = False):
        target = self.path(filename)
        if target.exists() and not overwrite:
            raise BridgeError("Lokale Datei existiert. --overwrite ist erforderlich.")
        source = self.cloud_path(provider, filename)
        with tempfile.TemporaryDirectory(prefix=".cloud_", dir=self.locker) as tempdir:
            tmp = Path(tempdir) / filename
            self.rclone("copyto", source, str(tmp), "--max-size", str(self.max_bytes) + "b", "--max-transfer", str(self.max_bytes) + "b", "--retries", "1", "--low-level-retries", "1")
            if not tmp.is_file() or tmp.is_symlink() or tmp.stat().st_size > self.max_bytes:
                raise BridgeError("Cloud-Datei fehlt oder überschreitet das Größenlimit.")
            os.replace(tmp, target)
        self.audit("cloud-download", filename, provider=provider)
        print(f"Cloud-Download OK: {provider}/{self.folder}/{filename} -> locker/{filename} | SHA256 {sha256(target)}")

    def doctor(self):
        print("Lumi Link Bridge – Systemprüfung")
        print("Python:", sys.version.split()[0])
        print("Plattform:", sys.platform)
        print("rclone:", shutil.which("rclone") or "nicht installiert")
        print("Tor aktiv:", bool(self.config.get("use_tor", False)))
        print("HTTPS-Whitelist:", ", ".join(self.config.get("allowed_hosts", [])))
        print("Dateilimit:", self.max_bytes, "Bytes")
        print("Locker:", self.locker)
        print("Cloud-Zuordnung (keine Anmeldedaten):", self.config.get("cloud_remotes", {}))
        print("Wichtig: Keine automatische Fernsteuerung oder Hintergrundsynchronisierung.")


def main(argv=None, *, bridge=None):
    parser = argparse.ArgumentParser(description="Lumi Link Bridge v0.1.0 – lokaler Datei-Locker + Cloud-Transport")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Installation und Konfiguration prüfen")
    dl = commands.add_parser("download", help="URL nach locker/ herunterladen (HTTPS-Whitelist)")
    dl.add_argument("url")
    dl.add_argument("filename")
    dl.add_argument("--overwrite", action="store_true")
    up = commands.add_parser("upload", help="Lokale Datei zu freigegebener Cloud hochladen")
    up.add_argument("filename")
    up.add_argument("--to", choices=list(PROVIDER_TYPES), required=True)
    up.add_argument("--overwrite", action="store_true")
    ls = commands.add_parser("cloud-list", help="Nur den definierten Cloud-Ordner auflisten")
    ls.add_argument("--from", dest="provider", choices=list(PROVIDER_TYPES), required=True)
    get = commands.add_parser("cloud-download", help="Datei aus freigegebenem Cloud-Ordner nach locker/ laden")
    get.add_argument("filename")
    get.add_argument("--from", dest="provider", choices=list(PROVIDER_TYPES), required=True)
    get.add_argument("--overwrite", action="store_true")
    checksum = commands.add_parser("hash", help="Lokalen SHA256-Hash anzeigen")
    checksum.add_argument("filename")
    args = parser.parse_args(argv)
    try:
        b = bridge or Bridge()
        if args.command == "doctor":
            b.doctor()
        elif args.command == "download":
            b.download(args.url, args.filename, overwrite=args.overwrite)
        elif args.command == "upload":
            b.upload(args.filename, provider=args.to, overwrite=args.overwrite)
        elif args.command == "cloud-list":
            b.cloud_list(args.provider)
        elif args.command == "cloud-download":
            b.cloud_download(args.filename, provider=args.provider, overwrite=args.overwrite)
        elif args.command == "hash":
            p = b.path(args.filename, must_exist=True)
            print(f"{sha256(p)}  {p.name}")
    except (BridgeError, OSError, ValueError) as exc:
        print(f"FEHLER: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
