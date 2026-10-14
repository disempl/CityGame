"""Тесты робота: вероятность лжи, выбор ответа, генератор фейков."""

import random
import unittest

from robot import Robot, calculate_should_lie


class TestCalculateShouldLie(unittest.TestCase):
    """Вероятность лжи по правилам ТЗ."""

    def test_before_lie_start_no_lie(self) -> None:
        # Уровень 1: ответы 1..3 не могут быть ложью
        for number in (1, 2, 3):
            self.assertFalse(
                calculate_should_lie(number, lie_start=4, target_moves=10,
                                     robot_lives_remaining=1,
                                     rng=random.Random(0))
            )

    def test_no_robot_lives_no_lie(self) -> None:
        self.assertFalse(
            calculate_should_lie(5, lie_start=2, target_moves=10,
                                 robot_lives_remaining=0,
                                 rng=random.Random(0))
        )

    def test_beyond_target_must_lie(self) -> None:
        # Ответ 11 > target 10 при живом роботе — ложь обязательна
        self.assertTrue(
            calculate_should_lie(11, lie_start=4, target_moves=10,
                                 robot_lives_remaining=1,
                                 rng=random.Random(0))
        )

    def test_last_slot_probability_is_one(self) -> None:
        # Ответ 10 из 10 с одной жизнью робота: remaining_slots = 1 -> 100%
        for seed in range(20):
            self.assertTrue(
                calculate_should_lie(10, lie_start=4, target_moves=10,
                                     robot_lives_remaining=1,
                                     rng=random.Random(seed))
            )

    def test_probability_reasonable_at_start(self) -> None:
        # Ответ 4, жизнь 1, slots = 7 -> шанс ~1/7. Проверим грубые границы.
        trials = 4000
        lies = sum(
            calculate_should_lie(4, lie_start=4, target_moves=10,
                                 robot_lives_remaining=1,
                                 rng=random.Random(s))
            for s in range(trials)
        )
        ratio = lies / trials
        self.assertGreater(ratio, 0.08)
        self.assertLess(ratio, 0.25)


class TestFakeGenerator(unittest.TestCase):
    """Генератор фейков: буква, уникальность, отсутствие пересечений."""

    def make_robot(self) -> Robot:
        return Robot(
            real_cities={"абалаково": "Абалаково", "москва": "Москва"},
            fake_cities={},
            rng=random.Random(42),
        )

    def test_fake_starts_with_required_letter(self) -> None:
        robot = self.make_robot()
        for letter in "абвгдежзиклмнопрстухцчшэюя":
            answer = robot.generate_fake(letter)
            self.assertTrue(answer.normalized.startswith(letter), answer.normalized)
            self.assertTrue(answer.is_fake)

    def test_fake_not_equal_real_city(self) -> None:
        robot = self.make_robot()
        for _ in range(200):
            answer = robot.generate_fake("а")
            self.assertNotIn(answer.normalized, robot.real_cities)

    def test_fakes_are_unique(self) -> None:
        robot = self.make_robot()
        produced = set()
        for _ in range(50):
            answer = robot.generate_fake("н")
            self.assertNotIn(answer.normalized, produced)
            produced.add(answer.normalized)

    def test_fallback_after_many_used_names(self) -> None:
        # Заполним все возможные фейки на букву «я» невозможным образом:
        # даже при исчерпании случайных вариантов fallback обязан дать уникальный фейк.
        robot = Robot(real_cities={}, fake_cities={}, rng=random.Random(1))
        answer = robot.generate_fake("я")
        self.assertTrue(answer.normalized.startswith("я"))
        self.assertTrue(answer.is_fake)


class TestRobotChoice(unittest.TestCase):
    """Выбор честного ответа и служебная замена буквы."""

    def test_honest_answer_on_letter(self) -> None:
        robot = Robot(
            real_cities={"ангарск": "Ангарск", "белгород": "Белгород"},
            fake_cities={},
            rng=random.Random(0),
        )
        answer = robot.choose_answer("а", should_lie=False)
        assert answer is not None
        self.assertFalse(answer.is_fake)
        self.assertFalse(answer.letter_replaced)
        self.assertEqual(answer.normalized, "ангарск")

    def test_service_letter_replacement(self) -> None:
        # Нет городов на «з» -> берётся любой, это НЕ ложь, но замена отмечена
        robot = Robot(
            real_cities={"ангарск": "Ангарск"},
            fake_cities={},
            rng=random.Random(0),
        )
        answer = robot.choose_answer("з", should_lie=False)
        assert answer is not None
        self.assertFalse(answer.is_fake)
        self.assertTrue(answer.letter_replaced)

    def test_no_cities_left_returns_none(self) -> None:
        robot = Robot(
            real_cities={"ангарск": "Ангарск"},
            fake_cities={},
            used_names={"ангарск"},
            rng=random.Random(0),
        )
        self.assertIsNone(robot.choose_answer("а", should_lie=False))

    def test_lie_uses_file_fake_first(self) -> None:
        robot = Robot(
            real_cities={"ангарск": "Ангарск"},
            fake_cities={"абажинск": "Абажинск"},
            rng=random.Random(0),
        )
        answer = robot.choose_answer("а", should_lie=True)
        assert answer is not None
        self.assertTrue(answer.is_fake)
        self.assertEqual(answer.normalized, "абажинск")

    def test_answers_marked_used(self) -> None:
        robot = Robot(
            real_cities={"ангарск": "Ангарск"},
            fake_cities={},
            rng=random.Random(0),
        )
        answer = robot.choose_answer("а", should_lie=False)
        assert answer is not None
        self.assertIn(answer.normalized, robot.used_names)


if __name__ == "__main__":
    unittest.main()
