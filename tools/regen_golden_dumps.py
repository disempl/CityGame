"""Регенерация golden dumps для изменённых фаз.

Запуск:
    python tools/regen_golden_dumps.py
"""

import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame
from tests.test_golden_dumps import _render_phase, GOLDEN_DIR, PHASES


def main():
    pygame.init()
    pygame.font.init()
    
    changed = []
    for label in PHASES:
        actual = _render_phase(label)
        golden_path = GOLDEN_DIR / f"{label}.golden.txt"
        
        if golden_path.exists():
            old = golden_path.read_text(encoding="utf-8").split("\n")
            if old != actual:
                changed.append(label)
        
        golden_path.write_text("\n".join(actual), encoding="utf-8")
        print(f"  {label}: {len(actual)} lines")
    
    print(f"\nChanged: {changed}")
    print(f"Golden dumps regenerated: {GOLDEN_DIR}")
    pygame.quit()


if __name__ == "__main__":
    main()
