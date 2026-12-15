#!/usr/bin/env python3
"""CubeSix FOAM Raumzeit v0.8.0: unabhängige Scharniere, Newton-Gravitation,
Quantenphase eines Neutrons im schwachen statischen Gravitationspotential.
Forschungsmodule: FLRW-Dunkle-Energie, FOAM-Nachbarschaft und dimensionslose
Geometrie-Diagnostik. Keine Quantengravitation, keine ART-Lösung. Python 3.9+, numpy, matplotlib.
"""
import argparse
import time
import csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, Button, CheckButtons
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

C_LIGHT = 299792458.0
G = 6.67430e-11                 # m^3 kg^-1 s^-2
HBAR = 1.054571817e-34         # J s
M_NEUTRON = 1.67492749804e-27  # kg
NAMES = ('Oben', 'Unten', 'Links', 'Rechts', 'Vorne', 'Hinten')
COLORS = ('#34bfff', '#f5bb42', '#42d99a', '#ef76ac', '#a58aff', '#ff9056')
START = np.array([75., 30., 45., 120., 90., 180.])
ANGLE_MAX = (180, 180, 360, 180, 180, 180)
FACES = (
    ((0,0,1),(0,0,1),(1,0,0)), ((0,0,-1),(0,0,-1),(1,0,0)),
    ((-1,0,0),(-1,0,0),(0,1,0)), ((1,0,0),(1,0,0),(0,1,0)),
    ((0,-1,0),(0,-1,0),(1,0,0)), ((0,1,0),(0,1,0),(1,0,0)),
)

def unit(v):
    v = np.asarray(v, dtype=float)
    norm = np.linalg.norm(v)
    if norm == 0: raise ValueError('Nullvektor')
    return v / norm

def rotate(points, origin, axis, degrees):
    axis = unit(axis)
    p = np.asarray(points, dtype=float) - origin
    t = np.deg2rad(degrees)
    return origin + p*np.cos(t) + np.cross(axis, p)*np.sin(t) + np.outer(p @ axis, axis)*(1-np.cos(t))

def geometry(index, degrees):
    center, normal, u = (np.array(x, dtype=float) for x in FACES[index])
    v = unit(np.cross(normal, u))
    hinge = center - u
    corners = np.array([center-u-v, center+u-v, center+u+v, center-u+v])
    inward = rotate(center[None,:], hinge, v, 90)[0]
    sign = 1 if np.dot(inward-center, normal) < 0 else -1
    corners = rotate(corners, hinge, v, sign*degrees)
    c = corners.mean(axis=0)
    n = unit(np.cross(corners[1]-corners[0], corners[3]-corners[0]))
    return corners, c, n

def measure(angles):
    geo = [geometry(i, a) for i,a in enumerate(angles)]
    polys = [g[0] for g in geo]
    centers = np.array([g[1] for g in geo])
    normals = np.array([g[2] for g in geo])
    distances = np.linalg.norm(centers[:,None,:]-centers[None,:,:], axis=2)
    return polys, centers, normals, distances

def gravitational_field(positions_m, masses_kg, softening_m=0.05):
    """Punktmassen-Approximation, Plummer-Softening bei nahen Zentren.
    Rückgabe: g [m/s²] und Phi [J/kg] am Ort jeder Masse,
    jeweils OHNE ihren eigenen Selbstbeitrag.
    """
    positions_m = np.asarray(positions_m, float)
    masses_kg = np.asarray(masses_kg, float)
    if positions_m.shape != (6,3) or masses_kg.shape != (6,):
        raise ValueError('6 Positionen und 6 Massen erforderlich')
    if np.any(masses_kg < 0) or softening_m <= 0:
        raise ValueError('Massen >= 0 und Softening > 0 erforderlich')
    delta = positions_m[None,:,:] - positions_m[:,None,:]  # j - i
    r2 = np.sum(delta**2, axis=2) + softening_m**2
    np.fill_diagonal(r2, np.inf)
    invr = 1 / np.sqrt(r2)
    potential = -G * np.sum(masses_kg[None,:] * invr, axis=1)
    accel = G * np.sum(delta * (masses_kg[None,:,None] * invr[:,:,None]**3), axis=1)
    return accel, potential

def quantum_phase_difference(positions_m, masses_kg, first=2, second=3,
                             duration_s=1., softening_m=0.05):
    """Delta phi = -m_n (Phi_B-Phi_A) dt / hbar (schwaches, statisches Feld).
    Orte A/B sind hypothetische Neutronen-Interferometerarme.
    Quellen A/B werden BEIDE ausgeschlossen, damit gleiche äußere Quellen gelten.
    Keine Aussage über die Quantisierung der Raumzeit.
    """
    if first == second or duration_s < 0: raise ValueError('Ungültige Vergleichsorte/Zeit')
    p = np.asarray(positions_m, float)
    m = np.asarray(masses_kg, float).copy()
    m[[first, second]] = 0.
    def potential_at(x):
        delta = p - x
        r = np.sqrt(np.sum(delta**2,axis=1) + softening_m**2)
        return -G * np.sum(m / r)
    pa, pb = potential_at(p[first]), potential_at(p[second])
    phase = -M_NEUTRON * (pb-pa) * duration_s / HBAR
    return phase, pa, pb

def compute(angles, mass_kg, meters_per_unit=1., softening_m=0.05, duration_s=1.):
    if meters_per_unit <= 0 or mass_kg < 0: raise ValueError('Skala >0, Masse >=0')
    polys, centers, normals, distances = measure(angles)
    pos_m = centers * meters_per_unit
    masses = np.full(6, mass_kg)
    accel, potential = gravitational_field(pos_m, masses, softening_m)
    phase, pa, pb = quantum_phase_difference(pos_m, masses, duration_s=duration_s, softening_m=softening_m)
    return polys, centers, normals, distances, accel, potential, phase, pa, pb

# Forschungsmodul 1: Homogene FLRW-Expansion (unabhängig von CubeSix-Flächen).
# CPL-Parametrisierung: w(a) = w0 + wa*(1-a). Die Parameter sind frei wählbar,
# KEINE aus einem Paper bestätigten Messwerte.
H0_KM_S_MPC = 70.0
MPC_M = 3.085677581491367e22

def flrw_background(a, w0=-1.0, wa=0.0, omega_m=0.3, omega_de=0.7):
    """H(a) [s^-1], w(a), E(a)^2 für flaches Materie+DE-Modell.
    Strahlung wird hier vernachlässigt; a=1 heute. Keine Kopplung an CubeSix.
    """
    if not (np.isfinite(a) and a > 0 and np.isfinite(w0) and np.isfinite(wa)):
        raise ValueError('a>0 und endliche Parameter erforderlich')
    if omega_m < 0 or omega_de < 0 or not np.isclose(omega_m + omega_de, 1):
        raise ValueError('Omega_m + Omega_de muss 1 ergeben')
    w = w0 + wa*(1-a)
    de_factor = a**(-3*(1+w0+wa)) * np.exp(3*wa*(a-1))
    e2 = omega_m*a**(-3) + omega_de*de_factor
    return (H0_KM_S_MPC*1000/MPC_M)*np.sqrt(e2), w, e2


def foam_diagnostics(angles, threshold=0.75):
    """Geometrischer Nachbarschaftsgraph der sechs Flächenmittelpunkte.
    Ein 'Link' bedeutet nur Mittelpunktabstand <= threshold in Modell-Einheiten.
    KEINE reale Raumzeit-Topologie, kein physikalischer Horizont.
    """
    if threshold <= 0 or not np.isfinite(threshold):
        raise ValueError('Schwelle muss positiv sein')
    _, centers, normals, distances = measure(angles)
    adjacency = (distances <= threshold) & (~np.eye(6,dtype=bool))
    edges = [(i,j,float(distances[i,j])) for i in range(6) for j in range(i+1,6) if adjacency[i,j]]
    seen=set(); groups=[]
    for i in range(6):
        if i in seen: continue
        stack=[i]; component=[];seen.add(i)
        while stack:
            node=stack.pop();component.append(node)
            for nxt in np.where(adjacency[node])[0]:
                nxt=int(nxt)
                if nxt not in seen:seen.add(nxt);stack.append(nxt)
        groups.append(sorted(component))
    # Orientierung: Winkel der Flächennormalen zueinander, nicht Quantenphase.
    orientation=np.rad2deg(np.arccos(np.clip(normals@normals.T,-1,1)))
    return {'edges':edges,'groups':groups,'distances':distances,
            'normal_angles_deg':orientation,'centers':centers}


def research_snapshot(angles, a=1.0, w0=-1.0, wa=0.0, threshold=0.75):
    foam=foam_diagnostics(angles,threshold)
    H,w,e2=flrw_background(a,w0,wa)
    return {'foam':foam,'H_s_inv':H,'w':w,'E2':e2,'a':a,'w0':w0,'wa':wa}

def export_csv(angles, mass_kg, meters_per_unit, softening_m, duration_s, path):
    _, centers, normals, distances, accel, pot, phase, pa, pb = compute(
        angles, mass_kg, meters_per_unit, softening_m, duration_s)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Flaeche','Winkel_grad','x_modell','y_modell','z_modell',
                    'nx','ny','nz','gx_m_s2','gy_m_s2','gz_m_s2','Phi_J_kg',
                    'Masse_kg','Meter_pro_Einheit','Softening_m','Delta_phi_neutron_rad',
                    *('Abstand_m_'+n for n in NAMES)])
        for i in range(6):
            w.writerow([NAMES[i], angles[i], *centers[i], *normals[i], *accel[i], pot[i],
                        mass_kg, meters_per_unit, softening_m, phase,
                        *(distances[i] * meters_per_unit)])


def weak_field_trajectory(sources_m, masses_kg, start_m, velocity_m_s,
                          dt_s=0.25, steps=100, softening_m=0.05):
    """Newtonsche Testteilchenbahn als schwaches-Feld-Limes von Geodaeten.
    Quellen bleiben waehrend dieser Bahn statisch; kein ART-Metriktensor.
    Velocity-Verlet, SI-Einheiten, Testteilchen ohne Rueckwirkung.
    """
    sources = np.asarray(sources_m, dtype=float)
    masses = np.asarray(masses_kg, dtype=float)
    x = np.asarray(start_m, dtype=float).copy()
    v = np.asarray(velocity_m_s, dtype=float).copy()
    if sources.shape != (6,3) or masses.shape != (6,) or x.shape != (3,) or v.shape != (3,):
        raise ValueError('Formen ungueltig')
    if np.any(masses < 0) or dt_s <= 0 or steps < 1 or steps > 10000 or softening_m <= 0:
        raise ValueError('Ungueltige Simulationsparameter')
    def acceleration(point):
        d = sources - point
        r2 = np.sum(d*d, axis=1) + softening_m**2
        return G * np.sum(masses[:,None] * d / (r2[:,None]**1.5), axis=0)
    path = [x.copy()]
    a = acceleration(x)
    for _ in range(steps):
        xn = x + v*dt_s + 0.5*a*dt_s**2
        an = acceleration(xn)
        v = v + 0.5*(a+an)*dt_s
        x,a = xn,an
        path.append(x.copy())
    return np.array(path)


def dashed_outer_cube(ax, radius=2.6):
    """Zweiter, nach aussen abstehender Referenz-Cube, rein geometrisch."""
    from itertools import product
    for axis in range(3):
        others = [j for j in range(3) if j != axis]
        for a,b in product((-radius,radius), repeat=2):
            p = np.zeros(3); q = np.zeros(3)
            p[axis] = -radius; q[axis] = radius
            p[others] = (a,b); q[others] = (a,b)
            ax.plot(*np.stack([p,q]).T, color='#7cf4d7', linestyle='--',
                    linewidth=1.1, alpha=.72)
    # Die sechs nach aussen gerichteten Verbindungslinien zum Aussen-Cube.
    for i, face in enumerate(FACES):
        normal = np.asarray(face[1],float)
        start = normal.copy()
        end = normal*radius
        ax.plot(*np.stack([start,end]).T, color=COLORS[i], linestyle=':',
                linewidth=1.1, alpha=.85)

# MANU MOSAIK Pi: inspiriert durch die hochgeladene Originaldatei.
# Die Mosaikpolygone sind Unterteilungen der beweglichen CubeSix-Flächen,
# KEINE eigenständigen Quellen, keine zusätzlichen Massen.
MOSAIC_PALETTE = ('#34bfff','#f5bb42','#42d99a','#ef76ac','#a58aff',
                  '#ff9056','#74d4ff','#d8f36a','#ff78c8','#b8a1ff')
MOSAIC_MASS_PARAMETER = .22  # nur dimensionslose Schwarzschild-Illustration
MOSAIC_RS = 2 * MOSAIC_MASS_PARAMETER

def mosaic_tiles(polygons, count=48):
    """Deterministische, planare Mosaikfelder innerhalb der 6 Scharnierflächen.

    Jede Fläche wird in 4x4 Zellen unterteilt; eine Zelle wird in zwei
    Dreiecke zerlegt. Es entstehen maximal 192 Mosaik-Dreiecke.
    """
    count = int(count)
    if not 6 <= count <= 99:
        raise ValueError('Mosaikanzahl muss zwischen 6 und 99 liegen')
    per_face = [count // 6 + (i < count % 6) for i in range(6)]
    result=[]
    for i, (poly, n) in enumerate(zip(polygons, per_face)):
        # Bilineare Koordinaten: liegen in der Ebene des gedrehten Vierecks.
        def point(u,v):
            return ((1-u)*(1-v)*poly[0] + u*(1-v)*poly[1] +
                    u*v*poly[2] + (1-u)*v*poly[3])
        for k in range(n):
            col, row = k % 4, k // 4
            u0,u1=col/4,(col+1)/4
            v0,v1=row/4,(row+1)/4
            a,b,c,d=point(u0,v0),point(u1,v0),point(u1,v1),point(u0,v1)
            result.append((i, np.array([a,b,c]) if (k%2==0) else np.array([a,c,d])))
    return result

def mosaic_schwarzschild(points):
    """Schwarzschild-Zeitfaktor statischer Beobachter in G=c=1.
    Gilt nur außerhalb r_s; dies ist eine SEPARATE Illustration eines
    zentralen Schwarzschild-Felds, nicht das Feld der 6 CubeSix-Massen.
    """
    r=np.linalg.norm(np.asarray(points,float),axis=-1)
    return np.sqrt(np.maximum(0.,1.-MOSAIC_RS/np.maximum(r,MOSAIC_RS*1.001)))


# Originale kugelfoermige MANU-MOSAIK-Geometrie (Originalalgorithmus).
# Nur fuer die Darstellung mit Faktor 1.85 skaliert, damit CubeSix innen sichtbar bleibt.
def make_faces(count: int = 99, seed: int = 314159):
    """Create irregular convex-ish polygon patches on nested spherical shells."""
    rng = np.random.default_rng(seed)
    faces = []
    centers = []
    for i in range(count):
        y = 1.0 - 2.0 * (i + 0.5) / count
        angle = i * np.pi * (3.0 - np.sqrt(5.0)) + rng.normal(0, 0.07)
        radial = np.sqrt(max(0.0, 1.0 - y * y))
        normal = unit(np.array([radial * np.cos(angle), y,
                                radial * np.sin(angle)]))
        tangent = unit(np.cross(normal, np.array([0.0, 1.0, 0.0])))
        if np.linalg.norm(tangent) < 1e-6:
            tangent = unit(np.cross(normal, np.array([1.0, 0.0, 0.0])))
        bitangent = unit(np.cross(normal, tangent))

        radius = 1.10 + 0.28 * rng.random()
        sides = int(rng.integers(3, 8))
        base = rng.uniform(0.055, 0.145)
        phase = rng.uniform(0, 2 * np.pi)
        points = []
        for k in range(sides):
            a = phase + 2 * np.pi * k / sides
            local_r = base * rng.uniform(0.65, 1.35)
            depth = rng.normal(0, 0.025)
            p = (normal * (radius + depth) +
                 tangent * (local_r * np.cos(a)) +
                 bitangent * (local_r * np.sin(a)))
            points.append(p)
        poly = np.asarray(points)
        faces.append(poly)
        centers.append(np.mean(poly, axis=0))
    return faces, np.asarray(centers)



def spherical_mosaic(count=99, seed=314159, shell_scale=1.85):
    faces, centers = make_faces(count, seed)
    return [p * shell_scale for p in faces], centers * shell_scale

class App:
    def __init__(self):
        self.angles = START.copy()
        self.mass = 100.
        self.scale = 1.
        self.softening = .05
        self.duration = 1.
        self.a_cosmo = 1.0
        self.w0 = -1.0
        self.wa = 0.0
        self.foam_threshold = .75
        self.mosaic_count = 99
        self.show_mosaic = True
        self.show_radials = True
        self.show_cube_wire = True
        self.mosaic_seed = 314159
        self.running = False
        self.last_tick = None
        self.motion_angles = self.angles.copy()
        self.velocities = np.array([21., -17., 28., 13., -23., 19.]) # Grad/s, unabhängig
        self.updating = False
        self.fig = plt.figure(figsize=(12,9), facecolor='#0e1726')
        self.ax = self.fig.add_axes([.035,.29,.62,.62],projection='3d',facecolor='#0e1726')
        self.fig.text(.045,.965,'CUBESIX FOAM  |  GEOMETRIE + GEODAETEN + GRAVITATION v0.8.0',
                      color='#d7fff1', fontsize=12,weight='bold')
        self.fig.text(.045,.937,'CubeSix innen | Original-MANU-MOSAIK kugelfoermig aussen',
                      color='#a9bdc6',fontsize=9)
        self.info = self.fig.text(.685,.88,'',color='#d7fff1',fontsize=9,
                                  family='monospace',va='top')
        self.sliders=[]
        for i,name in enumerate(NAMES):
            sax=self.fig.add_axes([.105,.255-i*.030,.46,.017],facecolor='#223246')
            s=Slider(sax,name,0,ANGLE_MAX[i],valinit=float(self.angles[i]),valstep=1,color=COLORS[i])
            s.label.set_color('white');s.valtext.set_color('white')
            self.sliders.append(s)
        mass_ax=self.fig.add_axes([.105,.043,.46,.018],facecolor='#223246')
        self.mass_slider=Slider(mass_ax,'Masse je Fläche (kg)',0,1000,valinit=self.mass,
                                valstep=10,color='#a3d8b8')
        self.mass_slider.label.set_color('white');self.mass_slider.valtext.set_color('white')
        for s in self.sliders+[self.mass_slider]: s.on_changed(self.changed)
        reset_ax=self.fig.add_axes([.68,.22,.13,.048]); save_ax=self.fig.add_axes([.83,.22,.14,.048])
        self.reset_btn=Button(reset_ax,'Reset');self.save_btn=Button(save_ax,'CSV speichern')
        self.reset_btn.on_clicked(self.reset);self.save_btn.on_clicked(self.save)
        start_ax=self.fig.add_axes([.68,.275,.13,.048]);stop_ax=self.fig.add_axes([.83,.275,.14,.048])
        self.start_btn=Button(start_ax,'START',color='#b4f4ce',hovercolor='#80e5ad')
        self.stop_btn=Button(stop_ax,'STOP',color='#ffb7b7',hovercolor='#ff9191')
        self.start_btn.on_clicked(self.start);self.stop_btn.on_clicked(self.stop)
        mosaic_ax=self.fig.add_axes([.70,.115,.25,.018],facecolor='#223246')
        self.mosaic_slider=Slider(mosaic_ax,'Mosaik',6,99,valinit=self.mosaic_count,
                                  valstep=1,color='#7cf4d7')
        self.mosaic_slider.label.set_color('white')
        self.mosaic_slider.valtext.set_color('white')
        self.mosaic_slider.on_changed(self.mosaic_changed)
        checks_ax=self.fig.add_axes([.70,.012,.27,.115],facecolor='#0e1726')
        self.checks=CheckButtons(checks_ax,['Mosaikfelder','Radiallinien','Cube-Rahmen'],[True,True,True])
        for label in self.checks.labels: label.set_color('white')
        self.checks.on_clicked(self.mosaic_toggle)
        self.timer=self.fig.canvas.new_timer(interval=70)
        self.timer.add_callback(self.tick)
        self.message=self.fig.text(.68,.16,'',color='#43efaa',fontsize=8)
        self.draw()

    def mosaic_changed(self, value):
        self.mosaic_count=int(value)
        self.draw()

    def mosaic_toggle(self, label):
        if label == 'Mosaikfelder': self.show_mosaic=not self.show_mosaic
        elif label == 'Radiallinien': self.show_radials=not self.show_radials
        elif label == 'Cube-Rahmen': self.show_cube_wire=not self.show_cube_wire
        self.draw()

    def changed(self,_):
        if self.updating:
            return
        self.angles=np.array([s.val for s in self.sliders]);self.mass=self.mass_slider.val
        self.motion_angles=self.angles.copy()
        self.draw()

    def start(self,_):
        if self.running:
            return
        self.running=True
        self.motion_angles=self.angles.copy()
        self.last_tick=time.monotonic()
        self.message.set_text('Animation läuft – STOP zum Anhalten')
        self.timer.start()
        self.fig.canvas.draw_idle()

    def stop(self,_):
        self.running=False
        self.timer.stop()
        self.last_tick=None
        self.message.set_text('Animation angehalten')
        self.fig.canvas.draw_idle()

    def tick(self):
        if not self.running:
            return
        now=time.monotonic()
        dt=min(max(now-self.last_tick,0.),0.2) if self.last_tick is not None else 0.
        self.last_tick=now
        self.motion_angles,self.velocities=advance_angles(self.motion_angles,self.velocities,dt)
        self.updating=True
        try:
            for slider,value in zip(self.sliders,self.motion_angles):
                slider.set_val(float(value))
        finally:
            self.updating=False
        self.angles=self.motion_angles.copy()
        self.draw()

    def reset(self,_):
        self.stop(None)
        self.updating=True
        try:
            for s,val in zip(self.sliders,START):s.set_val(float(val))
            self.mass_slider.set_val(100.)
        finally:
            self.updating=False
        self.angles=START.copy()
        self.motion_angles=START.copy()
        self.velocities=np.array([21., -17., 28., 13., -23., 19.])
        self.mass=100.
        self.message.set_text('Zurückgesetzt');self.draw()

    def save(self,_):
        path=Path.cwd()/'CubeSix_Physik_Messung.csv'
        try:
            export_csv(self.angles,self.mass,self.scale,self.softening,self.duration,path)
            self.message.set_text('CSV: '+str(path))
        except OSError as exc:self.message.set_text('Fehler: '+str(exc))
        self.fig.canvas.draw_idle()

    def draw(self):
        elev,azim=self.ax.elev,self.ax.azim
        self.ax.clear()
        polys,centers,normals,d,acc,pot,phase,pa,pb=compute(
            self.angles,self.mass,self.scale,self.softening,self.duration)
        if self.show_cube_wire:
            dashed_outer_cube(self.ax, radius=2.8)
        # Testteilchen-Bahnen im Newtonschen schwachen-Feld-Limes.
        # Bei 100 kg sind sie praktisch gerade: keine kuenstliche Verstaerkung.
        source_positions = centers * self.scale
        masses = np.full(6,self.mass)
        for initial, vel, col in [((0.,-1.6,1.3),(.012,.025,0.),'#ffdc83'),
                                  ((-1.5,0.,-.7),(.025,.01,.004),'#e0c3ff')]:
            traj = weak_field_trajectory(source_positions,masses,initial,vel,
                                         dt_s=.5,steps=110,softening_m=self.softening)
            traj /= self.scale
            self.ax.plot(*traj.T,color=col,linestyle='-.',linewidth=1.3,alpha=.9)
        for i,(poly,c,n,g) in enumerate(zip(polys,centers,normals,acc)):
            self.ax.add_collection3d(Poly3DCollection([poly],facecolor=COLORS[i],alpha=.53,
                                                       edgecolor='white',linewidth=.8))
            self.ax.scatter(*c,color=COLORS[i],s=28)
            self.ax.quiver(*c,*(n*.3),color=COLORS[i],linewidth=1.2)
            self.ax.text(*(c+n*.43),NAMES[i][0],color='white',fontsize=8)
            # Gravitationsvektoren: auf feste Bildlänge normiert, keine maßstabsgetreue Länge.
            norm=np.linalg.norm(g)
            if norm>0:
                self.ax.quiver(*c,*(g/norm*.45),color='#f9f871',linewidth=1.5)
        # Original-MANU-MOSAIK: radial angeordnete unregelmaessige Polygone
        # auf Kugelschalen. KEINE Zerteilung der CubeSix-Paneele.
        shell, shell_centers = spherical_mosaic(self.mosaic_count, self.mosaic_seed)
        if self.show_mosaic:
            for k, tile in enumerate(shell):
                self.ax.add_collection3d(Poly3DCollection(
                    [tile], facecolor=MOSAIC_PALETTE[k % len(MOSAIC_PALETTE)],
                    edgecolor=MOSAIC_PALETTE[k % len(MOSAIC_PALETTE)],
                    linewidth=.8, alpha=.34))
        if self.show_radials:
            # Original MANU: jede Polygonecke radial zum Ursprung,
            # Transparenz/Breite aus separatem Schwarzschild-Zeitfaktor.
            for tile in shell:
                for vertex in tile:
                    # Zur Originalformel auf Originalradius zurueckskalieren.
                    lapse=float(mosaic_schwarzschild(vertex / 1.85))
                    self.ax.plot([vertex[0],0],[vertex[1],0],[vertex[2],0],
                                 color='#ffbd70',linestyle=(0,(2,3)),
                                 linewidth=.40+.55*(1-lapse),alpha=.20+.38*(1-lapse))
        # Drahtgitterkugel wie in MANU MOSAIK, ebenfalls nach aussen skaliert.
        u=np.linspace(0,2*np.pi,30);v=np.linspace(0,np.pi,15)
        r=1.02*1.85
        self.ax.plot_wireframe(r*np.outer(np.cos(u),np.sin(v)),
                               r*np.outer(np.sin(u),np.sin(v)),
                               r*np.outer(np.ones_like(u),np.cos(v)),
                               color='#566984',alpha=.10,linewidth=.35)
        self.ax.set(xlim=(-3.2,3.2),ylim=(-3.2,3.2),zlim=(-3.2,3.2),
                    xlabel='X',ylabel='Y',zlabel='Z')
        self.ax.set_box_aspect((1,1,1));self.ax.view_init(elev=elev,azim=azim)
        self.ax.tick_params(colors='#c0d0da',labelsize=7)
        for axis in (self.ax.xaxis,self.ax.yaxis,self.ax.zaxis):axis.label.set_color('white')
        upper=d[np.triu_indices(6,1)]*self.scale
        lines=['NEWTON-GRAVITATION','Punktmassen an Zentren','',f'Masse je: {self.mass:.0f} kg',
               f'Skala: {self.scale:g} m/Einheit',f'Softening: {self.softening:g} m',
               '',f'Min. Abstand: {upper.min():.3f} m',
               f'Max. Abstand: {upper.max():.3f} m',
               f'Max |g|: {np.linalg.norm(acc,axis=1).max():.3e}',
               '         m/s²','', 'QUANTENPHASE (Neutron)',
               'Orte: Links / Rechts',f'Delta phi: {phase:+.4e} rad',
               f'Zeit: {self.duration:g} s','',
               'Gelbe Pfeile: Richtung g','(Laenge normiert)',
               'Keine Quantengravitation','Animation: vorgegebene Winkel', 'Keine Bahnsimulation']
        research=research_snapshot(self.angles,self.a_cosmo,self.w0,self.wa,self.foam_threshold)
        foam=research['foam']
        groups=['/'.join(NAMES[i] for i in g) for g in foam['groups']]
        lines += ['', 'FOAM (rein geometrisch)',
                  f'Links (<= {self.foam_threshold:g}): {len(foam["edges"])}',
                  f'Cluster: {len(groups)}',
                  ' | '.join(groups)[:37], '',
                  'FLRW (separates Kosmomodell)',
                  f'a={research["a"]:.2f}  w={research["w"]:.2f}',
                  f'H={research["H_s_inv"]:.3e} s^-1',
                  'Keine Kopplung an CubeSix', '', 'E = m c² (Ruheenergie)', f'Je Flaeche: {self.mass*C_LIGHT**2:.3e} J', f'6 Flaechen: {6*self.mass*C_LIGHT**2:.3e} J', '', 'Geodaeten: Newton-Limes', 'Testbahnen strichpunktiert', 'Quellen je Frame statisch', 'Keine ART-Raumzeitloesung', 'Cube-Rahmen gestrichelt', 'nur Referenzgeometrie', '', 'MANU MOSAIK Pi', f'{self.mosaic_count} Kugel-Polygone', 'Original MANU-Geometrie x1.85', 'Schwarzschild G=c=1, M=.22', 'separate radiale Illustration', 'keine ART-Kopplung an CubeSix']
        self.info.set_text('\n'.join(lines));self.fig.canvas.draw_idle()

    def run(self):plt.show()

def advance_angles(angles, velocities, dt):
    """Unabhängige kinematische Bewegung; keine simulierten Drehmomente.
    Links dreht kontinuierlich 0..360, andere reflektieren bei 0/180 Grad.
    """
    if not np.isfinite(dt) or dt < 0:
        raise ValueError('dt muss endlich und >= 0 sein')
    a=np.asarray(angles,dtype=float).copy()
    v=np.asarray(velocities,dtype=float).copy()
    if a.shape!=(6,) or v.shape!=(6,):
        raise ValueError('6 Winkel und 6 Geschwindigkeiten erforderlich')
    for i in range(6):
        raw=a[i]+v[i]*dt
        if i==2:
            a[i]=raw%360.
        else:
            folded=raw%360.
            a[i]=folded if folded<=180. else 360.-folded
            speed=abs(v[i])
            if speed:
                # Vorzeichen nach Reflexion an den Endpunkten.
                v[i]=speed if ((v[i]>0) == (folded<180.)) else -speed
    return a,v

def mosaic_self_test():
    poly0,_,_,_=measure(START)
    tiles=mosaic_tiles(poly0,48)
    assert len(tiles)==48
    assert set(owner for owner,_ in tiles)==set(range(6))
    assert all(t.shape==(3,3) and np.isfinite(t).all() for _,t in tiles)
    # Mosaik folgt der Bewegung einer einzelnen Fläche.
    changed=START.copy();changed[3]+=20
    poly1,_,_,_=measure(changed)
    tiles1=mosaic_tiles(poly1,48)
    for (owner,a),(_,b) in zip(tiles,tiles1):
        assert (not np.allclose(a,b)) if owner==3 else np.allclose(a,b)
    assert np.isclose(mosaic_schwarzschild([1.,0,0]),np.sqrt(.56))
    return True

def self_test():
    mosaic_self_test()
    sf,sc=spherical_mosaic(99)
    assert len(sf)==99 and sc.shape==(99,3)
    assert all(3<=len(f)<=7 for f in sf)
    zero=np.zeros(6)
    _, c0,_,d0=measure(zero)
    assert np.allclose(d0,d0.T) and np.allclose(np.diag(d0),0)
    angles=zero.copy();angles[3]=37
    _,c1,_,_=measure(angles)
    assert not np.allclose(c0[3],c1[3]) and np.allclose(np.delete(c0,3,axis=0),np.delete(c1,3,axis=0))
    angles=zero.copy();angles[2]=360
    assert np.allclose(measure(angles)[1],c0)
    angles[2]=90
    assert measure(angles)[1][2,0]>-1
    g,phi=gravitational_field(c0,np.zeros(6))
    assert np.allclose(g,0) and np.allclose(phi,0)
    # Newtons Paarwechselwirkung: zwei Punktmassen, F=G*m1*m2/r²
    positions=np.array([[0.,0.,0.],[2.,0.,0.],[0.,20.,0.],[0.,-20.,0.],[0.,0.,20.],[0.,0.,-20.]])
    masses=np.array([1.,2.,0.,0.,0.,0.])
    a,p=gravitational_field(positions,masses,softening_m=1e-6)
    assert np.isclose(a[0,0],G*2/4,rtol=1e-10)
    assert np.isclose(a[1,0],-G/4,rtol=1e-10)
    assert np.isclose(masses[0]*a[0,0],-masses[1]*a[1,0],rtol=1e-10)
    ph,pa,pb=quantum_phase_difference(positions,np.zeros(6))
    assert ph==0 and pa==0 and pb==0
    masses=np.array([0.,0.,0.,0.,100.,0.])
    phase,pa,pb=quantum_phase_difference(positions,masses,first=0,second=1,duration_s=2)
    assert np.isclose(phase,-M_NEUTRON*(pb-pa)*2/HBAR)
    assert np.isfinite(phase)
    moved,vel=advance_angles(np.array([90.,90.,350.,90.,90.,90.]),np.array([10.,10.,20.,10.,10.,10.]),1.)
    assert np.isclose(moved[2],10.) and np.allclose(moved[[0,1,3,4,5]],100.)
    moved,vel=advance_angles(np.array([175.,90.,350.,90.,90.,90.]),np.array([10.,10.,20.,10.,10.,10.]),1.)
    assert np.isclose(moved[0],175.) and np.isclose(vel[0],-10.)
    assert np.isclose(moved[2],10.)
    # FLRW: Lambda-CDM bei a=1 und H0; Materie dominiert bei kleinem a.
    h,w,e2=flrw_background(1.0)
    assert np.isclose(h,H0_KM_S_MPC*1000/MPC_M) and w == -1 and np.isclose(e2,1)
    assert flrw_background(.5)[0] > h
    assert np.isclose(flrw_background(.5,w0=-.8,wa=-.4)[1],-1.)
    # FOAM-Graph: symmetrische Abstände, jede Fläche gehört zu genau einem Cluster.
    f=foam_diagnostics(START)
    assert sum(map(len,f['groups']))==6
    assert sorted(i for group in f['groups'] for i in group)==list(range(6))
    assert np.allclose(f['distances'],f['distances'].T)
    assert all(i<j for i,j,_ in f['edges'])
    path=weak_field_trajectory(np.zeros((6,3)),np.zeros(6),[0,0,0],[1,0,0],dt_s=.1,steps=10)
    assert np.allclose(path[-1],[1,0,0])
    assert np.isclose(100*C_LIGHT**2, 8.987551787368176e18)
    import matplotlib
    matplotlib.use('Agg')
    fig=plt.figure();ax=fig.add_subplot(111,projection='3d')
    dashed_outer_cube(ax)
    assert len(ax.lines)==18
    plt.close(fig)
    print('OK: Physik, Geometrie, Animation, FOAM, FLRW, Testbahn, E=mc², Aussen-Cube')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--self-test',action='store_true')
    p.add_argument('--csv',metavar='PFAD',help='Startzustand als CSV ohne GUI')
    p.add_argument('--research-csv',metavar='PFAD',help='FOAM+FLRW-Diagnostik als CSV')
    args=p.parse_args()
    if args.self_test:self_test()
    elif args.research_csv:
        r=research_snapshot(START)
        with open(args.research_csv,'w',newline='',encoding='utf-8') as f:
            w=csv.writer(f);w.writerow(['Modul','Groesse','Wert','Einheit'])
            w.writerow(['FLRW','a',r['a'],'1']);w.writerow(['FLRW','w(a)',r['w'],'1'])
            w.writerow(['FLRW','H(a)',r['H_s_inv'],'s^-1'])
            w.writerow(['FOAM','Links',len(r['foam']['edges']),'Anzahl'])
            w.writerow(['FOAM','Cluster',len(r['foam']['groups']),'Anzahl'])
            for i,j,d in r['foam']['edges']:
                w.writerow(['FOAM',NAMES[i]+'-'+NAMES[j],d,'Modell-Einheiten'])
        print('Forschungs-CSV gespeichert:',args.research_csv)
    elif args.csv:
        export_csv(START,100.,1.,.05,1.,args.csv)
        print('CSV gespeichert:',args.csv)
    else:App().run()
