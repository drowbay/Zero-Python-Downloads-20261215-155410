#!/usr/bin/env python3
"""Basic BINARY CUE validation, not full game integrity verification."""
from pathlib import Path
import re
import argparse

def check(cue):
    cue = Path(cue)
    entries = []
    current = None
    for number, line in enumerate(cue.read_text(encoding='utf-8-sig').splitlines(), 1):
        if re.match(r'^\s*FILE\b', line, re.I):
            m = re.fullmatch(r'\s*FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY\s*', line, re.I)
            if not m: raise ValueError(f'Line {number}: unsupported or malformed FILE')
            name = (m[1] or m[2]).replace(chr(92), '/')
            f = cue.parent / name
            if not f.is_file(): raise FileNotFoundError(str(f))
            current = {'file': str(f), 'bytes': f.stat().st_size, 'sizes': set()}
            if not current['bytes']: raise ValueError(f'Empty file: {f}')
            entries.append(current)
        elif re.match(r'^\s*TRACK\b', line, re.I):
            m = re.fullmatch(r'\s*TRACK\s+\d+\s+(AUDIO|MODE1/2352|MODE2/2352|MODE1/2048)\s*', line, re.I)
            if not m or current is None: raise ValueError(f'Line {number}: unsupported TRACK')
            current['sizes'].add(2048 if m[1].upper() == 'MODE1/2048' else 2352)
    if not entries: raise ValueError('No BINARY FILE found')
    for item in entries:
        sizes = item.pop('sizes')
        if len(sizes) != 1: raise ValueError('Missing TRACK or unsupported mixed sector sizes')
        item['sector_bytes'] = sizes.pop()
        if item['bytes'] % item['sector_bytes']: raise ValueError(f"Unaligned file: {item['file']}")
    return entries

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cue')
    args = parser.parse_args()
    try:
        for item in check(args.cue): print(item)
        print('References and sizes OK; indexes and game content not verified.')
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Error: {exc}\n')
