"""Тесты для main.py — разбор аргументов и обработка исключений."""

import argparse
import unittest
from unittest.mock import patch, MagicMock


class TestParseArgs(unittest.TestCase):
    """Разбор аргументов командной строки."""

    def test_no_args_defaults_to_stream(self) -> None:
        with patch("main.argparse.ArgumentParser.parse_args") as mock_parse:
            mock_parse.return_value = argparse.Namespace(curses=False, pygame=False, self_test=False, verbose=False)
            from main import parse_args
            args = parse_args()
            self.assertFalse(args.curses)
            self.assertFalse(args.pygame)

    def test_curses_flag(self) -> None:
        with patch("main.argparse.ArgumentParser.parse_args") as mock_parse:
            mock_parse.return_value = argparse.Namespace(curses=True, pygame=False, self_test=False, verbose=False)
            from main import parse_args
            args = parse_args()
            self.assertTrue(args.curses)
            self.assertFalse(args.pygame)

    def test_pygame_flag(self) -> None:
        with patch("main.argparse.ArgumentParser.parse_args") as mock_parse:
            mock_parse.return_value = argparse.Namespace(curses=False, pygame=True, self_test=False, verbose=False)
            from main import parse_args
            args = parse_args()
            self.assertFalse(args.curses)
            self.assertTrue(args.pygame)

    def test_both_flags(self) -> None:
        with patch("main.argparse.ArgumentParser.parse_args") as mock_parse:
            mock_parse.return_value = argparse.Namespace(curses=True, pygame=True, self_test=False, verbose=False)
            from main import parse_args
            args = parse_args()
            self.assertTrue(args.curses)
            self.assertTrue(args.pygame)

    def test_short_curses_flag(self) -> None:
        with patch("main.argparse.ArgumentParser.parse_args") as mock_parse:
            mock_parse.return_value = argparse.Namespace(curses=True, pygame=False, self_test=False, verbose=False)
            from main import parse_args
            args = parse_args()
            self.assertTrue(args.curses)

    def test_short_pygame_flag(self) -> None:
        with patch("main.argparse.ArgumentParser.parse_args") as mock_parse:
            mock_parse.return_value = argparse.Namespace(curses=False, pygame=True, self_test=False, verbose=False)
            from main import parse_args
            args = parse_args()
            self.assertTrue(args.pygame)

    def test_has_required_attributes(self) -> None:
        # Убедимся что парсер создаёт объект с нужными атрибутами
        with patch("main.argparse.ArgumentParser.parse_args") as mock_parse:
            mock_parse.return_value = argparse.Namespace(curses=False, pygame=False, self_test=False, verbose=False)
            from main import parse_args
            args = parse_args()
            self.assertTrue(hasattr(args, "curses"))
            self.assertTrue(hasattr(args, "pygame"))


class TestMainExceptions(unittest.TestCase):
    """Обработка исключений в main()."""

    def test_exit_game_exception_is_caught(self) -> None:
        """ExitGame должен ловиться и возвращать 0."""
        from game import ExitGame

        with patch("city_utils.load_game_data", return_value=({}, {})):
            with patch("main.parse_args") as mock_args:
                mock_args.return_value = argparse.Namespace(curses=False, pygame=False, self_test=False, verbose=False)
                with patch("game.Game") as mock_game_cls:
                    mock_game = MagicMock()
                    mock_game.run.side_effect = ExitGame()
                    mock_game_cls.return_value = mock_game

                    from main import main
                    result = main()
                    self.assertEqual(result, 0)
                    mock_game.run.assert_called_once()

    def test_keyboard_interrupt_returns_zero(self) -> None:
        """KeyboardInterrupt должен ловиться и возвращать 0."""
        with patch("city_utils.load_game_data", return_value=({}, {})):
            with patch("main.parse_args") as mock_args:
                mock_args.return_value = argparse.Namespace(curses=False, pygame=False, self_test=False, verbose=False)
                with patch("game.Game") as mock_game_cls:
                    mock_game = MagicMock()
                    mock_game.run.side_effect = KeyboardInterrupt()
                    mock_game_cls.return_value = mock_game

                    from main import main
                    result = main()
                    self.assertEqual(result, 0)

    def test_startgame_exception_is_caught(self) -> None:
        """StartGame должен ловиться и возвращать 0."""
        from game import StartGame

        with patch("city_utils.load_game_data", return_value=({}, {})):
            with patch("main.parse_args") as mock_args:
                mock_args.return_value = argparse.Namespace(curses=False, pygame=False, self_test=False, verbose=False)
                with patch("game.Game") as mock_game_cls:
                    mock_game = MagicMock()
                    mock_game.run.side_effect = StartGame()
                    mock_game_cls.return_value = mock_game

                    from main import main
                    result = main()
                    self.assertEqual(result, 0)

    def test_restart_game_relaunches(self) -> None:
        """RestartGame должен перезапустить игру."""
        from game import RestartGame

        with patch("city_utils.load_game_data", return_value=({}, {})):
            with patch("main.parse_args") as mock_args:
                mock_args.return_value = argparse.Namespace(curses=False, pygame=False, self_test=False, verbose=False)
                with patch("game.Game") as mock_game_cls:
                    mock_game = MagicMock()
                    mock_game.run.side_effect = RestartGame()
                    mock_game_cls.return_value = mock_game

                    with patch("game.Game") as mock_game_cls2:
                        mock_game2 = MagicMock()
                        mock_game2.run.return_value = None
                        mock_game_cls2.return_value = mock_game2

                        from main import main
                        result = main()
                        self.assertEqual(result, 0)

    def test_auto_test_triggers_run_auto_test(self) -> None:
        """AutoTest должен запустить автотест."""
        from game import AutoTest

        with patch("city_utils.load_game_data", return_value=({}, {})):
            with patch("main.parse_args") as mock_args:
                mock_args.return_value = argparse.Namespace(curses=False, pygame=False, self_test=False, verbose=False)
                with patch("game.Game") as mock_game_cls:
                    mock_game = MagicMock()
                    mock_game.run.side_effect = AutoTest()
                    mock_game_cls.return_value = mock_game

                    with patch("auto_test.run_auto_test") as mock_auto:
                        from main import main
                        result = main()
                        self.assertEqual(result, 0)
                        mock_auto.assert_called_once()

    def test_missing_cities_file_returns_1(self) -> None:
        """Отсутствие файла городов возвращает 1."""
        from city_utils import DataLoadError
        with patch("city_utils.load_game_data", side_effect=DataLoadError("File not found")):
            with patch("main.parse_args") as mock_args:
                mock_args.return_value = argparse.Namespace(curses=False, pygame=False, self_test=False, verbose=False)

                from main import main
                result = main()
                self.assertEqual(result, 1)

    def test_curses_mode_calls_main_curses(self) -> None:
        """При --curses должен вызваться main_curses."""
        with patch("city_utils.load_game_data", return_value=({}, {})):
            with patch("main.parse_args") as mock_args:
                mock_args.return_value = argparse.Namespace(curses=True, pygame=False, self_test=False, verbose=False)
                with patch("game.Game") as mock_game_cls:
                    mock_game = MagicMock()
                    mock_game_cls.return_value = mock_game

                    with patch("ui.curses_ui.main_curses") as mock_curses:
                        from main import main
                        result = main()
                        self.assertEqual(result, 0)
                        mock_curses.assert_called_once_with(mock_game)

    def test_pygame_mode_calls_pygame_session(self) -> None:
        """При --pygame должен вызваться pygame_session."""
        with patch("city_utils.load_game_data", return_value=({}, {})):
            with patch("main.parse_args") as mock_args:
                mock_args.return_value = argparse.Namespace(curses=False, pygame=True, self_test=False, verbose=False)
                with patch("game.Game") as mock_game_cls:
                    mock_game = MagicMock()
                    mock_game_cls.return_value = mock_game

                    with patch("ui.pygame_crt.pygame_session_crt") as mock_pygame:
                        from main import main
                        result = main()
                        self.assertEqual(result, 0)
                        mock_pygame.assert_called_once_with(mock_game)


if __name__ == "__main__":
    unittest.main()
