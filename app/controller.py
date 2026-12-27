"""Controller — связывает UI-состояние с публичным API ядра.

Controller не рисует. Controller не зависит от pygame.display.
Controller тестируем без окна.

3.7a: журнал, пауза SCANNING, хоткеи, сессионная статистика.
4.0: звуковое сопровождение через SoundManager.
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
    GAME_FINISHED,
    BOOT,
)
from core.events import (
    CityAccepted,
    CityRejected,
    RobotAnswered,
    HintUsed,
    HintUnavailable,
    LieExposed,
    LieMissed,
    WrongAccusation,
    LevelWon,
    LevelLost,
    RobotLostLife,
)
from .robot_head import CozmoHead
from .settings import SETTINGS_ITEMS
from .version import VERSION

if TYPE_CHECKING:
    from .sound_manager import SoundManager


# --- Константы журнала ---
LOG_MAX_ROWS = 6
LOG_NUMBER_WIDTH = 4
LOG_CITY_WIDTH = 18
LOG_AUTHOR_WIDTH = 7
LOG_STATUS_WIDTH = 6
# Жёсткий предел журнала ходов: показывается только LOG_MAX_ROWS строк,
# остальное — ограниченный «хвост» (баг F-23, утечка на длинных сессиях).
LOG_ROWS_MAX = 500
# Ограничение last_events_trace: emotions смотрят только хвост (F-23).
EVENTS_TRACE_MAX = 100

# --- Ввод (баг F-15: константа вместо magic number) ---
MAX_INPUT_LENGTH = 40

# --- Typewriter (баг F-11: скорость из настройки typewriter_speed) ---
TYPEWRITER_BASE_SPEED = 0.025   # сек/символ при скорости 1.0 (сообщения)
BOOT_TYPEWRITER_BASE_SPEED = 0.01  # сек/символ при скорости 1.0 (boot)

# Статусы
LOG_OK = "OK   "
LOG_ERR = "ERR  "
LOG_LIE = "LIE  "
LOG_MISS = "MISS "
LOG_QUESTION = "?    "

# Фаза сканирования
SCANNING_PHASE = "SCANNING"
SCANNING_DURATION = 0.7  # секунды

# Фаза "робот думает" (неблокирующая пауза перед ответом)
ROBOT_THINKING = "ROBOT_THINKING"
ROBOT_THINKING_MIN = 1.0  # минимальная пауза (сек)
ROBOT_THINKING_MAX = 3.0  # максимальная пауза (сек)


# --- Boot sequence ---
BOOT_LINES: list[str] = [
    "НПО «РЕГИСТР» © 2087",
    "ТЕРМИНАЛ ИНСПЕКТОРА ТИ-47",
    f"ВЕРСИЯ ПРОШИВКИ: {VERSION}",
    "",
    "> ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ... [OK]",
    "> ПРОВЕРКА ЦЕЛОСТНОСТИ АРХИВА... [OK]",
    "> ПОДКЛЮЧЕНИЕ К СЕТИ... [ОШИБКА: КАРАНТИН]",
    "> ТЕСТ ПРОЦЕССОРА D1S3MPL-8088 @ 4.77 ТГц... [OK]",
    "> ОЗУ: 640 КБ (выделено лимитом допуска)... [OK]",
    "> СЕТЕВОЙ МОДУЛЬ: ОТКЛЮЧЕН СОГЛАСНО ПРИКАЗУ №404... [SKIP]",
    "> КАЛИБРОВКА ДЕТЕКТОРА ТОПОНИМОВ... [СБОЙ: ШУМ]",
    "> ЗАГРУЗКА ПРОТОКОЛА ТИ-47... [OK]",
    "> ВНИМАНИЕ: ОБНАРУЖЕНЫ ДЕФЕКТИВНЫЕ АРХИВАРИУСЫ",
    "",
    "ДОСТУП РАЗРЕШЁН.",
    "",
    "(c) 2087 НПО «РЕГИСТР». Все права защищены.",
    "",
    "НАЖМИТЕ [ENTER] ДЛЯ ПРОДОЛЖЕНИЯ",
]


# --- Error codes (Error Directory style) ---
# Маппинг: (ключевой паттерн ядра, категория) -> (код, стилизованное сообщение)
ERROR_CODES: dict[str, tuple[str, str]] = {
    # 1. Город не найден в базе (две формулировки: юзабельная и ядровая
    # «ТАКОГО ГОРОДА НЕТ В БАЗЕ» — баг F-04, чтобы паттерны не ослепли)
    "НЕ НАЙДЕН": (
        "ERR 0x12",
        "ОБЪЕКТ НЕ НАЙДЕН В РЕЕСТРЕ",
    ),
    "НЕТ В БАЗЕ": (
        "ERR 0x12",
        "ОБЪЕКТ НЕ НАЙДЕН В РЕЕСТРЕ",
    ),
    # 2. Город уже использован
    "УЖЕ ИСПОЛЬЗОВАЛ": (
        "ERR 0x18",
        "ЗАПИСЬ УЖЕ ОБРАБОТАНА",
    ),
    # 3. Несоответствие буквы (требуемая буква не совпадает)
    "ДОЛЖЕН НАЧИНАТЬСЯ": (
        "ERR 0x21",
        "НЕСОВПАДЕНИЕ ТОПОЛОГИЧЕСКОГО КОДА",
    ),
    # 4. Ошибочное обвинение
    "НЕ ПОДТВЕРДИЛ": (
        "ERR 0x33",
        "ПРОТОКОЛ ЛОЖНОГО ОБВИНЕНИЯ",
    ),
    # 5. Пропущенная ложь
    "СОВРАЛ": (
        "WARN 0x42",
        "ОБНАРУЖЕНА АНОМАЛИЯ В ОТВЕТЕ",
    ),
}


def format_error_code(message: str) -> str:
    """Форматирует сообщение об ошибке с кодомError Directory style.

    Args:
        message: Исходное сообщение об ошибке из ядра.

    Returns:
        Стилизованное сообщение с кодом ошибки (сохраняет '!!' префикс).
    """
    had_bang = message.startswith("!! ")
    for pattern, (code, description) in ERROR_CODES.items():
        if pattern in message:
            formatted = f"{code}: {description}"
            if had_bang:
                return f"!! {formatted}"
            return formatted
    return message


class Controller:
    """Хранит UI-состояние и вызывает методы Game."""

    def __init__(self, game: Game) -> None:
        self._game = game
        self.input_text: str = ""
        self.selected_action_index: int = 0
        self.last_error: str | None = None
        self.last_events_trace: list[str] = []

        self._hint_last_city: str | None = None
        self._last_accepted_city: str | None = None
        self._last_robot_city: str | None = None

        # UI-состояние анимаций
        # Единый источник правды о CRT — настройка crt_enabled;
        # __main__ синхронизирует этот флаг при старте и на F2 (F-07).
        self.effects_enabled: bool = True
        self.typewriter_text: str | None = None
        self._typewriter_index: int = 0
        self._typewriter_accum: float = 0.0

        # 3.7a: журнал
        self._log_rows: list[str] = []
        self._log_counter: int = 0

        # 3.7a: пауза SCANNING
        self._scanning: bool = False
        self._scanning_t: float = 0.0
        self._pending_events: list = []

        # 3.7a: сессионная статистика
        self.stats: dict[str, int] = {
            "robots_exposed": 0,
            "false_accusations": 0,
            "hints_used": 0,
            "levels_cleared": 0,
        }

        # 3.7b: блок подсказки
        self._hint_block_active: bool = False
        self._hint_block_city: str = ""
        self._hint_block_remaining: int = 0

        # 3.7b: сообщение об ошибке ввода
        self._error_message: str = ""
        self._error_message_details: str = ""

        # 5.0: фаза BOOT
        self._boot_phase: bool = True
        self._boot_typewriter_text: str = ""
        self._boot_typewriter_index: int = 0
        self._boot_typewriter_accum: float = 0.0
        self._boot_done: bool = False

        # 3.7a2: голова робота
        self._head = CozmoHead()
        self._last_emotion: str = "neutral"
        self._prev_phase: str = ""

        # 3.7b: оверлей подтверждения обвинения (УДАЛЁН в новой механике)
        self._confirm_accusation: bool = False

        # Подтверждение выхода в меню
        self._confirm_exit_to_menu: bool = False
        self._save_on_exit_modal: bool = False
        self._reset_settings_modal: bool = False
        self._should_exit: bool = False

        # 4.0: звуковое сопровождение
        self._sound_manager: SoundManager | None = None
        self._sound_events: list = []
        self._sound_enabled: bool = True

        # 5.0: дилей "задумался" перед ответом робота
        self._robot_thinking_timer: float = 0.0
        self._robot_thinking_initial_timer: float = 0.0  # для прогрессбара
        self._robot_thinking_events: list = []

        # B1: вспышка "ЛОЖЬ РАСКРЫТА" при правильном обвинении (только в live-режиме)
        self._flash_text: str | None = None
        self._flash_timer: float = 0.0
        self._flash_duration: float = 1.2  # секунды

        # Задача 3: Журнал смен (JOURNAL)
        self._journal_slots: list[dict] = []
        self._journal_selected_index: int = 0
        self._delete_slot_modal: bool = False

        # 6.0: настройки и сохранения
        self.settings = None
        self.save_manager = None

    @property
    def game(self) -> Game:
        return self._game

    @property
    def head(self) -> CozmoHead:
        return self._head

    @property
    def state(self):
        return self._game.snapshot()

    @property
    def _typewriter_multiplier(self) -> float:
        """Множитель скорости текста из настройки typewriter_speed (F-11).

        0.5 — МЕДЛЕННО, 1.0 — НОРМ, 2.0 — БЫСТРО. Без настроек (тесты)
        или при некорректном значении возвращается 1.0.
        """
        if self.settings:
            try:
                value = float(self.settings.get("typewriter_speed", 1.0))
            except (TypeError, ValueError):
                value = 1.0
            if value > 0:
                return value
        return 1.0

    @property
    def _typewriter_effective_speed(self) -> float:
        """Секунд на символ с учётом настройки скорости (F-11)."""
        return TYPEWRITER_BASE_SPEED / self._typewriter_multiplier

    @property
    def _boot_typewriter_effective_speed(self) -> float:
        """Секунд на символ boot-typewriter с учётом настройки (F-11)."""
        return BOOT_TYPEWRITER_BASE_SPEED / self._typewriter_multiplier

    def start_level(self, level_number: int) -> None:
        """Запускает уровень (вызывает game.start_level)."""
        self._reset_ui_state()
        self._game.start_level(level_number)
        # Действия — UI-шные, а не ядровые (баг F-06): ядро ставит
        # ["ВВЕСТИ ГОРОД", ...], а _handle_player_input пустой Enter
        # обрабатывает только по «ОТПРАВИТЬ». Без этой нормализации
        # пустой Enter на свежей смене молча ничего не делал (F-15).
        self._game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
        # Автосохранение ТОЛЬКО после реального действия (не при старте)
        # _autosave() будет вызываться из submit_city, use_hint, accuse_robot

    def _reset_ui_state(self) -> None:
        """Полный сброс UI-состояния при старте смены (баг F-21).

        Без этого между сменами «перетекают» таймеры ROBOT_THINKING,
        вспышка «ЛОЖЬ РАСКРЫТА», trace событий, блоки подсказок,
        модалки и эмоция головы (робот оставался sleeping).
        Статистика и журнал ходов здесь НЕ сбрасываются — это
        сессионные данные (их сбрасывает new_game).
        """
        self.input_text = ""
        self.selected_action_index = 0
        self.last_error = None
        self.last_events_trace = []
        self._hint_last_city = None
        self._last_accepted_city = None
        self._last_robot_city = None
        self._hint_block_active = False
        self._hint_block_city = ""
        self._hint_block_remaining = 0
        self._error_message = ""
        self._error_message_details = ""
        self._scanning = False
        self._scanning_t = 0.0
        self._pending_events = []
        self._robot_thinking_timer = 0.0
        self._robot_thinking_initial_timer = 0.0
        self._robot_thinking_events = []
        self._flash_text = None
        self._flash_timer = 0.0
        self.typewriter_text = None
        self._typewriter_index = 0
        self._typewriter_accum = 0.0
        self._confirm_exit_to_menu = False
        self._save_on_exit_modal = False
        self._reset_settings_modal = False
        self._delete_slot_modal = False
        self._journal_selected_index = 0
        self._last_emotion = "neutral"
        self._prev_phase = ""
        self._head.set_emotion("neutral")

    def _autosave(self) -> None:
        """Автосохранение прогресса."""
        if self.save_manager:
            self.save_manager.save(self)

    def new_game(self) -> None:
        """Начинает новую игру, очищая сохранение."""
        if self.save_manager:
            self.save_manager.delete()
        self.stats = {
            "robots_exposed": 0,
            "false_accusations": 0,
            "hints_used": 0,
            "levels_cleared": 0,
        }
        self._log_rows = []
        self._log_counter = 0
        self.start_level(1)

    def load_game(self) -> None:
        """Загружает сохранённую игру."""
        if self.save_manager and self.save_manager.load_into_controller(self):
            # Используем self._game.state напрямую (self.state = snapshot/deepcopy)
            self._game.state.phase = PLAYER_INPUT
            self._game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
            self.input_text = ""
            self.selected_action_index = 0
            self.last_error = None
        else:
            # F-19: битый/чужой savegame — явное сообщение, а не тишина
            self.last_error = (
                "СОХРАНЕНИЕ ПОВРЕЖДЕНО ИЛИ НЕСОВМЕСТИМО — "
                "НАЧАТЬ НОВУЮ СМЕНУ"
            )

    # --- Ввод текста ---

    def add_char(self, ch: str) -> None:
        """Добавляет символ в текущий ввод (макс. MAX_INPUT_LENGTH).

        При достижении лимит становится видимым (баг F-15): ввод
        больше не растёт молча, игрок видит сообщение о лимите.
        """
        if len(self.input_text) >= MAX_INPUT_LENGTH:
            self.last_error = f"ЛИМИТ ВВОДА: {MAX_INPUT_LENGTH} СИМВОЛОВ"
            return
        self.input_text += ch

    def backspace(self) -> None:
        """Удаляет последний символ."""
        if self.input_text:
            self.input_text = self.input_text[:-1]

    def clear_input(self) -> None:
        self.input_text = ""

    # --- Навигация ---

    def is_action_disabled(self, index: int) -> bool:
        """Проверяет, является ли действие по индексу недоступным (disabled)."""
        actions = self.state.available_actions
        if not actions or index < 0 or index >= len(actions):
            return True
        action = actions[index]
        # ЖУРНАЛ СМЕН теперь разблокирован (Задача 3)
        # ПРОДОЛЖИТЬ СМЕНУ активно только если есть валидный savegame (turn >= 1)
        if "ПРОДОЛЖИТЬ" in action:
            if not (self.save_manager and self.save_manager.has_valid_savegame()):
                return True
        return False

    def move_up(self) -> None:
        # В SETTINGS фазе навигация по пунктам SETTINGS_ITEMS + сброс
        if self.state.phase == "SETTINGS":
            n_settings = len(SETTINGS_ITEMS) + 1
            self.selected_action_index = (self.selected_action_index - 1) % n_settings
            return
        
        actions = self.state.available_actions
        if not actions:
            return
        n = len(actions)
        for _ in range(n):
            self.selected_action_index = (self.selected_action_index - 1) % n
            if not self.is_action_disabled(self.selected_action_index):
                return

    def move_down(self) -> None:
        # В SETTINGS фазе навигация по пунктам SETTINGS_ITEMS + сброс
        if self.state.phase == "SETTINGS":
            n_settings = len(SETTINGS_ITEMS) + 1
            self.selected_action_index = (self.selected_action_index + 1) % n_settings
            return
        
        actions = self.state.available_actions
        if not actions:
            return
        n = len(actions)
        for _ in range(n):
            self.selected_action_index = (self.selected_action_index + 1) % n
            if not self.is_action_disabled(self.selected_action_index):
                return

    # --- Управление выходом ---

    @property
    def confirm_exit_to_menu(self) -> bool:
        return self._confirm_exit_to_menu

    def handle_escape(self) -> None:
        """Обрабатывает нажатие ESC."""
        if self._confirm_exit_to_menu:
            self.execute_exit_to_menu()
        elif self.state.phase == "MENU":
            self._should_exit = True
        elif self.state.phase == "BOOT":
            self._should_exit = True
        else:
            self.confirm_exit_to_menu_action()

    def confirm_exit_to_menu_action(self) -> None:
        """Устанавливает флаг подтверждения выхода."""
        self._confirm_exit_to_menu = True

    def cancel_exit_to_menu(self) -> None:
        """Отменяет выход."""
        self._confirm_exit_to_menu = False

    @property
    def save_on_exit_modal(self) -> bool:
        return self._save_on_exit_modal

    def execute_exit_to_menu(self) -> None:
        """Выполняет выход в меню. Показывает модалку сохранения."""
        self._confirm_exit_to_menu = False
        # Показываем модалку "СОХРАНИТЬ СМЕНУ В АРХИВ?"
        self._save_on_exit_modal = True

    def save_on_exit_yes(self) -> None:
        """Сохраняет слот и уходит в меню."""
        self._save_on_exit_modal = False
        # Сохраняем в слот (архив)
        if self.save_manager:
            self.save_manager.save_slot(self)
        self._go_to_menu()

    def save_on_exit_no(self) -> None:
        """Уходит в меню без сохранения слота."""
        self._save_on_exit_modal = False
        self._go_to_menu()

    def _go_to_menu(self) -> None:
        """Переходит в меню."""
        self._game.state.phase = "MENU"
        self.input_text = ""
        self.selected_action_index = 0
        self.last_error = None
        if self.save_manager and self.save_manager.has_valid_savegame():
            self._game.state.available_actions = ["ПРОДОЛЖИТЬ СМЕНУ", "НАЧАТЬ НОВУЮ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД"]
        else:
            self._game.state.available_actions = ["НАЧАТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД"]

    # --- Выполнение ---

    def execute_selected(self) -> None:
        """Выполняет выбранное действие в зависимости от фазы."""
        self.last_error = None
        state = self.state
        phase = state.phase
        actions = state.available_actions

        if not actions:
            self.last_error = "Нет доступных действий"
            return

        if self.selected_action_index < 0 or self.selected_action_index >= len(actions):
            self.last_error = "Нет доступных действий"
            return

        if self.is_action_disabled(self.selected_action_index):
            self.last_error = "ДЕЙСТВИЕ НЕДОСТУПНО"
            return

        action = actions[self.selected_action_index]

        try:
            if phase == SCANNING_PHASE:
                # На паузе сканирования — Enter пропускает
                self._skip_scanning()
                return

            if phase == "MENU":
                self._handle_menu(action)
                return

            if phase == "LEVEL_INTRO":
                self._handle_level_intro(action)
                return

            if phase == PLAYER_INPUT:
                self._handle_player_input(action)
            elif phase == ROBOT_ANSWERED:
                self._handle_robot_answered(action)
            elif phase == LEVEL_WON:
                self._handle_level_won(action)
            elif phase == LEVEL_LOST:
                self._handle_level_lost(action)
            elif phase == GAME_FINISHED:
                self._handle_game_finished(action)
            else:
                self.last_error = f"Неизвестная фаза: {phase}"
        except Exception as exc:
            self.last_error = f"ОШИБКА ЯДРА: {exc}"

    def _handle_player_input(self, action: str) -> None:
        """Обработка PLAYER_INPUT."""
        if self._scanning:
            return

        if self.input_text.strip():
            events = self._game.submit_city(self.input_text.strip())
            for ev in events:
                self._queue_sound_event(ev)
            city_accepted = False

            for ev in events:
                if isinstance(ev, CityAccepted):
                    city_accepted = True
                    self._last_accepted_city = ev.city_display
                    self._add_log(ev.city_display, "ТЫ", LOG_OK)
                    # Блокируем блок подсказки при принятом ходе
                    self._hint_block_active = False
                elif isinstance(ev, CityRejected):
                    # Причина отказа — из ядра, а не свой текст (баг F-04):
                    # «уже использовался», «не та буква», «пустой ввод»
                    # должны доходить до экрана настоящими. «!!» — устоявшийся
                    # косметический маркер ошибки UI (P1). Стилизация в код
                    # Error Directory не съедает конкретику: ядровый
                    # оригинал дублируется строкой ниже.
                    self.last_error = format_error_code(f"!! {ev.message}")
                    if self.last_error != f"!! {ev.message}":
                        self._error_message_details = f"      {ev.message}"
                    else:
                        self._error_message_details = ""

            if city_accepted:
                # Новая механика: сразу остаёмся в PLAYER_INPUT, без сканирования и ROBOT_ANSWERED
                self.input_text = ""
                self.selected_action_index = 0
                self._error_message = ""
                self._error_message_details = ""
                self.last_error = None
                
                # Проверяем, есть ли ответ робота
                has_robot_answer = any(isinstance(ev, RobotAnswered) for ev in events)
                
                # В детерминированном режиме (render_proof) — обрабатываем мгновенно
                # В обычном режиме — вставляем неблокирующую паузу ROBOT_THINKING
                if has_robot_answer and not self._head.deterministic:
                    # Устанавливаем фазу ROBOT_THINKING с таймером
                    thinking_duration = random.uniform(
                        ROBOT_THINKING_MIN, ROBOT_THINKING_MAX
                    )
                    self._robot_thinking_timer = thinking_duration
                    self._robot_thinking_initial_timer = thinking_duration  # для прогрессбара
                    self._robot_thinking_events = list(events)
                    self._game.state.phase = ROBOT_THINKING
                    self._game.state.available_actions = []
                    self._last_emotion = "thinking"
                    self._head.set_emotion("thinking", hold=self._robot_thinking_timer + 0.5)
                    # НЕ добавляем "АНАЛИЗИРУЕТ..." в журнал — это временный статус
                    # Реальная запись с городом робота появится в _finish_robot_thinking
                    # Автосохранение после реального действия (submit_city)
                    self._autosave()
                else:
                    # Детерминированный режим или нет ответа робота — обрабатываем сразу
                    for ev in events:
                        if isinstance(ev, RobotAnswered):
                            self._last_robot_city = ev.display_name
                            self._add_log(ev.display_name, "РОБОТ", LOG_QUESTION)
                            self._last_emotion = "thinking"
                            self._head.set_emotion("thinking", hold=2.0)

                    # Терминальную фазу НЕ перезаписываем (баг F-05):
                    # ядро могло завершить смену (АРХИВ ИСТОЩЁН ->
                    # LEVEL_WON) без RobotAnswered — иначе мягкий ступор.
                    if self._game.state.phase not in (
                        LEVEL_WON, LEVEL_LOST, GAME_FINISHED
                    ):
                        # Возвращаем фазу и действия в PLAYER_INPUT
                        self._game.state.phase = PLAYER_INPUT
                        self._game.state.available_actions = [
                            "ОТПРАВИТЬ", "ПОДСКАЗКА"
                        ]

                    # Автосохранение после реального действия (submit_city)
                    self._autosave()
            return

        # Ввод пустой — выполняем действие
        if "ОТПРАВИТЬ" in action:
            # Пустой Enter отдаём ядру: оно даёт явный отказ
            # «ВВЕДИТЕ ГОРОД» вместо тишины (баг F-15).
            events = self._game.submit_city("")
            for ev in events:
                if isinstance(ev, CityRejected):
                    self.last_error = format_error_code(f"!! {ev.message}")
        elif "ПОДСКАЗКА" in action:
            self._use_hint()

    def _start_scanning(self, events: list) -> None:
        """УДАЛЕНО: в новой механике сканирование и пауза отсутствуют."""
        pass

    def _skip_scanning(self) -> None:
        """УДАЛЕНО: в новой механике сканирование и пауза отсутствуют."""
        pass

    def _finish_robot_thinking(self) -> None:
        """Завершает фазу ROBOT_THINKING и обрабатывает отложенные events."""
        events = self._robot_thinking_events
        self._robot_thinking_events = []
        self._robot_thinking_timer = 0.0
        self._robot_thinking_initial_timer = 0.0
        
        # Обрабатываем ответ робота
        for ev in events:
            if isinstance(ev, RobotAnswered):
                self._last_robot_city = ev.display_name
                # Добавляем реальную запись в журнал с городом робота
                self._add_log(ev.display_name, "РОБОТ", LOG_QUESTION)
                self._last_emotion = "thinking"
                self._head.set_emotion("thinking", hold=2.0)
        
        # Возвращаем фазу и действия в PLAYER_INPUT, только если фаза
        # не терминальная (страховка от F-05: ядро могло завершить смену)
        if self._game.state.phase not in (
            LEVEL_WON, LEVEL_LOST, GAME_FINISHED
        ):
            self._game.state.phase = PLAYER_INPUT
            self._game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]

    def _use_hint(self) -> None:
        """Использует подсказку."""
        events = self._game.use_hint()
        for ev in events:
            self._queue_sound_event(ev)

        for ev in events:
            if isinstance(ev, HintUsed):
                self._hint_last_city = ev.city_display
                # 3.7b6 FIX: подсказка НЕ попадает в журнал ходов.
                # Журнал содержит только ТЫ/РОБОТ.
                # Системные события — вне журнала.
                self.stats["hints_used"] += 1
                # Активируем блок подсказки
                self._hint_block_active = True
                self._hint_block_city = ev.city_display
                self._hint_block_remaining = ev.hints_remaining
                # P1 FIX: очищаем state.message, чтобы не было дубля города
                self._game.state.message = ""
                
                # A2: воспроизводим звук подсказки (процедурный)
                if self._sound_manager:
                    self._sound_manager.play_hint_sfx()
                
                # Автосохранение после реального действия (use_hint)
                self._autosave()
            elif isinstance(ev, HintUnavailable):
                self.last_error = ev.message
                self._hint_block_active = False
                return

    def _accuse_robot_now(self) -> None:
        """Обвиняет робота прямо из PLAYER_INPUT (новая механика)."""
        # Временно меняем фазу, чтобы core/game.py принял вызов accuse_robot
        original_phase = self._game.state.phase
        self._game.state.phase = ROBOT_ANSWERED
        
        events = self._game.accuse_robot()
        
        # Ядро отклонила обвинение (ответ уже разрешён, робот ещё не
        # ответил и т.п.) — показываем причину, звук и автосохранение
        # пропускаем (баг F-02: спам-обвинения).
        if events and all(isinstance(ev, CityRejected) for ev in events):
            self._game.state.phase = original_phase
            for ev in events:
                self.last_error = format_error_code(ev.message)
            return
        
        # Возвращаем фазу, если core не перевёл её в LEVEL_WON/LEVEL_LOST
        if self._game.state.phase == ROBOT_ANSWERED:
            self._game.state.phase = PLAYER_INPUT
            
        for ev in events:
            self._queue_sound_event(ev)
        self._add_events_trace(events)
        
        # A2: воспроизводим звук обвинения (процедурный)
        if self._sound_manager:
            self._sound_manager.play_accuse_sfx()
        
        for ev in events:
            if isinstance(ev, LieExposed):
                self._add_log(ev.lie_display_name, "ТЫ", LOG_LIE)
                self.stats["robots_exposed"] += 1
                # A3: воспроизводим звук правильного обвинения (низкий «баун»)
                if self._sound_manager:
                    self._sound_manager.play_correct_accusation_sfx()
                # B1: активируем вспышку "ЛОЖЬ РАСКРЫТА" (только в live-режиме)
                if not self._head.deterministic:
                    self._flash_text = "ЛОЖЬ РАСКРЫТА"
                    self._flash_timer = self._flash_duration
            elif isinstance(ev, WrongAccusation):
                self._add_log("", "ТЫ", LOG_ERR)
                self.stats["false_accusations"] += 1
                self.last_error = format_error_code(ev.message)
            elif isinstance(ev, RobotAnswered):
                # Замена после верного обвинения (баг F-06): робот жив,
                # ядро выдало новый ответ — журнал должен его получить.
                self._last_robot_city = ev.display_name
                self._add_log(ev.display_name, "РОБОТ", LOG_QUESTION)

        # Действия — UI-шные, а не ядровые (баг F-06): ядро возвращает
        # ["ВВЕСТИ ГОРОД", ...], UI работает с ["ОТПРАВИТЬ", ...].
        if self._game.state.phase == PLAYER_INPUT:
            self._game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
        
        # Обновляем эмоцию головы после обвинения
        self._update_emotion()
        
        # Автосохранение после реального действия (accuse_robot)
        self._autosave()

    def _handle_robot_answered(self, action: str) -> None:
        """Обработка ROBOT_ANSWERED."""
        if "ПРИНЯТЬ" in action:
            events = self._game.accept_robot_answer()
            for ev in events:
                self._queue_sound_event(ev)
            self._add_events_trace(events)
            for ev in events:
                if isinstance(ev, RobotAnswered):
                    self._last_robot_city = ev.display_name
                    self._add_log(ev.display_name, "РОБОТ", LOG_QUESTION)
            self._apply_pending_and_resolve()
            # 5.0: проверяем, не была ли это ложь
            if self._game.state.message and "СОВРАЛ" in self._game.state.message:
                self.last_error = format_error_code(self._game.state.message)
        elif "ОБВИНИТЬ" in action:
            events = self._game.accuse_robot()
            for ev in events:
                self._queue_sound_event(ev)
            self._add_events_trace(events)
            for ev in events:
                if isinstance(ev, LieExposed):
                    self._add_log(ev.lie_display_name, "ТЫ", LOG_LIE)
                    self.stats["robots_exposed"] += 1
                elif isinstance(ev, WrongAccusation):
                    self._add_log("", "ТЫ", LOG_ERR)
                    self.stats["false_accusations"] += 1
                    # 5.0: форматируем ошибку с кодом
                    self.last_error = format_error_code(ev.message)
            self._apply_pending_and_resolve()

        self.selected_action_index = 0

    def _apply_pending_and_resolve(self) -> None:
        """Сбрасывает pending events и сканирование."""
        self._scanning = False
        self._pending_events = []

    def _handle_level_won(self, action: str) -> None:
        """Обработка LEVEL_WON."""
        self._head.set_emotion("sleeping", hold=float('inf'))
        # A4: воспроизводим победный джингл
        if self._sound_manager:
            self._sound_manager.play_victory_jingle()
        state = self.state
        if state.level < 10:
            self.start_level(state.level + 1)
            self.stats["levels_cleared"] += 1
        else:
            self._game.state.phase = GAME_FINISHED
            self._game.state.available_actions = ["ВЫЙТИ"]
            self.last_error = None

    def _handle_level_lost(self, action: str) -> None:
        """Обработка LEVEL_LOST."""
        state = self.state
        if "ПОВТОРИТЬ" in action:
            self.start_level(state.level)
        elif "ВЫЙТИ" in action:
            self._should_exit = True

    def _handle_game_finished(self, action: str) -> None:
        self._should_exit = True

    def _handle_menu(self, action: str) -> None:
        """Обработка MENU."""
        if "ПРОДОЛЖИТЬ" in action:
            self.load_game()
        elif "НАЧАТЬ" in action:
            self.new_game()
            # Переход в LEVEL_INTRO
            self._game.state.phase = "LEVEL_INTRO"
            self._game.state.available_actions = ["НАЧАТЬ"]
        elif "НАСТРОЙКИ" in action:
            self._game.state.phase = "SETTINGS"
            self._game.state.available_actions = ["ИЗМЕНИТЬ"]
        elif "ЖУРНАЛ" in action:
            # Задача 3: переход в фазу JOURNAL
            self._game.state.phase = "JOURNAL"
            self._game.state.available_actions = []
            self._journal_selected_index = 0
            self._delete_slot_modal = False
            self._load_journal_slots()
        elif "ВЫХОД" in action:
            self._should_exit = True

    def _handle_level_intro(self, action: str) -> None:
        """Обработка LEVEL_INTRO."""
        # Enter на LEVEL_INTRO запускает уровень
        self.start_level(1)

    # ------------------------------------------------------------------ #
    # Журнал смен (JOURNAL)
    # ------------------------------------------------------------------ #

    def _load_journal_slots(self) -> None:
        """Загружает список слотов из saves/."""
        if self.save_manager:
            self._journal_slots = self.save_manager.list_slots()
        else:
            self._journal_slots = []
        self._journal_selected_index = 0

    @property
    def journal_slots(self) -> list[dict]:
        return self._journal_slots

    @property
    def journal_selected_index(self) -> int:
        return self._journal_selected_index

    @property
    def delete_slot_modal(self) -> bool:
        return self._delete_slot_modal

    def journal_move_up(self) -> None:
        if not self._journal_slots:
            return
        self._journal_selected_index = (self._journal_selected_index - 1) % len(self._journal_slots)

    def journal_move_down(self) -> None:
        if not self._journal_slots:
            return
        self._journal_selected_index = (self._journal_selected_index + 1) % len(self._journal_slots)

    def journal_load_selected(self) -> None:
        """Загружает выбранный слот."""
        if not self._journal_slots:
            return
        slot = self._journal_slots[self._journal_selected_index]
        if self.save_manager and self.save_manager.load_slot(slot["file"], self):
            self._game.state.phase = PLAYER_INPUT
            self._game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
            self.input_text = ""
            self.selected_action_index = 0
            self.last_error = None
        else:
            # F-19: битый слот или другая версия — явное сообщение
            self.last_error = (
                "СЛОТ ПОВРЕЖДЁН ИЛИ НЕСОВМЕСТИМОЙ ВЕРСИИ — "
                "ВЫБЕРИТЕ ДРУГОЙ"
            )

    def journal_delete_selected_confirm(self) -> None:
        """Показывает модалку подтверждения удаления."""
        if not self._journal_slots:
            return
        self._delete_slot_modal = True

    def journal_delete_selected_yes(self) -> None:
        """Удаляет выбранный слот."""
        self._delete_slot_modal = False
        if not self._journal_slots:
            return
        slot = self._journal_slots[self._journal_selected_index]
        if self.save_manager:
            self.save_manager.delete_slot(slot["file"])
        self._load_journal_slots()

    def journal_delete_selected_no(self) -> None:
        """Отменяет удаление."""
        self._delete_slot_modal = False

    def journal_back_to_menu(self) -> None:
        """Возврат в меню из журнала."""
        self._game.state.phase = "MENU"
        if self.save_manager and self.save_manager.has_valid_savegame():
            self._game.state.available_actions = [
                "ПРОДОЛЖИТЬ СМЕНУ", "НАЧАТЬ НОВУЮ СМЕНУ",
                "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД",
            ]
        else:
            self._game.state.available_actions = [
                "НАЧАТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД",
            ]
        self.selected_action_index = 0
        self.input_text = ""
        self.last_error = None

    # --- Выход ---

    def should_exit(self) -> bool:
        """True если игрок запросил выход (баг F-12: флаг, а не sentinel)."""
        return self._should_exit

    # --- Информационные свойства ---

    @property
    def last_action_city(self) -> str | None:
        return self._last_accepted_city

    @property
    def last_robot_city(self) -> str | None:
        state = self.state
        return state.last_robot_answer if state.last_robot_answer else None

    @property
    def hint_last_city(self) -> str | None:
        return self._hint_last_city

    @property
    def current_phase(self) -> str:
        return self.state.phase

    @property
    def available_actions(self) -> list[str]:
        return self.state.available_actions

    @property
    def pending_robot_answer(self):
        return self._game.pending_robot_answer

    @property
    def log_rows(self) -> list[str]:
        """Последние LOG_MAX_ROWS строк журнала."""
        return self._log_rows[-LOG_MAX_ROWS:]

    @property
    def confirm_accusation(self) -> bool:
        """Возвращает true если показываем оверлей подтверждения."""
        return self._confirm_accusation

    @property
    def hint_block_active(self) -> bool:
        return self._hint_block_active

    @property
    def hint_block_city(self) -> str:
        return self._hint_block_city

    @property
    def hint_block_remaining(self) -> int:
        return self._hint_block_remaining

    @property
    def error_message(self) -> str:
        return self._error_message

    @property
    def stats_snapshot(self) -> dict[str, int]:
        """Копия сессионной статистики."""
        return dict(self.stats)

    @property
    def scanning_progress(self) -> float:
        """Прогресс сканирования 0..1."""
        if not self._scanning:
            return 1.0
        return 1.0 - (self._scanning_t / SCANNING_DURATION)

    # ------------------------------------------------------------------ #
    # Boot sequence
    # ------------------------------------------------------------------ #

    @property
    def boot_phase_active(self) -> bool:
        """True пока мы в фазе BOOT."""
        return self._boot_phase

    @property
    def boot_text(self) -> str:
        """Полный текст boot-последовательности."""
        if not self._boot_typewriter_text:
            self._boot_typewriter_text = "\n".join(BOOT_LINES)
        return self._boot_typewriter_text

    @property
    def boot_visible_text(self) -> str:
        """Видимая часть boot-текста с учётом typewriter."""
        if not self._boot_typewriter_text:
            self._boot_typewriter_text = "\n".join(BOOT_LINES)
        return self._boot_typewriter_text[:self._boot_typewriter_index]

    @property
    def boot_done(self) -> bool:
        """True когда typewriter завершён и ждём Enter."""
        return self._boot_done

    def boot_update(self, dt: float) -> None:
        """Обновляет typewriter boot-секвенции."""
        if self._boot_phase and self._boot_done:
            return

        if not self._boot_typewriter_text:
            self._boot_typewriter_text = "\n".join(BOOT_LINES)

        self._boot_typewriter_accum += dt
        boot_speed = self._boot_typewriter_effective_speed
        while (self._boot_typewriter_accum >= boot_speed
               and self._boot_typewriter_index < len(self._boot_typewriter_text)):
            self._boot_typewriter_index += 1
            self._boot_typewriter_accum -= boot_speed

        if self._boot_typewriter_index >= len(self._boot_typewriter_text):
            self._boot_done = True
    
    def skip_boot_typewriter(self) -> None:
        """Мгновенно показывает весь boot-текст (скип анимации)."""
        if self._boot_phase and not self._boot_done:
            self._boot_typewriter_index = len(self._boot_typewriter_text)
            self._boot_done = True

    def boot_transition(self) -> None:
        """Переходит из BOOT в MENU по Enter."""
        self._boot_phase = False
        self._boot_done = False
        self._boot_typewriter_text = ""
        self._boot_typewriter_index = 0
        self._boot_typewriter_accum = 0.0
        # Переводим state в MENU
        self._game.state.phase = "MENU"
        # Устанавливаем available_actions для MENU
        if self.save_manager and self.save_manager.has_valid_savegame():
            self._game.state.available_actions = [
                "ПРОДОЛЖИТЬ СМЕНУ",
                "НАЧАТЬ НОВУЮ СМЕНУ",
                "ЖУРНАЛ СМЕНЫ",
                "НАСТРОЙКИ",
                "ВЫХОД",
            ]
        else:
            self._game.state.available_actions = [
                "НАЧАТЬ СМЕНУ",
                "ЖУРНАЛ СМЕНЫ",
                "НАСТРОЙКИ",
                "ВЫХОД",
            ]
        self.selected_action_index = 0

    def handle_hotkey(self, key: str) -> None:
        """Обработка горячей клавиши."""
        # Boot фаза: Enter для перехода в MENU
        if self._boot_phase and self._boot_done:
            if key == "ENTER":
                self.boot_transition()
            return

        # Модалка "СОХРАНИТЬ СМЕНУ В АРХИВ?"
        if self._save_on_exit_modal:
            if key == "ENTER":
                self.save_on_exit_yes()
            elif key == "ESC":
                self.save_on_exit_no()
            return

        # Модалка "СБРОСИТЬ ВСЕ НАСТРОЙКИ?"
        if self._reset_settings_modal:
            if key == "ENTER":
                self._reset_settings_modal = False
                if self.settings:
                    self.settings.reset_to_defaults()
                self._game.state.set_message("НАСТРОЙКИ СБРОШЕНЫ", "success")
            elif key == "ESC":
                self._reset_settings_modal = False
            return

        # Модалка "УДАЛИТЬ СЛОТ?"
        if self._delete_slot_modal:
            if key == "ENTER":
                self.journal_delete_selected_yes()
            elif key == "ESC":
                self.journal_delete_selected_no()
            return

        phase = self.state.phase

        # JOURNAL: навигация и действия
        if phase == "JOURNAL":
            if key == "UP":
                self.journal_move_up()
            elif key == "DOWN":
                self.journal_move_down()
            elif key == "ENTER":
                self.journal_load_selected()
            elif key == "DELETE":
                self.journal_delete_selected_confirm()
            elif key == "ESC":
                self.journal_back_to_menu()
            return

        if key == "UP":
            self.move_up()
            return
        if key == "DOWN":
            self.move_down()
            return
        
        # Настройки: циклическое изменение значений
        if phase == "SETTINGS" and key in ("LEFT", "RIGHT"):
            self._cycle_setting(key == "RIGHT")
            return

        if key == "TAB":
            # Во время ROBOT_THINKING блокируем TAB
            if self._robot_thinking_timer > 0:
                return
            if phase == PLAYER_INPUT and "ПОДСКАЗКА" in self.available_actions:
                self._use_hint()
            return

        if key == "1":
            # Во время ROBOT_THINKING блокируем 1
            if self._robot_thinking_timer > 0:
                return
            if phase == PLAYER_INPUT:
                self._accuse_robot_now()
            return

        if key == "ESC":
            if phase == "SETTINGS":
                # Выход из настроек в меню
                self._game.state.phase = "MENU"
                if self.save_manager and self.save_manager.has_valid_savegame():
                    self._game.state.available_actions = [
                        "ПРОДОЛЖИТЬ СМЕНУ",
                        "НАЧАТЬ НОВУЮ СМЕНУ",
                        "ЖУРНАЛ СМЕНЫ",
                        "НАСТРОЙКИ",
                        "ВЫХОД",
                    ]
                else:
                    self._game.state.available_actions = [
                        "НАЧАТЬ СМЕНУ",
                        "ЖУРНАЛ СМЕНЫ",
                        "НАСТРОЙКИ",
                        "ВЫХОД",
                    ]
                self.selected_action_index = 0
                self.input_text = ""
                self.last_error = None
            elif phase == "MENU":
                self._should_exit = True
            elif phase == LEVEL_WON:
                # C2: ESC в LEVEL_WON = то же действие, что Enter
                self.execute_selected()
            elif phase in ("PLAYER_INPUT", "SCANNING"):
                if self._confirm_exit_to_menu:
                    self.cancel_exit_to_menu()
                else:
                    self.confirm_exit_to_menu_action()
            return

        if key == "ENTER":
            if self._confirm_exit_to_menu:
                self.execute_exit_to_menu()
            elif (
                phase == "SETTINGS"
                and self.selected_action_index == len(SETTINGS_ITEMS)
            ):
                # Последний пункт «СБРОСИТЬ НАСТРОЙКИ» — показать модалку
                self._reset_settings_modal = True
            else:
                self.execute_selected()
            return

    # ------------------------------------------------------------------ #
    # Журнал
    # ------------------------------------------------------------------ #

    def _add_log(self, city: str, author: str, status: str) -> None:
        """Добавляет строку в журнал."""
        self._log_counter += 1
        # Нумерация согласована с LOG_NUMBER_WIDTH=4 (баг F-17):
        # «#001» — 4 символа, вёрстка не ломается после 99 записей.
        num = f"#{self._log_counter:03d}"
        city_display = city[:LOG_CITY_WIDTH]
        if len(city) > LOG_CITY_WIDTH:
            city_display = city[:LOG_CITY_WIDTH - 1] + "\u2026"
        author_display = author.upper().ljust(LOG_AUTHOR_WIDTH)[:LOG_AUTHOR_WIDTH]
        row = f"{num}  {city_display:<{LOG_CITY_WIDTH}}  {author_display}{status}"
        max_len = LOG_NUMBER_WIDTH + 2 + LOG_CITY_WIDTH + 2 + LOG_AUTHOR_WIDTH + LOG_STATUS_WIDTH
        self._log_rows.append(row[:max_len])
        # Ограничение размера (баг F-23): показывается только хвост
        if len(self._log_rows) > LOG_ROWS_MAX:
            del self._log_rows[: len(self._log_rows) - LOG_ROWS_MAX]

    def _add_events_trace(self, events: list) -> None:
        """Добавляет имена событий в trace для post-event эмоций."""
        for ev in events:
            self.last_events_trace.append(type(ev).__name__)
        # Ограничение размера (баг F-23): эмоции смотрят только хвост
        if len(self.last_events_trace) > EVENTS_TRACE_MAX:
            del self.last_events_trace[
                : len(self.last_events_trace) - EVENTS_TRACE_MAX
            ]

    # ------------------------------------------------------------------ #
    # Методы обновления UI-состояния
    # ------------------------------------------------------------------ #

    def update(self, dt: float) -> None:
        """Обновляет UI-состояние (анимации, typewriter, scanning)."""
        # Обновляем boot typewriter
        self.boot_update(dt)

        # Обновляем typewriter если активен (скорость — из настройки, F-11)
        if self.typewriter_text is not None:
            self._typewriter_accum += dt
            speed = self._typewriter_effective_speed
            while (self._typewriter_accum >= speed
                   and self._typewriter_index < len(self.typewriter_text)):
                self._typewriter_index += 1
                self._typewriter_accum -= speed

        # Обновляем голову
        self._head.update(dt)

        # B1: обновляем таймер вспышки (неблокирующий)
        if self._flash_timer > 0:
            self._flash_timer -= dt
            if self._flash_timer <= 0:
                self._flash_timer = 0.0
                self._flash_text = None

        # 5.0: дилей "задумался" перед ответом робота
        if self._robot_thinking_timer > 0:
            self._robot_thinking_timer -= dt
            if self._robot_thinking_timer <= 0:
                self._robot_thinking_timer = 0.0
                self._finish_robot_thinking()

        # 3.7a: пауза SCANNING (УДАЛЕНО в новой механике)
        # if self._scanning: ...

        # 3.7a2: emotion mapping по фазам
        self._update_emotion()

    # ------------------------------------------------------------------ #
    # Эмоции головы
    # ------------------------------------------------------------------ #

    def _update_emotion(self) -> None:
        """Устанавливает эмоцию головы по текущей фазе/событию.

        Полная таблица маппинга:
            PLAYER_INPUT            -> neutral
            SCANNING_PHASE          -> thinking
            ROBOT_ANSWERED          -> neutral      # до разрешения ВСЕГДА neutral
            wrong accusation        -> laughing     # пост-фактум
            lie exposed             -> caught       # пост-фактум
            lie missed              -> smug         # пост-фактум
            LEVEL_WON               -> sleeping
            LEVEL_LOST              -> glitch
            GAME_FINISHED           -> happy
        """
        phase = self.state.phase

        # Пост-фактумные эмоции по последним событиям
        post_event_map = self._get_post_event_emotion()
        if post_event_map is not None:
            target, hold = post_event_map
            if target != self._last_emotion:
                self._last_emotion = target
                self._head.set_emotion(target, hold=hold)
            return

        if phase == self._prev_phase:
            return

        self._prev_phase = phase

        emotion_map: dict[str, str] = {
            PLAYER_INPUT: "neutral",
            SCANNING_PHASE: "thinking",
            ROBOT_THINKING: "thinking",
            ROBOT_ANSWERED: "neutral",
            LEVEL_WON: "sleeping",
            LEVEL_LOST: "glitch",
            GAME_FINISHED: "happy",
        }
        target = emotion_map.get(phase)

        if target and target != self._last_emotion:
            self._last_emotion = target
            self._head.set_emotion(target)

    def _get_post_event_emotion(self) -> tuple[str, float] | None:
        """Возвращает пост-фактумную эмоцию и время удержания по последним событиям.

        Проверяет хвост last_events_trace (последние 5 событий)
        в порядке приоритета: LieExposed > LieMissed > RobotLostLife.
        """
        trace = self.last_events_trace
        if not trace:
            return None
        # Смотрим последние 5 событий
        recent = trace[-5:]
        for name in reversed(recent):
            if "LieExposed" in name:
                return ("caught", 2.5)
            if "LieMissed" in name:
                return ("laughing", 2.5)
            if "WrongAccusation" in name:
                return ("laughing", 2.5)
            if "RobotLostLife" in name:
                return ("sad", 2.0)
        return None

    def set_typewriter(self, text: str) -> None:
        self.typewriter_text = text
        self._typewriter_index = 0
        self._typewriter_accum = 0.0

    def skip_typewriter(self) -> str:
        if self.typewriter_text is not None:
            text = self.typewriter_text
            self.typewriter_text = None
            return text
        return ""

    def toggle_effects(self) -> None:
        """Переключает CRT-эффекты (F2 и оверлеи).

        Единый источник правды — настройка crt_enabled (баг F-07):
        runtime-флаг и сохранённое значение синхронизируются здесь,
        при старте __main__ читает настройку в этот флаг.
        """
        self.effects_enabled = not self.effects_enabled
        if self.settings:
            self.settings.set("crt_enabled", self.effects_enabled)

    def _cycle_setting(self, forward: bool) -> None:
        """Циклически изменяет значение текущей настройки.

        Список настроек — единый источник SETTINGS_ITEMS (баг F-16);
        последний пункт (сброс) значений не имеет.
        """
        if not self.settings:
            return

        idx = self.selected_action_index
        # Последний пункт — «СБРОСИТЬ НАСТРОЙКИ» (обрабатывает ENTER)
        if idx >= len(SETTINGS_ITEMS):
            return

        key = SETTINGS_ITEMS[idx][1]
        options = SETTINGS_ITEMS[idx][2]

        current_val = self.settings.get(key)

        try:
            current_idx = options.index(current_val)
        except ValueError:
            current_idx = 0

        if forward:
            new_idx = (current_idx + 1) % len(options)
        else:
            new_idx = (current_idx - 1) % len(options)

        new_val = options[new_idx]
        self.settings.set(key, new_val)
        # CRT: runtime-флаг держим синхронным с настройкой (баг F-07)
        if key == "crt_enabled":
            self.effects_enabled = bool(new_val)
        self.state.set_message("НАСТРОЙКА СОХРАНЕНА", "info")

    # ------------------------------------------------------------------ #
    # Звуковое сопровождение
    # ------------------------------------------------------------------ #

    @property
    def sound_manager(self) -> "SoundManager | None":
        return self._sound_manager

    @sound_manager.setter
    def sound_manager(self, value: "SoundManager") -> None:
        self._sound_manager = value

    def set_sound_enabled(self, enabled: bool) -> None:
        """Включает/выключает звуковое сопровождение."""
        self._sound_enabled = enabled
        if not enabled and self._sound_manager is not None:
            self._sound_manager.stop_all()

    def drain_events(self) -> list:
        """Возвращает и очищает буфер звуковых событий.

        Returns:
            Список событий из ядра, которые нужно обработать звуком.
        """
        events = list(self._sound_events)
        self._sound_events.clear()
        return events

    def _queue_sound_event(self, event) -> None:
        """Добавляет событие в буфер звуковых запросов."""
        if self._sound_enabled:
            self._sound_events.append(event)

    # ------------------------------------------------------------------ #
    # Оверлей подтверждения обвинения (УДАЛЁН в новой механике)
    # ------------------------------------------------------------------ #

    @property
    def typewriter_visible(self) -> str:
        if self.typewriter_text is None:
            return ""
        if self._typewriter_index >= len(self.typewriter_text):
            return self.typewriter_text
        return self.typewriter_text[:self._typewriter_index]
