"""FontManager — загрузка ОДИНРАЗ моноширинного шрифта с кириллицей.

ИСПОЛЬЗУЕТСЯ: Рендерер И виджеты — ОДИН общий FontManager.
НЕ возвращается пропорциональный шрифт, даже если pygame пытается.
"""

from __future__ import annotations

import os
from typing import Dict, List, Tuple

import pygame
from pygame.font import Font
from pygame.surface import Surface

from .theme import Theme


# --------------------------------------------------------------------------- #
# Исключения
# --------------------------------------------------------------------------- #


class FontError(RuntimeError):
    """Не удалось найти подходящий моноширинный шрифт с кириллицей."""


# Глифы псевдографики, необходимые для TTY-сетки (рамки, блоки, точки).
# Также включаем все символы из эмоций головы (compose_static).
BOX_GLYPHS = (
    "█▀▄░▒▓╗╚╝═║╣◉○●▪▐▌"  # базовые
    "\u2554\u2557\u00d7\u25bc"  # ╔ ╗ × ▼  (рамка головы + эмоции)
)


# --------------------------------------------------------------------------- #
# Моноширинный FontManager
# --------------------------------------------------------------------------- #


class FontManager:
    """Загружает ОДИН моноширинный шрифт и создаёт алиасы по размерам."""

    # Приоритетные имена / пути (Windows-ориентированные + кроссплатформенные)
    # data/font.ttf может быть пропорциональным — ставим в конец
    _CANDIDATES: List[str] = [
        "C:/Windows/Fonts/Consolas.ttf",
        "C:/Windows/Fonts/cour.ttf",
        "C:/Windows/Fonts/courie.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "data/font.ttf",
    ]

    # Системные match_font имена (работают кроссплатформенно)
    _MATCH_NAMES: List[str] = [
        "consolas",
        "couriernew",
        "courier new",
        "dejavusansmono",
        "lucidaconsole",
        "monospace",
    ]

    def __init__(self, base_size: int = 20) -> None:
        # Инициализируем pygame.font если не сделано
        if not pygame.font.get_init():
            pygame.font.init()

        self._base_path: str = ""  # Путь к файлу шрифта для алиасов

        # 1. Собрать список кандидатов (только полные пути)
        candidates: List[str] = []

        # Сначала match_font имена (они всегда возвращают путь если нашли)
        for name in self._MATCH_NAMES:
            path = pygame.font.match_font(name)
            if path and path not in candidates:
                candidates.append(path)

        # Затем файлы — но только если не duplicates
        for c in self._CANDIDATES:
            if os.path.exists(c) and c not in candidates:
                candidates.append(c)

        # 2. Попробовать каждый кандидат
        for cand in candidates:
            try:
                font = pygame.font.Font(cand, base_size)
                if self._is_monospace_with_cyrillic(font):
                    cell_w, cell_h = self._measure_cell(font)
                    # 3.7a: проверяем псевдографику
                    self._has_box_glyphs(font, cell_w)
                    self._base_font = font
                    self._base_path = cand  # Запоминаем путь
                    self._cell_width, self._cell_height = (cell_w, cell_h)
                    self._aliases: Dict[str, Font] = {}
                    self._build_aliases(base_size)
                    return
            except (pygame.error, OSError):
                continue

        # 3. Ничего не подошло — явная ошибка
        checked = ", ".join(set(candidates))
        raise FontError(
            f"Нет подходящего моноширинного шрифта с кириллицей. "
            f"Проверено: {checked}. "
            f"Для TTY-сетки требуется моноширинный шрифт."
        )

    # ------------------------------------------------------------------ #
    # Проверки
    # ------------------------------------------------------------------ #

    @staticmethod
    def _is_monospace_with_cyrillic(font: Font) -> bool:
        """Возвращает True если шрифт моноширинный и умеет кириллицу."""
        # Кириллица: Привет
        hello = "Привет"
        surf_hello = font.render(hello, True, (255, 255, 255))
        if surf_hello.get_width() == 0:
            return False

        # Моноширинность: i и M должны быть одинаковой ширины
        surf_i = font.render("i" * 10, True, (255, 255, 255))
        surf_m = font.render("M" * 10, True, (255, 255, 255))
        surf_hello_wide = font.render(hello, True, (255, 255, 255))

        w_i = surf_i.get_width() // 10
        w_m = surf_m.get_width() // 10
        w_h = surf_hello_wide.get_width() // len(hello)

        # Допустима разница <= 1 px
        mono_ok = abs(w_i - w_m) <= 1 and abs(w_i - w_h) <= 1

        # Дополнительно: проверить что i не шире M
        # Если пропорциональный, i обычно уже M
        if w_i < w_m - 2:
            return False

        return mono_ok

    def _has_box_glyphs(self, font: Font, cell_w: int) -> bool:
        """Проверяет наличие всех глифов псевдографики.

        Для каждого глифа: ширина рендера >= 1, допуск ±1px к cell_w.
        Возвращает True если все глифы найдены.
        Поднимает FontError при отсутствии хотя бы одного.
        """
        for ch in BOX_GLYPHS:
            surf = font.render(ch, True, (255, 255, 255))
            if surf.get_width() == 0:
                raise FontError(
                    f"Шрифт не содержит глиф '{ch}' (U+{ord(ch):04X})"
                )
            actual_w = surf.get_width()
            # Допуск ±1px — некоторые глифы (█▓▒) чуть шире базового
            if abs(actual_w - cell_w) > 1:
                raise FontError(
                    f"Глиф '{ch}' имеет ширину {actual_w}, "
                    f"ожидается ~{cell_w} (±1px)"
                )
        return True

    @staticmethod
    def _measure_cell(font: Font) -> Tuple[int, int]:
        """Возвращает (cell_width, cell_height) для текущего размера."""
        # M для ширины
        m_surf = font.render("M", True, (255, 255, 255))
        cell_w = m_surf.get_width()
        # line height
        cell_h = m_surf.get_height()
        # Поднять до lineh — для некоторых шрифтов ascender+descender > glyph height
        metrics_h = font.get_linesize()
        if metrics_h > cell_h:
            cell_h = metrics_h
        # Альтернатива: lineheight через font.get_height()
        cell_h = font.get_height()
        return cell_w, cell_h

    # ------------------------------------------------------------------ #
    # Алиасы размеров
    # ------------------------------------------------------------------ #

    def _build_aliases(self, base_size: int) -> None:
        """Создаёт алиасы по размерам из Theme, используя тот же файл шрифта."""
        theme_sizes = {
            "title": Theme.FONT_TITLE,
            "large": Theme.FONT_LARGE,
            "normal": Theme.FONT_NORMAL,
            "small": Theme.FONT_SMALL,
            "tiny": Theme.FONT_TINY,
            "big_letter": Theme.FONT_BIG_LETTER,
        }

        for name, size in theme_sizes.items():
            try:
                if self._base_path and os.path.exists(self._base_path):
                    self._aliases[name] = pygame.font.Font(
                        self._base_path, size
                    )
                else:
                    self._aliases[name] = pygame.font.Font(None, size)
            except pygame.error:
                self._aliases[name] = self._base_font

    # ------------------------------------------------------------------ #
    # Публичный API
    # ------------------------------------------------------------------ #

    @property
    def cell_width(self) -> int:
        """Ширина одной клетки TTY-сетки."""
        return self._cell_width

    @property
    def cell_height(self) -> int:
        """Высота одной клетки TTY-сетки."""
        return self._cell_height

    def get(self, size_name: str) -> Font:
        """Возвращает шрифт по имени из theme."""
        return self._aliases.get(size_name, self._base_font)

    def render(
        self, text: str, size_name: str, color: tuple
    ) -> Surface:
        """Рендерит текст. Для TTY-сетки НЕ используется — см. TTYTextGrid."""
        font = self.get(size_name)
        return font.render(text, True, color)

    def get_default_font(self) -> Font:
        """Возвращает базовый шрифт — для совместимости с виджетами."""
        return self._base_font
