"""Karin — interaktive Python-App für die Zero-Membran."""

import csv
from time import sleep
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path


IONS_PER_PACKET = 100
CALCIUM_VALENCE = 2
INITIAL_INSIDE = 30_000
INITIAL_OUTSIDE = 200
PNNA_REFERENCE_E = 800

GRAPH = """flowchart TD
    A["A · M_a^0 · zwei Calciumanteile"] --> X["B · FX · Ankunftsticks"]
    X --> F["Kanal 1 · 100 Ca²⁺"]
    X --> S["Kanal 2 · 100 Ca²⁺"]
    F --> M["Eine Zero-Membran"]
    S --> M
    M --> P["PNNA · Ladung pro Tick bewerten"]
    P --> C["C · Tickprofil und KAI-Ausgang"]
    M --> I["Einzelionen-Protokoll"]
"""


def pnna(charge):
    ratio = charge / PNNA_REFERENCE_E
    if ratio < 0.3:
        return ratio, "low"
    if ratio < 0.7:
        return ratio, "flow"
    return ratio, "high"


def simulate(name, second_tick):
    inside, outside = INITIAL_INSIDE, INITIAL_OUTSIDE
    for tick in range(5):
        gate_1 = IONS_PER_PACKET if tick == 1 else 0
        gate_2 = IONS_PER_PACKET if tick == second_tick else 0
        transferred = gate_1 + gate_2
        if transferred > outside:
            raise ValueError("Der Außenbestand reicht nicht aus.")
        inside += transferred
        outside -= transferred
        charge = transferred * CALCIUM_VALENCE
        ratio, band = pnna(charge)
        assert inside + outside == INITIAL_INSIDE + INITIAL_OUTSIDE
        yield (
            name, tick, f"M_a^{tick}", 1, 1, gate_1, gate_2,
            inside, outside, charge, -charge, ratio, band,
        )


def run_test(second_tick):
    directory = Path(__file__).resolve().parent
    started_utc = datetime.now(timezone.utc).isoformat()
    experiment_id = uuid4().hex
    (directory / "KAI_Zero_Membran.meps").write_text(GRAPH, encoding="utf-8")
    with (
        (directory / "KAI_Tickprofil.csv").open("w", encoding="utf-8", newline="") as ticks,
        (directory / "KAI_Ionenereignisse.csv").open("w", encoding="utf-8", newline="") as ions,
    ):
        tick_writer = csv.writer(ticks)
        ion_writer = csv.writer(ions)
        tick_writer.writerow([
            "lauf_id", "szenario", "laufstart_utc", "mess_id", "tick", "m_knoten",
            "aal3v1_id", "zelle", "kanal_1_ca", "kanal_2_ca", "ca_innen",
            "ca_aussen", "delta_innen_e", "delta_aussen_e", "pnna_index",
            "pnna_bereich", "kai_puls",
        ])
        ion_writer.writerow([
            "mess_id", "ereignis_id", "paket_id", "ion_id", "tick",
            "membran_id", "kanal", "ion", "richtung", "delta_innen_e", "delta_aussen_e",
        ])
        for name, delay in (("versetzt", second_tick), ("gleichzeitig", 1)):
            print(f"\n{name.capitalize()}")
            run_id = f"{experiment_id}:{name}"
            for row in simulate(name, delay):
                _, tick, _, _, _, gate_1, gate_2, *_ = row
                measurement_id = f"{run_id}:T{tick:04d}"
                fired = int(row[-1] == "flow")
                print(f"Tick {tick} | {row[9]:3d} e | PNNA {row[-1]:4s} | Karin-Puls {fired}")
                tick_writer.writerow([
                    run_id, name, started_utc, measurement_id, *row[1:],
                    fired,
                ])
                for gate, count in enumerate((gate_1, gate_2), start=1):
                    packet_id = f"{run_id}:P{gate:02d}"
                    for slot in range(1, count + 1):
                        ion_id = f"{packet_id}:CA{slot:03d}"
                        event_id = f"{ion_id}:T{tick:04d}"
                        ion_writer.writerow([
                            measurement_id, event_id, packet_id, ion_id, tick,
                            "AAL3-001:Z0001", gate, "Ca2+", "aussen_innen", 2, -2,
                        ])

    print(f"\nProtokolle in {directory}")
    print("KAI_Tickprofil.csv · KAI_Ionenereignisse.csv · KAI_Zero_Membran.meps")


def main():
    print("KARIN · Zero-Membran startet …", flush=True)
    run_test(3)
    while True:
        print("\n1  Membrantest\n2  Ankunftstick für Kanal 2 wählen\n0  Beenden")
        try:
            choice = input("> ").strip()
        except EOFError:
            print("Fertig. Dieses Fenster schließt in 8 Sekunden.", flush=True)
            sleep(8)
            return
        if choice == "0":
            return
        if choice == "1":
            run_test(3)
        elif choice == "2":
            try:
                tick = int(input("Ankunftstick für Kanal 2 (0–4): "))
            except EOFError:
                return
            except ValueError:
                print("Bitte eine ganze Zahl von 0 bis 4 eingeben.")
                continue
            if 0 <= tick <= 4:
                run_test(tick)
            else:
                print("Bitte einen Tick von 0 bis 4 wählen.")
        else:
            print("Bitte 1, 2 oder 0 wählen.")


if __name__ == "__main__":
    main()
