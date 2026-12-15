# ZERO SPIRAL PYRAMIDEN v0.4 - Pydroid 3 / pygame
# Installation: pip install pygame
import math, pygame
from pygame.math import Vector3
pygame.init()
info=pygame.display.Info(); W=max(360,info.current_w or 800); H=max(600,info.current_h or 900)
screen=pygame.display.set_mode((W,H),pygame.RESIZABLE)
pygame.display.set_caption('ZERO - 10 Spiral-Pyramiden')
clock=pygame.time.Clock(); font=pygame.font.SysFont(None,max(22,W//34)); small=pygame.font.SysFont(None,max(18,W//47))
N=10; angles=[[0.,0.,0.] for _ in range(N)]; world=[-.23,.25,0.]; selected=0; mode='ALLE'; zoom=1.; auto=False; grids=True; spiral=True; rings=True
finger=None; last=None
GOLD=(255,185,65); BLUE=(90,190,255); WHITE=(230,240,255); MUTED=(135,155,185)

def rot(p,a):
 x,y,z=p; ax,ay,az=a
 c,s=math.cos(ax),math.sin(ax); y,z=y*c-z*s,y*s+z*c
 c,s=math.cos(ay),math.sin(ay); x,z=x*c+z*s,-x*s+z*c
 c,s=math.cos(az),math.sin(az); x,y=x*c-y*s,x*s+y*c
 return (x,y,z)

def project(p):
 x,y,z=rot(p,world); depth=max(3.0,13-z); scale=min(W,H)*.91*zoom/depth
 return (int(W/2+x*scale),int(H*.48-y*scale))

def line(a,b,color,width=1):
 pygame.draw.line(screen,color,project(a),project(b),width)

def dot(p,color,r=3): pygame.draw.circle(screen,color,project(p),r)

def layer(n):
 # Die Ebenen bleiben auf einer senkrechten Achse; jeder Layer kann frei rotieren.
 cy=(n-(N-1)/2)*.79; radius=.82; height=.53
 # quadratische Pyramide mit horizontaler Basis und Spitze
 verts=[(-radius,-height,-radius),(radius,-height,-radius),(radius,-height,radius),(-radius,-height,radius),(0,height,0)]
 # Spiralversatz: 130 Grad je Ebene; bei Quadrat optisch modulo 90 Grad
 a=[angles[n][0],angles[n][1]+math.radians(130*n),angles[n][2]]
 return [(x, y+cy, z) for x,y,z in (rot(p,a) for p in verts)]

def polyline(points,col,width=1,closed=False):
 for i in range(len(points)-1): line(points[i],points[i+1],col,width)
 if closed: line(points[-1],points[0],col,width)

def draw_layer(n):
 v=layer(n); col=WHITE if n==selected and mode=='EINZELN' else GOLD
 polyline(v[:4],col,2,True)
 for i in range(4): line(v[i],v[4],col,2)
 if grids:
  # Diagonalen und echte interpolierte Kanten-/Flächengitter
  line(v[0],v[2],BLUE); line(v[1],v[3],BLUE)
  for i in range(4):
   j=(i+1)%4
   for t in (.25,.5,.75):
    p=tuple(v[i][k]*(1-t)+v[4][k]*t for k in range(3))
    q=tuple(v[j][k]*(1-t)+v[4][k]*t for k in range(3))
    line(p,q,(65,105,145))
   for t in (.33,.66):
    p=tuple(v[i][k]*(1-t)+v[j][k]*t for k in range(3))
    line(p,v[4],(80,125,175))
  # Stern aus Mittelpunkten der Grundkanten
  mids=[tuple((v[i][k]+v[(i+1)%4][k])/2 for k in range(3)) for i in range(4)]
  polyline(mids,(95,155,205),1,True)
 dot(v[4],col,4)
 return v

def draw_circle(r,y,col,steps=100):
 pts=[(r*math.cos(2*math.pi*i/steps),y,r*math.sin(2*math.pi*i/steps)) for i in range(steps)]
 polyline(pts,col,1,True)

def button(rect,text,active=False):
 pygame.draw.rect(screen,(50,76,103) if active else (30,39,58),rect,border_radius=9)
 pygame.draw.rect(screen,(92,124,159),rect,1,border_radius=9)
 txt=small.render(text,True,WHITE); screen.blit(txt,txt.get_rect(center=rect.center))

def controls():
 global W,H
 bw=W//4; bh=max(43,H//19); y=H-bh*2-12
 labels=[('ALLE',mode=='ALLE'),('EINZELN',mode=='EINZELN'),('AUTO',auto),('RESET',False),('ZURUECK',False),('WEITER',False),('ZOOM -',False),('ZOOM +',False)]
 rects=[]
 for i,(name,active) in enumerate(labels):
  rect=pygame.Rect((i%4)*bw+3,y+(i//4)*(bh+4),bw-6,bh)
  button(rect,name,active);rects.append((name,rect))
 return rects

def reset():
 global angles,world,zoom,selected,auto
 angles=[[0.,0.,0.] for _ in range(N)];world=[-.23,.25,0.];zoom=1.;selected=0;auto=False

def action(name):
 global mode,auto,selected,zoom
 if name=='ALLE':mode='ALLE'
 elif name=='EINZELN':mode='EINZELN'
 elif name=='AUTO':auto=not auto
 elif name=='RESET':reset()
 elif name=='ZURUECK':selected=(selected-1)%N;mode='EINZELN'
 elif name=='WEITER':selected=(selected+1)%N;mode='EINZELN'
 elif name=='ZOOM -':zoom=max(.45,zoom*.85)
 elif name=='ZOOM +':zoom=min(2.8,zoom*1.15)

running=True
while running:
 W,H=screen.get_size();screen.fill((6,11,22))
 if auto:world[1]+=.008
 if rings:
  for r in (1.1,1.8,2.5,3.2):draw_circle(r,-4.35,(65,55,35))
  for i in range(16):
   a=i*math.tau/16;dot((3.2*math.cos(a),-4.35,3.2*math.sin(a)),GOLD,2)
 layers=[draw_layer(i) for i in range(N)]
 if spiral:
  # Sichtbare Spirale um die vertikale Achse; Segmente in 3D
  pts=[]
  for j in range(300):
   t=j/299; theta=t*math.radians(130*(N-1)); y=-3.65+7.3*t
   pts.append((1.22*math.cos(theta),y,1.22*math.sin(theta)))
  polyline(pts,(190,125,35),2)
  for i in range(N-1):line(layers[i][4],layers[i+1][4],(90,90,120))
 header=font.render('ZERO | 10 PYRAMIDEN 3D',True,WHITE);screen.blit(header,(12,10))
 status=small.render('Modus: %s   Ebene: %d/10   Winkel: 130 Grad'%(mode,selected+1),True,GOLD);screen.blit(status,(12,40))
 hint=small.render('Finger ziehen: drehen | Zwei Finger: Zoom',True,MUTED);screen.blit(hint,(12,64))
 rects=controls()
 pygame.display.flip()
 for ev in pygame.event.get():
  if ev.type==pygame.QUIT:running=False
  elif ev.type==pygame.KEYDOWN:
   if ev.key==pygame.K_ESCAPE:running=False
   elif ev.key==pygame.K_SPACE:action('AUTO')
   elif ev.key==pygame.K_LEFT:action('ZURUECK')
   elif ev.key==pygame.K_RIGHT:action('WEITER')
  elif ev.type==pygame.MOUSEBUTTONDOWN:
   if ev.button==1:
    hit=False
    for name,r in rects:
     if r.collidepoint(ev.pos):action(name);hit=True;break
    if not hit:finger='mouse';last=ev.pos
   elif ev.button==4:zoom=min(2.8,zoom*1.1)
   elif ev.button==5:zoom=max(.45,zoom/1.1)
  elif ev.type==pygame.MOUSEBUTTONUP:
   if ev.button==1:finger=None;last=None
  elif ev.type==pygame.MOUSEMOTION and finger=='mouse' and last:
   dx=ev.pos[0]-last[0];dy=ev.pos[1]-last[1];last=ev.pos
   target=world if mode=='ALLE' else angles[selected]
   target[1]+=dx*.009;target[0]+=dy*.009
 clock.tick(40)
pygame.quit()
