"""MEPS Mini Execution Pattern runner — corrected for Python 3 / Pydroid 3."""
import argparse
import json
import random
import re
import sys
from datetime import datetime
from pathlib import Path

ALLOWED_ACTIONS = {"create_tirxy_grid"}
ANDROID_OUTPUT = Path('/storage/emulated/0/Download/Mini Execution Pattern .meps')
SCRIPT_DIR = Path(__file__).resolve().parent


def load_mepstate(path: str) -> dict:
    with open(path, 'r', encoding='utf-8-sig') as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError('mepState muss ein JSON-Objekt sein.')
    return data


def check_security(data: dict) -> None:
    security = data.get('security', {})
    if security.get('allow_network') is True:
        raise PermissionError('Netzwerkzugriff ist für mepState nicht erlaubt.')
    if security.get('allow_shell') is True:
        raise PermissionError('Shell-Ausführung ist für mepState nicht erlaubt.')
    action = data.get('mini_execution_pattern', {}).get('action')
    if action not in ALLOWED_ACTIONS:
        raise ValueError(f'Aktion nicht erlaubt: {action}')


def check_trigger(data: dict, incoming_signal: str) -> bool:
    return incoming_signal == data.get('trigger', {}).get('value')


def create_tirxy_grid(data: dict) -> str:
    pattern = data['mini_execution_pattern']
    seed = pattern.get('seed', 0)
    width = pattern.get('width', 8)
    height = pattern.get('height', 8)
    symbols = pattern.get('symbols', ['.', '+', '*', '#'])
    if type(width) is not int or type(height) is not int or not (1 <= width <= 1000 and 1 <= height <= 1000):
        raise ValueError('Breite und Höhe müssen ganze Zahlen zwischen 1 und 1000 sein.')
    if not isinstance(symbols, (list, str)) or not symbols or any(not isinstance(s, str) or len(s) != 1 for s in symbols):
        raise ValueError('symbols muss einzelne Zeichen enthalten.')
    rng = random.Random(seed)
    return '\n'.join(''.join(rng.choice(symbols) for _ in range(width)) for _ in range(height))


def execute_mepstate(data: dict) -> str:
    if data['mini_execution_pattern']['action'] == 'create_tirxy_grid':
        return create_tirxy_grid(data)
    raise ValueError('Unbekannte Aktion.')


def save_output(data, content, output_dir=None):
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    name = re.sub(r'[^\w.-]', '_', str(data.get('name', 'mep_result')))[:100].strip('.') or 'mep_result'
    stem = f'{name}_{timestamp}_PROGRAMM_OUTPUT'
    if output_dir is not None:
        folders = [Path(output_dir).expanduser()]
    elif ANDROID_OUTPUT.parent.exists():
        folders = [ANDROID_OUTPUT, SCRIPT_DIR / 'MEPS_Output', Path.home() / 'MEPS_Output']
    else:
        folders = [SCRIPT_DIR / 'MEPS_Output', Path.home() / 'MEPS_Output']
    for folder in dict.fromkeys(folders):
        try:
            folder.mkdir(parents=True, exist_ok=True)
            meps = folder / (stem + '.meps')
            txt = folder / (stem + '.txt')
            meps.write_text(content, encoding='utf-8')
            txt.write_text(content, encoding='utf-8')
        except OSError as exc:
            print(f'Speichern in {folder} nicht möglich: {exc}')
            if folder == folders[-1]:
                raise
            print('Versuche einen alternativen Ausgabeordner.')
            continue
        print('PROGRAMM HAT GESCHRIEBEN:')
        for path in (meps, txt):
            print(f'{path} ({path.stat().st_size} Bytes)')
        return meps
    raise OSError('Kein beschreibbarer Ausgabeordner.')


def demo_state():
    return {
        'format': 'mepState', 'name': 'tirxy_demo',
        'security': {'allow_network': False, 'allow_shell': False},
        'trigger': {'value': 'signal_1'},
        'mini_execution_pattern': {'action': 'create_tirxy_grid', 'seed': 42, 'width': 8, 'height': 8, 'symbols': ['.', '+', '*', '#']},
        'effect': {'state_change': 'demo_complete', 'message': 'TIRXY-Testgitter erzeugt.'},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='MEPS Runner — lokale Musterausführung')
    parser.add_argument('mepstate_path', nargs='?')
    parser.add_argument('incoming_signal', nargs='?')
    parser.add_argument('--demo', action='store_true', help='Integrierten Test ausführen')
    parser.add_argument('--output-dir', help='Alternativer Ausgabeordner')
    args = parser.parse_args(argv)
    try:
        if args.demo:
            data = demo_state()
            incoming_signal = args.incoming_signal or 'signal_1'
        else:
            path = args.mepstate_path
            if path is None:
                print('MEPS Runner — bereit')
                print('Pfad zur .mepstate-Datei eingeben oder DEMO für einen Test.')
                path = input('Datei / DEMO: ').strip().strip('"')
            if path.upper() == 'DEMO':
                data = demo_state()
                incoming_signal = args.incoming_signal or 'signal_1'
            else:
                if not path:
                    print('Keine Datei ausgewählt.')
                    return 1
                data = load_mepstate(path)
                incoming_signal = args.incoming_signal
                if incoming_signal is None:
                    incoming_signal = input('Eingangssignal: ').strip()
        if data.get('format') != 'mepState':
            raise ValueError('Das ist keine gültige mepState-Datei.')
        check_security(data)
        if not check_trigger(data, incoming_signal):
            print('Kein passendes Signal. mepState bleibt inaktiv.')
            return 0
        result = execute_mepstate(data)
        print('\n' + result + '\n')
        output_path = save_output(data, result, args.output_dir)
        effect = data.get('effect', {})
        print('mepState ausgeführt.')
        print('Zustandswechsel:', effect.get('state_change', 'unbekannt'))
        print('Nachricht:', effect.get('message', ''))
        print('Ausgabe gespeichert in:', output_path)
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, EOFError) as exc:
        print(f'FEHLER: {exc}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nAbgebrochen.')
        return 130


if __name__ == '__main__':
    sys.exit(main())
