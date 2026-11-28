"""TTYTextGrid — клеточная символьная сетка для терминального рендеринга.

Каждая клетка = (char, fg_color, bg_color) или None.
В одной клетке — один символ. Наложений по построению быть не может.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import pygame
from pygame.font import Font
from pygame.surface import Surface
from pygame import Color

from .theme import Theme


Cell = Optional[Tuple[str, Color, Color]]
Grid = List[List[Cell]]


class TTYTextGrid:
    """Клеточная символьная сетка TTY-стиля."""

    # Символы псевдографики (ASCII-safe)
    CORNER = "+"
    HORZ = "-"
    VERT = "|"

    def __init__(
        self,
        cols: int,
        rows: int,
        fg: Color | None = None,
        bg: Color | None = None,
    ) -> None:
        self.cols = cols
        self.rows = rows
        self._grid: Grid = [[None] * cols for _ in range(rows)]
        self._bg: Grid = [[None] * cols for _ in range(rows)]
        self._default_fg = fg or Color(70, 255, 120)  # GREEN
        self._default_bg = bg or Color(5, 5, 5)  # BG

    # ------------------------------------------------------------------ #
    # Очистка
    # ------------------------------------------------------------------ #

    def clear(self) -> None:
        """Очищает сетку (символы), фон тоже."""
        self._grid = [[None] * self.cols for _ in range(self.rows)]
        self._bg = [[None] * self.cols for _ in range(self.rows)]

    # ------------------------------------------------------------------ #
    # Запись текста
    # ------------------------------------------------------------------ #

    def put(
        self,
        row: int,
        col: int,
        text: str,
        fg: Color | None = None,
        bg: Color | None = None,
    ) -> None:
        """Кладёт текст по клеткам, начиная с (row, col).

        Обрезает по правой границе. Не падает при выходе за rows/cols.
        Последняя запись побеждает.
        """
        if row < 0 or row >= self.rows:
            return
        color_fg = fg or self._default_fg
        color_bg = bg or self._default_bg
        for i, ch in enumerate(text):
            c = col + i
            if c < 0 or c >= self.cols:
                continue
            self._grid[row][c] = (ch, color_fg, color_bg)
            self._bg[row][c] = color_bg

    def put_right(
        self,
        row: int,
        col_from_right: int,
        text: str,
        fg: Color | None = None,
        bg: Color | None = None,
    ) -> None:
        """Прижать текст вправо от col_from_right (отсчёт справа)."""
        width = len(text)
        col = self.cols - col_from_right
        if col < 0:
            # Текст шире правой части — обрезаем начало
            col = 0
            text = text[: self.cols]
        else:
            if col + width > self.cols:
                text = text[: self.cols - col]
        self.put(row, col, text, fg, bg)

    def center(
        self,
        row: int,
        text: str,
        fg: Color | None = None,
        bg: Color | None = None,
    ) -> None:
        """Центрировать текст в строке row."""
        if row < 0 or row >= self.rows:
            return
        color_fg = fg or self._default_fg
        offset = (self.cols - len(text)) // 2
        self.put(row, max(0, offset), text, color_fg, bg)

    # ------------------------------------------------------------------ #
    # Линии и рамки
    # ------------------------------------------------------------------ #

    def hline(
        self,
        row: int,
        c1: int,
        c2: int,
        fg: Color | None = None,
    ) -> None:
        """Горизонтальная линия символом '-' от c1 до c2-1."""
        if row < 0 or row >= self.rows:
            return
        color_fg = fg or self._default_fg
        start = max(0, c1)
        end = min(self.cols, c2)
        for c in range(start, end):
            self._grid[row][c] = (self.HORZ, color_fg, None)

    def vline(
        self,
        col: int,
        r1: int,
        r2: int,
        fg: Color | None = None,
    ) -> None:
        """Вертикальная линия символом '|' от r1 до r2-1."""
        if col < 0 or col >= self.cols:
            return
        color_fg = fg or self._default_fg
        start = max(0, r1)
        end = min(self.rows, r2)
        for r in range(start, end):
            self._grid[r][col] = (self.VERT, color_fg, None)

    def frame(
        self,
        r1: int,
        c1: int,
        r2: int,
        c2: int,
        fg: Color | None = None,
    ) -> None:
        """Рамка из '+' '-' '|' по периметру.

        Углы рисуются ПОСЛЕ горизонталей/вертикалей чтобы '+' переписал '-' и '|'.
        """
        color_fg = fg or self._default_fg
        # Горизонтали
        self.hline(r1, c1, c2, color_fg)
        self.hline(r2 - 1, c1, c2, color_fg)
        # Вертикали
        self.vline(c1, r1, r2, color_fg)
        self.vline(c2 - 1, r1, r2, color_fg)
        # Углы — перепишут '|' и '-' на '+'
        corners = [(r1, c1), (r1, c2 - 1), (r2 - 1, c1), (r2 - 1, c2 - 1)]
        for cr, cc in corners:
            if 0 <= cr < self.rows and 0 <= cc < self.cols:
                self._grid[cr][cc] = (self.CORNER, color_fg, None)

    # ------------------------------------------------------------------ #
    # Фон для выбранной строки
    # ------------------------------------------------------------------ #

    def fill_row_bg(
        self,
        row: int,
        c1: int,
        c2: int,
        bg: Color,
        fg: Color | None = None,
    ) -> None:
        """Закрашивает фон строки для selected-эффекта."""
        if row < 0 or row >= self.rows:
            return
        color_fg = fg or Color(0, 0, 0)
        start = max(0, c1)
        end = min(self.cols, c2)
        for c in range(start, end):
            self._bg[row][c] = bg
            # Если была клетка с текстом — обновить fg
            cell = self._grid[row][c]
            if cell is not None:
                ch, orig_fg, _ = cell
                self._grid[row][c] = (ch, color_fg, bg)

    # ------------------------------------------------------------------ #
    # Стилизованный текст
    # ------------------------------------------------------------------ #

    def put_styled(
        self,
        row: int,
        col: int,
        segments: list[tuple[str, Color]],
    ) -> None:
        """Кладёт стилизованный текст.

        segments = [(text, color), (text, color), ...]
        Кладёт куски подряд начиная с col. Каждый кусок своим цветом.
        """
        current_col = col
        for text, color in segments:
            self.put(row, current_col, text, fg=color)
            current_col += len(text)

    # ------------------------------------------------------------------ #
    # Линии с расширенной псевдографикой
    # ------------------------------------------------------------------ #

    def hline_single(
        self,
        row: int,
        c1: int,
        c2: int,
        fg: Color | None = None,
    ) -> None:
        """Одинарный разделитель символом "─" (U+2500) от c1 до c2-1."""
        if row < 0 or row >= self.rows:
            return
        color_fg = fg or self._default_fg
        start = max(0, c1)
        end = min(self.cols, c2)
        for c in range(start, end):
            self._grid[row][c] = ("\u2500", color_fg, None)

    def hline_double(
        self,
        row: int,
        c1: int,
        c2: int,
        fg: Color | None = None,
    ) -> None:
        """Горизонтальная двойная линия символом '=' от c1 до c2-1."""
        if row < 0 or row >= self.rows:
            return
        color_fg = fg or self._default_fg
        start = max(0, c1)
        end = min(self.cols, c2)
        for c in range(start, end):
            self._grid[row][c] = ("═", color_fg, None)

    # ------------------------------------------------------------------ #
    # Экспорт
    # ------------------------------------------------------------------ #

    def dump(self) -> List[str]:
        """Возвращает список строк сетки (rstrip)."""
        lines: List[str] = []
        for r in range(self.rows):
            line_chars: List[str] = []
            for c in range(self.cols):
                cell = self._grid[r][c]
                if cell is not None:
                    ch, _, _ = cell
                    line_chars.append(ch)
                else:
                    line_chars.append(" ")
            lines.append("".join(line_chars).rstrip())
        return lines

    def render(
        self,
        surface: Surface,
        font: Font,
        origin_x: int,
        origin_y: int,
        glyph_cache: dict | None = None,
    ) -> dict:
        """Блитит сетку на surface. Возвращает glyph_cache."""
        if glyph_cache is None:
            glyph_cache = {}

        cell_w, cell_h = self._measure_cell_size(font)

        for r in range(self.rows):
            for c in range(self.cols):
                cell = self._grid[r][c]
                if cell is None:
                    continue
                ch, fg_color, bg_color = cell

                # Фикс бага Б: ◉ (U+25C9) рендерится как placeholder в Consolas.
                # Заменяем на ● (U+25CF) только при blit, текстовые дампы не изменены.
                if ch == '\u25C9':  # ◉
                    ch = '\u25CF'  # ●

                x = origin_x + c * cell_w
                y = origin_y + r * cell_h

                # Фон клетки
                if bg_color is not None:
                    bg_surf = pygame.Surface((cell_w, cell_h), pygame.SRCALPHA)
                    bg_surf.fill(bg_color)
                    bg_surf.set_alpha(180)  # полупрозрачный
                    surface.blit(bg_surf, (x, y))

                # Символ
                key = (ch, tuple(fg_color))
                if key not in glyph_cache:
                    glyph_surf = font.render(
                        ch, True, Color(*fg_color)
                    )
                    glyph_cache[key] = glyph_surf
                surface.blit(glyph_cache[key], (x, y))

        return glyph_cache

    @staticmethod
    def _measure_cell_size(font: Font) -> Tuple[int, int]:
        """Размер клетки из шрифта."""
        m_surf = font.render("M", True, (255, 255, 255))
        w = m_surf.get_width()
        h = font.get_height()
        return max(w, 1), max(h, 1)
