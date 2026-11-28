"""Headless-тест Задачи 5: дилей 'задумался' перед ответом робота."""
import sys
import os
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.controller import Controller, ROBOT_THINKING
from core.database import CityDatabase
from core.game import Game
from core.game_state import PLAYER_INPUT


def main():
    print("=== ЗАДАЧА 5: РОБОТ АНАЛИЗИРУЕТ ===\n")

    # Тест 1: в недетерминированном режиме — ROBOT_THINKING
    print("Тест 1: Недетерминированный режим")
    db = CityDatabase()
    game = Game(db, random_seed=42)
    controller = Controller(game)
    controller.start_level(1)
    # head.deterministic = False по умолчанию
    assert not controller._head.deterministic, "head не должен быть детерминирован"
    
    controller.add_char("Москва")
    controller.execute_selected()
    
    phase_after = controller._game.state.phase
    timer = controller._robot_thinking_timer
    print(f"  phase после submit: {phase_after}")
    print(f"  timer: {timer:.3f}")
    
    assert phase_after == ROBOT_THINKING, f"Ожидалась фаза ROBOT_THINKING, получена {phase_after}"
    assert timer > 0, f"Timer должен быть > 0, получен {timer}"
    print(f"  PASS: фаза = ROBOT_THINKING, timer = {timer:.3f} > 0\n")
    
    # Тест 2: прогон update(dt) пока timer <= 0
    print("Тест 2: Прогон update(dt)")
    total_dt = 0.0
    while controller._robot_thinking_timer > 0:
        controller.update(0.1)
        total_dt += 0.1
        if total_dt > 10.0:
            break
    
    phase_final = controller._game.state.phase
    timer_final = controller._robot_thinking_timer
    print(f"  Прогнал {total_dt:.1f}с")
    print(f"  phase после update: {phase_final}")
    print(f"  timer после update: {timer_final:.3f}")
    
    assert phase_final == PLAYER_INPUT, f"Ожидалась фаза PLAYER_INPUT, получена {phase_final}"
    assert timer_final == 0.0, f"Timer должен быть 0, получен {timer_final}"
    print(f"  PASS: фаза = PLAYER_INPUT, timer = 0\n")
    
    # Тест 3: в детерминированном режиме — мгновенная обработка
    print("Тест 3: Детерминированный режим")
    db2 = CityDatabase()
    game2 = Game(db2, random_seed=42)
    controller2 = Controller(game2)
    controller2.start_level(1)
    controller2._head._deterministic = True
    
    controller2.add_char("Москва")
    controller2.execute_selected()
    
    phase_det = controller2._game.state.phase
    timer_det = controller2._robot_thinking_timer
    print(f"  phase после submit: {phase_det}")
    print(f"  timer: {timer_det:.3f}")
    
    assert phase_det == PLAYER_INPUT, f"Ожидалась фаза PLAYER_INPUT, получена {phase_det}"
    assert timer_det == 0.0, f"Timer должен быть 0, получен {timer_det}"
    print(f"  PASS: фаза = PLAYER_INPUT (мгновенно), timer = 0\n")
    
    # Тест 4: блокировка TAB и 1 во время thinking
    print("Тест 4: Блокировка TAB и 1 во время ROBOT_THINKING")
    db3 = CityDatabase()
    game3 = Game(db3, random_seed=42)
    controller3 = Controller(game3)
    controller3.start_level(1)
    # Не ставим deterministic — будет ROBOT_THINKING
    
    controller3.add_char("Москва")
    controller3.execute_selected()
    
    assert controller3._game.state.phase == ROBOT_THINKING
    # Пытаемся TAB
    controller3.handle_hotkey("TAB")
    assert controller3._game.state.phase == ROBOT_THINKING, "TAB не должен менять фазу"
    # Пытаемся 1
    controller3.handle_hotkey("1")
    assert controller3._game.state.phase == ROBOT_THINKING, "1 не должен менять фазу"
    print(f"  PASS: TAB и 1 заблокированы во время ROBOT_THINKING\n")
    
    print("=== ВСЕ ТЕСТЫ ПРОЙДЕНЫ ===")


if __name__ == "__main__":
    main()
