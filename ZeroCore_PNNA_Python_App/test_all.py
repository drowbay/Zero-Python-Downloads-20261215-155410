import unittest
from mips_core import MIPSCore
from pnna_psx_bios import PNNABootCore,BootPhase
class Tests(unittest.TestCase):
 def test_boot(self):
  c=PNNABootCore();self.assertEqual(len(c.run()),5);self.assertEqual(c.phase,BootPhase.HALTED)
 def test_mips(self):
  c=MIPSCore();c.load([0x24080005,0x24090007,0x01095021]);c.run(3);self.assertEqual(c.regs[10],12)
 def test_zero(self):
  c=MIPSCore();c.load([0x24000001]);c.step();self.assertEqual(c.regs[0],0)
if __name__=='__main__':unittest.main()
