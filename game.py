"""Игровой цикл «Города против робота»: уровни, жизни, обвинения, статистика.

Ядро игры НЕ печатает текст напрямую: все сообщения идут через self._output(),
а состояние экрана обновляется через self.ui (UiState). Интерфейс
(обычный консольный или curses-экранный) подписан на эти каналы.
Игровая механика от этого не меняется.
"""

import logging
import random
from dataclasses import dataclass, field
from typing import Callable, Literal, Optional

import config
from city_utils import get_first_letter, get_next_letter, normalize_city_name, get_available_letter
from robot import Robot, RobotAnswer, calculate_should_lie
from ui_state import UiState

logger = logging.getLogger(__name__)

# Длительности эффектов интерфейса (в кадрах)
FLASH_FRAMES = 15
SHAKE_FRAMES = 9
BLINK_FRAMES = 15

# Служебные команды (регистр не важен)
EXIT_COMMAND = "выход"
RESTART_COMMAND = "рестарт"
RESTART_LEVEL_COMMAND = "рестарт лвл"
AUTO_TEST_COMMAND = "тест игры"
START_COMMAND = "начать"

REPLACEMENT_MESSAGE = (
    "Доступных городов на нужную букву нет. Использована служебная замена буквы."
)


class ExitGame(Exception):
    """Исключение корректного выхода из игры из любого места ожидания ввода."""


class RestartGame(Exception):
    """Исключение для полного перезапуска игры."""


class RestartLevel(Exception):
    """Исключение для перезапуска текущего уровня."""


class AutoTest(Exception):
    """Исключение для запуска автотестирования игры."""


class StartGame(Exception):
    """Исключение для запуска игры (первого уровня)."""


@dataclass
class LevelStats:
    """Статистика одного уровня."""

    moves_used: int = 0            # успешные ходы игрока
    robot_lies: int = 0            # сколько раз робот солгал
    lies_revealed: int = 0         # игрок раскрыл ложь обвинением
    lies_missed: int = 0           # игрок пропустил ложь
    wrong_accusations: int = 0     # неверные обвинения


@dataclass
class LevelResult:
    """Итог уровня: победа / поражение / техническое завершение и статистика."""

    won: bool = False
    lost: bool = False
    technical_finish: bool = False
    stats: LevelStats = field(default_factory=LevelStats)


@dataclass
class Game:
    """Состояние всей игры и игровой цикл.

    input_fn и print_fn можно подменить (например, в тестах),
    чтобы не требовать ручного ввода.
    """

    real_cities: dict[str, str]
    fake_cities: dict[str, str]
    input_fn: Callable[[str], str] = input
    print_fn: Callable[[str], None] = print
    total_stats: LevelStats = field(default_factory=LevelStats)

    def __post_init__(self) -> None:
        seed = config.RANDOM_SEED if config.RANDOM_SEED is not None else None
        self.rng: random.Random = random.Random(seed)
        self.player_lives: int = config.PLAYER_LIVES
        self.robot_lives: int = config.LEVEL_1_ROBOT_LIVES
        self.level_config: config.LevelConfig = config.get_level_config(1)
        # Флаг «использовать только подготовленные вводы» (для тестов):
        # если очередь ввода пуста, игра завершается корректно, а не зависает.
        self.strict_inputs: bool = False
        # Экранное состояние для интерфейсов (curses / экранная консоль).
        # print_fn остаётся основным каналом вывода в обычном режиме.
        self.ui: UiState = UiState()
        # Отслеживание использованных городов для системы подсказок
        self.used_cities: set[str] = set()
        logger.info("Игра инициализирована. RANDOM_SEED=%s", config.RANDOM_SEED)
        # Флаг для вывода логирования в stdout
        self._log_enabled: bool = True

    # ==================== Канал сообщений ====================

    def _output(self, text: str) -> None:
        """Единый канал вывода: печатает текст через print_fn."""
        if text:
            self.print_fn(text)
        logger.debug("[%s] %s", "LVL%d" % self.level_config.number, text)

    def _log(self, level: str, msg: str) -> None:
        """Вывести лог-сообщение и в stdout."""
        ts = __import__('time').strftime('%H:%M:%S')
        print(f"[{ts}] {level}: {msg}", flush=True)
        logger.info(msg)

    def _log_event(self, event: str, details: Optional[str] = None) -> None:
        """Записать событие игрового цикла."""
        msg = f"[{self.level_config.number}] {event}"
        if details:
            msg += f" | {details}"
        self._log("EVENT", msg)

    def _log_input(self, prompt: str, value: Optional[str]) -> None:
        """Записать результат ввода от input_fn."""
        safe_val = repr(value[:30]) if value else "None"
        safe_prompt = repr(prompt[:40])
        logger.info("INPUT: prompt=%s → value=%s", safe_prompt, safe_val)

    def _sync_ui(self) -> None:
        """Синхронизировать экранное состояние с текущими параметрами уровня."""
        ui = self.ui
        ui.level = self.level_config.number
        ui.target_moves = self.level_config.target_moves
        ui.player_lives = max(0, self.player_lives)
        ui.max_player_lives = self.level_config.player_lives
        ui.robot_lives = max(0, self.robot_lives)
        ui.max_robot_lives = self.level_config.robot_lives

    def tell(self, text: str) -> None:
        """Единый канал вывода ядра: печатает через print_fn и обновляет UI.

        Игровая логика вызывает только этот метод; интерфейс сам решает,
        печатать ли текст в поток (обычный режим) или показывать его
        на экране как сообщение/лог (экранный режим).
        """
        self._output(text)
        self._sync_ui()
        # Значимые строки сообщения попадают в короткий лог экрана
        if text:
            ui = self.ui
            for line in text.splitlines():
                line = line.strip()
                if line and not set(line) <= {"=", " "}:
                    ui.add_log(line)

    # ==================== Ввод ====================

    def ask(self, prompt: str) -> str:
        """Запросить строку; при команде «выход» — вежливо завершить игру."""
        # Для экранного интерфейса: показываем приглашение в строке ввода.
        # Действия меню (1/2) не сбрасываем — их устанавливает wait_for_choice.
        self.ui.prompt = prompt
        if self.ui.mode != "menu":
            self.ui.actions = ()
        value = self.input_fn(prompt)
        if value is None:
            # В тестовом режиме пустая очередь означает корректный выход,
            # чтобы неверно подготовленный тест падал быстро, а не зависал.
            if self.strict_inputs:
                raise ExitGame
            return ""
        normalized = value.strip().lower()
        if normalized == RESTART_LEVEL_COMMAND:
            self.tell("Перезапуск текущего уровня.")
            raise RestartLevel
        if normalized == AUTO_TEST_COMMAND:
            self.tell("Запуск автотестирования...")
            raise AutoTest
        if normalized == EXIT_COMMAND:
            self.tell("Игра завершена.")
            raise ExitGame
        if normalized == START_COMMAND:
            # Команда "начать" обрабатывается только в show_start_screen()
            # Здесь она просто игнорируется — возвращаем как обычный ввод
            pass
        if normalized == "список" or normalized == "история":
            self.ui.show_history = not self.ui.show_history
            if self.ui.show_history:
                if self.ui.city_history:
                    history_text = "\n".join([f"  {i+1}. {city}" for i, city in enumerate(self.ui.city_history)])
                    self.tell(f"\n[ИСТОРИЯ ГОРОДОВ ({len(self.ui.city_history)})]\n{history_text}\n")
                else:
                    self.tell("\n[ИСТОРИЯ ГОРОДОВ] — пока пуста.\n")
            return ""
        return value if value is not None else ""

    # ==================== Ход игрока ====================

    def player_move(self, robot: Robot, required_letter: str) -> tuple[str, str]:
        """Запросить город у игрока до валидного ввода.

        Возвращает (нормализованное имя, отображаемое имя).
        Невалидные попытки (пусто, нет в базе, уже был, не та буква)
        не считаются ходом и не увеличивают moves_used.
        Если required_letter пустой (первый ход в уровне) — игра
        позволяет ввести ЛЮБОЙ город без ограничения по букве.
        """
        replaced = False
        # Защита от бесконечного цикла при пустой очереди ввода в тестах.
        # strict_inputs=True → очередь пуста → ExitGame (без магического лимита).
        invalid_streak = 0
        while True:
            invalid_streak += 1
            if self.strict_inputs and invalid_streak > len(self.real_cities):
                # Очередь ввода исчерпана — корректный выход
                logger.warning("strict_inputs: очередь ввода исчерпана после %d неверных попыток", invalid_streak)
                raise ExitGame

            # Первый ход в уровне — нет ограничения по букве
            actual_letter = required_letter
            if actual_letter and not actual_letter.isspace():
                actual_letter = robot.get_available_letter(actual_letter)

            if actual_letter:
                if actual_letter != required_letter:
                    # Буква заменена автоматически (только если required_letter не пустой)
                    if required_letter:
                        if not replaced:
                            self.tell(
                                f"Доступных городов на нужную букву нет. "
                                f"Использована служебная замена буквы."
                            )
                            replaced = True
                if replaced:
                    prompt = "Введите любой неиспользованный город: "
                else:
                    prompt = f'Введите город на букву "{actual_letter}": '
            else:
                # Первый ход или городов больше нет — без ограничения
                if required_letter:
                    prompt = "Введите любой неиспользованный город: "
                else:
                    prompt = "Введите любой город: "

            # Синхронизируем экранное состояние перед запросом ввода
            self.ui.mode = "input"
            self.ui.actions = ()
            self.ui.required_letter = actual_letter
            self.ui.message = prompt.rstrip(": ")
            self.ui.actions = ()
            raw = self.ask(prompt)
            if not raw.strip():
                # Краевой случай 1: пустая строка — не ход
                self.tell("Пустой ввод. Пожалуйста, назовите город.")
                continue

            key = normalize_city_name(raw)
            if key in robot.used_names:
                # Краевой случай 3: повтор города — явное сообщение
                display = self.real_cities.get(key, key)
                self.tell(f"[!] ГОРОД «{display}» уже был использован. Введите другой город:")
                continue
            display = self.real_cities.get(key)
            if display is None:
                # Краевой случай 2: города нет в базе — явное сообщение
                self.tell(f"[!] ГОРОДА «{raw.strip().capitalize()}» не существует в базе. Введите существующий город:")
                continue
            # Краевой случай 4: не та буква (не проверяем при служебной замене)
            if (
                not replaced
                and not actual_letter.isspace()
                and actual_letter
                and get_first_letter(key) != actual_letter
            ):
                self.tell(
                    f'Город должен начинаться на букву "{actual_letter}".\n'
                    "Введите город ещё раз:"
                )
                continue
            # Валидный ход — сбрасываем счётчик невалидных попыток
            invalid_streak = 0
            return key, display

    # ==================== Ответ робота ====================

    def robot_reply(
        self,
        robot: Robot,
        level_cfg: config.LevelConfig,
        stats: LevelStats,
        from_letter: str,
    ) -> Optional[RobotAnswer]:
        """Робот отвечает на ход игрока.

        Номер ответа = moves_used (после первого успешного ввода — ответ №1).
        Возвращает None, если реальных городов не осталось даже для замены
        (краевой случай 10).
        """
        response_number = stats.moves_used
        should_lie = calculate_should_lie(
            response_number=response_number,
            lie_start=level_cfg.lie_start,
            target_moves=level_cfg.target_moves,
            robot_lives_remaining=self.robot_lives,
            rng=self.rng,
        )
        answer = robot.choose_answer(from_letter, should_lie)
        if answer is None:
            return None
        if should_lie:
            stats.robot_lies += 1
        if answer.letter_replaced:
            self.tell(REPLACEMENT_MESSAGE)
        return answer

    # ==================== Замена после фейка ====================

    def provide_replacement(
        self, robot: Robot, original_letter: str
    ) -> Optional[RobotAnswer]:
        """Выдать реальную замену аннулированному фейку.

        Замена — реальный город на ту же букву, на которую робот должен
        был ответить; при её отсутствии — служебная замена. Замена не может
        быть обвинена (resolved=True). None — если городов не осталось.
        """
        answer = robot.choose_honest(original_letter)
        if answer is None:
            return None
        if answer.letter_replaced:
            self.tell(REPLACEMENT_MESSAGE)
        answer.resolved = True
        self.tell(f"Робот заменяет ответ на: {answer.display}")
        return answer

    # ==================== Обвинение ====================

    def handle_accusation(
        self,
        robot: Robot,
        answer: RobotAnswer,
        expected_letter: str,
        stats: LevelStats,
    ) -> tuple[bool, Optional[RobotAnswer]]:
        """Обработать обвинение текущего ответа робота.

        Возвращает (уровень_окончен, замена_или_None).
        """
        if answer.is_fake:
            # Верное обвинение: робот теряет жизнь, фейк аннулируется
            self.robot_lives -= 1
            stats.lies_revealed += 1
            self.ui.robot_state = "lie_exposed"
            self.ui.trigger_flash(self.ui.GOOD_FLASH, FLASH_FRAMES)
            self.tell(
                "Вы обвинили робота во лжи.\n"
                "Робот ответил выдуманным городом.\n"
                f"Робот теряет одну жизнь. Жизни робота: {self.robot_lives}"
            )
            robot.unuse(answer.normalized)
            # После верного обвинения фейк аннулируется; если жизни робота ещё есть —
            # обязательна реальная замена. Если жизней робота не осталось, уровень пройден,
            # но игру нельзя продолжать от аннулированного города — тоже выдаём замену,
            # чтобы игровой цикл не «завис» на снятом фейке (замена не обвиняема).
            replacement = self.provide_replacement(robot, expected_letter)
            if self.robot_lives <= 0:
                return True, None
            if replacement is None:
                return True, None
            return False, replacement
        # Неверное обвинение: игрок теряет жизнь, текущий город остаётся в игре
        self.player_lives -= 1
        stats.wrong_accusations += 1
        answer.resolved = True  # дважды обвинить один и тот же ответ нельзя
        self.ui.robot_state = "player_error"
        self.ui.trigger_flash(self.ui.BAD_FLASH, FLASH_FRAMES)
        self.ui.trigger_shake(SHAKE_FRAMES)
        self.ui.trigger_life_blink(BLINK_FRAMES)
        self.tell(
            "Вы обвинили робота во лжи.\n"
            "Робот ответил настоящим городом.\n"
            f"Вы теряете одну жизнь. Жизни игрока: {self.player_lives}"
        )
        if self.player_lives <= 0:
            return True, None
        return False, None

    # ==================== Пропуск лжи ====================

    def handle_accept(
        self,
        robot: Robot,
        answer: RobotAnswer,
        expected_letter: str,
        stats: LevelStats,
    ) -> tuple[bool, Optional[RobotAnswer]]:
        """Игрок выбрал «принять». Если ответ был фейком — это пропуск лжи.

        Возвращает (уровень_окончен, замена_или_None).
        """
        if not answer.is_fake or answer.resolved:
            # Робот сказал правду (или это неснимаемая замена) — ничего не происходит
            return False, None
        self.player_lives -= 1
        stats.lies_missed += 1
        answer.resolved = True  # после сообщения о пропуске обвинить нельзя
        self.tell(
            "Вы решили продолжить игру.\n"
            f"Робот соврал: {answer.display} не существует.\n"
            f"Вы теряете одну жизнь. Жизни игрока: {self.player_lives}"
        )
        if self.player_lives <= 0:
            return True, None
        robot.unuse(answer.normalized)  # фейк аннулирован
        replacement = self.provide_replacement(robot, expected_letter)
        if replacement is None:
            return True, None
        return False, replacement

    # ==================== Меню ====================

    def wait_for_choice(self, stats: Optional[LevelStats] = None) -> str:
        """Меню после ответа робота: принять (1) или обвинить (2)."""
        # Флаг фазы и доступные действия для экранных интерфейсов
        self.ui.mode = "menu"
        if stats is not None:
            self.ui.moves_used = stats.moves_used
        self.ui.actions = (
            "1 — принять и ввести следующий город",
            "2 — обвинить робота во лжи",
        )
        self.tell("")
        self.tell("Что делать?")
        self.tell("1 — принять и ввести следующий город")
        self.tell("2 — обвинить робота во лжи")
        while True:
            raw = self.ask("Выберите действие (1 или 2): ").strip()
            if raw == "1":
                return "accept"
            if raw == "2":
                return "accuse"
            # Краевой случай 9: неверное действие не наказывает
            self.tell("Неверный выбор. Пожалуйста, выберите 1 или 2.")

    # ==================== Статистика ====================

    def format_stat(self, stats: LevelStats) -> list[str]:
        """Строки краткой статистики уровня (для вывода и тестов)."""
        return [
            f"Ходов: {stats.moves_used}",
            f"Раскрыто лжи: {stats.lies_revealed}",
            f"Пропущено лжи: {stats.lies_missed}",
            f"Неверных обвинений: {stats.wrong_accusations}",
            f"Осталось жизней игрока: {max(0, self.player_lives)}",
        ]

    def print_stat(self, stats: LevelStats, title: str) -> None:
        """Показать статистику уровня с заголовком."""
        self.tell(f"\nУровень {self.level_config.number} {title}.")
        for line in self.format_stat(stats):
            self.tell(line)

    # ==================== Один уровень ====================

    def play_level(self, level_number: int) -> LevelResult:
        """Пройти один уровень целиком.

        Игровой цикл из ТЗ: ввод города -> проверка -> ответ робота ->
        меню (принять/обвинить) -> повтор, пока уровень не пройден/проигран.
        """
        level_cfg = config.get_level_config(level_number)
        self.level_config = level_cfg
        # Перед уровнем жизни восстанавливаются, использованные города очищаются
        self.player_lives = level_cfg.player_lives
        self.robot_lives = level_cfg.robot_lives
        # Очищаем отслеживание городов для нового уровня
        self.used_cities.clear()
        stats = LevelStats()
        robot = Robot(
            real_cities=self.real_cities,
            fake_cities=self.fake_cities,
            rng=self.rng,
        )

        # Сброс экранного состояния: новый уровень — чистый короткий лог
        ui = self.ui
        ui.level = level_number
        ui.target_moves = level_cfg.target_moves
        ui.player_lives = self.player_lives
        ui.max_player_lives = level_cfg.player_lives
        ui.robot_lives = self.robot_lives
        ui.max_robot_lives = level_cfg.robot_lives
        ui.moves_used = 0
        ui.last_player_city = ""
        ui.robot_answer = ""
        ui.required_letter = ""
        ui.log.clear()
        ui.message = f"Уровень {level_number}. Назовите любой российский город."
        ui.actions = ()
        ui.robot_state = "idle"
        ui.flash_timer = 0
        ui.shake_timer = 0
        ui.life_blink_timer = 0
        ui.life_blink_active = False

        self.tell("")
        self.tell("=" * 40)
        self.tell(f"Уровень {level_number}")
        self.tell(f"Целевое число вводов: {level_cfg.target_moves}")
        self.tell(f"Жизни робота: {self.robot_lives}")
        self.tell(f"Жизни игрока: {self.player_lives}")
        if level_number == 1:
            self.tell("")
            self.tell("Обучение.")
        self.tell("(Команды «выход», «рестарт», «рестарт лвл», «тест игры» доступны в любом месте ввода.)")

        required_letter = ""  # первый ход — без ограничения буквы
        finished: Optional[str] = None  # "won" | "lost" | "technical"

        while finished is None:
            city_key, city_display = self.player_move(robot, required_letter)
            robot.mark_used(city_key)
            self.used_cities.add(city_key)
            stats.moves_used += 1
            self.ui.last_player_city = city_display
            self.ui.moves_used = stats.moves_used
            # Добавляем в историю городов (макс 100)
            if len(self.ui.city_history) >= 100:
                self.ui.city_history.pop(0)
            self.ui.city_history.append(city_display)
            self.ui.show_history = False
            self.tell(f"Вы: {city_display}")

            # Буква, на которую должен ответить робот
            expected_letter = get_next_letter(city_key)
            if not expected_letter:
                # Краевой случай: букву правила получить невозможно — служебная замена
                self.tell(
                    "Не удалось определить букву правила — "
                    "использована служебная замена буквы."
                )

            answer = self.robot_reply(robot, level_cfg, stats, expected_letter)
            if answer is None:
                self.tell(
                    "Доступных реальных городов больше не осталось. "
                    "Уровень завершён техническим сообщением."
                )
                finished = "technical"
                break

            # Получаем букву, которую фактически использовал робот
            actual_letter = get_first_letter(answer.normalized)
            self.ui.robot_answer = answer.display
            self.ui.required_letter = actual_letter
            self.ui.robot_state = "answered"
            self.tell(f"Робот: {answer.display}")
            # Добавляем ответ робота в историю
            if len(self.ui.city_history) >= 100:
                self.ui.city_history.pop(0)
            self.ui.city_history.append(answer.display)

            choice = self.wait_for_choice(stats)
            if choice == "accuse":
                over, replacement = self.handle_accusation(
                    robot, answer, actual_letter, stats
                )
                if over:
                    finished = "won" if self.robot_lives <= 0 else "lost"
                    break
                next_city = replacement if replacement is not None else answer
            else:  # accept
                over, replacement = self.handle_accept(
                    robot, answer, actual_letter, stats
                )
                if over:
                    finished = "lost" if self.player_lives <= 0 else "won"
                    break
                next_city = replacement if replacement is not None else answer

            # Защита от None: если replacement и answer оба None (краевой случай)
            if next_city is None:
                logger.warning("next_city is None после обработки обвинения/приёма — техническое завершение")
                finished = "technical"
                break

            # Требуемая буква следующего хода игрока — от последнего активного города
            required_letter = get_next_letter(next_city.normalized)

        if finished == "won":
            self.print_stat(stats, "пройден")
            return LevelResult(True, False, False, stats)
        if finished == "lost":
            self.tell("\nУровень проигран.")
            self.print_stat(stats, "проигран")
            return LevelResult(False, True, False, stats)
        # Техническое завершение: засчитываем победу, если робот уже без жизней
        won = self.robot_lives <= 0
        self.print_stat(stats, "пройден" if won else "завершён")
        return LevelResult(won, not won, True, stats)

    # ==================== Главный цикл игры ====================

    def show_start_screen(self) -> None:
        """Показать экран приветствия с правилами и командой «начать»."""
        self.ui.mode = "start"
        self.tell("")
        self.tell("=" * 50)
        self.tell("       ГОРОДА ПРОТИВ РОБОТА")
        self.tell("=" * 50)
        self.tell("")
        self.tell("ПРАВИЛА ИГРЫ:")
        self.tell("• Вы и робот по очереди называете российские города")
        self.tell("• Каждый следующий город должен начинаться на")
        self.tell("  последнюю букву предыдущего города")
        self.tell("• Робот иногда отвечает выдуманными городами")
        self.tell("• Ваша задача — раскрыть ложь и обвинить робота!")
        self.tell("• Если робот соврал, а вы не заметили — теряете жизнь")
        self.tell("• Если ошибочно обвинили честного робота — теряете жизнь")
        self.tell("")
        self.tell("Уровней: 10")
        self.tell("Жизни игрока: 3 на каждый уровень")
        self.tell("Жизни робота: 1 (уровень 1), 3 (уровни 2-10)")
        self.tell("")
        self.tell("КОМАНДЫ:")
        self.tell("• «начать» — начать игру")
        self.tell("• «рестарт» — начать игру заново")
        self.tell("• «рестарт лвл» — перезапустить текущий уровень")
        self.tell("• «тест игры» — автоматическое тестирование")
        self.tell("• «выход» — завершить игру")
        self.tell("")
        self.tell("=" * 50)
        self.ui.actions = ("Начать игру", "Введите «начать» для старта")

        # Ждём ввода "начать"
        while True:
            raw = self.ask("Введите «начать» для старта: ")
            if raw.strip().lower() == START_COMMAND:
                self.ui.mode = "playing_input"
                self.ui.message = "Уровень 1. Назовите любой российский город."
                # Помощник для игрока
                self.tell("Игра началась! Первый ход — назовите любой российский город.")
                self.tell("(Город на последнюю букву предыдущего. Первый ход — любой.)")
                # Помечаем что старт показан
                self._start_done = True
                return

    def run(self) -> None:
        """Полная игра: уровни 1..TOTAL_LEVELS с переходами и финалом."""
        # Показываем экран приветствия (если не пропущен)
        if not getattr(self, '_start_done', False):
            self.show_start_screen()

        level = 1
        while level <= config.TOTAL_LEVELS:
            try:
                result = self.play_level(level)
            except RestartLevel:
                # Перезапуск текущего уровня — просто продолжаем цикл
                continue
            # Накопление общей статистики
            self.total_stats.moves_used += result.stats.moves_used
            self.total_stats.robot_lies += result.stats.robot_lies
            self.total_stats.lies_revealed += result.stats.lies_revealed
            self.total_stats.lies_missed += result.stats.lies_missed
            self.total_stats.wrong_accusations += result.stats.wrong_accusations

            if result.won:
                if level == config.TOTAL_LEVELS:
                    self.print_final()
                    return
                self.ui.mode = "pause"
                self.ui.actions = ()
                self.ui.prompt = ""
                self.ask("\nНажмите Enter для перехода к следующему уровню: ")
                level += 1
                continue

            # Поражение или техническое завершение
            self.ui.mode = "menu"
            self.ui.actions = ("1 — перезапустить уровень", "2 — выйти из игры")
            choice = self.ask("\n1 — перезапустить уровень, 2 — выйти из игры: ").strip()
            if choice == "1":
                continue  # тот же уровень сначала
            self.tell("Игра завершена.")
            return

    def print_final(self) -> None:
        """Финальное сообщение после прохождения 10-го уровня."""
        self.tell("\nПоздравляем!")
        self.tell("Вы прошли все уровни.")
        self.tell("\nОбщая итоговая статистика:")
        self.tell(f"Ходов за игру: {self.total_stats.moves_used}")
        self.tell(f"Робот солгал: {self.total_stats.robot_lies} раз(а)")
        self.tell(f"Раскрыто лжи: {self.total_stats.lies_revealed}")
        self.tell(f"Пропущено лжи: {self.total_stats.lies_missed}")
        self.tell(f"Неверных обвинений: {self.total_stats.wrong_accusations}")
        self.tell("\nИгра завершена.")
