"""Минимальная цветовая и размерная тема для Pygame-интерфейса."""

from __future__ import annotations


class Theme:
    """Параметры отображения."""

    WIDTH = 1280
    HEIGHT = 720
    FPS = 60

    BG = (5, 5, 5)

    GREEN = (70, 255, 120)
    GREEN_DIM = (30, 120, 50)
    GREEN_DARK = (15, 60, 25)

    AMBER = (255, 180, 0)
    AMBER_DIM = (140, 100, 0)
    RED = (255, 50, 50)

    # Action row colors (selected state)
    ACTION_SELECTED_BG = (0, 180, 60)
    ACTION_SELECTED_FG = (0, 0, 0)

    MARGIN_X = 60
    MARGIN_Y = 50

    # --- Границы зон ---
    HEADER_TOP = MARGIN_Y                        # 50
    HEADER_LINE_HEIGHT = 28                      # высота одной строки в шапке

    CENTER_TOP = MARGIN_Y + 200                  # 250
    CENTER_LINE_HEIGHT = 26                      # высота строки в центре

    FOOTER_TOP = 460                             # фиксированная точка старта footer
    FOOTER_BOTTOM = HEIGHT - MARGIN_Y            # 670
    FOOTER_LINE_HEIGHT = 30                      # высота строки в подвале

    # --- CRT-эффекты ---
    SCANLINE_SPACING = 3
    SCANLINE_ALPHA = 70
    VIGNETTE_STRENGTH = 0.55
    FLICKER_ALPHA = 12
    FLICKER_CHANCE = 0.05
    GLOW_ALPHA = 90
    GLOW_OFFSET = 1

    FONT_TITLE = 32
    FONT_LARGE = 26
    FONT_NORMAL = 22
    FONT_SMALL = 18
    FONT_TINY = 14
    FONT_BIG_LETTER = 64

    # Целевые диапазоны размеров сетки
    # Consolas: size 20 → rows=31, cols=105 (в margins)
    # size 15 → rows=41, cols=145
    ROWS_MIN = 30
    ROWS_MAX = 50
    COLS_MIN = 80
    COLS_MAX = 150

    @classmethod
    def find_best_cell_size(cls, width: int = WIDTH, height: int = HEIGHT) -> tuple[int, int]:
        """Найти наибольший размер шрифта, при котором cols/rows в диапазоне.

        Учитывает margins — как делает Renderer.
        Возвращает (cell_w, cell_h) для оптимального размера шрифта.
        """
        # Ленивый импорт для избежания circular import
        import pygame
        from .fonts import FontManager

        if not pygame.font.get_init():
            pygame.font.init()

        # Renderer использует площадь внутри margins
        play_w = width - 2 * cls.MARGIN_X
        play_h = height - 2 * cls.MARGIN_Y

        # Итерируем от большого к маленькому размеру
        for size in range(40, 4, -1):
            fm = FontManager(base_size=size)
            cell_w = fm.cell_width
            cell_h = fm.cell_height

            if cell_w == 0 or cell_h == 0:
                continue

            rows = play_h // cell_h
            cols = play_w // cell_w

            if cls.ROWS_MIN <= rows <= cls.ROWS_MAX and cls.COLS_MIN <= cols <= cls.COLS_MAX:
                return (cell_w, cell_h)

        # Fallback — size 20
        fm = FontManager(base_size=20)
        return (fm.cell_width, fm.cell_height)
