"""Конфигурация игры «Города против робота».

Все параметры уровня и игры собраны здесь, чтобы их было удобно менять.
"""

from dataclasses import dataclass


# ==================== Глобальные параметры (согласно ТЗ) ====================

TOTAL_LEVELS = 10          # всего уровней в игре

PLAYER_LIVES = 3           # жизни игрока на каждом уровне

LEVEL_1_ROBOT_LIVES = 1    # жизни робота на обучающем первом уровне
LEVEL_1_LIE_START = 4      # на уровне 1 робот может начать врать с 4-го ответа
LEVEL_1_TARGET_MOVES = 10  # целевое число вводов на уровне 1

DEFAULT_ROBOT_LIVES = 3    # жизни робота на уровнях 2-10
DEFAULT_LIE_START = 2      # на уровнях 2-10 робот начинает врать со 2-го ответа

BASE_TARGET_MOVES = 10     # базовое целевое число вводов
TARGET_MOVES_INCREMENT = 5 # прибавка к целевому числу вводов за каждый уровень

RANDOM_SEED = None         # seed для random; задайте число для повторяемости тестов


# ==================== Pygame настройки ====================

PYGAME_WINDOW_WIDTH = 900
PYGAME_WINDOW_HEIGHT = 600
PYGAME_FONT_SIZE = 20


@dataclass(frozen=True)
class LevelConfig:
    """Набор параметров одного уровня."""

    number: int               # номер уровня (1..TOTAL_LEVELS)
    target_moves: int         # целевое число вводов (не жёсткий лимит!)
    robot_lives: int          # жизни робота на старте уровня
    player_lives: int         # жизни игрока на старте уровня
    lie_start: int            # номер ответа робота, начиная с которого возможна ложь


def get_level_config(level_number: int) -> LevelConfig:
    """Вернуть конфигурацию для указанного уровня.

    Уровень 1 — обучающий, у него особые параметры.
    Для уровней 2-10:
      target_moves = 10 + (номер - 1) * 5
      robot_lives = 3, lie_start = 2.
    """
    if level_number == 1:
        return LevelConfig(
            number=1,
            target_moves=LEVEL_1_TARGET_MOVES,
            robot_lives=LEVEL_1_ROBOT_LIVES,
            player_lives=PLAYER_LIVES,
            lie_start=LEVEL_1_LIE_START,
        )
    target_moves = BASE_TARGET_MOVES + (level_number - 1) * TARGET_MOVES_INCREMENT
    return LevelConfig(
        number=level_number,
        target_moves=target_moves,
        robot_lives=DEFAULT_ROBOT_LIVES,
        player_lives=PLAYER_LIVES,
        lie_start=DEFAULT_LIE_START,
    )
