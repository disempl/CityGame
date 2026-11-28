"""Headless-тест boot: skip_boot_typewriter и boot_transition."""
import sys
import os

# Добавляем корень проекта в sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.controller import Controller
from core.database import CityDatabase
from core.game import Game


def main():
    print("=== HEADLESS BOOT TEST ===\n")
    
    # Инициализация
    database = CityDatabase()
    game = Game(database, random_seed=42)
    controller = Controller(game)
    
    # Принудительно устанавливаем boot-текст для теста
    controller._boot_phase = True
    controller._boot_done = False
    controller._boot_typewriter_index = 0
    controller._boot_typewriter_text = "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ\nТерминал готов к работе\nЗагрузка базы данных... OK\nИнициализация робота-инспектора... OK"
    
    print("Тест 1: Стадия А — skip_boot_typewriter()")
    print(f"  boot_done ДО: {controller._boot_done}")
    print(f"  typewriter_index ДО: {controller._boot_typewriter_index}")
    print(f"  Длина boot-текста: {len(controller._boot_typewriter_text)} символов")
    
    # Вызываем skip
    controller.skip_boot_typewriter()
    
    print(f"\n  boot_done ПОСЛЕ: {controller._boot_done}")
    print(f"  typewriter_index ПОСЛЕ: {controller._boot_typewriter_index}")
    
    if controller._boot_done and controller._boot_typewriter_index == len(controller._boot_typewriter_text):
        print("  PASS: skip_boot_typewriter мгновенно показал весь текст\n")
    else:
        print("  FAIL: skip не сработал\n")
    
    # Показываем полный boot-текст
    print("Полный boot-текст (стадия Б):")
    print("=" * 60)
    print(controller._boot_typewriter_text)
    print("=" * 60)
    print()
    
    # Тест 2: Стадия Б — boot_transition (Enter после skip)
    print("Тест 2: Стадия Б — handle_hotkey('ENTER') после skip")
    print(f"  Фаза ДО: {controller.state.phase}")
    
    controller.handle_hotkey("ENTER")
    print(f"  Фаза ПОСЛЕ: {controller.state.phase}")
    
    if controller.state.phase == "MENU":
        print("  PASS: Enter перевёл в MENU\n")
    else:
        print("  FAIL: фаза не MENU\n")
    
    # Тест 3: Проверка, что skip не обращается к available_actions
    print("Тест 3: skip_boot_typewriter НЕ обращается к available_actions")
    
    # Сбрасываем состояние
    controller.state.phase = "BOOT"
    controller._boot_phase = True
    controller._boot_done = False
    controller._boot_typewriter_index = 0
    controller.state.available_actions = []  # Пустой список (источник "нет доступных действий")
    
    try:
        controller.skip_boot_typewriter()
        print("  PASS: skip не вызвал ошибку с пустым available_actions\n")
    except Exception as e:
        print(f"  FAIL: {e}\n")
    
    print("=== END HEADLESS BOOT TEST ===")


if __name__ == "__main__":
    main()
