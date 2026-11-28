"""Утилиты для работы с названиями городов.

Нормализация, извлечение первой и последней буквы
в соответствии с правилами игры «Города против робота».
"""

import re
from typing import Optional


def normalize_city_name(name: str) -> str:
    """Нормализует название города.

    Правила:
    - strip пробелов;
    - lower регистр;
    - заменить "ё" на "е";
    - схлопнуть повторяющиеся пробелы;
    - удалить префиксы "город ", "г. ", "г ".

    Args:
        name: Исходное название города.

    Returns:
        Нормализованное название.
    """
    result = name.strip().lower()
    result = result.replace("ё", "е")
    result = re.sub(r'\s+', ' ', result)

    # Удалить префиксы
    prefixes = (r'^город\s+', r'^г\.\s+', r'^г\s+')
    for prefix in prefixes:
        result = re.sub(prefix, '', result, flags=re.IGNORECASE)

    return result


def get_first_letter(name: str) -> str:
    """Возвращает первую букву нормализованного названия.

    "ё" считается как "е".

    Args:
        name: Название города.

    Returns:
        Первая буква или пустая строка.
    """
    normalized = normalize_city_name(name)
    if not normalized:
        return ""
    return normalized[0]


def get_next_letter(name: str) -> str:
    """Возвращает букву, на которую должен начинаться следующий город.

    Берётся последнее слово названия. Если оно заканчивается на
    "ь", "ъ", "ы", "й" — эти буквы отбрасываются. Возвращается
    последняя оставшаяся алфавитная буква. Если после отбрасывания
    ничего не осталось — возвращается последняя алфавитная буква
    исходного последнего слова. Если букв нет — пустая строка.

    Слова разделяются пробелом и дефисом.

    Args:
        name: Название города.

    Returns:
        Буква для следующего хода или пустая строка.
    """
    normalized = normalize_city_name(name)
    if not normalized:
        return ""

    # Разделить слова по пробелам и дефисам
    words = re.split(r'[\s\-]+', normalized)
    last_word = words[-1] if words else ""

    if not last_word:
        return ""

    # Буквы для отбрасывания с конца
    discard_chars = {'ь', 'ъ', 'ы', 'й'}

    # Найти все алфавитные буквы в слове
    alpha_letters = [c for c in last_word if c.isalpha()]

    if not alpha_letters:
        return ""

    # Отбросить неалфавитные буквы с конца
    result = list(alpha_letters)
    while result and result[-1] in discard_chars:
        result.pop()

    if result:
        return result[-1]

    # Если всё отбросили — вернуть последнюю алфавитную букву исходного слова
    return alpha_letters[-1]
