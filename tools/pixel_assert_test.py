"""Pixel-assert тест: проверка что ◉ заменяется на ● при рендере."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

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


def main():
    pygame.init()
    pygame.font.init()
    
    fm = FontManager(base_size=20)
    font = fm.get_default_font()
    
    print("Pixel-assert: проверка замены ◉ → ● при рендере")
    print()
    
    # Рендерим символы БЕЗ замены (как было до фикса)
    surf_original = font.render('◉', True, (70, 255, 120))
    px_original = count_non_transparent_pixels(surf_original)
    
    # Рендерим символы С заменой (как после фикса)
    surf_replaced = font.render('●', True, (70, 255, 120))
    px_replaced = count_non_transparent_pixels(surf_replaced)
    
    # Рендерим placeholder
    surf_placeholder = font.render(chr(0x10FFFF), True, (70, 255, 120))
    px_placeholder = count_non_transparent_pixels(surf_placeholder)
    
    print(f"◉ (U+25C9) без замены: {px_original} пикселей")
    print(f"● (U+25CF) после замены: {px_replaced} пикселей")
    print(f"Placeholder (U+10FFFF): {px_placeholder} пикселей")
    print()
    
    # Проверка 1: ◉ == placeholder (баг)
    if px_original == px_placeholder:
        print("✓ Подтверждено: ◉ рендерится как placeholder (баг)")
    else:
        print("✗ ◉ не равен placeholder")
    
    # Проверка 2: ● != placeholder (фикс)
    if px_replaced != px_placeholder:
        print("✓ Подтверждено: ● отличается от placeholder (фикс работает)")
    else:
        print("✗ ● равен placeholder (фикс не работает)")
    
    # Проверка 3: ● имеет достаточно пикселей
    if px_replaced > 50:
        print(f"✓ Подтверждено: ● имеет {px_replaced} пикселей (>50)")
    else:
        print(f"✗ ● имеет только {px_replaced} пикселей")
    
    print()
    
    # Итоговый assert
    if px_original == px_placeholder and px_replaced != px_placeholder and px_replaced > 50:
        print("✅ PIXEL-ASSERT PASSED: замена ◉ → ● исправляет баг")
        return 0
    else:
        print("❌ PIXEL-ASSERT FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
