"""Регрессионные тесты на баги аудита v1.0.4 (карточка 0002).

Каждый тест помечен ID находки из reports/audit-v1.md:
- A-01: софтлок «нет городов на требуемую букву»;
- F-01: зашитый сид 42 в продакшн-точке входа;
- F-02: повторные обвинения съедают жизни;
- F-14: грязные слоги и неуникальный fallback-фейк.

Батч 2 (карточка 0002b, контроллер/UI):
- F-04: причина отказа ядра доходит до экрана;
- F-05: терминальная фаза не перезаписывается;
- F-06: замена после верного обвинения попадает в журнал и UI-действия;
- F-07: CRT-настройка и runtime-флаг синхронны;
- F-11: скорость текста берётся из настройки;
- F-12: выход — флаг, а не sentinel «ВЫЙТИ»;
- F-15: лимит ввода — константа, пустой Enter даёт отказ ядра;
- F-16: единый список настроек для навигации и цикла;
- F-17: нумерация журнала согласована с LOG_NUMBER_WIDTH;
- F-21: полный сброс UI-состояния при старте смены;
- F-23: коллекции ограничены по размеру.

Батч 3 (карточка 0002c, сохранения/настройки/сборка):
- F-08: fullscreen применяется через callback, renderer обновляет surface;
- F-09: пути от каталога данных (frozen-aware), атомарная запись temp+replace;
- F-10: пути БД учитывают sys._MEIPASS, fail-fast пустой БД в точке входа;
- F-19: load/load_slot проверяют version и структуру, битый слот —
  явное сообщение контроллера без падения.

Батч 4 (карточка 0002d, решения автора):
- A-02: лейбл хода — «ХОД N» без цели (target_moves — параметр кривой
  лжи, не лимит; ADR-0002) — фиксируется golden-дампами;
- F-22: отладочный вывод — log_debug() в logs/citygame.log, не print
  (ADR-0003); build.ps1 windowed по умолчанию, -Console для отладки.
"""

import importlib
import json
import os
import random
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import pygame

from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
    GAME_FINISHED,
)
from core.events import (
    CityRejected,
    LieExposed,
    WrongAccusation,
)
from core.robot import Robot
from core.city_utils import get_next_letter
from app.controller import (
    Controller,
    MAX_INPUT_LENGTH,
    EVENTS_TRACE_MAX,
    LOG_ROWS_MAX,
    TYPEWRITER_BASE_SPEED,
    BOOT_TYPEWRITER_BASE_SPEED,
)
from app.settings import (
    SettingsManager,
    SETTINGS_ITEMS,
    DEFAULT_SETTINGS,
)
from app.paths import get_app_dir, atomic_write_json
from app.save_manager import SaveManager, SAVEGAME_VERSION


def _greedy_play(game: Game, db: CityDatabase, max_turns: int = 80) -> list[str]:
    """Играет «жадной стратегией»: всегда первый город на требуемую букву.

    Возвращает последовательность нормализованных ответов робота.
    Робот-фейк обвиняется (верное обвинение), честный ответ принимается.
    Останавливается на LEVEL_WON / LEVEL_LOST / исчерпании ходов.
    """
    answers: list[str] = []
    for _ in range(max_turns):
        state = game.snapshot()
        if state.phase in (LEVEL_WON, LEVEL_LOST):
            break

        if state.phase == PLAYER_INPUT:
            letter = state.required_letter
            if letter:
                candidates = db.get_real_cities_by_letter(letter, game.used_names)
            else:
                candidates = sorted(db.real_cities.keys())
            if not candidates:
                # Софтлок (баг A-01): игроку нечем ходить
                game._test_deadlock_letter = letter  # для сообщения в тесте
                break
            game.submit_city(candidates[0])
            continue

        if state.phase == ROBOT_ANSWERED:
            pending = game.pending_robot_answer
            if pending is not None:
                answers.append(pending.normalized_name)
                if pending.is_fake:
                    game.accuse_robot()
                else:
                    game.accept_robot_answer()
            continue

        break
    return answers


class TestA01NoSoftlock(unittest.TestCase):
    """A-01: робот не ведёт игру в тупик игрока."""

    def setUp(self):
        self.db = CityDatabase()

    def test_player_always_has_a_move(self):
        """Игрок может сходить после КАЖДОГО ответа робота.

        Прогон на сидах, где раньше воспроизводился софтлок
        (seed 4, смена 9 — смена из отчёта аудита).
        """
        for seed in (1, 2, 3, 4, 5, 42):
            with self.subTest(seed=seed):
                game = Game(self.db, random_seed=seed)
                game.start_level(9)
                _greedy_play(game, self.db, max_turns=80)
                deadlock = getattr(game, "_test_deadlock_letter", None)
                self.assertIsNone(
                    deadlock,
                    f"seed {seed}: софтлок — нет городов на букву {deadlock!r}",
                )

    def test_robot_real_answer_last_letter_has_fresh_cities(self):
        """Прямая проверка инварианта робота на честных ответах."""
        robot = Robot(self.db, random.Random(11))
        used: set[str] = set()
        for seed in range(20):
            rng = random.Random(seed)
            letter = rng.choice("абвгдежзклмнопрстуфхцчшщ")
            ans = robot._choose_real(letter, used)
            if ans is None:
                continue
            used.add(ans.normalized_name)
            fresh = self.db.get_real_cities_by_letter(
                get_next_letter(ans.display_name),
                used,
            )
            # Инвариант может не выполниться только в крайнем случае
            # исчерпанного архива — здесь его точно нет (used пустеет
            # медленно), поэтому требуем строгую выполнимость.
            self.assertTrue(
                fresh,
                f"seed {seed}: ответ {ans.display_name!r} ведёт в тупик",
            )


class TestF02RepeatedAccusation(unittest.TestCase):
    """F-02: повторное обвинение уже разрешённого ответа отклоняется."""

    def setUp(self):
        self.db = CityDatabase()

    def test_double_wrong_accusation_costs_one_life(self):
        """Два обвинения подряд — одна потерянная жизнь, не две."""
        game = Game(self.db, random_seed=42)
        game.start_level(2)
        game.submit_city("москва")
        # Детерминизм: делаем ответ заведомо честным
        game.pending_robot_answer.is_fake = False

        lives_before = game.state.player_lives
        events = game.accuse_robot()
        self.assertTrue(any(isinstance(e, WrongAccusation) for e in events))
        self.assertEqual(game.state.player_lives, lives_before - 1)

        # Второе обвинение: контроллер выставляет ROBOT_ANSWERED перед
        # вызовом — воспроизводим этот путь.
        game.state.phase = ROBOT_ANSWERED
        events2 = game.accuse_robot()
        self.assertTrue(all(isinstance(e, CityRejected) for e in events2))
        self.assertEqual(events2[0].reason, "already_resolved")
        self.assertEqual(game.state.player_lives, lives_before - 1)

    def test_correct_accusation_marks_fake_resolved(self):
        """Верное обвинение помечает раскрытый фейк разрешённым."""
        game = Game(self.db, random_seed=42)
        game.start_level(2)
        game.submit_city("москва")
        game.pending_robot_answer.is_fake = True
        fake = game.pending_robot_answer

        events = game.accuse_robot()
        self.assertTrue(any(isinstance(e, LieExposed) for e in events))
        self.assertTrue(fake.resolved)
        # После верного обвинения на смене 2+ робот жив: фаза
        # возвращается в PLAYER_INPUT с новым (заменой) ответом.
        self.assertEqual(game.state.phase, PLAYER_INPUT)
        self.assertIsNotNone(game.pending_robot_answer)
        self.assertFalse(game.pending_robot_answer.resolved)


class TestF01RandomSeed(unittest.TestCase):
    """F-01: игры без сида расходятся между запусками."""

    def setUp(self):
        self.db = CityDatabase()

    def test_games_without_seed_produce_different_answers(self):
        """Две партии без сида дают разные последовательности ответов."""
        seqs = []
        for _ in range(2):
            game = Game(self.db)  # random_seed=None — дефолт продакшна
            game.start_level(3)
            seqs.append(tuple(_greedy_play(game, self.db, max_turns=15)))
        self.assertNotEqual(seqs[0], seqs[1])


class TestF14FakeCities(unittest.TestCase):
    """F-14: слоги чистые, fallback-фейк уникален."""

    def setUp(self):
        self.db = CityDatabase()

    def test_syllables_clean(self):
        """Слоги без дублей и без грубой «ху»."""
        syllables = Robot._SYLLABLES
        self.assertEqual(len(syllables), len(set(syllables)))
        self.assertNotIn("ху", syllables)

    def test_generated_fakes_unique_and_clean(self):
        """1000 генераций: уникальны, чистые, на запрошенную букву."""
        robot = Robot(self.db, random.Random(7))
        used: set[str] = set()
        letters = "абвгдежзиклмнопрстуфхцчшщ"
        for i in range(1000):
            letter = letters[i % len(letters)]
            ans = robot._generate_fake_city(letter, used)
            self.assertIsNotNone(ans)
            self.assertTrue(ans.is_fake)
            self.assertNotIn("ху", ans.normalized_name)
            self.assertNotIn(ans.normalized_name, used)
            used.add(ans.normalized_name)
            self.assertEqual(ans.normalized_name[0], letter)

    def test_fallback_unique_against_used_names(self):
        """Fallback-фейк не повторяет название из used_names."""
        robot = Robot(self.db, random.Random(3))

        class _AlwaysRealDb:
            """Заглушка: любой сгенерированный город «реальный» —
            генерация всегда проваливается, включается fallback."""
            real_cities: dict[str, str] = {}
            fake_cities: dict[str, str] = {}

            def is_real_city(self, name: str) -> bool:
                return True

            def is_fake_city(self, name: str) -> bool:
                return False

            def get_display_name(self, name: str) -> str:
                return name.capitalize()

        robot.database = _AlwaysRealDb()
        used = {"аинск101", "аинск202", "аинск303"}
        ans = robot._generate_fake_city("а", used)
        self.assertIsNotNone(ans)
        self.assertTrue(ans.normalized_name.startswith("аинск"))
        self.assertNotIn(ans.normalized_name, used)


def _make_ctrl(level: int = 1, seed: int = 42) -> tuple[Controller, Game]:
    """Контроллер в детерминированном режиме (без ROBOT_THINKING)."""
    pygame.font.init()
    db = CityDatabase()
    game = Game(db, random_seed=seed)
    game.start_level(level)
    ctrl = Controller(game)
    ctrl._head._deterministic = True
    return ctrl, game


def _force_player_input(game: Game) -> None:
    """Переводит игру в PLAYER_INPUT с UI-действиями.

    Имитирует то, что делает контроллер в новой механике: после
    submit_city ядро ставит ROBOT_ANSWERED, а UI остаётся в
    PLAYER_INPUT и обвиняет по «1».
    """
    game.state.phase = PLAYER_INPUT
    game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]


class TestF04RejectionReason(unittest.TestCase):
    """F-04: причина отказа ядра доходит до экрана."""

    def test_wrong_letter_reason_reaches_screen(self):
        """Не та буква -> код 0x21 + ядровый оригинал в detalle."""
        ctrl, game = _make_ctrl(level=2)
        # Валидный ход, чтобы получить required_letter
        game.submit_city("москва")
        _force_player_input(game)
        letter = game.state.required_letter
        # Город не на требуемую букву
        wrong = next(
            name for name in sorted(game.database.real_cities)
            if name and name[0] != letter and name not in game.used_names
        )
        ctrl.clear_input()
        ctrl.add_char(wrong)
        ctrl.execute_selected()
        self.assertIn("НЕСОВПАДЕНИЕ ТОПОЛОГИЧЕСКОГО КОДА", ctrl.last_error)
        self.assertIn("БУКВУ", ctrl._error_message_details)

    def test_already_used_reason_reaches_screen(self):
        """Повтор города -> код 0x18."""
        ctrl, game = _make_ctrl(level=2)
        game.submit_city("москва")
        _force_player_input(game)
        ctrl.clear_input()
        ctrl.add_char("москва")
        ctrl.execute_selected()
        self.assertIn("ЗАПИСЬ УЖЕ ОБРАБОТАНА", ctrl.last_error)

    def test_not_real_reason_reaches_screen(self):
        """Несуществующий город -> код 0x12."""
        ctrl, game = _make_ctrl(level=1)
        _force_player_input(game)
        ctrl.add_char("абвгдежзик")
        ctrl.execute_selected()
        self.assertIn("ОБЪЕКТ НЕ НАЙДЕН В РЕЕСТРЕ", ctrl.last_error)


class TestF05TerminalPhaseNotOverwritten(unittest.TestCase):
    """F-05: АРХИВ ИСТОЩЁН не затирается в PLAYER_INPUT."""

    def test_archive_exhausted_keeps_level_won(self):
        ctrl, game = _make_ctrl(level=1)

        class _DeadRobot:
            """Робот, у которого ответы закончились (архив исчерпан)."""

            def choose_answer(self, *args, **kwargs):
                return None

        game.robot = _DeadRobot()
        ctrl.add_char("москва")
        ctrl.execute_selected()
        # Ядро поставило LEVEL_WON — контроллер не должен перезаписать
        self.assertEqual(ctrl.current_phase, LEVEL_WON)
        self.assertEqual(
            ctrl.available_actions, ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
        )


class TestF06ReplacementAfterCorrectAccusation(unittest.TestCase):
    """F-06: замена после верного обвинения — в журнале и в UI-действиях."""

    def test_replacement_logged_and_actions_ui_style(self):
        # Уровень 2: у робота 3 жизни — после верного обвинения он жив
        ctrl, game = _make_ctrl(level=2)
        game.submit_city("москва")
        game.pending_robot_answer.is_fake = True
        fake_display = game.pending_robot_answer.display_name
        _force_player_input(game)

        ctrl.handle_hotkey("1")  # обвинение

        # Фейк в журнале как раскрытая ложь
        lie_rows = [r for r in ctrl.log_rows if fake_display in r]
        self.assertTrue(lie_rows, "раскрытый фейк не попал в журнал")
        # Замена робота — отдельная строка РОБОТ
        replacement = game.pending_robot_answer
        self.assertIsNotNone(replacement)
        repl_rows = [
            r for r in ctrl.log_rows
            if replacement.display_name in r and "РОБОТ" in r
        ]
        self.assertTrue(
            repl_rows,
            f"замена {replacement.display_name!r} не в журнале",
        )
        # Действия — UI-шные, не ядровые
        self.assertEqual(ctrl.available_actions, ["ОТПРАВИТЬ", "ПОДСКАЗКА"])
        self.assertEqual(ctrl.current_phase, PLAYER_INPUT)


class TestF07CrtSingleSourceOfTruth(unittest.TestCase):
    """F-07: runtime-флаг CRT и настройка синхронны."""

    def _settings(self) -> SettingsManager:
        return SettingsManager(settings_file=_tmp_settings_path())

    def test_toggle_effects_syncs_settings(self):
        ctrl, _game = _make_ctrl(level=1)
        settings = self._settings()
        ctrl.settings = settings
        self.assertTrue(ctrl.effects_enabled)
        self.assertTrue(settings.get("crt_enabled"))

        ctrl.toggle_effects()
        self.assertFalse(ctrl.effects_enabled)
        self.assertFalse(settings.get("crt_enabled"))

        ctrl.toggle_effects()
        self.assertTrue(ctrl.effects_enabled)
        self.assertTrue(settings.get("crt_enabled"))

    def test_cycle_crt_setting_syncs_runtime(self):
        ctrl, _game = _make_ctrl(level=1)
        settings = self._settings()
        ctrl.settings = settings
        _game.state.phase = "SETTINGS"
        _game.state.available_actions = ["ИЗМЕНИТЬ"]
        ctrl.selected_action_index = 0  # ВИЗУАЛЬНЫЕ ЭФФЕКТЫ (CRT)

        ctrl.handle_hotkey("LEFT")  # True -> False
        self.assertFalse(ctrl.effects_enabled)
        self.assertFalse(settings.get("crt_enabled"))

        ctrl.handle_hotkey("RIGHT")  # False -> True
        self.assertTrue(ctrl.effects_enabled)


class TestF11TypewriterSpeedSetting(unittest.TestCase):
    """F-11: скорость текста берётся из настройки typewriter_speed."""

    def test_effective_speed_scales_with_setting(self):
        ctrl, _game = _make_ctrl(level=1)
        # Без настроек — базовая скорость
        self.assertEqual(
            ctrl._typewriter_effective_speed, TYPEWRITER_BASE_SPEED
        )
        self.assertEqual(
            ctrl._boot_typewriter_effective_speed,
            BOOT_TYPEWRITER_BASE_SPEED,
        )

        settings = SettingsManager(settings_file=_tmp_settings_path())
        ctrl.settings = settings
        settings.set("typewriter_speed", 2.0)
        self.assertAlmostEqual(
            ctrl._typewriter_effective_speed, TYPEWRITER_BASE_SPEED / 2.0
        )
        self.assertAlmostEqual(
            ctrl._boot_typewriter_effective_speed,
            BOOT_TYPEWRITER_BASE_SPEED / 2.0,
        )
        settings.set("typewriter_speed", 0.5)
        self.assertAlmostEqual(
            ctrl._typewriter_effective_speed, TYPEWRITER_BASE_SPEED * 2.0
        )

    def test_typewriter_types_faster_at_high_speed(self):
        ctrl, _game = _make_ctrl(level=1)
        settings = SettingsManager(settings_file=_tmp_settings_path())
        ctrl.settings = settings
        settings.set("typewriter_speed", 2.0)
        ctrl.set_typewriter("абвгдежзиклмнопрстуфхцчшщ")
        for _ in range(10):
            ctrl.update(0.05)
        fast_shown = len(ctrl.typewriter_visible)

        ctrl2, _game2 = _make_ctrl(level=1)
        ctrl2.set_typewriter("абвгдежзиклмнопрстуфхцчшщ")
        for _ in range(10):
            ctrl2.update(0.05)
        slow_shown = len(ctrl2.typewriter_visible)

        self.assertGreater(fast_shown, slow_shown)


class TestF12ExitFlag(unittest.TestCase):
    """F-12: выход — флаг _should_exit, sentinel «ВЫЙТИ» удалён."""

    def test_menu_exit_action_sets_flag(self):
        ctrl, game = _make_ctrl(level=1)
        game.state.phase = "MENU"
        game.state.available_actions = ["НАЧАТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД"]
        ctrl.selected_action_index = game.state.available_actions.index("ВЫХОД")
        ctrl.execute_selected()
        self.assertTrue(ctrl.should_exit())
        self.assertNotEqual(ctrl.last_error, "ВЫЙТИ")

    def test_game_finished_sets_flag(self):
        ctrl, game = _make_ctrl(level=1)
        game.state.phase = GAME_FINISHED
        game.state.available_actions = ["ВЫЙТИ"]
        ctrl.execute_selected()
        self.assertTrue(ctrl.should_exit())


class TestF15InputLimit(unittest.TestCase):
    """F-15: константа лимита, видимый лимит, ядровый отказ пустого Enter."""

    def test_limit_constant_and_visible_message(self):
        ctrl, _game = _make_ctrl(level=1)
        self.assertEqual(MAX_INPUT_LENGTH, 40)
        for _ in range(MAX_INPUT_LENGTH + 5):
            ctrl.add_char("а")
        self.assertEqual(len(ctrl.input_text), MAX_INPUT_LENGTH)
        # Лимит виден: при попытке ввести сверх — сообщение
        self.assertIn("ЛИМИТ ВВОДА", ctrl.last_error)

    def test_empty_enter_gives_core_rejection(self):
        ctrl, game = _make_ctrl(level=1)
        ctrl.clear_input()
        game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
        ctrl.selected_action_index = 0  # ОТПРАВИТЬ
        ctrl.execute_selected()
        # Ядровый отказ «ВВЕДИТЕ ГОРОД» (с косметическим маркером «!!»)
        self.assertIn("ВВЕДИТЕ ГОРОД", ctrl.last_error)


class TestF16SettingsSingleList(unittest.TestCase):
    """F-16: навигация и цикл используют один список SETTINGS_ITEMS."""

    def test_navigation_covers_all_items_plus_reset(self):
        ctrl, game = _make_ctrl(level=1)
        game.state.phase = "SETTINGS"
        game.state.available_actions = ["ИЗМЕНИТЬ"]
        ctrl.selected_action_index = 0
        n = len(SETTINGS_ITEMS) + 1  # + «СБРОСИТЬ НАСТРОЙКИ»
        for step in range(n):
            ctrl.move_down()
            self.assertEqual(ctrl.selected_action_index, (step + 1) % n)
        # Последний пункт — сброс: LEFT/RIGHT его не циклят
        ctrl.selected_action_index = n - 1
        settings = SettingsManager(settings_file=_tmp_settings_path())
        ctrl.settings = settings
        before = settings.get("sfx_volume")
        ctrl.handle_hotkey("LEFT")
        self.assertEqual(settings.get("sfx_volume"), before)

    def test_cycle_typewriter_item(self):
        ctrl, game = _make_ctrl(level=1)
        game.state.phase = "SETTINGS"
        game.state.available_actions = ["ИЗМЕНИТЬ"]
        settings = SettingsManager(settings_file=_tmp_settings_path())
        ctrl.settings = settings
        # Индекс 2 в SETTINGS_ITEMS — СКОРОСТЬ ТЕКСТА
        typewriter_idx = next(
            i for i, (_l, key, _o) in enumerate(SETTINGS_ITEMS)
            if key == "typewriter_speed"
        )
        ctrl.selected_action_index = typewriter_idx
        ctrl.handle_hotkey("RIGHT")  # 1.0 -> 2.0
        self.assertEqual(settings.get("typewriter_speed"), 2.0)
        ctrl.handle_hotkey("RIGHT")  # 2.0 -> 0.5 (цикл)
        self.assertEqual(settings.get("typewriter_speed"), 0.5)


class TestF17LogNumbering(unittest.TestCase):
    """F-17: нумерация журнала после 99 записей не ломает вёрстку."""

    def test_numbering_consistent_for_150_rows(self):
        ctrl, _game = _make_ctrl(level=1)
        for i in range(150):
            ctrl._add_log(f"Город{i}", "ТЫ", "OK   ")
        rows = ctrl._log_rows
        self.assertEqual(len(rows), 150)
        for idx, row in enumerate(rows, start=1):
            num_part = row[:4]
            self.assertEqual(num_part[0], "#", f"строка {idx}: {row!r}")
            self.assertEqual(
                num_part[1:], f"{idx:03d}", f"строка {idx}: {row!r}"
            )


class TestF21UiStateReset(unittest.TestCase):
    """F-21: start_level сбрасывает перенакапливающееся UI-состояние."""

    def test_start_level_resets_transient_ui(self):
        ctrl, game = _make_ctrl(level=1)
        # Накапливаем «грязное» состояние
        ctrl.last_events_trace = ["LieExposed", "RobotLostLife"]
        ctrl._flash_text = "ЛОЖЬ РАСКРЫТА"
        ctrl._flash_timer = 1.0
        ctrl._robot_thinking_timer = 2.0
        ctrl._robot_thinking_events = ["мусор"]
        ctrl._hint_block_active = True
        ctrl._hint_block_city = "Казань"
        ctrl.last_error = "какая-то ошибка"
        ctrl.typewriter_text = "текст"
        ctrl._confirm_exit_to_menu = True
        game.state.phase = LEVEL_WON

        ctrl.start_level(1)

        self.assertEqual(ctrl.last_events_trace, [])
        self.assertIsNone(ctrl._flash_text)
        self.assertEqual(ctrl._flash_timer, 0.0)
        self.assertEqual(ctrl._robot_thinking_timer, 0.0)
        self.assertEqual(ctrl._robot_thinking_events, [])
        self.assertFalse(ctrl._hint_block_active)
        self.assertIsNone(ctrl.last_error)
        self.assertIsNone(ctrl.typewriter_text)
        self.assertFalse(ctrl._confirm_exit_to_menu)


class TestF23BoundedCollections(unittest.TestCase):
    """F-23: last_events_trace и _log_rows ограничены по размеру."""

    def test_trace_capped(self):
        ctrl, _game = _make_ctrl(level=1)

        class _Ev:
            pass

        for _ in range(EVENTS_TRACE_MAX + 50):
            ctrl._add_events_trace([_Ev()])
        self.assertLessEqual(len(ctrl.last_events_trace), EVENTS_TRACE_MAX)

    def test_log_rows_capped(self):
        ctrl, _game = _make_ctrl(level=1)
        for i in range(LOG_ROWS_MAX + 100):
            ctrl._add_log(f"Город{i}", "ТЫ", "OK   ")
        self.assertLessEqual(len(ctrl._log_rows), LOG_ROWS_MAX)
        # Хвост — самые свежие записи
        self.assertIn(f"Город{LOG_ROWS_MAX + 99}", ctrl._log_rows[-1])


class TestF08FullscreenApply(unittest.TestCase):
    """F-08: fullscreen применяется через callback; renderer обновляет surface."""

    def test_display_callback_invoked_on_set(self):
        calls: list[bool] = []
        settings = SettingsManager(
            settings_file=_tmp_settings_path(),
            display_callback=calls.append,
        )
        settings.set("fullscreen", True)
        settings.set("fullscreen", False)
        self.assertEqual(calls, [True, False])
        # Значение сохранено и применяется без падения внутри менеджера
        self.assertFalse(settings.get("fullscreen"))

    def test_renderer_set_screen_replaces_surface(self):
        from app.renderer import Renderer
        from app.theme import Theme

        surface_a = pygame.Surface((64, 64))
        surface_b = pygame.Surface((128, 128))
        renderer = Renderer(surface_a, Theme, None, None)
        self.assertIs(renderer._screen, surface_a)
        renderer.set_screen(surface_b)
        self.assertIs(renderer._screen, surface_b)


class TestF09PathsAndAtomicWrite(unittest.TestCase):
    """F-09: пути от каталога данных; запись temp+replace."""

    def test_app_dir_is_project_root_when_not_frozen(self):
        import app.paths as paths_module

        if getattr(sys, "frozen", False):
            self.skipTest("frozen-сборка: другой каталог")
        expected = os.path.dirname(
            os.path.dirname(os.path.abspath(paths_module.__file__))
        )
        self.assertEqual(get_app_dir(), expected)

    def test_save_manager_default_path_in_app_dir(self):
        sm = SaveManager()
        self.assertEqual(
            sm.save_file, os.path.join(get_app_dir(), "savegame.json")
        )

    def test_settings_manager_default_path_in_app_dir(self):
        settings = SettingsManager()
        self.assertEqual(
            settings.settings_file,
            os.path.join(get_app_dir(), "settings.json"),
        )

    def test_atomic_write_valid_json_no_tmp_left(self):
        fd, path = tempfile.mkstemp(
            prefix="citygame_test_", suffix=".json"
        )
        os.close(fd)
        os.unlink(path)
        try:
            atomic_write_json(path, {"ключ": 1, "список": [1, 2]})
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data, {"ключ": 1, "список": [1, 2]})
            # Временный файл не остаётся (иначе мусорим в каталоге данных)
            self.assertFalse(os.path.exists(f"{path}.tmp"))
        finally:
            if os.path.exists(path):
                os.unlink(path)


class TestF10DatabaseFailFast(unittest.TestCase):
    """F-10: пути БД учитывают sys._MEIPASS; fail-fast в точке входа."""

    def test_meipass_used_when_frozen(self):
        import core.database as db_module

        saved = getattr(sys, "_MEIPASS", None)
        fake_meipass = os.path.join(tempfile.gettempdir(), "fake_meipass")
        sys._MEIPASS = fake_meipass
        try:
            importlib.reload(db_module)
            self.assertEqual(db_module._BASE_DIR, fake_meipass)
            self.assertEqual(
                db_module._DEFAULT_CITIES_PATH,
                os.path.join(fake_meipass, "data", "cities_ru.txt"),
            )
        finally:
            if saved is None:
                del sys._MEIPASS
            else:
                sys._MEIPASS = saved
            importlib.reload(db_module)

    def test_empty_db_keeps_paths_for_error_message(self):
        """Пустая БД не падает на уровне ядра (тесты это используют),
        но хранит пути — точка входа показывает их в fail-fast."""
        db = CityDatabase(
            cities_path="nonexistent_cities.txt",
            fakes_path="nonexistent_fakes.txt",
        )
        self.assertEqual(db.real_cities, {})
        self.assertEqual(db.cities_path, "nonexistent_cities.txt")
        self.assertEqual(db.fakes_path, "nonexistent_fakes.txt")


class TestF19CorruptSaves(unittest.TestCase):
    """F-19: версия и структура проверяются; битый слот — без падения."""

    def _write_file(self, content: str) -> str:
        fd, path = tempfile.mkstemp(prefix="citygame_test_", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        self.addCleanup(os.unlink, path)
        return path

    def test_savegame_list_json_does_not_crash(self):
        """savegame.json вида [1,2] — load() возвращает None, без AttributeError."""
        path = self._write_file("[1, 2]")
        sm = SaveManager(save_file=path)
        self.assertTrue(sm.has_savegame())
        self.assertIsNone(sm.load())
        self.assertFalse(sm.has_valid_savegame())

    def test_version_mismatch_rejected(self):
        path = self._write_file(
            json.dumps({"version": SAVEGAME_VERSION + 999, "turn": 5})
        )
        sm = SaveManager(save_file=path)
        self.assertIsNone(sm.load())
        self.assertFalse(sm.has_valid_savegame())

    def test_load_slot_corrupt_returns_false(self):
        path = self._write_file("[1, 2]")
        sm = SaveManager(save_file=path)
        ctrl, _game = _make_ctrl(level=1)
        self.assertFalse(sm.load_slot(path, ctrl))

    def test_load_slot_wrong_version_returns_false_and_keeps_state(self):
        path = self._write_file(
            json.dumps({"version": 999, "level": 7, "turn": 9})
        )
        sm = SaveManager(save_file=path)
        ctrl, game = _make_ctrl(level=1)
        self.assertFalse(sm.load_slot(path, ctrl))
        # Состояние не тронуто
        self.assertEqual(game.state.level, 1)

    def test_load_slot_valid_restores_state(self):
        data = {
            "version": SAVEGAME_VERSION,
            "level": 2,
            "turn": 3,
            "inspector_lives": 3,
            "robot_lives": 2,
            "hints_remaining": 1,
            "used_cities": [],
            "stats": {},
            "log": [],
        }
        path = self._write_file(json.dumps(data))
        sm = SaveManager(save_file=path)
        ctrl, game = _make_ctrl(level=1)
        self.assertTrue(sm.load_slot(path, ctrl))
        self.assertEqual(game.state.level, 2)
        self.assertEqual(game.state.moves_used, 3)

    def test_corrupt_pending_answer_does_not_crash(self):
        """pending_robot_answer без обязательных ключей — None, без KeyError."""
        data = {
            "version": SAVEGAME_VERSION,
            "level": 1,
            "turn": 0,
            "pending_robot_answer": {"display_name": "обрубок"},
        }
        path = self._write_file(json.dumps(data))
        sm = SaveManager(save_file=path)
        ctrl, game = _make_ctrl(level=1)
        self.assertTrue(sm.load_slot(path, ctrl))
        self.assertIsNone(game.pending_robot_answer)

    def test_journal_load_shows_error_on_corrupt_slot(self):
        path = self._write_file("[1, 2]")
        sm = SaveManager(save_file=path)
        ctrl, _game = _make_ctrl(level=1)
        ctrl.save_manager = sm
        ctrl._journal_slots = [{"file": path, "case_no": 1}]
        ctrl._journal_selected_index = 0
        ctrl.journal_load_selected()
        self.assertIn("СЛОТ ПОВРЕЖДЁН", ctrl.last_error)

    def test_load_game_shows_error_on_corrupt_savegame(self):
        path = self._write_file("[1, 2]")
        sm = SaveManager(save_file=path)
        ctrl, _game = _make_ctrl(level=1)
        ctrl.save_manager = sm
        ctrl.load_game()
        self.assertIn("СОХРАНЕНИЕ ПОВРЕЖДЕНО", ctrl.last_error)


class TestF22LogDebug(unittest.TestCase):
    """F-22/ADR-0003: отладка — в лог-файл, не в print/консоль."""

    def test_log_debug_writes_timestamped_line(self):
        import app.log_debug as log_debug_module

        tmp_dir = tempfile.mkdtemp(prefix="citygame_test_")
        self.addCleanup(shutil.rmtree, tmp_dir, True)
        saved = log_debug_module.get_app_dir
        log_debug_module.get_app_dir = lambda: tmp_dir
        try:
            log_debug_module.log_debug("тестовая строка")
            log_path = os.path.join(tmp_dir, "logs", "citygame.log")
            self.assertTrue(os.path.exists(log_path))
            with open(log_path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("тестовая строка", content)
            # Метка времени в начале строки
            self.assertRegex(content, r"^\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\] ")
        finally:
            log_debug_module.get_app_dir = saved

    def test_log_debug_swallows_oserror(self):
        """Недоступный каталог лога — без исключения (игра не падает)."""
        import app.log_debug as log_debug_module

        fd, path = tempfile.mkstemp(prefix="citygame_test_")
        os.close(fd)
        self.addCleanup(os.unlink, path)
        saved = log_debug_module.get_app_dir
        # get_app_dir возвращает путь к ФАЙЛУ — makedirs/open внутри
        # log_debug выбросит OSError, функция обязана проглотить его
        log_debug_module.get_app_dir = lambda: path
        try:
            log_debug_module.log_debug("не должно упасть")
        finally:
            log_debug_module.get_app_dir = saved

    def test_production_paths_have_no_print(self):
        """В продакшн-модулях app/ print не осталось (ADR-0003).

        Исключение — tools/ (консольные утилиты) и тесты.
        """
        import app

        app_dir = os.path.dirname(os.path.abspath(app.__file__))
        offenders = []
        for name in sorted(os.listdir(app_dir)):
            if not name.endswith(".py"):
                continue
            path = os.path.join(app_dir, name)
            with open(path, "r", encoding="utf-8") as f:
                for lineno, line in enumerate(f, 1):
                    stripped = line.strip()
                    if stripped.startswith("print("):
                        offenders.append(f"{name}:{lineno}")
        self.assertEqual(offenders, [], f"print в app/: {offenders}")


class TestReview0002Fixes(unittest.TestCase):
    """Миноры независимого ревью эпика (reports/review-0002-epic.md)."""

    def _write_text(self, content: str) -> str:
        fd, path = tempfile.mkstemp(prefix="citygame_test_", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        self.addCleanup(os.unlink, path)
        return path

    # --- finding 1: битый settings.json ронял старт ---
    def test_settings_list_json_falls_back_to_defaults(self):
        path = self._write_text("[1, 2]")
        settings = SettingsManager(settings_file=path)
        self.assertEqual(settings.settings, DEFAULT_SETTINGS)

    def test_settings_binary_garbage_falls_back_to_defaults(self):
        fd, path = tempfile.mkstemp(prefix="citygame_test_", suffix=".json")
        with os.fdopen(fd, "wb") as f:
            f.write(b"\xff\xfe\x00\x01binary garbage")
        self.addCleanup(os.unlink, path)
        settings = SettingsManager(settings_file=path)
        self.assertEqual(settings.settings, DEFAULT_SETTINGS)

    # --- finding 2: .tmp-мусор при ошибке сериализации ---
    def test_atomic_write_removes_tmp_on_serialization_error(self):
        fd, path = tempfile.mkstemp(prefix="citygame_test_", suffix=".json")
        os.close(fd)
        os.unlink(path)
        self.addCleanup(
            lambda: os.path.exists(path) and os.unlink(path)
        )
        with self.assertRaises(TypeError):
            atomic_write_json(path, {"bad": object()})
        # Временный файл удалён, целевой не создан (обрезки нет)
        self.assertFalse(os.path.exists(f"{path}.tmp"))
        self.assertFalse(os.path.exists(path))

    # --- finding 3: критическая ошибка терялась при неписемом каталоге ---
    def test_log_critical_writes_temp_duplicate_when_app_dir_unwritable(self):
        import app.log_debug as log_debug_module

        tmp_dir = tempfile.mkdtemp(prefix="citygame_test_")
        self.addCleanup(shutil.rmtree, tmp_dir, True)
        # Каталог данных «не записываем»: путь к СУЩЕСТВУЮЩЕМУ файлу —
        # makedirs/open внутри log_debug выбросит OSError и будет
        # проглочен; дубль в %TEMP% обязан остаться
        fd, bad_app_dir = tempfile.mkstemp(prefix="citygame_test_")
        os.close(fd)
        self.addCleanup(os.unlink, bad_app_dir)
        saved = log_debug_module.get_app_dir
        log_debug_module.get_app_dir = lambda: bad_app_dir
        try:
            with mock.patch.object(
                log_debug_module.tempfile,
                "gettempdir",
                return_value=tmp_dir,
            ):
                log_debug_module.log_critical("критический тест")
            crit_path = os.path.join(
                tmp_dir, log_debug_module.CRITICAL_LOG_FILENAME
            )
            self.assertTrue(os.path.exists(crit_path))
            with open(crit_path, "r", encoding="utf-8") as f:
                self.assertIn("критический тест", f.read())
        finally:
            log_debug_module.get_app_dir = saved

    # --- finding 4: слот с мусорным log ронял рендер журнала ---
    def test_load_slot_garbage_log_does_not_overwrite_log_rows(self):
        data = {
            "version": SAVEGAME_VERSION,
            "level": 2,
            "turn": 3,
            "log": "мусор",
        }
        path = self._write_text(json.dumps(data, ensure_ascii=False))
        sm = SaveManager(save_file=path)
        ctrl, _game = _make_ctrl(level=1)
        ctrl._log_rows = ["сентинел"]
        self.assertTrue(sm.load_slot(path, ctrl))
        # Мусорный log не присвоен — старое состояние сохранено
        self.assertEqual(ctrl._log_rows, ["сентинел"])

    # --- finding 6: fallback-фейк коллидировал с used_names ---
    def test_fallback_fake_avoids_used_names_after_full_collision(self):
        class _StubDb:
            # Все генерируемые названия «реальные» — генерационный
            # цикл исчерпается и дойдёт до fallback
            def is_real_city(self, name):
                return True

            def is_fake_city(self, name):
                return False

        class _StubRng:
            def randint(self, a, b):
                # Длина генерируемого названия (5..10) — фиксированная;
                # счётчик fallback «инскNNN» (100..999) — всегда 999,
                # т.е. все FALLBACK_MAX_ATTEMPTS попыток collиднуты
                return 6 if b <= 10 else 999

            def choice(self, seq):
                return seq[0]

        robot = Robot(_StubDb(), _StubRng())
        used = {"аинск999"}
        ans = robot._generate_fake_city("а", used, fresh_by_letter={})
        # После исчерпания случайных попыток — детерминированный
        # перебор: первое свободное имя диапазона
        self.assertEqual(ans.normalized_name, "аинск100")


def _tmp_settings_path() -> str:
    """Временный файл настроек, чтобы тесты не трогали рабочий каталог."""
    import tempfile
    import os
    fd, path = tempfile.mkstemp(suffix=".json", prefix="citygame_test_")
    os.close(fd)
    os.unlink(path)  # SettingsManager создаст сам
    return path


if __name__ == "__main__":
    unittest.main()
