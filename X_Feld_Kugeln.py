"""X-Feld-Modell für Python 3, Pydroid 3 und Termux.
Start: python X_Feld_Android.py
Alle Größen sind dimensionslos. Parameter direkt unten ändern.
"""

import csv
import json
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
    return pfad


HTML_VORLAGE = r'''<!doctype html>
<html lang="de">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>X-Feld · Simulation</title>
<style>
:root{color-scheme:dark;font:16px system-ui,sans-serif;background:#0e1421;color:#edf3fc}
*{box-sizing:border-box}body{margin:0}main{max-width:960px;margin:auto;padding:clamp(16px,4vw,38px)}
h1{font-size:clamp(28px,6vw,46px);margin:0 0 6px}h2{font-size:18px;margin:0 0 5px}
p{margin:0;color:#bac8dc;line-height:1.5}section{background:#151e2e;border:1px solid #2d3c54;border-radius:16px;padding:16px;margin-top:16px}
.controls,.actions,.legend{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px}
.controls{justify-content:space-between}.timeline{display:block;width:100%;margin:15px 0 4px;accent-color:#79e4cd}
button,select{font:inherit;background:#233249;color:#edf3fc;border:1px solid #526683;border-radius:8px;min-height:42px;padding:6px 12px}
#play{background:#79e4cd;color:#102622;border-color:#79e4cd;font-weight:700}
.legend{list-style:none;padding:0;margin:14px 0 0;font-size:14px}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}
canvas{display:block;width:100%;height:205px;margin-top:12px}
table{width:100%;font-variant-numeric:tabular-nums;border-collapse:collapse;margin-top:8px;text-align:right;font-size:14px}
th,td{padding:8px 3px;border-bottom:1px solid #2d3c54}th:first-child{text-align:left}
footer{margin-top:16px;color:#bac8dc;font-size:13px}
</style>
<main>
<h1>X-Feld · Kugelanimation</h1>
<p>Drei magnetische Kopplungen, dieselben Anfangsbedingungen.</p>
<section aria-label="Wiedergabe">
<div class="controls"><div class="actions">
<button id="play" type="button">Start</button><button id="reset" type="button">Zurücksetzen</button>
<label>Tempo <select id="speed"><option value=".5">0,5×</option><option value="1" selected>1×</option><option value="2">2×</option></select></label>
</div><output id="time" for="timeline"></output></div>
<input id="timeline" class="timeline" type="range" min="0" value="0" aria-label="Modellzeit">
<ul class="legend" id="legend"></ul>
</section>
<section>
<h2>Drei Kugeln im Vergleich</h2>
<p>Der Durchmesser wächst mit dem Skalenfaktor a. Das Leuchten pulsiert mit der Abweichung vom Potentialminimum.</p>
<canvas id="spheres" role="img" aria-label="Drei Kugeln zeigen Expansion und Feldschwingung"></canvas>
</section>
<section>
<h2>Feldwert X</h2>
<p>Die gestrichelten Linien markieren die nichtnegativen Potentialminima.</p>
<canvas id="field" role="img" aria-label="Feldwert und Potentialminima der drei Läufe über die Modellzeit"></canvas>
</section>
<section>
<h2>Expansion</h2>
<p>Der Skalenfaktor a beginnt in allen drei Läufen bei 1.</p>
<canvas id="scale" role="img" aria-label="Skalenfaktor der drei Läufe über die Modellzeit"></canvas>
</section>
<section>
<h2>Werte zum aktuellen Zeitpunkt</h2>
<table><thead><tr><th scope="col">Kopplung</th><th scope="col">Δr</th><th scope="col">X</th><th scope="col">a</th></tr></thead><tbody id="values"></tbody></table>
</section>
<footer>Dimensionslose Modellrechnung mit den Parametern aus X_Feld_Simulation.py. Die Ansicht spielt die berechneten Zeitreihen ab.</footer>
</main>
<script>
"use strict";
const runs = __MODEL_DATA__;
const colors = ["#79e4cd", "#ffbc79", "#bea7ff"];
const lookup = id => document.getElementById(id);
const play = lookup("play");
const timeline = lookup("timeline");
const duration = runs[0].points.at(-1)[0];
const last = runs[0].points.length - 1;
const format = (number, digits) => number.toLocaleString("de-DE", {
  minimumFractionDigits: digits, maximumFractionDigits: digits
});
timeline.max = last;
const values = runs.map((run, index) => {
  const item = document.createElement("li");
  const dot = document.createElement("span");
  dot.className = "dot";
  dot.style.backgroundColor = colors[index];
  item.append(dot, run.name);
  lookup("legend").append(item);
  const row = lookup("values").insertRow();
  const label = document.createElement("th");
  label.scope = "row";
  label.textContent = run.name;
  row.append(label);
  row.insertCell().textContent = format(run.delta, 2);
  return { x: row.insertCell(), a: row.insertCell() };
});

let position = 0;
let playing = false;
let previousFrame = null;
let frameId = null;

function chart(id, column, lower, upper, digits, showMinima) {
  const canvas = lookup(id);
  const ctx = canvas.getContext("2d");
  const { width, height } = canvas.getBoundingClientRect();
  const density = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * density);
  canvas.height = Math.round(height * density);
  ctx.scale(density, density);
  const left = 51;
  const right = width - 12;
  const top = 12;
  const bottom = height - 26;
  const x = time => left + time / duration * (right - left);
  const y = value => bottom - (value - lower) / (upper - lower) * (bottom - top);

  ctx.font = "12px system-ui";
  ctx.fillStyle = "#bac8dc";
  ctx.strokeStyle = "#35435a";
  for (let i = 0; i <= 4; i++) {
    const value = lower + (upper - lower) * i / 4;
    ctx.beginPath();
    ctx.moveTo(left, y(value));
    ctx.lineTo(right, y(value));
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillText(format(value, digits), left - 7, y(value) + 4);
    ctx.textAlign = "center";
    const time = duration * i / 4;
    ctx.fillText(format(time, 2), x(time), bottom + 18);
  }

  runs.forEach((run, index) => {
    ctx.strokeStyle = colors[index];
    if (showMinima) {
      ctx.globalAlpha = .55;
      ctx.setLineDash([4, 5]);
      ctx.beginPath();
      ctx.moveTo(left, y(run.minimum));
      ctx.lineTo(right, y(run.minimum));
      ctx.stroke();
      ctx.setLineDash([]);
    }
    ctx.globalAlpha = .36;
    trace(run.points, last);
    ctx.globalAlpha = 1;
    trace(run.points, position);
    const point = run.points[position];
    ctx.fillStyle = colors[index];
    ctx.beginPath();
    ctx.arc(x(point[0]), y(point[column]), 4, 0, Math.PI * 2);
    ctx.fill();
  });

  function trace(points, end) {
    ctx.beginPath();
    for (let i = 0; i <= end; i++) {
      const point = points[i];
      if (i === 0) ctx.moveTo(x(point[0]), y(point[column]));
      else ctx.lineTo(x(point[0]), y(point[column]));
    }
    ctx.stroke();
  }
}

function bounds(column, includeMinima) {
  let lower = Infinity;
  let upper = -Infinity;
  for (const run of runs) {
    for (const point of run.points) {
      lower = Math.min(lower, point[column]);
      upper = Math.max(upper, point[column]);
    }
    if (includeMinima) {
      lower = Math.min(lower, run.minimum);
      upper = Math.max(upper, run.minimum);
    }
  }
  const margin = Math.max((upper - lower) * .08, 1e-7);
  return [lower - margin, upper + margin];
}

const fieldBounds = bounds(1, true);
const scaleBounds = bounds(2, false);

function drawSpheres() {
  const canvas = lookup("spheres");
  const ctx = canvas.getContext("2d");
  const {width, height} = canvas.getBoundingClientRect();
  const density = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * density);
  canvas.height = Math.round(height * density);
  ctx.scale(density, density);
  const maxRadius = Math.min(width / 7.5, height * .32);
  const centerY = height * .43;
  ctx.textAlign = "center";
  runs.forEach((run, index) => {
    const centerX = width * (index + .5) / runs.length;
    const [, field, scale] = run.points[position];
    const radius = maxRadius * scale / scaleBounds[1];
    const pulse = Math.tanh((field - run.minimum) / .002);
    const color = colors[index];
    const glow = ctx.createRadialGradient(centerX, centerY, radius * .5,
      centerX, centerY, radius * 1.48);
    glow.addColorStop(0, color);
    glow.addColorStop(1, color + "00");
    ctx.globalAlpha = .3 + .25 * pulse;
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(centerX, centerY, radius * 1.48, 0, Math.PI * 2);
    ctx.fill();
    ctx.globalAlpha = 1;
    const surface = ctx.createRadialGradient(centerX - radius * .32,
      centerY - radius * .38, 0, centerX, centerY, radius);
    surface.addColorStop(0, "#f7fbff");
    surface.addColorStop(.38 + .18 * pulse, color);
    surface.addColorStop(1, "#182238");
    ctx.fillStyle = surface;
    ctx.beginPath();
    ctx.arc(centerX, centerY, radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = color;
    ctx.font = "bold 13px system-ui";
    ctx.fillText(["Lokal", "W-Schichten", "Beide"][index], centerX, height - 34);
    ctx.fillStyle = "#bac8dc";
    ctx.font = "12px system-ui";
    ctx.fillText("a = " + format(scale, 3), centerX, height - 14);
  });
}

function render() {
  drawSpheres();
  timeline.value = position;
  lookup("time").textContent = "Modellzeit " + format(runs[0].points[position][0], 2);
  runs.forEach((run, i) => {
    values[i].x.textContent = format(run.points[position][1], 5);
    values[i].a.textContent = format(run.points[position][2], 4);
  });
  chart("field", 1, ...fieldBounds, 4, true);
  chart("scale", 2, ...scaleBounds, 2, false);
}

let exactPosition = 0;
function tick(now) {
  if (previousFrame !== null) {
    const speed = Number(lookup("speed").value);
    exactPosition = Math.min(last, exactPosition + (now - previousFrame) * last * speed / 16000);
    const next = Math.floor(exactPosition);
    if (next !== position) {
      position = next;
      render();
    }
  }
  previousFrame = now;
  if (position === last) pause();
  else frameId = requestAnimationFrame(tick);
}

function pause() {
  cancelAnimationFrame(frameId);
  playing = false;
  previousFrame = null;
  play.textContent = "Start";
}

function seek(index) {
  pause();
  exactPosition = position = index;
  render();
}

play.onclick = () => {
  if (playing) {
    pause();
    return;
  }
  if (position === last) seek(0);
  playing = true;
  play.textContent = "Pause";
  frameId = requestAnimationFrame(tick);
};
lookup("reset").onclick = () => seek(0);
timeline.oninput = () => seek(Number(timeline.value));
window.addEventListener("resize", render);
render();
</script>
'''


def schreibe_animation(csv_pfad):
    """Erzeugt eine eigenständige HTML-Animation aus der aktuellen Rechnung."""
    laeufe = {}
    with csv_pfad.open(encoding="utf-8-sig", newline="") as datei:
        for zeile in csv.DictReader(datei, delimiter=";"):
            name = zeile["Fall"]
            if name not in laeufe:
                delta = sum(float(zeile[spalte]) for spalte in (
                    "delta_r_lokal", "delta_r_W", "delta_r_QCD"
                ))
                laeufe[name] = {
                    "name": name,
                    "delta": delta,
                    "minimum": float(zeile["X_min_Betrag"]),
                    "points": [],
                }
            laeufe[name]["points"].append([
                float(zeile[spalte]) for spalte in ("t", "X", "a")
            ])

    inhalt = HTML_VORLAGE.replace(
        "__MODEL_DATA__", json.dumps(list(laeufe.values()), allow_nan=False)
    )
    downloads = Path("/storage/emulated/0/Download")
    if downloads.is_dir():
        pfad = downloads / "X_Feld_Kugeln.html"
        try:
            pfad.write_text(inhalt, encoding="utf-8")
            return pfad
        except OSError:
            pass

    pfad = csv_pfad.with_name("X_Feld_Kugeln.html")
    pfad.write_text(inhalt, encoding="utf-8")
    return pfad


if __name__ == "__main__":
    html_pfad = schreibe_animation(main())
    print(f"\nAnimation: {html_pfad}")
    print("Öffne die HTML-Datei im Browser und tippe auf Start.")
