"""Kosmisches paradoxes Mosaik – Gravitation und Relativität

Interaktive Modellvisualisierung einer radial gegliederten Struktur.
Die farbigen Flächen sind keine exakte Lösung eines konkreten kosmologischen
Systems, sondern werden mit realen Gleichungen aus der Allgemeinen
Relativitätstheorie überlagert:

    Schwarzschild-Metrik (geometrische Einheiten G = c = 1):
    ds² = -(1 - r_s/r) dt² + dr²/(1 - r_s/r) + r² dΩ²
    r_s = 2 M
    dτ/dt = sqrt(1 - r_s/r)

Die gestrichelten Linien von den Flächenecken zum Ursprung visualisieren die
radiale Richtung des Gravitationsfeldes. Die Linienstärke und Transparenz
berücksichtigen dabei die relativistische Zeitdilatation. Das Programm ist
eine Modellvisualisierung und kein Beweis für eine konkrete Kosmologie.

Installation:
    pip install numpy matplotlib
Start:
    python manu_mosaik.py
Auf Pydroid 3: numpy und matplotlib installieren und die Datei ausführen.
"""
from __future__ import annotations

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Button, Slider, CheckButtons
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

MAX_FACES = 99
SEED = 314159
BG = "#080d18"
PALETTE = [
    "#34bfff", "#f5bb42", "#42d99a", "#ef76ac", "#a58aff",
    "#ff9056", "#74d4ff", "#d8f36a", "#ff78c8", "#b8a1ff",
]

# Geometrische Einheiten: G = c = 1. M ist hier ein dimensionsloser
# Massenparameter; der Schwarzschild-Radius lautet dann r_s = 2 M.
MASS_PARAMETER = 0.22
SCHWARZSCHILD_RADIUS = 2.0 * MASS_PARAMETER


def unit(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    return v / n if n else np.array([0.0, 0.0, 1.0])


def make_faces(count: int = MAX_FACES, seed: int = SEED):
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


def schwarzschild_factor(points: np.ndarray):
    """Return radius, dτ/dt and radial acceleration in G=c=1 units.

    For points outside r_s, dτ/dt=sqrt(1-r_s/r) is the proper-time rate of
    a stationary observer in the Schwarzschild metric. The radial Newtonian
    limit of the relativistic field is a=-M*r_vector/r³; it is included as a
    direction/strength cue, not as a full geodesic integration.
    """
    radii = np.linalg.norm(points, axis=-1)
    safe_r = np.maximum(radii, SCHWARZSCHILD_RADIUS * 1.001)
    lapse = np.sqrt(np.maximum(1.0 - SCHWARZSCHILD_RADIUS / safe_r, 0.0))
    acceleration = MASS_PARAMETER / np.maximum(safe_r ** 2, 1e-12)
    return radii, lapse, acceleration


class MosaicApp:
    def __init__(self):
        self.face_count = 99
        self.faces, self.centers = make_faces(self.face_count)
        self.show_links = True
        self.running = False
        self.speed = 0.35
        self.fig = plt.figure(figsize=(11, 8.5), facecolor=BG)
        self.ax = self.fig.add_axes([0.03, 0.16, 0.70, 0.78], projection="3d")
        self.fig.text(0.04, 0.955, "KOSMISCHES PARADOXES MOSAIK",
                      color="white", fontsize=16, weight="bold")
        self.fig.text(
            0.04, 0.925,
            "Schwarzschild-Feld · äußere Flächen · Raumzeit-Modell",
            color="#b8c7dc", fontsize=9)
        self.status = self.fig.text(0.04, 0.07, "", color="#a7f3d0", fontsize=8)

        count_ax = self.fig.add_axes([0.80, 0.77, 0.15, 0.035], facecolor="#273449")
        self.count_slider = Slider(count_ax, "Flächen", 5, MAX_FACES,
                                   valinit=MAX_FACES, valstep=1, color="#49c6e5")
        self.count_slider.label.set_color("white")
        self.count_slider.valtext.set_color("white")
        self.count_slider.on_changed(self.change_count)

        speed_ax = self.fig.add_axes([0.80, 0.68, 0.15, 0.035], facecolor="#273449")
        self.speed_slider = Slider(speed_ax, "Tempo", 0.0, 1.5,
                                   valinit=self.speed, color="#bd91ff")
        self.speed_slider.label.set_color("white")
        self.speed_slider.valtext.set_color("white")
        self.speed_slider.on_changed(lambda v: setattr(self, "speed", float(v)))

        button_ax = self.fig.add_axes([0.80, 0.55, 0.15, 0.055])
        self.play_button = Button(button_ax, "Start", color="#93e2cb")
        self.play_button.on_clicked(self.toggle)
        reset_ax = self.fig.add_axes([0.80, 0.46, 0.15, 0.055])
        self.reset_button = Button(reset_ax, "Neu erzeugen", color="#f8c7ba")
        self.reset_button.on_clicked(self.reset)

        checks_ax = self.fig.add_axes([0.79, 0.34, 0.17, 0.09], facecolor=BG)
        self.checks = CheckButtons(checks_ax, ["Gravitationslinien"], [True])
        for label in self.checks.labels:
            label.set_color("white")
        self.checks.on_clicked(lambda _: self.toggle_links())
        self.fig.text(
            0.79, 0.22,
            "G = c = 1\nM = 0,22 · rₛ = 2M\ndτ/dt = √(1 − rₛ/r)\nMaus/Finger: drehen\nScrollen: Zoom",
            color="#cbd5e1", fontsize=8)

        self.timer = self.fig.canvas.new_timer(interval=40)
        self.timer.add_callback(self.tick)
        self.timer.start()
        self.draw()

    def change_count(self, value):
        self.face_count = int(value)
        self.faces, self.centers = make_faces(self.face_count)
        self.draw()

    def toggle_links(self):
        self.show_links = not self.show_links
        self.draw()

    def toggle(self, _event):
        self.running = not self.running
        self.play_button.label.set_text("Pause" if self.running else "Start")
        self.fig.canvas.draw_idle()

    def reset(self, _event):
        self.faces, self.centers = make_faces(
            self.face_count, seed=np.random.randint(0, 10_000_000))
        self.draw()

    def tick(self):
        if not self.running:
            return
        self.ax.view_init(elev=self.ax.elev, azim=self.ax.azim + self.speed)
        self.fig.canvas.draw_idle()

    def draw(self):
        elev = getattr(self.ax, "elev", 24)
        azim = getattr(self.ax, "azim", -58)
        self.ax.cla()
        self.ax.set_facecolor(BG)
        self.ax.set_xlim(-1.7, 1.7)
        self.ax.set_ylim(-1.7, 1.7)
        self.ax.set_zlim(-1.7, 1.7)
        self.ax.set_box_aspect((1, 1, 1))
        self.ax.view_init(elev=elev, azim=azim)
        self.ax.set_axis_off()

        u = np.linspace(0, 2 * np.pi, 30)
        v = np.linspace(0, np.pi, 15)
        x = 1.02 * np.outer(np.cos(u), np.sin(v))
        y = 1.02 * np.outer(np.sin(u), np.sin(v))
        z = 1.02 * np.outer(np.ones_like(u), np.cos(v))
        self.ax.plot_wireframe(x, y, z, color="#566984", alpha=0.10, linewidth=0.35)

        all_vertices = np.concatenate(self.faces)
        radii, lapse, acceleration = schwarzschild_factor(all_vertices)
        min_lapse = float(np.min(lapse))
        max_accel = float(np.max(acceleration))

        for i, poly in enumerate(self.faces):
            color = PALETTE[i % len(PALETTE)]
            patch = Poly3DCollection([poly], facecolors=color, edgecolors=color,
                                     linewidths=0.8, alpha=0.34)
            self.ax.add_collection3d(patch)
            c = np.mean(poly, axis=0)
            self.ax.text(*c, str(i + 1), color="#e8eef8", fontsize=5, alpha=0.60)

        if self.show_links:
            # Jede Ecke zeigt radial zum Massenparameter im Ursprung. Die
            # Striche sind zugleich Raumrichtung und Gravitationsfeldrichtung.
            for vertex in all_vertices:
                r = max(float(np.linalg.norm(vertex)), SCHWARZSCHILD_RADIUS * 1.001)
                local_lapse = float(np.sqrt(max(1.0 - SCHWARZSCHILD_RADIUS / r, 0.0)))
                line_alpha = 0.20 + 0.38 * (1.0 - local_lapse)
                line_width = 0.40 + 0.55 * (1.0 - local_lapse)
                self.ax.plot(
                    [vertex[0], 0.0], [vertex[1], 0.0], [vertex[2], 0.0],
                    color="#ffbd70", alpha=line_alpha, linewidth=line_width,
                    linestyle=(0, (2, 3)))

            # Wechselwirkungen benachbarter Flächen bleiben erhalten.
            for i, c in enumerate(self.centers):
                distances = np.linalg.norm(self.centers - c, axis=1)
                neighbours = np.argsort(distances)[1:4]
                for j in neighbours:
                    if j > i:
                        p, q = self.centers[i], self.centers[j]
                        self.ax.plot([p[0], q[0]], [p[1], q[1]], [p[2], q[2]],
                                     color="#b5c8e8", alpha=0.18, linewidth=0.45)

        # Zentraler Massenparameter. Der schwarze Bereich markiert hier nur
        # den Modellursprung, nicht automatisch ein reales Schwarzes Loch.
        self.ax.scatter([0], [0], [0], color="#02040a", s=90,
                        edgecolors="#ffbd70", linewidths=0.7, depthshade=False)
        self.ax.set_title(
            "Schwarzschild-Modell – geometrische Visualisierung, nicht maßstabsgetreu",
            color="white", fontsize=10)
        self.status.set_text(
            f"{self.face_count} Flächen | rₛ = {SCHWARZSCHILD_RADIUS:.2f} | "
            f"min. dτ/dt = {min_lapse:.3f} | max. |a| = {max_accel:.3f} | "
            f"Gravitationslinien: {'an' if self.show_links else 'aus'}")
        self.fig.canvas.draw_idle()


if __name__ == "__main__":
    MosaicApp()
    plt.show()
