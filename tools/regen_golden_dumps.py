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
            # splitlines() — та же семантика чтения, что в тестах
            # (review-0002 finding 7: trailing newline больше не шумит)
            old = golden_path.read_text(encoding="utf-8").splitlines()
            if old != actual:
                changed.append(label)
        
        # Trailing newline — как в остальных файлах репозитория;
        # splitlines() читает его обратно без лишней пустой строки
        golden_path.write_text("\n".join(actual) + "\n", encoding="utf-8")
        print(f"  {label}: {len(actual)} lines")
    
    print(f"\nChanged: {changed}")
    print(f"Golden dumps regenerated: {GOLDEN_DIR}")
    pygame.quit()


if __name__ == "__main__":
    main()
