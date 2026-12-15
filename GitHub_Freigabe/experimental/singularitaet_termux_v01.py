#!/usr/bin/env python3
"""Experimentelles A/B-Raumzeitmodell; keine physikalische Teleportation."""
import math

R = 6371.0  # mittlerer Erdradius in km
A = (51.5074, -0.1278)  # London
B = (31.2304, 121.4737)  # Shanghai

def xyz(lat, lon):
    p, l = math.radians(lat), math.radians(lon)
    return (R*math.cos(p)*math.cos(l), R*math.cos(p)*math.sin(l), R*math.sin(p))

def distance(a, b):
    p1, p2 = map(math.radians, (a[0], b[0]))
    dp, dl = math.radians(b[0]-a[0]), math.radians(b[1]-a[1])
    h = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(min(1, math.sqrt(h)))

def run():
    print('\n=== ZEROCORE | SINGULARITAET A/B v0.1 ===')
    for name, point in [('A London', A), ('B Shanghai', B)]:
        x,y,z = xyz(*point)
        print(f'{name}: lat={point[0]:.4f}, lon={point[1]:.4f}')
        print(f'  X={x:,.2f} km  Y={y:,.2f} km  Z={z:,.2f} km')
    d = distance(A,B)
    print(f'\nOberflaechendistanz: {d:,.2f} km')
    print('Annahme: A und B sind hypothetische Portale; Innengeometrie unbekannt.')
    try:
        dt = float(input('Aussenzeit des Uebergangs in Sekunden [1]: ') or '1')
        factor = float(input('Eigenzeitfaktor (z.B. 0.5) [0.5]: ') or '0.5')
        jump = float(input('Hypothetischer Zeitsprung in Sekunden [0]: ') or '0')
        if not all(map(math.isfinite, (dt, factor, jump))) or dt < 0 or factor < 0:
            raise ValueError('Ungueltige Parameter')
    except ValueError:
        print('Bitte gueltige Zahlen eingeben (Zeit und Faktor >= 0).')
        return
    own = dt*factor
    print('\n--- Ergebnis (Modellannahmen) ---')
    print(f'Aussenzeit: {dt:.3f} s')
    print(f'Eigenzeit des Wesens: {own:.3f} s')
    print(f'Ankunftszeit relativ zum Start: {dt+jump:.3f} s')
    print(f'Differenz Eigenzeit zu Aussenzeit: {own-dt:+.3f} s')
    print('A -> [unbekannte Uebergangszone] -> B')
    print('ACHTUNG: Zeitfaktor und Zeitsprung sind frei gewaehlt,')
    print('nicht aus Einsteins Feldgleichungen hergeleitet.')

if __name__ == '__main__':
    run()
