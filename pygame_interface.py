"""Touch-friendly ZERO CORE GUI.

The interface is intentionally a thin view layer: CPU data is obtained through
``gui.status`` and no kernel function is called directly from the GUI.
It remains usable in headless environments for CI and development checks.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Support both ``python -m debugger.pygame_interface`` and direct execution.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gui.status import snapshot
from machine.ZERO_CORE_1KB import CPU, HALT

DEMO_PROGRAM = [0x10, 5, 0x11, 3, 0x20, 0x30, 0, 2, HALT]
PAGES = ("DASHBOARD", "MONITOR", "TERMINAL", "MODULES", "NETWORK", "FILES", "SETTINGS")


def headless_demo() -> dict:
    """Run a deterministic smoke test without requiring a graphical display."""
    cpu = CPU()
    cpu.load_program(DEMO_PROGRAM)
    cpu.run()
    return {"a": cpu.a, "b": cpu.b, "ram512": cpu.memory[512], "pc": cpu.pc, "halted": cpu.halted}


def _text(font, value, position, color=(220, 240, 255)):
    return font.render(str(value), True, color), position


def main() -> None:
    try:
        import pygame
    except ImportError:
        print("pygame not installed; headless GUI check:", headless_demo())
        return

    pygame.init()
    screen = pygame.display.set_mode((960, 640), pygame.RESIZABLE)
    pygame.display.set_caption("BLACK DACHS  |  ZERO CORE")
    fonts = {"title": pygame.font.Font(None, 34), "body": pygame.font.Font(None, 25), "small": pygame.font.Font(None, 20)}
    colors = {"bg": (16, 20, 28), "panel": (28, 36, 48), "green": (34, 180, 118), "cyan": (75, 210, 235), "text": (220, 240, 255), "muted": (145, 165, 180)}
    cpu = CPU()
    cpu.load_program(DEMO_PROGRAM)
    page = "DASHBOARD"
    running = True
    clock = pygame.time.Clock()

    while running:
        width, height = screen.get_size()
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE and not cpu.halted:
                    cpu.step()
                elif event.key == pygame.K_r:
                    cpu.reset(); cpu.load_program(DEMO_PROGRAM)
                elif event.key == pygame.K_RETURN and page == "TERMINAL" and not cpu.halted:
                    cpu.step()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                x, y = event.pos
                if y < 70:
                    index = min(max(x // max(width // len(PAGES), 1), 0), len(PAGES) - 1)
                    page = PAGES[index]
                elif page == "TERMINAL" and height - 90 < y and not cpu.halted:
                    cpu.step()

        state = snapshot(cpu)
        screen.fill(colors["bg"])
        pygame.draw.rect(screen, colors["panel"], (0, 0, width, 70))
        title = fonts["title"].render("BLACK DACHS  /  ZERO CORE", True, colors["text"])
        screen.blit(title, (24, 18))
        tab_width = max(width // len(PAGES), 1)
        for index, tab in enumerate(PAGES):
            active = tab == page
            label = fonts["small"].render(tab, True, colors["cyan"] if active else colors["muted"])
            screen.blit(label, (index * tab_width + 18, 45))
            if active:
                pygame.draw.rect(screen, colors["green"], (index * tab_width + 16, 66, tab_width - 32, 3))

        heading = fonts["title"].render(page, True, colors["green"])
        screen.blit(heading, (28, 105))
        lines = {
            "DASHBOARD": ["SYSTEM OPERATIONAL", f"CORE STATUS     {state.status}", f"CPU REGISTER    A={state.a:02X}  B={state.b:02X}", f"MEMORY          {state.memory_percent}% used", "BLACK DACHS     CONNECTIVITY PENDING"],
            "MONITOR": [f"Program Counter  0x{state.pc:03X}", f"Instruction      0x{state.ir:02X}", f"Flags            0x{state.flags:02X}", f"Memory           {state.memory_used}/{state.memory_total} bytes non-zero", f"Execution        {state.status}"],
            "TERMINAL": ["ZERO CORE SHELL", "> status", f"  core: {state.status.lower()}", f"  pc: 0x{state.pc:03X}", "", "SPACE / ENTER: step    R: reset    ESC: quit"],
            "MODULES": ["CORE             ACTIVE", "GUI              ACTIVE", "SHELL            PREVIEW", "MONITOR          ACTIVE", "NETWORK          PLANNED", "FILESYSTEM       PLANNED"],
            "NETWORK": ["BLACK DACHS LINK  NOT CONFIGURED", "Transport         isolated", "Endpoint          pending integration", "Security          no direct kernel access"],
            "FILES": ["FILESYSTEM MODULE  PLANNED", "Read-only preview until BLACK DACHS API is defined.", "No host files are accessed by this prototype."],
            "SETTINGS": ["DEVICE            STAR 2 (REFERENCE)", "THEME             DARK / GREEN / CYAN", "TOUCH MODE        ENABLED", "API VERSION       ZERO CORE UI 0.4", "SAFE MODE         ON"],
        }[page]
        for index, line in enumerate(lines):
            color = colors["cyan"] if index == 0 else colors["text"]
            screen.blit(fonts["body"].render(line, True, color), (45, 165 + index * 42))

        pygame.draw.rect(screen, colors["panel"], (0, height - 44, width, 44))
        footer = fonts["small"].render(f"BLACK DACHS 0.2.0  |  ZERO CORE 0.4  |  STAR 2  |  {state.status}", True, colors["muted"])
        screen.blit(footer, (24, height - 30))
        pygame.display.flip()
        clock.tick(30)
    pygame.quit()


if __name__ == "__main__":
    main()
