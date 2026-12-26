"""Загрузка и хранение баз городов.

CityDatabase загружает реальные и фейковые города из файлов,
нормализует названия и предоставляет методы поиска.
"""

import os
import sys
from typing import Optional

from .city_utils import normalize_city_name

# Базовый путь для data/: в frozen-сборке (PyInstaller) ресурсы лежат
# в sys._MEIPASS (onefile) или рядом с exe (one-dir) — баг F-10: без
# этого dist без data/ «запускался нерабочей» (тихая деградация в пустую БД).
if getattr(sys, "_MEIPASS", None):
    _BASE_DIR = sys._MEIPASS
else:
    # Разработка: каталог проекта — родитель core/
    _BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_CITIES_PATH = os.path.join(_BASE_DIR, "data", "cities_ru.txt")
_DEFAULT_FAKES_PATH = os.path.join(_BASE_DIR, "data", "fakes_ru.txt")


class CityDatabase:
    """Хранит и предоставляет доступ к базам городов."""

    def __init__(
        self,
        cities_path: str | None = None,
        fakes_path: str | None = None,
    ):
        """Инициализация базы данных городов.

        Args:
            cities_path: Путь к файлу с реальными городами.
                         Если None — ищет data/cities_ru.txt.
            fakes_path: Путь к файлу с фейковыми городами.
                        Если None — ищет data/fakes_ru.txt.
        """
        if cities_path is None:
            cities_path = _DEFAULT_CITIES_PATH
        if fakes_path is None:
            fakes_path = _DEFAULT_FAKES_PATH

        # Пути сохраняются: точка входа показывает их в fail-fast
        # сообщении при пустой БД (баг F-10).
        self.cities_path = cities_path
        self.fakes_path = fakes_path

        self.real_cities: dict[str, str] = {}
        self.fake_cities: dict[str, str] = {}

        self._load_file(cities_path, self.real_cities)
        self._load_file(fakes_path, self.fake_cities)

        # Исключить фейки, совпадающие с реальными городами
        self._remove_fake_overlaps()

    @staticmethod
    def _load_file(file_path: str, target_dict: dict[str, str]) -> None:
        """Загружает города из файла в target_dict.

        Формат файла:
        - UTF-8;
        - один город на строку;
        - пустые строки игнорируются;
        - строки, начинающиеся с #, игнорируются.

        Args:
            file_path: Путь к файлу.
            target_dict: Словарь для загрузки (normalized_name -> display_name).
        """
        if not os.path.exists(file_path):
            # Отсутствие файла не является ошибкой
            return

        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                normalized = normalize_city_name(line)
                if normalized:
                    target_dict[normalized] = line

    def _remove_fake_overlaps(self) -> None:
        """Исключить фейковые города, совпадающие с реальными."""
        for norm_name in list(self.fake_cities.keys()):
            if norm_name in self.real_cities:
                del self.fake_cities[norm_name]

    def is_real_city(self, normalized_name: str) -> bool:
        """Проверяет, является ли город реальным.

        Args:
            normalized_name: Нормализованное название города.

        Returns:
            True если город есть в базе реальных городов.
        """
        return normalized_name in self.real_cities

    def is_fake_city(self, normalized_name: str) -> bool:
        """Проверяет, является ли город фейковым.

        Args:
            normalized_name: Нормализованное название города.

        Returns:
            True если город есть в базе фейковых городов.
        """
        return normalized_name in self.fake_cities

    def get_display_name(self, normalized_name: str) -> str:
        """Возвращает оригинальное название города.

        Args:
            normalized_name: Нормализованное название города.

        Returns:
            Оригинальное название или нормализованное, если не найдено.
        """
        if normalized_name in self.real_cities:
            return self.real_cities[normalized_name]
        if normalized_name in self.fake_cities:
            return self.fake_cities[normalized_name]
        return normalized_name

    def get_real_cities_by_letter(
        self,
        letter: str,
        used_names: set[str],
    ) -> list[str]:
        """Возвращает реальные города на заданную букву.

        Исключает уже использованные города.

        Args:
            letter: Буква для фильтрации.
            used_names: Набор уже использованных нормализованных названий.

        Returns:
            Список нормализованных названий, отсортированный.
        """
        letter = letter.lower()
        result = []
        for norm_name in self.real_cities:
            if norm_name not in used_names and norm_name and norm_name[0] == letter:
                result.append(norm_name)
        return sorted(result)

    def get_fake_cities_by_letter(
        self,
        letter: str,
        used_names: set[str],
    ) -> list[str]:
        """Возвращает фейковые города на заданную букву.

        Исключает уже использованные города.

        Args:
            letter: Буква для фильтрации.
            used_names: Набор уже использованных нормализованных названий.

        Returns:
            Список нормализованных названий, отсортированный.
        """
        letter = letter.lower()
        result = []
        for norm_name in self.fake_cities:
            if norm_name not in used_names and norm_name and norm_name[0] == letter:
                result.append(norm_name)
        return sorted(result)

    def get_all_unused_real_cities(self, used_names: set[str]) -> list[str]:
        """Возвращает все неиспользованные реальные города.

        Args:
            used_names: Набор уже использованных нормализованных названий.

        Returns:
            Список нормализованных названий, отсортированный.
        """
        result = []
        for norm_name in self.real_cities:
            if norm_name not in used_names:
                result.append(norm_name)
        return sorted(result)
