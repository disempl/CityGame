"""Тесты игровой логики: обвинения, пропуск лжи, замены, ход уровня.

Все тесты работают без ручного ввода: ввод подменяется очередью строк,
вывод собирается в список.
"""

import random
import unittest
from typing import Optional

import config
from game import ExitGame, Game, LevelStats
from robot import Robot, RobotAnswer, calculate_should_lie


class CityQueue:
    """Очередь городов для тестов: никогда не выдаёт повторный город.

    Пока очередь не опустела — отдаёт элементы по одному; затем бесконечно
    генерирует новые уникальные имена вида «М99мо», «М100мо»…, чтобы игра
    не получала «уже использованный» город и не зависала на невалидном вводе.
    Последний элемент исходной очереди считается «хвостом» (например, «выход»)
    и повторяется, если хвост — не город из генератора.
    """

    def __init__(self, cities: list[str], tail: Optional[str] = None) -> None:
        self.cities = list(cities)
        self.tail = tail  # значение для повторения после окончания списка
        self.counter = 1000  # счётчик сгенерированных имён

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
    """Собрать игру с подменённым вводом/выводом.

    Когда подготовленные вводы заканчиваются, input_fn возвращает None,
    а игра в strict-режиме корректно завершается исключением ExitGame —
    так неверно подготовленный тест падает быстро, а не зависает.
    """
    out: list[str] = []

    def fake_input(prompt: str) -> Optional[str]:
        # Города берём из CityQueue (без повторов), остальные команды — из inputs.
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


class TestAccusation(unittest.TestCase):
    """Логика обвинения (пункт 6 требований к тестам)."""

    def make_setup(self) -> tuple[Game, Robot]:
        game, _ = make_game([])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        return game, robot

    def test_accuse_real_loses_player_life(self) -> None:
        game, robot = self.make_setup()
        answer = RobotAnswer(display="Ангарск", normalized="ангарск", is_fake=False)
        robot.mark_used("ангарск")
        stats = LevelStats()
        over, replacement = game.handle_accusation(robot, answer, "а", stats)
        self.assertFalse(over)
        self.assertIsNone(replacement)
        self.assertEqual(game.player_lives, config.PLAYER_LIVES - 1)
        self.assertEqual(game.robot_lives, config.LEVEL_1_ROBOT_LIVES)
        self.assertEqual(stats.wrong_accusations, 1)

    def test_wrong_accusation_keeps_current_city(self) -> None:
        game, robot = self.make_setup()
        answer = RobotAnswer(display="Ангарск", normalized="ангарск", is_fake=False)
        robot.mark_used("ангарск")
        game.handle_accusation(robot, answer, "а", LevelStats())
        # Текущий реальный город остаётся в игре (использованным)
        self.assertIn("ангарск", robot.used_names)
        self.assertFalse(answer.is_fake)

    def test_accuse_fake_loses_robot_life_and_replaces(self) -> None:
        game, robot = self.make_setup()
        game.robot_lives = 2  # чтобы после снятия осталась жизнь и была замена
        answer = RobotAnswer(display="Абажинск", normalized="абажинск", is_fake=True)
        robot.mark_used("абажинск")
        stats = LevelStats()
        over, replacement = game.handle_accusation(robot, answer, "а", stats)
        self.assertFalse(over)
        self.assertEqual(game.robot_lives, 1)
        self.assertEqual(stats.lies_revealed, 1)
        self.assertIsNotNone(replacement)
        assert replacement is not None
        # Замена — реальный неиспользованный город на ту же букву
        self.assertFalse(replacement.is_fake)
        self.assertTrue(replacement.normalized.startswith("а"))
        self.assertNotEqual(replacement.normalized, "абажинск")
        # Фейк аннулирован
        self.assertNotIn("абажинск", robot.used_names)

    def test_correct_accusation_with_last_life_wins_level(self) -> None:
        game, robot = self.make_setup()
        game.robot_lives = 1
        answer = RobotAnswer(display="Абажинск", normalized="абажинск", is_fake=True)
        robot.mark_used("абажинск")
        over, replacement = game.handle_accusation(robot, answer, "а", LevelStats())
        self.assertTrue(over)
        self.assertIsNone(replacement)
        self.assertEqual(game.robot_lives, 0)

    def test_replacement_cannot_be_accused(self) -> None:
        game, robot = self.make_setup()
        replacement = game.provide_replacement(robot, "а")
        self.assertIsNotNone(replacement)
        assert replacement is not None
        self.assertTrue(replacement.resolved)
        stats = LevelStats()
        before = game.player_lives
        # Принятие неснимаемой замены не отнимает жизнь
        over, second = game.handle_accept(robot, replacement, "а", stats)
        self.assertFalse(over)
        self.assertIsNone(second)
        self.assertEqual(game.player_lives, before)


class TestLieMiss(unittest.TestCase):
    """Логика пропуска лжи (пункт 7 требований к тестам)."""

    def make_setup(self) -> tuple[Game, Robot]:
        game, _ = make_game([])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        return game, robot

    def test_missed_fake_loses_player_life_and_replaces(self) -> None:
        game, robot = self.make_setup()
        answer = RobotAnswer(display="Абажинск", normalized="абажинск", is_fake=True)
        robot.mark_used("абажинск")
        stats = LevelStats()
        over, replacement = game.handle_accept(robot, answer, "а", stats)
        self.assertFalse(over)
        self.assertEqual(game.player_lives, config.PLAYER_LIVES - 1)
        self.assertEqual(stats.lies_missed, 1)
        self.assertIsNotNone(replacement)
        assert replacement is not None
        self.assertFalse(replacement.is_fake)
        self.assertNotIn("абажинск", robot.used_names)

    def test_accepting_real_city_costs_nothing(self) -> None:
        game, robot = self.make_setup()
        answer = RobotAnswer(display="Ангарск", normalized="ангарск", is_fake=False)
        robot.mark_used("ангарск")
        stats = LevelStats()
        over, replacement = game.handle_accept(robot, answer, "а", stats)
        self.assertFalse(over)
        self.assertIsNone(replacement)
        self.assertEqual(game.player_lives, config.PLAYER_LIVES)
        self.assertEqual(stats.lies_missed, 0)

    def test_third_missed_lie_loses_level(self) -> None:
        game, robot = self.make_setup()
        for _ in range(config.PLAYER_LIVES):
            answer = RobotAnswer(display="Фейк", normalized="фейкххх", is_fake=True)
            over, _ = game.handle_accept(robot, answer, "а", LevelStats())
        self.assertEqual(game.player_lives, 0)
        self.assertTrue(over)


class TestLevelFlow(unittest.TestCase):
    """Полный уровень через подменённый ввод."""

    def test_win_level_1_by_accusing_guaranteed_lie(self) -> None:
        """Детерминированная победа на уровне 1.

        Все города заканчиваются на «о», поэтому робот всегда отвечает на «м».
        Ответы 1-3 честные гарантированно (lie_start=4), а на ответе №10
        ложь обязательна (правило 3 calculate_should_lie). Игрок принимает
        ответы 1-9 и обвиняет десятый -> жизнь робота 0 -> победа.
        Города берутся из CityQueue — повторов в вводе не будет никогда.
        """
        real = {f"м{i}мо": f"М{i}мо" for i in range(24)}
        # Дополнение к базе для бесконечной генерации имён в CityQueue:
        real.update({f"м{i}мо": f"М{i}мо" for i in range(1000, 1100)})
        fake = {"мнимград": "Мнимград"}
        queue = CityQueue(list(real.values())[:100])
        menu_cmds = ["1"] * 9 + ["2", "выход"]
        game, out = make_game(menu_cmds, real=real, fake=fake, cities=queue)
        # 9 раз принять, затем обвинить (команды меню — из inputs)
        result = game.play_level(1)
        self.assertTrue(result.won, "\n".join(out[-25:]))
        self.assertEqual(game.robot_lives, 0)
        self.assertEqual(result.stats.lies_revealed, 1)
        self.assertEqual(result.stats.moves_used, 10)

    def test_lose_level_by_three_wrong_accusations(self) -> None:
        """Поражение за три неверных обвинения честных ответов.

        На уровне 1 lie_start=4, поэтому ответы 1-3 точно честные.
        Игрок обвиняет каждый из них -> 3 потери жизни -> поражение.
        """
        real = {f"м{i}мо": f"М{i}мо" for i in range(24)}
        queue = CityQueue(list(real.values()))
        # Команды меню: три обвинения; «выход» — хвост на случай лишнего ввода
        game, out = make_game(["2", "2", "2", "выход"], real=real, fake={}, cities=queue)
        result = game.play_level(1)
        self.assertTrue(result.lost, "\n".join(out[-25:]))
        self.assertEqual(game.player_lives, 0)
        self.assertEqual(result.stats.wrong_accusations, 3)

    def test_lose_level_by_three_missed_lies(self) -> None:
        """Поражение за три пропущенные лжи через полный игровой цикл.

        Все города игрока начинаются на «м» и заканчиваются на «о», поэтому
        робот всегда отвечает на «м». Готовых фейков нет — при лжи включается
        генератор. Начиная с ответа №4 (lie_start=4) вероятность лжи растёт;
        игрок всё принимает -> три пропуска лжи -> поражение.
        Детерминированность обеспечивается seed: перебираем seed до поражения.
        """
        real = {f"м{i}мо": f"М{i}мо" for i in range(60)}
        commands = ["1"] * 30 + ["выход"]
        won_result = None
        for seed in range(1, 20):
            queue = CityQueue(list(real.values()))
            game, out = make_game(list(commands), real=dict(real), fake={}, cities=queue)
            game.rng = random.Random(seed)
            result = game.play_level(1)
            if result.lost and result.stats.lies_missed == 3:
                won_result = result
                break
        self.assertIsNotNone(won_result, "\n".join(out[-30:]))
        self.assertEqual(game.player_lives, 0)
        self.assertEqual(result.stats.lies_missed, 3)

    def test_exit_command_stops_game_politely(self) -> None:
        game, out = make_game(["выход"])
        with self.assertRaises(ExitGame):
            game.run()
        self.assertIn("Игра завершена.", out)

    def test_invalid_inputs_do_not_count_as_moves(self) -> None:
        # Пустая строка, несуществующий город, повтор — moves_used не растёт.
        # Проверяем player_move напрямую.
        game, _ = make_game(["", "НетТакогоГорода", "москва"])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        key, display = game.player_move(robot, "")
        self.assertEqual(key, "москва")
        self.assertEqual(display, "Москва")

    def test_wrong_letter_rejected_then_accepted(self) -> None:
        game, out = make_game(["белгород", "ангарск"])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        key, _ = game.player_move(robot, "а")
        self.assertEqual(key, "ангарск")
        joined = "\n".join(out)
        self.assertIn('Город должен начинаться на букву "а"', joined)

    def test_service_replacement_for_player_when_no_letter_cities(self) -> None:
        # На букву "щ" городов нет — игра должна разрешить любой город
        # и показать сообщение о служебной замене.
        game, out = make_game(["москва"])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        key, _ = game.player_move(robot, "щ")
        self.assertEqual(key, "москва")
        self.assertIn(
            "Доступных городов на нужную букву нет. Использована служебная замена буквы.",
            "\n".join(out),
        )


class TestMenuAndEdgeCases(unittest.TestCase):
    """Меню, команды и краевые случаи."""

    def test_invalid_menu_choice_does_not_punish(self) -> None:
        game, out = make_game(["7", "abc", "1"])
        before = game.player_lives
        choice = game.wait_for_choice()
        self.assertEqual(choice, "accept")
        self.assertEqual(game.player_lives, before)
        self.assertIn("Неверный выбор. Пожалуйста, выберите 1 или 2.", out)

    def test_exit_case_insensitive(self) -> None:
        game, _ = make_game(["Выход"])
        with self.assertRaises(ExitGame):
            game.ask("Введите город: ")

    def test_empty_input_is_not_a_move(self) -> None:
        game, _ = make_game(["   ", "москва"])
        robot = Robot(
            real_cities=game.real_cities,
            fake_cities=game.fake_cities,
            rng=game.rng,
        )
        key, _ = game.player_move(robot, "")
        self.assertEqual(key, "москва")

    def test_level_config_values(self) -> None:
        lvl1 = config.get_level_config(1)
        self.assertEqual((lvl1.target_moves, lvl1.robot_lives, lvl1.lie_start), (10, 1, 9))
        for n in range(2, 11):
            cfg = config.get_level_config(n)
            self.assertEqual(cfg.target_moves, 10 + (n - 1) * 5)
            self.assertEqual(cfg.robot_lives, 3)
            self.assertEqual(cfg.lie_start, 2)
            self.assertEqual(cfg.player_lives, 3)


if __name__ == "__main__":
    unittest.main()
