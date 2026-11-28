"""Генератор иконки приложения (assets/icon.ico).

Создаёт пиксель-арт иконку 32x32 и 16x16: стилизованный глаз робота
(зелёный круг на чёрном фоне) и упаковывает в ICO-контейнер.

Запуск:
    python tools/generate_icon.py
"""

import io
import os
import struct
import sys

import numpy as np
import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT, "assets")
ICON_PATH = os.path.join(ASSETS_DIR, "icon.ico")


def _create_robot_eye_surface(size: int) -> pygame.Surface:
    """Создаёт pygame.Surface с пиксель-артом глаза робота."""
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 255))  # Чёрный фон

    # Зелёный круг (глаз робота)
    center = size // 2
    radius = int(size * 0.35)
    
    # Рисуем круг пиксельно
    for y in range(size):
        for x in range(size):
            dx = x - center
            dy = y - center
            dist = (dx * dx + dy * dy) ** 0.5
            if dist <= radius:
                # Зелёный цвет
                surf.set_at((x, y), (70, 255, 120, 255))
            elif dist <= radius + 1.5:
                # Тёмно-зелёный контур
                surf.set_at((x, y), (40, 150, 70, 255))
    
    # Добавляем "зрачок" (тёмный квадрат в центре)
    pupil_size = max(2, size // 6)
    pupil_start = center - pupil_size // 2
    for y in range(pupil_start, pupil_start + pupil_size):
        for x in range(pupil_start, pupil_start + pupil_size):
            if 0 <= x < size and 0 <= y < size:
                surf.set_at((x, y), (0, 0, 0, 255))
    
    # Добавляем "рамку" (внешний квадрат)
    frame_color = (70, 255, 120, 255)
    for i in range(size):
        surf.set_at((i, 0), frame_color)
        surf.set_at((i, size - 1), frame_color)
        surf.set_at((0, i), frame_color)
        surf.set_at((size - 1, i), frame_color)
    
    return surf


def _surface_to_png_bytes(surf: pygame.Surface) -> bytes:
    """Конвертирует pygame.Surface в PNG bytes."""
    buf = io.BytesIO()
    pygame.image.save(surf, buf, "PNG")
    return buf.getvalue()


def generate_icon() -> None:
    """Генерирует icon.ico с размерами 16x16 и 32x32."""
    pygame.init()
    pygame.display.set_mode((1, 1), pygame.HIDDEN)
    
    # Создаём поверхности
    surf_16 = _create_robot_eye_surface(16)
    surf_32 = _create_robot_eye_surface(32)
    
    # Конвертируем в PNG
    png_16 = _surface_to_png_bytes(surf_16)
    png_32 = _surface_to_png_bytes(surf_32)
    
    # Формируем ICO-контейнер
    # ICONDIR: 6 bytes
    # - reserved (2): 0
    # - type (2): 1 (ICO)
    # - count (2): number of images
    num_images = 2
    icondir = struct.pack("<HHH", 0, 1, num_images)
    
    # ICONDIRENTRY: 16 bytes per image
    # - width (1): 0 means 256
    # - height (1): 0 means 256
    # - color_count (1): 0 if > 256 colors
    # - reserved (1): 0
    # - planes (2): 1
    # - bit_count (2): 32
    # - bytes_in_res (4): size of PNG data
    # - image_offset (4): offset from beginning of file
    
    data_offset = 6 + 16 * num_images  # ICONDIR + ICONDIRENTRY * count
    
    entry_16 = struct.pack("<BBBBHHII", 16, 16, 0, 0, 1, 32, len(png_16), data_offset)
    entry_32 = struct.pack("<BBBBHHII", 32, 32, 0, 0, 1, 32, len(png_32), data_offset + len(png_16))
    
    # Собираем ICO
    ico_data = icondir + entry_16 + entry_32 + png_16 + png_32
    
    # Сохраняем
    os.makedirs(ASSETS_DIR, exist_ok=True)
    with open(ICON_PATH, "wb") as f:
        f.write(ico_data)
    
    print(f"[ICON] Generated: {ICON_PATH}")
    print(f"[ICON] Size: {len(ico_data)} bytes")
    print(f"[ICON] Images: {num_images} (16x16, 32x32)")
    print(f"[ICON] Magic: {ico_data[:4].hex()}")
    
    pygame.quit()


if __name__ == "__main__":
    generate_icon()
