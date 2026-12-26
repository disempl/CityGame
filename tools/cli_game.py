"""Интерактивная текстовая версия игры «Города против робота» поверх core/.

«Голая» версия без pygame, звука и CRT: те же правила, тот же робот,
но запускается в терминале. Предназначена для игры и тестирования
механик агентом и автором (карточка task/in-progress/0007-headless-play.md).

Запуск:
    python tools/cli_game.py [--seed N] [--level N]

Команды в фазе ввода города:
    <название>        — назвать город
    h / подсказка     — использовать подсказку
    q / выход         — выйти из игры
Команды после ответа робота:
    Enter / accept    — принять ответ
    1 / обвинить      — предъявить обвинение
    q / выход         — выйти из игры
"""

from __future__ import annotations

import argparse
import os
import sys

# Позволяем запуск из корня репозитория без установки пакета
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
    GAME_FINISHED,
)
from core import events as ev

LAST_LEVEL = 10
HINT_COMMANDS = {"h", "подсказка", "tab"}
QUIT_COMMANDS = {"q", "выход", "exit", "quit"}
ACCEPT_COMMANDS = {"", "accept", "принять", "0"}
ACCUSE_COMMANDS = {"1", "accuse", "обвинить", "обвинение"}


def print_events(events: list, prefix: str = "  ") -> None:
    """Печатает события для игрока.

    ВАЖНО: не раскрывает is_fake / robot_is_fake — игроку нельзя
    показывать, был ли ответ робота ложью (честность механики, UX.md §5).
    """
    for e in events:
        if isinstance(e, ev.CityRejected):
            print(f"{prefix}[ОТКАЗ] {e.message}")
        elif isinstance(e, ev.LevelStarted):
            print(f"{prefix}[СМЕНА {e.level_number}] {e.message}")
            print(f"{prefix}  Жизни: инспектор {e.player_lives}, "
                  f"робот {e.robot_lives}. Ходов: {e.target_moves}. "
                  f"Подсказок: {e.hints_remaining}")
        elif isinstance(e, ev.CityAccepted):
            print(f"{prefix}[ХОД {e.moves_used}] Вы: {e.city_display}")
        elif isinstance(e, ev.RobotAnswered):
            print(f"{prefix}ТИ-47: {e.display_name}")
        elif isinstance(e, ev.HintUsed):
            print(f"{prefix}[ПОДСКАЗКА, осталось {e.hints_remaining}] "
                  f"{e.message}")
        elif isinstance(e, ev.HintUnavailable):
            print(f"{prefix}[ПОДСКАЗКА] {e.message}")
        elif isinstance(e, ev.LieExposed):
            print(f"{prefix}[ЛОЖЬ РАСКРЫТА] {e.lie_display_name}")
        elif isinstance(e, ev.LieMissed):
            print(f"{prefix}[ПРОПУЩЕНА ЛОЖЬ] {e.lie_display_name}")
        elif isinstance(e, ev.WrongAccusation):
            print(f"{prefix}[ОБВИНЕНИЕ НЕ ПОДТВЕРДИЛОСЬ]")
        elif isinstance(e, ev.PlayerLostLife):
            print(f"{prefix}Жизни инспектора: {e.lives_remaining}")
        elif isinstance(e, ev.RobotLostLife):
            print(f"{prefix}Жизни робота: {e.lives_remaining}")
        elif isinstance(e, ev.LevelWon):
            print(f"{prefix}[СМЕНА {e.level_number} ПОБЕЖДАНА] {e.message}")
        elif isinstance(e, ev.LevelLost):
            print(f"{prefix}[СМЕНА {e.level_number} ПРОИГРАНА] {e.message}")
        elif isinstance(e, ev.ArchiveExhausted):
            print(f"{prefix}[АРХИВ ИСТОЩЁН] {e.message}")
        elif isinstance(e, ev.GameFinished):
            print(f"{prefix}[ИГРА ЗАВЕРШЕНА] {e.message}")
        elif isinstance(e, ev.ChoiceRequired):
            # Намеренно без robot_is_fake
            print(f"{prefix}Выберите: принять ответ или обвинить робота.")
        elif isinstance(e, ev.ChoiceResolved):
            print(f"{prefix}{e.message}")
        else:
            print(f"{prefix}{e}")


def render_header(game: Game) -> None:
    """Печатает текущее состояние игры."""
    s = game.state
    letter = s.required_letter.upper() if s.required_letter else "—"
    print("-" * 60)
    print(f"СМЕНА {s.level}/{LAST_LEVEL} | Ход {s.moves_used}/{s.target_moves}"
          f" | Жизни: вы {s.player_lives}, робот {s.robot_lives}"
          f" | Подсказки: {s.hints_remaining} | Буква: {letter}")
    if s.last_player_city:
        print(f"Вы: {s.last_player_city}")
    if s.last_robot_answer:
        print(f"ТИ-47: {s.last_robot_answer}")
    if s.last_hint:
        print(f"Подсказка: {s.last_hint}")
    print(f">>> {s.message}")
    for line in s.log:
        print(f"    {line}")
    print("-" * 60)


def play(game: Game) -> int:
    """Игровой цикл. Возвращает 0 (выход из игры) или 1 (игра завершена)."""
    while True:
        phase = game.state.phase

        if phase == PLAYER_INPUT:
            render_header(game)
            try:
                cmd = input("Ваш ход (город / h — подсказка / q — выход): ").strip()
            except EOFError:
                print("\n(ввод закончился) Выход.")
                return 0
            low = cmd.lower()
            if low in QUIT_COMMANDS:
                print("Выход из игры.")
                return 0
            if low in HINT_COMMANDS:
                print_events(game.use_hint())
                continue
            if not cmd:
                print("  [ОТКАЗ] ВВЕДИТЕ ГОРОД")
                continue
            print_events(game.submit_city(cmd))

        elif phase == ROBOT_ANSWERED:
            render_header(game)
            try:
                cmd = input("Enter — принять | 1 — обвинить | q — выход: ").strip()
            except EOFError:
                print("\n(ввод закончился) Выход.")
                return 0
            low = cmd.lower()
            if low in QUIT_COMMANDS:
                print("Выход из игры.")
                return 0
            if low in ACCUSE_COMMANDS:
                print_events(game.accuse_robot())
            elif low in ACCEPT_COMMANDS:
                print_events(game.accept_robot_answer())
            else:
                print("  Не понял команду. Enter — принять, 1 — обвинить.")

        elif phase == LEVEL_WON:
            render_header(game)
            if game.state.level >= LAST_LEVEL:
                game.state.phase = GAME_FINISHED
                game.state.available_actions = ["ВЫЙТИ"]
                print("\n=== ФИНАЛЬНЫЙ ПРОТОКОЛ ===")
                print("ТИ-47 разоблачён. Архив топонимов восстановлен.")
                print("Спасибо за смену, инспектор.")
                return 1
            try:
                cmd = input("Enter — следующая смена | q — выход: ").strip()
            except EOFError:
                print("\n(ввод закончился) Выход.")
                return 0
            if cmd.lower() in QUIT_COMMANDS:
                return 0
            print_events(game.start_level(game.state.level + 1))

        elif phase == LEVEL_LOST:
            render_header(game)
            try:
                cmd = input("Enter — повторить смену | q — выход: ").strip()
            except EOFError:
                print("\n(ввод закончился) Выход.")
                return 0
            if cmd.lower() in QUIT_COMMANDS:
                return 0
            print_events(game.start_level(game.state.level))

        else:
            print(f"[ОШИБКА] Неизвестная фаза: {phase!r}")
            return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Текстовая версия игры")
    parser.add_argument("--seed", type=int, default=None,
                        help="сид случайности (по умолчанию — случайный)")
    parser.add_argument("--level", type=int, default=1,
                        help="номер стартовой смены (1-10)")
    args = parser.parse_args()

    db = CityDatabase()
    if not db.real_cities or not db.fake_cities:
        print("ОШИБКА: словари городов пусты или не найдены "
              "(data/cities_ru.txt, data/fakes_ru.txt).")
        return 2

    game = Game(db, random_seed=args.seed)
    print("ГОРОДА ПРОТИВ РОБОТА — текстовый режим (без CRT и звука)")
    print_events(game.start_level(args.level))
    return play(game)


if __name__ == "__main__":
    sys.exit(main())