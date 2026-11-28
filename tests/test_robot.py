"""Тесты для core/robot.py."""

import random
import unittest
from core.database import CityDatabase
from core.robot import Robot, RobotAnswer
from core.city_utils import normalize_city_name


class TestRobotAnswer(unittest.TestCase):
    """Тесты RobotAnswer."""

    def test_defaults(self):
        ans = RobotAnswer(
            display_name="Тестовск",
            normalized_name="тестовск",
            is_fake=True,
        )
        self.assertFalse(ans.resolved)

    def test_resolved_true(self):
        ans = RobotAnswer(
            display_name="Тестовск",
            normalized_name="тестовск",
            is_fake=True,
            resolved=True,
        )
        self.assertTrue(ans.resolved)


class TestRobot(unittest.TestCase):
    """Тесты Robot."""

    def setUp(self):
        self.db = CityDatabase()
        self.rng = random.Random(42)
        self.robot = Robot(self.db, self.rng)

    def test_choose_honest_answer_is_real(self):
        """Честный ответ всегда реальный."""
        answer = self.robot.choose_answer(
            "м",
            should_lie=False,
            used_names=set(),
        )
        self.assertIsNotNone(answer)
        self.assertFalse(answer.is_fake)
        self.assertTrue(self.db.is_real_city(answer.normalized_name))

    def test_choose_fake_answer_is_fake(self):
        """Ложный ответ — фейк, если возможно."""
        if self.db.fake_cities:
            # Найдём букву с фейками
            letter_with_fakes = None
            for norm_name in self.db.fake_cities:
                if norm_name:
                    letter_with_fakes = norm_name[0]
                    break

            if letter_with_fakes:
                answer = self.robot.choose_answer(
                    letter_with_fakes,
                    should_lie=True,
                    used_names=set(),
                )
                self.assertIsNotNone(answer)
                self.assertTrue(answer.is_fake)
        else:
            # Если фейков нет, fallback — честный
            answer = self.robot.choose_answer(
                "м",
                should_lie=True,
                used_names=set(),
            )
            # Может быть честный (fallback)
            self.assertIsNotNone(answer)

    def test_robot_no_repeat(self):
        """Робот не повторяет использованные города."""
        used = set()

        answer1 = self.robot.choose_answer(
            "м",
            should_lie=False,
            used_names=used,
        )
        self.assertIsNotNone(answer1)
        used.add(answer1.normalized_name)

        answer2 = self.robot.choose_answer(
            "м",
            should_lie=False,
            used_names=used,
        )
        if answer2:
            self.assertNotEqual(answer2.normalized_name, answer1.normalized_name)

    def test_robot_generated_fake_respects_letter(self):
        """Генерированный фейк уважает первую букву."""
        # Если готовых фейков мало, используем букву без фейков
        letter = "а"
        # Убедимся, что нет фейков на эту букву
        existing_fakes = self.db.get_fake_cities_by_letter(letter, set())

        # Всё равно проверим: ответ должен начинаться на нужную букву
        answer = self.robot.choose_answer(
            letter,
            should_lie=True,
            used_names=set(),
        )
        self.assertIsNotNone(answer)
        if answer.normalized_name:
            self.assertEqual(answer.normalized_name[0], letter)

    def test_robot_returns_none_when_no_cities(self):
        """Если городов нет — None."""
        # Создаём пустую базу
        empty_db = CityDatabase(
            cities_path="nonexistent_cities.txt",
            fakes_path="nonexistent_fakes.txt",
        )
        empty_robot = Robot(empty_db, random.Random(0))

        answer = empty_robot.choose_answer(
            "а",
            should_lie=False,
            used_names=set(),
        )
        self.assertIsNone(answer)

    def test_robot_honest_fallback_when_no_letter_cities(self):
        """Робот ищет любой город если на букву нет городов."""
        # Буква "я" может быть редкой
        answer = self.robot.choose_answer(
            "я",
            should_lie=False,
            used_names=set(),
        )
        # Должен найти хотя бы что-то (fallback на любой город)
        # Или None если база пуста
        if answer is not None:
            self.assertFalse(answer.is_fake)
            self.assertTrue(self.db.is_real_city(answer.normalized_name))


if __name__ == "__main__":
    unittest.main()
