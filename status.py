"""Read-only status adapter for the ZERO CORE user interface.

The GUI talks to this adapter rather than calling kernel functions directly.
A future BLACK DACHS bridge can implement the same shape without changing the UI.
"""
from dataclasses import dataclass
from typing import Dict

from machine.ZERO_CORE_1KB import CPU


@dataclass(frozen=True)
class CoreStatus:
    status: str
    pc: int
    ir: int
    a: int
    b: int
    flags: int
    memory_used: int
    memory_total: int

    @property
    def memory_percent(self) -> int:
        return round(self.memory_used / self.memory_total * 100)

    def as_dict(self) -> Dict[str, int | str]:
        return {
            "status": self.status,
            "pc": self.pc,
            "ir": self.ir,
            "a": self.a,
            "b": self.b,
            "flags": self.flags,
            "memory_used": self.memory_used,
            "memory_total": self.memory_total,
            "memory_percent": self.memory_percent,
        }


def snapshot(cpu: CPU) -> CoreStatus:
    """Return UI-safe, read-only state derived from a CPU instance."""
    used = sum(1 for value in cpu.memory if value)
    return CoreStatus(
        status="HALTED" if cpu.halted else "READY",
        pc=cpu.pc,
        ir=cpu.ir,
        a=cpu.a,
        b=cpu.b,
        flags=cpu.flags,
        memory_used=used,
        memory_total=len(cpu.memory),
    )
