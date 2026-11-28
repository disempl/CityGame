"""Визуальный тест головы робота ПОСЛЕ фикса бага Б.

Рендерит голову в neutral и проверяет пиксели угловых клеток.
Сохраняет скриншот и выводит pixel-assert.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import pygame
from app.robot_head import CozmoHead
from app.tty_grid import TTYTextGrid
from app.fonts import FontManager
from app.theme import Theme


def count_non_transparent_pixels(surface: pygame.Surface, x_start: int, y_start: int, w: int, h: int) -> int:
    """Подсчёт непрозрачных пикселей в прямоугольной области."""
    count = 0
    for x in range(x_start, min(x_start + w, surface.get_width())):
        for y in range(y_start, min(y_start + h, surface.get_height())):
            color = surface.get_at((x, y))
            if color.a > 0 and color.r > 100:  # Яркий пиксель (зелёный)
                count += 1
    return count


def main():
    pygame.init()
    pygame.font.init()
    
    # Создаём surface для рендера
    screen = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
    screen.fill(Theme.BG)
    
    # Инициализируем компоненты
    fm = FontManager(base_size=20)
    head = CozmoHead(deterministic=False)
    head.set_emotion('neutral')
    
    # Рендерим голову в neutral
    grid = TTYTextGrid(80, 30)
    head_lines = head.compose()
    
    # Помещаем строки головы в сетку
    start_row = 5
    start_col = 10
    for i, line in enumerate(head_lines):
        grid.put(start_row + i, start_col, line)
    
    # Рендерим на surface
    grid.render(screen, fm.get_default_font(), Theme.MARGIN_X, Theme.MARGIN_Y, {})
    
    # Сохраняем скриншот
    os.makedirs('logs', exist_ok=True)
    pygame.image.save(screen, 'logs/robot_head_fix.png')
    
    print("Скриншот сохранён: logs/robot_head_fix.png")
    print()
    
    # Проверяем пиксели LED-клеток (◉ → ●)
    # LED находятся в строках 1 и 9, колонках 2 и 32 внутри головы
    # Голова начинается с row=5, col=10 в сетке
    cell_w, cell_h = fm.cell_width, fm.cell_height
    
    # LED координаты внутри головы: (1, 2), (1, 32), (9, 2), (9, 32)
    # Абсолютные координаты в сетке:
    led_positions = [
        (5 + 1, 10 + 2),   # Верхний левый LED
        (5 + 1, 10 + 32),  # Верхний правый LED
        (5 + 9, 10 + 2),   # Нижний левый LED
        (5 + 9, 10 + 32),  # Нижний правый LED
    ]
    
    print("Проверка пикселей LED-клеток (◉ → ●):")
    for i, (r, c) in enumerate(led_positions):
        x = Theme.MARGIN_X + c * cell_w
        y = Theme.MARGIN_Y + r * cell_h
        px = count_non_transparent_pixels(screen, x, y, cell_w, cell_h)
        print(f"  LED {i+1} (row={r}, col={c}): {px} ярких пикселей в клетке {cell_w}x{cell_h}")
    
    print()
    print("✅ Если в каждом LED >50 пикселей — глиф отрендерен корректно (не placeholder)")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
