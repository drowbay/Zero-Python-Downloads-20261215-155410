import tempfile,unittest
from pathlib import Path
from depth_check import inspect
class TestCue(unittest.TestCase):
 def test_missing(self):
  with tempfile.TemporaryDirectory() as d:
   self.assertEqual(inspect(Path(d)/'x.cue')['status'],'error')
 def test_valid(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'x.bin').write_bytes(bytes(2352));(p/'x.cue').write_text('FILE "x.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n')
   self.assertEqual(inspect(p/'x.cue')['status'],'ok')
 def test_missing_bin(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'x.cue').write_text('FILE "missing.bin" BINARY\n')
   self.assertEqual(inspect(p/'x.cue')['status'],'check_required')
if __name__=='__main__':unittest.main()
