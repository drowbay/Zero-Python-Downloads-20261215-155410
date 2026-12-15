"""Explicit manual transfers; no remote commands are executed."""
import pathlib, subprocess, sys, uuid, json, datetime, hashlib, urllib.parse, os
ROOT=pathlib.Path(__file__).resolve().parent
DATA=pathlib.Path.home()/'UAP_Medien'
REMOTE='ghostfriend:UAP_Medien'
def run(args,**kw): return subprocess.run(args,check=True,**kw)
def sync():
    # HTTPS Dropbox connection, deliberately independent of media Tor connection.
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    for folder in ('Eingang','Bilder','Audio','Videos'):
        (DATA/folder).mkdir(parents=True,exist_ok=True)
        run(['rclone','copy',REMOTE+'/'+folder,str(DATA/folder),'--backup-dir',str(DATA/'Versionen'/stamp/folder),'--max-size','250M','--max-transfer','1G','--transfers','2'])
    for folder in ('Bilder','Audio','Videos','Auswertung'):
        (DATA/folder).mkdir(parents=True,exist_ok=True)
        run(['rclone','copy',str(DATA/folder),REMOTE+'/'+folder,'--immutable','--max-transfer','1G','--transfers','2'])
    print('Dropbox-Austausch fertig. Im Leser auf Aktualisieren tippen.')
def fetch(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password: raise ValueError('Eine direkte HTTPS-Mediendatei ohne Zugangsdaten eingeben.')
    opts=['curl','--silent','--show-error','--fail','--location','--proto','=https','--proto-redir','=https','--max-redirs','5','--proxy','socks5h://127.0.0.1:9050','--noproxy','','--connect-timeout','30']
    check=run(opts+['--max-time','60','https://check.torproject.org/api/ip'],capture_output=True,text=True)
    if not json.loads(check.stdout).get('IsTor'): raise ValueError('Keine bestätigte Tor-Verbindung. Abruf gestoppt.')
    staging=DATA/'Temp'; staging.mkdir(parents=True,exist_ok=True)
    temp=staging/(uuid.uuid4().hex+'.part')
    try:
        r=run(opts+['--max-time','600','--max-filesize','262144000','--output',str(temp),'--write-out','%{content_type}',url],capture_output=True,text=True)
        mime=r.stdout.strip().split(';')[0].lower()
        formats={'image/jpeg':('Bilder','.jpg'),'image/png':('Bilder','.png'),'image/webp':('Bilder','.webp'),'audio/mpeg':('Audio','.mp3'),'audio/ogg':('Audio','.ogg'),'audio/wav':('Audio','.wav'),'audio/x-wav':('Audio','.wav'),'audio/mp4':('Audio','.m4a'),'video/mp4':('Videos','.mp4'),'video/webm':('Videos','.webm')}
        if mime not in formats: raise ValueError('Keine unterstützte direkte Bild-, Audio- oder Videodatei. Webseiten/YouTube-Seiten werden nicht heruntergeladen.')
        folder,ext=formats[mime]; target=DATA/folder; target.mkdir(parents=True,exist_ok=True)
        digest=hashlib.sha256(temp.read_bytes()).hexdigest(); dest=target/(digest+ext)
        temp.replace(dest)
        meta={'source_url':url,'sha256':digest,'mime':mime,'via':'Tor SOCKS5h','retrieved_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
        (target/(digest+'.source.json')).write_text(json.dumps(meta,indent=2))
        print('Gespeichert:',dest,'\nUpload erfolgt erst mit Dropbox-Austausch.')
    finally:
        temp.unlink(missing_ok=True)
if __name__=='__main__':
    try:
        if len(sys.argv)>1 and sys.argv[1]=='sync': sync()
        else: fetch(input('Direkter HTTPS-Medienlink (kein Suchbegriff): ').strip())
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        print('Abgebrochen:',str(e),file=sys.stderr); sys.exit(1)
