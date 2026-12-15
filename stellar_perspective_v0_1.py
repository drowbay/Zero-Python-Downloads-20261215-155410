#!/usr/bin/env python3
"""Stellar Perspective v0.1 — illustrative Orion belt 3D viewer.
Requires: ursina (pip install ursina)
Coordinates are approximate illustrative values, not astrometric catalog positions.
"""
from ursina import Ursina, Entity, Text, Vec3, color, camera, held_keys, time, window, application
from math import sin, cos, radians

app = Ursina()
window.title = 'Stellar Perspective v0.1 | Orion'
window.color = color.rgb(3, 5, 15)
window.borderless = False

# X/Y represent approximate apparent placement; Z approximates distance in light-years.
# This is an educational sketch, NOT a calibrated 3D reconstruction.
STARS = {
    'Mintaka': (-35, 10, 1200),
    'Alnilam': (0, 0, 2000),
    'Alnitak': (35, -12, 1250),
}
SCALE = 0.06
objects = {}
for name, coords in STARS.items():
    pos = Vec3(*(v * SCALE for v in coords))
    sphere = Entity(model='sphere', color=color.azure, scale=2.3, position=pos)
    label = Text(text=name, parent=sphere, y=1.5, x=-0.4, scale=5, billboard=True)
    objects[name] = sphere

# Camera starts near the observer (Earth at origin), looking toward the belt.
camera.position = (0, 0, -15)
camera.rotation = (0, 0, 0)
camera.fov = 70
info = Text(text='WASD: bewegen | Q/E: hoch/runter | Pfeile: drehen | 1: Erde | 2: Mintaka | ESC: Ende',
            position=(-0.85, 0.45), scale=0.8, background=True)
status = Text(text='Perspektive: Erde (schematisch)', position=(-0.85, 0.39), scale=0.9)

speed = 28
turn_speed = 70

def input(key):
    if key == '1':
        camera.position = (0, 0, -15)
        camera.rotation = (0, 0, 0)
        status.text = 'Perspektive: Erde (schematisch)'
    elif key == '2':
        camera.position = objects['Mintaka'].position + Vec3(0, 0, 12)
        camera.rotation = (0, 0, 0)
        status.text = 'Perspektive: nahe Mintaka (schematisch)'
    elif key == 'escape':
        application.quit()

def update():
    dt = time.dt
    camera.rotation_y += (held_keys['right arrow'] - held_keys['left arrow']) * turn_speed * dt
    camera.rotation_x += (held_keys['down arrow'] - held_keys['up arrow']) * turn_speed * dt
    camera.rotation_x = max(-89, min(89, camera.rotation_x))
    movement = (camera.forward * (held_keys['w'] - held_keys['s'])
                + camera.right * (held_keys['d'] - held_keys['a'])
                + camera.up * (held_keys['e'] - held_keys['q']))
    camera.position += movement * speed * dt

app.run()
