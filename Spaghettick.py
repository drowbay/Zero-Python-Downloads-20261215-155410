"""Spaghettick — eine Testuhr im freien Fall. Python 3, ohne Zusatzpakete."""

from math import pi, sqrt

# Einheiten: Horizont-Radius r_s = 1 und Lichtgeschwindigkeit c = 1.
START_RADIUS = 2.0
STOP_RADIUS = 0.2
OMEGA_X = 25.0


def proper_time_at(radius):
    """Eigenzeit seit dem Start für radialen Fall mit Ruheenergie aus dem Unendlichen."""
    return (2.0 / 3.0) * (START_RADIUS**1.5 - radius**1.5)


def radius_at(proper_time):
    return (START_RADIUS**1.5 - 1.5 * proper_time)**(2.0 / 3.0)


def cloud_at(radius):
    """Exakte lineare Gezeitenlösung für eine anfangs lokal ruhende Nachbarwolke."""
    q = radius / START_RADIUS
    # Aus der geodätischen Abweichung in einem mitfallenden orthonormalen System:
    # radial: L'' = L/r³. Quer: L'' = -L/(2r³).
    # Jede Anfangslänge ist 1, jede anfängliche relative Geschwindigkeit ist 0.
    radial = q**2 / 5.0 + 4.0 / (5.0 * sqrt(q))
    transverse = 2.0 * sqrt(q) - q
    volume = radial * transverse**2  # Es gibt zwei gleichwertige Querrichtungen.
    curvature = 12.0 / radius**6     # Kretschmann-Skalar in Einheiten r_s^-4.
    return radial, transverse, volume, curvature


def main():
    stop_time = proper_time_at(STOP_RADIUS)
    horizon_time = proper_time_at(1.0)
    events = [(0.0, "Start"), (horizon_time, "Horizont"), (stop_time, "Stopp")]
    # Testoszillator X = cos(OMEGA_X * tau). Tick 0 ist der erste
    # abwärts gerichtete Nulldurchgang. Jeder weitere Tick ist ein voller Zyklus.
    tick = 0
    while True:
        tick_time = (pi / 2.0 + 2.0 * pi * tick) / OMEGA_X
        if tick_time > stop_time:
            break
        events.append((tick_time, f"Tick {tick}"))
        tick += 1

    print("SPAGHETTICK — X-Uhr im freien Fall")
    print("tau = Eigenzeit in r_s/c. Radius in r_s. Längen und Volumen relativ zum Start.")
    print("Festes Schwarzschild-Loch. X tickt als Testuhr mit konstanter Eigenfrequenz.")
    print("Ereignis     tau       r     längs     quer    Volumen          K")
    for time, label in sorted(events):
        radius = radius_at(time)
        radial, transverse, volume, curvature = cloud_at(radius)
        print(f"{label:9s} {time:7.4f} {radius:7.4f} {radial:8.4f} "
              f"{transverse:8.4f} {volume:9.4f} {curvature:10.3g}")


if __name__ == "__main__":
    main()
