"""Karin: 512 MiB Membranzustände, ein Bit pro Membran."""

import argparse
import os
from pathlib import Path
import tempfile

IMAGE_BYTES = 512 * 1024**2
MEMBRANES = IMAGE_BYTES * 8
BUNDLES, REMAINDER = divmod(MEMBRANES, 6)


def load_image(path):
    if not path.exists():
        return bytearray(IMAGE_BYTES)
    with path.open("rb") as source:
        if os.fstat(source.fileno()).st_size != IMAGE_BYTES:
            raise ValueError("Das MEPS-Abbild muss genau 512 MiB groß sein.")
        memory = bytearray(IMAGE_BYTES)
        if source.readinto(memory) != IMAGE_BYTES or source.read(1):
            raise ValueError("Das MEPS-Abbild wurde beim Laden verändert.")
    return memory


def save_image(path, memory):
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as target:
            target.write(memory)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_bit(memory, address):
    byte_index, offset = divmod(address, 8)
    return (memory[byte_index] >> offset) & 1


def write_bit(memory, address, value):
    byte_index, offset = divmod(address, 8)
    mask = 1 << offset
    memory[byte_index] = (memory[byte_index] & ~mask) | (value << offset)


def bundle_start(bundle):
    if not 1 <= bundle <= BUNDLES:
        raise ValueError(f"Bündelnummer muss zwischen 1 und {BUNDLES} liegen.")
    return (bundle - 1) * 6


def read_output(memory, start):
    return "".join(str(read_bit(memory, start + offset)) for offset in range(3, 6))


def resolve(memory, start, signal):
    if len(signal) != 3 or any(bit not in "01" for bit in signal):
        raise ValueError("Ein Eingang besteht aus genau drei Bits, z. B. 101.")
    for offset, bit in enumerate(signal):
        write_bit(memory, start + offset, int(bit))
    # Feste MEPS-Regel: M1 → M4, M2 → M5, M3 → M6.
    for offset in range(3):
        write_bit(memory, start + 3 + offset, read_bit(memory, start + offset))
    return read_output(memory, start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datei", type=Path, default=Path("Karin_512.meps"))
    arguments = parser.parse_args()
    path = arguments.datei
    print("Karin lädt den Membranspeicher (512 MiB) …", flush=True)
    try:
        memory = load_image(path)
    except (OSError, ValueError, MemoryError) as error:
        parser.exit(1, f"Start fehlgeschlagen: {error or 'zu wenig RAM'}\n")
    print(f"{MEMBRANES:_} Membranen · {BUNDLES:_} Bündel · {REMAINDER} Reservebits".replace("_", "."))
    print("Eingabe: 101 | Anderes Bündel: 2 101 | Ausgang lesen: lesen 2")
    print("Weitere Befehle: speichern, ende")
    changed = False
    while True:
        try:
            command = input("Karin > ").split()
        except (EOFError, KeyboardInterrupt):
            print()
            command = ["ende"]
        if not command:
            continue
        try:
            if command in (["speichern"], ["ende"]):
                if changed or not path.exists():
                    save_image(path, memory)
                    changed = False
                    print(f"Gespeichert: {path}")
                if command == ["ende"]:
                    return
            elif len(command) == 2 and command[0] == "lesen":
                start = bundle_start(int(command[1]))
                print(f"Bündel {command[1]} · Ausgang {read_output(memory, start)}")
            else:
                if len(command) not in (1, 2):
                    raise ValueError("Beispiel für Bündel 2: 2 101")
                bundle = int(command[0]) if len(command) == 2 else 1
                output = resolve(memory, bundle_start(bundle), command[-1])
                changed = True
                print(f"Bündel {bundle} · Eingang {command[-1]} → Ausgang {output}")
        except (OSError, ValueError) as error:
            print(f"Fehler: {error}")
            if command == ["ende"]:
                parser.exit(1, "Beenden fehlgeschlagen. Der vorherige Dateistand bleibt erhalten.\n")


if __name__ == "__main__":
    main()
