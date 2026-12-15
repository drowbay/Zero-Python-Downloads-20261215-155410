import json
import random
import sys
from pathlib import Path


ALLOWED_ACTIONS = {
    "create_tirxy_grid"
}


def load_mepstate(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def check_security(data: dict) -> None:
    security = data.get("security", {})

    if security.get("allow_network") is True:
        raise PermissionError("Netzwerkzugriff ist für mepState nicht erlaubt.")

    if security.get("allow_shell") is True:
        raise PermissionError("Shell-Ausführung ist für mepState nicht erlaubt.")

    action = data.get("mini_execution_pattern", {}).get("action")

    if action not in ALLOWED_ACTIONS:
        raise ValueError(f"Aktion nicht erlaubt: {action}")


def check_trigger(data: dict, incoming_signal: str) -> bool:
    trigger = data.get("trigger", {})
    expected_signal = trigger.get("value")

    return incoming_signal == expected_signal


def create_tirxy_grid(data: dict) -> str:
    pattern = data["mini_execution_pattern"]

    seed = pattern.get("seed", 0)
    width = pattern.get("width", 8)
    height = pattern.get("height", 8)
    symbols = pattern.get("symbols", [".", "+", "*", "#"])

    random.seed(seed)

    lines = []

    for _ in range(height):
        line = "".join(random.choice(symbols) for _ in range(width))
        lines.append(line)

    return "\n".join(lines)


def execute_mepstate(data: dict) -> str:
    action = data["mini_execution_pattern"]["action"]

    if action == "create_tirxy_grid":
        return create_tirxy_grid(data)

    raise ValueError("Unbekannte Aktion.")


def save_output(data, content):
    from pathlib import Path
    from datetime import datetime

    folder = Path("/storage/emulated/0/Download/Mini Execution Pattern .meps")
    folder.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = data.get("name", "mep_result")

    output_file = folder / (name + "_" + timestamp + "_PROGRAMM_OUTPUT.meps")
    output_txt = folder / (name + "_" + timestamp + "_PROGRAMM_OUTPUT.txt")

    output_file.write_text(content, encoding="utf-8")



def main():
    if len(sys.argv) < 3:
        print("Nutzung:")
        print("python mep_runner.py start.mepstate signal_1")
        return

    mepstate_path = sys.argv[1]
    incoming_signal = sys.argv[2]

    data = load_mepstate(mepstate_path)

    if data.get("format") != "mepState":
        raise ValueError("Das ist keine gültige mepState-Datei.")

    check_security(data)

    if not check_trigger(data, incoming_signal):
        print("Kein passendes Signal. mepState bleibt inaktiv.")
        return

    result = execute_mepstate(data)def save_output(data, content):
    from pathlib import Path
    from datetime import datetime

    folder = Path("/storage/emulated/0/Download/Mini Execution Pattern .meps")
    folder.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = data.get("name", "mep_result")

    output_file = folder / (name + "_" + timestamp + "_PROGRAMM_OUTPUT.meps")
    output_txt = folder / (name + "_" + timestamp + "_PROGRAMM_OUTPUT.txt")

    output_file.write_text(content, encoding="utf-8")
    output_txt.write_text(content, encoding="utf-8")

    print("PROGRAMM HAT GESCHRIEBEN:")
    print(output_file)
    print("Existiert .meps:", output_file.exists())
    print("Größe .meps:", output_file.stat().st_size, "Bytes")
    print()
    print(output_txt)
    print("Existiert .txt:", output_txt.exists())
    print("Größe .txt:", output_txt.stat().st_size, "Bytes")
    print()
    print("Ordnerinhalt jetzt:")
    for item in folder.iterdir():
        print("-", item.name)

    return output_file
    effect = data.get("effect", {})

    print("mepState ausgeführt.")
    print("Zustandswechsel:", effect.get("state_change", "unbekannt"))
    print("Nachricht:", effect.get("message", ""))
    print("Ausgabe gespeichert in:", output_path)


if __name__ == "__main__":
    main()