class SimulationClock:
    def __init__(self, hz=10): self.hz=hz; self.cycles=0
    @property
    def seconds(self): return self.cycles/self.hz
    def tick(self): self.cycles += 1; return self.cycles
