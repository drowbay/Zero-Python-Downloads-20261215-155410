#!/usr/bin/env python3
"""ZeroCore Raumzeitlabor v0.4: zwei hypothetische Altersmodelle im Browser."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import webbrowser

HTML = r'''<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZeroCore Raumzeitlabor v0.4</title><style>
:root{color-scheme:dark}body{margin:0;background:#101624;color:#e7efff;font:15px system-ui;padding:18px}h1{margin:0 0 8px}p{color:#b9c8de}main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.panel{background:#1b2639;border:1px solid #344763;border-radius:15px;padding:13px}canvas{width:100%;height:240px;background:#101a2a;border-radius:12px}label{display:block;margin:12px 0}input{width:100%}button{background:#2b73cc;border:0;color:white;border-radius:9px;padding:10px 16px;margin-right:6px}.stats{font-variant-numeric:tabular-nums;line-height:1.8}.note{font-size:13px}@media(max-width:600px){main{grid-template-columns:1fr}canvas{height:190px}}</style></head><body><h1>ZeroCore · Raumzeitlabor v0.4</h1><p>Zwei unabhängige Gedankenmodelle, gleichzeitig animiert. A = London, B = Shanghai.</p><div><button id="play">Pause</button><button id="reset">Reset</button></div><label>Alter beim Start an A: <span id="ageval">30</span> Jahre<input id="age" type="range" min="1" max="90" value="30"></label><label>Altersdifferenz im zweiten Modell (B älter als A): <span id="diffval">5</span> Jahre<input id="diff" type="range" min="0" max="30" value="5"></label><label>Modellierte Reisedauer: <span id="durationval">10</span> Sekunden<input id="duration" type="range" min="2" max="30" value="10"></label><main><section class="panel"><h2>1 · Gleiches Alter bei B</h2><canvas id="c1" width="520" height="240"></canvas><div class="stats" id="s1"></div><p class="note">Keine Altersänderung durch den angenommenen Übergang. Die Animation zeigt keine physikalisch nachgewiesene Teleportation.</p></section><section class="panel"><h2>2 · Bei A jünger als bei B</h2><canvas id="c2" width="520" height="240"></canvas><div class="stats" id="s2"></div><p class="note">Frei eingestellter Altersunterschied als hypothetische Modellregel; keine Folge der Einstein-Gleichungen.</p></section></main><p class="note">Physikalischer Hinweis: Biologisches Alter, Koordinatenzeit und Eigenzeit sind verschiedene Größen. Eine gewöhnliche gravitative Zeitdilatation macht einen Organismus nicht rückwirkend jünger. Ohne Raumzeitmetrik lassen sich hier keine Feldgleichungen lösen.</p><script>
let progress=0,playing=true,last=performance.now();const $=id=>document.getElementById(id);const age=$('age'),diff=$('diff'),duration=$('duration');
$('play').onclick=()=>{playing=!playing;$('play').textContent=playing?'Pause':'Weiter'};$('reset').onclick=()=>{progress=0};
function draw(id,mode){const c=$(id),x=c.getContext('2d'),w=c.width,h=c.height,a=Number(age.value),d=Number(diff.value);x.clearRect(0,0,w,h);x.strokeStyle='#657894';x.setLineDash([7,8]);x.beginPath();x.moveTo(85,120);x.lineTo(435,120);x.stroke();x.setLineDash([]);
for(const [px,name,color] of [[85,'A · London','#51c6a4'],[435,'B · Shanghai','#7faaff']]){x.strokeStyle=color;x.lineWidth=3;x.beginPath();x.arc(px,120,31,0,Math.PI*2);x.stroke();x.fillStyle='#e7efff';x.font='18px system-ui';x.textAlign='center';x.fillText(name,px,185)}
const p=progress;const px=85+(435-85)*p;const t=p<0.5?p*2:(1-p)*2;x.globalAlpha=Math.max(.18,1-t*.75);x.fillStyle='#f8ce71';x.beginPath();x.arc(px,120,12,0,Math.PI*2);x.fill();x.globalAlpha=1;
const ageB=mode===1?a:a+d;x.fillStyle='#dce7f8';x.font='15px system-ui';x.fillText('Alter A: '+a.toFixed(1)+' Jahre',125,32);x.fillText('Alter B: '+ageB.toFixed(1)+' Jahre',385,32);x.fillText('Übergang: '+Math.round(p*100)+' %',260,218);
$(mode===1?'s1':'s2').textContent='A: '+a.toFixed(1)+' Jahre | B: '+ageB.toFixed(1)+' Jahre | Differenz: '+(ageB-a).toFixed(1)+' Jahre';}
function frame(now){let dt=Math.min((now-last)/1000,.1);last=now;if(playing)progress=(progress+dt/Number(duration.value))%1;$('ageval').textContent=age.value;$('diffval').textContent=diff.value;$('durationval').textContent=duration.value;draw('c1',1);draw('c2',2);requestAnimationFrame(frame)}requestAnimationFrame(frame);
</script></body></html>'''

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = HTML.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == '__main__':
    url = 'http://127.0.0.1:8765'
    print('ZeroCore Raumzeitlabor v0.4:', url, flush=True)
    try:
        webbrowser.open(url)
        HTTPServer(('127.0.0.1', 8765), Handler).serve_forever()
    except KeyboardInterrupt:
        print('\nSimulation beendet.')
