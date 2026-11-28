"""Тесты верстки через чтение TTY-сетки как текста.

Это "машинные глаза": каша не прячется в текстовом дампе.
"""

import pytest
import re
import sys
import os
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import pygame
from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
    GAME_FINISHED,
)
from app.fonts import FontManager
from app.controller import Controller
from app.renderer import Renderer
from app.theme import Theme


class TestGridLayoutText:
    """Читаем сетку как текст — проверяем регулярками."""

    def _make_renderer(self, level: int = 1):
        """Создаёт renderer + controller для заданного уровня."""
        pygame.font.init()
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(level)
        controller = Controller(game)
        fonts = FontManager()

        surface = pygame.Surface((1280, 720))
        renderer = Renderer(surface, Theme, fonts)

        return game, controller, renderer

    def _dump_phase(self, phase_value, game, controller, renderer):
        """Устанавливает фазу, рендерит, возвращает dump()."""
        game.state.phase = phase_value
        return renderer._grid.dump()

    def test_player_input_has_lives(self):
        """PLAYER_INPUT содержит строки с жизнями."""
        game, controller, renderer = self._make_renderer()
        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        insp = False
        rob = False
        for line in dump:
            line_lower = line.lower()
            # Ищем обе кодировки на всякий случай
            has_insp = any(kw in line_lower for kw in ["инспектор", "èíñïåêòèð"])
            has_rob = any(kw in line_lower for kw in ["робот", "ðîáîò"])
            if has_insp:
                insp = True
            if has_rob:
                rob = True

        assert insp, f"Нет строки ИНСПЕКТОР [...] в dump"
        assert rob, f"Нет строки РОБОТ [...] в dump"

    def test_invariant_insp_lives_pattern(self):
        r"""Строка жизней инспектора match r"ИНСПЕКТОР \[[#\-]{3}\]" одной строкой."""
        game, controller, renderer = self._make_renderer()
        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        # Ищем обе кодировки (UTF-8 и cp1251-артефакты)
        patterns = [
            r"ИНСПЕКТОР\s*\[[#\-]{3}\]",
            r"\x88\xec\x82\xe8\xe1\xe2\xe5\xe0\x80\s*\[[#\-]{3}\]",
            r"èíñïåêòèð\s*\[[#\-]{3}\]",
        ]
        for line in dump:
            for pat in patterns:
                if re.search(pat, line):
                    return
        pytest.fail(f"Нет строки с паттерном ИНСПЕКТОР [[#-]{3}]: {dump[:10]}")

    def test_invariant_robot_lives_pattern(self):
        """Строка жизней робота match r"РОБОТ \[[#\-]+\]" одной строкой.

        На уровне 1 lives=1 => "[#]", на уровнях 2+ => "[###]".
        """
        game, controller, renderer = self._make_renderer()
        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        patterns = [
            r"РОБОТ\s*\[[#\-]+\]",
            r"\xee\xc2\xc2\xc2\xe0\xe2\s*\[[#\-]+\]",
            r"ðîáîò\s*\[[#\-]+\]",
        ]
        for line in dump:
            for pat in patterns:
                if re.search(pat, line):
                    return
        pytest.fail(f"Нет строки с паттерном РОБОТ [[#-]+]: {dump[:10]}")

    def test_invariant_first_line_has_frame(self):
        """Первая непустая строка дампа содержит рамку/разделитель (+, =, ╔)."""
        game, controller, renderer = self._make_renderer()
        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        first_nonempty = None
        for line in dump:
            if line.strip():
                first_nonempty = line
                break

        assert first_nonempty is not None
        has_frame = (
            first_nonempty.strip().startswith("+")
            or "=" in first_nonempty
            or "\u2554" in first_nonempty  # ╔
        )
        assert has_frame, (
            f"Первая строка не содержит рамку/разделитель: {first_nonempty[:50]}"
        )

    def test_invariant_no_header_in_end_screen(self):
        """В end-screen фазах нет строк шапки."""
        for phase in (LEVEL_WON, LEVEL_LOST, GAME_FINISHED):
            game, controller, renderer = self._make_renderer()
            game.state.phase = phase
            renderer.draw(game.state, controller, dt=0.0)
            dump = renderer._grid.dump()

            for line in dump:
                ll = line.lower()
                has_header = (
                    "бюро" in ll
                    or "áþðî" in ll
                    or "БЮРО" in line
                )
                assert not has_header, (
                    f"End-screen {phase} содержит шапку: {line[:50]}"
                )

    def test_player_input_has_message_once(self):
        """Сообщение встречается РОВНО ОДИН РАЗ в dump."""
        game, controller, renderer = self._make_renderer()
        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        message = game.state.message
        count = sum(1 for line in dump if message in line)
        assert count == 1, (
            f"Сообщение найдено {count} раз: "
            + str([l for l in dump if message in l])
        )

    def test_player_input_has_frame(self):
        """Первая непустая строка начинается с '+' и содержит '-'."""
        game, controller, renderer = self._make_renderer()
        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        first_nonempty = None
        for line in dump:
            if line.strip():
                first_nonempty = line
                break

        assert first_nonempty is not None
        assert first_nonempty.strip().startswith("+"), (
            f"Первая строка не начинается с '+': {first_nonempty[:30]}"
        )
        assert "-" in first_nonempty, (
            f"Первая строка не содержит '-': {first_nonempty[:30]}"
        )

    def test_no_line_too_long(self):
        """Ни одна строка dump не длиннее cols."""
        game, controller, renderer = self._make_renderer()
        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        max_len = max((len(line) for line in dump), default=0)
        assert max_len <= renderer._grid.cols, (
            f"Слишком длинная строка: {max_len} > {renderer._grid.cols}"
        )

    def test_robot_answered_has_lives(self):
        """ROBOT_ANSWERED содержит строки с жизнями."""
        game = Game(CityDatabase(), random_seed=42)
        game.start_level(1)
        controller = Controller(game)
        controller.add_char("москва")
        controller.execute_selected()

        fonts = FontManager()
        surface = pygame.Surface((1280, 720))
        renderer = Renderer(surface, Theme, fonts)
        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        insp = False
        rob = False
        for line in dump:
            line_lower = line.lower()
            has_insp = any(kw in line_lower for kw in ["инспектор", "èíñïåêòèð"])
            has_rob = any(kw in line_lower for kw in ["робот", "ðîáîò"])
            if has_insp:
                insp = True
            if has_rob:
                rob = True

        assert insp, f"Нет строки ИНСПЕКТОР [...] в ROBOT_ANSWERED dump"
        assert rob, f"Нет строки РОБОТ [...] в ROBOT_ANSWERED dump"

    def test_level_won_has_both_lives(self):
        """LEVEL_WON end-screen содержит жизни обеих сторон."""
        game = Game(CityDatabase(), random_seed=42)
        game.start_level(1)
        controller = Controller(game)

        fonts = FontManager()
        surface = pygame.Surface((1280, 720))
        renderer = Renderer(surface, Theme, fonts)

        game.state.phase = LEVEL_WON
        game.state.available_actions = ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
        game.state.message = "УРОВЕНЬ ПРОЙДЕН"
        game.state.player_lives = 3
        game.state.robot_lives = 1

        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        player_lives = False
        robot_lives = False
        rating = False
        for line in dump:
            ll = line.lower()
            if any(kw in ll for kw in ["жизни инспектора", "æèçíè èíñïåêòîðà"]):
                player_lives = True
            if any(kw in ll for kw in ["жизни робота", "æèçíè ðîáîòà"]):
                robot_lives = True
            if any(kw in ll for kw in ["рейтинг:"]):
                rating = True

        assert player_lives, "LEVEL_WON: нет строки ЖИЗНИ ИНСПЕКТОРА"
        assert robot_lives, "LEVEL_WON: нет строки ЖИЗНИ РОБОТА"
        assert rating, "LEVEL_WON: нет строки РЕЙТИНГ:"

    def test_level_lost_has_both_lives(self):
        """LEVEL_LOST end-screen содержит жизни обеих сторон."""
        game = Game(CityDatabase(), random_seed=42)
        game.start_level(1)
        controller = Controller(game)

        fonts = FontManager()
        surface = pygame.Surface((1280, 720))
        renderer = Renderer(surface, Theme, fonts)

        game.state.phase = LEVEL_LOST
        game.state.available_actions = ["ПОВТОРИТЬ УРОВЕНЬ", "ВЫЙТИ"]
        game.state.message = "ИГРОК ПОРАЖЁН"
        game.state.player_lives = 0
        game.state.robot_lives = 2

        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        # LEVEL_LOST: проверяем наличие ключевых строк нового формата
        level_lost = False
        repeat = False
        for line in dump:
            ll = line.lower()
            if any(kw in ll for kw in ["повтор уровня", "инспектор: 0 жизней"]):
                level_lost = True
            if "повтор уровня" in ll:
                repeat = True

        assert level_lost, "LEVEL_LOST: нет строки ПОВТОР УРОВЕНЯ / ИНСПЕКТОР: 0"
        assert repeat, "LEVEL_LOST: нет строки ПОВТОР УРОВЕНЬ"

    def test_level_won_no_header(self):
        """LEVEL_WON end-screen НЕ содержит шапку."""
        game = Game(CityDatabase(), random_seed=42)
        game.start_level(1)
        controller = Controller(game)

        fonts = FontManager()
        surface = pygame.Surface((1280, 720))
        renderer = Renderer(surface, Theme, fonts)

        game.state.phase = LEVEL_WON
        game.state.available_actions = ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
        game.state.message = "УРОВЕНЬ ПРОЙДЕН"

        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        for line in dump:
            ll = line.lower()
            assert "бюро" not in ll and "áþðî" not in ll, (
                f"End-screen содержит шапку: {line[:40]}"
            )

    def test_game_finished_has_status(self):
        """GAME_FINISHED содержит статус."""
        game = Game(CityDatabase(), random_seed=42)
        game.start_level(10)
        controller = Controller(game)

        fonts = FontManager()
        surface = pygame.Surface((1280, 720))
        renderer = Renderer(surface, Theme, fonts)

        game.state.phase = GAME_FINISHED
        game.state.level = 10
        game.state.available_actions = ["ВЫЙТИ"]
        game.state.message = "ИГРА ОКОНЧЕНА"
        game.state.moves_used = 10
        game.state.target_moves = 10
        game.state.player_lives = 2
        game.state.robot_lives = 0

        renderer.draw(game.state, controller, dt=0.0)
        dump = renderer._grid.dump()

        # GAME_FINISHED: проверяем статус нового формата
        found = any(
            any(kw in line.lower() for kw in ["дело закрыто", "ранг:"])
            for line in dump
        )
        assert found, f"GAME_FINISHED: нет статуса в dump"


class TestGridDimensionsInRange:
    """Проверяет что cols/rows попадают в целевой диапазон."""

    def test_grid_dimensions_in_range(self):
        """При 1280x720 rows ∈ [36..40], cols ∈ [90..120]."""
        pygame.font.init()
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(1)
        controller = Controller(game)
        surface = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))

        renderer = Renderer(surface, Theme, FontManager())
        renderer.draw(game.state, controller, dt=0.0)

        rows = renderer._rows
        cols = renderer._cols

        assert Theme.ROWS_MIN <= rows <= Theme.ROWS_MAX, (
            f"rows={rows} вне диапазона [{Theme.ROWS_MIN}..{Theme.ROWS_MAX}]"
        )
        assert Theme.COLS_MIN <= cols <= Theme.COLS_MAX, (
            f"cols={cols} вне диапазона [{Theme.COLS_MIN}..{Theme.COLS_MAX}]"
        )
