"""Конфигурация уровней игры.

Параметры уровня, расчёт вероятности лжи и решение
о том, должен ли робот лжать в текущем ходу.
"""

import random


class LevelConfig:
    """Конфигурация одного уровня игры."""

    def __init__(self, level_number: int):
        """Инициализация конфигурации уровня.

        Args:
            level_number: Номер уровня (1-10).
        """
        if level_number < 1 or level_number > 10:
            raise ValueError(f"Номер уровня должен быть от 1 до 10, получено: {level_number}")

        self.level_number: int = level_number
        self.target_moves: int = 10 + (level_number - 1) * 5
        self.player_lives: int = 3
        self.robot_lives: int = 1 if level_number == 1 else 3
        self.lie_start: int = 1
        self.hints_per_level: int = level_number

    def calculate_lie_chance(
        self,
        response_number: int,
        robot_lives_remaining: int,
    ) -> float:
        """Рассчитывает вероятность лжи для данного хода.

        Args:
            response_number: Номер ответа робота (начиная с 1).
            robot_lives_remaining: Оставшиеся жизни робота.

        Returns:
            Вероятность лжи от 0.0 до 1.0.
        """
        if robot_lives_remaining <= 0:
            return 0.0

        if response_number < self.lie_start:
            return 0.0

        if response_number > self.target_moves:
            return 1.0

        remaining_slots = max(1, self.target_moves - response_number + 1)
        chance = robot_lives_remaining / remaining_slots
        return min(1.0, chance)

    def should_lie(
        self,
        response_number: int,
        robot_lives_remaining: int,
        rng: random.Random,
    ) -> bool:
        """Определяет, должен ли робот лжать в текущем ходу.

        Args:
            response_number: Номер ответа робота (начиная с 1).
            robot_lives_remaining: Оставшиеся жизни робота.
            rng: Генератор случайных чисел.

        Returns:
            True, если робот должен лжать.
        """
        chance = self.calculate_lie_chance(response_number, robot_lives_remaining)
        return rng.random() < chance
