"""Z Cube Bloch v0.3.1 — Pydroid 3 / desktop Matplotlib.
Install: pip install numpy matplotlib
Six independently hinged full-size cube faces, manual sliders, animation,
Bloch-vector visualization, global view rotation, and basic collision warning.
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, Button, CheckButtons
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

NAMES = ['Oben', 'Unten', 'Links', 'Rechts', 'Vorne', 'Hinten']
START = np.array([75., 30., 45., 120., 90., 180.])
COLORS = ['#34bfff', '#f5bb42', '#42d99a', '#ef76ac', '#a58aff', '#ff9056']
# Face local geometry: center, outward normal, hinge edge direction.
# The hinge is the edge where the local coordinate 'u' equals -1.
FACES = [
    (np.array([0., 0., 1.]), np.array([0., 0., 1.]), np.array([1., 0., 0.])),
    (np.array([0., 0.,-1.]), np.array([0., 0.,-1.]), np.array([1., 0., 0.])),
    (np.array([-1.,0., 0.]), np.array([-1.,0., 0.]), np.array([0., 1., 0.])),
    (np.array([ 1.,0., 0.]), np.array([ 1.,0., 0.]), np.array([0., 1., 0.])),
    (np.array([0.,-1., 0.]), np.array([0.,-1., 0.]), np.array([1., 0., 0.])),
    (np.array([0., 1., 0.]), np.array([0., 1., 0.]), np.array([1., 0., 0.])),
]

def unit(v):
    return v / np.linalg.norm(v)

def rotate(points, origin, axis, degrees):
    """Rodrigues rotation around an axis through origin."""
    theta = np.deg2rad(degrees)
    p = np.asarray(points) - origin
    return (origin + p*np.cos(theta) +
            np.cross(axis, p)*np.sin(theta) +
            np.outer(np.dot(p, axis), axis)*(1-np.cos(theta)))

def face_vertices(face_index, degrees):
    center, normal, u = FACES[face_index]
    v = unit(np.cross(normal, u))
    hinge = center - u
    corners = np.array([center-u-v, center+u-v,
                        center+u+v, center-u+v])
    # Choose direction so the face center moves INTO the cube at 90 degrees.
    inward_test = rotate(center[None, :], hinge, v, 90)[0]
    sign = 1 if np.dot(inward_test-center, normal) < 0 else -1
    return rotate(corners, hinge, v, sign*degrees)

def bloch_vector(theta_deg, phi_deg):
    t, p = np.deg2rad([theta_deg, phi_deg])
    return np.array([np.sin(t)*np.cos(p), np.sin(t)*np.sin(p), np.cos(t)])

def face_collision_flags(polygons):
    """Approximate collision warnings: intersections of panel triangles.
    Adjacent panels share cube edges when closed; ignore shared-edge contacts.
    Uses sampled interior points and plane proximity, so warnings are heuristic.
    """
    flags = set()
    for i in range(6):
        a = polygons[i]
        na = unit(np.cross(a[1]-a[0], a[3]-a[0]))
        for j in range(i+1, 6):
            b = polygons[j]
            nb = unit(np.cross(b[1]-b[0], b[3]-b[0]))
            # Detect non-coplanar intersections by checking edge-plane crossings
            def crosses(poly, other, n):
                for k in range(4):
                    p, q = poly[k], poly[(k+1)%4]
                    dp, dq = np.dot(p-other[0], n), np.dot(q-other[0], n)
                    if dp*dq >= -1e-9 or abs(dp-dq) < 1e-9:
                        continue
                    x = p + (q-p)*(dp/(dp-dq))
                    e1, e2 = other[1]-other[0], other[3]-other[0]
                    r = x-other[0]
                    s = np.dot(r,e1)/np.dot(e1,e1)
                    t = np.dot(r,e2)/np.dot(e2,e2)
                    if 0.015 < s < 0.985 and 0.015 < t < 0.985:
                        return True
                return False
            if crosses(a,b,nb) or crosses(b,a,na):
                flags.update([i,j])
    return flags

class App:
    def __init__(self):
        self.angles = START.copy()
        self.running = False
        self.speed = 25.0  # degrees per second
        self.direction = np.array([1.,-1.,1.,-1.,1.,-1.])
        self.theta, self.phi = 75., 45.
        self.auto_bloch = True
        self.elapsed = 0.0
        self.fig = plt.figure(figsize=(10, 9.5), facecolor='#111827')
        self.ax = self.fig.add_axes([0.04, 0.36, 0.64, 0.58], projection='3d')
        self.bax = self.fig.add_axes([0.70, 0.63, 0.28, 0.30], projection='3d')
        self.fig.text(.05,.965,'Z CUBE BLOCH  v0.3.1', color='white', fontsize=15, weight='bold')
        self.status = self.fig.text(.05,.325,'',color='white',fontsize=9)
        self.readout = self.fig.text(.70,.59,'',color='white',fontsize=9)
        self.sliders = []
        for i, name in enumerate(NAMES):
            ax = self.fig.add_axes([.16, .275-i*.036, .49, .020], facecolor='#273449')
            slider = Slider(ax, name, 0, 180, valinit=float(START[i]), valstep=1,
                            color=COLORS[i])
            slider.label.set_color('white')
            slider.valtext.set_color('white')
            slider.on_changed(lambda value, idx=i: self.on_face(idx,value))
            self.sliders.append(slider)
        spax = self.fig.add_axes([.75,.46,.19,.025], facecolor='#273449')
        self.speed_slider = Slider(spax,'Tempo',1,120,valinit=25,valstep=1,color='#49c6e5')
        self.speed_slider.label.set_color('white')
        self.speed_slider.valtext.set_color('white')
        self.speed_slider.on_changed(lambda v: setattr(self,'speed',float(v)))
        thax = self.fig.add_axes([.75,.41,.19,.025], facecolor='#273449')
        self.theta_slider = Slider(thax,'θ',0,180,valinit=self.theta,valstep=1,color='#bd91ff')
        self.theta_slider.label.set_color('white'); self.theta_slider.valtext.set_color('white')
        self.theta_slider.on_changed(self.on_theta)
        phax = self.fig.add_axes([.75,.36,.19,.025], facecolor='#273449')
        self.phi_slider = Slider(phax,'φ',0,360,valinit=self.phi,valstep=1,color='#ffbb66')
        self.phi_slider.label.set_color('white'); self.phi_slider.valtext.set_color('white')
        self.phi_slider.on_changed(self.on_phi)
        bax = self.fig.add_axes([.71,.23,.12,.05]); self.play_button = Button(bax,'Start',color='#93e2cb')
        self.play_button.on_clicked(self.toggle)
        rax = self.fig.add_axes([.85,.23,.12,.05]); reset_button = Button(rax,'Reset',color='#f8c7ba')
        reset_button.on_clicked(self.reset)
        cax = self.fig.add_axes([.73,.14,.23,.06],facecolor='#111827')
        checks = CheckButtons(cax,['Bloch automatisch'],[self.auto_bloch])
        for label in checks.labels: label.set_color('white')
        checks.on_clicked(self.toggle_auto_bloch)
        self.fig.text(.71,.09,'3D-Ansicht: mit Finger/Maus drehen',color='#cbd5e1',fontsize=8)
        self.timer = self.fig.canvas.new_timer(interval=50)
        self.timer.add_callback(self.tick)
        self.timer.start()
        self.draw()

    def on_face(self,i,v):
        self.angles[i] = float(v)
        self.draw()

    def on_theta(self,v):
        self.theta=float(v); self.draw()

    def on_phi(self,v):
        self.phi=float(v); self.draw()

    def toggle(self,event):
        self.running = not self.running
        self.play_button.label.set_text('Pause' if self.running else 'Start')
        self.fig.canvas.draw_idle()

    def toggle_auto_bloch(self,label):
        self.auto_bloch = not self.auto_bloch
        self.draw()

    def reset(self,event):
        self.running=False; self.play_button.label.set_text('Start')
        self.direction=np.array([1.,-1.,1.,-1.,1.,-1.])
        self.elapsed=0
        for i,v in enumerate(START): self.sliders[i].set_val(float(v))
        self.theta_slider.set_val(75); self.phi_slider.set_val(45)
        self.draw()

    def tick(self):
        if not self.running: return
        dt = .05
        self.elapsed += dt
        for i in range(6):
            a = self.angles[i] + self.direction[i]*self.speed*dt
            if a > 180: a = 360-a; self.direction[i]=-1
            if a < 0: a = -a; self.direction[i]=1
            self.sliders[i].set_val(float(np.clip(a,0,180)))
        if self.auto_bloch:
            self.theta_slider.set_val(90+65*np.sin(self.elapsed*.6))
            self.phi_slider.set_val((45+self.elapsed*28)%360)
        self.draw()

    def draw(self):
        # Preserve the user's interactive camera orientation.
        elev, azim = getattr(self.ax,'elev',25), getattr(self.ax,'azim',-55)
        self.ax.cla(); self.ax.set_facecolor('#111827')
        self.ax.set_xlim(-1.6,1.6);self.ax.set_ylim(-1.6,1.6);self.ax.set_zlim(-1.6,1.6)
        self.ax.set_box_aspect((1,1,1)); self.ax.view_init(elev=elev,azim=azim)
        self.ax.set_axis_off()
        verts = np.array([[x,y,z] for x in [-1,1] for y in [-1,1] for z in [-1,1]],float)
        for i,p in enumerate(verts):
            for q in verts[i+1:]:
                if np.count_nonzero(p!=q)==1:
                    self.ax.plot(*zip(p,q),color='#91a4ba',alpha=.50,lw=1.1)
        polygons=[face_vertices(i,a) for i,a in enumerate(self.angles)]
        collisions=face_collision_flags(polygons)
        for i,p in enumerate(polygons):
            col = '#ff4141' if i in collisions else COLORS[i]
            patch=Poly3DCollection([p],facecolors=col,edgecolors=col,
                                   linewidths=1.7,alpha=.38)
            self.ax.add_collection3d(patch)
            c=np.mean(p,axis=0)
            self.ax.text(*c,str(i+1),color='white',fontsize=9)
        self.ax.set_title('Sechs vollstaendige, nach innen klappende Flaechen',color='white',fontsize=9)
        self.bax.cla(); self.bax.set_facecolor('#111827')
        t=np.linspace(0,2*np.pi,24); u=np.linspace(0,np.pi,13)
        x=np.outer(np.cos(t),np.sin(u)); y=np.outer(np.sin(t),np.sin(u)); z=np.outer(np.ones_like(t),np.cos(u))
        self.bax.plot_wireframe(x,y,z,color='#7a8da6',alpha=.22,linewidth=.4)
        b=bloch_vector(self.theta,self.phi)
        self.bax.plot([0,b[0]],[0,b[1]],[0,b[2]],color='#fcd34d',lw=3)
        self.bax.scatter(*b,color='#fcd34d',s=35)
        self.bax.set(xlim=(-1,1),ylim=(-1,1),zlim=(-1,1))
        self.bax.set_box_aspect((1,1,1)); self.bax.set_axis_off()
        self.bax.set_title('Bloch-Vektor',color='white',fontsize=10)
        self.status.set_text('Kollision (Naeherung): '+(', '.join(NAMES[i] for i in sorted(collisions)) if collisions else 'keine erkannt'))
        self.status.set_color('#ff8b8b' if collisions else '#a7f3d0')
        self.readout.set_text(f'θ={self.theta:.0f}°  φ={self.phi:.0f}°\n'
                              f'x={b[0]:+.3f}  y={b[1]:+.3f}  z={b[2]:+.3f}')
        self.fig.canvas.draw_idle()

if __name__ == '__main__':
    App()
    plt.show()
