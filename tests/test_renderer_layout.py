"""Тесты двухколоночного layout (3.7b7)."""

import pytest
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.game import Game
from core.database import CityDatabase
from app.renderer import Renderer
from app.controller import Controller
from app.theme import Theme
from app.fonts import FontManager


def _make_renderer():
    """Создаёт фиктивный renderer для тестов."""
    import pygame
    pygame.init()
    screen = pygame.Surface((1280, 720))
    theme = Theme
    fonts = FontManager()
    return Renderer(screen, theme, fonts)

def _make_game_and_controller():
    """Создаёт game и controller для тестов."""
    db = CityDatabase()
    game = Game(db)
    game.start_level(1)
    controller = Controller(game)
    return game, controller


class TestTwoColumnLayout:
    """Тесты двухколоночного layout."""

    def test_two_column_layout_exists(self):
        """Проверяет, что метод _draw_two_column_layout существует и рисует в правильных колонках."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        
        # Вызываем метод
        renderer._draw_two_column_layout(state, controller)
        
        # Проверяем, что текст "ВАШ ГОРОД:" находится в левой колонке (колонка 1)
        # В TTYTextGrid put(row, col, text) -> _grid[row][col] = (char, fg, bg)
        assert renderer._grid._grid[6][1][0] == "В"  # ВАШ ГОРОД:
        assert renderer._grid._grid[6][64][0] == "R"  # ROBOT: NEUTRAL

    def test_robot_head_in_right_column(self):
        """Проверяет, что голова робота находится в правой колонке."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        
        renderer._draw_two_column_layout(state, controller)
        
        # Голова робота начинается со строки 7, колонка 64
        # Проверяем, что строка 7, колонка 64 содержит часть рамки головы (╔)
        assert renderer._grid._grid[7][64][0] == "╔"

    def test_journal_in_right_column(self):
        """Проверяет, что журнал находится в правой колонке."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        
        renderer._draw_two_column_layout(state, controller)
        
        # "СИСТЕМНЫЙ ЖУРНАЛ:" на строке 19, колонка 64
        assert renderer._grid._grid[19][64][0] == "С"

    def test_spacing_between_blocks(self):
        """Проверяет отступы между блоками в левой колонке."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        
        renderer._draw_two_column_layout(state, controller)
        
        # Строка 6: ВАШ ГОРОД:
        assert renderer._grid._grid[6][1][0] == "В"
        # Строки 7-9 должны быть пустыми (None или пробел) в левой колонке
        for row in [7, 8, 9]:
            assert renderer._grid._grid[row][1] is None or renderer._grid._grid[row][1][0] == " "
        
        # Строка 10: РОБОТ ГОВОРИТ:
        assert renderer._grid._grid[10][1][0] == "Р"
        # Строка 11: ТРЕБУЕМАЯ БУКВА: (может быть None если required_letter пуст)
        if renderer._grid._grid[11][1] is not None:
            assert renderer._grid._grid[11][1][0] == "Т"
        
        # Строка 15: СООБЩЕНИЕ:
        assert renderer._grid._grid[15][1][0] == "С"

    def test_two_column_layout_robot_answered(self):
        """Проверяет двухколоночный layout для ROBOT_ANSWERED."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        state.phase = "ROBOT_ANSWERED"
        state.last_robot_answer = "Абакан"
        
        renderer._draw_two_column_layout(state, controller)
        
        assert renderer._grid._grid[6][1][0] == "В"  # ВАШ ГОРОД
        assert renderer._grid._grid[6][64][0] == "R"  # ROBOT: NEUTRAL
        assert renderer._grid._grid[19][64][0] == "С"  # СИСТЕМНЫЙ ЖУРНАЛ

    def test_two_column_layout_scanning(self):
        """Проверяет двухколоночный layout для SCANNING."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        state.phase = "SCANNING"
        
        renderer._draw_scanning_screen(state, controller)
        
        assert renderer._grid._grid[6][1][0] == "В"  # ВАШ ГОРОД
        assert renderer._grid._grid[6][64][0] == "R"  # ROBOT: THINKING
        assert renderer._grid._grid[19][64][0] == "С"  # СИСТЕМНЫЙ ЖУРНАЛ

    def test_two_column_layout_level_won(self):
        """Проверяет layout для LEVEL_WON: метка робота в правой колонке."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        state.phase = "LEVEL_WON"

        renderer._draw_end_screen(state, controller)

        lines = renderer._grid.dump()
        rows = [i for i, l in enumerate(lines) if "ROBOT:" in l]
        assert rows, "ROBOT: не найден в дампе:\n" + "\n".join(lines)
        col = lines[rows[0]].index("ROBOT:")
        assert col >= 52, f"ROBOT: в col {col}, ожидалась правая колонка (>=52)"

    def test_two_column_layout_level_lost(self):
        """Проверяет layout для LEVEL_LOST: метка робота в правой колонке."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        state.phase = "LEVEL_LOST"

        renderer._draw_end_screen(state, controller)

        lines = renderer._grid.dump()
        rows = [i for i, l in enumerate(lines) if "ROBOT:" in l]
        assert rows, "ROBOT: не найден в дампе:\n" + "\n".join(lines)
        col = lines[rows[0]].index("ROBOT:")
        assert col >= 52, f"ROBOT: в col {col}, ожидалась правая колонка (>=52)"

    def test_two_column_layout_game_finished(self):
        """Проверяет layout для GAME_FINISHED (финальный твист)."""
        renderer = _make_renderer()
        game, controller = _make_game_and_controller()
        state = game.snapshot()
        state.phase = "GAME_FINISHED"
        
        renderer._draw_end_screen(state, controller)
        
        # Проверяем наличие текста твиста в сетке
        dump = renderer._grid.dump()
        text = "\n".join(dump)
        assert "ТИ-00" in text or "Идеальный инспектор" in text
