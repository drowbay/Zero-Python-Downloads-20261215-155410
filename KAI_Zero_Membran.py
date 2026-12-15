"""Vergleiche zwei Ankunftsmuster an einer Zero-Membran."""

import csv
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


def main():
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
        for name, second_tick in (("versetzt", 3), ("gleichzeitig", 1)):
            run_id = f"{experiment_id}:{name}"
            for row in simulate(name, second_tick):
                _, tick, _, _, _, gate_1, gate_2, *_ = row
                measurement_id = f"{run_id}:T{tick:04d}"
                tick_writer.writerow([
                    run_id, name, started_utc, measurement_id, *row[1:],
                    int(row[-1] == "flow"),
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


if __name__ == "__main__":
    main()
