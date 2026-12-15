#!/usr/bin/env python3
"""Explicit inventory-based archive transfer. No recursive deletion or version guessing."""
import argparse,hashlib,json,os,subprocess,tempfile,fcntl
from pathlib import Path
BASE=Path(__file__).resolve().parent
ALLOWED=Path('/storage/emulated/0/Download')

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()

def check(path,expected):
 if path.is_symlink() or not path.is_file():raise RuntimeError('Datei fehlt oder ist ein Link: '+str(path))
 if sha(path)!=expected:raise RuntimeError('Datei hat sich geändert: '+str(path))

def run(args):
 subprocess.run(['rclone',*args,'--contimeout','30s','--timeout','120s','--retries','2'],check=True)

def process(item,remote):
 source=Path(item['source']);keep=Path(item['keep']);expected=item['sha256']
 # Limit all removals to this reviewed Download directory.
 allowed=ALLOWED.resolve()
 if source.parent.resolve()!=allowed or keep.parent.resolve()!=allowed or source==keep:
  raise RuntimeError('Pfad außerhalb der geprüften Download-Liste')
 if not source.exists():return 'Quelle fehlt bereits – nichts entfernt'
 check(source,expected);check(keep,expected)
 dest=remote+':'+item['target']
 if '..' in Path(item['target']).parts or item['target'].startswith('/'):
  raise RuntimeError('Ungültiger Zielpfad')
 before=source.stat()
 run(['copyto',str(source),dest,'--checksum','--immutable'])
 # Re-download to verify the actual remote contents using SHA256, not just size.
 with tempfile.TemporaryDirectory(prefix='zero-verify-') as tmp:
  verified=Path(tmp)/'remote.bin'
  run(['copyto',dest,str(verified)])
  check(verified,expected)
 check(keep,expected);check(source,expected)
 after=source.stat()
 if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
  raise RuntimeError('Quelle während des Transfers geändert; bleibt erhalten')
 source.unlink()
 return 'Dropbox SHA256 geprüft; Download-Dublette entfernt; Original bleibt'

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--ausfuehren',action='store_true');parser.add_argument('--remote',default='dropbox');a=parser.parse_args()
 if not a.remote or any(c in a.remote for c in ':\n\r/') or a.remote.startswith('-'):raise SystemExit('Ungültiger Verbindungsname')
 plan=json.loads((BASE/'plan.json').read_text())
 print(f'{len(plan)} Download-Dubletten → {a.remote}:Zero_Code_Archiv')
 for item in plan:print(Path(item['source']).name,'→',item['target'])
 if not a.ausfuehren:
  print('\nVorschau. Start mit --ausfuehren.');return
 remotes=subprocess.check_output(['rclone','listremotes'],text=True).splitlines()
 if a.remote+':' not in remotes:raise SystemExit('Dropbox-Verbindung fehlt. Zuerst rclone config ausführen.')
 failures=0;success=0
 with (BASE/'transfer.lock').open('w') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  with (BASE/'Ergebnis.jsonl').open('a',encoding='utf-8') as log:
   for item in plan:
    try:
     result=process(item,a.remote);success+=1
    except Exception as e:result='FEHLER: '+str(e);failures+=1
    row={'source':item['source'],'target':a.remote+':'+item['target'],'result':result}
    log.write(json.dumps(row,ensure_ascii=False)+'\n');log.flush();os.fsync(log.fileno())
    print(Path(item['source']).name,result,flush=True)
 print(f'Abgeschlossen: {success} bearbeitet, {failures} Fehler. Protokoll: {BASE}/Ergebnis.jsonl')
 if failures:raise SystemExit(1)

if __name__=='__main__':main()
