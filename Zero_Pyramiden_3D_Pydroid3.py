"""Zero Pyramiden 3D - Pydroid 3 / pygame, no OpenGL required."""
import math
import pygame

pygame.init()
info = pygame.display.Info()
W, H = min(info.current_w or 900, 1100), min(info.current_h or 700, 1900)
if W < 400: W = 800
if H < 400: H = 650
screen = pygame.display.set_mode((W, H), pygame.RESIZABLE)
pygame.display.set_caption('Zero | Doppelpyramide 3D')
clock = pygame.time.Clock()
font = pygame.font.SysFont(None, 27)
small = pygame.font.SysFont(None, 22)
vertices = []
edges = []

def point(x,y,z):
    vertices.append((x,y,z)); return len(vertices)-1

def line(a,b,kind=0):
    edges.append((a,b,kind))

def ring(radius,y,n=72,kind=2):
    ids=[point(radius*math.cos(2*math.pi*i/n),y,radius*math.sin(2*math.pi*i/n)) for i in range(n)]
    for i in range(n):line(ids[i],ids[(i+1)%n],kind)
    return ids

# Main geometry: two pyramids sharing an equatorial square.
top=point(0,2.1,0); bottom=point(0,-2.1,0)
base=[point(2.15*math.cos(math.pi/4+i*math.pi/2),0,2.15*math.sin(math.pi/4+i*math.pi/2)) for i in range(4)]
for i in range(4):
    line(top,base[i]);line(bottom,base[i]);line(base[i],base[(i+1)%4])
# Secondary inner pyramid and visible triangulated structural members.
midtop=point(0,0.65,0); midbottom=point(0,-0.65,0)
for i in range(4):
    line(midtop,base[i],1);line(midbottom,base[i],1)
    line(midtop,base[(i+1)%4],1)
# Repeated intermediate triangular cross sections and their diagonal struts.
for frac in (0.25,0.5,0.75):
    for apex in (top,bottom):
        a=vertices[apex]
        pts=[]
        for b in base:
            v=vertices[b]
            pts.append(point(*(a[k]*(1-frac)+v[k]*frac for k in range(3))))
        for i in range(4):
            line(pts[i],pts[(i+1)%4],1)
            line(pts[i],base[(i+1)%4],1)
# Radial reference plane and concentric circles under the object.
for r in (1.55,2.35,2.85):ring(r,-2.28,96,2)
for i in range(12):
    a=2*math.pi*i/12
    line(point(0,-2.28,0),point(2.85*math.cos(a),-2.28,2.85*math.sin(a)),2)

ax,ay,az=0.28,-0.4,0.0
zoom=1.0
spin=False
show_grid=True
show_rings=True
last=None
running=True

def rotate(v):
    x,y,z=v
    c,s=math.cos(ax),math.sin(ax); y,z=y*c-z*s,y*s+z*c
    c,s=math.cos(ay),math.sin(ay); x,z=x*c+z*s,-x*s+z*c
    c,s=math.cos(az),math.sin(az); x,y=x*c-y*s,x*s+y*c
    return x,y,z

def button(label,x,y,w=100):
    rect=pygame.Rect(x,y,w,42)
    pygame.draw.rect(screen,(35,48,69),rect,border_radius=9)
    pygame.draw.rect(screen,(93,130,165),rect,1,border_radius=9)
    surf=small.render(label,True,(242,245,251))
    screen.blit(surf,surf.get_rect(center=rect.center))
    return rect

while running:
    W,H=screen.get_size()
    buttons=[('Reset',10,H-53,85),('Auto',105,H-53,80),('Gitter',195,H-53,90),('Ringe',295,H-53,85),('+',W-100,H-105,42),('-',W-52,H-105,42)]
    for event in pygame.event.get():
        if event.type==pygame.QUIT:running=False
        elif event.type==pygame.KEYDOWN:
            if event.key==pygame.K_ESCAPE:running=False
            elif event.key==pygame.K_SPACE:spin=not spin
            elif event.key==pygame.K_r:ax,ay,az=.28,-.4,0.;zoom=1.
            elif event.key==pygame.K_LEFT:ay-=.12
            elif event.key==pygame.K_RIGHT:ay+=.12
            elif event.key==pygame.K_UP:ax-=.12
            elif event.key==pygame.K_DOWN:ax+=.12
            elif event.key==pygame.K_q:az-=.12
            elif event.key==pygame.K_e:az+=.12
        elif event.type==pygame.MOUSEBUTTONDOWN:
            x,y=event.pos
            if y>=H-112:
                for name,bx,by,bw in buttons:
                    if pygame.Rect(bx,by,bw,42).collidepoint(x,y):
                        if name=='Reset':ax,ay,az=.28,-.4,0.;zoom=1.
                        elif name=='Auto':spin=not spin
                        elif name=='Gitter':show_grid=not show_grid
                        elif name=='Ringe':show_rings=not show_rings
                        elif name=='+':zoom=min(3.,zoom*1.15)
                        elif name=='-':zoom=max(.3,zoom/1.15)
                        break
                last=None
            else:last=(x,y)
        elif event.type==pygame.MOUSEBUTTONUP:last=None
        elif event.type==pygame.MOUSEMOTION and last is not None:
            x,y=event.pos
            dx,dy=x-last[0],y-last[1]
            ay+=dx*.009;ax+=dy*.009
            last=(x,y)
        elif event.type==pygame.MOUSEWHEEL:
            zoom=max(.3,min(3.,zoom*(1.1**event.y)))
        elif event.type==pygame.FINGERDOWN:
            last=(event.x*W,event.y*H)
        elif event.type==pygame.FINGERMOTION and last is not None:
            x,y=event.x*W,event.y*H
            ay+=(x-last[0])*.009;ax+=(y-last[1])*.009
            last=(x,y)
        elif event.type==pygame.FINGERUP:last=None
    if spin:ay+=.008;az+=.002
    screen.fill((5,9,18))
    scale=min(W*.40,H*.33)*zoom/2.5
    projected=[]
    for v in vertices:
        x,y,z=rotate(v)
        depth=8/(8+z*.16)
        projected.append((int(W/2+x*scale*depth),int((H-90)/2-y*scale*depth),z))
    # Draw far lines first; preserve all structural segments.
    for a,b,kind in sorted(edges,key=lambda e:(projected[e[0]][2]+projected[e[1]][2])/2,reverse=True):
        if kind==1 and not show_grid:continue
        if kind==2 and not show_rings:continue
        color=((235,244,255) if kind==0 else (72,151,202) if kind==1 else (217,160,79))
        pygame.draw.aaline(screen,color,projected[a][:2],projected[b][:2])
    for idx in [top,bottom]+base+[midtop,midbottom]:
        pygame.draw.circle(screen,(250,235,194),projected[idx][:2],4)
    screen.blit(font.render('ZERO | PYRAMID GRID 3D',True,(237,243,250)),(12,12))
    screen.blit(small.render('Finger ziehen: drehen  |  Q/E: Rollachse',True,(171,192,215)),(12,43))
    screen.blit(small.render('Rekonstruktion, keine exakten Tiefendaten',True,(171,192,215)),(12,67))
    for name,bx,by,bw in buttons:button(name,bx,by,bw)
    pygame.display.flip()
    clock.tick(60)
pygame.quit()
