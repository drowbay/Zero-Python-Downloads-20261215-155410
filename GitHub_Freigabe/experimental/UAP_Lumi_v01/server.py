"""Local-only UI. No cloud credentials exposed to browser."""
import http.server, json, mimetypes, os, secrets, pathlib, urllib.parse, uuid, base64
ROOT=pathlib.Path(__file__).resolve().parent
DATA=pathlib.Path(os.environ.get('UAP_DATA', str(pathlib.Path.home()/'UAP_Medien'))).resolve()
TOKEN=secrets.token_urlsafe(24)
for folder in ('Eingang','Bilder','Audio','Videos','Auswertung'):
    (DATA/folder).mkdir(parents=True,exist_ok=True)
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,data,kind='application/json',status=200):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer'); self.end_headers(); self.wfile.write(data)
    def route(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'):
            return None
        path=urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        prefix='/'+TOKEN+'/'
        return path[len(prefix):] if path.startswith(prefix) else None
    def do_GET(self):
        route=self.route()
        if route is None: return self.reply({'error':'Kein Zugriff'},status=403)
        if route=='api/library':
            files=[]
            for folder in ('Eingang','Bilder','Audio','Videos'):
                for p in sorted((DATA/folder).rglob('*')):
                    if p.is_file() and p.resolve().is_relative_to(DATA) and p.suffix.lower() in ('.jpg','.jpeg','.png','.webp','.mp3','.wav','.ogg','.m4a','.mp4','.webm','.txt'):
                        files.append({'name':p.name,'path':p.relative_to(DATA).as_posix(),'type':mimetypes.guess_type(p.name)[0] or 'text/plain'})
            return self.reply(files)
        if route=='api/message':
            p=DATA/'Eingang'/'lumi.txt'
            msg=p.read_text(errors='replace')[:100000] if p.exists() and p.resolve().is_relative_to(DATA) else (ROOT/'welcome.txt').read_text()
            return self.reply({'text':msg,'source':'Dropbox-Eingang/lumi.txt (lokale Kopie)' if p.exists() else 'Mitgelieferte Nachricht von Lumi'})
        base=DATA if route.startswith('media/') else ROOT/'web'
        rel=route[6:] if route.startswith('media/') else (route or 'index.html')
        p=(base/rel).resolve()
        if not p.is_relative_to(base.resolve()) or not p.is_file(): return self.reply({'error':'Nicht gefunden'},status=404)
        if base==DATA and p.suffix.lower() not in ('.jpg','.jpeg','.png','.webp','.mp3','.wav','.ogg','.m4a','.mp4','.webm','.txt'):
            return self.reply({'error':'Dateityp nicht freigegeben'},status=403)
        return self.reply(p.read_bytes(),mimetypes.guess_type(p.name)[0] or 'application/octet-stream')
    def do_POST(self):
        if self.route()!='api/save' or self.headers.get('X-UAP')!='save': return self.reply({'error':'Kein Zugriff'},status=403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<12000000: raise ValueError('Zu groß')
            obj=json.loads(self.rfile.read(size))
            name='Messung-'+uuid.uuid4().hex
            raw=json.dumps(obj['measurement'],ensure_ascii=False,indent=2).encode()
            png=base64.b64decode(obj['png'].split(',',1)[1],validate=True)
            if not png.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('PNG erwartet')
            (DATA/'Auswertung'/(name+'.json')).write_bytes(raw)
            (DATA/'Auswertung'/(name+'.png')).write_bytes(png)
            self.reply({'saved':name})
        except (ValueError,KeyError,TypeError,IndexError): self.reply({'error':'Ungültige Messung'},status=400)
if __name__=='__main__':
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    url=f'http://127.0.0.1:{server.server_port}/{TOKEN}/'
    (ROOT/'session.url').write_text(url)
    print(url,flush=True)
    server.serve_forever()
