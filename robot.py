"""Логика робота: выбор ответа, генератор фейков, вероятность лжи."""

import logging
import random
import string
from dataclasses import dataclass, field
from typing import Dict, Optional, Set

logger = logging.getLogger(__name__)

# Гласные и согласные для генератора правдоподобных названий
VOWELS = "аеиоуыэюя"
CONSONANTS = "бвгджзйклмнпрстфхцчшщ"

# Типичные городские окончания
CITY_SUFFIXES = (
    "ск", "град", "поль", "ово", "ево", "ино", "ыно",
    "овск", "евск", "инск", "ывск", "омск", "емск",
    "городок", "реченск", "горск", "каменск", "озёрск",
)

# Основа для гарантированно уникального фейка после 100 неудачных попыток
FALLBACK_SUFFIX = "инск"


@dataclass
class RobotAnswer:
    """Ответ робота: отображаемое имя, нормализованное имя и признак фейка."""

    display: str
    normalized: str
    is_fake: bool
    # Был ли ответ получен служебной заменой буквы (это не ложь)
    letter_replaced: bool = False
    # Флаг "уже разрешён" (обвинён или пропущен) — ставить обвинение повторно нельзя
    resolved: bool = False


@dataclass
class Robot:
    """Робот-соперник. Хранит базы городов/фейков и использованные имена."""

    real_cities: Dict[str, str]          # нормализованное -> отображаемое
    fake_cities: Dict[str, str]          # нормализованное -> отображаемое
    used_names: Set[str] = field(default_factory=set)  # уже использованные (реальные и фейки)
    rng: random.Random = field(default_factory=random.Random)

    # ---------- Вспомогательные методы ----------

    def available_real(self, letter: str) -> list[str]:
        """Список ключей неиспользованных реальных городов на заданную букву."""
        return [
            key for key in self.real_cities
            if key not in self.used_names and key.startswith(letter)
        ]

    def any_available_real(self) -> list[str]:
        """Ключи всех неиспользованных реальных городов (для служебной замены)."""
        return [key for key in self.real_cities if key not in self.used_names]

    def available_fakes(self, letter: str) -> list[str]:
        """Список ключей неиспользованных фейков из файла на заданную букву."""
        return [
            key for key in self.fake_cities
            if key not in self.used_names and key.startswith(letter)
        ]

    def mark_used(self, normalized: str) -> None:
        """Отметить название как использованное."""
        self.used_names.add(normalized)

    def unuse(self, normalized: str) -> None:
        """Аннулировать использование названия (например, при снятии фейка)."""
        self.used_names.discard(normalized)

    def available_letters(self) -> Dict[str, int]:
        """Подсчитать количество доступных городов на каждую букву."""
        from city_utils import count_cities_by_letter
        return count_cities_by_letter(self.real_cities, self.used_names)

    def get_available_letter(self, required_letter: str) -> str:
        """Вернуть доступную букву для хода.

        Если на требуемую букву есть города — возвращает её.
        Если на требуемую букву городов нет — возвращает любую букву,
        на которую ещё есть доступные города. Если таких букв нет —
        возвращает пустую строку.
        """
        from city_utils import get_available_letter
        return get_available_letter(self.real_cities, self.used_names, required_letter)

    # ---------- Выбор честного ответа ----------

    def choose_honest(self, letter: str) -> Optional[RobotAnswer]:
        """Выбрать реальный город на нужную букву.

        Если города нет — служебная замена буквы: любой неиспользованный
        реальный город (это НЕ ложь). Если и таких нет — возвращаем None
        (игра корректно завершит уровень техническим сообщением).
        """
        candidates = self.available_real(letter) if letter else []
        replaced = False
        if candidates:
            key = self.rng.choice(candidates)
        else:
            any_candidates = self.any_available_real()
            if not any_candidates:
                return None
            key = self.rng.choice(any_candidates)
            replaced = True
        self.mark_used(key)
        return RobotAnswer(
            display=self.real_cities[key],
            normalized=key,
            is_fake=False,
            letter_replaced=replaced,
        )

    # ---------- Генерация фейков ----------

    def _generate_candidate(self, letter: str) -> str:
        """Сгенерировать одно случайное название, начинающееся с буквы `letter`."""
        style = self.rng.randint(0, 3)
        if style == 0:
            # префикс + корень + суффикс: "Верхнеозёрск"
            prefixes = ["Верхне", "Нижне", "Старо", "Ново", "Южно", "Северо", "Красно", "Бело", "Черно"]
            roots = ["озер", "речн", "гор", "камен", "лесн", "полен", "дубр", "заре", "примор"]
            name = self.rng.choice(prefixes) + self.rng.choice(roots) + self.rng.choice(CITY_SUFFIXES)
        elif style == 1:
            # корень + суффикс: "Анапск"
            root_len = self.rng.randint(2, 5)
            root = letter + "".join(
                self.rng.choice(CONSONANTS + VOWELS) for _ in range(root_len - 1)
            )
            name = root + self.rng.choice(CITY_SUFFIXES)
        elif style == 2:
            # чередование согласных и гласных, чтобы читалось по-русски
            syllables = self.rng.randint(2, 4)
            parts = [letter]
            for _ in range(syllables):
                parts.append(self.rng.choice(VOWELS))
                parts.append(self.rng.choice(CONSONANTS))
            name = "".join(parts) + self.rng.choice(CITY_SUFFIXES)
        else:
            # простой вариант: буква + гласная + согласный + суффикс
            name = letter + self.rng.choice(VOWELS) + self.rng.choice(CONSONANTS) + self.rng.choice(CITY_SUFFIXES)
        # Первая буква заглавная, остальное — строчное; ё приводим к е для единообразия ключа
        name = name.replace("Ё", "Е").replace("ё", "е")
        return name.capitalize() if name else name

    def generate_fake(self, letter: str) -> RobotAnswer:
        """Сгенерировать уникальный фейк на требуемую букву.

        Требования:
        - начинается с `letter`;
        - не совпадает с реальным городом;
        - не совпадает с уже использованными названиями;
        - желательно не заканчивается на "ь", "ъ", "ы", "й".
        После 200 неудачных попыток создаётся гарантированно уникальный вариант:
        буква + "инск" + номер попытки.
        """
        if not letter:
            letter = self.rng.choice(string.ascii_lowercase)
        max_attempts = 200
        for attempt in range(1, max_attempts + 1):
            name = self._generate_candidate(letter)
            key = name.lower().replace("ё", "е")
            if not key.startswith(letter):
                continue
            # Нежелательные окончания пропускаем (пункт 5 требований)
            if key[-1] in ("ь", "ъ", "ы", "й"):
                continue
            if key in self.real_cities or key in self.used_names:
                continue
            self.mark_used(key)
            return RobotAnswer(display=name, normalized=key, is_fake=True)
        # Гарантированно уникальный запасной вариант с уникальным номером
        counter = 1
        while True:
            name = f"{letter}{FALLBACK_SUFFIX}{counter}"
            key = name.lower()
            if key not in self.real_cities and key not in self.used_names:
                self.mark_used(key)
                return RobotAnswer(display=name.capitalize(), normalized=key, is_fake=True)
            counter += 1

    # ---------- Выбор ответа ----------

    def choose_answer(self, letter: str, should_lie: bool) -> RobotAnswer | None:
        """Выбрать ответ робота для данной буквы.

        Возвращает None, если даже служебная замена невозможна
        (реальные города закончились) — игра обработает это отдельно.
        При лжи сначала пробуем готовый фейк из файла, затем генерируем.
        Если городов на нужную букву нет — автоматически используем
        любую доступную букву.
        """
        if should_lie:
            fakes = self.available_fakes(letter) if letter else []
            if fakes:
                key = self.rng.choice(fakes)
                self.mark_used(key)
                return RobotAnswer(
                    display=self.fake_cities[key], normalized=key, is_fake=True
                )
            return self.generate_fake(letter)

        # Для честного ответа используем систему отслеживания букв
        from city_utils import get_available_letter

        actual_letter = get_available_letter(
            self.real_cities, self.used_names, letter
        )
        if not actual_letter:
            return None
        answer = self.choose_honest(actual_letter)
        if answer is not None and actual_letter != letter:
            answer.letter_replaced = True
        return answer


def calculate_should_lie(
    response_number: int,
    lie_start: int,
    target_moves: int,
    robot_lives_remaining: int,
    rng: Optional[random.Random] = None,
) -> bool:
    """Определить, должен ли робот солгать в этом ответе.

    Правила из ТЗ:
    1. robot_lives_remaining <= 0 -> False.
    2. response_number < lie_start -> False.
    3. response_number > target_moves -> True (ложь обязательна).
    4. Иначе вероятность lie_chance = lives / remaining_slots,
       где remaining_slots = max(1, target - number + 1), но не больше 1.0.
    """
    if robot_lives_remaining <= 0:
        return False
    if response_number < lie_start:
        return False
    if response_number > target_moves:
        return True
    remaining_slots = max(1, target_moves - response_number + 1)
    lie_chance = min(1.0, robot_lives_remaining / remaining_slots)
    generator = rng if rng is not None else random
    return generator.random() < lie_chance
