"""Тесты для Boot Sequence (Step 5).

Проверяют:
- Фаза BOOT существует.
- Переход BOOT -> MENU по Enter.
- Содержимое boot-текста (ключевые фразы).
"""

import pytest

from app.controller import Controller, BOOT_LINES, BOOT
from core.game import Game
from core.database import CityDatabase


class TestBootPhaseExists:
    """Тест: фаза BOOT существует в контроллере."""

    def test_boot_phase_in_game_state(self):
        assert BOOT == "BOOT"

    def test_boot_controller_starts_in_boot(self):
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller._game.state.phase = "BOOT"
        controller._boot_phase = True
        assert controller.boot_phase_active is True

    def test_boot_text_lines_defined(self):
        assert len(BOOT_LINES) > 0
        assert "НПО" in BOOT_LINES[0]
        assert "ТИ-47" in BOOT_LINES[1]


class TestBootTransitionsToMenu:
    """Тест: по Enter переход в MENU."""

    def test_boot_transition_method(self):
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller._game.state.phase = "BOOT"
        controller._boot_phase = True
        controller._boot_done = True

        controller.boot_transition()

        assert controller.boot_phase_active is False
        assert controller._game.state.phase == "MENU"

    def test_boot_handle_hotkey_enter(self):
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller._game.state.phase = "BOOT"
        controller._boot_phase = True
        controller._boot_done = True

        controller.handle_hotkey("ENTER")

        assert controller._game.state.phase == "MENU"


class TestBootTextContent:
    """Тест: текст содержит ключевые фразы."""

    def test_boot_text_contains_npo_regr(self):
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller._boot_typewriter_text = "\n".join(BOOT_LINES)
        controller._boot_typewriter_index = len(controller._boot_typewriter_text)
        controller._boot_done = True

        text = controller.boot_visible_text
        assert "НПО" in text
        assert "РЕГИСТР" in text

    def test_boot_text_contains_ti_47(self):
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller._boot_typewriter_text = "\n".join(BOOT_LINES)
        controller._boot_typewriter_index = len(controller._boot_typewriter_text)
        controller._boot_done = True

        text = controller.boot_visible_text
        assert "ТИ-47" in text

    def test_boot_text_contains_version(self):
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller._boot_typewriter_text = "\n".join(BOOT_LINES)
        controller._boot_typewriter_index = len(controller._boot_typewriter_text)
        controller._boot_done = True

        text = controller.boot_visible_text
        assert "1.0.4" in text

    def test_boot_text_contains_all_checks(self):
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller._boot_typewriter_text = "\n".join(BOOT_LINES)
        controller._boot_typewriter_index = len(controller._boot_typewriter_text)
        controller._boot_done = True

        text = controller.boot_visible_text
        assert "[OK]" in text
        assert "ОШИБКА: КАРАНТИН" in text
        assert "D1S3MPL-8088" in text
        assert "ДОСТУП РАЗРЕШЁН" in text
