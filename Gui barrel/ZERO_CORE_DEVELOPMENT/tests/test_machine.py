import sys
import unittest
sys.path.insert(0, '.')
from machine.ZERO_CORE_1KB import CPU

class MachineTests(unittest.TestCase):
    def test_golden_program(self):
        c = CPU()
        c.load_program([0x10, 5, 0x11, 3, 0x20, 0x30, 0, 2, 0xF0])
        c.run()
        self.assertEqual((c.a, c.b, c.memory[512], c.pc, c.halted), (8, 3, 8, 137, True))

    def test_reset_and_memory_bounds(self):
        c = CPU()
        c.load_program([0x10, 9])
        c.step()
        c.reset()
        self.assertEqual((c.a, c.pc), (0, 128))
        with self.assertRaises(ValueError):
            c.load_program([0] * 1000)

if __name__ == '__main__':
    unittest.main()
