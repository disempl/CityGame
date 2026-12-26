"""Игровое ядро игры «Города против робота».

Game — неблокирующий контроллер, принимающий действия извне
и возвращающий события + обновлённое состояние.
Не зависит от pygame, input(), print().
"""

import random
import copy
from typing import Optional

from .city_utils import normalize_city_name, get_first_letter, get_next_letter
from .database import CityDatabase
from .levels import LevelConfig
from .robot import Robot, RobotAnswer
from .game_state import (
    GameState,
    LEVEL_START,
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
    GAME_FINISHED,
    MSG_INFO,
    MSG_ERROR,
    MSG_WARNING,
    MSG_SUCCESS,
    MSG_HINT,
)
from .events import (
    LevelStarted,
    CityAccepted,
    CityRejected,
    RobotAnswered,
    ChoiceRequired,
    ChoiceResolved,
    HintUsed,
    HintUnavailable,
    PlayerLostLife,
    RobotLostLife,
    LieExposed,
    LieMissed,
    WrongAccusation,
    LevelWon,
    LevelLost,
    GameFinished,
    ArchiveExhausted,
)


class Game:
    """Неблокирующее игровое ядро.

    Пример использования:
        db = CityDatabase()
        game = Game(db, random_seed=42)
        events = game.start_level(1)
        events = game.submit_city("москва")
        state = game.snapshot()
    """

    def __init__(
        self,
        database: CityDatabase,
        random_seed: Optional[int] = None,
    ):
        """Инициализация игрового ядра.

        Args:
            database: База данных городов.
            random_seed: Сид для детерминированного рандома.
        """
        self.database = database
        self.rng = random.Random(random_seed)
        self.robot = Robot(database, self.rng)

        self.state = GameState()
        self.used_names: set[str] = set()
        self.current_level_config: Optional[LevelConfig] = None
        self.pending_robot_answer: Optional[RobotAnswer] = None

    # ------------------------------------------------------------------ #
    # start_level
    # ------------------------------------------------------------------ #

    def start_level(self, level_number: int) -> list:
        """Запускает новый уровень.

        Args:
            level_number: Номер уровня (1-10).

        Returns:
            Список событий.
        """
        level_cfg = LevelConfig(level_number)
        self.current_level_config = level_cfg

        self.state.level = level_number
        self.state.target_moves = level_cfg.target_moves
        self.state.moves_used = 0
        self.state.player_lives = level_cfg.player_lives
        self.state.robot_lives = level_cfg.robot_lives
        self.state.hints_remaining = level_cfg.hints_per_level
        self.state.last_hint = None
        self.state.required_letter = None
        self.state.last_player_city = ""
        self.state.last_robot_answer = ""
        self.state.log = []
        self.state.robot_status = "idle"
        self.state.message = "ВВЕДИТЕ ПЕРВЫЙ ГОРОД"
        self.state.message_type = MSG_INFO
        self.state.available_actions = ["ВВЕСТИ ГОРОД", "ПОДСКАЗКА"]
        self.state.selected_action_index = 0

        self.used_names.clear()
        self.pending_robot_answer = None
        self.state.phase = PLAYER_INPUT

        return [
            LevelStarted(
                level_number=level_number,
                target_moves=level_cfg.target_moves,
                player_lives=level_cfg.player_lives,
                robot_lives=level_cfg.robot_lives,
                hints_remaining=level_cfg.hints_per_level,
                message="ВВЕДИТЕ ПЕРВЫЙ ГОРОД",
            )
        ]

    # ------------------------------------------------------------------ #
    # submit_city
    # ------------------------------------------------------------------ #

    def submit_city(self, raw_city: str) -> list:
        """Отправляет город от игрока.

        Допустимо только если phase == PLAYER_INPUT.

        Args:
            raw_city: Исходное название города от игрока.

        Returns:
            Список событий.
        """
        if self.state.phase != PLAYER_INPUT:
            return [
                CityRejected(
                    reason="wrong_phase",
                    message="СЕЙЧАС НЕЛЬЗЯ ВВЕСТИ ГОРОД",
                )
            ]

        city = normalize_city_name(raw_city)

        # 1. Пустой ввод
        if not city:
            self.state.set_message("ВВЕДИТЕ ГОРОД", MSG_ERROR)
            return [CityRejected(reason="empty", message="ВВЕДИТЕ ГОРОД")]

        # 2. Не реальный город
        if not self.database.is_real_city(city):
            self.state.set_message(
                "ТАКОГО ГОРОДА НЕТ В БАЗЕ",
                MSG_ERROR,
            )
            return [
                CityRejected(
                    reason="not_real",
                    message="ТАКОГО ГОРОДА НЕТ В БАЗЕ",
                )
            ]

        # 3. Уже использован
        if city in self.used_names:
            self.state.set_message(
                "ЭТОТ ГОРОД УЖЕ ИСПОЛЬЗОВАЛСЯ",
                MSG_ERROR,
            )
            return [
                CityRejected(
                    reason="already_used",
                    message="ЭТОТ ГОРОД УЖЕ ИСПОЛЬЗОВАЛСЯ",
                )
            ]

        # 4. Не та буква
        if self.state.required_letter is not None:
            first = get_first_letter(city)
            if first != self.state.required_letter.lower():
                self.state.set_message(
                    f"ГОРОД ДОЛЖЕН НАЧИНАТЬСЯ НА БУКВУ "
                    f"{self.state.required_letter.upper()}",
                    MSG_ERROR,
                )
                return [
                    CityRejected(
                        reason="wrong_letter",
                        message=f"ГОРОД ДОЛЖЕН НАЧИНАТЬСЯ НА БУКВУ "
                                f"{self.state.required_letter.upper()}",
                    )
                ]

        # 5. Принять город
        display = self.database.get_display_name(city)
        self.used_names.add(city)
        self.state.last_player_city = display
        self.state.moves_used += 1
        self.state.add_log(f"> ВЫ: {display}")

        events = [
            CityAccepted(
                city_display=display,
                normalized_name=city,
                moves_used=self.state.moves_used,
                required_letter=self.state.required_letter,
            )
        ]

        # 6. Робот отвечает
        required_letter = get_next_letter(city)
        response_number = self.state.moves_used

        should_lie = self.current_level_config.should_lie(
            response_number,
            self.state.robot_lives,
            self.rng,
        )

        answer = self.robot.choose_answer(
            required_letter,
            should_lie,
            self.used_names,
        )

        if answer is None:
            # Архив исчерпан
            self.state.phase = LEVEL_WON
            self.state.set_message("АРХИВ ИСТОЩЁН", MSG_WARNING)
            self.state.available_actions = ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
            return [
                ArchiveExhausted(
                    level_number=self.state.level,
                    message="АРХИВ ИСТОЩЁН",
                ),
                LevelWon(
                    level_number=self.state.level,
                    message="АРХИВ ИСТОЩЁН",
                ),
            ]

        self.used_names.add(answer.normalized_name)
        self.state.last_robot_answer = answer.display_name
        self.pending_robot_answer = answer
        self.state.required_letter = get_next_letter(answer.display_name)
        self.state.robot_status = "answered"
        # LEGACY (ADR-0001): старый поток «принять/обвинить» — UI не
        # использует фазу ROBOT_ANSWERED: контроллер перезаписывает её
        # в PLAYER_INPUT, обвинение идёт по «1» в любой момент. Ветки
        # оставлены для тестов и временного гейта accuse_robot;
        # не «оживлять» в UI без новой карточки.
        self.state.phase = ROBOT_ANSWERED
        self.state.message = "ВЫБЕРИТЕ ДЕЙСТВИЕ"
        self.state.message_type = MSG_INFO
        self.state.available_actions = ["ПРИНЯТЬ ОТВЕТ", "ОБВИНИТЬ РОБОТА"]

        self.state.add_log(f"> РОБОТ: {answer.display_name}")

        events.append(
            RobotAnswered(
                display_name=answer.display_name,
                normalized_name=answer.normalized_name,
                is_fake=answer.is_fake,
                required_letter=self.state.required_letter,
            )
        )
        events.append(
            ChoiceRequired(
                robot_display_name=answer.display_name,
                robot_is_fake=answer.is_fake,
            )
        )

        return events

    # ------------------------------------------------------------------ #
    # accuse_robot
    # ------------------------------------------------------------------ #

    def accuse_robot(self) -> list:
        """Обвиняет робота в лжи.

        Допустимо только если phase == ROBOT_ANSWERED.
        """
        if self.state.phase != ROBOT_ANSWERED:
            return [
                CityRejected(
                    reason="wrong_phase",
                    message="СЕЙЧАС НЕЛЬЗЯ ОБВИНИТЬ РОБОТА",
                )
            ]

        if self.pending_robot_answer is None:
            return [
                CityRejected(
                    reason="no_pending",
                    message="РОБОТ ЕЩЁ НЕ ОТВЕТИЛ",
                )
            ]

        answer = self.pending_robot_answer

        # Ответ уже разрешён (неверное обвинение или раскрытие лжи):
        # повторные обвинения не должны съеать жизни (баг F-02).
        if answer.resolved:
            return [
                CityRejected(
                    reason="already_resolved",
                    message="ОБВИНЕНИЕ УЖЕ РАЗРЕШЕНО",
                )
            ]

        if answer.is_fake:
            # Правильное обвинение
            answer.resolved = True
            self.state.robot_lives -= 1
            self.state.robot_status = "caught"
            self.state.set_message("ЛОЖЬ РАСКРЫТА", MSG_SUCCESS)
            self.state.add_log("> ЛОЖЬ РАСКРЫТА")

            events = [
                LieExposed(
                    lie_display_name=answer.display_name,
                    message="ЛОЖЬ РАСКРЫТА",
                ),
                RobotLostLife(
                    lives_remaining=self.state.robot_lives,
                    message=f"РОБОТ ПОТЕРЯЛ ЖИЗНЬ. ОСТАЛОСЬ: "
                            f"{self.state.robot_lives}",
                ),
            ]

            # Удалить фейк из used_names
            self.used_names.discard(answer.normalized_name)

            if self.state.robot_lives <= 0:
                # Уровень побеждён
                self.state.phase = LEVEL_WON
                self.state.available_actions = ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
                events.append(
                    LevelWon(
                        level_number=self.state.level,
                        message="РОБОТ ПОВЕРЖЕН",
                    )
                )
                return events

            # Выдать замену
            replacement_letter = get_next_letter(
                self.state.last_player_city
            )
            replacement = self.robot.choose_answer(
                replacement_letter,
                should_lie=False,
                used_names=self.used_names,
            )

            if replacement is None:
                self.state.phase = LEVEL_WON
                self.state.set_message("АРХИВ ИСТОЩЁН", MSG_WARNING)
                self.state.available_actions = ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
                events.append(
                    ArchiveExhausted(
                        level_number=self.state.level,
                        message="АРХИВ ИСТОЩЁН",
                    ),
                    LevelWon(
                        level_number=self.state.level,
                        message="АРХИВ ИСТОЩЁН",
                    ),
                )
                return events

            self.used_names.add(replacement.normalized_name)
            self.state.last_robot_answer = replacement.display_name
            self.state.required_letter = get_next_letter(
                replacement.display_name
            )
            self.pending_robot_answer = replacement
            self.state.phase = PLAYER_INPUT
            self.state.message = (
                f"ВВЕДИТЕ ГОРОД НА БУКВУ "
                f"{self.state.required_letter.upper()}"
            )
            self.state.message_type = MSG_INFO
            self.state.available_actions = ["ВВЕСТИ ГОРОД", "ПОДСКАЗКА"]
            self.state.robot_status = "answered"

            self.state.add_log(f"> РОБОТ: {replacement.display_name}")

            events.append(
                RobotAnswered(
                    display_name=replacement.display_name,
                    normalized_name=replacement.normalized_name,
                    is_fake=False,
                    required_letter=self.state.required_letter,
                )
            )
            events.append(
                ChoiceRequired(
                    robot_display_name=replacement.display_name,
                    robot_is_fake=False,
                )
            )
            return events

        else:
            # Неправильное обвинение
            self.state.player_lives -= 1
            self.state.robot_status = "player_error"
            self.state.set_message(
                "ОБВИНЕНИЕ НЕ ПОДТВЕРДИЛОСЬ", MSG_ERROR
            )
            self.state.add_log("> ОБВИНЕНИЕ НЕ ПОДТВЕРДИЛОСЬ")

            events = [
                WrongAccusation(
                    message="ОБВИНЕНИЕ НЕ ПОДТВЕРДИЛОСЬ",
                ),
                PlayerLostLife(
                    lives_remaining=self.state.player_lives,
                    message=f"ИГРОК ПОТЕРЯЛ ЖИЗНЬ. ОСТАЛОСЬ: "
                            f"{self.state.player_lives}",
                ),
            ]

            self.pending_robot_answer.resolved = True

            if self.state.player_lives <= 0:
                self.state.phase = LEVEL_LOST
                self.state.available_actions = [
                    "ПОВТОРИТЬ УРОВЕНЬ",
                    "ВЫЙТИ",
                ]
                events.append(
                    LevelLost(
                        level_number=self.state.level,
                        message="ИГРОК ПОРАЖЁН",
                    )
                )
                return events

            self.state.phase = PLAYER_INPUT
            self.state.message = (
                f"ВВЕДИТЕ ГОРОД НА БУКВУ "
                f"{self.state.required_letter.upper()}"
            )
            self.state.message_type = MSG_INFO
            self.state.available_actions = ["ВВЕСТИ ГОРОД", "ПОДСКАЗКА"]
            return events

    # ------------------------------------------------------------------ #
    # accept_robot_answer
    # ------------------------------------------------------------------ #

    # LEGACY (ADR-0001): из UI недостижим — штраф за пропущенную ложь
    # (LieMissed) в новой механике не применяется: игрок обвиняет по
    # «1» в любой момент, пока pending_robot_answer не разрешён.
    # Оставлено для тестов ядра; не подключать к контроллеру.
    def accept_robot_answer(self) -> list:
        """Принимает ответ робота.

        Допустимо только если phase == ROBOT_ANSWERED.
        """
        if self.state.phase != ROBOT_ANSWERED:
            return [
                CityRejected(
                    reason="wrong_phase",
                    message="СЕЙЧАС НЕЛЬЗЯ ПРИНЯТЬ ОТВЕТ",
                )
            ]

        if self.pending_robot_answer is None:
            return [
                CityRejected(
                    reason="no_pending",
                    message="РОБОТ ЕЩЁ НЕ ОТВЕТИЛ",
                )
            ]

        answer = self.pending_robot_answer

        if answer.is_fake and not answer.resolved:
            # Игрок пропустил ложь
            self.state.player_lives -= 1
            self.state.set_message(
                f"РОБОТ СОВРАЛ: {self.state.last_robot_answer}",
                MSG_WARNING,
            )
            self.state.add_log("> ПРОПУЩЕНА ЛОЖЬ")

            answer.resolved = True

            events = [
                LieMissed(
                    lie_display_name=answer.display_name,
                    message="ПРОПУЩЕНА ЛОЖЬ",
                ),
                PlayerLostLife(
                    lives_remaining=self.state.player_lives,
                    message=f"ИГРОК ПОТЕРЯЛ ЖИЗНЬ. ОСТАЛОСЬ: "
                            f"{self.state.player_lives}",
                ),
            ]

            # Удалить фейк из used_names
            self.used_names.discard(answer.normalized_name)

            if self.state.player_lives <= 0:
                self.state.phase = LEVEL_LOST
                self.state.available_actions = [
                    "ПОВТОРИТЬ УРОВЕНЬ",
                    "ВЫЙТИ",
                ]
                events.append(
                    LevelLost(
                        level_number=self.state.level,
                        message="ИГРОК ПОРАЖЁН",
                    )
                )
                return events

            # Выдать замену
            replacement_letter = get_next_letter(
                self.state.last_player_city
            )
            replacement = self.robot.choose_answer(
                replacement_letter,
                should_lie=False,
                used_names=self.used_names,
            )

            if replacement is None:
                self.state.phase = LEVEL_WON
                self.state.set_message("АРХИВ ИСТОЩЁН", MSG_WARNING)
                self.state.available_actions = ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
                events.append(
                    ArchiveExhausted(
                        level_number=self.state.level,
                        message="АРХИВ ИСТОЩЁН",
                    ),
                    LevelWon(
                        level_number=self.state.level,
                        message="АРХИВ ИСТОЩЁН",
                    ),
                )
                return events

            self.used_names.add(replacement.normalized_name)
            self.state.last_robot_answer = replacement.display_name
            self.state.required_letter = get_next_letter(
                replacement.display_name
            )
            self.pending_robot_answer = replacement
            self.state.phase = PLAYER_INPUT
            self.state.message = (
                f"ВВЕДИТЕ ГОРОД НА БУКВУ "
                f"{self.state.required_letter.upper()}"
            )
            self.state.message_type = MSG_INFO
            self.state.available_actions = ["ВВЕСТИ ГОРОД", "ПОДСКАЗКА"]
            self.state.robot_status = "answered"

            self.state.add_log(f"> РОБОТ: {replacement.display_name}")

            events.append(
                RobotAnswered(
                    display_name=replacement.display_name,
                    normalized_name=replacement.normalized_name,
                    is_fake=False,
                    required_letter=self.state.required_letter,
                )
            )
            events.append(
                ChoiceRequired(
                    robot_display_name=replacement.display_name,
                    robot_is_fake=False,
                )
            )
            return events

        elif answer.is_fake and answer.resolved:
            # Уже наказывали за эту ложь — просто перейти дальше
            self.state.phase = PLAYER_INPUT
            self.state.message = (
                f"ВВЕДИТЕ ГОРОД НА БУКВУ "
                f"{self.state.required_letter.upper()}"
            )
            self.state.message_type = MSG_INFO
            self.state.available_actions = ["ВВЕСТИ ГОРОД", "ПОДСКАЗКА"]
            return [ChoiceResolved(message="ХОД ПРОДОЛЖАЕТСЯ")]

        else:
            # Всё честно
            self.state.message = "ХОД ПРИНЯТ"
            self.state.message_type = MSG_INFO
            self.state.add_log("> ХОД ПРИНЯТ")
            answer.resolved = True

            self.state.phase = PLAYER_INPUT
            self.state.message = (
                f"ВВЕДИТЕ ГОРОД НА БУКВУ "
                f"{self.state.required_letter.upper()}"
            )
            self.state.message_type = MSG_INFO
            self.state.available_actions = ["ВВЕСТИ ГОРОД", "ПОДСКАЗКА"]

            return [
                ChoiceResolved(message="ХОД ПРИНЯТ"),
            ]

    # ------------------------------------------------------------------ #
    # use_hint
    # ------------------------------------------------------------------ #

    def use_hint(self) -> list:
        """Использует подсказку.

        Допустимо только если phase == PLAYER_INPUT.
        """
        if self.state.phase != PLAYER_INPUT:
            return [
                HintUnavailable(
                    message="ПОДСКАЗКА НЕДОСТУПНА СЕЙЧАС",
                )
            ]

        if self.state.hints_remaining <= 0:
            self.state.set_message(
                "ПОДСКАЗКИ НЕДОСТУПНЫ", MSG_ERROR
            )
            return [
                HintUnavailable(
                    message="ПОДСКАЗКИ НЕДОСТУПНЫ",
                )
            ]

        from .hints import choose_hint_city

        result = choose_hint_city(
            self.database,
            self.state.required_letter,
            self.used_names,
            self.rng,
        )

        if not result.ok:
            self.state.set_message(result.message, MSG_WARNING)
            return [HintUnavailable(message=result.message)]

        self.state.hints_remaining -= 1
        self.state.last_hint = result.city_display
        self.state.set_message(result.message, MSG_HINT)
        self.state.add_log(f"> {result.message}")

        return [
            HintUsed(
                city_display=result.city_display,
                hints_remaining=self.state.hints_remaining,
                message=result.message,
            )
        ]

    # ------------------------------------------------------------------ #
    # snapshot
    # ------------------------------------------------------------------ #

    def snapshot(self) -> GameState:
        """Возвращает копию текущего состояния.

        Returns:
            Копия GameState.
        """
        return self.state.snapshot()
