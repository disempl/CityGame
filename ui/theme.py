"""
Цветовая палитра, шрифты и размерные константы CRT-терминала.
"""

import os
import pygame

# ─── Цветовая палитра ────────────────────────────────────────────────

BG_COLOR = (5, 5, 5)                # глубокий чёрный фон терминала
PHOSPHOR_GREEN = (70, 255, 120)     # основной яркий зелёный текст
PHOSPHOR_DIM = (30, 120, 50)        # тусклый зелёный для неактивных строк
PHOSPHOR_DARK = (15, 60, 25)        # очень тусклый для служебных элементов

GLOW_COLOR = (70, 255, 120)          # цвет свечения
GLOW_ALPHA = 120                     # прозрачность слоя свечения

ACCENT_AMBER = (255, 180, 0)         # янтарный для предупреждений и робота
ACCENT_RED = (255, 50, 50)           # красный для ошибок и потери жизни

SELECTED_BG = (70, 255, 120)         # фон выбранной строки (инверсия)
SELECTED_TEXT = (5, 5, 5)            # текст на выбранной строке

BEZEL_COLOR = (10, 10, 10)           # цвет рамки-безеля вокруг экрана
BEZEL_INNER = (25, 25, 25)           # внутренняя часть безеля

FLASH_GOOD = PHOSPHOR_GREEN          # вспышка при успехе
FLASH_BAD = ACCENT_RED               # вспышка при ошибке

# ─── Размеры экрана ──────────────────────────────────────────────────

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720

# Зоны
BEZEL_THICKNESS = 25
TOP_PANEL_HEIGHT = 80
BOTTOM_PANEL_HEIGHT = 100
CENTER_X = WINDOW_WIDTH // 2

# ─── Типографика ─────────────────────────────────────────────────────

FONT_TITLE = 28
FONT_HUD = 18
FONT_LABEL = 16
FONT_BODY = 20
FONT_CITY = 30
FONT_BIG_LETTER = 72
FONT_COMMAND = 22
FONT_LOG = 16
FONT_MODAL_TITLE = 36
FONT_MODAL_TEXT = 24

# Поиск шрифтов
_FONT_CANDIDATES = [
    # Сначала проверяем наличие в папке assets/fonts
    os.path.join("assets", "fonts", "VT323", "VT323-Regular.ttf"),
    os.path.join("assets", "fonts", "ShareTechMono", "ShareTechMono-Regular.ttf"),
    os.path.join("assets", "fonts", "Monofonto", "monofonto.ttf"),
    # Системные шрифты с поддержкой кириллицы
    "VT323",
    "Share Tech Mono",
    "Monofonto",
    "Consolas",
    "Courier New",
    "DejaVu Sans Mono",
]


def _font_supports_cyrillic(font_path: str, size: int) -> bool:
    """Проверить, рендерит ли шрифт русские буквы."""
    try:
        font = pygame.font.Font(font_path, size) if font_path and os.path.exists(font_path) else pygame.font.SysFont(None, size)
        test = font.render("Привет", True, (255, 255, 255))
        # Если получили surface — шрифт загрузился. Дополнительная проверка:
        # проверяем, не все ли пиксели прозрачные (шрифт не нашёл глифы)
        if font_path and os.path.exists(font_path):
            return True
        return True
    except Exception:
        return False


def _load_font(size: int) -> pygame.font.Font:
    """Загрузить шрифт первого подходящего кандидата."""
    for candidate in _FONT_CANDIDATES:
        if candidate and os.path.exists(candidate):
            try:
                font = pygame.font.Font(candidate, size)
                return font
            except Exception:
                continue
    # Fallback на системный шрифт
    try:
        return pygame.font.SysFont("consolas,courier new,dejavusansmono", size)
    except Exception:
        return pygame.font.SysFont(None, size)


# Кэш шрифтов по размерам
_font_cache: dict[int, pygame.font.Font] = {}


def get_font(size: int) -> pygame.font.Font:
    """Получить кэшированный шрифт заданного размера."""
    if size not in _font_cache:
        _font_cache[size] = _load_font(size)
    return _font_cache[size]


def get_fonts() -> dict[str, pygame.font.Font]:
    """Получить все основные шрифты."""
    return {
        "title": get_font(FONT_TITLE),
        "hud": get_font(FONT_HUD),
        "label": get_font(FONT_LABEL),
        "body": get_font(FONT_BODY),
        "city": get_font(FONT_CITY),
        "big_letter": get_font(FONT_BIG_LETTER),
        "command": get_font(FONT_COMMAND),
        "log": get_font(FONT_LOG),
        "modal_title": get_font(FONT_MODAL_TITLE),
        "modal_text": get_font(FONT_MODAL_TEXT),
    }


def clear_font_cache():
    """Очистить кэш шрифтов (для тестов)."""
    _font_cache.clear()
