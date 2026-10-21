"""Тесты для ui_state.py — состояния экранного интерфейса."""

import unittest
from ui.state import UiState


class TestUiStateLog(unittest.TestCase):
    """Методы ведения лога событий."""

    def test_add_log_stores_message(self) -> None:
        state = UiState()
        state.add_log("Робот назвал город Анбарск")
        self.assertEqual(len(state.log), 1)
        self.assertEqual(state.log[0], "Робот назвал город Анбарск")

    def test_add_log_keeps_last_three(self) -> None:
        state = UiState()
        state.add_log("первое")
        state.add_log("второе")
        state.add_log("третье")
        state.add_log("четвёртое")
        self.assertEqual(len(state.log), 3)
        self.assertEqual(state.log[0], "второе")
        self.assertEqual(state.log[1], "третье")
        self.assertEqual(state.log[2], "четвёртое")

    def test_add_log_empty_string(self) -> None:
        state = UiState()
        state.add_log("")
        self.assertEqual(state.log, [""])


class TestUiStateTriggers(unittest.TestCase):
    """Триггеры визуальных эффектов: вспышка, тряска, мигание жизни."""

    def test_trigger_flash(self) -> None:
        state = UiState()
        state.trigger_flash((255, 0, 0), 30)
        self.assertEqual(state.flash_color, (255, 0, 0))
        self.assertEqual(state.flash_timer, 30)

    def test_trigger_flash_defaults_to_12_frames(self) -> None:
        state = UiState()
        state.trigger_flash((0, 255, 0))
        self.assertEqual(state.flash_timer, 12)

    def test_trigger_flash_overwrites_previous(self) -> None:
        state = UiState()
        state.trigger_flash((255, 0, 0), 10)
        state.trigger_flash((0, 0, 255), 20)
        self.assertEqual(state.flash_color, (0, 0, 255))
        self.assertEqual(state.flash_timer, 20)

    def test_trigger_shake(self) -> None:
        state = UiState()
        state.trigger_shake(15)
        self.assertEqual(state.shake_timer, 15)

    def test_trigger_shake_defaults_to_9_frames(self) -> None:
        state = UiState()
        state.trigger_shake()
        self.assertEqual(state.shake_timer, 9)

    def test_trigger_life_blink(self) -> None:
        state = UiState()
        state.trigger_life_blink(25)
        self.assertTrue(state.life_blink_active)
        self.assertEqual(state.life_blink_timer, 25)

    def test_trigger_life_blink_defaults_to_15_frames(self) -> None:
        state = UiState()
        state.trigger_life_blink()
        self.assertEqual(state.life_blink_timer, 15)
        self.assertTrue(state.life_blink_active)

    def test_initial_state(self) -> None:
        state = UiState()
        self.assertIsNone(state.flash_color)
        self.assertEqual(state.flash_timer, 0)
        self.assertEqual(state.shake_timer, 0)
        self.assertFalse(state.life_blink_active)
        self.assertEqual(state.life_blink_timer, 0)


class TestUiStateDataFields(unittest.TestCase):
    """Базовые поля UiState."""

    def test_initial_values(self) -> None:
        state = UiState()
        self.assertEqual(state.level, 1)
        self.assertEqual(state.target_moves, 10)
        self.assertEqual(state.player_lives, 3)
        self.assertEqual(state.max_player_lives, 3)
        self.assertEqual(state.robot_lives, 1)
        self.assertEqual(state.max_robot_lives, 1)
        self.assertEqual(state.moves_used, 0)
        self.assertEqual(state.last_player_city, "")
        self.assertEqual(state.robot_answer, "")
        self.assertEqual(state.required_letter, "")
        self.assertEqual(state.message, "")
        self.assertEqual(state.prompt, "")
        self.assertEqual(state.actions, ())
        self.assertEqual(state.mode, "input")
        self.assertEqual(state.robot_state, "idle")

    def test_update_values(self) -> None:
        state = UiState()
        state.level = 5
        state.player_lives = 1
        state.robot_lives = 2
        state.moves_used = 7
        state.last_player_city = "москва"
        state.robot_answer = "анбарск"
        state.required_letter = "а"
        state.message = "Робот соврал!"
        state.prompt = "Введите город: "
        state.actions = ("1 — принять", "2 — обвинить")
        state.mode = "menu"
        state.robot_state = "answered"

        self.assertEqual(state.level, 5)
        self.assertEqual(state.player_lives, 1)
        self.assertEqual(state.robot_lives, 2)
        self.assertEqual(state.moves_used, 7)
        self.assertEqual(state.last_player_city, "москва")
        self.assertEqual(state.robot_answer, "анбарск")
        self.assertEqual(state.required_letter, "а")
        self.assertEqual(state.message, "Робот соврал!")
        self.assertEqual(state.prompt, "Введите город: ")
        self.assertEqual(state.actions, ("1 — принять", "2 — обвинить"))
        self.assertEqual(state.mode, "menu")
        self.assertEqual(state.robot_state, "answered")


if __name__ == "__main__":
    unittest.main()
