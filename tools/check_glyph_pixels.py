"""Проверка глифа ◉ (U+25C9) по пикселям, не по метрикам.

Сравнивает пиксели ◉ с пикселями заведомо отсутствующего глифа (U+10FFFF).
Если пиксели идентичны — ◉ показывается как placeholder = баг подтверждён.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame
from app.fonts import FontManager


def count_non_transparent_pixels(surface: pygame.Surface) -> int:
    """Подсчёт непрозрачных пикселей на surface."""
    count = 0
    for x in range(surface.get_width()):
        for y in range(surface.get_height()):
            color = surface.get_at((x, y))
            if color.a > 0:  # Непрозрачный пиксель
                count += 1
    return count


def get_pixel_pattern(surface: pygame.Surface) -> list:
    """Получить паттерн пикселей (True=непрозрачный, False=прозрачный)."""
    pattern = []
    for y in range(surface.get_height()):
        row = []
        for x in range(surface.get_width()):
            color = surface.get_at((x, y))
            row.append(color.a > 0)
        pattern.append(row)
    return pattern


def main():
    import sys
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    
    pygame.init()
    pygame.font.init()
    
    fm = FontManager(base_size=20)
    font = fm.get_default_font()
    
    print(f"Шрифт: {fm._base_path}")
    print(f"Размер клетки: {fm.cell_width}x{fm.cell_height}")
    print()
    
    # Рендерим три символа
    test_char = '◉'  # U+25C9
    control_char = '●'  # U+25CF (должен быть)
    placeholder_char = chr(0x10FFFF)  # Заведомо отсутствующий глиф
    
    surf_test = font.render(test_char, True, (255, 255, 255))
    surf_control = font.render(control_char, True, (255, 255, 255))
    surf_placeholder = font.render(placeholder_char, True, (255, 255, 255))
    
    # Подсчёт пикселей
    px_test = count_non_transparent_pixels(surf_test)
    px_control = count_non_transparent_pixels(surf_control)
    px_placeholder = count_non_transparent_pixels(surf_placeholder)
    
    print(f"'{test_char}' (U+{ord(test_char):04X}): {surf_test.get_width()}x{surf_test.get_height()}, {px_test} непрозрачных пикселей")
    print(f"'{control_char}' (U+{ord(control_char):04X}): {surf_control.get_width()}x{surf_control.get_height()}, {px_control} непрозрачных пикселей")
    print(f"placeholder (U+10FFFF): {surf_placeholder.get_width()}x{surf_placeholder.get_height()}, {px_placeholder} непрозрачных пикселей")
    print()
    
    # Сравнение паттернов
    pattern_test = get_pixel_pattern(surf_test)
    pattern_placeholder = get_pixel_pattern(surf_placeholder)
    pattern_control = get_pixel_pattern(surf_control)
    
    identical_to_placeholder = (pattern_test == pattern_placeholder)
    identical_to_control = (pattern_test == pattern_control)
    
    print("Сравнение паттернов:")
    print(f"  ◉ == placeholder (U+10FFFF): {identical_to_placeholder}")
    print(f"  ◉ == ● (U+25CF): {identical_to_control}")
    print()
    
    if identical_to_placeholder:
        print("❌ БАГ ПОДТВЕРЖДЁН: ◉ рендерится как placeholder (пиксели идентичны)")
        return 1
    else:
        print("✅ ◉ рендерится корректно (пиксели отличаются от placeholder)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
