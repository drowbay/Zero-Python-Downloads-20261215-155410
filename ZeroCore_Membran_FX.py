"""Vergleiche zwei Ankunftsmuster an einer Zero-Membran."""

import csv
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
    P --> C["C · CSV-Messschirm"]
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
    (directory / "ZeroCore_Membran_FX.meps").write_text(GRAPH, encoding="utf-8")
    rows = [*simulate("versetzt", 3), *simulate("gleichzeitig", 1)]
    with (directory / "ZeroCore_Membran_FX_Output.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow([
            "lauf", "tick", "m_knoten", "aal3v1_id", "zelle", "kanal_1_ca",
            "kanal_2_ca", "ca_innen", "ca_aussen", "delta_innen_e",
            "delta_aussen_e", "pnna_index", "pnna_bereich",
        ])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
