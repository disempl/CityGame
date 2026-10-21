"""Состояние экранного интерфейса игры «Города против робота».

Модуль не содержит игровой логики: это только данные для рендеринга.
Игровое ядро (game.Game) обновляет это состояние, а интерфейс
(ui_pygame / ui_curses / обычный консольный вывод) рисует его на экране.

Цветовая палитра определена в ui.theme.
"""

from dataclasses import dataclass, field
from typing import Callable, Literal, Optional


# Тип колбэка ввода: принимает текст приглашения, возвращает строку
InputFn = Callable[[str], str]

# Семантические цвета вспышек (ядро игры оперирует смыслами, а не RGB).
# Конкретные интерфейсы могут переопределить их при необходимости.
GOOD_FLASH = "good"   # успешное действие игрока (ложь раскрыта)
BAD_FLASH = "bad"     # ошибка игрока (неверное обвинение)

# Длительности эффектов по умолчанию (в кадрах интерфейса)
DEFAULT_FLASH_FRAMES = 12
DEFAULT_SHAKE_FRAMES = 9
DEFAULT_BLINK_FRAMES = 15


@dataclass
class UiState:
    """Актуальный снимок того, что игрок должен видеть на экране."""

    # Семантические идентификаторы цветов вспышек (см. GOOD_FLASH / BAD_FLASH)
    GOOD_FLASH: str = GOOD_FLASH
    BAD_FLASH: str = BAD_FLASH

    # ---------- Верхняя панель ----------
    level: int = 1                 # номер текущего уровня
    target_moves: int = 10         # целевое число вводов уровня
    player_lives: int = 3          # текущие жизни игрока
    max_player_lives: int = 3      # максимум жизней игрока на уровне
    robot_lives: int = 1           # текущие жизни робота
    max_robot_lives: int = 1       # максимум жизней робота на уровне
    moves_used: int = 0            # успешные ходы игрока на уровне

    # ---------- Центральная панель ----------
    last_player_city: str = ""     # последний город игрока
    robot_answer: str = ""         # ответ робота (пусто — ещё нет ответа)
    required_letter: str = ""      # буква, на которую должен ответить робот/игрок
    message: str = ""              # главное сообщение текущей фазы
    log: list[str] = field(default_factory=list)  # короткий лог (2-3 события)
    city_history: list[str] = field(default_factory=list)  # история всех городов (до 100)
    show_history: bool = False     # флаг отображения полного списка

    # ---------- Нижняя панель ----------
    prompt: str = ""               # текст приглашения ввода
    actions: tuple[str, ...] = ()  # доступные действия, например ("1 — принять", "2 — обвинить")

    # ---------- Фазы и состояния робота ----------
    # mode: "input" — ввод текста; "menu" — выбор действия; "pause" — «нажмите Enter»
    # "start" — стартовый экран
    mode: Literal["input", "menu", "pause", "start"] = "input"

    # robot_state: визуальное состояние робота
    # idle — ожидание, answered — ответил, player_error — игрок ошибся, lie_exposed — ложь раскрыта
    robot_state: Literal["idle", "answered", "player_error", "lie_exposed"] = "idle"

    # flash: цветовая вспышка экрана (семантический id: "good"/"bad")
    flash_color: Optional[str] = None
    flash_timer: int = 0           # кадры до исчезновения вспышки

    # shake: тряска экрана
    shake_timer: int = 0           # кадры до окончания тряски

    # life_blink: мигание индикатора жизни при потере
    life_blink_timer: int = 0      # кадры до окончания мигания
    life_blink_active: bool = False

    def add_log(self, line: str) -> None:
        """Добавить событие в короткий лог (храним не более 3 последних)."""
        self.log.append(line)
        if len(self.log) > 3:
            del self.log[:-3]

    def trigger_flash(self, color: str, frames: int = DEFAULT_FLASH_FRAMES) -> None:
        """Запустить цветовую вспышку экрана (color — семантический id)."""
        self.flash_color = color
        self.flash_timer = frames

    def trigger_shake(self, frames: int = DEFAULT_SHAKE_FRAMES) -> None:
        """Запустить тряску экрана."""
        self.shake_timer = frames

    def trigger_life_blink(self, frames: int = 15) -> None:
        """Запустить мигание индикатора жизни."""
        self.life_blink_active = True
        self.life_blink_timer = frames
