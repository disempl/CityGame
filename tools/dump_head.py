"""Простой дамп головы для проверки."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from app.robot_head import CozmoHead


def main():
    head = CozmoHead(deterministic=False)
    head.set_emotion('neutral')
    
    lines = head.compose()
    
    print("Дамп головы (neutral):")
    print()
    for i, line in enumerate(lines):
        print(f"{i:2d}: {line}")
    
    print()
    print(f"Длина строки: {len(lines[0])}")
    print(f"Количество строк: {len(lines)}")
    
    # Проверяем LED
    print()
    print("LED строки (2 и 8):")
    print(f"  Строка 2: '{lines[2]}'")
    print(f"  Строка 8: '{lines[8]}'")
    
    # Проверяем символы в позициях LED
    print()
    print("Символы в позициях LED (col 2 и 32):")
    print(f"  [2][2] = '{lines[2][2]}' (U+{ord(lines[2][2]):04X})")
    print(f"  [2][32] = '{lines[2][32]}' (U+{ord(lines[2][32]):04X})")
    print(f"  [8][2] = '{lines[8][2]}' (U+{ord(lines[8][2]):04X})")
    print(f"  [8][32] = '{lines[8][32]}' (U+{ord(lines[8][32]):04X})")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
