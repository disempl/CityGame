"""Тесты нормализации, правил букв и загрузки данных."""

import tempfile
import unittest
from pathlib import Path

from city_utils import (
    get_first_letter,
    get_next_letter,
    load_cities,
    load_fakes,
    normalize_city_name,
)


class TestNormalizeCityName(unittest.TestCase):
    """Нормализация названий: регистр, пробелы, ё, префиксы, дефисы."""

    def test_simple(self) -> None:
        self.assertEqual(normalize_city_name("Москва"), "москва")

    def test_strips_spaces(self) -> None:
        self.assertEqual(normalize_city_name("  Москва "), "москва")

    def test_lowercases(self) -> None:
        self.assertEqual(normalize_city_name("МОСКВА"), "москва")

    def test_yo_to_e(self) -> None:
        self.assertEqual(normalize_city_name("Ёкатеринбург"), "екатеринбург")

    def test_prefix_gorod(self) -> None:
        self.assertEqual(normalize_city_name("город Москва"), "москва")

    def test_prefix_g_dot(self) -> None:
        self.assertEqual(normalize_city_name("г. Москва"), "москва")

    def test_keeps_hyphen(self) -> None:
        self.assertEqual(normalize_city_name("Ростов-на-Дону"), "ростов-на-дону")

    def test_collapses_spaces(self) -> None:
        self.assertEqual(
            normalize_city_name("НАБЕРЕЖНЫЕ   ЧЕЛНЫ"), "набережные челны"
        )


class TestGetNextLetter(unittest.TestCase):
    """Правило последней буквы с пропуском ь/ъ/ы/й."""

    def test_regular(self) -> None:
        self.assertEqual(get_next_letter("Москва"), "а")
        self.assertEqual(get_next_letter("Анапа"), "а")

    def test_soft_sign(self) -> None:
        self.assertEqual(get_next_letter("Пермь"), "м")

    def test_hard_sign(self) -> None:
        self.assertEqual(get_next_letter("Керчь"), "ч")

    def test_adjective_y(self) -> None:
        self.assertEqual(get_next_letter("Грозный"), "н")
        self.assertEqual(get_next_letter("Белый"), "л")

    def test_two_words(self) -> None:
        self.assertEqual(get_next_letter("Набережные Челны"), "н")

    def test_hyphenated(self) -> None:
        self.assertEqual(get_next_letter("Ростов-на-Дону"), "у")
        # По правилам ТЗ берётся последнее слово и пропускаются окончания:
        # "Санкт-Петербург" -> "петербург" -> "г". Пример "р" в ТЗ противоречит
        # собственным правилам — реализованы правила, зафиксировано здесь.
        self.assertEqual(get_next_letter("Санкт-Петербург"), "г")

    def test_never_returns_problem_endings(self) -> None:
        for city in ("Пермь", "Керчь", "Грозный", "Чебоксары"):
            self.assertNotIn(get_next_letter(city), ("ь", "ъ", "ы", "й"))

    def test_empty_input(self) -> None:
        self.assertEqual(get_next_letter(""), "")


class TestGetFirstLetter(unittest.TestCase):
    """Первая буква города; ё считается е."""

    def test_regular(self) -> None:
        self.assertEqual(get_first_letter("Москва"), "м")
        self.assertEqual(get_first_letter("Анапа"), "а")

    def test_yo(self) -> None:
        self.assertEqual(get_first_letter("Ёкатеринбург"), "е")

    def test_uppercase(self) -> None:
        self.assertEqual(get_first_letter("СОЧИ"), "с")


class TestLoading(unittest.TestCase):
    """Загрузка файлов данных: комментарии, дубликаты, ошибки."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_load_cities_skips_comments_and_duplicates(self) -> None:
        path = self.root / "cities.txt"
        path.write_text(
            "# комментарий\nМосква\n  \nмосква\nСанкт-Петербург\n",
            encoding="utf-8",
        )
        cities = load_cities(path)
        self.assertEqual(cities["москва"], "Москва")  # первый вариант выигрывает
        self.assertIn("санкт-петербург", cities)
        self.assertEqual(len(cities), 2)

    def test_missing_cities_file_exits_with_error(self) -> None:
        from city_utils import DataLoadError
        with self.assertRaises(DataLoadError) as ctx:
            load_cities(self.root / "нет_такого.txt")
        self.assertIn("не найден", str(ctx.exception))

    def test_empty_cities_file_exits_with_error(self) -> None:
        from city_utils import DataLoadError
        path = self.root / "cities.txt"
        path.write_text("# только комментарий\n\n", encoding="utf-8")
        with self.assertRaises(DataLoadError):
            load_cities(path)

    def test_missing_fakes_is_not_error(self) -> None:
        self.assertEqual(load_fakes(self.root / "нет.txt"), {})

    def test_empty_fakes_is_not_error(self) -> None:
        path = self.root / "fakes.txt"
        path.write_text("\n# comment\n", encoding="utf-8")
        self.assertEqual(load_fakes(path), {})

    def test_fakes_do_not_intersect_real_cities(self) -> None:
        fakes_path = self.root / "fakes.txt"
        fakes_path.write_text("Фейкоград\nМосква\n", encoding="utf-8")
        real = {"москва": "Москва"}
        fakes = load_fakes(fakes_path, real)
        self.assertIn("фейкоград", fakes)
        self.assertNotIn("москва", fakes)


if __name__ == "__main__":
    unittest.main()
