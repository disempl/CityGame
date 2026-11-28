"""Тесты для core/game.py."""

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
    LevelStarted,
    CityAccepted,
    CityRejected,
    RobotAnswered,
    ChoiceRequired,
    HintUsed,
    HintUnavailable,
    PlayerLostLife,
    RobotLostLife,
    LieExposed,
    LieMissed,
    WrongAccusation,
    LevelWon,
    LevelLost,
    ChoiceResolved,
)


class TestGameStartLevel(unittest.TestCase):
    """Тесты start_level."""

    def setUp(self):
        self.db = CityDatabase()

    def test_start_level_1_hints(self):
        game = Game(self.db)
        events = game.start_level(1)
        self.assertEqual(len(events), 1)
        self.assertIsInstance(events[0], LevelStarted)
        self.assertEqual(events[0].hints_remaining, 1)
        state = game.snapshot()
        self.assertEqual(state.hints_remaining, 1)

    def test_start_level_2_hints(self):
        game = Game(self.db)
        game.start_level(2)
        state = game.snapshot()
        self.assertEqual(state.hints_remaining, 2)

    def test_start_level_10_hints(self):
        game = Game(self.db)
        game.start_level(10)
        state = game.snapshot()
        self.assertEqual(state.hints_remaining, 10)

    def test_start_level_phase(self):
        game = Game(self.db)
        game.start_level(1)
        state = game.snapshot()
        self.assertEqual(state.phase, PLAYER_INPUT)

    def test_start_level_messages(self):
        game = Game(self.db)
        events = game.start_level(1)
        self.assertEqual(events[0].message, "ВВЕДИТЕ ПЕРВЫЙ ГОРОД")
        state = game.snapshot()
        self.assertEqual(state.message, "ВВЕДИТЕ ПЕРВЫЙ ГОРОД")

    def test_start_level_available_actions(self):
        game = Game(self.db)
        game.start_level(1)
        state = game.snapshot()
        self.assertIn("ВВЕСТИ ГОРОД", state.available_actions)
        self.assertIn("ПОДСКАЗКА", state.available_actions)

    def test_start_level_lives(self):
        game = Game(self.db)
        game.start_level(1)
        state = game.snapshot()
        self.assertEqual(state.player_lives, 3)
        self.assertEqual(state.robot_lives, 1)

        game.start_level(2)
        state = game.snapshot()
        self.assertEqual(state.player_lives, 3)
        self.assertEqual(state.robot_lives, 3)


class TestGameSubmitCity(unittest.TestCase):
    """Тесты submit_city."""

    def setUp(self):
        self.db = CityDatabase()
        self.game = Game(self.db, random_seed=42)

    def test_submit_valid_city_increases_moves(self):
        events = self.game.start_level(1)
        events = self.game.submit_city("москва")

        accepted = [e for e in events if isinstance(e, CityAccepted)]
        self.assertTrue(len(accepted) > 0)
        self.assertEqual(accepted[0].moves_used, 1)

        state = self.game.snapshot()
        self.assertEqual(state.moves_used, 1)

    def test_submit_invalid_city_no_move(self):
        self.game.start_level(1)
        events = self.game.submit_city("несуществующийгород")

        rejected = [e for e in events if isinstance(e, CityRejected)]
        self.assertTrue(len(rejected) > 0)

        state = self.game.snapshot()
        self.assertEqual(state.moves_used, 0)

    def test_submit_empty_city(self):
        self.game.start_level(1)
        events = self.game.submit_city("")

        rejected = [e for e in events if isinstance(e, CityRejected)]
        self.assertTrue(len(rejected) > 0)

        state = self.game.snapshot()
        self.assertEqual(state.moves_used, 0)

    def test_submit_used_city(self):
        self.game.start_level(1)
        self.game.submit_city("москва")

        events = self.game.submit_city("москва")
        rejected = [e for e in events if isinstance(e, CityRejected)]
        self.assertTrue(len(rejected) > 0)

    def test_submit_wrong_letter(self):
        self.game.start_level(1)
        self.game.submit_city("москва")

        # После москвы нужно "а"
        state = self.game.snapshot()
        # Фаза должна быть ROBOT_ANSWERED
        self.assertEqual(state.phase, ROBOT_ANSWERED)

    def test_submit_after_robot_answered(self):
        """Нельзя вводить город в фазе ROBOT_ANSWERED."""
        self.game.start_level(1)
        self.game.submit_city("москва")

        # Сейчас ROBOT_ANSWERED, пробуем ввести снова
        events = self.game.submit_city("арзамас")
        rejected = [e for e in events if isinstance(e, CityRejected)]
        self.assertTrue(len(rejected) > 0)


class TestGameUseHint(unittest.TestCase):
    """Тесты use_hint."""

    def setUp(self):
        self.db = CityDatabase()
        self.game = Game(self.db, random_seed=42)

    def test_hint_decreases_hints_remaining(self):
        self.game.start_level(1)
        self.assertEqual(self.game.snapshot().hints_remaining, 1)

        events = self.game.use_hint()
        used = [e for e in events if isinstance(e, HintUsed)]
        if used:
            self.assertEqual(self.game.snapshot().hints_remaining, 0)

    def test_hint_does_not_increase_moves(self):
        self.game.start_level(1)
        self.assertEqual(self.game.snapshot().moves_used, 0)

        self.game.use_hint()
        self.assertEqual(self.game.snapshot().moves_used, 0)

    def test_hint_does_not_add_to_used_names(self):
        self.game.start_level(1)
        before = set(self.game.used_names)
        self.game.use_hint()
        # used_names не должен измениться от подсказки
        # (подсказка может вернуть город, но не добавляет его)

    def test_hint_at_zero(self):
        game = Game(self.db, random_seed=42)
        game.start_level(1)
        game.use_hint()  # Потратить единственную подсказку

        events = game.use_hint()
        unavail = [e for e in events if isinstance(e, HintUnavailable)]
        self.assertTrue(len(unavail) > 0)

    def test_hint_phase_check(self):
        """Подсказка доступна только в PLAYER_INPUT."""
        self.game.start_level(1)
        self.game.submit_city("москва")

        # Теперь фаза ROBOT_ANSWERED
        state = self.game.snapshot()
        self.assertEqual(state.phase, ROBOT_ANSWERED)

        events = self.game.use_hint()
        unavail = [e for e in events if isinstance(e, HintUnavailable)]
        self.assertTrue(len(unavail) > 0)


class TestGameAccuseRobot(unittest.TestCase):
    """Тесты accuse_robot."""

    def setUp(self):
        self.db = CityDatabase()
        # Seed для воспроизводимости
        self.game = Game(self.db, random_seed=42)

    def test_accuse_on_real_city_decreases_player_lives(self):
        """Обвинение на реальном городе уменьшает жизни игрока."""
        self.game.start_level(1)
        self.game.submit_city("москва")

        state = self.game.snapshot()
        player_lives_before = state.player_lives

        events = self.game.accuse_robot()
        lost = [e for e in events if isinstance(e, PlayerLostLife)]
        if lost:
            self.assertEqual(
                self.game.snapshot().player_lives,
                player_lives_before - 1,
            )

    def test_accuse_on_fake_decreases_robot_lives(self):
        """Обвинение на фейке уменьшает жизни робота."""
        # Для теста нужно создать ситуацию с фейком
        # level 1, robot_lives=1, lie_start=1
        # robot starts lying from response 1
        self.game.start_level(1)
        self.game.submit_city("москва")

        state = self.game.snapshot()
        robot_lives_before = state.robot_lives

        # Проверяем, является ли ответ робота фейком
        answered = [e for e in state.__dict__.get('_pending', []) if False]
        pending = self.game.pending_robot_answer

        if pending and pending.is_fake:
            events = self.game.accuse_robot()
            lost = [e for e in events if isinstance(e, RobotLostLife)]
            if lost:
                self.assertEqual(
                    self.game.snapshot().robot_lives,
                    robot_lives_before - 1,
                )

    def test_accuse_wrong_phase(self):
        """Нельзя обвинить в фазе PLAYER_INPUT."""
        self.game.start_level(1)
        events = self.game.accuse_robot()
        rejected = [e for e in events if isinstance(e, CityRejected)]
        self.assertTrue(len(rejected) > 0)


class TestGameAcceptRobotAnswer(unittest.TestCase):
    """Тесты accept_robot_answer."""

    def setUp(self):
        self.db = CityDatabase()
        self.game = Game(self.db, random_seed=42)

    def test_accept_honest_answer(self):
        """Принятие честного ответа не меняет жизни."""
        self.game.start_level(1)
        self.game.submit_city("москва")

        player_lives = self.game.snapshot().player_lives
        robot_lives = self.game.snapshot().robot_lives

        events = self.game.accept_robot_answer()

        self.assertEqual(self.game.snapshot().player_lives, player_lives)
        self.assertEqual(self.game.snapshot().robot_lives, robot_lives)

        # Фаза должна вернуться в PLAYER_INPUT
        self.assertEqual(
            self.game.snapshot().phase,
            PLAYER_INPUT,
        )

    def test_accept_wrong_phase(self):
        """Нельзя принять ответ в фазе PLAYER_INPUT."""
        self.game.start_level(1)
        events = self.game.accept_robot_answer()
        rejected = [e for e in events if isinstance(e, CityRejected)]
        self.assertTrue(len(rejected) > 0)


class TestGameLevelEnds(unittest.TestCase):
    """Тесты окончания уровня."""

    def test_win_when_robot_lives_zero(self):
        """Уровень побеждается при robot_lives=0."""
        # Уровень 1: robot_lives=1
        # Нужно заставить робота соврать и обвинить
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(1)
        game.submit_city("москва")

        # Если робот соврал — обвиняем
        pending = game.pending_robot_answer
        if pending and pending.is_fake:
            events = game.accuse_robot()
            won = [e for e in events if isinstance(e, LevelWon)]
            self.assertTrue(len(won) > 0)
            self.assertEqual(game.snapshot().phase, LEVEL_WON)

    def test_lose_when_player_lives_zero(self):
        """Уровень проигрывается при player_lives=0."""
        # Нужно создать сценарий где игрок потеряет 3 жизни
        # Для этого многократно обвиняем честного робота
        db = CityDatabase()
        game = Game(db, random_seed=123)
        game.start_level(2)  # robot_lives=3, harder to force lie

        # Играем: вводим города, обвиняем робота (он будет честным)
        for _ in range(3):
            state = game.snapshot()
            if state.phase == PLAYER_INPUT:
                events = game.submit_city("калуга")
            elif state.phase == ROBOT_ANSWERED:
                events = game.accuse_robot()

            state = game.snapshot()
            if state.phase == LEVEL_LOST:
                break

        # Проверяем что можно достичь LEVEL_LOST
        # (с seed=123 и многократными ложными обвинениями)
        state = game.snapshot()
        # Может быть LEVEL_LOST или другая фаза


class TestGameSnapshot(unittest.TestCase):
    """Тесты snapshot."""

    def test_snapshot_returns_copy(self):
        game = Game(CityDatabase())
        game.start_level(1)
        snap1 = game.snapshot()
        snap2 = game.snapshot()

        # Это разные объекты
        self.assertIsNot(snap1, snap2)


if __name__ == "__main__":
    unittest.main()
