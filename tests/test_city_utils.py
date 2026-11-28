"""Тесты для core/city_utils.py."""

import unittest
from core.city_utils import (
    normalize_city_name,
    get_first_letter,
    get_next_letter,
)


class TestNormalizeCityName(unittest.TestCase):
    """Тесты normalize_city_name."""

    def test_simple_city(self):
        self.assertEqual(normalize_city_name("Москва"), "москва")

    def test_with_spaces(self):
        self.assertEqual(normalize_city_name("  Москва  "), "москва")

    def test_with_prefix_g(self):
        self.assertEqual(
            normalize_city_name("г. Санкт-Петербург"),
            "санкт-петербург",
        )

    def test_with_prefix_g_space(self):
        self.assertEqual(
            normalize_city_name("г Санкт-Петербург"),
            "санкт-петербург",
        )

    def test_with_prefix_gorod(self):
        self.assertEqual(
            normalize_city_name("город Москва"),
            "москва",
        )

    def test_yo_to_e(self):
        self.assertEqual(normalize_city_name("Ёкатеринбург"), "екатеринбург")

    def test_double_spaces(self):
        self.assertEqual(
            normalize_city_name("Санкт    Петербург"),
            "санкт петербург",
        )

    def test_empty(self):
        self.assertEqual(normalize_city_name(""), "")

    def test_all_spaces(self):
        self.assertEqual(normalize_city_name("   "), "")


class TestGetFirstLetter(unittest.TestCase):
    """Тесты get_first_letter."""

    def test_moscow(self):
        self.assertEqual(get_first_letter("Москва"), "м")

    def test_yekaterinburg(self):
        self.assertEqual(get_first_letter("Ёкатеринбург"), "е")

    def test_saint_petersburg(self):
        self.assertEqual(get_first_letter("Санкт-Петербург"), "с")

    def test_empty(self):
        self.assertEqual(get_first_letter(""), "")


class TestGetNextLetter(unittest.TestCase):
    """Тесты get_next_letter."""

    def test_moscow(self):
        self.assertEqual(get_next_letter("Москва"), "а")

    def test_perm(self):
        self.assertEqual(get_next_letter("Пермь"), "м")

    def test_grozny(self):
        self.assertEqual(get_next_letter("Грозный"), "н")

    def test_naberezhnye_chelny(self):
        self.assertEqual(get_next_letter("Набережные Челны"), "н")

    def test_rostov_on_don(self):
        self.assertEqual(get_next_letter("Ростов-на-Дону"), "у")

    def test_kaluga(self):
        self.assertEqual(get_next_letter("Калуга"), "а")

    def test_tver(self):
        self.assertEqual(get_next_letter("Тверь"), "р")


if __name__ == "__main__":
    unittest.main()
