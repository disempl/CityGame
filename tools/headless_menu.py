"""Headless-тест меню: savegame.json и load_game."""
import sys
import os
import tempfile

# Добавляем корень проекта в sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.controller import Controller
from app.save_manager import SaveManager
from core.database import CityDatabase
from core.game import Game


def main():
    print("=== HEADLESS MENU TEST ===\n")
    
    # Создаём временную директорию для savegame
    with tempfile.TemporaryDirectory() as tmp_dir:
        save_path = os.path.join(tmp_dir, "savegame.json")
        
        # Инициализация
        database = CityDatabase()
        game = Game(database, random_seed=42)
        controller = Controller(game)
        
        save_mgr = SaveManager(save_path)
        controller.save_manager = save_mgr
        
        # Тест 1: savegame.json НЕ существует при старте
        print("Тест 1: savegame.json при старте")
        print(f"  Файл существует: {os.path.exists(save_path)}")
        print(f"  has_valid_savegame(): {save_mgr.has_valid_savegame()}")
        
        if not os.path.exists(save_path):
            print("  PASS: Файл НЕ создан при старте\n")
        else:
            print("  FAIL: Файл создан при старте\n")
        
        # Тест 2: Запуск уровня (start_level) НЕ создаёт savegame
        print("Тест 2: start_level() НЕ создаёт savegame")
        controller.start_level(1)
        print(f"  Файл существует после start_level: {os.path.exists(save_path)}")
        
        if not os.path.exists(save_path):
            print("  PASS: start_level не создаёт savegame\n")
        else:
            print("  FAIL: start_level создал savegame\n")
        
        # Тест 3: Отправка города создаёт savegame
        print("Тест 3: Отправка города создаёт savegame")
        
        # Устанавливаем фазу PLAYER_INPUT и доступные действия
        controller.state.phase = "PLAYER_INPUT"
        controller.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
        controller.input_text = "Москва"
        controller.selected_action_index = 0  # ОТПРАВИТЬ
        
        # Выполняем действие
        controller.execute_selected()
        
        print(f"  Файл существует после отправки: {os.path.exists(save_path)}")
        print(f"  has_valid_savegame(): {save_mgr.has_valid_savegame()}")
        
        if save_mgr.has_valid_savegame():
            print("  PASS: savegame создан после действия\n")
        else:
            print("  FAIL: savegame не создан\n")
        
        # Читаем содержимое savegame
        if os.path.exists(save_path):
            import json
            with open(save_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            print(f"  Содержимое savegame: turn={data.get('turn')}, level={data.get('level')}")
            print()
        
        # Тест 4: load_game() устанавливает phase=PLAYER_INPUT
        print("Тест 4: load_game() устанавливает phase=PLAYER_INPUT")
        
        # Меняем фазу на MENU
        controller.state.phase = "MENU"
        print(f"  Фаза ДО load_game: {controller.state.phase}")
        
        # Загружаем
        controller.load_game()
        print(f"  Фаза ПОСЛЕ load_game: {controller.state.phase}")
        
        if controller.state.phase == "PLAYER_INPUT":
            print("  PASS: load_game установил phase=PLAYER_INPUT\n")
        else:
            print("  FAIL: фаза не PLAYER_INPUT\n")
    
    print("=== END HEADLESS MENU TEST ===")


if __name__ == "__main__":
    main()
