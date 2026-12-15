#!/usr/bin/env python3
"""Check CUE/BIN file references and basic track size. Does not decode discs."""
from pathlib import Path
import re,sys

def check(cue):
    cue=Path(cue)
    content=cue.read_text(encoding='utf-8-sig',errors='replace')
    names=re.findall(r'^\s*FILE\s+"([^"]+)"\s+BINARY',content,re.I|re.M)
    if not names: raise ValueError('No FILE "..." BINARY line found')
    for name in names:
        p=cue.parent/name
        if not p.is_file(): raise FileNotFoundError(str(p))
        size=p.stat().st_size
        print(f'{p.name}: {size:,} bytes; 2352-byte sector aligned: {size%2352==0}')
    print('CUE references valid (not a full game integrity check)')

if __name__=='__main__':
    if len(sys.argv)<2: print('Usage: python disc_check.py "Depth (Japan).cue"');sys.exit(2)
    check(sys.argv[1])
