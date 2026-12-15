"""M-Modell v3. Modellzellen mit einem diskreten Ca²⁺-Transport."""

import csv
from dataclasses import dataclass
from pathlib import Path


# AAL3v1 IDs: https://www.oxcns.org/aal3.html
ATLAS_IDS = tuple(n for n in range(1, 171) if n not in {35, 36, 81, 82})
CELLS_PER_REGION = 2
CHARGE_PER_PACKET = 200
CALCIUM_VALENCE = 2
IONS_PER_PACKET = CHARGE_PER_PACKET // CALCIUM_VALENCE


@dataclass
class ZeroMembran:
    """Track free model calcium on both sides of one cell membrane."""

    inside: int = 30_000
    outside: int = 200

    def transfer_inward(self):
        if self.outside < IONS_PER_PACKET:
            raise ValueError("Zu wenig freies Calcium außen.")
        self.outside -= IONS_PER_PACKET
        self.inside += IONS_PER_PACKET
        return IONS_PER_PACKET * CALCIUM_VALENCE


def region_code(index):
    prefix, suffix = divmod(index, 26)
    return (chr(96 + prefix) if prefix else "") + chr(97 + suffix)


def main():
    directory = Path(__file__).resolve().parent
    graph = """flowchart TD
    A["AAL3v1 · 166 Regions-IDs"] --> B["M-Modell · Region unten, Tick oben"]
    B --> C["Zellen je Region nummerieren"]
    C --> D["Zero-Membran · 100 Ca²⁺ pro Anteil"]
    D --> E["CSV · Innenbestand, Außenbestand, +200 e"]
"""
    (directory / "ZeroCore_Zero_Membran.meps").write_text(graph, encoding="utf-8")
    with (directory / "ZeroCore_Zero_Membran_Output.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow([
            "tick", "m_knoten", "region", "aal3v1_id", "zelle", "anteil",
            "ca_innen_vorher", "ca_innen_nachher", "ca_aussen_vorher",
            "ca_aussen_nachher", "ca_einstrom", "delta_innen_e", "delta_aussen_e",
        ])
        for tick, atlas_id in enumerate(ATLAS_IDS):
            region = region_code(tick)
            for cell in range(1, CELLS_PER_REGION + 1):
                membrane = ZeroMembran()
                inside_before, outside_before = membrane.inside, membrane.outside
                charge = membrane.transfer_inward()
                writer.writerow([
                    tick, f"M_{region}^{tick}", region, atlas_id, cell, 1,
                    inside_before, membrane.inside, outside_before, membrane.outside,
                    IONS_PER_PACKET, charge, -charge,
                ])


if __name__ == "__main__":
    main()
