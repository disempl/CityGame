"""Состояние экранного интерфейса игры «Города против робота».

Модуль не содержит игровой логики: это только данные для рендеринга.
Игровое ядро (game.Game) обновляет это состояние, а интерфейс
(ui_pygame / ui_curses / обычный консольный вывод) рисует его на экране.
"""

from dataclasses import dataclass, field
from typing import Callable, Literal, Optional, Tuple


# ============================================================
#  CRT-палитра — единый источник цвета для всей игры
# ============================================================

class CRT:
    """Палитра зелёного фосфорного CRT-терминала в стиле Fallout Pip-Boy.

    Все RGB-значения подобраны для обеспечения контраста ≥ 4.5:1 на тёмном фоне.
    """

    # Основные
    GREEN:      Tuple[int, int, int] = (15, 255, 55)    # яркий phosphor — основной текст
    GREEN_DARK: Tuple[int, int, int] = (10, 140, 25)    # приглушённый — вторичный текст
    GREEN_DIM:  Tuple[int, int, int] = (8,  70, 12)     # очень тёмный — декор, рамки

    # Фон
    BG:         Tuple[int, int, int] = (2,  5,  2)      # почти чёрный с зелёным отливом

    # Акценты
    AMBER:      Tuple[int, int, int] = (255, 180, 0)    # предупреждения, робот
    RED:        Tuple[int, int, int] = (255, 60,  60)   # ошибки, опасность, жизни
    WHITE:      Tuple[int, int, int] = (200, 255, 200)  # выделения

    # Панели (прозрачные RGBA)
    PANEL_FILL: Tuple[int, int, int, int] = (10, 18, 10, 140)
    PANEL_BORDER: Tuple[int, int, int] = (38, 78, 55)
    PANEL_BORDER_ACTIVE: Tuple[int, int, int] = (86, 255, 138)

    # Кнопки
    BTN_BG:         Tuple[int, int, int] = (16, 27, 21)
    BTN_HOVER:      Tuple[int, int, int] = (24, 42, 32)
    BTN_ACTIVE:     Tuple[int, int, int] = (33, 58, 44)
    BTN_DISABLED:   Tuple[int, int, int] = (14, 20, 17)

    # Вспышки
    FLASH_GREEN:  Tuple[int, int, int] = (0,  255, 0)
    FLASH_RED:    Tuple[int, int, int] = (255, 60, 60)

    @classmethod
    def with_alpha(cls, color: Tuple[int, int, int], alpha: int) -> Tuple[int, int, int, int]:
        """Добавить альфа-канал к RGB-цвету."""
        return (*color, alpha)

    @classmethod
    def hex_to_rgb(cls, hex_str: str) -> Tuple[int, int, int]:
        """Конвертировать HEX (#RRGGBB) в RGB."""
        h = hex_str.lstrip('#')
        return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


# ============================================================
#  Alias'ы для обратной совместимости с game.py
# ============================================================
ACCENT_GREEN:  Tuple[int, int, int] = CRT.GREEN
ACCENT_AMBER:  Tuple[int, int, int] = CRT.AMBER
DANGER_RED:    Tuple[int, int, int] = CRT.RED


# Тип колбэка ввода: принимает текст приглашения, возвращает строку
InputFn = Callable[[str], str]

# Семантические цвета вспышек (ядро игры оперирует смыслами, а не RGB).
# Конкретные интерфейсы могут переопределить их при необходимости.
GOOD_FLASH = "good"   # успешное действие игрока (ложь раскрыта)
BAD_FLASH = "bad"     # ошибка игрока (неверное обвинение)

# Длительности эффектов по умолчанию (в кадрах интерфейса)
DEFAULT_FLASH_FRAMES = 15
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
