#!/usr/bin/env python3
"""Create local OpenFlyV2 inbox events from Wachturm and Zero Call JSON reports.

No network calls, firewall changes, deletion, quarantine, or automatic response
actions are performed. The output is a documented file-based integration
contract that OpenFlyV2 can import from its configured security inbox.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_wachturm(run: Path) -> str:
    manifest_path = run / "manifest.json"
    if not manifest_path.is_file():
        return "manifest_fehlt"
    try:
        manifest = load_json(manifest_path)
        expected = manifest.get("sha256", {})
        if not isinstance(expected, dict) or not expected:
            return "manifest_ungueltig"
        for name, digest in expected.items():
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
                return "manifest_ungueltig"
            target = run / name
            if not target.is_file() or sha256(target) != digest:
                return "hash_abweichung"
        return "hashes_ok"
    except (OSError, ValueError, TypeError):
        return "manifest_ungueltig"


def event(source: str, path: Path, data: dict, integrity: str) -> dict:
    if source == "wachturm":
        results = data.get("resultate", {})
        summary = {
            "version": data.get("version"),
            "zeit_utc": data.get("zeit_utc"),
            "plugins": data.get("plugins", []),
            "plugin_status": {
                name: value.get("status", "status_unbekannt") if isinstance(value, dict) else "format_unbekannt"
                for name, value in results.items()
            } if isinstance(results, dict) else {},
            "interpretation": data.get("interpretation"),
        }
        occurred = data.get("zeit_utc")
    else:
        result = data.get("result", data)
        assessment = result.get("assessment", result) if isinstance(result, dict) else {}
        summary = {
            "exit_code": data.get("exit_code"),
            "label": assessment.get("label"),
            "score": assessment.get("score"),
            "signals": assessment.get("signals", []),
            "sha256": assessment.get("sha256"),
            "status": result.get("status") if isinstance(result, dict) else None,
        }
        occurred = data.get("created_utc")
    return {
        "schema": "openfly-security-event-v1",
        "source": source,
        "source_file": path.name,
        "source_sha256": sha256(path),
        "source_integrity": integrity,
        "occurred_utc": occurred,
        "received_utc": datetime.now(timezone.utc).isoformat(),
        "action_required": "review",
        "automatic_action": False,
        "summary": summary,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    parser.add_argument("--wachturm-root", type=Path)
    parser.add_argument("--zero-call-dir", type=Path)
    parser.add_argument("--openfly-inbox", type=Path)
    args = parser.parse_args()
    try:
        cfg = load_json(args.config.expanduser()) if args.config.expanduser().is_file() else {}
        if cfg and cfg.get("schema_version") != 1:
            raise ValueError("Unbekannte Konfigurationsversion")
        root = (args.wachturm_root or Path(cfg.get("wachturm_root", "~/ZeroCore_Forensik/Wachturm_v03"))).expanduser()
        zero_dir = (args.zero_call_dir or Path(cfg.get("zero_call_exports", "~/ZeroCore_Forensik/ZeroCall/exports"))).expanduser()
        inbox = (args.openfly_inbox or Path(cfg.get("openfly_inbox", "~/OpenFlyV2/security/inbox"))).expanduser()
        max_runs = int(cfg.get("max_wachturm_runs", 20))
        if not 1 <= max_runs <= 500:
            raise ValueError("max_wachturm_runs muss zwischen 1 und 500 liegen")
        inbox.mkdir(parents=True, exist_ok=True)
        sources = []
        if root.is_dir():
            runs = sorted((p for p in root.glob("Lauf_*") if p.is_dir()), key=lambda p: p.name)[-max_runs:]
            for run in runs:
                report = run / "befunde.json"
                if report.is_file():
                    sources.append(("wachturm", report, verify_wachturm(run)))
        if zero_dir.is_dir():
            for report in sorted(zero_dir.glob("zero-call_*.json")):
                sources.append(("zero_call_tool", report, "sha256_erfasst"))
        written, skipped = [], []
        for source, path, integrity in sources:
            try:
                data = load_json(path)
                if not isinstance(data, dict):
                    raise ValueError("Bericht ist kein JSON-Objekt")
                digest = sha256(path)
                target = inbox / f"security_{source}_{digest[:16]}.json"
                if target.exists():
                    skipped.append(path.name)
                    continue
                record = event(source, path, data, integrity)
                temp = target.with_suffix(".tmp")
                temp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                os.chmod(temp, 0o600)
                temp.replace(target)
                written.append(target.name)
            except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                print(f"Übersprungen {path}: {type(exc).__name__}", file=sys.stderr)
        print(json.dumps({"openfly_inbox": str(inbox), "written": written, "already_present": skipped}, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
