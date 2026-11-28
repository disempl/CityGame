"""Headless-тест звука: шаг громкости 10% и set_music_volume."""
import sys
import os

# Добавляем корень проекта в sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.controller import Controller
from app.settings import SettingsManager
from app.sound_manager import SoundManager
from core.database import CityDatabase
from core.game import Game


def main():
    print("=== HEADLESS SOUND TEST ===\n")
    
    # Инициализация
    database = CityDatabase()
    game = Game(database, random_seed=42)
    controller = Controller(game)
    
    # Создаём SettingsManager с SoundManager
    sound_mgr = SoundManager()
    settings = SettingsManager(sound_mgr)
    controller.settings = settings
    
    # Имитация входа в SETTINGS (ПОСЛЕ инициализации)
    controller.state.phase = "SETTINGS"
    controller.selected_action_index = 3  # Индекс master_volume в settings_items
    
    # Тест 1: Шаг громкости master_volume
    print("Тест 1: master_volume — 4x _cycle_setting(forward=True)")
    controller.selected_action_index = 3  # Индекс master_volume в settings_items
    settings.set("master_volume", 0.7)
    print(f"Начальное значение: {settings.get('master_volume')}")
    
    # Вызываем _cycle_setting напрямую
    for i in range(4):
        controller._cycle_setting(forward=True)
        val = settings.get("master_volume")
        print(f"  Шаг {i+1}: master_volume = {val}")
    
    # Проверка последовательности 0.7 -> 0.8 -> 0.9 -> 1.0 -> 0.0
    expected = [0.7, 0.8, 0.9, 1.0, 0.0]
    
    # Сброс и повтор для проверки полной последовательности
    settings.set("master_volume", 0.7)
    actual = [0.7]
    for _ in range(4):
        controller._cycle_setting(forward=True)
        actual.append(settings.get("master_volume"))
    
    print(f"\nОжидаемая последовательность: {expected}")
    print(f"Фактическая последовательность: {actual}")
    
    if actual == expected:
        print("PASS: Шаг 10% работает корректно\n")
    else:
        print("FAIL: Шаг не соответствует ожидаемому\n")
    
    # Тест 2: Шаг громкости music_volume
    print("Тест 2: music_volume — 4x _cycle_setting")
    controller.selected_action_index = 4  # Индекс music_volume в settings_items
    settings.set("music_volume", 0.7)
    actual_music = [0.7]
    
    for _ in range(4):
        controller._cycle_setting(forward=True)
        actual_music.append(settings.get("music_volume"))
    
    print(f"Фактическая последовательность: {actual_music}")
    
    if actual_music == expected:
        print("PASS: Шаг 10% для music_volume работает корректно\n")
    else:
        print("FAIL: Шаг не соответствует ожидаемому\n")
    
    # Тест 3: set_music_volume не бросает AttributeError
    print("Тест 3: set_music_volume и set_master_volume существуют")
    try:
        sound_mgr.set_music_volume(0.5)
        print("  set_music_volume(0.5) — OK (нет AttributeError)")
    except AttributeError as e:
        print(f"  FAIL: {e}")
    
    try:
        sound_mgr.set_master_volume(0.5)
        print("  set_master_volume(0.5) — OK (нет AttributeError)")
    except AttributeError as e:
        print(f"  FAIL: {e}")
    
    print("\n=== END HEADLESS SOUND TEST ===")


if __name__ == "__main__":
    main()
