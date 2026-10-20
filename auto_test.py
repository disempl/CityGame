"""Автотестирование игры «Города против робота».

Роль игрока выполняет скрипт, который автоматически:
- Выбирает города на нужную букву из базы реальных городов
- С шансом 33% обвиняет робота во лжи, в остальное время принимает ответ

Запуск: run_auto_test(real_cities, fake_cities)
"""

import random
import time
from typing import Dict

from game import Game, LevelResult
from city_utils import get_next_letter, normalize_city_name, count_cities_by_letter


# Шанс обвинения во лжи (33%)
ACCUSE_CHANCE = 0.33


class AutoPlayerInput:
    """Авто-игрок: подмена input_fn для автоматической игры."""

    def __init__(
        self,
        real_cities: Dict[str, str],
        fake_cities: Dict[str, str],
        rng: random.Random,
    ) -> None:
        self.real_cities = real_cities
        self.fake_cities = fake_cities
        self.rng = rng
        self.used_cities: set[str] = set()
        self.current_robot_answer: str = ""
        self.current_robot_is_fake: bool = False
        self.mode: str = "input"  # "input" | "menu" | "pause"

    def set_robot_answer(self, display: str, is_fake: bool) -> None:
        """Сообщить авто-игроку об ответе робота (для фазы меню)."""
        self.current_robot_answer = display
        self.current_robot_is_fake = is_fake

    def __call__(self, prompt: str) -> str:
        """Обработать запрос ввода от игрового ядра."""
        low = prompt.lower()

        # Фаза меню: принять (1) или обвинить (2)
        if "действие" in low or "перезапустить" in low:
            choice = self.rng.random() < ACCUSE_CHANCE
            return "2" if choice else "1"

        # Фаза паузы: Enter для перехода к следующему уровню
        if "enter" in low:
            return ""

        # Фаза ввода: выбрать город
        return self._choose_city(prompt)

    def _choose_city(self, prompt: str) -> str:
        """Выбрать город на нужную букву."""
        # Извлекаем требуемую букву из подсказки
        required_letter = ""
        if 'букву "' in prompt:
            start = prompt.index('букву "') + len('букву "')
            end = prompt.index('"', start)
            required_letter = prompt[start:end]

        # Используем систему отслеживания доступных букв
        actual_letter = get_available_letter(
            self.real_cities, self.used_cities, required_letter
        )

        # Ищем доступные города на фактическую букву
        candidates = [
            key
            for key, display in self.real_cities.items()
            if key.startswith(actual_letter)
            and key not in self.used_cities
        ]

        if not candidates:
            # Больше городов нет — выходим
            return "выход"

        key = self.rng.choice(candidates)
        self.used_cities.add(key)
        # Пауза между ходами
        time.sleep(1)
        display = self.real_cities.get(key, key)
        return display


def run_auto_test(
    real_cities: Dict[str, str],
    fake_cities: Dict[str, str],
    rng: random.Random | None = None,
) -> None:
    """Запустить автоматическое тестирование игры.

    Робот играет сам за обе стороны: выбирает города и случайно обвиняет
    робота во лжи с заданным шансом (ACCUSE_CHANCE).

    Аргументы:
        real_cities: словарь реальных городов {нормализованное: отображаемое}
        fake_cities: словарь фейковых городов {нормализованное: отображаемое}
        rng: опциональный генератор случайности (по умолчанию создаётся новый)
    """
    auto_rng = rng if rng is not None else random.Random()
    auto_player = AutoPlayerInput(real_cities, fake_cities, auto_rng)

    game = Game(
        real_cities=real_cities,
        fake_cities=fake_cities,
        input_fn=auto_player,
        print_fn=print,
    )

    # Отключаем экранное состояние — выводим всё в поток
    game.ui.mode = "input"

    total_levels = 0
    total_won = 0
    total_stats_moves = 0
    total_stats_lies = 0
    total_stats_revealed = 0
    total_stats_missed = 0
    total_stats_wrong = 0

    print("=" * 60)
    print("АВТОТЕСТИРОВАНИЕ ИГРЫ")
    print("=" * 60)
    print(f"Шанс обвинения: {ACCUSE_CHANCE:.0%}")
    print(f"Реальных городов: {len(real_cities)}")
    print(f"Фейковых городов: {len(fake_cities)}")
    print("=" * 60)

    level = 1
    while level <= 10:
        try:
            result: LevelResult = game.play_level(level)
        except Exception as e:
            print(f"\nОшибка на уровне {level}: {e}")
            break

        total_levels += 1
        total_stats_moves += result.stats.moves_used
        total_stats_lies += result.stats.robot_lies
        total_stats_revealed += result.stats.lies_revealed
        total_stats_missed += result.stats.lies_missed
        total_stats_wrong += result.stats.wrong_accusations

        status = "пройден" if result.won else "проигран"
        print(f"\n>>> Уровень {level}: {status} (ходов: {result.stats.moves_used})")

        if result.won:
            total_won += 1
            if level == 10:
                print("\n" + "=" * 60)
                print("ПОЗДРАВЛЯЕМ! Все уровни пройдены!")
                print("=" * 60)
                break
            # Автоматический переход к следующему уровню
            level += 1
            continue

        # Поражение — пробуем тот же уровень заново
        print(f">>> Уровень {level} проигран. Перезапуск...")
        # Не увеличиваем level, повторяем текущий

    # Итоговая статистика
    print("\n" + "=" * 60)
    print("ИТОГИ АВТОТЕСТИРОВАНИЯ")
    print("=" * 60)
    print(f"Уровней пройдено: {total_won} из {total_levels}")
    print(f"Общий процент побед: {total_won / max(total_levels, 1):.0%}")
    print(f"Всего ходов: {total_stats_moves}")
    print(f"Робот солгал: {total_stats_lies} раз(а)")
    print(f"Раскрыто лжи: {total_stats_revealed}")
    print(f"Пропущено лжи: {total_stats_missed}")
    print(f"Неверных обвинений: {total_stats_wrong}")
    print("=" * 60)
