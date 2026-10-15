"""Игровой цикл «Города против робота»: уровни, жизни, обвинения, статистика."""

import random
from dataclasses import dataclass, field
from typing import Callable, Optional

import config
from city_utils import get_first_letter, get_next_letter, normalize_city_name
from robot import Robot, RobotAnswer, calculate_should_lie

# Служебная команда выхода (регистр не важен)
EXIT_COMMAND = "выход"

REPLACEMENT_MESSAGE = (
    "Доступных городов на нужную букву нет. Использована служебная замена буквы."
)


class ExitGame(Exception):
    """Исключение корректного выхода из игры из любого места ожидания ввода."""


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
        self.rng: random.Random = random.Random(config.RANDOM_SEED)
        self.player_lives: int = config.PLAYER_LIVES
        self.robot_lives: int = config.LEVEL_1_ROBOT_LIVES
        self.level_config: config.LevelConfig = config.get_level_config(1)
        # Флаг «использовать только подготовленные вводы» (для тестов):
        # если очередь ввода пуста, игра завершается корректно, а не зависает.
        self.strict_inputs: bool = False

    # ==================== Ввод ====================

    def ask(self, prompt: str) -> str:
        """Запросить строку; при команде «выход» — вежливо завершить игру."""
        value = self.input_fn(prompt)
        if value is None:
            # В тестовом режиме пустая очередь означает корректный выход,
            # чтобы неверно подготовленный тест падал быстро, а не зависал.
            if self.strict_inputs:
                raise ExitGame
            return ""
        if value.strip().lower() == EXIT_COMMAND:
            self.print_fn("Игра завершена.")
            raise ExitGame
        return value if value is not None else ""

    # ==================== Ход игрока ====================

    def player_move(self, robot: Robot, required_letter: str) -> tuple[str, str]:
        """Запросить город у игрока до валидного ввода.

        Возвращает (нормализованное имя, отображаемое имя).
        Невалидные попытки (пусто, нет в базе, уже был, не та буква)
        не считаются ходом и не увеличивают moves_used.
        Если на нужную букву нет доступных городов — разрешается любой
        неиспользованный город (служебная замена, краевой случай 5).
        """
        replaced = False
        # Защита от бесконечного цикла при пустой очереди ввода в тестах:
        # если допущено N подряд невалидных попыток, прекращаем ход исключением.
        invalid_streak = 0
        max_invalid = 1000
        while True:
            invalid_streak += 1
            if invalid_streak > max_invalid:
                raise ExitGame
            has_letter_option = bool(required_letter) and bool(
                robot.available_real(required_letter)
            )
            if required_letter and not has_letter_option:
                if not replaced:
                    self.print_fn(REPLACEMENT_MESSAGE)
                    replaced = True
                prompt = "Введите любой неиспользованный город: "
            elif required_letter:
                prompt = f'Введите город на букву "{required_letter}": '
            else:
                prompt = "Введите город: "

            raw = self.ask(prompt)
            if not raw.strip():
                # Краевой случай 1: пустая строка — не ход
                self.print_fn("Пустой ввод. Пожалуйста, назовите город.")
                continue

            key = normalize_city_name(raw)
            if key in robot.used_names:
                # Краевой случай 3: повтор города
                self.print_fn("Этот город уже использовался.\nВведите другой город:")
                continue
            display = self.real_cities.get(key)
            if display is None:
                # Краевой случай 2: города нет в базе
                self.print_fn("Такого города нет в базе.\nВведите город ещё раз:")
                continue
            # Краевой случай 4: не та буква (проверка актуальна без служебной замены)
            if (
                not replaced
                and required_letter
                and get_first_letter(key) != required_letter
            ):
                self.print_fn(
                    f'Город должен начинаться на букву "{required_letter}".\n'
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
            self.print_fn(REPLACEMENT_MESSAGE)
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
            self.print_fn(REPLACEMENT_MESSAGE)
        answer.resolved = True
        self.print_fn(f"Робот заменяет ответ на: {answer.display}")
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
            self.print_fn(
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
        self.print_fn(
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
        self.print_fn(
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

    def wait_for_choice(self) -> str:
        """Меню после ответа робота: принять (1) или обвинить (2)."""
        self.print_fn("")
        self.print_fn("Что делать?")
        self.print_fn("1 — принять и ввести следующий город")
        self.print_fn("2 — обвинить робота во лжи")
        while True:
            raw = self.ask("Выберите действие (1 или 2): ").strip()
            if raw == "1":
                return "accept"
            if raw == "2":
                return "accuse"
            # Краевой случай 9: неверное действие не наказывает
            self.print_fn("Неверный выбор. Пожалуйста, выберите 1 или 2.")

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
        self.print_fn(f"\nУровень {self.level_config.number} {title}.")
        for line in self.format_stat(stats):
            self.print_fn(line)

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
        stats = LevelStats()
        robot = Robot(
            real_cities=self.real_cities,
            fake_cities=self.fake_cities,
            rng=self.rng,
        )

        self.print_fn("")
        self.print_fn("=" * 40)
        self.print_fn(f"Уровень {level_number}")
        self.print_fn(f"Целевое число вводов: {level_cfg.target_moves}")
        self.print_fn(f"Жизни робота: {self.robot_lives}")
        self.print_fn(f"Жизни игрока: {self.player_lives}")
        if level_number == 1:
            self.print_fn("")
            self.print_fn("Обучение.")
            self.print_fn("Первые три ответа робота будут честными.")
            self.print_fn("Начиная с 4-го ответа он может солгать.")
            self.print_fn("Если вы не заметите ложь, вы потеряете жизнь.")
        self.print_fn("(Команда «выход» доступна в любом месте ввода.)")

        required_letter = ""  # первый ход — без ограничения буквы
        finished: Optional[str] = None  # "won" | "lost" | "technical"

        while finished is None:
            city_key, city_display = self.player_move(robot, required_letter)
            robot.mark_used(city_key)
            stats.moves_used += 1
            self.print_fn(f"Вы: {city_display}")

            # Буква, на которую должен ответить робот
            expected_letter = get_next_letter(city_key)
            if not expected_letter:
                # Краевой случай: букву правила получить невозможно — служебная замена
                self.print_fn(
                    "Не удалось определить букву правила — "
                    "использована служебная замена буквы."
                )

            answer = self.robot_reply(robot, level_cfg, stats, expected_letter)
            if answer is None:
                self.print_fn(
                    "Доступных реальных городов больше не осталось. "
                    "Уровень завершён техническим сообщением."
                )
                finished = "technical"
                break
            self.print_fn(f"Робот: {answer.display}")

            choice = self.wait_for_choice()
            if choice == "accuse":
                over, replacement = self.handle_accusation(
                    robot, answer, expected_letter, stats
                )
                if over:
                    finished = "won" if self.robot_lives <= 0 else "lost"
                    break
                next_city = replacement if replacement is not None else answer
            else:  # accept
                over, replacement = self.handle_accept(
                    robot, answer, expected_letter, stats
                )
                if over:
                    finished = "lost" if self.player_lives <= 0 else "won"
                    break
                next_city = replacement if replacement is not None else answer

            # Требуемая буква следующего хода игрока — от последнего активного города
            required_letter = get_next_letter(next_city.normalized)

        if finished == "won":
            self.print_stat(stats, "пройден")
            return LevelResult(True, False, False, stats)
        if finished == "lost":
            self.print_fn("\nУровень проигран.")
            self.print_stat(stats, "проигран")
            return LevelResult(False, True, False, stats)
        # Техническое завершение: засчитываем победу, если робот уже без жизней
        won = self.robot_lives <= 0
        self.print_stat(stats, "пройден" if won else "завершён")
        return LevelResult(won, not won, True, stats)

    # ==================== Главный цикл игры ====================

    def run(self) -> None:
        """Полная игра: уровни 1..TOTAL_LEVELS с переходами и финалом."""
        level = 1
        while level <= config.TOTAL_LEVELS:
            result = self.play_level(level)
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
                self.ask("\nНажмите Enter для перехода к следующему уровню: ")
                level += 1
                continue

            # Поражение или техническое завершение
            choice = self.ask("\n1 — перезапустить уровень, 2 — выйти из игры: ").strip()
            if choice == "1":
                continue  # тот же уровень сначала
            self.print_fn("Игра завершена.")
            return

    def print_final(self) -> None:
        """Финальное сообщение после прохождения 10-го уровня."""
        self.print_fn("\nПоздравляем!")
        self.print_fn("Вы прошли все уровни.")
        self.print_fn("\nОбщая итоговая статистика:")
        self.print_fn(f"Ходов за игру: {self.total_stats.moves_used}")
        self.print_fn(f"Робот солгал: {self.total_stats.robot_lies} раз(а)")
        self.print_fn(f"Раскрыто лжи: {self.total_stats.lies_revealed}")
        self.print_fn(f"Пропущено лжи: {self.total_stats.lies_missed}")
        self.print_fn(f"Неверных обвинений: {self.total_stats.wrong_accusations}")
        self.print_fn("\nИгра завершена.")
