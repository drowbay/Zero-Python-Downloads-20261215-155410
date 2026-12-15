import unittest
import tempfile
import subprocess
import sys
from pathlib import Path
from mips_core import MIPSCore
from pnna_psx_bios import PNNABootCore, BootPhase
from disc_check import check

class Tests(unittest.TestCase):
    def test_boot(self):
        c=PNNABootCore(); self.assertEqual(len(c.run()),5)
        self.assertEqual(c.phase,BootPhase.HALTED)
        c.advance(); self.assertEqual(len(c.trace),5)
        self.assertEqual(len(c.cpu.memory),2*1024*1024)
    def test_invalid_ram(self):
        with self.assertRaises(ValueError): PNNABootCore(ram_bytes=-1).run()
    def test_mips(self):
        c=MIPSCore(); c.load([0x24080005,0x24090007,0x01095021]); c.run(3)
        self.assertEqual(c.regs[10],12)
    def test_zero(self):
        c=MIPSCore(); c.load([0x24000001]); c.step(); self.assertEqual(c.regs[0],0)
    def test_negative_pc(self):
        c=MIPSCore(pc=-4)
        with self.assertRaises(ValueError): c.step()
    def test_atomic_load(self):
        c=MIPSCore(); before=bytes(c.memory)
        for words,addr in [([0],-4),([0],1),([0,2**32],0),([0],65536)]:
            with self.assertRaises(ValueError): c.load(words,addr)
            self.assertEqual(bytes(c.memory),before)
    def test_halted(self):
        c=MIPSCore(halted=True); c.run(); self.assertEqual(c.pc,0)
    def test_negative_steps(self):
        with self.assertRaises(ValueError): MIPSCore().run(-1)
    def test_wrap(self):
        c=MIPSCore();c.load([0x2408ffff,0x25090001]);c.run(2)
        self.assertEqual(c.regs[8],0xffffffff);self.assertEqual(c.regs[9],0)
    def test_unknown(self):
        c=MIPSCore(); c.load([0xffffffff])
        with self.assertRaises(NotImplementedError): c.step()
    def test_disc(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); cue=root/'test.cue'; data=root/'test disc.bin'
            cue.write_text('FILE "test disc.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n')
            with self.assertRaises(FileNotFoundError): check(cue)
            data.write_bytes(b'')
            with self.assertRaises(ValueError): check(cue)
            data.write_bytes(bytes(2352));self.assertEqual(check(cue)[0]['sector_bytes'],2352)
            core=PNNABootCore(cue=str(cue)); core.run();self.assertEqual(len(core.disc_files),1)
            data.write_bytes(bytes(2353))
            with self.assertRaises(ValueError): check(cue)
            cue.write_text('FILE "test disc.bin" BINARY\n TRACK 01 MODE1/2048\n')
            data.write_bytes(bytes(2048));self.assertEqual(check(cue)[0]['sector_bytes'],2048)
    def test_bad_cue(self):
        with tempfile.TemporaryDirectory() as d:
            cue=Path(d)/'x.cue'
            for content in ['', 'FILE "a.wav" WAVE', 'TRACK 01 AUDIO']:
                cue.write_text(content)
                with self.assertRaises(ValueError): check(cue)
    def test_cli(self):
        script=Path(__file__).with_name('pnna_start.py')
        result=subprocess.run([sys.executable,str(script)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        import json
        self.assertEqual(json.loads(result.stdout)['mips_demo_result'],12)
        result=subprocess.run([sys.executable,str(script),'--cue','/nonexistent/missing.cue'],capture_output=True,text=True)
        self.assertEqual(result.returncode,1)
        self.assertNotIn('Traceback',result.stderr)

if __name__=='__main__': unittest.main(verbosity=2)
