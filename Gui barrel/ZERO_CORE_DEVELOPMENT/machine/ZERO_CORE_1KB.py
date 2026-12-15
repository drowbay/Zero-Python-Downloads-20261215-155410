from dataclasses import dataclass, field
from typing import Iterable
MEMORY_SIZE=1024; PROGRAM_START=128
HALT=0xF0
@dataclass
class CPU:
    a:int=0; b:int=0; pc:int=PROGRAM_START; ir:int=0; flags:int=0; halted:bool=False
    memory:bytearray=field(default_factory=lambda: bytearray(MEMORY_SIZE))
    def reset(self): self.a=self.b=self.ir=self.flags=0; self.pc=PROGRAM_START; self.halted=False; self.memory=bytearray(MEMORY_SIZE)
    def load_program(self, program:Iterable[int]):
        data=bytes(program); end=PROGRAM_START+len(data)
        if end>MEMORY_SIZE: raise ValueError('program exceeds memory')
        self.memory[PROGRAM_START:end]=data; self.pc=PROGRAM_START
    def _addr(self):
        lo=self.memory[self.pc]; hi=self.memory[self.pc+1]&3; self.pc+=2; return lo | hi<<8
    def step(self):
        if self.halted: return 'HALTED'
        self.ir=self.memory[self.pc]; self.pc+=1
        op=self.ir
        if op==0x10: self.a=self.memory[self.pc]; self.pc+=1
        elif op==0x11: self.b=self.memory[self.pc]; self.pc+=1
        elif op==0x20: self.a=(self.a+self.b)&255; self.flags=1 if self.a==0 else 0
        elif op==0x21: self.a=(self.a-self.b)&255; self.flags=1 if self.a==0 else 0
        elif op==0x30: self.memory[self._addr()]=self.a
        elif op==0x31: self.a=self.memory[self._addr()]
        elif op==0x32: self.memory[self._addr()]=self.b
        elif op==0x33: self.b=self.memory[self._addr()]
        elif op==0x40: self.pc=self._addr()
        elif op==0x50:
            value=self.memory[self.pc]; self.pc+=1; self.flags=1 if self.a==value else 0
        elif op==HALT: self.halted=True; return 'HALTED'
        elif op==0x00: pass
        else: raise ValueError(f'bad opcode 0x{op:02X}')
        return 'OK'
    def run(self, limit=10000):
        for _ in range(limit):
            self.step()
            if self.halted: return
        raise RuntimeError('cycle limit exceeded')
def demo():
    c=CPU(); c.load_program([0x10,5,0x11,3,0x20,0x30,0,2,HALT]); c.run(); print(f'A={c.a} B={c.b} RAM[512]={c.memory[512]} PC={c.pc} STATUS={"HALTED" if c.halted else "RUNNING"}')
if __name__=='__main__':
    import argparse; p=argparse.ArgumentParser(); p.add_argument('--demo',action='store_true'); args=p.parse_args(); demo() if args.demo else print('Use --demo')
