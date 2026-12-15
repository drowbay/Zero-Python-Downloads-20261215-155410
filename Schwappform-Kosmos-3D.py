"""Schwappform Kosmos 3D | Python 3 und Pygame 2."""
import math
import random

import pygame


def build_mesh(rings=24, sectors=48):
    """Create a closed triangular surface with shared vertices."""
    points = [(0, 1, 0)]
    faces = []
    for i in range(1, rings):
        polar = math.pi * i / rings
        for j in range(sectors):
            azimuth = math.tau * j / sectors
            points.append((math.sin(polar) * math.cos(azimuth),
                           math.cos(polar),
                           math.sin(polar) * math.sin(azimuth)))
    south = len(points)
    points.append((0, -1, 0))

    def index(i, j):
        return 1 + (i - 1) * sectors + j % sectors

    for j in range(sectors):
        faces.append((0, index(1, j + 1), index(1, j)))
        for i in range(1, rings - 1):
            a, b = index(i, j), index(i, j + 1)
            c, d = index(i + 1, j), index(i + 1, j + 1)
            faces.extend(((a, b, c), (b, d, c)))
        faces.append((index(rings - 1, j), index(rings - 1, j + 1), south))
    return points, faces


def draw_shape(surface, viewport, mesh, time, age, yaw, pitch, sway):
    directions, faces = mesh
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    spread = 1 - math.exp(-age / 13)
    slow_spread = 1 - math.exp(-age / 25)
    scale = min(viewport.size) * .19
    vertices = []
    projected = []
    for x, y, z in directions:
        upper = math.exp(4 * (.8*x + .6*y - 1))
        lower = math.exp(3 * (-.6*x - .8*z - 1))
        back = math.exp(5 * (-.6*y + .8*z - 1))
        waves = .10*math.sin(4*x + 3*y - 2.2*time) + .07*math.cos(5*z - 2*y + 1.65*time)
        radius = (.78 + .19*x*y + .14*z + .09*(x*x - y*y)
                  + spread*(.28 + .93*upper)
                  + slow_spread*(.51*lower + .72*back) + sway*waves)
        bx = radius*x + .16*sway*y*math.sin(1.8*time + 2*y)
        by = radius*y
        bz = radius*z + .08*sway*y*math.cos(1.8*time)
        rx = cy*bx + sy*bz
        depth = cy*bz - sy*bx
        ry, rz = cp*by - sp*depth, sp*by + cp*depth
        vertices.append((rx, ry, rz))
        perspective = scale * 6 / (6 - rz)
        projected.append((round(viewport.centerx + rx*perspective),
                          round(viewport.centery - ry*perspective)))

    visible = []
    for i, j, k in faces:
        ax, ay, az = vertices[i]
        bx, by, bz = vertices[j]
        cx, cy, cz = vertices[k]
        ux, uy, uz = bx-ax, by-ay, bz-az
        vx, vy, vz = cx-ax, cy-ay, cz-az
        nx, ny, nz = uy*vz - uz*vy, uz*vx - ux*vz, ux*vy - uy*vx
        if -nx*ax - ny*ay + nz*(6-az) <= 0:
            continue
        light = max(0, (-.42*nx + .53*ny + .73*nz) / math.hypot(nx, ny, nz))
        gloss = light ** 16
        color = (round(16+44*light+135*gloss),
                 round(69+129*light+54*gloss),
                 round(91+78*light+71*gloss))
        visible.append((az+bz+cz, color, (projected[i], projected[j], projected[k])))
    visible.sort(key=lambda face: face[0])
    for _, color, triangle in visible:
        pygame.draw.polygon(surface, color, triangle)


# Friedmann background: https://arxiv.org/abs/astro-ph/9905116
# Local scene: dimensionless gravity and thin lens. Field and jets are illustrative.
OMEGA_M = .30
OMEGA_R = .00009
CURVATURE = (0.0, .15, -.15)
INITIAL_SCALE = .60


def expansion_rate(a, curvature, dark_energy):
    """H/H0 for the chosen expanding FLRW branch."""
    return math.sqrt(max(0, OMEGA_R/a**4 + OMEGA_M/a**3 + curvature/a**2 + dark_energy))


def expand(a, dt, curvature, dark_energy):
    """Midpoint integration in units of 1/H0."""
    half = a + .5*dt*a*expansion_rate(a, curvature, dark_energy)
    updated = a + dt*half*expansion_rate(half, curvature, dark_energy)
    # A closed matter-only model reaches a turnaround on this expanding branch.
    if curvature < 0 and dark_energy == 0:
        turnaround = (OMEGA_M + math.sqrt(OMEGA_M**2 - 4*curvature*OMEGA_R))/(-2*curvature)
        if half >= turnaround:
            return a if a >= turnaround else turnaround
        return min(updated, turnaround)
    return updated


def transverse_radius(radius, curvature):
    """Comoving transverse distance in units of the Hubble distance."""
    if curvature == 0:
        return radius
    root = math.sqrt(abs(curvature))
    transform = math.sinh if curvature > 0 else math.sin
    return transform(root*radius)/root


def lens_images(x, y, einstein_radius):
    """Point-mass thin lens: return angular offsets from the lens center."""
    if not einstein_radius:
        return [(x, y)]
    distance = math.hypot(x, y)
    if distance < .0001:
        return [(einstein_radius*math.cos(i*math.tau/40),
                 einstein_radius*math.sin(i*math.tau/40)) for i in range(40)]
    separation = math.hypot(distance, 2*einstein_radius)
    primary = (distance+separation)/(2*distance)
    secondary = -(einstein_radius/distance)**2/primary
    images = [(x*primary, y*primary)]
    if distance < 1.65*einstein_radius:
        images.append((x*secondary, y*secondary))
    return images


def camera(view, yaw, pitch):
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    scale = min(view.size)*.145

    def project(x, y, z, *, background=False):
        rx, depth = cy*x + sy*z, cy*z - sy*x
        ry, rz = cp*y - sp*depth, sp*y + cp*depth
        perspective = 1 if background else 12/(12-rz)
        return (round(view.centerx + rx*scale*perspective),
                round(view.centery - ry*scale*perspective))

    return project


def draw_cosmos(screen, view, galaxies, a, time, yaw, pitch, curvature, layers):
    project = camera(view, yaw, pitch)
    # Background markers are comoving. Their redshift is relative to the restart epoch.
    shifted = min(1, 1 - INITIAL_SCALE/a)
    color = (round(164+85*shifted), round(200-95*shifted), round(244-130*shifted))
    einstein_radius = min(view.size)*.12 if layers["gravity"] else 0
    for x, y, z, size, distance in galaxies:
        spread = min(4, a/INITIAL_SCALE) * transverse_radius(distance, curvature)/distance
        px, py = project(x*spread, y*spread, z*spread, background=True)
        if layers["light"]:
            images = lens_images(px-view.centerx, py-view.centery, einstein_radius)
            for dx, dy in images:
                pygame.draw.circle(screen, color,
                                   (round(view.centerx+dx), round(view.centery+dy)), size)
        else:
            pygame.draw.circle(screen, (76, 95, 115), (px, py), 1)

    if layers["field"]:
        # Dipole field lines in meridional planes: r = L sin²(theta).
        for i in range(6):
            azimuth = i*math.tau/6
            for size in (1.95, 2.70):
                line = []
                for j in range(51):
                    theta = .20 + (math.pi-.40)*j/50
                    radius = size*math.sin(theta)**2
                    rho = radius*math.sin(theta)
                    line.append(project(rho*math.cos(azimuth), radius*math.cos(theta),
                                        rho*math.sin(azimuth)))
                pygame.draw.aalines(screen, (55, 124, 149), False, line)

    if layers["jets"]:
        for sign in (-1, 1):
            for i in range(95):
                along = (time*.72 + i/95) % 1
                phase = i*2.4 + time*.9
                transverse = .06 + .24*along
                point = project(transverse*math.cos(phase), sign*(.65 + 2.20*along),
                                transverse*math.sin(phase))
                pygame.draw.circle(screen, (133, round(227-80*along), 255), point,
                                   2 if i % 5 == 0 else 1)

    # Circular test-particle orbits around a softened central mass.
    if layers["gravity"]:
        for i in range(88):
            radius = 1.10 + .62*(i % 19)/18
            omega = math.sqrt(2.7/(radius*radius+.12**2)**1.5)
            phase = i*2.39996 + time*omega
            point = project(radius*math.cos(phase), .08*math.sin(i), radius*math.sin(phase))
            pygame.draw.circle(screen, (245, 178+i%61, 108), point, 1 + (i%7 == 0))


def main():
    pygame.init()
    screen = pygame.display.set_mode((900, 680), pygame.RESIZABLE)
    pygame.display.set_caption("Schwappform – Kosmos 3D")
    clock = pygame.time.Clock()
    title_font = pygame.font.Font(None, 25)
    font = pygame.font.Font(None, 20)
    mesh = build_mesh(20, 42)
    rng = random.Random(19)
    galaxies = [(rng.uniform(-4.5, 4.5), rng.uniform(-3.8, 3.8),
                 rng.uniform(-2.6, 1.2), rng.choice((1, 1, 1, 2)),
                 rng.uniform(.1, 1.25)) for _ in range(325)]
    layers = dict.fromkeys(("gravity", "field", "light", "jets", "dark", "expansion"), True)
    curvature_index = 0
    a, time = INITIAL_SCALE, 0.0
    yaw, pitch = .2, -.3
    paused = dragging = False
    controls = (
        ("expansion", "Expansion", pygame.K_e), ("gravity", "Gravitation", pygame.K_g),
        ("curvature", "Krümmung", pygame.K_k), ("dark", "Dunkle Energie", pygame.K_d),
        ("field", "Magnetfeld", pygame.K_m), ("light", "Licht", pygame.K_l),
        ("jets", "Jets", pygame.K_j), ("pause", "Pause", pygame.K_SPACE),
        ("reset", "Neustart", pygame.K_r),
    )
    keys = {key: action for action, _, key in controls}
    try:
        while True:
            dt = min(clock.tick(30)/1000, .06)
            width, height = screen.get_size()
            columns = 3
            row_height = 34
            view = pygame.Rect(0, 50, width, max(1, height-50-3*row_height))
            buttons = []
            for i, (action, label, _) in enumerate(controls):
                row, col = divmod(i, columns)
                left = width*col//columns
                right = width*(col+1)//columns
                rect = pygame.Rect(left+3, height-(3-row)*row_height,
                                   max(1, right-left-6), row_height-4)
                buttons.append((action, label, rect))

            actions = []
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return
                    actions.append(keys.get(event.key))
                # SDL supplies mouse events for a single Android touch by default.
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    actions.extend(action for action, _, rect in buttons if rect.collidepoint(event.pos))
                    dragging = view.collidepoint(event.pos)
                if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    dragging = False
                if event.type == pygame.MOUSEMOTION and dragging:
                    yaw += event.rel[0]*.010
                    pitch = max(-1.35, min(1.35, pitch+event.rel[1]*.010))

            for action in actions:
                if action in layers:
                    layers[action] = not layers[action]
                elif action == "curvature":
                    curvature_index = (curvature_index+1) % len(CURVATURE)
                elif action == "pause":
                    paused = not paused
                elif action == "reset":
                    a, time = INITIAL_SCALE, 0.0
                    yaw, pitch = .2, -.3
                    paused = False

            curvature = CURVATURE[curvature_index]
            dark_energy = 1 - OMEGA_M - OMEGA_R - curvature if layers["dark"] else 0
            if not paused:
                time += dt
                if not dragging:
                    yaw += dt*.12
                # Display stops at a=2.4 so that the galaxies stay in the field of view.
                if layers["expansion"] and a < 2.4:
                    a = min(2.4, expand(a, dt*.11, curvature, dark_energy))

            screen.fill((9, 15, 32))
            screen.set_clip(view)
            draw_cosmos(screen, view, galaxies, a, time, yaw, pitch, curvature, layers)
            # The local core deforms on its own scale, independent of the FLRW background.
            core = pygame.Rect(0, 0, round(min(view.size)*.38), round(min(view.size)*.38))
            core.center = view.center
            draw_shape(screen, core, mesh, time, time*.45, yaw, pitch, 1)
            screen.set_clip(None)

            title = "Schwappform | Kosmos 3D"
            redshift = a/INITIAL_SCALE - 1
            status = f"a = {a:.2f}   z seit Start = {redshift:.2f}   H/H0 = {expansion_rate(a, curvature, dark_energy):.2f}"
            if a >= 2.4:
                status = f"a = {a:.2f}   z = {redshift:.2f}   Zeitfenster beendet"
            for text, y, color, face in ((title, 4, (235, 247, 255), title_font),
                                         (status, 28, (174, 195, 213), font)):
                screen.blit(face.render(text, True, color), (8, y))
            for action, label, rect in buttons:
                enabled = layers.get(action, False)
                if action == "curvature":
                    label = ("Flach", "Negativ gekrümmt", "Positiv gekrümmt")[curvature_index]
                if action == "pause" and paused:
                    label = "Weiter"
                pygame.draw.rect(screen, (32, 72, 85) if enabled else (28, 40, 61),
                                 rect, border_radius=5)
                rendered = font.render(label, True, (231, 242, 248))
                screen.blit(rendered, rendered.get_rect(center=rect.center))
            pygame.display.flip()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
