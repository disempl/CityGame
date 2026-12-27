"""Тесты для app/controller.py.

Controller тестируем без pygame.display.
Используем высокоуровневые методы: add_char, backspace, execute_selected.
"""

import unittest

from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
)
from app.controller import Controller


class TestController(unittest.TestCase):
    """Тесты контроллера."""

    def _make_controller(self, level: int = 1) -> Controller:
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller.start_level(level)
        # Детерминированный режим: отключаем ROBOT_THINKING для тестов
        controller._head._deterministic = True
        return controller

    def test_controller_starts_level_1(self):
        """Контроллер запускает уровень 1."""
        controller = self._make_controller(1)
        self.assertEqual(controller.current_phase, PLAYER_INPUT)

    def test_fresh_level_actions_are_ui_style(self):
        """Действия свежей смены — UI-шные (баг F-06/F-15).

        Ядро ставит ["ВВЕСТИ ГОРОД", ...], а _handle_player_input пустой
        Enter обрабатывает только по «ОТПРАВИТЬ»; без нормализации
        пустой Enter на свежей смене молча ничего не делал."""
        controller = self._make_controller(1)
        self.assertEqual(controller.available_actions, ["ОТПРАВИТЬ", "ПОДСКАЗКА"])

    def test_fresh_level_empty_enter_shows_error(self):
        """Пустой Enter на свежей смене даёт явный отказ (F-15)."""
        controller = self._make_controller(1)
        controller.execute_selected()
        self.assertIsNotNone(controller.last_error)
        self.assertIn("ВВЕДИТЕ ГОРОД", controller.last_error)

    def test_controller_adds_chars(self):
        """Контроллер добавляет символы в ввод."""
        controller = self._make_controller(1)
        controller.add_char("М")
        controller.add_char("о")
        controller.add_char("с")
        controller.add_char("к")
        controller.add_char("в")
        controller.add_char("а")
        self.assertEqual(controller.input_text, "Москва")

    def test_controller_backspace(self):
        """Контроллер удаляет последний символ."""
        controller = self._make_controller(1)
        controller.add_char("М")
        controller.add_char("о")
        controller.backspace()
        self.assertEqual(controller.input_text, "М")

    def test_controller_submit_valid_city(self):
        """Валидный город оставляет в фазе PLAYER_INPUT (новая механика)."""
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
        # last_robot_answer не пустой
        self.assertTrue(bool(controller.last_robot_city))

    def test_controller_invalid_city_keeps_input(self):
        """Невалидный город НЕ очищает ввод."""
        controller = self._make_controller(1)
        # Используем латиницу для надёжности
        controller.add_char("b")
        controller.add_char("r")
        controller.add_char("e")
        controller.add_char("s")
        controller.execute_selected()

        # Ввод не очищён — текст остаётся
        self.assertEqual(controller.input_text, "bres")
        # Есть сообщение об ошибке
        self.assertTrue(bool(controller.last_error))

    def test_controller_hint_in_player_input(self):
        """Подсказка работает в фазе PLAYER_INPUT."""
        controller = self._make_controller(2)  # level 2 имеет hints=2
        # Подсказка доступна без ввода текста
        controller.selected_action_index = 1  # ПОДСКАЗКА
        controller.execute_selected()

        # Фейк для подсказки: в level 2 hints=2
        # Если подсказка доступна, phase остаётся PLAYER_INPUT
        self.assertEqual(controller.current_phase, PLAYER_INPUT)

    def test_controller_choice_after_robot_answer(self):
        """После ответа робота фаза остаётся PLAYER_INPUT (новая механика)."""
        controller = self._make_controller(1)
        # Вводим город
        controller.add_char("М")
        controller.add_char("о")
        controller.add_char("с")
        controller.add_char("к")
        controller.add_char("в")
        controller.add_char("а")
        controller.execute_selected()

        # Новая механика: остаёмся в PLAYER_INPUT
        self.assertEqual(controller.current_phase, PLAYER_INPUT)

    def test_no_robot_answered_phase(self):
        """После submit_city фаза сразу PLAYER_INPUT."""
        controller = self._make_controller(1)
        controller.add_char("М")
        controller.add_char("о")
        controller.add_char("с")
        controller.add_char("к")
        controller.add_char("в")
        controller.add_char("а")
        controller.execute_selected()
        
        self.assertEqual(controller.current_phase, PLAYER_INPUT)
        self.assertNotEqual(controller.current_phase, ROBOT_ANSWERED)

    def test_accuse_on_key_1(self):
        """Клавиша 1 вызывает обвинение в PLAYER_INPUT."""
        controller = self._make_controller(1)
        controller.add_char("М")
        controller.add_char("о")
        controller.add_char("с")
        controller.add_char("к")
        controller.add_char("в")
        controller.add_char("а")
        controller.execute_selected()
        
        # Теперь в PLAYER_INPUT, нажимаем 1
        controller.handle_hotkey("1")
        # Обвинение должно быть обработано (либо ошибка, либо переход)
        self.assertIn(controller.current_phase, [PLAYER_INPUT, LEVEL_WON, LEVEL_LOST])

    def test_accuse_without_confirmation(self):
        """Обвинение происходит без подтверждения."""
        controller = self._make_controller(1)
        controller.add_char("М")
        controller.add_char("о")
        controller.add_char("с")
        controller.add_char("к")
        controller.add_char("в")
        controller.add_char("а")
        controller.execute_selected()
        
        # Убеждаемся, что оверлея подтверждения нет
        self.assertFalse(hasattr(controller, '_confirm_accusation') and controller._confirm_accusation)

    def test_menu_navigation_skips_disabled_down(self):
        """move_down пропускает disabled действия."""
        controller = self._make_controller(1)
        controller._game.state.phase = "MENU"
        # ПРОДОЛЖИТЬ disabled (нет savegame), ЖУРНАЛ активен, ВЫХОД активен
        controller._game.state.available_actions = ["ПРОДОЛЖИТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "ВЫХОД"]
        controller.selected_action_index = 0
        
        controller.move_down()
        # ПРОДОЛЖИТЬ disabled, переходим на ЖУРНАЛ (индекс 1)
        self.assertEqual(controller.selected_action_index, 1)
        
        controller.move_down()
        self.assertEqual(controller.selected_action_index, 2)  # ВЫХОД

    def test_menu_navigation_skips_disabled_up(self):
        """move_up пропускает disabled действия."""
        controller = self._make_controller(1)
        controller._game.state.phase = "MENU"
        controller._game.state.available_actions = ["ПРОДОЛЖИТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "ВЫХОД"]
        controller.selected_action_index = 2
        
        controller.move_up()
        self.assertEqual(controller.selected_action_index, 1)  # ЖУРНАЛ
        
        controller.move_up()
        # ПРОДОЛЖИТЬ disabled — цикл на ВЫХОД (индекс 2)
        self.assertEqual(controller.selected_action_index, 2)

    def test_menu_all_disabled(self):
        """Если все действия disabled, индекс не меняется."""
        controller = self._make_controller(1)
        controller._game.state.phase = "MENU"
        controller._game.state.available_actions = ["ПРОДОЛЖИТЬ СМЕНУ"]
        controller.selected_action_index = 0
        
        controller.move_up()
        self.assertEqual(controller.selected_action_index, 0)
        
        controller.move_down()
        self.assertEqual(controller.selected_action_index, 0)

    def test_execute_disabled_action(self):
        """execute_selected не выполняет disabled действие."""
        controller = self._make_controller(1)
        controller._game.state.phase = "MENU"
        # ПРОДОЛЖИТЬ disabled (нет savegame)
        controller._game.state.available_actions = ["ПРОДОЛЖИТЬ СМЕНУ", "НАЧАТЬ СМЕНУ", "ВЫХОД"]
        controller.selected_action_index = 0  # ПРОДОЛЖИТЬ СМЕНУ (disabled)
        
        controller.execute_selected()
        self.assertEqual(controller.last_error, "ДЕЙСТВИЕ НЕДОСТУПНО")


if __name__ == "__main__":
    unittest.main()
