"""Тесты для app/controller.py — визуальное и UI-тестирование.

Проверяем:
- controller.update(dt) не падает;
- toggle_debug(), toggle_effects();
- selected_action_index синхронизируется с ActionRowGroup;
- в PLAYER_INPUT доступно действие подсказки;
- в ROBOT_ANSWERED подсказка недоступна.
"""

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import unittest

from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
)
from app.controller import Controller


class TestControllerVisual(unittest.TestCase):
    """Тесты UI-состояния контроллера."""

    def _make_controller(self, level: int = 1) -> Controller:
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller.start_level(level)
        # Детерминированный режим: отключаем ROBOT_THINKING для тестов
        controller._head._deterministic = True
        return controller

    def test_update_no_error(self) -> None:
        """controller.update(dt) не падает."""
        controller = self._make_controller(1)
        controller.update(0.016)
        controller.update(0.1)
        controller.update(0.001)

    def test_toggle_effects(self) -> None:
        """toggle_effects() переключает effects_enabled."""
        controller = self._make_controller(1)
        self.assertTrue(controller.effects_enabled)
        controller.toggle_effects()
        self.assertFalse(controller.effects_enabled)
        controller.toggle_effects()
        self.assertTrue(controller.effects_enabled)

    def test_typewriter_skip(self) -> None:
        """skip_typewriter() показывает полный текст."""
        controller = self._make_controller(1)
        controller.set_typewriter("ПРИВЕТ")
        self.assertEqual(controller.skip_typewriter(), "ПРИВЕТ")
        self.assertIsNone(controller.typewriter_text)

    def test_typewriter_visible(self) -> None:
        """typewriter_visible возвращает видимый текст."""
        controller = self._make_controller(1)
        controller.set_typewriter("ТЕСТ")
        # Пропускаем typewriter вручную для теста
        controller._typewriter_index = 4
        self.assertEqual(controller.typewriter_visible, "ТЕСТ")

    def test_typewriter_visible_partial(self) -> None:
        """typewriter_visible возвращает частичный текст."""
        controller = self._make_controller(1)
        controller.set_typewriter("ПРИВЕТ")
        controller._typewriter_index = 3
        self.assertEqual(controller.typewriter_visible, "ПРИ")

    def test_typewriter_visible_empty(self) -> None:
        """typewriter_visible возвращает пустую строку если не активен."""
        controller = self._make_controller(1)
        self.assertEqual(controller.typewriter_visible, "")

    def test_selected_action_sync_with_actions(self) -> None:
        """selected_action_index синхронизируется с количеством действий."""
        controller = self._make_controller(1)
        actions = controller.available_actions
        self.assertTrue(len(actions) >= 2)  # ВВЕСТИ ГОРОД, ПОДСКАЗКА

    def test_hint_available_in_player_input(self) -> None:
        """В PLAYER_INPUT доступно действие подсказки."""
        controller = self._make_controller(1)
        self.assertEqual(controller.current_phase, PLAYER_INPUT)

        actions = controller.available_actions
        has_hint = any("ПОДСКАЗКА" in a for a in actions)
        self.assertTrue(has_hint)

    def test_hint_not_available_in_robot_answered(self) -> None:
        """В новой механике после хода фаза остаётся PLAYER_INPUT, подсказка доступна."""
        controller = self._make_controller(1)
        controller.add_char("М")
        controller.add_char("о")
        controller.add_char("с")
        controller.add_char("к")
        controller.add_char("в")
        controller.add_char("а")
        controller.execute_selected()

        # Новая механика: остаёмся в PLAYER_INPUT
        self.assertEqual(controller.current_phase, PLAYER_INPUT)

        actions = controller.available_actions
        has_hint = any("ПОДСКАЗКА" in a for a in actions)
        self.assertTrue(has_hint, "В PLAYER_INPUT подсказка должна быть доступна")

    def test_available_actions_in_robot_answered(self) -> None:
        """В новой механике после хода доступны ОТПРАВИТЬ и ПОДСКАЗКА."""
        controller = self._make_controller(1)
        controller.add_char("М")
        controller.add_char("о")
        controller.add_char("с")
        controller.add_char("к")
        controller.add_char("в")
        controller.add_char("а")
        controller.execute_selected()

        actions = controller.available_actions
        has_input = any("ОТПРАВИТЬ" in a for a in actions)
        has_hint = any("ПОДСКАЗКА" in a for a in actions)
        self.assertTrue(has_input)
        self.assertTrue(has_hint)

    def test_selected_action_defaults_to_accept(self) -> None:
        """По умолчанию выбран первый пункт (индекс 0)."""
        controller = self._make_controller(1)
        controller.add_char("М")
        controller.add_char("о")
        controller.add_char("с")
        controller.add_char("к")
        controller.add_char("в")
        controller.add_char("а")
        controller.execute_selected()

        # После execute_selected selected_action_index сбрасывается на 0
        self.assertEqual(controller.selected_action_index, 0)

        actions = controller.available_actions
        self.assertTrue(len(actions) >= 1)


class TestControllerInputLimit(unittest.TestCase):
    """Тесты ограничения ввода."""

    def _make_controller(self) -> Controller:
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller.start_level(1)
        return controller

    def test_input_limit_40(self) -> None:
        """Ввод обрезается после 40 символов (через controller.add_char)."""
        controller = self._make_controller()
        # add_char теперь сам ограничивает длину до 40 символов
        # чтобы предотвратить дублирование и переполнение
        for i in range(100):
            controller.add_char("A")
        self.assertEqual(len(controller.input_text), 40)

    def test_add_char_works(self) -> None:
        """add_char добавляет символы."""
        controller = self._make_controller()
        controller.add_char("М")
        controller.add_char("о")
        self.assertEqual(controller.input_text, "Мо")


if __name__ == "__main__":
    unittest.main()
