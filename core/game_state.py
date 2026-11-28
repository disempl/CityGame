"""Состояние игрового ядра.

GameState хранит текущее состояние игры и предоставляет
вспомогательные методы для управления логом и сообщениями.
"""

import copy
from dataclasses import dataclass, field


# Фазы игры
BOOT = "BOOT"
LEVEL_START = "LEVEL_START"
PLAYER_INPUT = "PLAYER_INPUT"
ROBOT_ANSWERED = "ROBOT_ANSWERED"
CONFIRM_ACCUSATION = "CONFIRM_ACCUSATION"
LEVEL_WON = "LEVEL_WON"
LEVEL_LOST = "LEVEL_LOST"
GAME_FINISHED = "GAME_FINISHED"

# Типы сообщений
MSG_INFO = "info"
MSG_ERROR = "error"
MSG_WARNING = "warning"
MSG_SUCCESS = "success"
MSG_HINT = "hint"


@dataclass
class GameState:
    """Текущее состояние игрового ядра."""

    # Фаза
    phase: str = LEVEL_START

    # Уровень
    level: int = 1
    target_moves: int = 10
    moves_used: int = 0

    # Жизни
    player_lives: int = 3
    robot_lives: int = 1

    # Подсказки
    hints_remaining: int = 1
    last_hint: str | None = None

    # Ходы
    required_letter: str | None = None
    last_player_city: str = ""
    last_robot_answer: str = ""

    # Сообщение
    message: str = ""
    message_type: str = MSG_INFO

    # Лог
    log: list[str] = field(default_factory=list)

    # Статус робота
    robot_status: str = "idle"

    # Доступные действия
    available_actions: list[str] = field(default_factory=list)

    # Выбранное действие (для UI)
    selected_action_index: int = 0

    def add_log(self, line: str) -> None:
        """Добавляет строку в лог, хранит максимум 3 строки.

        Args:
            line: Строка лога.
        """
        self.log.append(line)
        if len(self.log) > 3:
            self.log = self.log[-3:]

    def set_message(self, text: str, type: str) -> None:
        """Устанавливает сообщение и его тип.

        Args:
            text: Текст сообщения.
            type: Тип сообщения (info, error, warning, success, hint).
        """
        self.message = text
        self.message_type = type

    def snapshot(self) -> 'GameState':
        """Возвращает глубокую копию состояния.

        Returns:
            Копия GameState для изоляции от внешних изменений.
        """
        return copy.deepcopy(self)
