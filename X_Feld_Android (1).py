"""X-Feld-Modell für Python 3, Pydroid 3 und Termux.
Start: python X_Feld_Android.py
Alle Größen sind dimensionslos. Parameter direkt unten ändern.
"""

import csv
import math
from pathlib import Path
from tempfile import gettempdir

# Magnetisches Profil und Gewichtung entlang W
B0 = 1.0
B_LOKAL = 1.0
BREITE_B = 1.5
REICHWEITE_W = 1.0
KAPPA_LOKAL = 20.0
KAPPA_W = -18.0

# Optionaler phänomenologischer QCD-Beitrag zu r.
# Die beiden Kanäle sind Modellparameter ohne QCD-Kalibrierung.
KAPPA_QUARK = 0.0
KAPPA_GLUON = 0.0

# V(X) = V0 + r*X²/2 + LAMBDA*X⁴/4, mit gleichem V0 in allen Läufen.
R_OHNE_FELD = -100.0
LAMBDA = 100_000.0
V0 = 0.04
RHO_MATERIE_START = 0.02
X_START = 0.032
V_START = 0.0
DAUER = 4.0
DT = 0.002
CSV_NAME = "X_Feld_Ergebnisse.csv"


def mittelwert_b_quadrat():
    """Integral über W > 0. Die andere Seite trägt wegen Symmetrie gleich viel bei."""
    # B(W) = B_LOKAL exp(-|W| / BREITE_B).
    # Gewicht exp(-|W| / REICHWEITE_W), normiert über beide Seiten.
    # Der einzelne Punkt W=0 trägt zum kontinuierlichen Integral nichts bei.
    return (B_LOKAL / B0) ** 2 / (1 + 2 * REICHWEITE_W / BREITE_B)


def gravitation(x, v, a, r):
    kinetic = v * v / 2
    potential = V0 + r * x * x / 2 + LAMBDA * x**4 / 4
    rho_x = kinetic + potential
    p_x = kinetic - potential
    rho_total = rho_x + RHO_MATERIE_START / a**3
    if not math.isfinite(rho_total) or rho_total <= 0:
        raise ValueError("Die Gesamtdichte muss auf dem expandierenden Zweig positiv sein.")
    # Flaches FLRW-Modell in Einheiten mit 8πG/3 = 1.
    hubble = math.sqrt(rho_total)
    acceleration = -(rho_total + 3 * p_x) / 2
    return hubble, acceleration, rho_x, p_x


def ableitung(zustand, r):
    x, v, a = zustand
    hubble, _, _, _ = gravitation(x, v, a, r)
    return v, -3 * hubble * v - r * x - LAMBDA * x**3, a * hubble


def rk4(zustand, r, dt):
    k1 = ableitung(zustand, r)
    k2 = ableitung(tuple(y + dt * k / 2 for y, k in zip(zustand, k1)), r)
    k3 = ableitung(tuple(y + dt * k / 2 for y, k in zip(zustand, k2)), r)
    k4 = ableitung(tuple(y + dt * k for y, k in zip(zustand, k3)), r)
    return tuple(
        y + dt * (a + 2 * b + 2 * c + d) / 6
        for y, a, b, c, d in zip(zustand, k1, k2, k3, k4)
    )


def simulation(writer, name, lokal, schichten, qcd):
    r = R_OHNE_FELD + lokal + schichten + qcd
    minimum = math.sqrt(max(0.0, -r / LAMBDA))
    rho_vakuum = V0 - min(0.0, r)**2 / (4 * LAMBDA)
    masse = math.sqrt(r + 3 * LAMBDA * minimum**2)
    if masse * DT > 0.1:
        raise ValueError("DT verkleinern, um die X-Schwingungen aufzulösen.")

    zustand = (X_START, V_START, 1.0)
    schritte = math.ceil(DAUER / DT)
    dt = DAUER / schritte
    # Mittelwert über volle Zyklen zwischen aufsteigenden Durchgängen
    # durch das jeweilige Minimum. Beide symmetrischen Mulden sind erlaubt.
    summen = [0.0, 0.0]
    start_integral = None
    end_integral = None
    letztes_sample = None
    zyklen = 0
    for index in range(schritte + 1):
        t = index * dt
        x, v, a = zustand
        hubble, acceleration, rho_x, p_x = gravitation(x, v, a, r)
        rho_osc = rho_x - rho_vakuum
        p_osc = p_x + rho_vakuum
        writer.writerow([
            name, t, lokal, schichten, qcd, r, minimum, x, v, a, hubble,
            acceleration, rho_x, p_x, rho_vakuum, rho_osc, p_osc, masse / hubble,
        ])
        # Oberhalb der Barriere überspringt X ggf. beide Minima.
        # In diesem Bereich ist die Näherung einer einzelnen Mulde ungeeignet.
        in_mulde = r >= 0 or rho_x < V0
        sample = (rho_osc, p_osc)
        if letztes_sample is not None and in_mulde and vorher_in_mulde:
            schritt_integral = [
                dt * (alt + neu) / 2 for alt, neu in zip(letztes_sample, sample)
            ]
            ziel = -minimum if x < 0 else minimum
            if vorher_x < ziel <= x:
                anteil = (ziel - vorher_x) / (x - vorher_x)
                durchgang = tuple(
                    summe + dt * anteil * (alt + anteil * (neu - alt) / 2)
                    for summe, alt, neu in zip(summen, letztes_sample, sample)
                )
                if start_integral is None:
                    start_integral = durchgang
                else:
                    end_integral = durchgang
                    zyklen += 1
            summen = [s + ds for s, ds in zip(summen, schritt_integral)]
        letztes_sample = sample
        vorher_x = x
        vorher_in_mulde = in_mulde
        if index < schritte:
            zustand = rk4(zustand, r, dt)

    print(f"\n{name} | Δr = {r - R_OHNE_FELD:+.4f} | |X_min| = {minimum:.6f}")
    print(f"  ρ_Vakuum = {rho_vakuum:.6f} | a_Ende = {a:.4f} | (ä/a)_Ende = {acceleration:+.6f}")
    if end_integral is not None and end_integral[0] > start_integral[0]:
        w_osc = (end_integral[1] - start_integral[1]) / (
            end_integral[0] - start_integral[0]
        )
        print(f"  ⟨p_osc⟩/⟨ρ_osc⟩ = {w_osc:+.4f} über {zyklen} volle Zyklen")
    else:
        print("  Kein vollständiger Schwingungszyklus für die Druckauswertung.")
    print(f"  m_eff/H am Ende = {masse / hubble:.1f}")


def main():
    if min(B0, BREITE_B, REICHWEITE_W, LAMBDA, DT, DAUER) <= 0:
        raise ValueError("Referenzfeld, Breiten, LAMBDA, DT und DAUER müssen positiv sein.")
    b_lokal = (B_LOKAL / B0) ** 2
    b_w = mittelwert_b_quadrat()
    lokal = KAPPA_LOKAL * b_lokal
    schichten = KAPPA_W * b_w
    # Derselbe optionale Zusatz in allen Läufen, damit die beiden
    # magnetischen Beiträge direkt vergleichbar bleiben.
    qcd = KAPPA_QUARK * b_lokal + KAPPA_GLUON * b_w
    faelle = [
        ("Nur lokal", lokal, 0.0),
        ("Nur W-Schichten", 0.0, schichten),
        ("Lokal + W-Schichten", lokal, schichten),
    ]

    skriptdatei = globals().get("__file__")
    try:
        ordner = Path(skriptdatei).resolve().parent if skriptdatei else Path.cwd()
        pfad = ordner / CSV_NAME
        datei = pfad.open("w", encoding="utf-8-sig", newline="")
    except OSError:
        pfad = Path(gettempdir()) / CSV_NAME
        datei = pfad.open("w", encoding="utf-8-sig", newline="")

    print(f"X-Feld | Δr_lokal = {lokal:+.4f} | Δr_W = {schichten:+.4f} | Δr_QCD = {qcd:+.4f}")
    with datei:
        writer = csv.writer(datei, delimiter=";")
        writer.writerow([
            "Fall", "t", "delta_r_lokal", "delta_r_W", "delta_r_QCD", "r",
            "X_min_Betrag", "X", "dX_dt", "a", "H", "a_ddot_div_a",
            "rho_X", "p_X", "rho_Vakuum", "rho_Oszillation", "p_Oszillation",
            "m_eff_div_H",
        ])
        for name, lokal_aktiv, schichten_aktiv in faelle:
            simulation(writer, name, lokal_aktiv, schichten_aktiv, qcd)
    print(f"\nCSV: {pfad}")


if __name__ == "__main__":
    main()
