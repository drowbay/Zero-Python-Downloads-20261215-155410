# ZERO GEOMETRY VORTEX v0.5 - Python 3 / Pydroid 3 / pygame
import math, os, traceback
try:
 import pygame
except Exception as exc:
 print('Pygame fehlt:', exc)
 raise
from math import sin,cos,pi,sqrt
# Begrenzte Zeichenflaeche statt voller Handy-Aufloesung (RAM-schonend)
os.environ.setdefault('SDL_VIDEO_CENTERED','1')
pygame.display.init()
pygame.font.init()
W,H=720,600
screen=pygame.display.set_mode((W,H))
pygame.display.set_caption('ZERO GEOMETRY VORTEX v0.5.1 SAFE')
clock=pygame.time.Clock(); font=pygame.font.SysFont(None,max(22,W//42)); small=pygame.font.SysFont(None,max(18,W//55))
BG=(5,9,21); palette=[(255,182,85),(84,214,255),(186,128,255),(115,245,170),(255,114,169),(247,236,110),(160,220,255)]
N=30; selected=0; mode='ALL'; auto=True; grids=True; rings=True; zoom=1.0; yaw=.3; pitch=-.20; roll=0.; spin=0.; phase=0.; object_angles=[[0.,0.,0.] for _ in range(N)]

def rot(p,a,b,c):
 x,y,z=p
 y,z=y*cos(a)-z*sin(a),y*sin(a)+z*cos(a)
 x,z=x*cos(b)+z*sin(b),-x*sin(b)+z*cos(b)
 x,y=x*cos(c)-y*sin(c),x*sin(c)+y*cos(c)
 return (x,y,z)
def edge_model(v,e):return v,e

def tetra(up=1):
 v=[(0,up*1.05,0)]+[(cos(2*pi*i/3)*.95,-up*.43,sin(2*pi*i/3)*.95) for i in range(3)]
 return v,[(i,j) for i in range(4) for j in range(i+1,4)]
def merged(models):
 v=[];e=[]
 for vv,ee in models:
  o=len(v);v+=vv;e +=[(a+o,b+o) for a,b in ee]
 return v,e
def ico():
 t=(1+sqrt(5))/2
 v=[(-1,t,0),(1,t,0),(-1,-t,0),(1,-t,0),(0,-1,t),(0,1,t),(0,-1,-t),(0,1,-t),(t,0,-1),(t,0,1),(-t,0,-1),(-t,0,1)]
 v=[tuple(.65*x for x in p) for p in v]
 ds=sorted({round(sum((v[0][k]-v[i][k])**2 for k in range(3)),5) for i in range(1,len(v))});d=ds[0]
 return v,[(i,j) for i in range(len(v)) for j in range(i+1,len(v)) if abs(sum((v[i][k]-v[j][k])**2 for k in range(3))-d)<.01]
def curve(f,n=54):
 v=[f(2*pi*i/n) for i in range(n)];return v,[(i,(i+1)%n) for i in range(n)]
def dna():
 v=[];e=[];n=24
 for i in range(n):
  t=i*4*pi/(n-1);y=1.05*(2*i/(n-1)-1)
  v.extend([(0.55*cos(t),y,.55*sin(t)),(-.55*cos(t),y,-.55*sin(t))])
  if i:e.extend([(2*i,2*i-2),(2*i+1,2*i-1)])
  if i%3==0:e.append((2*i,2*i+1))
 return v,e
def tesseract():
 v=[]
 for n in range(16):
  x,y,z,w=[1 if n>>k&1 else -1 for k in range(4)]
  factor=.85/(1.9-.38*w);v.append((x*factor,y*factor,z*factor))
 return v,[(i,i^(1<<k)) for i in range(16) for k in range(4) if i<(i^(1<<k))]
def shape(kind):
 if kind==0:return merged([tetra(1),tetra(-1)])
 if kind==1:return dna()
 if kind==2:return ico()
 if kind==3:return curve(lambda t:((.68+.25*cos(3*t))*cos(2*t),(.68+.25*cos(3*t))*sin(2*t),.3*sin(3*t)))
 if kind==4:return merged([tetra(1),tetra(-1)])
 if kind==5:return curve(lambda t:(.95*sin(t),.45*sin(2*t),.38*cos(t)))
 return tesseract()
shapes=[shape(i) for i in range(7)]

def project(p):
 x,y,z=rot(p,pitch,yaw,roll); dist=19.;depth=dist-z
 if depth<.5:return None
 scale=min(W,H)*.96*zoom/depth
 return (int(W/2+x*scale),int((H-100)/2-y*scale),depth)
def draw_line(p,q,color,width=1):
 a=project(p);b=project(q)
 if a and b:pygame.draw.line(screen,color,a[:2],b[:2],width)
def button_rects():
 labels=['ALLE / EINZEL','<','>','AUTO','GITTER','RINGE','ZOOM +','ZOOM -','RESET']
 cols=3;gap=5;bh=max(43,min(65,H//12));bw=(W-4*gap)//3
 return [(label,pygame.Rect(gap+(i%cols)*(bw+gap),H-3*(bh+gap)+(i//cols)*(bh+gap),bw,bh)) for i,label in enumerate(labels)]
def click(label):
 global mode,selected,auto,grids,rings,zoom,yaw,pitch,roll,spin,phase
 if label=='ALLE / EINZEL':mode='ONE' if mode=='ALL' else 'ALL'
 elif label=='<':selected=(selected-1)%N
 elif label=='>':selected=(selected+1)%N
 elif label=='AUTO':auto=not auto
 elif label=='GITTER':grids=not grids
 elif label=='RINGE':rings=not rings
 elif label=='ZOOM +':zoom=min(3.,zoom*1.2)
 elif label=='ZOOM -':zoom=max(.35,zoom/1.2)
 elif label=='RESET':yaw=.3;pitch=-.20;roll=0.;zoom=1.;spin=0.;phase=0.;object_angles[:]=[[0.,0.,0.] for _ in range(N)]

def world_point(p,i):
 t=i*2*pi/7+spin;radius=2.1+1.25*(i/(N-1));height=(i-(N-1)/2)*.54
 angle=object_angles[i];q=rot(p,*angle)
 q=rot(q,0,t,0)
 return (q[0]+radius*cos(t),q[1]+height,q[2]+radius*sin(t))

def render():
 screen.fill(BG)
 if rings:
  for radius in (2.,3.1,4.2,5.3):
   for j in range(72):
    a=j*2*pi/72;b=(j+1)*2*pi/72
    draw_line((radius*cos(a),-9.0,radius*sin(a)),(radius*cos(b),-9.0,radius*sin(b)),(54,75,105))
 items=[]
 for i in range(N):
  vv,ee=shapes[i%7];points=[world_point(p,i) for p in vv]
  center=world_point((0,0,0),i);depth=rot(center,pitch,yaw,roll)[2]
  items.append((depth,i,points,ee,center))
 for _,i,points,ee,center in sorted(items):
  col=palette[i%7]; col=tuple(min(255,int(c*(1 if i==selected else .78))) for c in col)
  for a,b in ee:
   draw_line(points[a],points[b],col,2 if i==selected else 1)
  if grids and i%7 in (0,2,4,6):
   # Additional triangulated struts, without inventing image-exact coordinates.
   step=max(1,len(points)//7)
   for j in range(0,len(points),step):draw_line(points[j],center,tuple(int(c*.32) for c in col))
  if i==selected:
   pos=project(center)
   if pos:pygame.draw.circle(screen,(255,255,255),pos[:2],7,2)
 # Spiral connecting the 30 centers
 for i in range(N-1):draw_line(world_point((0,0,0),i),world_point((0,0,0),i+1),(115,91,58),2)
 name=['Merkaba','DNA','Ikosaeder','Torus-Knoten','Sterntetraeder','Unendlichkeit','Tesserakt'][selected%7]
 screen.blit(font.render('ZERO VORTEX SAFE v0.5.1 | 30 Formen',True,(225,236,255)),(10,9))
 screen.blit(small.render('Modus: %s  |  Nr. %02d: %s'%(mode,selected+1,name),True,(180,210,239)),(10,39))
 screen.blit(small.render('Ziehen: drehen   |   Zwei Finger: Zoom   |   Auswahl: < >',True,(160,184,211)),(10,64))
 for label,r in button_rects():
  active=(label=='AUTO' and auto) or (label=='GITTER' and grids) or (label=='RINGE' and rings)
  pygame.draw.rect(screen,(35,73,100) if active else (24,35,57),r,border_radius=9)
  pygame.draw.rect(screen,(75,105,135),r,1,border_radius=9)
  txt=small.render(label,True,(242,248,255));screen.blit(txt,txt.get_rect(center=r.center))
 pygame.display.flip()

drag=False;last=None;fingers={};running=True
while running:
 dt=min(clock.tick(25)/1000,.06)
 for event in pygame.event.get():
  if event.type==pygame.QUIT:running=False
  elif event.type==pygame.VIDEORESIZE:pass
  elif event.type==pygame.MOUSEBUTTONDOWN:
   if event.button==1:
    last=event.pos;drag=True
   elif event.button==4:zoom=min(3,zoom*1.1)
   elif event.button==5:zoom=max(.35,zoom/1.1)
  elif event.type==pygame.MOUSEBUTTONUP:
   if event.button==1:
    if last and math.dist(last,event.pos)<15:
     for label,r in button_rects():
      if r.collidepoint(event.pos):click(label);break
    drag=False;last=None
  elif event.type==pygame.MOUSEMOTION and drag and last and not getattr(event,'touch',False):
   if event.buttons[0]:
    dx=event.pos[0]-last[0];dy=event.pos[1]-last[1]
    if mode=='ALL':yaw+=dx*.009;pitch+=dy*.009
    else:object_angles[selected][1]+=dx*.009;object_angles[selected][0]+=dy*.009
    last=event.pos
  elif event.type==getattr(pygame,'FINGERDOWN',-100):fingers[event.finger_id]=(event.x*W,event.y*H)
  elif event.type==getattr(pygame,'FINGERMOTION',-101):
   old=fingers.get(event.finger_id,(event.x*W,event.y*H));new=(event.x*W,event.y*H)
   if len(fingers)==1:
    dx=new[0]-old[0];dy=new[1]-old[1]
    if mode=='ALL':yaw+=dx*.009;pitch+=dy*.009
    else:object_angles[selected][1]+=dx*.009;object_angles[selected][0]+=dy*.009
   elif len(fingers)>=2:
    other=next((v for k,v in fingers.items() if k!=event.finger_id),None)
    if other:
     d0=math.dist(old,other);d1=math.dist(new,other)
     if d0>20:zoom=max(.35,min(3,zoom*d1/d0))
   fingers[event.finger_id]=new
  elif event.type==getattr(pygame,'FINGERUP',-102):
   pos=fingers.pop(event.finger_id,None)
   if pos and event.y*H>H-3*(max(43,min(65,H//12))+5):
    if math.dist(pos,(event.x*W,event.y*H))<20:
     for label,r in button_rects():
      if r.collidepoint(pos):click(label);break
  elif event.type==pygame.KEYDOWN:
   if event.key==pygame.K_ESCAPE:running=False
   elif event.key==pygame.K_q:roll-=.12
   elif event.key==pygame.K_e:roll+=.12
   elif event.key==pygame.K_LEFT:click('<')
   elif event.key==pygame.K_RIGHT:click('>')
 if auto:
  spin+=dt*.10
  if mode=='ALL':yaw+=dt*.08
  else:object_angles[selected][1]+=dt*.45
 render()
pygame.quit()
