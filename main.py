"""Точка входа консольной игры «Города против робота».

Запуск обычного (потокового) режима:   python main.py
Запуск экранного curses-режима:         python main.py --curses  (или -c)
Запуск Pygame-режима:                   python main.py --pygame  (или -p)
Самопроверка визуала:                   python main.py --self-test
"""

import argparse
import logging

# Базовая настройка логирования — доступна в console/curses/pygame режимах
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)


def parse_args() -> argparse.Namespace:
    """Разобрать аргументы командной строки."""
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Консольная игра «Города против робота».",
    )
    parser.add_argument(
        "-c", "--curses",
        action="store_true",
        help="запустить экранный интерфейс на curses вместо потокового вывода",
    )
    parser.add_argument(
        "-p", "--pygame",
        action="store_true",
        help="запустить игру с pygame-интерфейсом",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="автоматическая проверка визуала (проходит все экраны без ввода)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="включить подробное логирование визуала (logs/visual.log)",
    )
    return parser.parse_args()


def main() -> int:
    """Загрузить данные и запустить игру в выбранном режиме. Код завершения."""
    args = parse_args()

    # Настройка логгера визуала (если --verbose)
    if args.verbose:
        import os
        os.makedirs("logs", exist_ok=True)
        visual_logger = logging.getLogger("citygame.visual")
        visual_logger.setLevel(logging.INFO)  # INFO для production
        visual_logger.propagate = False  # не дублировать в root logger (stdout)
        # RotatingFileHandler — ограничивает размер файла (5 МБ * 3)
        from logging.handlers import RotatingFileHandler
        fh = RotatingFileHandler(
            "logs/visual.log", encoding="utf-8",
            maxBytes=5 * 1024 * 1024, backupCount=3,
        )
        fh.setLevel(logging.INFO)
        fmt = logging.Formatter(
            "%(asctime)s | %(name)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        fh.setFormatter(fmt)
        visual_logger.addHandler(fh)
        visual_logger.info("Логирование визуала включено (verbose)")

    # Режим самопроверки визуала — не требует игровой логики
    if args.self_test:
        from tests.test_visual_selftest import run_visual_selftest
        result = run_visual_selftest()
        return 0 if result else 1

    from city_utils import load_game_data
    from game import ExitGame, Game, RestartGame, AutoTest, StartGame

    def run_game() -> int:
        """Загрузить данные и запустить игру в выбранном режиме."""
        try:
            real_cities, fake_cities = load_game_data()
        except Exception as error:
            # DataLoadError (и другие) — понятная ошибка о файле данных
            print(error)
            return 1

        game = Game(real_cities=real_cities, fake_cities=fake_cities)

        if args.curses:
            # Экранный режим: вся отрисовка идёт через ui.curses_ui
            from ui.curses_ui import main_curses
            try:
                main_curses(game)
            except KeyboardInterrupt:
                pass
            except ExitGame:
                pass
            except StartGame:
                pass
            return 0

        if args.pygame:
            # Pygame-режим: графический интерфейс
            from ui.pygame_crt import pygame_session_crt
            try:
                pygame_session_crt(game)
            except KeyboardInterrupt:
                pass
            except ExitGame:
                pass
            except StartGame:
                pass
            return 0

        try:
            game.run()
        except (EOFError, KeyboardInterrupt):
            # Обрыв ввода или Ctrl+C — вежливый выход
            print("\nИгра завершена.")
        except ExitGame:
            # Вежливый выход уже напечатан в game.ask
            pass
        except StartGame:
            # Экран приветствия уже показан
            pass
        return 0

    try:
        return run_game()
    except RestartGame:
        # Полный перезапуск: загружаем данные заново и запускаем сначала
        return run_game()
    except AutoTest:
        # Запуск автотестирования
        from auto_test import run_auto_test
        real_cities, fake_cities = load_game_data()
        run_auto_test(real_cities=real_cities, fake_cities=fake_cities)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
