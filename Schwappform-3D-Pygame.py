"""Schwappform 3D. Start: python Schwappform-3D-Pygame.py"""
import math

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


def main():
    pygame.init()
    screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
    pygame.display.set_caption("Schwappform 3D")
    clock = pygame.time.Clock()
    mesh = build_mesh()
    font = pygame.font.Font(None, 22)
    time = age = 0.0
    yaw, pitch = .25, -.22
    growth, sway = True, True
    paused = dragging = False
    finger = None
    keys = {pygame.K_g: "growth", pygame.K_s: "sway",
            pygame.K_SPACE: "pause", pygame.K_r: "reset"}

    try:
        while True:
            dt = min(clock.tick(30) / 1000, .05)
            width, height = screen.get_size()
            labels = [("growth", f"Wachstum {'an' if growth else 'aus'} [G]"),
                      ("sway", f"Schwappen {'an' if sway else 'aus'} [S]"),
                      ("pause", "Weiter [Leertaste]" if paused else "Pause [Leertaste]"),
                      ("reset", "Neustart [R]")]
            columns = 4 if width >= 700 else 2
            rows = 4 // columns
            bar_height = 44 * rows
            cell_width = width / columns
            buttons = []
            for index, (action, label) in enumerate(labels):
                row, column = divmod(index, columns)
                rect = pygame.Rect(round(column*cell_width)+3, height-bar_height+row*44,
                                   max(1, round(cell_width)-6), 40)
                buttons.append((action, label, rect))
            viewport = pygame.Rect(0, 0, width, max(1, height-bar_height))
            actions = []
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return
                    actions.append(keys.get(event.key))
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not event.touch:
                    actions.extend(action for action, _, rect in buttons if rect.collidepoint(event.pos))
                    dragging = viewport.collidepoint(event.pos)
                if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and not event.touch:
                    dragging = False
                if event.type == pygame.MOUSEMOTION and dragging and not event.touch:
                    yaw += event.rel[0] * .012
                    pitch += event.rel[1] * .012
                if event.type == pygame.FINGERDOWN and finger is None:
                    pos = (event.x*width, event.y*height)
                    actions.extend(action for action, _, rect in buttons if rect.collidepoint(pos))
                    if viewport.collidepoint(pos):
                        finger = event.finger_id
                if event.type == pygame.FINGERMOTION and event.finger_id == finger:
                    yaw += event.dx * width * .012
                    pitch += event.dy * height * .012
                if event.type == pygame.FINGERUP and event.finger_id == finger:
                    finger = None

            for action in actions:
                if action == "growth":
                    growth = not growth
                elif action == "sway":
                    sway = not sway
                elif action == "pause":
                    paused = not paused
                elif action == "reset":
                    time = age = 0.0
                    yaw, pitch = .25, -.22
                    growth = sway = True
                    paused = False

            if not paused:
                time += dt
                if growth:
                    age += dt
                if not dragging and finger is None:
                    yaw += dt * .31

            screen.fill((11, 20, 32))
            screen.set_clip(viewport)
            draw_shape(screen, viewport, mesh, time, age, yaw, pitch, sway)
            screen.set_clip(None)
            for _, label, rect in buttons:
                pygame.draw.rect(screen, (32, 59, 68), rect, border_radius=7)
                text = font.render(label, True, (237, 248, 245))
                screen.blit(text, text.get_rect(center=rect.center))
            pygame.display.flip()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
