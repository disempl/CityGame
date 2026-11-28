"""Система подсказок.

choose_hint_city выбирает случайный реальный город
из доступных и возвращает его игроку как подсказку.
"""

import random
from dataclasses import dataclass

from .city_utils import get_next_letter
from .database import CityDatabase


@dataclass
class HintResult:
    """Результат выбора подсказки."""
    ok: bool
    city_display: str | None
    normalized_name: str | None
    message: str


def choose_hint_city(
    database: CityDatabase,
    required_letter: str | None,
    used_names: set[str],
    rng: random.Random,
) -> HintResult:
    """Выбирает подсказку — случайный реальный город.

    Правила:
    - Если required_letter есть, ищет города на эту букву.
    - Если required_letter нет, ищет все доступные города.
    - Возвращает только реальные города.
    - Не добавляет город в used_names.
    - Не меняет required_letter.
    - Не тратит ход.

    Args:
        database: База данных городов.
        required_letter: Буква для фильтрации или None.
        used_names: Уже использованные нормализованные названия.
        rng: Генератор случайных чисел.

    Returns:
        HintResult с ok=True и городом, или ok=False с сообщением.
    """
    if required_letter:
        candidates = database.get_real_cities_by_letter(required_letter, used_names)
    else:
        candidates = database.get_all_unused_real_cities(used_names)

    if not candidates:
        return HintResult(
            ok=False,
            city_display=None,
            normalized_name=None,
            message="СВОБОДНЫХ ГОРОДОВ НЕТ",
        )

    chosen = rng.choice(candidates)
    display = database.get_display_name(chosen)

    return HintResult(
        ok=True,
        city_display=display,
        normalized_name=chosen,
        message=f"ПОДСКАЗКА: {display}",
    )
