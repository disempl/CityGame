"""Логика робота.

Robot выбирает честные и фейковые ответы, генерирует фейковые
города и не повторяет использованные названия.
"""

import random
import re
from dataclasses import dataclass

from .city_utils import get_first_letter, get_next_letter
from .database import CityDatabase


# Максимум попыток подобрать уникальный fallback-фейк (баг F-14)
FALLBACK_MAX_ATTEMPTS = 100


@dataclass
class RobotAnswer:
    """Ответ робота."""
    display_name: str
    normalized_name: str
    is_fake: bool
    resolved: bool = False


class Robot:
    """ИИ-противник в игре «Города против робота»."""

    # Слоги и окончания для генерации фейковых городов.
    # Слоги чистые и без дублей (баг F-14).
    _SYLLABLES = [
        "ба", "бо", "бу", "бы",
        "ва", "во", "ву", "вы",
        "га", "го", "гу", "гы",
        "да", "до", "ду", "ды",
        "жа", "жо", "жу",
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
        "ха", "хо",
        "ца", "цо",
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

        Робот старается не вести игру в тупик для игрока: его ответ
        (реальный или фейковый) должен заканчиваться на букву, где есть
        неиспользованные реальные города (баг A-01, софтлок).

        Args:
            required_letter: Буква, на которую должен начинаться город.
            should_lie: Должен ли робот лжать.
            used_names: Набор уже использованных нормализованных названий.

        Returns:
            RobotAnswer или None, если ответов нет вообще.
        """
        required_letter = required_letter.lower()
        fresh_by_letter = self._fresh_real_by_letter(used_names)

        if should_lie:
            # Пытаемся вруть
            fake_answer = self._choose_fake(
                required_letter, used_names, fresh_by_letter
            )
            if fake_answer:
                return fake_answer

            # Если фейк не найден — fallback на честный
            real_answer = self._choose_real(
                required_letter, used_names, fresh_by_letter
            )
            return real_answer

        else:
            # Честный ответ
            real_answer = self._choose_real(
                required_letter, used_names, fresh_by_letter
            )
            return real_answer

    def _fresh_real_by_letter(
        self,
        used_names: set[str],
    ) -> dict[str, set[str]]:
        """Строит карту: первая буква -> неиспользованные реальные города.

        Args:
            used_names: Набор уже использованных нормализованных названий.

        Returns:
            Словарь: буква -> множество нормализованных названий.
        """
        result: dict[str, set[str]] = {}
        for norm_name in self.database.real_cities:
            if norm_name and norm_name not in used_names:
                result.setdefault(norm_name[0], set()).add(norm_name)
        return result

    def _leads_to_fresh_city(
        self,
        city: str,
        fresh_by_letter: dict[str, set[str]],
    ) -> bool:
        """Проверяет, остаётся ли игроку ход после города.

        Город, последняя буква которого не имеет неиспользованных
        реальных городов, ведёт к софтлоку (баг A-01). Отдельный случай:
        город начинается и заканчивается на одну букву и является
        единственным кандидатом на неё — после ответа робота он уходит
        в used_names и буква мёртвая.

        Args:
            city: Нормализованное название города.
            fresh_by_letter: Карта из _fresh_real_by_letter.

        Returns:
            True если после этого города игрок сможет сходить.
        """
        next_letter = get_next_letter(city)
        if not next_letter:
            return False
        fresh = fresh_by_letter.get(next_letter)
        if not fresh:
            return False
        first_letter = get_first_letter(city)
        if first_letter == next_letter and len(fresh) == 1 and city in fresh:
            return False
        return True

    def _choose_real(
        self,
        letter: str,
        used_names: set[str],
        fresh_by_letter: dict[str, set[str]] | None = None,
    ) -> 'RobotAnswer | None':
        """Выбирает честный (реальный) город.

        Предпочитает города, последняя буква которых оставляет игроку
        ход (баг A-01). Если безопасных нет — выбирает среди всех.

        Args:
            letter: Буква для фильтрации.
            used_names: Использованные названия.
            fresh_by_letter: Предвычисленная карта неиспользованных
                реальных городов по буквам.

        Returns:
            RobotAnswer или None.
        """
        if fresh_by_letter is None:
            fresh_by_letter = self._fresh_real_by_letter(used_names)

        candidates = self.database.get_real_cities_by_letter(letter, used_names)

        if not candidates:
            # Служебная замена: любой доступный реальный город
            all_cities = self.database.get_all_unused_real_cities(used_names)
            if all_cities:
                safe = [
                    city for city in all_cities
                    if self._leads_to_fresh_city(city, fresh_by_letter)
                ]
                pool = safe if safe else all_cities
                norm_name = self.rng.choice(pool)
                return RobotAnswer(
                    display_name=self.database.get_display_name(norm_name),
                    normalized_name=norm_name,
                    is_fake=False,
                )
            return None

        safe = [
            city for city in candidates
            if self._leads_to_fresh_city(city, fresh_by_letter)
        ]
        pool = safe if safe else candidates
        norm_name = self.rng.choice(pool)
        return RobotAnswer(
            display_name=self.database.get_display_name(norm_name),
            normalized_name=norm_name,
            is_fake=False,
        )

    def _choose_fake(
        self,
        letter: str,
        used_names: set[str],
        fresh_by_letter: dict[str, set[str]] | None = None,
    ) -> 'RobotAnswer | None':
        """Выбирает фейковый город.

        Предпочитает фейки, последняя буква которых оставляет игроку
        ход (баг A-01): сначала безопасные готовые фейки, затем
        безопасный сгенерированный, и лишь в самом конце —
        безопасный не гарантирован (крайний случай исчерпанного архива).

        Args:
            letter: Буква для фильтрации.
            used_names: Использованные названия.
            fresh_by_letter: Предвычисленная карта неиспользованных
                реальных городов по буквам.

        Returns:
            RobotAnswer или None, если фейков нет.
        """
        if fresh_by_letter is None:
            fresh_by_letter = self._fresh_real_by_letter(used_names)

        candidates = self.database.get_fake_cities_by_letter(letter, used_names)

        if candidates:
            safe = [
                city for city in candidates
                if self._leads_to_fresh_city(city, fresh_by_letter)
            ]
            if safe:
                norm_name = self.rng.choice(safe)
                return RobotAnswer(
                    display_name=self.database.get_display_name(norm_name),
                    normalized_name=norm_name,
                    is_fake=True,
                )
            # Безопасных готовых фейков нет — пробуем сгенерировать
            generated = self._generate_fake_city(
                letter, used_names, fresh_by_letter
            )
            if generated:
                return generated
            # Крайний случай: готовый фейк, ведущий к тупику
            norm_name = self.rng.choice(candidates)
            return RobotAnswer(
                display_name=self.database.get_display_name(norm_name),
                normalized_name=norm_name,
                is_fake=True,
            )

        # Генерируем фейк
        generated = self._generate_fake_city(letter, used_names, fresh_by_letter)
        if generated:
            return generated

        return None

    def _generate_fake_city(
        self,
        letter: str,
        used_names: set[str],
        fresh_by_letter: dict[str, set[str]] | None = None,
    ) -> 'RobotAnswer | None':
        """Генерирует фейковый город на заданную букву.

        Args:
            letter: Буква начала названия.
            used_names: Использованные названия.
            fresh_by_letter: Карта неиспользованных реальных городов
                по буквам (для проверки «последняя буква не в тупике»,
                баг A-01).

        Returns:
            RobotAnswer или None.
        """
        letter = letter.lower()
        russian_letters = 'абвгдежзиклмнопрстуфхцчшщъыьэюя'

        if letter not in russian_letters:
            # Fallback если буква не русская
            letter = 'а'

        if fresh_by_letter is None:
            fresh_by_letter = self._fresh_real_by_letter(used_names)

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

            # Последняя буква должна оставлять игроку ход (баг A-01)
            if not self._leads_to_fresh_city(normalized, fresh_by_letter):
                continue

            return RobotAnswer(
                display_name=normalized.capitalize(),
                normalized_name=normalized,
                is_fake=True,
            )

        # Fallback если генерация не удалась. Проверяем уникальность
        # по used_names (баг F-14): раньше fallback мог повторить
        # уже-used название или выдать дубликат.
        # review-0002 finding 6: финальный кандидат тоже проверяется —
        # если все попытки collиднут, детерминированный перебор
        # счётчика до свободного имени.
        fallback_norm = f"{letter}инск999"
        chosen = None
        for _ in range(FALLBACK_MAX_ATTEMPTS):
            counter = self.rng.randint(100, 999)
            candidate = f"{letter}инск{counter}"
            candidate = candidate.replace('ё', 'е')
            if candidate not in used_names:
                chosen = candidate
                break
        if chosen is None:
            # Все FALLBACK_MAX_ATTEMPTS попыток collиднуты: перебираем
            # диапазон детерминированно (900 вариантов; used_names
            # конечен — гарантированный терминал)
            for counter in range(100, 1000):
                candidate = f"{letter}инск{counter}".replace('ё', 'е')
                if candidate not in used_names:
                    chosen = candidate
                    break
        if chosen is not None:
            fallback_norm = chosen

        return RobotAnswer(
            display_name=fallback_norm.capitalize(),
            normalized_name=fallback_norm,
            is_fake=True,
        )
