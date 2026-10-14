"""Точка входа консольной игры «Города против робота».

Запуск: python main.py
"""

from city_utils import load_game_data
from game import ExitGame, Game


def main() -> int:
    """Загрузить данные и запустить игру. Вернуть код завершения."""
    try:
        real_cities, fake_cities = load_game_data()
    except SystemExit as error:
        # Понятная ошибка о файле данных уже содержится в сообщении
        print(error)
        return 1

    game = Game(real_cities=real_cities, fake_cities=fake_cities)
    print("Добро пожаловать в игру «Города против робота»!")
    print("Правила простые: называйте российский город, а робот продолжит")
    print("игру по последней букве. Но иногда робот будет врать — следите за ним!")
    try:
        game.run()
    except (EOFError, KeyboardInterrupt):
        # Обрыв ввода или Ctrl+C — вежливый выход
        print("\nИгра завершена.")
    except ExitGame:
        # Вежливый выход уже напечатан в game.ask
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
