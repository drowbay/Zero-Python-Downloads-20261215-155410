"""Zero Eckige Welt 2.0 / Pydroid 3 + pygame.
Oeffnen/Schliessen + volle Drehung + gegenlaeufige Vorder-/Rueckklappen.
Interpretation der zwei Standbilder nach Zeros Bewegungsbeschreibung.
Kein Nachweis einer Bewegung im Foto, keine physikalische Simulation.
Pydroid: ggf. pygame im Pip-Menue installieren, dann diese Datei starten.

Ein Zyklus dauert standardmaessig 12 s; phi=2*pi*t/T.
Vorderseite q=(1-cos(phi))/2, Rueckseite 1-q. Klappenwinkel=75 Grad*q.
Bei 0/3/6/9/12 s vorne 0/50/100/50/0 %, hinten umgekehrt.
Gesamtdrehung pro Zyklus 360 Grad. Irisradius 0.12+0.88*sin(phi)**2.
Front/Hinten bezeichnet die festen Bauteilseiten, nicht die Kamera.
Alle Modellflaechen sind polygonal. Farben: vorne Tuerkis, hinten Gold.
Touch: Ziehen dreht die Ansicht, Knoepfe steuern die Animation.
--test rendert vier Phasen und beendet sich (Desktop ohne Bildschirm moeglich).
"""
import math
import sys
TAU=2*math.pi

def state(t,period=12):
    p=TAU*t/period
    return p,(1-math.cos(p))/2,(1+math.cos(p))/2,0.12+0.88*math.sin(p)**2

def rot(v,yaw,pitch):
    x,y,z=v
    x,z=x*math.cos(yaw)+z*math.sin(yaw),-x*math.sin(yaw)+z*math.cos(yaw)
    y,z=y*math.cos(pitch)-z*math.sin(pitch),y*math.sin(pitch)+z*math.cos(pitch)
    return x,y,z

def radial(r,a,z): return (r*math.cos(a),r*math.sin(a),z)

def geometry(t):
    p,q,b,opening=state(t)
    faces=[]
    # 24 hinged trapezoids per side: outer edge fixed, inner edge folds outward.
    for side,amount,color in ((1,q,(52,188,168)),(-1,b,(208,155,66))):
        tilt=math.radians(75)*amount
        ri=2.25-0.8*math.cos(tilt)
        zi=side*(0.3+0.8*math.sin(tilt))
        for k in range(24):
            a=TAU*k/24; c=a+TAU/24*0.84
            faces.append(([radial(2.25,a,side*.3),radial(2.25,c,side*.3),
                           radial(ri,c,zi),radial(ri,a,zi)],color))
    # Six swept polygonal blades, aperture opens twice per full rotation.
    for k in range(6):
        a=TAU*k/6+p*.25
        points=[radial(1.5,a,0),radial(1.5,a+.82,0),
                radial(opening,a+1.12,0),radial(opening,a+.3,0)]
        faces.append((points,(100+15*(k%3),120+12*(k%3),174)))
    # Structural outer ring, polygon strips. It rotates together with the blades.
    for k in range(24):
        a=TAU*k/24; c=TAU*(k+1)/24
        faces.append(([radial(2.28,a,-.3),radial(2.28,c,-.3),
                       radial(2.28,c,.3),radial(2.28,a,.3)],(71,91,111)))
    return faces

def main():
    try: import pygame as pg
    except ImportError:
        print('Bitte pygame im Pip-Menue von Pydroid 3 installieren.'); return
    pg.display.init(); pg.font.init()
    screen=pg.display.set_mode((720,1000),pg.RESIZABLE)
    pg.display.set_caption('Zero | Eckige Welt 2.0')
    clock=pg.time.Clock()
    t=0.; speed=1.; paused=False; turn=True; yaw=.3; pitch=.38
    dragging=False; running=True; frame=0; test='--test' in sys.argv
    while running:
        dt=min(clock.tick(30)/1000,.05)
        w,h=screen.get_size(); u=max(10,min(w/31,h/44)); margin=int(u)
        font=pg.font.Font(None,int(u)); title=pg.font.Font(None,int(u*1.6))
        bh=int(u*2.25); gap=8; bw=(w-2*margin-2*gap)//3
        buttons=[pg.Rect(margin+(i%3)*(bw+gap),h-margin-(2-i//3)*(bh+gap),bw,bh) for i in range(6)]
        def press(pos):
            nonlocal paused,speed,turn,t,yaw,pitch,running,dragging
            for i,r in enumerate(buttons):
                if r.collidepoint(pos):
                    if i==0: paused=not paused
                    elif i==1: speed={.5:1.,1.:2.,2.:.5}[speed]
                    elif i==2: turn=not turn
                    elif i==3: t=0.;yaw=.3;pitch=.38;speed=1.;paused=False;turn=True
                    elif i==4: t+=1.5;paused=True
                    else: running=False
                    return
            dragging=True
        for e in pg.event.get():
            if e.type==pg.QUIT: running=False
            elif e.type==pg.KEYDOWN:
                if e.key==pg.K_ESCAPE: running=False
                elif e.key==pg.K_SPACE: paused=not paused
            elif e.type==pg.MOUSEBUTTONDOWN and e.button==1: press(e.pos)
            elif e.type==pg.MOUSEBUTTONUP: dragging=False
            elif e.type==pg.MOUSEMOTION and dragging:
                yaw+=e.rel[0]*.008;pitch+=e.rel[1]*.008
        if test: t=frame*3.
        elif not paused and not dragging: t+=dt*speed
        phase,front,back,aperture=state(t)
        screen.fill((11,17,28))
        def text(s,y,color=(196,211,225),large=False):
            screen.blit((title if large else font).render(s,True,color),(margin,int(y)))
        text('ZERO / FALTUNG + ROTATION',u,(103,227,192),True)
        text('Vorne: Tuerkis | Hinten: Gold | Iris: Violett',u*3)
        text('Bewegungsentwurf nach deiner Beschreibung',u*4.3)
        top=u*6; bottom=buttons[0].top-u*7
        cx,cy=w/2,(top+bottom)/2
        scale=max(8,min((w-2*margin)/5.8,(bottom-top)/5.8))
        angle=yaw+(phase if turn else 0)
        def transform(v): return rot(v,angle,pitch)
        def project(v):
            x,y,z=v
            # Mild perspective; positive z points toward viewer, camera at z=8.
            f=8/(8-z)
            return cx+scale*x*f,cy-scale*y*f
        mesh=[]
        for points,color in geometry(t):
            pts=[transform(v) for v in points]
            # Small quads keep painter-order errors limited for this illustrative model.
            mesh.append((sum(v[2] for v in pts)/len(pts),pts,color))
        for depth,pts,color in sorted(mesh,key=lambda a:a[0]):
            poly=[project(v) for v in pts]
            shade=.75+.25*(depth+3)/6
            pg.draw.polygon(screen,tuple(int(c*shade) for c in color),poly)
            pg.draw.polygon(screen,(179,200,199),poly,1)
        y=bottom+u*.5
        text('Zyklus %.1f / 12 s | Drehung %03d Grad'%(t%12,math.degrees(phase)%360),y)
        for j,(label,value,color) in enumerate((('Vorne',front,(52,188,168)),('Hinten',back,(208,155,66)))):
            yy=y+(j+1)*u*1.5
            text('%s %3d %%'%(label,round(value*100)),yy,color)
            r=pg.Rect(int(w*.38),int(yy),int(w*.55),int(u*.7))
            pg.draw.rect(screen,(37,49,63),r)
            pg.draw.rect(screen,color,(r.x,r.y,int(r.w*value),r.h))
        text('Ziehen: Ansicht | Schritt: +1.5 s | Modell, keine Messung',y+u*4.8)
        labels=['Weiter' if paused else 'Pause','Tempo %.1fx'%speed,'Drehung '+('AN' if turn else 'AUS'),'Reset','Schritt','Ende']
        for r,label in zip(buttons,labels):
            pg.draw.rect(screen,(31,57,70),r);pg.draw.rect(screen,(76,148,150),r,1)
            im=font.render(label,True,(231,240,245)); screen.blit(im,im.get_rect(center=r.center))
        pg.display.flip()
        if test:
            pg.image.save(screen,'Zero_Phase_%d.png'%frame)
            if frame==3: running=False
        frame+=1
    pg.quit()

if __name__=='__main__': main()
