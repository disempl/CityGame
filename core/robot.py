"""Логика робота.

Robot выбирает честные и фейковые ответы, генерирует фейковые
города и не повторяет использованные названия.
"""

import random
import re
from dataclasses import dataclass

from .city_utils import get_next_letter
from .database import CityDatabase


@dataclass
class RobotAnswer:
    """Ответ робота."""
    display_name: str
    normalized_name: str
    is_fake: bool
    resolved: bool = False


class Robot:
    """ИИ-противник в игре «Города против робота»."""

    # Слоги и окончания для генерации фейковых городов
    _SYLLABLES = [
        "ба", "бо", "бу", "бы",
        "ва", "во", "ву", "вы",
        "га", "го", "гу", "гы",
        "да", "до", "ду", "ды",
        "жа", "жо", "жу", "лы",
        "за", "зо", "зу", "зь",
        "ка", "ко", "ку", "кы",
        "ла", "ло", "лу", "лы",
        "ма", "мо", "му", "мы",
        "на", "но", "ну", "нь",
        "па", "по", "пу", "пы",
        "ра", "ро", "ру", "ры",
        "са", "со", "су", "сь",
        "та", "то", "ту", "ты",
        "фа", "фо", "фу", "фы",
        "ха", "хо", "ху",
        "ца", "цо", "цу",
        "ча", "чо", "цу", "чы",
        "ша", "шо", "шу", "шы",
        "ща", "що", "щу", "щы",
    ]

    _ENDINGS = [
        "град", "грод",
        "ск", "ков", "ков", "лов",
        "поль", "бург", "берг",
        "инск", "инь", "ень",
        "мир", "град", "поль",
        "ов", "ев", "ин", "ич",
    ]

    def __init__(self, database: CityDatabase, rng: random.Random):
        """Инициализация робота.

        Args:
            database: База данных городов.
            rng: Генератор случайных чисел.
        """
        self.database = database
        self.rng = rng

    def choose_answer(
        self,
        required_letter: str,
        should_lie: bool,
        used_names: set[str],
    ) -> 'RobotAnswer | None':
        """Выбирает ответ робота.

        Args:
            required_letter: Буква, на которую должен начинаться город.
            should_lie: Должен ли робот лжать.
            used_names: Набор уже использованных нормализованных названий.

        Returns:
            RobotAnswer или None, если ответов нет вообще.
        """
        required_letter = required_letter.lower()

        if should_lie:
            # Пытаемся вруть
            fake_answer = self._choose_fake(required_letter, used_names)
            if fake_answer:
                return fake_answer

            # Если фейк не найден — fallback на честный
            real_answer = self._choose_real(required_letter, used_names)
            return real_answer

        else:
            # Честный ответ
            real_answer = self._choose_real(required_letter, used_names)
            return real_answer

    def _choose_real(
        self,
        letter: str,
        used_names: set[str],
    ) -> 'RobotAnswer | None':
        """Выбирает честный (реальный) город.

        Args:
            letter: Буква для фильтрации.
            used_names: Использованные названия.

        Returns:
            RobotAnswer или None.
        """
        candidates = self.database.get_real_cities_by_letter(letter, used_names)

        if not candidates:
            # Служебная замена: любой доступный реальный город
            all_cities = self.database.get_all_unused_real_cities(used_names)
            if all_cities:
                norm_name = self.rng.choice(all_cities)
                return RobotAnswer(
                    display_name=self.database.get_display_name(norm_name),
                    normalized_name=norm_name,
                    is_fake=False,
                )
            return None

        norm_name = self.rng.choice(candidates)
        return RobotAnswer(
            display_name=self.database.get_display_name(norm_name),
            normalized_name=norm_name,
            is_fake=False,
        )

    def _choose_fake(
        self,
        letter: str,
        used_names: set[str],
    ) -> 'RobotAnswer | None':
        """Выбирает фейковый город.

        Args:
            letter: Буква для фильтрации.
            used_names: Использованные названия.

        Returns:
            RobotAnswer или None, если фейков нет.
        """
        candidates = self.database.get_fake_cities_by_letter(letter, used_names)

        if candidates:
            norm_name = self.rng.choice(candidates)
            return RobotAnswer(
                display_name=self.database.get_display_name(norm_name),
                normalized_name=norm_name,
                is_fake=True,
            )

        # Генерируем фейк
        generated = self._generate_fake_city(letter, used_names)
        if generated:
            return generated

        return None

    def _generate_fake_city(
        self,
        letter: str,
        used_names: set[str],
    ) -> 'RobotAnswer | None':
        """Генерирует фейковый город на заданную букву.

        Args:
            letter: Буква начала названия.
            used_names: Использованные названия.

        Returns:
            RobotAnswer или None.
        """
        letter = letter.lower()
        russian_letters = 'абвгдежзиклмнопрстуфхцчшщъыьэюя'

        if letter not in russian_letters:
            # Fallback если буква не русская
            letter = 'а'

        max_attempts = 200
        for _ in range(max_attempts):
            length = self.rng.randint(5, 10)
            parts = []
            parts.append(letter)

            while len(''.join(parts)) < length:
                parts.append(self.rng.choice(self._SYLLABLES))

            city = ''.join(parts)

            # Очистим от лишних символов
            city = re.sub(r'[^а-яё]', '', city.lower())
            if len(city) < 4:
                continue

            normalized = city.replace('ё', 'е')

            # Проверка что не реальный город
            if self.database.is_real_city(normalized):
                continue

            # Проверка что не использован
            if normalized in used_names:
                continue

            # Проверка что не совпадает с готовыми фейками
            if self.database.is_fake_city(normalized):
                continue

            return RobotAnswer(
                display_name=normalized.capitalize(),
                normalized_name=normalized,
                is_fake=True,
            )

        # Fallback если генерация не удалась
        counter = self.rng.randint(100, 999)
        fallback = f"{letter}инск{counter}"
        fallback_norm = fallback.replace('ё', 'е')

        return RobotAnswer(
            display_name=fallback_norm.capitalize(),
            normalized_name=fallback_norm,
            is_fake=True,
        )
