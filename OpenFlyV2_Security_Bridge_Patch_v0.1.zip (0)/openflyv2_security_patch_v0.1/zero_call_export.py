#!/usr/bin/env python3
"""Run zero_call_tool.py and save its JSON result for OpenFlyV2 ingestion."""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", required=True, type=Path, help="Pfad zu zero_call_tool.py")
    parser.add_argument("--out-dir", default=Path.home() / "ZeroCore_Forensik" / "ZeroCall" / "exports", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER, help="zero_call_tool-Befehl, z. B. scan DATEI")
    args = parser.parse_args()
    command = args.command[1:] if args.command and args.command[0] == "--" else args.command
    if not args.tool.is_file() or not command:
        parser.error("Tooldatei und Unterbefehl sind erforderlich; Beispiel: -- scan /pfad/datei")
    completed = subprocess.run([sys.executable, str(args.tool), *command], capture_output=True, text=True, check=False)
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError:
        print("zero_call_tool lieferte kein JSON; Export abgebrochen.", file=sys.stderr)
        if completed.stderr:
            print(completed.stderr.rstrip(), file=sys.stderr)
        return completed.returncode or 1
    raw = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    args.out_dir.expanduser().mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    target = args.out_dir.expanduser() / f"zero-call_{stamp}_{digest[:12]}.json"
    envelope = {
        "format": "zero-call-export-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "exit_code": completed.returncode,
        "result_sha256": digest,
        "result": result,
    }
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(envelope, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)
    print(json.dumps({"export": str(target), "exit_code": completed.returncode}, ensure_ascii=False))
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
