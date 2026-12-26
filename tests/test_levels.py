"""Тесты для core/levels.py."""

import random
import unittest
from core.levels import LevelConfig


class TestLevelConfig(unittest.TestCase):
    """Тесты конфигурации уровней."""

    def test_level_1_params(self):
        cfg = LevelConfig(1)
        self.assertEqual(cfg.level_number, 1)
        self.assertEqual(cfg.target_moves, 10)
        self.assertEqual(cfg.player_lives, 3)
        self.assertEqual(cfg.robot_lives, 1)
        self.assertEqual(cfg.lie_start, 1)
        self.assertEqual(cfg.hints_per_level, 1)

    def test_level_2_params(self):
        cfg = LevelConfig(2)
        self.assertEqual(cfg.level_number, 2)
        self.assertEqual(cfg.target_moves, 15)
        self.assertEqual(cfg.player_lives, 3)
        self.assertEqual(cfg.robot_lives, 3)
        self.assertEqual(cfg.lie_start, 1)
        self.assertEqual(cfg.hints_per_level, 2)

    def test_level_10_params(self):
        cfg = LevelConfig(10)
        self.assertEqual(cfg.level_number, 10)
        self.assertEqual(cfg.target_moves, 55)
        self.assertEqual(cfg.player_lives, 3)
        self.assertEqual(cfg.robot_lives, 3)
        self.assertEqual(cfg.lie_start, 1)
        self.assertEqual(cfg.hints_per_level, 10)

    def test_invalid_level_number_raises(self):
        with self.assertRaises(ValueError):
            LevelConfig(0)
        with self.assertRaises(ValueError):
            LevelConfig(11)

    def test_target_moves_formula(self):
        for level in range(1, 11):
            cfg = LevelConfig(level)
            expected = 10 + (level - 1) * 5
            self.assertEqual(cfg.target_moves, expected)


class TestCalculateLieChance(unittest.TestCase):
    """Тесты calculate_lie_chance."""

    def test_level_1_zero_robot_lives(self):
        cfg = LevelConfig(1)
        self.assertEqual(cfg.calculate_lie_chance(5, 0), 0.0)

    def test_level_1_before_lie_start(self):
        cfg = LevelConfig(1)
        # lie_start = 1, response_number < 1 невозможен, но проверим
        self.assertEqual(cfg.calculate_lie_chance(0, 1), 0.0)

    def test_level_1_after_target_moves(self):
        cfg = LevelConfig(1)
        # После 10 ходов вероятность = 1.0
        self.assertEqual(cfg.calculate_lie_chance(11, 1), 1.0)
        self.assertEqual(cfg.calculate_lie_chance(20, 1), 1.0)

    def test_level_1_chance_grows(self):
        cfg = LevelConfig(1)
        # response_number = 1, robot_lives = 1
        # remaining_slots = 10 - 1 + 1 = 10
        # chance = 1 / 10 = 0.1
        self.assertAlmostEqual(cfg.calculate_lie_chance(1, 1), 0.1)

        # response_number = 5, robot_lives = 1
        # remaining_slots = 10 - 5 + 1 = 6
        # chance = 1 / 6
        self.assertAlmostEqual(cfg.calculate_lie_chance(5, 1), 1 / 6)

        # response_number = 10, robot_lives = 1
        # remaining_slots = 10 - 10 + 1 = 1
        # chance = 1 / 1 = 1.0
        self.assertAlmostEqual(cfg.calculate_lie_chance(10, 1), 1.0)

    def test_level_2_chance_grows(self):
        cfg = LevelConfig(2)
        # response_number = 1, robot_lives = 3
        # remaining_slots = 15 - 1 + 1 = 15
        # chance = 3 / 15 = 0.2
        self.assertAlmostEqual(cfg.calculate_lie_chance(1, 3), 0.2)

        # response_number = 5, robot_lives = 3
        # remaining_slots = 15 - 5 + 1 = 11
        # chance = 3 / 11
        self.assertAlmostEqual(cfg.calculate_lie_chance(5, 3), 3 / 11)

    def test_chance_capped_at_1_0(self):
        cfg = LevelConfig(2)
        # Если robot_lives = 3, но response_number близко к target_moves
        # remaining_slots может быть 1, chance = 3 / 1 = 3.0, cap = 1.0
        self.assertAlmostEqual(cfg.calculate_lie_chance(14, 3), 1.0)


class TestShouldLie(unittest.TestCase):
    """Тесты should_lie."""

    def test_should_lie_with_deterministic_rng(self):
        cfg = LevelConfig(1)
        rng = random.Random(42)

        # При seed=42 и chance=0.1, должно рандомно решить
        result = cfg.should_lie(1, 1, rng)
        self.assertIsInstance(result, bool)

    def test_should_lie_when_chance_is_0(self):
        cfg = LevelConfig(1)
        rng = random.Random(0)
        # chance = 0.0, всегда False
        self.assertFalse(cfg.should_lie(0, 1, rng))

    def test_should_lie_when_chance_is_1(self):
        cfg = LevelConfig(1)
        rng = random.Random(0)
        # chance = 1.0, всегда True
        self.assertTrue(cfg.should_lie(11, 1, rng))

    def test_should_lie_zero_robot_lives(self):
        cfg = LevelConfig(1)
        rng = random.Random(0)
        # chance = 0.0
        self.assertFalse(cfg.should_lie(5, 0, rng))


if __name__ == "__main__":
    unittest.main()
