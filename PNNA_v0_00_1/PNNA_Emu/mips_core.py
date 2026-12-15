#!/usr/bin/env python3
"""Educational subset of MIPS I (not a PS1 hardware emulator)."""
from dataclasses import dataclass, field

@dataclass
class MIPSCore:
    regs: list = field(default_factory=lambda: [0]*32)
    pc: int = 0
    memory: bytearray = field(default_factory=lambda: bytearray(65536))
    halted: bool = False
    def load(self, words, address=0):
        words = list(words)
        if address < 0 or address % 4 or address + 4*len(words) > len(self.memory):
            raise ValueError("Invalid load address or program too large")
        if any(not isinstance(w, int) or not 0 <= w <= 0xffffffff for w in words):
            raise ValueError("Expected unsigned 32-bit instructions")
        for i,w in enumerate(words):
            p=address+4*i
            if p+4>len(self.memory): raise ValueError("Program too large")
            self.memory[p:p+4]=w.to_bytes(4,"little")
        self.pc=address
        self.halted=False
    def step(self):
        if self.halted: return None
        self.regs[0]=0
        if self.pc < 0 or self.pc%4 or self.pc+4>len(self.memory): raise ValueError("Invalid PC")
        w=int.from_bytes(self.memory[self.pc:self.pc+4],"little")
        op=w>>26; rs=(w>>21)&31; rt=(w>>16)&31; rd=(w>>11)&31; funct=w&63
        imm=w&65535; signed=imm if imm<32768 else imm-65536
        nxt=self.pc+4
        if w==0: pass
        elif op==9: self.regs[rt]=(self.regs[rs]+signed)&0xffffffff # ADDIU
        elif op==13: self.regs[rt]=self.regs[rs]|imm # ORI
        elif op==15: self.regs[rt]=imm<<16 # LUI
        elif op==0 and funct==33: self.regs[rd]=(self.regs[rs]+self.regs[rt])&0xffffffff # ADDU
        elif op==0 and funct==37: self.regs[rd]=self.regs[rs]|self.regs[rt] # OR
        else: raise NotImplementedError(f"Instruction 0x{w:08x} at 0x{self.pc:08x}")
        self.regs[0]=0; self.pc=nxt
        return w
    def run(self,steps=100):
        if not isinstance(steps, int) or steps < 0: raise ValueError("Invalid steps")
        for _ in range(steps):
            if self.halted: break
            self.step()
        return self.regs

if __name__=='__main__':
    c=MIPSCore(); c.load([0x24080005,0x24090007,0x01095021]); c.run(3)
    print('MIPS subset demo: 5 + 7 =',c.regs[10])
