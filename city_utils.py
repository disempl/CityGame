"""Утилиты для работы с названиями городов и загрузки данных.

Нормализация, правила последней/первой буквы, загрузка файлов данных.
Модуль не имеет зависимостей кроме стандартной библиотеки.
"""

import re
from pathlib import Path
from typing import Dict, Tuple

# Символы, которые пропускаем в конце последнего слова при расчёте буквы-правила
PROBLEM_ENDINGS = ("ь", "ъ", "ы", "й")

# Префиксы, которые убираются при нормализации ("город Москва", "г. Москва")
_PREFIX_PATTERN = re.compile(r"^(город|г)\.?\s+", re.IGNORECASE)

# Путь к каталогу с данными относительно этого файла
DATA_DIR = Path(__file__).resolve().parent / "data"
CITIES_FILE = DATA_DIR / "cities_ru.txt"
FAKES_FILE = DATA_DIR / "fakes_ru.txt"


def normalize_city_name(name: str) -> str:
    """Нормализовать название города.

    Правила:
    1. Убрать пробелы по краям.
    2. Перевести в нижний регистр.
    3. Заменить "ё" на "е".
    4. Схлопнуть повторяющиеся пробелы между словами.
    5. Убрать префикс "город " или "г. ".
    6. Дефисы внутри названия сохраняются.
    """
    result = name.strip().lower()
    result = result.replace("ё", "е")
    # Схлопываем повторяющиеся пробелы (табы тоже приводим к пробелу)
    result = re.sub(r"\s+", " ", result)
    # Убираем префикс "город ..." / "г. ..." (только один раз)
    result = _PREFIX_PATTERN.sub("", result, count=1)
    return result.strip()


def _last_word(city_name: str) -> str:
    """Вернуть последнее слово нормализованного названия (по пробелам и дефисам)."""
    normalized = normalize_city_name(city_name)
    # Разбиваем и по пробелам, и по дефисам
    parts = re.split(r"[\s-]+", normalized)
    parts = [p for p in parts if p]
    if not parts:
        return ""
    return parts[-1]


def get_next_letter(city_name: str) -> str:
    """Вернуть букву, на которую должен начинаться следующий город.

    Правила:
    1. Работаем с нормализованным названием, берём последнее слово.
    2. Если слово заканчивается на "ь", "ъ", "ы" или "й" — пропускаем эти символы.
    3. Возвращаем последнюю оставшуюся букву в нижнем регистре.
    4. Если после пропуска окончаний букв не осталось — берём последнюю букву
       исходного последнего слова.
    5. Если и это невозможно — возвращаем пустую строку
       (игра обработает это как служебную замену буквы).
    """
    word = _last_word(city_name)
    if not word:
        return ""
    trimmed = word
    # Пропускаем все проблемные окончания подряд (например "Керчь" -> "Кер")
    while trimmed and trimmed[-1] in PROBLEM_ENDINGS:
        trimmed = trimmed[:-1]
    if trimmed:
        candidate = trimmed[-1]
        if candidate.isalpha():
            return candidate.lower()
    # Фallback: последняя буква исходного слова
    if word and word[-1].isalpha():
        return word[-1].lower()
    return ""


def get_first_letter(city_name: str) -> str:
    """Вернуть первую букву нормализованного названия в нижнем регистре.

    "ё" считается за "е". Если название пустое — возвращаем пустую строку.
    """
    normalized = normalize_city_name(city_name)
    if not normalized:
        return ""
    first = normalized[0]
    if first == "ё":
        return "е"
    return first.lower()


def _read_lines(path: Path) -> list[str]:
    """Прочитать файл построчно. Пустые строки и строки-комментарии отбрасываются."""
    lines: list[str] = []
    text = path.read_text(encoding="utf-8")
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lines.append(stripped)
    return lines


def _build_mapping(display_names: list[str]) -> Dict[str, str]:
    """Построить словарь {нормализованное имя: отображаемое имя}.

    При дубликатах после нормализации сохраняется первый вариант.
    """
    mapping: Dict[str, str] = {}
    for display in display_names:
        key = normalize_city_name(display)
        if key and key not in mapping:
            mapping[key] = display
    return mapping


def load_cities(cities_path: Path = CITIES_FILE) -> Dict[str, str]:
    """Загрузить реальные города.

    Если файл отсутствует или пуст — поднимаем SystemExit с понятной ошибкой.
    """
    if not cities_path.exists():
        raise SystemExit(
            f"Ошибка: файл с городами не найден: {cities_path}. "
            "Проверьте наличие файла data/cities_ru.txt."
        )
    try:
        names = _read_lines(cities_path)
    except UnicodeDecodeError:
        raise SystemExit(
            f"Ошибка: файл {cities_path} не является текстовым файлом в кодировке UTF-8."
        )
    if not names:
        raise SystemExit(
            f"Ошибка: файл {cities_path} не содержит ни одного города. "
            "Добавьте города в формате: один город на строку."
        )
    return _build_mapping(names)


def load_fakes(
    fakes_path: Path = FAKES_FILE,
    real_cities: Dict[str, str] | None = None,
) -> Dict[str, str]:
    """Загрузить выдуманные города.

    Отсутствие или пустота файла — НЕ ошибка: вернётся пустой словарь,
    и игра будет использовать встроенный генератор фейков.
    Фейки, совпадающие с реальными городами, отбрасываются.
    """
    if not fakes_path.exists():
        return {}
    try:
        names = _read_lines(fakes_path)
    except UnicodeDecodeError:
        return {}
    mapping = _build_mapping(names)
    if real_cities is not None:
        # Фейки не должны пересекаться с реальными городами
        mapping = {k: v for k, v in mapping.items() if k not in real_cities}
    return mapping


def load_game_data(
    cities_path: Path = CITIES_FILE,
    fakes_path: Path = FAKES_FILE,
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Загрузить сразу реальные города и фейки. Возвращает (real, fake)."""
    real = load_cities(cities_path)
    fake = load_fakes(fakes_path, real)
    return real, fake
