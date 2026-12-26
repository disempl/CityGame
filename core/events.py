"""События игрового ядра.

Все события не зависят от pygame и предназначены для
передачи информации UI о происходящих изменениях состояния.
"""

from dataclasses import dataclass, field
from typing import Optional


class GameEvent:
    """Базовый класс всех событий игры."""


@dataclass
class LevelStarted(GameEvent):
    """Новый уровень начался."""
    level_number: int
    target_moves: int
    player_lives: int
    robot_lives: int
    hints_remaining: int
    message: str


@dataclass
class CityAccepted(GameEvent):
    """Город принят (ход совершён)."""
    city_display: str
    normalized_name: str
    moves_used: int
    required_letter: str | None


@dataclass
class CityRejected(GameEvent):
    """Город отклонён из-за ошибки."""
    reason: str
    message: str


@dataclass
class RobotAnswered(GameEvent):
    """Робот ответил на ход игрока."""
    display_name: str
    normalized_name: str
    is_fake: bool
    required_letter: str | None


@dataclass
class ChoiceRequired(GameEvent):
    """Требуется выбор: принять ответ или обвинить робота."""
    robot_display_name: str
    robot_is_fake: bool


@dataclass
class ChoiceResolved(GameEvent):
    """Выбор сделан (принят ответ без последствий)."""
    message: str


@dataclass
class HintUsed(GameEvent):
    """Подсказка использована."""
    city_display: str
    hints_remaining: int
    message: str


@dataclass
class HintUnavailable(GameEvent):
    """Подсказка недоступна."""
    message: str


@dataclass
class PlayerLostLife(GameEvent):
    """Игрок потерял жизнь."""
    lives_remaining: int
    message: str


@dataclass
class RobotLostLife(GameEvent):
    """Робот потерял жизнь."""
    lives_remaining: int
    message: str


@dataclass
class LieExposed(GameEvent):
    """Ложь робота раскрыта."""
    lie_display_name: str
    message: str


@dataclass
class LieMissed(GameEvent):
    """Ложь робота пропущена.

    LEGACY (ADR-0001): генерируется только accept_robot_answer,
    который из UI недостижим. Оставлен для тестов ядра.
    """
    lie_display_name: str
    message: str


@dataclass
class WrongAccusation(GameEvent):
    """Обвинение не подтвердилось."""
    message: str


@dataclass
class LevelWon(GameEvent):
    """Уровень побеждён."""
    level_number: int
    message: str


@dataclass
class LevelLost(GameEvent):
    """Уровень проигран."""
    level_number: int
    message: str


@dataclass
class GameFinished(GameEvent):
    """Игра завершена."""
    message: str


@dataclass
class ArchiveExhausted(GameEvent):
    """Архив городов исчерпан (техническое завершение уровня)."""
    level_number: int
    message: str
