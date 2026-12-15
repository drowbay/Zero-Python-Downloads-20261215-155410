#!/usr/bin/env python3
"""PNNA simulation + optional CUE check. Does not execute PS1 games."""
import argparse
import json
from pathlib import Path
from pnna_psx_bios import PNNABootCore

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cue')
    parser.add_argument('--report', help='Optional JSON output file')
    args = parser.parse_args()
    try:
        core = PNNABootCore(cue=args.cue)
        core.run()
        core.cpu.load([0x24080005, 0x24090007, 0x01095021])
        core.cpu.run(3)
        result = dict(status='simulation_ok', ps1_boot_supported=False,
                      trace=core.trace, mips_demo_result=core.cpu.regs[10],
                      disc_files=core.disc_files)
        output = json.dumps(result, indent=2, ensure_ascii=False)
        if args.report: Path(args.report).write_text(output+'\n', encoding='utf-8')
        print(output)
    except (OSError, ValueError, NotImplementedError) as exc:
        parser.exit(1, f'PNNA Fehler: {exc}\n')

if __name__ == '__main__': main()
