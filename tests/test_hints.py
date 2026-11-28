"""Тесты для core/hints.py."""

import random
import unittest
from core.database import CityDatabase
from core.hints import choose_hint_city, HintResult


class TestChooseHintCity(unittest.TestCase):
    """Тесты choose_hint_city."""

    def setUp(self):
        self.db = CityDatabase()
        self.rng = random.Random(42)

    def test_hint_returns_real_city(self):
        """Подсказка возвращает реальный город."""
        result = choose_hint_city(
            self.db,
            required_letter=None,
            used_names=set(),
            rng=self.rng,
        )
        self.assertTrue(result.ok)
        self.assertIsNotNone(result.city_display)
        self.assertIsNotNone(result.normalized_name)
        self.assertTrue(self.db.is_real_city(result.normalized_name))

    def test_hint_respects_required_letter(self):
        """Подсказка уважает required_letter."""
        result = choose_hint_city(
            self.db,
            required_letter="м",
            used_names=set(),
            rng=self.rng,
        )
        if result.ok:
            self.assertEqual(result.normalized_name[0], "м")

    def test_hint_does_not_return_used_city(self):
        """Подсказка не возвращает использованный город."""
        used = {"москва"}
        result = choose_hint_city(
            self.db,
            required_letter="м",
            used_names=used,
            rng=self.rng,
        )
        if result.ok:
            self.assertNotEqual(result.normalized_name, "москва")

    def test_hint_no_candidates_returns_ok_false(self):
        """Если кандидатов нет, ok=False."""
        # Используем редкую букву и используем все города на неё
        used = set(self.db.get_real_cities_by_letter("ъ", set()))
        # Если городов на "ъ" нет вообще — ok=False сразу
        if used:
            result = choose_hint_city(
                self.db,
                required_letter="ъ",
                used_names=used,
                rng=self.rng,
            )
            # Все города на "ъ" использованы — ok=False
            self.assertFalse(result.ok)
        else:
            # Городов на "ъ" нет — ok=False
            result = choose_hint_city(
                self.db,
                required_letter="ъ",
                used_names=set(),
                rng=self.rng,
            )
            self.assertFalse(result.ok)

    def test_hint_does_not_change_used_names(self):
        """Подсказка не меняет used_names."""
        used_before = {"москва"}
        used_copy = set(used_before)

        choose_hint_city(
            self.db,
            required_letter="м",
            used_names=used_before,
            rng=self.rng,
        )

        self.assertEqual(used_before, used_copy)

    def test_hint_does_not_add_to_used_names(self):
        """Подсказанный город не добавляется в used_names."""
        used = set()
        result = choose_hint_city(
            self.db,
            required_letter=None,
            used_names=used,
            rng=self.rng,
        )
        if result.ok:
            self.assertNotIn(result.normalized_name, used)

    def test_hint_format_message(self):
        """Подсказка имеет формат сообщения."""
        result = choose_hint_city(
            self.db,
            required_letter=None,
            used_names=set(),
            rng=self.rng,
        )
        if result.ok:
            self.assertTrue(result.message.startswith("ПОДСКАЗКА:"))

    def test_hint_no_candidates_message(self):
        """Сообщение когда кандидатов нет."""
        result = choose_hint_city(
            self.db,
            required_letter="ъ",
            used_names=set(),
            rng=self.rng,
        )
        if not result.ok:
            self.assertEqual(result.message, "СВОБОДНЫХ ГОРОДОВ НЕТ")
            self.assertIsNone(result.city_display)
            self.assertIsNone(result.normalized_name)


if __name__ == "__main__":
    unittest.main()
