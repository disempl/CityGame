"""Headless-тест для всех 5 задач."""
import sys
import os
import json
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.controller import Controller, ROBOT_THINKING, PLAYER_INPUT
from app.save_manager import SaveManager
from app.settings import SettingsManager, DEFAULT_SETTINGS
from core.database import CityDatabase
from core.game import Game


def task1_continue_shift():
    """Задача 1: кнопка ПРОДОЛЖИТЬ СМЕНУ."""
    print("=" * 60)
    print("ЗАДАЧА 1: ПРОДОЛЖИТЬ СМЕНУ")
    print("=" * 60)
    
    with tempfile.TemporaryDirectory() as tmp:
        save_path = os.path.join(tmp, "savegame.json")
        db = CityDatabase()
        game = Game(db, random_seed=42)
        ctrl = Controller(game)
        ctrl.save_manager = SaveManager(save_path)
        ctrl._head._deterministic = True
        
        # Запускаем уровень и делаем ход
        ctrl.start_level(1)
        ctrl._game.state.phase = PLAYER_INPUT
        ctrl._game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
        ctrl.add_char("Москва")
        ctrl.execute_selected()
        ctrl._autosave()
        
        with open(save_path) as f:
            save = json.load(f)
        
        print(f"  Savegame: turn={save['turn']}, level={save['level']}, "
              f"lives={save['inspector_lives']}, robot_lives={save['robot_lives']}")
        
        # Переходим в меню и продолжаем
        ctrl.execute_exit_to_menu()
        ctrl.save_on_exit_no()  # Не сохраняем в архив
        
        print(f"  Фаза после выхода: {ctrl._game.state.phase}")
        
        # Находим ПРОДОЛЖИТЬ и выполняем
        actions = ctrl._game.state.available_actions
        for i, a in enumerate(actions):
            if "ПРОДОЛЖИТЬ" in a:
                ctrl.selected_action_index = i
                break
        
        print(f"  ДО execute_selected: phase={ctrl._game.state.phase}")
        ctrl.execute_selected()
        print(f"  ПОСЛЕ execute_selected: phase={ctrl._game.state.phase}")
        print(f"  turn={ctrl._game.state.moves_used}, level={ctrl._game.state.level}")
        
        assert ctrl._game.state.phase == PLAYER_INPUT
        assert ctrl._game.state.moves_used == save['turn']
        assert ctrl._game.state.level == save['level']
        print("  PASS: все данные загружены из savegame\n")


def task2_save_on_exit():
    """Задача 2: предложение сохранить при выходе."""
    print("=" * 60)
    print("ЗАДАЧА 2: СОХРАНИТЬ ПРИ ВЫХОДЕ")
    print("=" * 60)
    
    with tempfile.TemporaryDirectory() as tmp:
        save_path = os.path.join(tmp, "savegame.json")
        db = CityDatabase()
        game = Game(db, random_seed=42)
        ctrl = Controller(game)
        ctrl.save_manager = SaveManager(save_path)
        ctrl._head._deterministic = True
        
        ctrl.start_level(1)
        ctrl._game.state.phase = PLAYER_INPUT
        ctrl._game.state.available_actions = ["ОТПРАВИТЬ", "ПОДСКАЗКА"]
        ctrl.add_char("Москва")
        ctrl.execute_selected()
        
        # ESC -> подтверждение выхода -> Enter (показывает модалку)
        ctrl.handle_hotkey("ESC")
        assert ctrl.confirm_exit_to_menu
        print(f"  confirm_exit_to_menu: {ctrl.confirm_exit_to_menu}")
        
        ctrl.handle_hotkey("ENTER")
        assert ctrl.save_on_exit_modal
        print(f"  save_on_exit_modal: {ctrl.save_on_exit_modal}")
        print(f"  phase: {ctrl._game.state.phase}")
        
        # Enter -> сохранить и уйти в меню
        ctrl.handle_hotkey("ENTER")
        assert not ctrl.save_on_exit_modal
        assert ctrl._game.state.phase == "MENU"
        
        # Проверяем, что слот появился в saves/
        saves_dir = os.path.join(tmp, "saves")
        assert os.path.isdir(saves_dir), f"saves/ не создан: {saves_dir}"
        slots = os.listdir(saves_dir)
        print(f"  Слоты в saves/: {slots}")
        assert len(slots) >= 1
        print(f"  PASS: слот создан, фаза = MENU\n")


def task3_journal():
    """Задача 3: Журнал смен (JOURNAL)."""
    print("=" * 60)
    print("ЗАДАЧА 3: ЖУРНАЛ СМЕН")
    print("=" * 60)
    
    with tempfile.TemporaryDirectory() as tmp:
        save_path = os.path.join(tmp, "savegame.json")
        db = CityDatabase()
        game = Game(db, random_seed=42)
        ctrl = Controller(game)
        ctrl.save_manager = SaveManager(save_path)
        ctrl._head._deterministic = True
        
        # ЖУРНАЛ СМЕН больше НЕ disabled
        ctrl._game.state.phase = "MENU"
        ctrl._game.state.available_actions = ["НАЧАТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД"]
        assert not ctrl.is_action_disabled(1), "ЖУРНАЛ должен быть активен"
        print("  ЖУРНАЛ СМЕН: активен (не disabled)")
        
        # Создаём слот
        ctrl.start_level(1)
        ctrl._game.state.phase = PLAYER_INPUT
        ctrl.add_char("Москва")
        ctrl.execute_selected()
        slot_path = ctrl.save_manager.save_slot(ctrl)
        print(f"  Слот создан: {os.path.basename(slot_path)}")
        
        # Переход в JOURNAL
        ctrl._game.state.phase = "MENU"
        ctrl._game.state.available_actions = ["НАЧАТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД"]
        ctrl.selected_action_index = 1
        ctrl.execute_selected()
        
        assert ctrl._game.state.phase == "JOURNAL"
        print(f"  Фаза: {ctrl._game.state.phase}")
        print(f"  Слотов: {len(ctrl.journal_slots)}")
        assert len(ctrl.journal_slots) >= 1
        
        # Загрузка слота
        ctrl.journal_load_selected()
        assert ctrl._game.state.phase == PLAYER_INPUT
        print(f"  После загрузки: phase={ctrl._game.state.phase}")
        
        # Возврат в JOURNAL и удаление
        ctrl._game.state.phase = "JOURNAL"
        ctrl._load_journal_slots()
        assert len(ctrl.journal_slots) >= 1
        
        ctrl.journal_delete_selected_confirm()
        assert ctrl.delete_slot_modal
        ctrl.journal_delete_selected_yes()
        print(f"  После удаления: слотов={len(ctrl.journal_slots)}")
        assert not os.path.exists(slot_path)
        print(f"  PASS: загрузка и удаление слотов работают\n")


def task4_reset_settings():
    """Задача 4: Сброс настроек."""
    print("=" * 60)
    print("ЗАДАЧА 4: СБРОС НАСТРОЕК")
    print("=" * 60)
    
    with tempfile.TemporaryDirectory() as tmp:
        settings_path = os.path.join(tmp, "settings.json")
        settings = SettingsManager(settings_file=settings_path)
        
        # Устанавливаем нестандартные значения
        settings.set("master_volume", 0.2)
        settings.set("crt_enabled", False)
        
        print(f"  До сброса: master_volume={settings.get('master_volume')}, "
              f"crt_enabled={settings.get('crt_enabled')}")
        
        # Сброс
        settings.reset_to_defaults()
        
        print(f"  После сброса: master_volume={settings.get('master_volume')}, "
              f"crt_enabled={settings.get('crt_enabled')}")
        
        assert settings.settings == DEFAULT_SETTINGS
        print(f"  settings == DEFAULT_SETTINGS: True")
        
        # Проверяем файл
        with open(settings_path) as f:
            disk_settings = json.load(f)
        assert disk_settings == DEFAULT_SETTINGS
        print(f"  settings.json на диске == DEFAULT_SETTINGS: True")
        
        # Проверяем 6-й пункт в SETTINGS
        db = CityDatabase()
        game = Game(db, random_seed=42)
        ctrl = Controller(game)
        ctrl.settings = settings
        ctrl._game.state.phase = "SETTINGS"
        ctrl.selected_action_index = 5  # 6-й пункт
        
        ctrl.handle_hotkey("ENTER")
        assert ctrl._reset_settings_modal
        print(f"  _reset_settings_modal: {ctrl._reset_settings_modal}")
        
        ctrl.handle_hotkey("ENTER")  # Подтверждаем
        assert not ctrl._reset_settings_modal
        print(f"  PASS: сброс настроек работает\n")


def task5_robot_thinking():
    """Задача 5: Дилей 'задумался' перед ответом."""
    print("=" * 60)
    print("ЗАДАЧА 5: РОБОТ АНАЛИЗИРУЕТ")
    print("=" * 60)
    
    # Тест 1: Недетерминированный режим — ROBOT_THINKING
    db = CityDatabase()
    game = Game(db, random_seed=42)
    ctrl = Controller(game)
    ctrl.start_level(1)
    
    ctrl.add_char("Москва")
    ctrl.execute_selected()
    
    phase = ctrl._game.state.phase
    timer = ctrl._robot_thinking_timer
    print(f"  phase: {phase}, timer: {timer:.3f}")
    assert phase == ROBOT_THINKING
    assert timer > 0
    
    # Прогон update
    while ctrl._robot_thinking_timer > 0:
        ctrl.update(0.1)
    
    assert ctrl._game.state.phase == PLAYER_INPUT
    print(f"  После update: phase={ctrl._game.state.phase}, timer={ctrl._robot_thinking_timer:.3f}")
    
    # Тест 2: Детерминированный режим — мгновенно
    db2 = CityDatabase()
    game2 = Game(db2, random_seed=42)
    ctrl2 = Controller(game2)
    ctrl2.start_level(1)
    ctrl2._head._deterministic = True
    
    ctrl2.add_char("Москва")
    ctrl2.execute_selected()
    assert ctrl2._game.state.phase == PLAYER_INPUT
    print(f"  Детерминированный: phase={ctrl2._game.state.phase} (мгновенно)")
    print(f"  PASS: ROBOT_THINKING работает\n")


def main():
    print("\n" + "=" * 60)
    print("  HEADLESS-ТЕСТ: ВСЕ 5 ЗАДАЧ")
    print("=" * 60 + "\n")
    
    task1_continue_shift()
    task2_save_on_exit()
    task3_journal()
    task4_reset_settings()
    task5_robot_thinking()
    
    print("=" * 60)
    print("  ВСЕ 5 ЗАДАЧ ПРОЙДЕНЫ")
    print("=" * 60)


if __name__ == "__main__":
    main()
