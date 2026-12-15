"""Optional visual debugger. Headless import and demo work without pygame."""
import sys
from pathlib import Path

# Allow both `python -m debugger.pygame_interface` and
# `python debugger/pygame_interface.py` from the project root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.ZERO_CORE_1KB import CPU
def headless_demo():
    c=CPU(); c.load_program([0x10,5,0x11,3,0x20,0x30,0,2,0xF0]); c.run(); return {'a':c.a,'b':c.b,'ram512':c.memory[512],'pc':c.pc,'halted':c.halted}
def main():
    try: import pygame
    except ImportError: print('pygame not installed; headless debugger check:',headless_demo()); return
    pygame.init(); screen=pygame.display.set_mode((640,480)); pygame.display.set_caption('ZERO CORE v0.3 Debugger'); font=pygame.font.Font(None,28); c=CPU(); c.load_program([0x10,5,0x11,3,0x20,0x30,0,2,0xF0]); clock=pygame.time.Clock(); running=True
    while running:
        for e in pygame.event.get(): running = e.type != pygame.QUIT
        screen.fill((16,20,32)); lines=[f'A: {c.a:02X}  B: {c.b:02X}  PC: {c.pc:03X}',f'IR: {c.ir:02X}  FLAGS: {c.flags:02X}',f'RAM[512]: {c.memory[512]:02X}', 'SPACE: step   R: run   ESC: quit']
        for i,line in enumerate(lines): screen.blit(font.render(line,True,(220,240,255)),(24,24+i*36))
        pygame.display.flip(); clock.tick(30)
    pygame.quit()
if __name__=='__main__': main()
