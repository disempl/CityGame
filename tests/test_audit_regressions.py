"""Регрессионные тесты на баги аудита v1.0.4 (карточка 0002).

Каждый тест помечен ID находки из reports/audit-v1.md:
- A-01: софтлок «нет городов на требуемую букву»;
- F-01: зашитый сид 42 в продакшн-точке входа;
- F-02: повторные обвинения съедают жизни;
- F-14: грязные слоги и неуникальный fallback-фейк.
"""

import random
import unittest

from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
)
from core.events import (
    CityRejected,
    LieExposed,
    WrongAccusation,
)
from core.robot import Robot
from core.city_utils import get_next_letter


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


if __name__ == "__main__":
    unittest.main()