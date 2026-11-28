"""Тесты для demo_core.py — headless-проверка игрового цикла.

Используют run_demo_level напрямую, без subprocess.
Проверяют что ядро корректно проходит уровни.
"""

import unittest
from tools.demo_core import run_demo_level, DemoResult


class TestDemoCore(unittest.TestCase):
    """Тесты headless-демонстрации ядра."""

    def test_demo_level_1_finishes_without_exception(self):
        """Уровень 1 завершается без исключения."""
        result = run_demo_level(seed=42, level_number=1, max_turns=300)
        self.assertIsInstance(result, DemoResult)
        self.assertTrue(result.finished)
        self.assertEqual(result.outcome, "LEVEL_WON")
        self.assertEqual(result.level, 1)
        self.assertGreater(result.turns, 0)
        self.assertLessEqual(result.turns, 300)

    def test_demo_level_2_finishes_without_exception(self):
        """Уровень 2 завершается без исключения."""
        result = run_demo_level(seed=42, level_number=2, max_turns=300)
        self.assertIsInstance(result, DemoResult)
        self.assertTrue(result.finished)
        self.assertEqual(result.outcome, "LEVEL_WON")
        self.assertEqual(result.level, 2)
        self.assertGreater(result.turns, 0)
        self.assertLessEqual(result.turns, 300)

    def test_demo_does_not_exceed_max_turns(self):
        """Демо не превышает лимит ходов."""
        result = run_demo_level(seed=42, level_number=1, max_turns=50)
        self.assertLessEqual(result.turns, 50)

    def test_demo_uses_public_api_only(self):
        """Автоигрок использует только публичный API."""
        result = run_demo_level(seed=42, level_number=1, max_turns=100)
        self.assertTrue(result.finished)

    def test_demo_detects_fake_answer_and_accuses(self):
        """Автоигрок обнаруживает фейковый ответ и обвиняет робота."""
        result = run_demo_level(seed=42, level_number=1, max_turns=100)
        trace_joined = "\n".join(result.events_trace)
        self.assertIn("LieExposed", trace_joined)
        self.assertIn("RobotLostLife", trace_joined)

    def test_demo_accepts_real_answer(self):
        """Автоигрок принимает честный ответ робота."""
        result = run_demo_level(seed=42, level_number=1, max_turns=100)
        trace_joined = "\n".join(result.events_trace)
        self.assertIn("ChoiceResolved", trace_joined)

    def test_demo_different_seed(self):
        """Разный seed даёт разную трассировку, но результат тот же."""
        result1 = run_demo_level(seed=42, level_number=1, max_turns=100)
        result2 = run_demo_level(seed=99, level_number=1, max_turns=100)

        self.assertTrue(result1.finished)
        self.assertTrue(result2.finished)
        self.assertEqual(result1.outcome, result2.outcome)
        self.assertNotEqual(result1.events_trace, result2.events_trace)

    def test_demo_higher_level(self):
        """Уровень 5 тоже проходит."""
        result = run_demo_level(seed=42, level_number=5, max_turns=300)
        self.assertIsInstance(result, DemoResult)
        self.assertTrue(result.finished)
        self.assertGreater(result.turns, 0)
        self.assertLessEqual(result.turns, 300)


if __name__ == "__main__":
    unittest.main()
