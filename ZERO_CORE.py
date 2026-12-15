#!/usr/bin/env python3
# ============================================================
# ZERO CORE - INTERACTIVE COSMIC ORBIT SIMULATION
# Version 1.0 PHASE 1 (interactive Pygame edition)
#
# Based on "ZERO CORE COSMIC ORIGIN v0.4 PI" (CosmicOriginCore.py):
#   - Newtonian gravitational particle-disk simulation
#   - AU, years, solar masses, G = 4*pi^2
#   - Leapfrog (kick-drift-kick) integration
#   - Reproducible initialization (seed 42), CSV export
#
# Phase 1 extensions (still strictly Newtonian, no invented physics):
#   - Interactive real-time visualization (star, particles, trails, disk glow)
#   - Configurable star mass, particle count, orbital range, duration, speed
#   - Orbit-shape factor (circular .. eccentric), softening, disk mass
#   - Optional particle self-gravity (softened N-body) and mobile star
#   - Energy + angular-momentum drift telemetry, particle telemetry
#   - Pan / zoom / follow camera, tap-to-inspect, on-screen help
#   - CSV export preserving the original output schema
#
# Runs on: Android via Pydroid 3 (touch), Windows / macOS / Linux (mouse).
# Pydroid 3: Menu -> Pip -> install "pygame" and "numpy", then Run.
# ============================================================

import os
import sys
import math
import csv
import time
import random
from dataclasses import dataclass, field, replace
from typing import Optional, List, Tuple

try:
    import numpy as np
except ImportError:
    print("ZERO CORE needs 'numpy'.")
    print("Pydroid 3: Menu -> Pip -> install 'numpy', then run again.")
    sys.exit(1)

try:
    import pygame
except ImportError:
    print("ZERO CORE needs 'pygame'.")
    print("Pydroid 3: Menu -> Pip -> install 'pygame', then run again.")
    sys.exit(1)

__version__ = "1.0.0-phase1"

# ------------------------------------------------------------
# 1. PHYSICAL CONSTANTS AND CONFIGURATION
# ------------------------------------------------------------

G = 4.0 * math.pi**2  # Gaussian grav. constant: AU^3 / (Msun * yr^2)

SPEEDS = [0.25, 0.5, 1.0, 2.0, 4.0, 8.0]
BASE_STEPS_PER_FRAME = 2
TRAIL_LEN = 72
OUTPUT_INTERVAL = 20  # same sampling idea as the original core


@dataclass
class SimConfig:
    star_mass: float = 1.0        # solar masses
    particle_count: int = 300
    inner_radius: float = 0.8     # AU
    outer_radius: float = 2.5     # AU
    duration: float = 10.0        # years
    velocity_factor: float = 1.0  # fraction of circular velocity (1 = circle)
    softening: float = 0.02       # AU, particle-particle softening
    disk_mass: float = 0.02       # solar masses (self-gravity mode)
    self_gravity: bool = False
    mobile_star: bool = False
    trails: bool = True
    disk_glow: bool = True

    def auto_dt(self) -> float:
        # Resolve the innermost orbit with >= ~125 leapfrog steps,
        # but never coarser than the original core's 0.002 yr.
        t_inner = math.sqrt(self.inner_radius**3 / max(1e-9, self.star_mass))
        return min(0.002, 0.008 * max(t_inner, 1e-6))

    def validate(self) -> List[str]:
        errs = []
        if self.star_mass <= 0:
            errs.append("Star mass must be positive.")
        if self.particle_count < 1:
            errs.append("Particle count must be at least 1.")
        if self.inner_radius <= 0 or self.outer_radius <= 0:
            errs.append("Radii must be positive.")
        if self.outer_radius < self.inner_radius * 1.05:
            errs.append("Outer radius must exceed inner radius.")
        if self.duration <= 0:
            errs.append("Duration must be positive.")
        if self.velocity_factor <= 0:
            errs.append("Orbit shape factor must be positive.")
        if self.self_gravity and self.disk_mass <= 0:
            errs.append("Disk mass must be positive.")
        return errs


# ------------------------------------------------------------
# 2. SIMULATION (vectorized Newtonian physics, numpy)
# ------------------------------------------------------------

class Simulation:
    def __init__(self, config: SimConfig, seed: Optional[int] = None):
        self.cfg = config
        self.seed = 42 if seed is None else int(seed)
        rng = random.Random(self.seed)
        n = max(1, int(config.particle_count))
        # Initialization identical in structure to CosmicOriginCore.py:
        # uniform radius in the annulus, uniform angle, circular velocity.
        r = np.array([rng.uniform(config.inner_radius, config.outer_radius) for _ in range(n)])
        th = np.array([rng.uniform(0.0, 2.0 * math.pi) for _ in range(n)])
        vc = np.sqrt(G * config.star_mass / r) * config.velocity_factor
        self.pos = np.stack([r * np.cos(th), r * np.sin(th)], axis=1)
        self.vel = np.stack([-vc * np.sin(th), vc * np.cos(th)], axis=1)
        self.mass = np.full(n, config.disk_mass / n if config.self_gravity else 0.0)
        self.star_pos = np.zeros(2)
        self.star_vel = np.zeros(2)
        self.t = 0.0
        self.steps = 0
        self.dt = config.auto_dt()
        self.complete = False
        self.error = None
        self.trails = np.zeros((n, TRAIL_LEN, 2), dtype=np.float32)
        self.trail_i = 0
        self.trail_count = 0
        self.acc, self.star_acc = self._accelerations()
        self.E0 = self.energy()[0]
        self.L0 = self.angular_momentum()
        self.hist_interval = OUTPUT_INTERVAL if n < 1000 else 100
        self.history = [(0.0, self.pos.copy(), self.vel.copy())]
        self.initial = dict(pos=self.pos.copy(), vel=self.vel.copy(),
                            star_pos=self.star_pos.copy(), star_vel=self.star_vel.copy(),
                            t=0.0, steps=0, seed=self.seed)

    # -- forces --------------------------------------------------
    def _accelerations(self):
        cfg = self.cfg
        d = self.pos - self.star_pos
        r2 = (d * d).sum(axis=1) + 1e-12
        inv_r3 = 1.0 / (r2 * np.sqrt(r2))
        acc = -(G * cfg.star_mass) * d * inv_r3[:, None]
        star_acc = np.zeros(2)
        if cfg.self_gravity:
            acc += self._pairwise_acc()
            # Star feels the disk (Newton's third law): a = G * sum(m_i * d_i / r_i^3)
            star_acc = G * (self.mass[:, None] * d * inv_r3[:, None]).sum(axis=0)
        return acc, star_acc

    def _pairwise_acc(self) -> np.ndarray:
        n = len(self.pos)
        eps2 = max(self.cfg.softening, 1e-6) ** 2
        acc = np.zeros_like(self.pos)
        chunk = 512
        for i0 in range(0, n, chunk):
            i1 = min(i0 + chunk, n)
            dx = self.pos[i0:i1, None, :] - self.pos[None, :, :]
            r2 = (dx * dx).sum(axis=2) + eps2
            inv_r3 = 1.0 / (r2 * np.sqrt(r2))
            rows = np.arange(i0, i1)
            inv_r3[rows - i0, rows] = 0.0  # no self-interaction
            acc[i0:i1] = -G * (self.mass[None, :, None] * inv_r3[:, :, None] * dx).sum(axis=1)
        return acc

    # -- stepping (leapfrog KDK, like the original core) -----------
    def step(self):
        cfg = self.cfg
        dt = self.dt
        self.vel += 0.5 * dt * self.acc
        self.pos += dt * self.vel
        if cfg.mobile_star:
            self.star_vel += 0.5 * dt * self.star_acc
            self.star_pos += dt * self.star_vel
        self.acc, self.star_acc = self._accelerations()
        self.vel += 0.5 * dt * self.acc
        if cfg.mobile_star:
            self.star_vel += 0.5 * dt * self.star_acc
        self.t += dt
        self.steps += 1
        self.trails[:, self.trail_i] = self.pos.astype(np.float32)
        self.trail_i = (self.trail_i + 1) % TRAIL_LEN
        self.trail_count = min(self.trail_count + 1, TRAIL_LEN)
        if self.steps % self.hist_interval == 0 or self.t >= cfg.duration - 1e-9:
            self.history.append((self.t, self.pos.copy(), self.vel.copy()))
        if self.t >= cfg.duration - 1e-9:
            self.complete = True
        if self.steps % 30 == 0 and not (np.isfinite(self.pos).all() and np.isfinite(self.vel).all()):
            self.error = "Numerical blow-up detected. Reduce speed/duration or reset."

    # -- conserved quantities -------------------------------------
    def energy(self) -> Tuple[float, float, float]:
        cfg = self.cfg
        r2 = (self.pos * self.pos).sum(axis=1) + 1e-12
        v2 = (self.vel * self.vel).sum(axis=1)
        if not cfg.self_gravity:
            # Exactly the original core's metric: test particles of unit mass.
            ke = 0.5 * float(v2.sum())
            pe = -G * cfg.star_mass * float((1.0 / np.sqrt(r2)).sum())
            return ke + pe, ke, pe
        m = self.mass
        ke = 0.5 * float((v2 * m).sum())
        if cfg.mobile_star:
            ke += 0.5 * cfg.star_mass * float((self.star_vel * self.star_vel).sum())
        pe = -G * cfg.star_mass * float((m / np.sqrt(r2)).sum())
        eps2 = max(cfg.softening, 1e-6) ** 2
        n = len(self.pos)
        for i0 in range(0, n, 512):
            i1 = min(i0 + 512, n)
            dx = self.pos[i0:i1, None, :] - self.pos[None, :, :]
            r = np.sqrt(((dx * dx).sum(axis=2) + eps2))
            w = self.mass[None, :] / r
            rows = np.arange(i0, i1)
            w[rows - i0, rows] = 0.0
            pe += -G * float((self.mass[i0:i1] * w).sum()) * 0.5
        return ke + pe, ke, pe

    def angular_momentum(self) -> float:
        lz = self.pos[:, 0] * self.vel[:, 1] - self.pos[:, 1] * self.vel[:, 0]
        if self.cfg.self_gravity:
            lz = lz * self.mass
            if self.cfg.mobile_star:
                lz += self.cfg.star_mass * (self.star_pos[0] * self.star_vel[1] - self.star_pos[1] * self.star_vel[0])
        return float(lz.sum())

    def drift_pct(self) -> Tuple[float, float]:
        e = self.energy()[0]
        l = self.angular_momentum()
        de = (e - self.E0) / abs(self.E0) * 100.0 if abs(self.E0) > 1e-12 else 0.0
        dl = (l - self.L0) / abs(self.L0) * 100.0 if abs(self.L0) > 1e-12 else 0.0
        return de, dl

    def radii(self) -> np.ndarray:
        return np.sqrt((self.pos * self.pos).sum(axis=1))

    # -- particle telemetry ----------------------------------------
    def particle_info(self, i: int) -> dict:
        cfg = self.cfg
        rx, ry = self.pos[i] - self.star_pos
        vx, vy = self.vel[i] - self.star_vel
        r = math.hypot(rx, ry)
        v = math.hypot(vx, vy)
        mu = G * (cfg.star_mass + (self.mass[i] if cfg.self_gravity else 0.0))
        eps = 0.5 * v * v - mu / max(r, 1e-9)
        h = rx * vy - ry * vx
        bound = eps < 0
        info = dict(i=i, x=float(rx), y=float(ry), vx=float(vx), vy=float(vy),
                    r=float(r), v=float(v), eps=float(eps), h=float(h),
                    mass=float(self.mass[i]) if cfg.self_gravity else 0.0,
                    bound=bool(bound), a=None, e=None, period=None,
                    peri=None, apo=None)
        if bound:
            a = -mu / (2.0 * eps)
            e = math.sqrt(max(0.0, 1.0 + 2.0 * eps * h * h / (mu * mu)))
            info.update(a=float(a), e=float(e), period=2.0 * math.pi * math.sqrt(a**3 / mu),
                        peri=float(a * (1 - e)), apo=float(a * (1 + e)))
        return info


# ------------------------------------------------------------
# 3. CSV EXPORT (original schema preserved + summary file)
# ------------------------------------------------------------

def _export_dir() -> str:
    cands = []
    if is_android():
        cands.append("/storage/emulated/0/Download")
    cands.append(os.path.join(os.path.expanduser("~"), "ZERO_CORE_exports"))
    cands.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ZERO_CORE_exports"))
    for c in cands:
        try:
            os.makedirs(c, exist_ok=True)
            probe = os.path.join(c, ".zerocore_probe")
            with open(probe, "w") as f:
                f.write("ok")
            os.remove(probe)
            return c
        except OSError:
            continue
    return os.getcwd()


def export_run(sim: Simulation, out_dir: Optional[str] = None) -> Tuple[str, str]:
    cfg = sim.cfg
    out = out_dir or _export_dir()
    stamp = time.strftime("%Y%m%d_%H%M%S")
    traj_path = os.path.join(out, f"zero_core_cosmic_orbits_{stamp}.csv")
    n = len(sim.pos)
    with open(traj_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        # EXACT column schema of CosmicOriginCore.py:
        w.writerow(["time_years", "particle_id", "x_AU", "y_AU",
                    "vx_AU_per_year", "vy_AU_per_year", "radius_AU"])
        for t, pos, vel in sim.history:
            r = np.sqrt((pos * pos).sum(axis=1))
            for i in range(n):
                w.writerow([f"{t:.6f}", i, f"{pos[i,0]:.6f}", f"{pos[i,1]:.6f}",
                            f"{vel[i,0]:.6f}", f"{vel[i,1]:.6f}", f"{r[i]:.6f}"])
    sum_path = os.path.join(out, f"zero_core_summary_{stamp}.csv")
    with open(sum_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["particle_id", "mass_solar", "x_AU", "y_AU", "vx_AU_yr", "vy_AU_yr",
                    "radius_AU", "speed_AU_yr", "specific_energy", "specific_ang_momentum",
                    "semi_major_AU", "eccentricity", "period_yr", "bound"])
        for i in range(n):
            p = sim.particle_info(i)
            w.writerow([i, p["mass"], f"{p['x']:.6f}", f"{p['y']:.6f}",
                        f"{p['vx']:.6f}", f"{p['vy']:.6f}", f"{p['r']:.6f}", f"{p['v']:.6f}",
                        f"{p['eps']:.6f}", f"{p['h']:.6f}",
                        "" if p["a"] is None else f"{p['a']:.6f}",
                        "" if p["e"] is None else f"{p['e']:.6f}",
                        "" if p["period"] is None else f"{p['period']:.6f}",
                        int(p["bound"])])
    return traj_path, sum_path


# ------------------------------------------------------------
# 4. PALETTE (from ZERO CORE design guidelines - dark command center)
# ------------------------------------------------------------

COL_BG = (11, 14, 20)
COL_PANEL = (21, 27, 38, 242)
COL_PANEL2 = (30, 41, 59)
COL_BORDER = (34, 48, 60)
COL_TEXT = (226, 232, 240)
COL_TEXT2 = (148, 163, 184)
COL_MUTED = (100, 116, 139)
COL_BRAND = (249, 115, 22)
COL_BRAND_HI = (251, 146, 60)
COL_ON_BRAND = (15, 23, 42)
COL_SUCCESS = (16, 185, 129)
COL_WARN = (251, 191, 36)
COL_ERROR = (239, 68, 68)
COL_INFO = (14, 165, 233)
COL_STAR_CORE = (255, 247, 237)
COL_STAR_MID = (253, 186, 116)

# Radius -> color LUT: hot inner disk, cool outer disk.
_STOPS = [(0.00, (253, 230, 138)), (0.20, (251, 146, 60)), (0.45, (249, 115, 22)),
          (0.70, (194, 88, 28)), (0.88, (100, 116, 139)), (1.00, (71, 85, 105))]


def _build_lut(n=64):
    lut = []
    for k in range(n):
        t = k / (n - 1)
        for j in range(len(_STOPS) - 1):
            t0, c0 = _STOPS[j]
            t1, c1 = _STOPS[j + 1]
            if t0 <= t <= t1:
                f = (t - t0) / max(1e-9, (t1 - t0))
                lut.append(tuple(int(c0[i] + (c1[i] - c0[i]) * f) for i in range(3)))
                break
    return lut


PARTICLE_LUT = _build_lut()


def mix(c, bg, f):
    """Blend color c toward bg; f=1 -> c, f=0 -> bg."""
    return tuple(int(bg[i] + (c[i] - bg[i]) * f) for i in range(3))


# ------------------------------------------------------------
# 5. SMALL UI HELPERS
# ------------------------------------------------------------

def is_android() -> bool:
    if os.environ.get("ZERO_CORE_FORCE_TOUCH") == "1":
        return True
    if os.environ.get("ZERO_CORE_FORCE_MOUSE") == "1":
        return False
    if "ANDROID_ARGUMENT" in os.environ:
        return True
    if os.path.isdir("/data/data/ru.iiec.pydroid3"):
        return True
    return any("PYDROID" in k.upper() for k in os.environ)


class Fonts:
    def __init__(self):
        self._cache = {}

    def get(self, size):
        size = max(10, int(size))
        if size not in self._cache:
            self._cache[size] = pygame.font.Font(None, size)
        return self._cache[size]


FONTS = Fonts()


ANCHORS = {"tl": "topleft", "ml": "midleft", "mm": "center", "mr": "midright",
           "tr": "topright", "bl": "bottomleft", "br": "bottomright", "mt": "midtop", "mb": "midbottom"}


def draw_text(screen, text, size, color, pos, anchor="tl"):
    surf = FONTS.get(size).render(text, True, color)
    r = surf.get_rect(**{ANCHORS[anchor]: (int(pos[0]), int(pos[1]))})
    screen.blit(surf, r)
    return r


def wrap_text(text, size, width):
    font = FONTS.get(size)
    lines = []
    for raw in text.split("\n"):
        words, cur = raw.split(" "), ""
        for w in words:
            trial = (cur + " " + w).strip()
            if font.size(trial)[0] <= width:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


class Btn:
    def __init__(self, key, rect, label, kind="ghost", enabled=True, small=False):
        self.key = key
        self.rect = pygame.Rect(rect)
        self.label = label
        self.kind = kind  # primary | ghost | chip | danger
        self.enabled = enabled
        self.small = small

    def draw(self, screen, pressed_key=None):
        r = self.rect
        if self.kind == "primary":
            bg, fg = COL_BRAND_HI, COL_ON_BRAND
        elif self.kind == "danger":
            bg, fg = mix(COL_ERROR, COL_BG, 0.25), (254, 242, 242)
        elif self.kind == "chip":
            bg, fg = COL_PANEL2, COL_BRAND_HI
        else:
            bg, fg = COL_PANEL2, COL_TEXT
        if not self.enabled:
            fg = COL_MUTED
        if pressed_key == self.key:
            bg = mix(bg, (255, 255, 255), 0.25)
        pygame.draw.rect(screen, bg, r, border_radius=10)
        if self.kind in ("ghost", "chip"):
            pygame.draw.rect(screen, COL_BORDER, r, 1, border_radius=10)
        fs = int(r.height * (0.34 if self.small else 0.40))
        draw_text(screen, self.label, fs, fg, r.center, "mm")

    def hit(self, pos):
        return self.enabled and self.rect.collidepoint(pos)


def draw_switch(screen, rect, on):
    knob_r = rect.height // 2 - 2
    track = mix(COL_SUCCESS, COL_PANEL2, 0.0) if on else COL_PANEL2
    pygame.draw.rect(screen, track, rect, border_radius=rect.height // 2)
    kx = rect.right - knob_r - 3 if on else rect.left + knob_r + 3
    pygame.draw.circle(screen, (248, 250, 252), (kx, rect.centery), knob_r)


# ------------------------------------------------------------
# 6. HELP CONTENT (concise, educational)
# ------------------------------------------------------------

HELP_PAGES = [
    ("GRAVITY", [
        "Every particle feels Newton's law of gravitation toward the central star:",
        "    F = G * M * m / r^2      acceleration: a = G * M / r^2",
        "The star pulls harder when a particle is closer - acceleration grows with 1/r^2 (inverse square law).",
        "Units are astronomical: distances in AU (1 AU = Earth-Sun distance), time in years, masses in solar masses (Msun). In these units G = 4 * pi^2, so a 1 Msun star gives Earth a 1-year orbit.",
        "With self-gravity enabled, particles also attract each other with the same law - the disk starts to feel its own mass.",
    ]),
    ("INTEGRATOR", [
        "The simulation advances with the leapfrog scheme (kick - drift - kick):",
        "    1. kick: half a step of velocity change using gravity",
        "    2. drift: full position step with the updated velocity",
        "    3. kick: another half velocity step with the new positions",
        "Leapfrog is symplectic: it conserves energy and angular momentum extremely well over long runs, which matters for orbital mechanics.",
        "Watch the energy-drift readout in the top bar - it should stay tiny (the original core reported ~0.001%). The timestep is chosen automatically so the innermost orbit is resolved with 125+ steps.",
    ]),
    ("ORBITS", [
        "A circular orbit needs exactly the right speed:",
        "    v_circ = sqrt(G * M / r)     Kepler: P^2 = a^3 / M",
        "The orbit-shape setting scales the starting speed by a factor: below 1 the orbit becomes an ellipse (the start point is the aphelion), above 1 it stretches toward escape.",
        "For every particle you can read the specific orbital energy, the semi-major axis a, eccentricity e and period P. Bound orbits have negative energy: the particle can never escape the star. Unbound (positive-energy) particles fly away on hyperbolic paths.",
    ]),
    ("LIMITS", [
        "This is a model - know its edges:",
        "    - Pure Newtonian gravity: no relativity, no radiation pressure.",
        "    - 2D plane: real protoplanetary disks have thickness.",
        "    - Particles do not collide or grow into planets.",
        "    - Self-gravity uses Plummer softening (eps) to avoid singular close encounters, and costs O(N^2) - keep particle counts moderate on phones.",
        "    - Energy drift is monitored every run: if a run blows up numerically, ZERO CORE flags it instead of showing nonsense.",
    ]),
    ("CONTROLS", [
        "PLAY/PAUSE - start, pause, resume. After a run completes it becomes REPLAY.",
        "RESET - fresh run with a new random seed. REPLAY - re-run the exact same initial conditions.",
        "SPEED chip - cycle 0.25x .. 8x simulation speed.",
        "SETUP - edit star mass, particle count, orbital range, duration, orbit shape, self-gravity, disk mass.",
        "GUIDE - this manual. CSV - export the orbit time series (original schema) + a summary table.",
        "Touch: drag to pan, pinch or +/- buttons to zoom, FIT to re-center, tap a particle to inspect it (then FOLLOW to track it).",
        "Desktop: mouse drag, wheel zoom, SPACE play/pause, C setup, H guide, +/- zoom, R reset.",
    ]),
]


# ------------------------------------------------------------
# 7. THE APP (rendering, input, screens)
# ------------------------------------------------------------

class App:
    def __init__(self, display_size=None):
        pygame.init()
        pygame.display.set_caption("ZERO CORE")
        self.touch = is_android()
        self.done = False
        self.frame = 0
        if display_size is not None:
            self.w, self.h = display_size
            self.screen = pygame.display.set_mode((self.w, self.h), pygame.RESIZABLE)
        elif self.touch or os.environ.get("ZERO_CORE_FULLSCREEN") == "1":
            self.screen = pygame.display.set_mode((0, 0))
            self.w, self.h = self.screen.get_size()
        else:
            self.w, self.h = 1180, 780
            self.screen = pygame.display.set_mode((self.w, self.h), pygame.RESIZABLE)
        self.s = max(0.9, min(2.4, min(self.w, self.h) / 720.0))  # UI scale
        self.clock = pygame.time.Clock()
        self.config = SimConfig()
        self.sim = Simulation(self.config)
        self.status = "READY"  # READY RUNNING PAUSED COMPLETE ERROR
        self.replay_snap = None
        self.speed_i = 2
        self.overlay = None        # None | settings | help | complete
        self.selected = None
        self.follow = False
        self.cam = [0.0, 0.0]
        self.ppA = 50.0
        self.user_zoomed = False
        self.step_carry = 0.0
        self.toasts = []           # (text, color, expire)
        self.pointers = {}
        self.pinch_base = None
        self.pdown = None
        self.pmoved = False
        self.panel_scroll = 0
        self.edit = {}
        self.help_tab = 0
        self._help_cache = {}
        self.glow_surf = None
        self.glow_frame = -9
        self.glow_cam = None
        self.hud_drift = (0.0, 0.0)
        self._layout()
        self._fit_view()
        self.toast("Welcome to ZERO CORE - press PLAY", COL_BRAND_HI)

    # ------------- layout -------------
    def _layout(self):
        s = self.s
        self.hud_h = int(58 * s)
        self.bar_h = int(64 * s)
        self.canvas = pygame.Rect(0, self.hud_h, self.w, self.h - self.hud_h - self.bar_h)
        self.bar_buttons = {}
        labels = [("play", "PLAY", "primary"), ("reset", "RESET", "ghost"), ("replay", "REPLAY", "ghost"),
                  ("speed", "1.0x", "chip"), ("setup", "SETUP", "ghost"), ("guide", "GUIDE", "ghost"), ("csv", "CSV", "ghost")]
        gap = int(6 * s)
        bw = (self.w - gap * (len(labels) + 1)) / len(labels)
        x = gap
        for key, lab, kind in labels:
            self.bar_buttons[key] = Btn(key, (x, self.h - self.bar_h + int(6*s), bw, self.bar_h - int(12*s)), lab, kind, small=True)
            x += bw + gap
        zb = int(46 * s)
        zx = self.w - zb - int(10 * s)
        self.zoom_buttons = {
            "zin": Btn("zin", (zx, self.canvas.bottom - 3 * (zb + int(8 * s)), zb, zb), "+", "ghost"),
            "zout": Btn("zout", (zx, self.canvas.bottom - 2 * (zb + int(8 * s)), zb, zb), "-", "ghost"),
            "fit": Btn("fit", (zx, self.canvas.bottom - (zb + int(8 * s)), zb, zb), "FIT", "ghost", small=True),
        }
        self._layout_overlay()

    def _layout_overlay(self):
        s = self.s
        self.panel_buttons = {}
        self.panel_widgets = []
        if self.overlay in ("settings", "help", "complete"):
            m = int(16 * s)
            if self.overlay == "complete":
                pw = min(self.w - 2 * m, int(430 * s))
                ph = int(330 * s)
                self.panel_rect = pygame.Rect((self.w - pw) // 2, (self.h - ph) // 2, pw, ph)
                bs = pw - 2 * int(12 * s)
                bw4 = (bs - 3 * int(8*s)) / 4
                by = self.panel_rect.bottom - int(56 * s)
                for i, (k, lab, kind) in enumerate([("csv", "CSV", "ghost"), ("replay", "REPLAY", "ghost"),
                                                    ("new", "NEW RUN", "primary"), ("close", "CLOSE", "ghost")]):
                    r = pygame.Rect(self.panel_rect.left + int(12*s) + i * (bw4 + int(8*s)), by, bw4, int(44 * s))
                    self.panel_buttons[k] = Btn(k, r, lab, kind, small=True)
            else:
                self.panel_rect = pygame.Rect(m, int(40 * s), self.w - 2 * m, self.h - int(40 * s) - int(90 * s))
                foot = self.panel_rect.bottom - int(56 * s)
                bw2 = (self.panel_rect.width - 3 * int(10 * s)) / 2
                for i, (k, lab, kind) in enumerate((("apply", "APPLY & RUN", "primary"), ("close", "CLOSE", "ghost")) if self.overlay == "settings"
                                                   else (("close", "CLOSE", "ghost"),)):
                    r = pygame.Rect(self.panel_rect.left + int(10*s) + i * (bw2 + int(10 * s)), foot, bw2, int(46 * s))
                    self.panel_buttons[k] = Btn(k, r, lab, kind, small=True)
                top = self.panel_rect.top + int(66 * s)
                if self.overlay == "settings":
                    self._settings_rows(top)
                else:
                    self._help_rows(top)

    def _settings_rows(self, top):
        s = self.s
        row_h = int(56 * s)
        rows = [
            ("star_mass", "Star mass (Msun)", 0.1, 3.0, 0.1),
            ("particle_count", "Particles", 50, 3000, 50),
            ("inner_radius", "Inner radius (AU)", 0.2, 5.0, 0.1),
            ("outer_radius", "Outer radius (AU)", 0.5, 8.0, 0.1),
            ("duration", "Duration (yr)", 1.0, 50.0, 1.0),
            ("velocity_factor", "Orbit shape (x v_circ)", 0.7, 1.3, 0.05),
            ("softening", "Softening eps (AU)", 0.0, 0.2, 0.01, "self_gravity"),
            ("disk_mass", "Disk mass (Msun)", 0.001, 0.1, 0.001, "self_gravity"),
        ]
        y = top - self.panel_scroll
        inner_w = self.panel_rect.width - int(20 * s)
        for row in rows:
            key, lab, lo, hi, stp = row[0], row[1], row[2], row[3], row[4]
            gate = row[5] if len(row) > 5 else None
            enabled = gate is None or bool(self.edit.get(gate))
            r = pygame.Rect(self.panel_rect.left + int(10 * s), y, inner_w, row_h - int(8 * s))
            dec = pygame.Rect(r.right - int(150 * s), y, int(52 * s), row_h - int(8 * s))
            inc = pygame.Rect(dec.right + int(6 * s), y, int(52 * s), row_h - int(8 * s))
            self.panel_widgets.append(dict(kind="stepper", key=key, rect=r, dec=dec, inc=inc,
                                           label=lab, lo=lo, hi=hi, step=stp, enabled=enabled))
            y += row_h
        for key, lab in [("trails", "Motion trails"), ("disk_glow", "Disk glow"),
                         ("self_gravity", "Particle self-gravity"), ("mobile_star", "Mobile star (needs self-gravity)")]:
            r = pygame.Rect(self.panel_rect.left + int(10 * s), y, inner_w, row_h - int(8 * s))
            sw = pygame.Rect(r.right - int(84 * s), y + (row_h - int(8*s) - int(30 * s)) // 2, int(64 * s), int(30 * s))
            self.panel_widgets.append(dict(kind="toggle", key=key, rect=r, sw=sw, label=lab))
            y += row_h
        self.panel_scroll_max = max(0, y - self.panel_rect.bottom + int(70 * s))
        self.panel_scroll = min(self.panel_scroll, self.panel_scroll_max)

    def _help_rows(self, top):
        s = self.s
        self.panel_widgets.append(dict(kind="tabs", key="tabs",
                                       rect=pygame.Rect(self.panel_rect.left + int(10 * s), top, self.panel_rect.width - int(20 * s), int(40 * s))))
        self._help_cache.clear()

    # ------------- camera -------------
    def _fit_view(self):
        ext = max(self.config.outer_radius * 1.2, 0.5)
        self.ppA = min(self.canvas.w, self.canvas.h) / (2 * ext)
        self.cam = [0.0, 0.0]
        self.user_zoomed = False
        self.glow_frame = -9

    def w2s(self, pts):
        pts = np.asarray(pts, dtype=float)
        out = np.empty_like(pts)
        out[:, 0] = self.canvas.centerx + (pts[:, 0] - self.cam[0]) * self.ppA
        out[:, 1] = self.canvas.centery - (pts[:, 1] - self.cam[1]) * self.ppA
        return out

    def s2w(self, sx, sy):
        return (self.cam[0] + (sx - self.canvas.centerx) / self.ppA,
                self.cam[1] - (sy - self.canvas.centery) / self.ppA)

    def zoom_at(self, spos, factor):
        wx, wy = self.s2w(spos[0], spos[1])
        self.ppA = min(400.0, max(2.0, self.ppA * factor))
        self.cam[0] = wx - (spos[0] - self.canvas.centerx) / self.ppA
        self.cam[1] = wy + (spos[1] - self.canvas.centery) / self.ppA
        self.user_zoomed = True
        self.follow = False
        self.glow_frame = -9

    # ------------- run control -------------
    def new_run(self, cfg: SimConfig, seed=None, keep_replay=False):
        self.config = cfg
        self.sim = Simulation(cfg, seed=seed)
        if not keep_replay:
            self.replay_snap = self.sim.initial
        self.status = "RUNNING"
        self.selected = None
        self.follow = False
        self.overlay = None
        self.panel_scroll = 0
        self.hud_drift = (0.0, 0.0)
        self._fit_view()

    def reset(self):
        self.new_run(self.config, seed=random.randrange(1, 10**9))

    def replay(self):
        if self.replay_snap is None:
            self.toast("Nothing to replay yet", COL_WARN)
            return
        snap = self.replay_snap
        self.sim = Simulation(self.config, seed=snap["seed"])
        self.sim.pos[:] = snap["pos"]
        self.sim.vel[:] = snap["vel"]
        self.sim.star_pos[:] = snap["star_pos"]
        self.sim.star_vel[:] = snap["star_vel"]
        self.sim.initial = dict(pos=snap["pos"].copy(), vel=snap["vel"].copy(),
                                star_pos=snap["star_pos"].copy(), star_vel=snap["star_vel"].copy(),
                                t=0.0, steps=0, seed=snap["seed"])
        self.sim.acc, self.sim.star_acc = self.sim._accelerations()
        self.sim.E0 = self.sim.energy()[0]
        self.sim.L0 = self.sim.angular_momentum()
        self.sim.history = [(0.0, self.sim.pos.copy(), self.sim.vel.copy())]
        self.status = "RUNNING"
        self.selected = None
        self.follow = False
        self.overlay = None
        self._fit_view()

    def toast(self, text, color=COL_TEXT):
        self.toasts.append((text, color, time.time() + 3.5))
        self.toasts = self.toasts[-3:]

    def do_export(self):
        try:
            traj, summ = export_run(self.sim)
            self.toast(f"CSV saved: {traj}", COL_SUCCESS)
        except OSError as e:
            self.toast(f"Export failed: {e}", COL_ERROR)

    # ------------- update -------------
    def update(self):
        now = time.time()
        self.toasts = [t for t in self.toasts if t[2] > now]
        if self.frame % 15 == 0:
            self.hud_drift = self.sim.drift_pct()
        if self.status == "RUNNING" and self.overlay != "settings":
            n_steps = int(self.step_carry + BASE_STEPS_PER_FRAME * SPEEDS[self.speed_i])
            self.step_carry = (self.step_carry + BASE_STEPS_PER_FRAME * SPEEDS[self.speed_i]) - n_steps
            for _ in range(n_steps):
                self.sim.step()
                if self.sim.error:
                    self.status = "ERROR"
                    self.toast(self.sim.error, COL_ERROR)
                    break
                if self.sim.complete:
                    self.status = "COMPLETE"
                    self.overlay = "complete"
                    self._layout_overlay()
                    self.toast("Run complete - CSV export available", COL_INFO)
                    break
        if self.follow and self.selected is not None and self.selected < len(self.sim.pos):
            self.cam[0] = float(self.sim.pos[self.selected, 0])
            self.cam[1] = float(self.sim.pos[self.selected, 1])
            self.glow_frame = -9

    # ------------- events -------------
    def handle_event(self, e):
        if e.type == pygame.QUIT:
            self.done = True
        elif e.type == pygame.VIDEORESIZE:
            self.w, self.h = e.w, e.h
            self._layout()
            if not self.user_zoomed:
                self._fit_view()
        elif e.type == pygame.KEYDOWN and not self.touch:
            if e.key == pygame.K_SPACE:
                self.tap_play()
            elif e.key == pygame.K_ESCAPE:
                if self.overlay:
                    self.overlay = None
                    self._layout_overlay()
                else:
                    self.done = True
            elif e.key in (pygame.K_PLUS, pygame.K_EQUALS):
                self.zoom_at(self.canvas.center, 1.2)
            elif e.key == pygame.K_MINUS:
                self.zoom_at(self.canvas.center, 1 / 1.2)
            elif e.key == pygame.K_r:
                self.reset()
            elif e.key == pygame.K_c:
                self.open_settings()
            elif e.key == pygame.K_h:
                self.open_help()
        elif e.type == pygame.MOUSEWHEEL and not self.touch:
            self.zoom_at(pygame.mouse.get_pos(), 1.15 ** e.y)
        elif self.touch:
            if e.type == pygame.FINGERDOWN:
                p = (e.x * self.w, e.y * self.h)
                self.pointers[e.touch_id] = p
                if len(self.pointers) == 2:
                    (a, b) = list(self.pointers.values())
                    self.pinch_base = (math.dist(a, b), self.ppA, ((a[0]+b[0])/2, (a[1]+b[1])/2),
                                       self.s2w((a[0]+b[0])/2, (a[1]+b[1])/2))
                    self.pdown = None
                else:
                    self.pdown, self.pmoved = p, False
            elif e.type == pygame.FINGERMOTION:
                p = (e.x * self.w, e.y * self.h)
                prev = self.pointers.get(e.touch_id, p)
                self.pointers[e.touch_id] = p
                if self.pinch_base and len(self.pointers) >= 2:
                    vals = list(self.pointers.values())
                    if len(vals) == 2:
                        d = math.dist(vals[0], vals[1])
                        base_d, base_ppa, base_mid, base_world = self.pinch_base
                        if base_d > 8:
                            self.ppA = min(400.0, max(2.0, base_ppa * d / base_d))
                            self.user_zoomed = True
                            self.follow = False
                            mid = ((vals[0][0]+vals[1][0])/2, (vals[0][1]+vals[1][1])/2)
                            self.cam[0] = base_world[0] - (mid[0] - self.canvas.centerx) / self.ppA
                            self.cam[1] = base_world[1] + (mid[1] - self.canvas.centery) / self.ppA
                            self.glow_frame = -9
                elif self.pdown is not None:
                    d = math.dist(self.pdown, p)
                    if d > 12 * self.s:
                        self.pmoved = True
                    if self.pmoved:
                        dx = p[0] - prev[0]
                        dy = p[1] - prev[1]
                        if self.overlay in ("settings", "help"):
                            self.panel_scroll = max(0, self.panel_scroll - dy)
                        elif self.overlay is None:
                            self.cam[0] -= dx / self.ppA
                            self.cam[1] += dy / self.ppA
                            self.follow = False
                            self.user_zoomed = True
                            self.glow_frame = -9
                        self.pdown = p
            elif e.type == pygame.FINGERUP:
                p = (e.x * self.w, e.y * self.h)
                self.pointers.pop(e.touch_id, None)
                if self.pinch_base and len(self.pointers) < 2:
                    self.pinch_base = None
                    if len(self.pointers) == 1:
                        self.pdown, self.pmoved = list(self.pointers.values())[0], True
                elif not self.pmoved and len(self.pointers) == 0 and self.pdown is not None:
                    self.tap(p)
                if len(self.pointers) == 0:
                    self.pdown = None
        else:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                self.pointers[-1] = e.pos
                self.pdown, self.pmoved = e.pos, False
            elif e.type == pygame.MOUSEMOTION and self.pdown is not None and e.buttons[0]:
                d = math.dist(self.pdown, e.pos)
                if d > 12 * self.s:
                    self.pmoved = True
                if self.pmoved:
                    if self.overlay in ("settings", "help"):
                        self.panel_scroll = max(0, self.panel_scroll - e.rel[1])
                    elif self.overlay is None:
                        self.cam[0] -= e.rel[0] / self.ppA
                        self.cam[1] += e.rel[1] / self.ppA
                        self.follow = False
                        self.user_zoomed = True
                        self.glow_frame = -9
                    self.pdown = e.pos
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                self.pointers.pop(-1, None)
                if not self.pmoved and self.pdown is not None:
                    self.tap(e.pos)
                self.pdown = None

    # ------------- taps -------------
    def tap(self, pos):
        if self.overlay == "settings":
            for k, b in self.panel_buttons.items():
                if b.hit(pos):
                    self.tap_panel(k)
                    return
            for w in self.panel_widgets:
                rr = w["rect"].copy()
                rr.y -= self.panel_scroll
                if w["kind"] == "stepper":
                    if w["dec"].move(0, -self.panel_scroll).collidepoint(pos) and w["enabled"]:
                        self.edit[w["key"]] = max(w["lo"], round((self.edit[w["key"]] - w["step"]) / w["step"]) * w["step"])
                        return
                    if w["inc"].move(0, -self.panel_scroll).collidepoint(pos) and w["enabled"]:
                        self.edit[w["key"]] = min(w["hi"], round((self.edit[w["key"]] + w["step"]) / w["step"]) * w["step"])
                        return
                elif w["kind"] == "toggle" and rr.collidepoint(pos):
                    key = w["key"]
                    self.edit[key] = not self.edit.get(key)
                    if key == "mobile_star" and self.edit[key]:
                        self.edit["self_gravity"] = True
                    return
            return
        if self.overlay == "help":
            for k, b in self.panel_buttons.items():
                if b.hit(pos):
                    self.tap_panel(k)
                    return
            tw = next(w for w in self.panel_widgets if w["kind"] == "tabs")
            r = tw["rect"]
            tab_w = r.width / len(HELP_PAGES)
            idx = int((pos[0] - r.left) / tab_w)
            if 0 <= idx < len(HELP_PAGES) and r.collidepoint(pos):
                self.help_tab = idx
                self._help_cache.clear()
            return
        if self.overlay == "complete":
            for k, b in self.panel_buttons.items():
                if b.hit(pos):
                    self.tap_panel(k)
                    return
            return
        # info card
        if self.selected is not None and getattr(self, "info_buttons", None):
            for k, b in self.info_buttons.items():
                if b.hit(pos):
                    if k == "follow":
                        self.follow = not self.follow
                        b.label = "UNFOLLOW" if self.follow else "FOLLOW"
                    elif k == "close":
                        self.selected = None
                        self.follow = False
                    return
        # bottom bar
        for k, b in self.bar_buttons.items():
            if b.hit(pos):
                if k == "play":
                    self.tap_play()
                elif k == "reset":
                    self.reset()
                elif k == "replay":
                    self.replay()
                elif k == "speed":
                    self.speed_i = (self.speed_i + 1) % len(SPEEDS)
                elif k == "setup":
                    self.open_settings()
                elif k == "guide":
                    self.open_help()
                elif k == "csv":
                    self.do_export()
                return
        for k, b in self.zoom_buttons.items():
            if b.hit(pos):
                if k == "zin":
                    self.zoom_at(self.canvas.center, 1.25)
                elif k == "zout":
                    self.zoom_at(self.canvas.center, 1 / 1.25)
                elif k == "fit":
                    self._fit_view()
                    self.follow = False
                return
        # canvas: select particle
        self.select_at(pos)

    def tap_play(self):
        if self.status in ("READY", "PAUSED"):
            self.status = "RUNNING"
        elif self.status == "RUNNING":
            self.status = "PAUSED"
        elif self.status == "COMPLETE":
            self.replay()

    def tap_panel(self, key):
        if key == "close":
            self.overlay = None
            self.panel_scroll = 0
            self._layout_overlay()
        elif key == "apply":
            cfg = SimConfig(**{**self.config.__dict__, **self.edit})
            errs = cfg.validate()
            if errs:
                self.toast(errs[0], COL_ERROR)
            else:
                self.edit = {}
                self.new_run(cfg, seed=random.randrange(1, 10**9))
                self.toast("New run started", COL_SUCCESS)
        elif key == "csv":
            self.do_export()
        elif key == "replay":
            self.replay()
        elif key == "new":
            self.reset()

    def open_settings(self):
        self.edit = {k: v for k, v in self.config.__dict__.items()
                     if k in ("star_mass", "particle_count", "inner_radius", "outer_radius", "duration",
                              "velocity_factor", "softening", "disk_mass", "trails", "disk_glow",
                              "self_gravity", "mobile_star")}
        self.panel_scroll = 0
        self.overlay = "settings"
        self._layout_overlay()

    def open_help(self):
        self.panel_scroll = 0
        self.overlay = "help"
        self._layout_overlay()

    def select_at(self, pos):
        if not self.canvas.collidepoint(pos) or len(self.sim.pos) == 0:
            self.selected = None
            self.follow = False
            return
        sp = self.w2s(self.sim.pos)
        d2 = ((sp[:, 0] - pos[0]) ** 2 + (sp[:, 1] - pos[1]) ** 2)
        i = int(np.argmin(d2))
        if d2[i] <= max(28 * self.s, 24) ** 2:
            self.selected = i
            self.follow = False
        else:
            self.selected = None
            self.follow = False

    # ------------- render -------------
    def render(self):
        scr = self.screen
        scr.fill(COL_BG)
        self._render_world(scr)
        self._render_hud(scr)
        self._render_bar(scr)
        if self.selected is not None and self.overlay is None:
            self._render_info(scr)
        if self.overlay == "settings":
            self._render_settings(scr)
        elif self.overlay == "help":
            self._render_help(scr)
        elif self.overlay == "complete":
            self._render_complete(scr)
        self._render_toasts(scr)

    def _render_world(self, scr):
        cfg, sim = self.config, self.sim
        scr.set_clip(self.canvas)
        # disk glow
        if cfg.disk_glow and len(sim.pos) > 0:
            self._render_glow(scr)
        # trails
        if cfg.trails and sim.trail_count > 4:
            count = len(sim.pos)
            n_tr = min(count, 140 if count <= 800 else 80)
            idxs = np.linspace(0, count - 1, n_tr).astype(int)
            order = (sim.trail_i + np.arange(TRAIL_LEN)) % TRAIL_LEN
            radii = sim.radii()
            span = max(1e-9, cfg.outer_radius - cfg.inner_radius)
            lw = max(1, int(self.s))
            for i in idxs:
                base = PARTICLE_LUT[int(np.clip((radii[i] - cfg.inner_radius) / span, 0, 1) * 63)]
                pts = sim.trails[i][order][::2]
                scr_pts = self.w2s(pts).astype(int)
                plist = [tuple(p) for p in scr_pts]
                n = len(plist)
                if n < 4:
                    continue
                c3 = mix(base, COL_BG, 0.16)
                c2 = mix(base, COL_BG, 0.45)
                c1 = mix(base, COL_BG, 0.72)
                pygame.draw.lines(scr, c1, False, plist[: n // 3 + 1], lw)
                pygame.draw.lines(scr, c2, False, plist[n // 3: 2 * n // 3 + 1], lw)
                pygame.draw.lines(scr, c3, False, plist[2 * n // 3:], lw)
        # star
        cx, cy = self.canvas.centerx + (0 - self.cam[0]) * self.ppA, self.canvas.centery - (0 - self.cam[1]) * self.ppA
        star_r = max(4, int(5 * self.s * (cfg.star_mass ** 0.33)))
        for gr, col, f in [(star_r * 5, COL_BRAND, 0.10), (star_r * 3, COL_BRAND, 0.22),
                           (star_r * 1.9, COL_STAR_MID, 0.5), (star_r * 1.2, COL_STAR_MID, 0.85),
                           (star_r, COL_STAR_CORE, 1.0)]:
            pygame.draw.circle(scr, mix(col, COL_BG, f), (int(cx), int(cy)), int(gr))
        # particles
        if len(sim.pos):
            sp = self.w2s(sim.pos)
            radii = sim.radii()
            span = max(1e-9, cfg.outer_radius - cfg.inner_radius)
            lut_idx = np.clip((radii - cfg.inner_radius) / span, 0, 1) * 63
            pr = max(2, int(2.2 * self.s))
            xs = sp[:, 0].astype(int)
            ys = sp[:, 1].astype(int)
            li = lut_idx.astype(int)
            for x, y, li_ in zip(xs, ys, li):
                pygame.draw.circle(scr, PARTICLE_LUT[li_], (x, y), pr)
        # selection marker + velocity vector
        if self.selected is not None:
            i = self.selected
            p = self.w2s(self.sim.pos[i:i + 1])
            px, py = int(p[0, 0]), int(p[0, 1])
            pygame.draw.circle(scr, COL_INFO, (px, py), max(10, int(11 * self.s)), max(2, int(2 * self.s)))
            v = self.sim.vel[i]
            vm = math.hypot(v[0], v[1])
            if vm > 1e-6:
                ux, uy = v[0] / vm, v[1] / vm
                L = int(34 * self.s)
                x2, y2 = int(px + ux * L), int(py - uy * L)
                pygame.draw.line(scr, COL_TEXT, (px, py), (x2, y2), max(2, int(2 * self.s)))
                pygame.draw.polygon(scr, COL_TEXT, [(x2, y2),
                                                    (x2 - int(9*self.s*ux) + int(4*self.s*uy), y2 + int(9*self.s*uy) + int(4*self.s*ux)),
                                                    (x2 - int(9*self.s*ux) - int(4*self.s*uy), y2 + int(9*self.s*uy) - int(4*self.s*ux))])
        scr.set_clip(None)

    def _render_glow(self, scr):
        sim, cfg = self.sim, self.config
        if self.frame - self.glow_frame < 3 and self.glow_surf is not None and self.glow_cam == (self.cam[0], self.cam[1], self.ppA):
            scr.blit(self.glow_surf, self.canvas.topleft)
            return
        gw, gh = 96, 96
        x0, y_top = self.s2w(self.canvas.left, self.canvas.top)
        x1, y_bot = self.s2w(self.canvas.right, self.canvas.bottom)
        try:
            H, _, _ = np.histogram2d(sim.pos[:, 0], sim.pos[:, 1], bins=[gw, gh], range=[[x0, x1], [y_bot, y_top]])
        except ValueError:
            return
        peak = H.max()
        if peak > 0:
            alpha = (np.clip(H / peak, 0, 1) ** 0.55 * 120).astype(np.uint8)
            rgba = np.zeros((gh, gw, 4), dtype=np.uint8)
            rgba[:, :, 0] = 249
            rgba[:, :, 1] = 115
            rgba[:, :, 2] = 22
            rgba[:, :, 3] = np.flipud(alpha.T if alpha.shape == (gw, gh) else alpha)
            raw = rgba.tobytes()
            surf = pygame.image.frombuffer(raw, (gw, gh), "RGBA")
            self.glow_surf = pygame.transform.smoothscale(surf, (self.canvas.w, self.canvas.h))
            self.glow_cam = (self.cam[0], self.cam[1], self.ppA)
            self.glow_frame = self.frame
            scr.blit(self.glow_surf, self.canvas.topleft)

    def _render_hud(self, scr):
        s = self.s
        pygame.draw.rect(scr, COL_PANEL, (0, 0, self.w, self.hud_h))
        pygame.draw.line(scr, COL_BORDER, (0, self.hud_h), (self.w, self.hud_h), 1)
        status_colors = dict(READY=COL_MUTED, RUNNING=COL_SUCCESS, PAUSED=COL_WARN,
                             COMPLETE=COL_INFO, ERROR=COL_ERROR)
        sc = status_colors[self.status]
        pygame.draw.circle(scr, sc, (int(14 * s), int(self.hud_h * 0.32)), int(5 * s))
        draw_text(scr, "ZERO CORE", int(19 * s), COL_TEXT, (int(26 * s), self.hud_h * 0.32), "ml")
        draw_text(scr, self.status, int(15 * s), sc, (int(128 * s), self.hud_h * 0.32), "ml")
        sim = self.sim
        de, dl = self.hud_drift
        right = self.w - int(14 * s)
        line2 = f"t {sim.t:,.2f} / {self.config.duration:,.0f} yr   N {len(sim.pos)}   dE {de:+.4f}%   dL {dl:+.4f}%   {self.clock.get_fps():.0f} FPS"
        draw_text(scr, line2, int(15 * s), COL_TEXT2, (right, self.hud_h * 0.72), "mr")
        draw_text(scr, f"G = 4*pi^2   dt = {sim.dt:.5f} yr   seed {sim.seed}", int(13 * s), COL_MUTED, (int(26 * s), self.hud_h * 0.74), "ml")

    def _render_bar(self, scr):
        s = self.s
        pygame.draw.rect(scr, COL_PANEL, (0, self.h - self.bar_h, self.w, self.bar_h))
        pygame.draw.line(scr, COL_BORDER, (0, self.h - self.bar_h), (self.w, self.h - self.bar_h), 1)
        pb = self.bar_buttons["play"]
        if self.status == "RUNNING":
            pb.label = "PAUSE"
        elif self.status == "COMPLETE":
            pb.label = "REPLAY"
        else:
            pb.label = "PLAY"
        pb.enabled = self.status != "ERROR"
        self.bar_buttons["replay"].enabled = self.replay_snap is not None
        self.bar_buttons["speed"].label = f"{SPEEDS[self.speed_i]:g}x"
        for b in self.bar_buttons.values():
            b.draw(scr)
        for b in self.zoom_buttons.values():
            b.draw(scr)

    def _render_info(self, scr):
        s = self.s
        p = self.sim.particle_info(self.selected)
        pad = int(12 * s)
        w = min(int(340 * s), self.w - int(150 * s))
        rowh = int(24 * s)
        h = int(30 * s) + rowh * 5 + int(50 * s)
        r = pygame.Rect(int(12 * s), self.canvas.bottom - h - int(10 * s), w, h)
        pygame.draw.rect(scr, COL_PANEL, r, border_radius=12)
        pygame.draw.rect(scr, COL_BORDER, r, 1, border_radius=12)
        draw_text(scr, f"PARTICLE #{p['i']}", int(17 * s), COL_BRAND_HI, (r.left + pad, r.top + int(15 * s)), "ml")
        tag = "BOUND" if p["bound"] else "UNBOUND"
        tc = COL_SUCCESS if p["bound"] else COL_WARN
        draw_text(scr, tag, int(14 * s), tc, (r.right - pad - int(70 * s), r.top + int(15 * s)), "ml")
        rows = [
            f"r {p['r']:.3f} AU    v {p['v']:.3f} AU/yr",
            f"x {p['x']:+.3f}  y {p['y']:+.3f}  vx {p['vx']:+.3f}  vy {p['vy']:+.3f}",
            f"energy {p['eps']:.3f}   ang.mom {p['h']:.3f}  (specific)",
            (f"a {p['a']:.3f} AU   e {p['e']:.3f}   P {p['period']:.3f} yr" if p["bound"]
             else "hyperbolic - will escape the star"),
            (f"perihelion {p['peri']:.3f} AU   aphelion {p['apo']:.3f} AU" if p["bound"] else ""),
        ]
        y = r.top + int(32 * s)
        for row in rows:
            if row:
                draw_text(scr, row, int(14 * s), COL_TEXT2, (r.left + pad, y), "ml")
            y += rowh
        self.info_buttons = {
            "follow": Btn("follow", (r.left + pad, r.bottom - int(40 * s), int(120 * s), int(32 * s)),
                          "UNFOLLOW" if self.follow else "FOLLOW", "chip", small=True),
            "close": Btn("close", (r.right - pad - int(60 * s), r.bottom - int(40 * s), int(60 * s), int(32 * s)), "CLOSE", "ghost", small=True),
        }
        for b in self.info_buttons.values():
            b.draw(scr)

    def _panel_base(self, scr, title):
        dim = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 140))
        scr.blit(dim, (0, 0))
        r = self.panel_rect
        pygame.draw.rect(scr, COL_PANEL, r, border_radius=int(16 * self.s))
        pygame.draw.rect(scr, COL_BORDER, r, 1, border_radius=int(16 * self.s))
        draw_text(scr, title, int(20 * self.s), COL_TEXT, (r.left + int(14 * self.s), r.top + int(30 * self.s)), "ml")

    def _render_settings(self, scr):
        s = self.s
        self._panel_base(scr, "CORE PARAMETERS")
        for k, b in self.panel_buttons.items():
            b.draw(scr)
        clip = pygame.Rect(self.panel_rect.left, self.panel_rect.top + int(56 * s),
                           self.panel_rect.width, self.panel_rect.height - int(126 * s))
        scr.set_clip(clip)
        for w in self.panel_widgets:
            rr = w["rect"].copy()
            rr.y -= self.panel_scroll
            if w["kind"] == "stepper":
                val = self.edit[w["key"]]
                enabled = w["enabled"]
                lab_col = COL_TEXT if enabled else COL_MUTED
                draw_text(scr, w["label"], int(15 * s), lab_col, (rr.left + int(6 * s), rr.centery), "ml")
                vtxt = f"{val:g}"
                draw_text(scr, vtxt, int(16 * s), COL_BRAND_HI if enabled else COL_MUTED, (w["dec"].left - int(10 * s), rr.centery), "mr")
                for rect, sym in ((w["dec"], "-"), (w["inc"], "+")):
                    r2 = rect.move(0, -self.panel_scroll)
                    pygame.draw.rect(scr, COL_PANEL2 if enabled else COL_BG, r2, border_radius=10)
                    pygame.draw.rect(scr, COL_BORDER, r2, 1, border_radius=10)
                    draw_text(scr, sym, int(20 * s), COL_TEXT if enabled else COL_MUTED, r2.center, "mm")
            else:
                on = bool(self.edit[w["key"]])
                draw_text(scr, w["label"], int(15 * s), COL_TEXT, (rr.left + int(6 * s), rr.centery), "ml")
                draw_switch(scr, w["sw"].move(0, -self.panel_scroll), on)
        scr.set_clip(None)
        dt_txt = f"timestep auto: dt = {SimConfig(**{**self.config.__dict__, **self.edit}).auto_dt():.5f} yr"
        draw_text(scr, dt_txt, int(13 * s), COL_MUTED, (self.panel_rect.left + int(14 * s), self.panel_buttons['apply'].rect.top - int(12 * s)), "ml")

    def _render_help(self, scr):
        s = self.s
        self._panel_base(scr, "PHYSICS GUIDE")
        for k, b in self.panel_buttons.items():
            b.draw(scr)
        tw = next(w for w in self.panel_widgets if w["kind"] == "tabs")["rect"]
        tab_w = tw.width / len(HELP_PAGES)
        for i, (name, _) in enumerate(HELP_PAGES):
            r = pygame.Rect(tw.left + i * tab_w + 2, tw.top, tab_w - 4, tw.height)
            active = i == self.help_tab
            pygame.draw.rect(scr, COL_BRAND_HI if active else COL_PANEL2, r, border_radius=10)
            draw_text(scr, name, int(13 * s), COL_ON_BRAND if active else COL_TEXT2, r.center, "mm")
        area = pygame.Rect(self.panel_rect.left + int(16 * s), tw.bottom + int(10 * s),
                           self.panel_rect.width - int(32 * s), self.panel_buttons['close'].rect.top - tw.bottom - int(20 * s))
        key = (self.help_tab, area.width, int(15 * s))
        if key not in self._help_cache:
            lines = []
            for para in HELP_PAGES[self.help_tab][1]:
                lines.extend(wrap_text(para, int(15 * s), area.width - int(10 * s)))
                lines.append("")
            self._help_cache[key] = lines
        lines = self._help_cache[key]
        max_scroll = max(0, len(lines) * int(21 * s) - area.height)
        self.panel_scroll = min(self.panel_scroll, max_scroll)
        scr.set_clip(area)
        y = area.top - self.panel_scroll
        for ln in lines:
            if area.top - 20 < y < area.bottom:
                draw_text(scr, ln, int(15 * s), COL_TEXT2, (area.left, y), "tl")
            y += int(21 * s)
        scr.set_clip(None)

    def _render_complete(self, scr):
        s = self.s
        self._panel_base(scr, "RUN COMPLETE")
        sim, cfg = self.sim, self.config
        de, dl = sim.drift_pct()
        rad = sim.radii()
        rows = [
            f"Simulated time: {sim.t:.2f} yr   ({sim.steps} leapfrog steps)",
            f"Energy drift: {de:+.5f}%    Ang. momentum drift: {dl:+.5f}%",
            f"Radius range: {rad.min():.2f} - {rad.max():.2f} AU",
            f"Particles: {len(sim.pos)}   dt: {sim.dt:.5f} yr   seed: {sim.seed}",
        ]
        y = self.panel_rect.top + int(64 * s)
        for row in rows:
            draw_text(scr, row, int(15 * s), COL_TEXT2, (self.panel_rect.left + int(14 * s), y), "ml")
            y += int(30 * s)
        draw_text(scr, "Export the full orbit time series (original CSV schema) plus a summary table.",
                  int(13 * s), COL_MUTED, (self.panel_rect.left + int(14 * s), y + int(4 * s)), "ml")
        for b in self.panel_buttons.values():
            b.draw(scr)

    def _render_toasts(self, scr):
        s = self.s
        y = self.h - self.bar_h - int(44 * s)
        for text, color, exp in reversed(self.toasts):
            f = FONTS.get(int(15 * s))
            surf = f.render(text, True, color)
            w = surf.get_width() + int(28 * s)
            r = pygame.Rect((self.w - w) // 2, y - surf.get_height() // 2, w, int(34 * s))
            pygame.draw.rect(scr, COL_PANEL, r, border_radius=17)
            pygame.draw.rect(scr, mix(color, COL_PANEL, 0.35), r, 1, border_radius=17)
            scr.blit(surf, surf.get_rect(centerx=r.centerx, centery=r.centery))
            y -= int(42 * s)

    # ------------- main loop -------------
    def run(self, max_frames=None, fps=60):
        while not self.done:
            for e in pygame.event.get():
                self.handle_event(e)
            self.update()
            self.render()
            pygame.display.flip()
            self.frame += 1
            self.clock.tick(fps if fps else 0)
            if max_frames is not None and self.frame >= max_frames:
                break


# ------------------------------------------------------------
# 8. SELF TEST (no display needed):  python ZERO_CORE.py --selftest
# ------------------------------------------------------------

def selftest() -> int:
    print("=" * 55)
    print("ZERO CORE v", __version__, "- SELF TEST")
    print("=" * 55)
    cfg = SimConfig()
    sim = Simulation(cfg)
    for _ in range(4000):
        sim.step()
    de, dl = sim.drift_pct()
    ok = abs(de) < 0.5 and abs(dl) < 0.5
    print(f"[{'PASS' if ok else 'FAIL'}] energy drift {de:+.5f}%  ang.mom drift {dl:+.5f}%")
    traj, summ = export_run(sim)
    with open(traj) as f:
        header = f.readline().strip()
    exp = "time_years,particle_id,x_AU,y_AU,vx_AU_per_year,vy_AU_per_year,radius_AU"
    ok2 = header == exp and os.path.getsize(traj) > 1000
    print(f"[{'PASS' if ok2 else 'FAIL'}] CSV schema matches original core: {traj}")
    print(f"       summary CSV: {summ}")
    print("=" * 55)
    print("Status:", "SUCCESS" if (ok and ok2) else "FAILURE")
    return 0 if (ok and ok2) else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    App().run()


if __name__ == "__main__":
    main()
