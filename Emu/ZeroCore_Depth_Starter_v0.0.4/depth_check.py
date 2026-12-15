#!/usr/bin/env python3
"""Validate local PS1 CUE/BIN references; never downloads game/firmware."""
import argparse, json, re, hashlib
from pathlib import Path

def inspect(cue):
    cue=Path(cue).expanduser().resolve()
    report={'cue':str(cue),'status':'error','tracks':[],'issues':[]}
    if not cue.is_file():
        report['issues'].append('CUE-Datei nicht gefunden');return report
    content=cue.read_text(encoding='utf-8-sig',errors='replace')
    names=re.findall(r'^\s*FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY\s*$',content,re.I|re.M)
    if not names:report['issues'].append('Keine FILE ... BINARY-Zeile gefunden')
    for a,b in names:
        name=a or b
        path=(cue.parent/name).resolve()
        item={'file':name,'exists':path.is_file()}
        if path.is_file():
            size=path.stat().st_size
            item.update(size_bytes=size,sector_aligned=(size%2352==0))
            if not item['sector_aligned']:report['issues'].append(f'{name}: nicht durch 2352 teilbar (bei RAW-BIN ungewöhnlich)')
        else:report['issues'].append(f'Fehlt: {name}')
        report['tracks'].append(item)
    report['status']='ok' if not report['issues'] else 'check_required'
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cue');p.add_argument('--json',default='depth_report.json');a=p.parse_args()
    r=inspect(a.cue);Path(a.json).write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(r,indent=2,ensure_ascii=False))
    raise SystemExit(0 if r['status']=='ok' else 1)
