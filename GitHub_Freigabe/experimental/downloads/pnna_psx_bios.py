#!/usr/bin/env python3
"""ZeroCore PNNA-PSX BIOS v0.1 — educational firmware state-machine prototype.
Not a PlayStation BIOS ROM and not compatible with DuckStation.
"""
from dataclasses import dataclass, field
from enum import Enum, auto

class BootPhase(Enum):
    RESET = auto()
    CPU_INIT = auto()
    MEMORY_CHECK = auto()
    BIOS_SERVICES = auto()
    DISC_HANDOFF = auto()
    HALTED = auto()

@dataclass
class PNNABootCore:
    phase: BootPhase = BootPhase.RESET
    ram_bytes: int = 2 * 1024 * 1024
    registers: dict = field(default_factory=lambda: {f'r{i}': 0 for i in range(32)})
    trace: list = field(default_factory=list)

    def advance(self):
        transitions = {
            BootPhase.RESET: BootPhase.CPU_INIT,
            BootPhase.CPU_INIT: BootPhase.MEMORY_CHECK,
            BootPhase.MEMORY_CHECK: BootPhase.BIOS_SERVICES,
            BootPhase.BIOS_SERVICES: BootPhase.DISC_HANDOFF,
            BootPhase.DISC_HANDOFF: BootPhase.HALTED,
        }
        self.trace.append(f'{self.phase.name} -> {transitions.get(self.phase, BootPhase.HALTED).name}')
        self.phase = transitions.get(self.phase, BootPhase.HALTED)

    def run(self):
        while self.phase != BootPhase.HALTED:
            self.advance()
        return self.trace

if __name__ == '__main__':
    core = PNNABootCore()
    print('ZeroCore PNNA-PSX BIOS v0.1 (simulation only)')
    print('\n'.join(core.run()))
