#!/usr/bin/env python3
# ZeroCore Raumzeitlabor v0.6 – Hindi / UTF-8 binary
from http.server import BaseHTTPRequestHandler, HTTPServer
import webbrowser

HTML = r'''<!doctype html><html lang="hi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZeroCore समय-स्थान प्रयोगशाला</title><style>
body{background:#0c1220;color:#e8f1ff;font:16px system-ui,sans-serif;margin:0;padding:18px}h1{font-size:1.5rem}p{line-height:1.5}.wrap{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.panel{background:#172338;border:1px solid #40506a;border-radius:12px;padding:14px}canvas{width:100%;height:190px;background:#0b1528;border-radius:8px}label{display:block;margin:12px 0}input{width:100%}button{padding:9px 16px;margin:5px 4px 5px 0;border:0;border-radius:8px;background:#48b4a1;color:#07151b;font-weight:bold}.muted{color:#b8c5d6}.binary{overflow-wrap:anywhere;font:12px monospace;background:#09111d;padding:10px;border-radius:8px}@media(max-width:640px){.wrap{grid-template-columns:1fr}}
</style></head><body><h1>🌌 ZeroCore – समय और स्थान प्रयोगशाला v0.6</h1><p>लंदन (A) → शंघाई (B) | दो काल्पनिक मॉडलों की तुलना</p>
<div class="wrap"><section class="panel"><h2>मॉडल १: सीधा रास्ता</h2><canvas id="c1" width="450" height="190"></canvas><p id="info1"></p></section><section class="panel"><h2>मॉडल २: काल्पनिक समय-द्वार</h2><canvas id="c2" width="450" height="190"></canvas><p id="info2"></p></section></div>
<label>गति / Speed (km/s): <output id="speedOut">250</output><input id="speed" type="range" min="10" max="1000" value="250"></label>
<label>शुरुआती जैविक आयु / Start age: <output id="ageOut">40</output><input id="age" type="range" min="20" max="90" value="40"></label>
<label>काल्पनिक अंतिम आयु / Hypothetical final age: <output id="endOut">20</output><input id="endAge" type="range" min="1" max="90" value="20"></label>
<label>द्वार की अवधि / Transition duration (s): <output id="portalOut">5</output><input id="portal" type="range" min="1" max="60" value="5"></label>
<button id="start">▶ शुरू</button><button id="pause">⏸ रोकें</button><button id="reset">↺ रीसेट</button>
<p><b>चार घड़ियाँ:</b> पृथ्वी का समय (Earth), निजी समय (Proper time), जैविक आयु (Biological age), सीधी यात्रा का समय (Direct-route time).</p>
<p id="clocks"></p><p><b>UTF-8 बाइनरी / Binary:</b> <span id="binary" class="binary"></span></p>
<p class="muted">वैज्ञानिक टिप्पणी: जैविक कायाकल्प और द्वार केवल काल्पनिक हैं। दूरी और स्थिर गति से यात्रा-समय गणितीय तुलना हैं; पृथ्वी के अंदर वास्तविक यात्रा या सापेक्षता का पूर्ण समाधान नहीं।</p>
<script>
const D=8418.78;let progress=0,running=false,last=0;
const $=id=>document.getElementById(id);
function val(id){return +$(id).value}
function fmt(x){return Number(x).toFixed(2)}
function draw(id,phase,portal){let c=$(id),x=c.getContext('2d');x.clearRect(0,0,c.width,c.height);x.strokeStyle=portal?'#a68cff':'#48b4a1';x.lineWidth=4;x.beginPath();x.moveTo(48,100);if(portal){x.bezierCurveTo(140,20,300,180,400,100)}else{x.lineTo(400,100)}x.stroke();for(let [px,t] of [[48,'A'],[400,'B']]){x.beginPath();x.fillStyle='#e8f1ff';x.arc(px,100,13,0,7);x.fill();x.fillStyle='#0b1528';x.font='bold 14px sans-serif';x.textAlign='center';x.fillText(t,px,105)}let px=48+352*phase,py=portal?100-80*Math.sin(Math.PI*phase)*Math.cos(Math.PI*phase):100;x.beginPath();x.arc(px,py,8,0,7);x.fillStyle='#ffc66d';x.fill()}
function render(){let speed=val('speed'),age=val('age'),end=val('endAge'),portal=val('portal'),direct=D/speed;['speed','age','portal'].forEach(id=>$(id+'Out').textContent=val(id));$('endOut').textContent=end;draw('c1',progress,false);draw('c2',progress,true);let t1=progress*direct,t2=progress*portal;let beta=speed/299792.458;let proper=t1*Math.sqrt(Math.max(0,1-beta*beta));let bio=age+(end-age)*progress;
$('info1').textContent=`सीधा रास्ता: ${fmt(D)} km | यात्रा समय: ${fmt(direct)} s`;
$('info2').textContent=`काल्पनिक द्वार: ${fmt(portal)} s | आयु: ${fmt(bio)} वर्ष | स्मृति संरक्षित (मॉडल मान्यता)`;
$('clocks').textContent=`🌍 पृथ्वी: ${fmt(t1)} s | ⌚ निजी: ${fmt(proper)} s | 🧬 जैविक: ${fmt(bio)} वर्ष | 🚀 सीधा रास्ता: ${fmt(direct)} s | द्वार का समय: ${fmt(t2)} s`;
const bytes=new TextEncoder().encode(`समय A→B ${fmt(t2)}s`);$('binary').textContent=Array.from(bytes,b=>b.toString(2).padStart(8,'0')).join(' ')}
function frame(ts){if(running){if(last)progress=Math.min(1,progress+(ts-last)/12000);last=ts;if(progress>=1)running=false;render()}else last=0;requestAnimationFrame(frame)}
$('start').onclick=()=>{if(progress>=1)progress=0;running=true};$('pause').onclick=()=>running=false;$('reset').onclick=()=>{running=false;progress=0;render()};for(let id of ['speed','age','endAge','portal'])$(id).oninput=render;render();requestAnimationFrame(frame);
</script></body></html>'''
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data=HTML.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers();self.wfile.write(data)
if __name__=='__main__':
    print('Browser: http://127.0.0.1:8765')
    HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
