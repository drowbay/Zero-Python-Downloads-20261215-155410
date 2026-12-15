#!/usr/bin/env python3
# ============================================================
# ZERO CORE COSMIC ORIGIN v0.5 GUI
# Newtonian gravitational particle-disk simulation
# Original v0.4 PI model + live Pygame visualization
# ============================================================

import math
import random
import csv
from pathlib import Path

try:
    import pygame
except ImportError:
    raise SystemExit(
        "Pygame fehlt. Installiere es mit:\n"
        "  python -m pip install pygame"
    )

# ----------------------- PHYSICS -------------------------------
G = 4.0 * math.pi**2            # AU^3 / (solar mass * year^2)
STAR_MASS = 1.0                  # Solar masses
PARTICLE_COUNT = 300
INNER_RADIUS = 0.8                # AU
OUTER_RADIUS = 2.5                # AU
TIME_STEP = 0.002                 # Years
OUTPUT_INTERVAL = 20
RANDOM_SEED = 42

# ----------------------- GUI -----------------------------------
WIDTH, HEIGHT = 1100, 760
FPS = 60
BG = (7, 10, 22)
PANEL = (16, 22, 40)
WHITE = (226, 235, 250)
MUTED = (140, 157, 182)
CYAN = (95, 225, 245)
GOLD = (255, 204, 95)
BLUE = (115, 170, 255)
GREEN = (112, 230, 165)
ORANGE = (255, 155, 100)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("ZERO CORE • Cosmic Origin v0.5 GUI")
clock = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 18)
small_font = pygame.font.SysFont("consolas", 14)
title_font = pygame.font.SysFont("consolas", 26, bold=True)

# Drawing scale: simulation AU -> pixels
CENTER = (WIDTH // 2, HEIGHT // 2 + 30)
SCALE = 155


def init_particles(seed=RANDOM_SEED, count=PARTICLE_COUNT):
    rng = random.Random(seed)
    result = []
    for _ in range(count):
        radius = rng.uniform(INNER_RADIUS, OUTER_RADIUS)
        angle = rng.uniform(0, 2 * math.pi)
        x, y = radius * math.cos(angle), radius * math.sin(angle)
        velocity = math.sqrt(G * STAR_MASS / radius)
        vx, vy = -velocity * math.sin(angle), velocity * math.cos(angle)
        result.append({
            "x": x, "y": y, "vx": vx, "vy": vy,
            "trail": []
        })
    return result


def acceleration(x, y):
    r2 = x*x + y*y
    r = math.sqrt(max(r2, 1e-12))
    factor = -G * STAR_MASS / (r2 * r + 1e-12)
    return factor*x, factor*y


def total_energy(particles):
    energy = 0.0
    for p in particles:
        r = math.hypot(p["x"], p["y"])
        v2 = p["vx"]**2 + p["vy"]**2
        energy += 0.5*v2 - G*STAR_MASS/max(r, 1e-12)
    return energy


def advance(particles, dt):
    # Leapfrog (kick-drift-kick), matching the original model
    for p in particles:
        ax, ay = acceleration(p["x"], p["y"])
        p["vx"] += 0.5 * dt * ax
        p["vy"] += 0.5 * dt * ay

    for p in particles:
        p["x"] += dt * p["vx"]
        p["y"] += dt * p["vy"]

    for p in particles:
        ax, ay = acceleration(p["x"], p["y"])
        p["vx"] += 0.5 * dt * ax
        p["vy"] += 0.5 * dt * ay


def screen_pos(p):
    return int(CENTER[0] + p["x"] * SCALE), int(CENTER[1] - p["y"] * SCALE)


def draw_text(surface, text, x, y, color=WHITE, fnt=font):
    surface.blit(fnt.render(text, True, color), (x, y))


def draw_button(surface, rect, label, active=False):
    color = (37, 54, 82) if active else (25, 34, 55)
    pygame.draw.rect(surface, color, rect, border_radius=8)
    pygame.draw.rect(surface, (66, 95, 132), rect, 1, border_radius=8)
    txt = font.render(label, True, WHITE)
    surface.blit(txt, txt.get_rect(center=rect.center))


def export_csv(particles, sim_time, filename="zero_core_cosmic_orbits_gui.csv"):
    path = Path(filename)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["time_years", "particle_id", "x_AU", "y_AU",
                         "vx_AU_per_year", "vy_AU_per_year", "radius_AU"])
        for i, p in enumerate(particles):
            writer.writerow([sim_time, i, p["x"], p["y"], p["vx"], p["vy"],
                             math.hypot(p["x"], p["y"])])
    return path.resolve()


def main():
    particles = init_particles()
    initial_energy = total_energy(particles)
    sim_time = 0.0
    paused = False
    speed_multiplier = 1.0
    show_trails = True
    show_orbits = True
    running = True
    status_message = "SPACE pause | R reset | +/- speed | T trails | O orbit rings | E export"
    status_until = 0
    steps_per_frame = 5

    # UI hitboxes
    btn_pause = pygame.Rect(22, 18, 112, 38)
    btn_reset = pygame.Rect(144, 18, 100, 38)
    btn_slower = pygame.Rect(254, 18, 48, 38)
    btn_faster = pygame.Rect(310, 18, 48, 38)
    btn_trails = pygame.Rect(368, 18, 112, 38)
    btn_orbits = pygame.Rect(490, 18, 112, 38)
    btn_export = pygame.Rect(612, 18, 112, 38)

    while running:
        clock.tick(FPS)
        now = pygame.time.get_ticks()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_r:
                    particles = init_particles()
                    sim_time = 0.0
                    initial_energy = total_energy(particles)
                    status_message = "Simulation zurückgesetzt."
                    status_until = now + 2200
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                    speed_multiplier = min(speed_multiplier * 2, 64)
                elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    speed_multiplier = max(speed_multiplier / 2, 0.125)
                elif event.key == pygame.K_t:
                    show_trails = not show_trails
                elif event.key == pygame.K_o:
                    show_orbits = not show_orbits
                elif event.key == pygame.K_e:
                    path = export_csv(particles, sim_time)
                    status_message = f"CSV gespeichert: {path.name}"
                    status_until = now + 3500

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if btn_pause.collidepoint(event.pos):
                    paused = not paused
                elif btn_reset.collidepoint(event.pos):
                    particles = init_particles()
                    sim_time = 0.0
                    initial_energy = total_energy(particles)
                    status_message = "Simulation zurückgesetzt."
                    status_until = now + 2200
                elif btn_slower.collidepoint(event.pos):
                    speed_multiplier = max(speed_multiplier / 2, 0.125)
                elif btn_faster.collidepoint(event.pos):
                    speed_multiplier = min(speed_multiplier * 2, 64)
                elif btn_trails.collidepoint(event.pos):
                    show_trails = not show_trails
                elif btn_orbits.collidepoint(event.pos):
                    show_orbits = not show_orbits
                elif btn_export.collidepoint(event.pos):
                    path = export_csv(particles, sim_time)
                    status_message = f"CSV gespeichert: {path.name}"
                    status_until = now + 3500

        if not paused:
            for _ in range(steps_per_frame):
                advance(particles, TIME_STEP * speed_multiplier)
                sim_time += TIME_STEP * speed_multiplier
                if show_trails:
                    for p in particles:
                        p["trail"].append((p["x"], p["y"]))
                        if len(p["trail"]) > 55:
                            p["trail"].pop(0)
                else:
                    for p in particles:
                        p["trail"].clear()

        # Background and GUI
        screen.fill(BG)
        # subtle stars
        random.seed(123)
        for _ in range(85):
            sx, sy = random.randrange(WIDTH), random.randrange(HEIGHT)
            pygame.draw.circle(screen, (23, 30, 50), (sx, sy), 1)

        pygame.draw.rect(screen, PANEL, (0, 0, WIDTH, 76))
        draw_button(screen, btn_pause, "▶  START" if paused else "Ⅱ  PAUSE", paused)
        draw_button(screen, btn_reset, "↻ RESET")
        draw_button(screen, btn_slower, "−")
        draw_button(screen, btn_faster, "+")
        draw_button(screen, btn_trails, "TRAILS", show_trails)
        draw_button(screen, btn_orbits, "ORBIT RINGS", show_orbits)
        draw_button(screen, btn_export, "EXPORT CSV")

        # Orbital reference rings
        if show_orbits:
            for r in (INNER_RADIUS, 1.0, 1.5, 2.0, OUTER_RADIUS):
                pygame.draw.circle(screen, (30, 43, 68), CENTER, int(r*SCALE), 1)
            draw_text(screen, "1 AU", CENTER[0] + SCALE + 5, CENTER[1] - 8, MUTED, small_font)

        # Particle trails
        if show_trails:
            for p in particles:
                if len(p["trail"]) > 2:
                    points = [(int(CENTER[0] + x*SCALE), int(CENTER[1] - y*SCALE))
                              for x, y in p["trail"]]
                    pygame.draw.lines(screen, (24, 62, 91), False, points, 1)

        # Particles
        for p in particles:
            pos = screen_pos(p)
            if 0 <= pos[0] < WIDTH and 0 <= pos[1] < HEIGHT:
                pygame.draw.circle(screen, CYAN, pos, 2)

        # Star glow + central star
        pygame.draw.circle(screen, (65, 40, 18), CENTER, 22)
        pygame.draw.circle(screen, GOLD, CENTER, 10)
        pygame.draw.circle(screen, (255, 238, 185), CENTER, 4)

        # Info panel
        panel_rect = pygame.Rect(18, HEIGHT - 126, 360, 108)
        pygame.draw.rect(screen, PANEL, panel_rect, border_radius=10)
        pygame.draw.rect(screen, (39, 55, 82), panel_rect, 1, border_radius=10)
        energy = total_energy(particles)
        error = ((energy - initial_energy) / abs(initial_energy) * 100
                 if abs(initial_energy) > 1e-12 else 0.0)
        draw_text(screen, "ZERO CORE • COSMIC ORIGIN v0.5", 32, HEIGHT-112, CYAN, small_font)
        draw_text(screen, f"Particles: {len(particles)}", 32, HEIGHT-88)
        draw_text(screen, f"Simulation time: {sim_time:.3f} years", 32, HEIGHT-64)
        draw_text(screen, f"Energy deviation: {error:+.6f}%", 32, HEIGHT-40,
                  GREEN if abs(error) < 0.05 else ORANGE)

        # Status + model description
        draw_text(screen, f"Speed: x{speed_multiplier:g}", WIDTH-180, 96, WHITE)
        draw_text(screen, "MODEL: Newtonian gravity • fixed central star • test particles",
                  20, 94, MUTED, small_font)
        if paused:
            draw_text(screen, "PAUSED", WIDTH//2-45, 105, GOLD, title_font)
        if now < status_until:
            draw_text(screen, status_message, 20, HEIGHT-150, GREEN, small_font)
        else:
            draw_text(screen, "SPACE pause | R reset | +/- speed | T trails | O rings | E export",
                      20, HEIGHT-150, MUTED, small_font)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
