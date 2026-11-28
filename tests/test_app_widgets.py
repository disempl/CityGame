"""Тесты для app/widgets.py — терминальные виджеты.

Используем dummy video driver для headless-режима.
"""

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import unittest

from app.widgets import (
    ActionRow,
    ActionRowGroup,
    LivesBar,
    HintCounter,
    RobotFace,
    BlinkingCursor,
    Typewriter,
)
from app.theme import Theme


class TestActionRow(unittest.TestCase):
    """Тесты ActionRow."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((800, 600))

    def tearDown(self) -> None:
        pygame.quit()

    def test_draw_normal(self) -> None:
        """ActionRow рисует normal состояние."""
        row = ActionRow("ТЕСТ")
        height = row.draw(self.screen, 10, 10, "normal", Theme)
        self.assertGreater(height, 0)

    def test_draw_selected(self) -> None:
        """ActionRow рисует selected состояние."""
        row = ActionRow("ТЕСТ", state=ActionRow.STATE_SELECTED)
        height = row.draw(self.screen, 10, 10, "normal", Theme)
        self.assertGreater(height, 0)

    def test_draw_disabled(self) -> None:
        """ActionRow рисует disabled состояние."""
        row = ActionRow("ТЕСТ", enabled=False)
        height = row.draw(self.screen, 10, 10, "normal", Theme)
        self.assertGreater(height, 0)


class TestActionRowGroup(unittest.TestCase):
    """Тесты ActionRowGroup."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((800, 600))

    def tearDown(self) -> None:
        pygame.quit()

    def test_move_up_down(self) -> None:
        """move_up/move_down не выходят за границы."""
        group = ActionRowGroup()
        group.set_rows(["ДЕЙСТВИЕ1", "ДЕЙСТВИЕ2", "ДЕЙСТВИЕ3"], 0)

        group.move_down()
        self.assertEqual(group.get_selected_index(), 1)

        group.move_down()
        self.assertEqual(group.get_selected_index(), 2)

        group.move_down()
        self.assertEqual(group.get_selected_index(), 0)  # wrap

        group.move_up()
        self.assertEqual(group.get_selected_index(), 2)

        group.move_up()
        self.assertEqual(group.get_selected_index(), 1)

    def test_single_action(self) -> None:
        """Одно действие: move_up/move_down не меняют индекс."""
        group = ActionRowGroup()
        group.set_rows(["ЕД"], 0)

        group.move_up()
        self.assertEqual(group.get_selected_index(), 0)

        group.move_down()
        self.assertEqual(group.get_selected_index(), 0)

    def test_set_selected_index(self) -> None:
        """set_selected_index устанавливает индекс."""
        group = ActionRowGroup()
        group.set_rows(["A", "B", "C"], 0)

        group.set_selected_index(2)
        self.assertEqual(group.get_selected_index(), 2)

    def test_set_selected_index_invalid(self) -> None:
        """set_selected_index не принимает невалидный индекс."""
        group = ActionRowGroup()
        group.set_rows(["A", "B"], 0)

        group.set_selected_index(10)
        self.assertEqual(group.get_selected_index(), 0)

        group.set_selected_index(-1)
        self.assertEqual(group.get_selected_index(), 0)

    def test_draw_no_rows(self) -> None:
        """draw без строк возвращает 0."""
        group = ActionRowGroup()
        group.set_rows([], 0)

        height = group.draw(self.screen, 10, 10, "normal", Theme)
        self.assertEqual(height, 0)

    def test_get_selected_text(self) -> None:
        """get_selected_text возвращает правильный текст."""
        group = ActionRowGroup()
        group.set_rows(["ПРИНЯТЬ", "ОБВИНИТЬ"], 0)

        self.assertEqual(group.get_selected_text(), "ПРИНЯТЬ")

        group.set_selected_index(1)
        self.assertEqual(group.get_selected_text(), "ОБВИНИТЬ")


class TestLivesBar(unittest.TestCase):
    """Тесты LivesBar."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((800, 600))

    def tearDown(self) -> None:
        pygame.quit()

    def test_draw_three_lives(self) -> None:
        """LivesBar рисует [###] для 3 жизней."""
        bar = LivesBar()

        class FakeState:
            player_lives = 3
            robot_lives = 3
            level = 2

        height = bar.draw(self.screen, FakeState(), 10, 10, Theme)
        self.assertGreater(height, 0)

    def test_draw_zero_lives(self) -> None:
        """LivesBar рисует [---] для 0 жизней."""
        bar = LivesBar()

        class FakeState:
            player_lives = 0
            robot_lives = 0
            level = 2

        height = bar.draw(self.screen, FakeState(), 10, 10, Theme)
        self.assertGreater(height, 0)

    def test_draw_half_lives(self) -> None:
        """LivesBar рисует [##-] для 2 из 3."""
        bar = LivesBar()

        class FakeState:
            player_lives = 2
            robot_lives = 1
            level = 1

        height = bar.draw(self.screen, FakeState(), 10, 10, Theme)
        self.assertGreater(height, 0)


class TestHintCounter(unittest.TestCase):
    """Тесты HintCounter."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((800, 600))

    def tearDown(self) -> None:
        pygame.quit()

    def test_draw_three(self) -> None:
        """HintCounter рисует [3]."""
        counter = HintCounter()
        height = counter.draw(self.screen, 3, 10, 10, Theme)
        self.assertGreater(height, 0)

    def test_draw_zero(self) -> None:
        """HintCounter рисует [0]."""
        counter = HintCounter()
        height = counter.draw(self.screen, 0, 10, 10, Theme)
        self.assertGreater(height, 0)

    def test_draw_ten(self) -> None:
        """HintCounter рисует [10]."""
        counter = HintCounter()
        height = counter.draw(self.screen, 10, 10, 10, Theme)
        self.assertGreater(height, 0)


class TestRobotFace(unittest.TestCase):
    """Тесты RobotFace."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((800, 600))

    def tearDown(self) -> None:
        pygame.quit()

    def test_draw_idle(self) -> None:
        """RobotFace не падает для idle."""
        face = RobotFace()
        height = face.draw(self.screen, "idle", 10, 10, Theme)
        self.assertGreater(height, 0)

    def test_draw_answered(self) -> None:
        """RobotFace не падает для answered."""
        face = RobotFace()
        height = face.draw(self.screen, "answered", 10, 10, Theme)
        self.assertGreater(height, 0)

    def test_draw_caught(self) -> None:
        """RobotFace не падает для caught."""
        face = RobotFace()
        height = face.draw(self.screen, "caught", 10, 10, Theme)
        self.assertGreater(height, 0)

    def test_draw_player_error(self) -> None:
        """RobotFace не падает для player_error."""
        face = RobotFace()
        height = face.draw(self.screen, "player_error", 10, 10, Theme)
        self.assertGreater(height, 0)

    def test_draw_unknown(self) -> None:
        """RobotFace не падает для неизвестного статуса."""
        face = RobotFace()
        height = face.draw(self.screen, "unknown", 10, 10, Theme)
        self.assertGreater(height, 0)


class TestBlinkingCursor(unittest.TestCase):
    """Тесты BlinkingCursor."""

    def test_update_changes_visibility(self) -> None:
        """BlinkingCursor update меняет видимость."""
        cursor = BlinkingCursor(blink_min_ms=100, blink_max_ms=120)
        initial = cursor.visible

        # Ждём достаточно долго для переключения
        for _ in range(20):
            cursor.update(0.01)

        self.assertNotEqual(cursor.visible, initial)

    def test_visible_after_creation(self) -> None:
        """Сразу после создания курсор видим."""
        cursor = BlinkingCursor()
        self.assertTrue(cursor.visible)


class TestTypewriter(unittest.TestCase):
    """Тесты Typewriter."""

    def test_skip_shows_full_text(self) -> None:
        """Typewriter skip показывает полный текст."""
        tw = Typewriter()
        tw.set_text("ПРИВЕТ МИР")
        tw.skip()
        self.assertEqual(tw.get_visible_text(), "ПРИВЕТ МИР")

    def test_skip_sets_done(self) -> None:
        """Typewriter skip устанавливает done=True."""
        tw = Typewriter()
        tw.set_text("ТЕСТ")
        tw.skip()
        self.assertTrue(tw.done)

    def test_initial_done(self) -> None:
        """Новый typewriter в состоянии done."""
        tw = Typewriter()
        self.assertTrue(tw.done)

    def test_update_progresses(self) -> None:
        """Typewriter update постепенно показывает текст."""
        tw = Typewriter()
        tw._speed = 0.0  # мгновенно для теста
        tw.set_text("ABC")

        # update должен показать весь текст
        tw.update(0.1)
        self.assertEqual(tw.get_visible_text(), "ABC")

    def test_get_visible_text_empty(self) -> None:
        """Typewriter с пустым текстом возвращает пустую строку."""
        tw = Typewriter()
        tw.set_text("")
        self.assertEqual(tw.get_visible_text(), "")


if __name__ == "__main__":
    unittest.main()
