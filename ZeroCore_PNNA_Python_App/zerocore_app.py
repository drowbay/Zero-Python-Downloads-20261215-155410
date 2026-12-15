#!/usr/bin/env python3
"""ZeroCore PNNA–PSX: offline Termux terminal application."""
from pathlib import Path
import unittest
from pnna_psx_bios import PNNABootCore
from mips_core import MIPSCore
from disc_check import check


def boot():
    core = PNNABootCore()
    print('\nPNNA Boot v0.1 — Simulation')
    for transition in core.run():
        print('  ' + transition)


def mips():
    core = MIPSCore()
    core.load([0x24080005, 0x24090007, 0x01095021])
    core.run(3)
    print(f'\nMIPS-I Demonstration: 5 + 7 = {core.regs[10]}')
    print('Register $t2 =', core.regs[10])


def tests():
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent), pattern='test_all.py')
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print('Alle Tests bestanden.' if result.wasSuccessful() else 'Tests fehlgeschlagen.')


def disc():
    filename = input('Pfad zur eigenen .cue-Datei: ').strip().strip('"\'')
    if not filename:
        return
    cue = Path(filename).expanduser()
    if cue.suffix.lower() != '.cue':
        print('Bitte eine .cue-Datei angeben.')
        return
    try:
        check(cue)
    except (OSError, ValueError) as exc:
        print('Prüfung fehlgeschlagen:', exc)


def main():
    actions = {'1': boot, '2': mips, '3': disc, '4': tests}
    while True:
        print('\n' + '=' * 36)
        print('  ZEROCORE  |  PNNA–PSX  v0.3')
        print('  Offline Research Console')
        print('=' * 36)
        print('1  PNNA-Bootsimulation')
        print('2  MIPS-I-Prozessortest')
        print('3  CUE/BIN-Dateiprüfung')
        print('4  Automatische Selbsttests')
        print('0  Beenden')
        choice = input('\nAuswahl: ').strip()
        if choice == '0':
            print('ZeroCore beendet.')
            break
        action = actions.get(choice)
        if action is None:
            print('Bitte 0 bis 4 eingeben.')
        else:
            try:
                action()
            except (KeyboardInterrupt, EOFError):
                print('\nZurück zum Menü.')


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('\nZeroCore beendet.')
