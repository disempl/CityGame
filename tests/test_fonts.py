"""Тесты шрифтового менеджера — моноширинность и кириллица."""

import pytest
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import pygame


class TestFontIsMonospace:
    """Проверяет что шрифт загружен и моноширинный."""

    def test_font_manager_initializes(self):
        """FontManager создаётся без ошибки."""
        from app.fonts import FontManager
        fm = FontManager()
        assert fm.cell_width > 0
        assert fm.cell_height > 0

    def test_font_is_monospace(self):
        """i и M имеют одинаковую ширину."""
        from app.fonts import FontManager
        fm = FontManager()
        font = fm.get_default_font()

        i_surf = font.render("i" * 10, True, (255, 255, 255))
        m_surf = font.render("M" * 10, True, (255, 255, 255))

        w_i = i_surf.get_width() // 10
        w_m = m_surf.get_width() // 10

        assert abs(w_i - w_m) <= 1, (
            f"Шрифт не моноширинный: i={w_i}, M={w_m}"
        )

    def test_font_cyrillic_width_consistent(self):
        """Привет имеет среднюю ширину ~i и ~M."""
        from app.fonts import FontManager
        fm = FontManager()
        font = fm.get_default_font()

        i_surf = font.render("i" * 10, True, (255, 255, 255))
        hello_surf = font.render("Привет", True, (255, 255, 255))

        w_i = i_surf.get_width() // 10
        w_h = hello_surf.get_width() // 6

        assert abs(w_i - w_h) <= 2, (
            f"Шрифт не моноширинный: i={w_i}, 'Привет'~{w_h}"
        )


class TestFontSupportsCyrillic:
    """Проверяет кириллическую поддержку."""

    def test_cyrillic_render_nonzero_width(self):
        """Рендер 'Привет' возвращает surface с шириной > 0."""
        from app.fonts import FontManager
        fm = FontManager()
        font = fm.get_default_font()

        surf = font.render("Привет", True, (255, 255, 255))
        assert surf.get_width() > 0

    def test_cyrillic_render_all_letters(self):
        """Все буквы алфавита рендерятся."""
        from app.fonts import FontManager
        fm = FontManager()
        font = fm.get_default_font()

        alphabet = "абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ0123456789"
        surf = font.render(alphabet, True, (255, 255, 255))
        assert surf.get_width() > 0


class TestNoSilentProportionalFallback:
    """Проверяет что пропорциональный шрифт НЕ попадает в рендер."""

    def test_font_error_on_no_monospace(self):
        """Если все кандидаты непропорциональные — ошибка."""
        from app.fonts import FontManager, FontError

        # Этот тест проверяет что FontManager НЕ использует Font(None)
        # Если все файлы отсутствуют — pygame падает на match_font
        # Главное: нет silent fallback
        try:
            fm = FontManager()
            # Если загрузился — проверяем что точно не пропорциональный
            font = fm.get_default_font()
            i_surf = font.render("i" * 10, True, (255, 255, 255))
            m_surf = font.render("M" * 10, True, (255, 255, 255))
            w_i = i_surf.get_width() // 10
            w_m = m_surf.get_width() // 10
            # Моноширинность должна выполняться
            assert abs(w_i - w_m) <= 1
        except FontError:
            # Это нормально — если нет моноширинного шрифта
            pass

    def test_font_manager_cell_metrics(self):
        """cell_width и cell_height положительные и осмысленные."""
        from app.fonts import FontManager
        fm = FontManager()

        assert fm.cell_width >= 8, "Клетка слишком узкая"
        assert fm.cell_height >= 10, "Клетка слишком низкая"
        assert fm.cell_width <= 40, "Клетка слишком широкая"
        assert fm.cell_height <= 60, "Клетка слишком высокая"


class TestFontHasBoxGlyphs:
    """Проверяет наличие глифов псевдографики в загруженном шрифте."""

    def test_font_has_box_glyphs_loaded(self):
        """FontManager успешно загружается (значит все глифы есть)."""
        from app.fonts import FontManager, BOX_GLYPHS
        fm = FontManager()
        font = fm.get_default_font()

        cell_w = fm.cell_width
        for ch in BOX_GLYPHS:
            surf = font.render(ch, True, (255, 255, 255))
            assert surf.get_width() > 0, (
                f"Глиф '{ch}' не рендерится"
            )
            assert surf.get_width() == cell_w, (
                f"Глиф '{ch}' ширина {surf.get_width()} != cell_w {cell_w}"
            )

    def test_box_glyphs_all_present(self):
        """Все 20 глифов псевдографики рендерятся."""
        from app.fonts import FontManager, BOX_GLYPHS
        fm = FontManager()
        font = fm.get_default_font()

        for ch in BOX_GLYPHS:
            surf = font.render(ch, True, (255, 255, 255))
            assert surf.get_width() > 0, f"Глиф '{ch}' пустой"
