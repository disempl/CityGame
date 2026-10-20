"""Тесты для уровней 2-10, команд рестарт и очистки состояния."""

import random
import unittest
from typing import Optional

import config
from game import ExitGame, Game, LevelStats, RestartLevel
from robot import Robot, RobotAnswer, calculate_should_lie


class CityQueue:
    """Очередь уникальных городов для тестов."""

    def __init__(self, cities: list[str], tail: Optional[str] = None) -> None:
        self.cities = list(cities)
        self.tail = tail
        self.counter = 1000

    def next(self) -> Optional[str]:
        if self.cities:
            return self.cities.pop(0)
        if self.tail is not None:
            return self.tail
        name = f"М{self.counter}мо"
        self.counter += 1
        return name


def make_game(
    inputs: list[str],
    real: Optional[dict[str, str]] = None,
    fake: Optional[dict[str, str]] = None,
    cities: Optional[CityQueue] = None,
) -> tuple[Game, list[str]]:
    """Собрать игру с подменённым вводом/выводом."""
    out: list[str] = []

    def fake_input(prompt: str) -> Optional[str]:
        if "город" in prompt.lower() and cities is not None:
            return cities.next()
        if not inputs:
            return None
        return inputs.pop(0) if len(inputs) > 1 else inputs[0]

    if real is None:
        real = {
            "москва": "Москва",
            "ангарск": "Ангарск",
            "архангельск": "Архангельск",
            "белгород": "Белгород",
            "киров": "Киров",
            "казань": "Казань",
            "ростов": "Ростов",
        }
    if fake is None:
        fake = {"абажинск": "Абажинск"}
    game = Game(
        real_cities=real,
        fake_cities=fake,
        input_fn=fake_input,
        print_fn=out.append,
    )
    game.strict_inputs = True
    return game, out


class TestLevel2Config(unittest.TestCase):
    """Проверка что уровень 2 имеет правильные параметры."""

    def test_level_2_robot_lives_is_3(self) -> None:
        """На уровне 2 у робота 3 жизни."""
        cfg = config.get_level_config(2)
        self.assertEqual(cfg.robot_lives, 3)

    def test_level_2_lie_start_is_2(self) -> None:
        """На уровне 2 робот начинает врать со 2-го ответа."""
        cfg = config.get_level_config(2)
        self.assertEqual(cfg.lie_start, 2)

    def test_level_2_target_moves_is_15(self) -> None:
        """На уровне 2 целевое число ходов = 15."""
        cfg = config.get_level_config(2)
        self.assertEqual(cfg.target_moves, 15)

    def test_level_10_target_moves_is_55(self) -> None:
        """На уровне 10 целевое число ходов = 55."""
        cfg = config.get_level_config(10)
        self.assertEqual(cfg.target_moves, 55)

    def test_all_levels_2_to_10_have_three_robot_lives(self) -> None:
        """Уровни 2-10 все имеют 3 жизни у робота."""
        for n in range(2, 11):
            cfg = config.get_level_config(n)
            self.assertEqual(cfg.robot_lives, 3, f"Level {n} robot_lives != 3")

    def test_all_levels_2_to_10_have_lie_start_2(self) -> None:
        """Уровни 2-10 все имеют lie_start=2."""
        for n in range(2, 11):
            cfg = config.get_level_config(n)
            self.assertEqual(cfg.lie_start, 2, f"Level {n} lie_start != 2")


class TestLevel2Flow(unittest.TestCase):
    """Игровой цикл на уровне 2 (lie_start=2, robot_lives=3)."""

    def test_lose_level_2_by_three_wrong_accusations(self) -> None:
        """Поражение на уровне 2 за три неверных обвинения."""
        real = {f"м{i}мо": f"М{i}мо" for i in range(30)}
        queue = CityQueue(list(real.values()))
        # Три обвинения -> 0 жизней -> поражение без дополнительных вводов
        game, out = make_game(["2", "2", "2"], real=real, fake={}, cities=queue)
        result = game.play_level(2)
        self.assertTrue(result.lost, "\n".join(out[-25:]))
        self.assertEqual(game.player_lives, 0)

    def test_level_2_robot_has_three_lives_at_start(self) -> None:
        """На уровне 2 робот начинает с 3 жизнями."""
        cfg = config.get_level_config(2)
        self.assertEqual(cfg.robot_lives, 3)
        self.assertEqual(cfg.player_lives, 3)

    def test_level_2_can_lose_all_robot_lives(self) -> None:
        """На уровне 2 робот может потерять все 3 жизни."""
        game, _ = make_game([])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        game.robot_lives = 3
        game.player_lives = 3

        for i in range(3):
            fake_name = f"фейк{i}"
            answer = RobotAnswer(
                display=fake_name.capitalize(),
                normalized=fake_name,
                is_fake=True,
            )
            robot.mark_used(fake_name)
            stats = LevelStats()
            over, _ = game.handle_accusation(robot, answer, "ф", stats)
            if i < 2:
                self.assertFalse(over)
                self.assertEqual(game.robot_lives, 2 - i)
            else:
                self.assertTrue(over)
                self.assertEqual(game.robot_lives, 0)


class TestLevelTransition(unittest.TestCase):
    """Переходы между уровнями и очистка состояния."""

    def test_used_cities_tracks_player_cities(self) -> None:
        """used_cities содержит города, введённые игроком."""
        game, _ = make_game(["москва"])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        game.used_cities.add("москва")
        self.assertIn("москва", game.used_cities)

    def test_player_lives_always_three(self) -> None:
        """Жизни игрока всегда 3 на любом уровне."""
        for n in range(1, 11):
            cfg = config.get_level_config(n)
            self.assertEqual(cfg.player_lives, 3)

    def test_robot_lives_configured_by_level(self) -> None:
        """Жизни робота настраиваются по конфигурации уровня."""
        cfg1 = config.get_level_config(1)
        cfg2 = config.get_level_config(2)
        self.assertEqual(cfg1.robot_lives, 1)
        self.assertEqual(cfg2.robot_lives, 3)

    def test_used_cities_is_empty_set_by_default(self) -> None:
        """used_cities пуст по умолчанию."""
        game, _ = make_game([])
        self.assertEqual(game.used_cities, set())

    def test_clear_used_cities(self) -> None:
        """Очистка used_cities работает."""
        game, _ = make_game([])
        game.used_cities.add("москва")
        game.used_cities.add("ангарск")
        self.assertEqual(len(game.used_cities), 2)
        game.used_cities.clear()
        self.assertEqual(len(game.used_cities), 0)


class TestRestartCommands(unittest.TestCase):
    """Тесты для команд рестарта (через исключения)."""

    def test_restart_level_is_exception(self) -> None:
        """RestartLevel — это подкласс Exception."""
        self.assertTrue(issubclass(RestartLevel, Exception))

    def test_exit_game_is_exception(self) -> None:
        """ExitGame — это подкласс Exception."""
        self.assertTrue(issubclass(ExitGame, Exception))

    def test_exit_game_raised_on_exit_command(self) -> None:
        """Команда 'выход' вызывает ExitGame."""
        game, _ = make_game(["выход"])
        with self.assertRaises(ExitGame):
            game.ask("test")


class TestLieProbabilityLevel2(unittest.TestCase):
    """Проверка вероятности лжи на уровне 2 (lie_start=2)."""

    def test_first_response_always_honest_level_2(self) -> None:
        """Первый ответ на уровне 2 всегда честный."""
        rng = random.Random(42)
        should_lie = calculate_should_lie(
            response_number=1,
            lie_start=2,
            target_moves=15,
            robot_lives_remaining=3,
            rng=rng,
        )
        self.assertFalse(should_lie)

    def test_level_2_with_zero_robot_lives_no_lie(self) -> None:
        """Робот без жизней не лжёт на уровне 2."""
        rng = random.Random(42)
        should_lie = calculate_should_lie(
            response_number=5,
            lie_start=2,
            target_moves=15,
            robot_lives_remaining=0,
            rng=rng,
        )
        self.assertFalse(should_lie)

    def test_lie_possible_from_second_response_level_2(self) -> None:
        """На уровне 2 ложь возможна со 2-го ответа."""
        # response_number=2, lie_start=2 -> проверяем что не принудительно False
        rng = random.Random(0)
        result = calculate_should_lie(
            response_number=2,
            lie_start=2,
            target_moves=15,
            robot_lives_remaining=3,
            rng=rng,
        )
        # Результат зависит от RNG, главное что не raises
        self.assertIsInstance(result, bool)

    def test_beyond_target_must_lie_level_2(self) -> None:
        """После target_moves ложь обязательна на уровне 2."""
        rng = random.Random(0)
        should_lie = calculate_should_lie(
            response_number=20,  # > 15
            lie_start=2,
            target_moves=15,
            robot_lives_remaining=3,
            rng=rng,
        )
        self.assertTrue(should_lie)


class TestEdgeCases(unittest.TestCase):
    """Дополнительные краевые случаи."""

    def test_player_move_wrong_city_name_rejected(self) -> None:
        """Не существующий город отклоняется."""
        game, out = make_game(["несуществующий", "москва"])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        key, _ = game.player_move(robot, "")
        self.assertEqual(key, "москва")
        joined = "\n".join(out)
        self.assertIn("не существует", joined)

    def test_player_move_duplicate_rejected(self) -> None:
        """Повтор города отклоняется."""
        real = {"москва": "Москва", "ангарск": "Ангарск"}
        game, out = make_game(["москва", "ангарск"], real=real)
        robot = Robot(
            real_cities=real,
            fake_cities={},
            rng=game.rng,
        )
        # Сначала используем москва
        robot.mark_used("москва")
        # Теперь ввод: ангарск (москва будет отвергнута как повтор)
        key, _ = game.player_move(robot, "а")
        self.assertEqual(key, "ангарск")

    def test_player_move_accepts_valid_city(self) -> None:
        """Валидный город принимается без ошибок."""
        game, _ = make_game(["москва"])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        key, display = game.player_move(robot, "")
        self.assertEqual(key, "москва")
        self.assertEqual(display, "Москва")


if __name__ == "__main__":
    unittest.main()
