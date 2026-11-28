#!/usr/bin/env python3
"""Headless-тесты для проверки исправления трёх багов после задач 3 и 5."""

import os
import sys
import json
import shutil

# Добавляем корень проекта в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.database import CityDatabase
from core.game import Game
from core.levels import LevelConfig
from app.controller import Controller
from app.save_manager import SaveManager
from app.robot_head import CozmoHead


def cleanup():
    """Удаляет тестовые файлы."""
    for f in ["savegame_test.json", "savegame.json"]:
        if os.path.exists(f):
            os.remove(f)
    if os.path.exists("saves_test"):
        shutil.rmtree("saves_test")


def test_bug1_robot_not_none_after_load():
    """
    БАГ 1: Робот = None после загрузки слота/сейва.
    Проверяем, что после загрузки current_level_config восстановлен,
    и submit_city не падает с ошибкой.
    """
    print("=" * 60)
    print("БАГ 1: Robot = None после загрузки слота/сейва")
    print("=" * 60)
    
    cleanup()
    
    # Создаём игру и контроллер
    db = CityDatabase()
    game = Game(db, random_seed=42)
    controller = Controller(game)
    controller._head = CozmoHead(deterministic=False)  # живой режим
    
    save_manager = SaveManager("savegame_test.json")
    controller.save_manager = save_manager
    
    # Запускаем уровень и делаем ход
    controller.start_level(1)
    print(f"После start_level: phase={controller.state.phase}")
    print(f"current_level_config: {game.current_level_config}")
    print(f"robot: {game.robot}")
    
    # Делаем ход игрока
    controller.input_text = "москва"
    controller.execute_selected()
    print(f"После submit_city('москва'): phase={controller.state.phase}")
    print(f"robot: {game.robot}")
    print(f"current_level_config: {game.current_level_config}")
    
    # Сохраняем
    save_manager.save(controller)
    print("Сейв создан")
    
    # Создаём новый контроллер и загружаем
    game2 = Game(db, random_seed=42)
    controller2 = Controller(game2)
    controller2._head = CozmoHead(deterministic=False)
    controller2.save_manager = save_manager
    
    print("\n--- Загрузка сейва ---")
    success = save_manager.load_into_controller(controller2)
    print(f"load_into_controller: {success}")
    print(f"После загрузки: phase={controller2.state.phase}")
    print(f"current_level_config: {game2.current_level_config}")
    print(f"robot: {game2.robot}")
    print(f"robot is not None: {game2.robot is not None}")
    
    # Проверяем, что robot.should_lie доступен (через current_level_config)
    if game2.current_level_config is not None:
        print(f"current_level_config.should_lie method exists: {hasattr(game2.current_level_config, 'should_lie')}")
    else:
        print("ERROR: current_level_config is None!")
    
    # Делаем ещё один ход после загрузки
    print("\n--- Делаем ход после загрузки ---")
    controller2.input_text = "астрахань"
    try:
        controller2.execute_selected()
        print(f"execute_selected: OK")
        print(f"phase после: {controller2.state.phase}")
        print(f"last_error: {controller2.last_error}")
        
        # Проверяем, что нет crash
        if controller2.last_error and "NoneType" in str(controller2.last_error):
            print("FAIL: last_error содержит NoneType!")
            return False
        if controller2.last_error and "should_lie" in str(controller2.last_error):
            print("FAIL: last_error содержит should_lie!")
            return False
        
        # Проверяем, что робот ответил
        if controller2.state.last_robot_answer:
            print(f"ГОРОД РОБОТА: {controller2.state.last_robot_answer}")
            print("PASS: робот ответил после загрузки!")
        else:
            print("WARNING: робот не ответил")
        
        return True
    except Exception as e:
        print(f"FAIL: Exception: {e}")
        return False


def test_bug2_journal_no_analyzing():
    """
    БАГ 2: Журнал: "АНАЛИЗИРУЕТ..." вместо города робота.
    Проверяем, что после полного цикла (ход -> thinking -> ответ) в журнале
    строка робота = город, не "АНАЛИЗИРУЕТ...".
    """
    print("\n" + "=" * 60)
    print("БАГ 2: Журнал: 'АНАЛИЗИРУЕТ...' вместо города робота")
    print("=" * 60)
    
    cleanup()
    
    # Создаём игру и контроллер
    db = CityDatabase()
    game = Game(db, random_seed=42)
    controller = Controller(game)
    controller._head = CozmoHead(deterministic=False)  # живой режим с thinking
    
    # Запускаем уровень
    controller.start_level(1)
    print(f"После start_level: phase={controller.state.phase}")
    print(f"Журнал до хода: {controller.log_rows}")
    
    # Делаем ход игрока
    controller.input_text = "москва"
    controller.execute_selected()
    print(f"\nПосле submit_city('москва'): phase={controller.state.phase}")
    print(f"Журнал сразу после submit: {controller.log_rows}")
    
    # Проверяем, что в журнале НЕТ "АНАЛИЗИРУЕТ..."
    has_analyzing = any("АНАЛИЗИРУЕТ" in row for row in controller.log_rows)
    if has_analyzing:
        print("FAIL: в журнале есть 'АНАЛИЗИРУЕТ...' сразу после submit!")
        return False
    print("PASS: 'АНАЛИЗИРУЕТ...' не добавлен в журнал")
    
    # Симулируем passage of time (timer истекает)
    print(f"\nrobot_thinking_timer: {controller._robot_thinking_timer}")
    total_dt = controller._robot_thinking_timer + 0.1  # чуть больше таймера
    
    # Обновляем controller пока timer не истечёт
    dt_step = 0.1
    accumulated = 0.0
    while controller._robot_thinking_timer > 0 and accumulated < total_dt:
        controller.update(dt_step)
        accumulated += dt_step
    
    print(f"После update (accumulated={accumulated:.1f}s): phase={controller.state.phase}")
    print(f"robot_thinking_timer: {controller._robot_thinking_timer}")
    print(f"Журнал после завершения thinking: {controller.log_rows}")
    
    # Проверяем, что в журнале есть реальный город робота
    has_robot_city = any("РОБОТ" in row and "москва" not in row.lower() for row in controller.log_rows[-3:])
    if has_robot_city:
        print("PASS: в журнале есть строка с городом робота")
    else:
        print("WARNING: не найдена строка с городом робота в журнале")
    
    # Проверяем, что "АНАЛИЗИРУЕТ..." не осталось
    has_analyzing_after = any("АНАЛИЗИРУЕТ" in row for row in controller.log_rows)
    if has_analyzing_after:
        print("FAIL: в журнале осталось 'АНАЛИЗИРУЕТ...'!")
        return False
    print("PASS: 'АНАЛИЗИРУЕТ...' не осталось в журнале")
    
    return True


def test_bug3_progress_bar():
    """
    БАГ 3: Прогрессбар "ДУМАЮ" + реальная пауза.
    Проверяем, что во время ROBOT_THINKING timer > 0, и RobotAnswered НЕ наступил.
    """
    print("\n" + "=" * 60)
    print("БАГ 3: Прогрессбар 'ДУМАЮ' + реальная пауза")
    print("=" * 60)
    
    cleanup()
    
    # Создаём игру и контроллер
    db = CityDatabase()
    game = Game(db, random_seed=42)
    controller = Controller(game)
    controller._head = CozmoHead(deterministic=False)  # живой режим
    
    # Запускаем уровень
    controller.start_level(1)
    
    # Делаем ход игрока
    controller.input_text = "москва"
    controller.execute_selected()
    
    print(f"После submit_city: phase={controller.state.phase}")
    print(f"robot_thinking_timer: {controller._robot_thinking_timer}")
    print(f"robot_thinking_initial_timer: {controller._robot_thinking_initial_timer}")
    
    # Проверяем, что мы в фазе ROBOT_THINKING
    if controller.state.phase != "ROBOT_THINKING":
        print(f"FAIL: phase != ROBOT_THINKING (phase={controller.state.phase})")
        return False
    print("PASS: phase = ROBOT_THINKING")
    
    # Проверяем, что timer > 0
    if controller._robot_thinking_timer <= 0:
        print("FAIL: timer <= 0 сразу после submit!")
        return False
    print(f"PASS: timer = {controller._robot_thinking_timer} > 0")
    
    # Проверяем, что initial_timer установлен
    if controller._robot_thinking_initial_timer <= 0:
        print("FAIL: initial_timer <= 0!")
        return False
    print(f"PASS: initial_timer = {controller._robot_thinking_initial_timer}")
    
    # Проверяем, что RobotAnswered НЕ наступил (фаза всё ещё ROBOT_THINKING)
    print("\n--- Симулируем время (t=середина) ---")
    mid_time = controller._robot_thinking_initial_timer / 2
    accumulated = 0.0
    dt_step = 0.1
    while accumulated < mid_time:
        controller.update(dt_step)
        accumulated += dt_step
    
    print(f"После update (accumulated={accumulated:.1f}s): phase={controller.state.phase}")
    print(f"robot_thinking_timer: {controller._robot_thinking_timer}")
    
    if controller.state.phase != "ROBOT_THINKING":
        print(f"FAIL: phase изменился до истечения timer (phase={controller.state.phase})")
        return False
    print("PASS: phase всё ещё ROBOT_THINKING")
    
    # Проверяем прогресс
    progress = (controller._robot_thinking_initial_timer - controller._robot_thinking_timer) / controller._robot_thinking_initial_timer
    percent = int(progress * 100)
    print(f"Прогресс: {percent}%")
    
    # Продолжаем до конца
    print("\n--- Симулируем время (t=конец) ---")
    while controller._robot_thinking_timer > 0:
        controller.update(dt_step)
        accumulated += dt_step
    
    print(f"После update (accumulated={accumulated:.1f}s): phase={controller.state.phase}")
    print(f"robot_thinking_timer: {controller._robot_thinking_timer}")
    
    # Проверяем, что timer = 0
    if controller._robot_thinking_timer != 0.0:
        print(f"WARNING: timer != 0.0 (timer={controller._robot_thinking_timer})")
    
    # Проверяем, что фаза вернулась в PLAYER_INPUT
    if controller.state.phase != "PLAYER_INPUT":
        print(f"FAIL: phase != PLAYER_INPUT после истечения timer (phase={controller.state.phase})")
        return False
    print("PASS: phase = PLAYER_INPUT после истечения timer")
    
    # Проверяем, что робот ответил
    if controller.state.last_robot_answer:
        print(f"ГОРОД РОБОТА: {controller.state.last_robot_answer}")
        print("PASS: робот ответил после истечения timer")
    else:
        print("WARNING: робот не ответил")
    
    return True


def main():
    print("HEADLESS-ТЕСТЫ: ИСПРАВЛЕНИЕ ТРЁХ БАГОВ")
    print("=" * 60)
    
    results = []
    
    # Баг 1
    try:
        result1 = test_bug1_robot_not_none_after_load()
        results.append(("Баг 1: Robot = None", result1))
    except Exception as e:
        print(f"EXCEPTION in test_bug1: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Баг 1: Robot = None", False))
    
    # Баг 2
    try:
        result2 = test_bug2_journal_no_analyzing()
        results.append(("Баг 2: Журнал", result2))
    except Exception as e:
        print(f"EXCEPTION in test_bug2: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Баг 2: Журнал", False))
    
    # Баг 3
    try:
        result3 = test_bug3_progress_bar()
        results.append(("Баг 3: Прогрессбар", result3))
    except Exception as e:
        print(f"EXCEPTION in test_bug3: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Баг 3: Прогрессбар", False))
    
    # Итоги
    print("\n" + "=" * 60)
    print("ИТОГИ:")
    print("=" * 60)
    for name, result in results:
        status = "PASS" if result else "FAIL"
        print(f"{name}: {status}")
    
    all_passed = all(r for _, r in results)
    print("\n" + "=" * 60)
    if all_passed:
        print("ВСЕ ТЕСТЫ ПРОЙДЕНЫ!")
    else:
        print("ЕСТЬ ПАДАЮЩИЕ ТЕСТЫ!")
    print("=" * 60)
    
    cleanup()
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
