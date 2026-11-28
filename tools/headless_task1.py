"""Headless-тест Задачи 1: кнопка ПРОДОЛЖИТЬ СМЕНУ."""
import sys
import os
import json
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.controller import Controller
from app.save_manager import SaveManager
from core.database import CityDatabase
from core.game import Game


def main():
    print("=== ЗАДАЧА 1: ПРОДОЛЖИТЬ СМЕНУ ===\n")

    with tempfile.TemporaryDirectory() as tmp_dir:
        save_path = os.path.join(tmp_dir, "savegame.json")

        database = CityDatabase()
        game = Game(database, random_seed=42)
        controller = Controller(game)

        save_mgr = SaveManager(save_path)
        controller.save_manager = save_mgr

        # 1. Запускаем уровень
        controller.start_level(1)
        print(f"После start_level: phase={controller._game.state.phase}")

        # 2. Отправляем город (создаёт savegame с turn >= 1)
        controller._game.state.phase = "PLAYER_INPUT"
        controller._game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
        controller.input_text = "Москва"
        controller.selected_action_index = 0
        controller.execute_selected()
        print(f"После submit_city: phase={controller._game.state.phase}, turn={controller._game.state.moves_used}")
        controller._autosave()

        # Читаем savegame
        with open(save_path, 'r', encoding='utf-8') as f:
            save_data = json.load(f)
        print(f"\nSavegame: turn={save_data['turn']}, level={save_data['level']}, "
              f"lives={save_data['inspector_lives']}, robot_lives={save_data['robot_lives']}")

        # Запоминаем данные для сравнения
        saved_turn = save_data['turn']
        saved_level = save_data['level']
        saved_lives = save_data['inspector_lives']
        saved_robot_lives = save_data['robot_lives']

        # 3. Переходим в MENU (симулируем выход)
        controller.execute_exit_to_menu()
        print(f"\nПосле execute_exit_to_menu: phase={controller._game.state.phase}")
        print(f"  available_actions: {controller._game.state.available_actions}")

        # 4. Проверяем, что "ПРОДОЛЖИТЬ СМЕНУ" в действиях и НЕ disabled
        actions = controller._game.state.available_actions
        continue_idx = None
        for i, a in enumerate(actions):
            if "ПРОДОЛЖИТЬ" in a:
                continue_idx = i
                break

        if continue_idx is None:
            print(f"\n  FAIL: 'ПРОДОЛЖИТЬ СМЕНУ' НЕ в available_actions!")
            return
        print(f"  'ПРОДОЛЖИТЬ СМЕНУ' на индексе {continue_idx}")

        is_disabled = controller.is_action_disabled(continue_idx)
        print(f"  is_action_disabled({continue_idx}): {is_disabled}")
        if is_disabled:
            print(f"  FAIL: 'ПРОДОЛЖИТЬ СМЕНУ' disabled!")
            return

        # 5. Выбираем "ПРОДОЛЖИТЬ СМЕНУ" и выполняем
        controller.selected_action_index = continue_idx
        print(f"\nДО execute_selected: phase={controller._game.state.phase}")
        controller.execute_selected()
        print(f"ПОСЛЕ execute_selected: phase={controller._game.state.phase}")

        # 6. Проверяем, что данные загрузились
        current_phase = controller._game.state.phase
        current_turn = controller._game.state.moves_used
        current_level = controller._game.state.level
        current_lives = controller._game.state.player_lives
        current_robot_lives = controller._game.state.robot_lives

        print(f"\nСравнение:")
        print(f"  phase: {current_phase} (ожидалось: PLAYER_INPUT)")
        print(f"  turn:  {current_turn} (ожидалось: {saved_turn})")
        print(f"  level: {current_level} (ожидалось: {saved_level})")
        print(f"  lives: {current_lives} (ожидалось: {saved_lives})")
        print(f"  robot_lives: {current_robot_lives} (ожидалось: {saved_robot_lives})")

        ok = True
        if current_phase != "PLAYER_INPUT":
            print(f"\n  FAIL: фаза не PLAYER_INPUT!")
            ok = False
        if current_turn != saved_turn:
            print(f"\n  FAIL: turn не совпадает!")
            ok = False
        if current_level != saved_level:
            print(f"\n  FAIL: level не совпадает!")
            ok = False

        if ok:
            print(f"\n  PASS: все данные загружены корректно!")
        else:
            print(f"\n  FAIL: данные не загрузились!")

    print("\n=== END ===")


if __name__ == "__main__":
    main()
