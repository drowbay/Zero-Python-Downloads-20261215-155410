#!/usr/bin/env python3
"""CubeSix / FOAM v0.3.3 — sechs unabhängig schwenkbare Flächen.

Geometrische Visualisierung, KEINE Blochsphäre / kein Qubit-Modell.
Benötigt: numpy, matplotlib. Python 3.9+.
"""
import argparse
import csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, Button
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

NAMES = ('Oben', 'Unten', 'Links', 'Rechts', 'Vorne', 'Hinten')
COLORS = ('#34bfff', '#f5bb42', '#42d99a', '#ef76ac', '#a58aff', '#ff9056')
START = np.array([75., 30., 45., 120., 90., 180.])
# Linke Fläche: volle 360°; übrige Flächen bleiben bei 0–180°.
ANGLE_MAX = (180, 180, 360, 180, 180, 180)
# Mittelpunkt, äußere Normale, lokale u-Richtung
FACES = (
    ((0, 0, 1), (0, 0, 1), (1, 0, 0)),
    ((0, 0,-1), (0, 0,-1), (1, 0, 0)),
    ((-1,0, 0), (-1,0, 0), (0, 1, 0)),
    (( 1,0, 0), ( 1,0, 0), (0, 1, 0)),
    ((0,-1, 0), (0,-1, 0), (1, 0, 0)),
    ((0, 1, 0), (0, 1, 0), (1, 0, 0)),
)

def unit(x):
    a = np.asarray(x, dtype=float)
    return a / np.linalg.norm(a)

def rotate(points, origin, axis, degrees):
    axis = unit(axis)
    p = np.asarray(points, dtype=float) - origin
    t = np.deg2rad(degrees)
    return origin + p * np.cos(t) + np.cross(axis, p) * np.sin(t) + np.outer(p @ axis, axis) * (1 - np.cos(t))

def geometry(index, degrees):
    center, normal, u = (np.array(x, dtype=float) for x in FACES[index])
    v = unit(np.cross(normal, u))
    hinge = center - u
    corners = np.array([center-u-v, center+u-v, center+u+v, center-u+v])
    test = rotate(center[None, :], hinge, v, 90)[0]
    sign = 1 if np.dot(test-center, normal) < 0 else -1
    corners = rotate(corners, hinge, v, sign * degrees)
    new_center = corners.mean(axis=0)
    new_normal = unit(np.cross(corners[1]-corners[0], corners[3]-corners[0]))
    if np.dot(new_normal, normal) < 0 and degrees == 0:
        new_normal = -new_normal
    return corners, new_center, new_normal

def measure(angles):
    polygons, centers, normals = [], [], []
    for i, angle in enumerate(angles):
        p, c, n = geometry(i, angle)
        polygons.append(p)
        centers.append(c)
        normals.append(n)
    centers = np.array(centers)
    normals = np.array(normals)
    distances = np.linalg.norm(centers[:, None, :] - centers[None, :, :], axis=2)
    return polygons, centers, normals, distances

def export_csv(angles, destination):
    _, centers, normals, distances = measure(angles)
    with open(destination, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['flaeche','winkel_grad','x','y','z','normal_x','normal_y','normal_z', *('abstand_'+n for n in NAMES)])
        for i, name in enumerate(NAMES):
            writer.writerow([name, float(angles[i]), *centers[i], *normals[i], *distances[i]])

class CubeSix:
    def __init__(self):
        self.angles = START.copy()
        self.fig = plt.figure(figsize=(12, 8), facecolor='#0e1726')
        self.ax = self.fig.add_axes([.04, .23, .62, .68], projection='3d', facecolor='#0e1726')
        self.fig.text(.045, .95, 'CUBESIX  |  FOAM-GEOMETRIE  v0.3.3', color='#d7fff1', fontsize=15, weight='bold')
        self.fig.text(.045, .915, 'Links: 360° (auch nach innen) · alle Flächen unabhängig · kein Qubit', color='#9fb5bd', fontsize=9)
        self.info = self.fig.text(.69, .86, '', color='#d7fff1', fontsize=9, family='monospace', va='top')
        self.sliders = []
        for i, name in enumerate(NAMES):
            sax = self.fig.add_axes([.10, .175 - i*.026, .46, .018], facecolor='#223246')
            slider = Slider(sax, name, 0, ANGLE_MAX[i], valinit=float(self.angles[i]), valstep=1, color=COLORS[i])
            slider.label.set_color('white')
            slider.valtext.set_color('white')
            slider.on_changed(self.changed)
            self.sliders.append(slider)
        reset_ax = self.fig.add_axes([.69, .18, .13, .045])
        export_ax = self.fig.add_axes([.84, .18, .13, .045])
        self.reset_btn = Button(reset_ax, 'Reset')
        self.export_btn = Button(export_ax, 'CSV speichern')
        self.reset_btn.on_clicked(self.reset)
        self.export_btn.on_clicked(self.export)
        self.message = self.fig.text(.69, .12, '', color='#43efaa', fontsize=9)
        self.draw()

    def changed(self, _):
        self.angles = np.array([s.val for s in self.sliders])
        self.draw()

    def reset(self, _):
        for s, val in zip(self.sliders, START):
            s.set_val(float(val))
        self.message.set_text('Startwinkel wiederhergestellt')
        self.fig.canvas.draw_idle()

    def export(self, _):
        path = Path.cwd() / 'CubeSix_Messung.csv'
        try:
            export_csv(self.angles, path)
            self.message.set_text('Gespeichert: ' + str(path))
        except OSError as exc:
            self.message.set_text('Speicherfehler: ' + str(exc))
        self.fig.canvas.draw_idle()

    def draw(self):
        elev, azim = self.ax.elev, self.ax.azim
        self.ax.clear()
        polys, centers, normals, distances = measure(self.angles)
        for i, (poly, center, normal) in enumerate(zip(polys, centers, normals)):
            self.ax.add_collection3d(Poly3DCollection([poly], facecolor=COLORS[i], alpha=.54, edgecolor='white', linewidth=.9))
            self.ax.scatter(*center, color=COLORS[i], s=34)
            self.ax.quiver(*center, *(normal*.36), color=COLORS[i], linewidth=1.6)
            self.ax.text(*(center + normal*.48), NAMES[i][0], color='white', fontsize=9)
        self.ax.set(xlim=(-2.2,2.2), ylim=(-2.2,2.2), zlim=(-2.2,2.2), xlabel='X', ylabel='Y', zlabel='Z')
        self.ax.set_box_aspect((1,1,1))
        self.ax.view_init(elev=elev, azim=azim)
        self.ax.tick_params(colors='#c0d0da', labelsize=7)
        for axis in (self.ax.xaxis, self.ax.yaxis, self.ax.zaxis):
            axis.label.set_color('white')
        lines = ['FLÄCHENMITTELPUNKTE', 'X / Y / Z (Modell-Einheiten)', '']
        for name, angle, c in zip(NAMES, self.angles, centers):
            lines.append(f'{name[:6]:6s} {angle:3.0f}°')
            lines.append(f'  {c[0]:+.2f} {c[1]:+.2f} {c[2]:+.2f}')
        upper = distances[np.triu_indices(6, 1)]
        lines += ['', f'Min. Abstand: {upper.min():.3f}', f'Max. Abstand: {upper.max():.3f}', '', 'Alle Winkel unabhängig.', 'Abstände sind euklidisch.', 'Keine Gravitation simuliert.']
        self.info.set_text('\n'.join(lines))
        self.fig.canvas.draw_idle()

    def run(self):
        plt.show()

def self_test():
    a = np.zeros(6)
    _, centers0, _, d0 = measure(a)
    assert np.allclose(np.diag(d0), 0)
    assert np.allclose(d0, d0.T)
    a[0] = 30
    _, centers1, _, _ = measure(a)
    assert not np.allclose(centers0[0], centers1[0])
    assert np.allclose(centers0[1:], centers1[1:]), 'Unabhängigkeit verletzt'
    # Linke Fläche kann in beide Schwenkrichtungen und einmal vollständig rotieren.
    a = np.zeros(6)
    a[2] = 90
    _, inward_centers, _, _ = measure(a)
    assert inward_centers[2][0] > -1.0, 'Linke Fläche kippt bei 90° nicht nach innen'
    a[2] = 270
    _, outward_centers, _, _ = measure(a)
    assert outward_centers[2][0] < -1.0, 'Linke Fläche erreicht Gegenseite der Drehung nicht'
    a[2] = 360
    _, full_centers, _, _ = measure(a)
    assert np.allclose(full_centers, centers0, atol=1e-10), '360° muss Ausgangsgeometrie ergeben'
    assert all(ANGLE_MAX[i] == 180 for i in (0,1,3,4,5))
    print('OK: 8 Geometrie-/Unabhängigkeits-/360°-Tests bestanden')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--csv', metavar='DATEI', help='Startgeometrie als CSV exportieren, ohne GUI')
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.csv:
        export_csv(START, args.csv)
        print('CSV gespeichert:', args.csv)
    else:
        CubeSix().run()
