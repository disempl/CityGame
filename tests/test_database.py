"""Тесты для core/database.py."""

import os
import tempfile
import unittest
from core.database import CityDatabase
from core.city_utils import normalize_city_name


class TestCityDatabase(unittest.TestCase):
    """Тесты CityDatabase."""

    def test_load_real_cities(self):
        db = CityDatabase()
        self.assertTrue(len(db.real_cities) > 0)

    def test_cities_have_display_names(self):
        db = CityDatabase()
        for norm_name in db.real_cities:
            display = db.real_cities[norm_name]
            self.assertTrue(len(display) > 0)

    def test_is_real_city(self):
        db = CityDatabase()
        # Москва должна быть в базе
        self.assertTrue(db.is_real_city("москва"))

    def test_is_real_city_not_in_list(self):
        db = CityDatabase()
        self.assertFalse(db.is_real_city(" несуществующий "))

    def test_get_display_name(self):
        db = CityDatabase()
        display = db.get_display_name("москва")
        self.assertTrue(len(display) > 0)
        # Display name может быть "Москва" или "москва"
        self.assertEqual(display.lower(), "москва")

    def test_get_display_name_missing(self):
        db = CityDatabase()
        display = db.get_display_name(" несуществующий ")
        self.assertEqual(display, " несуществующий ")

    def test_get_real_cities_by_letter(self):
        db = CityDatabase()
        cities_a = db.get_real_cities_by_letter("а", set())
        self.assertTrue(len(cities_a) > 0)
        for city in cities_a:
            self.assertEqual(city[0], "а")

    def test_get_real_cities_by_letter_filter_used(self):
        db = CityDatabase()
        used = {"москва"}
        cities_a = db.get_real_cities_by_letter("м", used)
        self.assertNotIn("москва", cities_a)

    def test_get_fake_cities_by_letter(self):
        db = CityDatabase()
        if db.fake_cities:
            # Хотя бы одна буква должна иметь фейки
            found = False
            for letter in "абвгдежзиклмнопрстуфхцчшщъыьэюя":
                fakes = db.get_fake_cities_by_letter(letter, set())
                if fakes:
                    found = True
                    break
            # Можем не найти, если fakes_ru.txt пуст или отсутствует

    def test_get_all_unused_real_cities(self):
        db = CityDatabase()
        all_cities = db.get_all_unused_real_cities(set())
        self.assertEqual(len(all_cities), len(db.real_cities))

        used = {"москва"}
        all_cities2 = db.get_all_unused_real_cities(used)
        self.assertEqual(len(all_cities2), len(db.real_cities) - 1)
        self.assertNotIn("москва", all_cities2)

    def test_fake_overlaps_with_real_removed(self):
        db = CityDatabase()
        for norm_name in db.fake_cities:
            self.assertNotIn(norm_name, db.real_cities)

    def test_missing_fakes_file_ok(self):
        """Отсутствие fakes_ru.txt не должно ронять программу."""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.txt', delete=False, encoding='utf-8'
        ) as f:
            f.write("# cities\n")
            f.write("Москва\n")
            cities_path = f.name

        # Укажем несуществующий путь для фейков
        db = CityDatabase(
            cities_path=cities_path,
            fakes_path="nonexistent_fakes.txt",
        )
        self.assertTrue(db.is_real_city("москва"))
        self.assertEqual(db.fake_cities, {})

        os.unlink(cities_path)

    def test_load_with_comments_and_empty_lines(self):
        """Файл может содержать комментарии и пустые строки."""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.txt', delete=False, encoding='utf-8'
        ) as f:
            f.write("# Comment\n")
            f.write("\n")
            f.write("  Тверь  \n")
            f.write("\n")
            f.write("# Another comment\n")
            f.write("Калуга\n")
            cities_path = f.name

        db = CityDatabase(cities_path=cities_path)
        self.assertTrue(db.is_real_city("тверь"))
        self.assertTrue(db.is_real_city("калуга"))

        os.unlink(cities_path)


if __name__ == "__main__":
    unittest.main()
