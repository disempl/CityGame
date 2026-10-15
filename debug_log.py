"""Отладочный скрипт: логирует все вызовы tell(), ask() и обновления UiState.

Запуск: python debug_log.py
Выводит в консоль полный лог того, что происходит в игре.
"""

import sys
import os

# Добавляем текущую директорию в путь
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from city_utils import load_game_data
from game import Game, ExitGame, RestartGame, AutoTest, StartGame

# ==================== Перехватчики ====================

tell_log = []
ask_log = []
ui_state_log = []

class DebugInputAdapter:
    """Адаптер ввода, который логирует все запросы ввода."""

    def __init__(self):
        self.call_count = 0

    def __call__(self, prompt: str) -> str:
        self.call_count += 1
        entry = {
            "call": self.call_count,
            "type": "ASK",
            "prompt": prompt,
        }
        ask_log.append(entry)
        print(f"  [ASK #{self.call_count}] {prompt!r}")
        # Возвращаем "начать" для первого вызова, потом пустые строки
        if "начать" in prompt.lower():
            return "начать"
        return ""


def log_tell(game, original_tell):
    """Обёртка для tell() с логированием."""
    def wrapped(text: str):
        entry = {
            "type": "TELL",
            "text": text,
        }
        tell_log.append(entry)
        # Показываем только значимые сообщения
        lines = text.strip().split("\n") if text.strip() else []
        for line in lines:
            print(f"  [TELL] {line!r}")

        # Логируем состояние UI после tell
        ui = game.ui
        ui_entry = {
            "type": "UI_STATE",
            "mode": ui.mode,
            "level": ui.level,
            "last_player_city": ui.last_player_city,
            "robot_answer": ui.robot_answer,
            "required_letter": ui.required_letter,
            "message": ui.message,
            "log": list(ui.log),  # копия текущего лога
            "prompt": ui.prompt,
            "actions": ui.actions,
        }
        ui_state_log.append(ui_entry)
        print(f"  [UI] mode={ui.mode!r}, message={ui.message!r}, log_count={len(ui.log)}")
        return original_tell(text)
    return wrapped


def main():
    print("=" * 80)
    print("DEBUG LOG: Города против робота")
    print("=" * 80)

    # Загружаем данные
    real_cities, fake_cities = load_game_data()
    print(f"\nЗагружено городов: {len(real_cities)}, фейков: {len(fake_cities)}")

    # Создаём игру
    game = Game(real_cities=real_cities, fake_cities=fake_cities)

    # Перехватываем tell()
    original_tell = game.tell
    game.tell = log_tell(game, original_tell)

    # Устанавливаем адаптер ввода
    adapter = DebugInputAdapter()
    game.input_fn = adapter
    game.print_fn = lambda text: None

    # Запускаем игру
    print("\n--- Запуск игры ---\n")
    try:
        game.run()
    except (ExitGame, RestartGame, AutoTest, StartGame, KeyboardInterrupt):
        pass

    print("\n" + "=" * 80)
    print("ФИНАЛЬНЫЙ ЛОГ")
    print("=" * 80)

    print(f"\nВсего вызовов tell(): {len(tell_log)}")
    print(f"Всего вызовов ask(): {len(ask_log)}")
    print(f"Всего снимков UI: {len(ui_state_log)}")

    # Показываем все tell-вызовы
    print("\n--- ВСЕ ВЫЗОВЫ TELL() ---")
    for i, entry in enumerate(tell_log, 1):
        text = entry["text"]
        if text.strip():
            for line in text.strip().split("\n"):
                print(f"  {i:3d}. {line!r}")

    # Показываем все ask-вызовы
    print("\n--- ВСЕ ВЫЗОВЫ ASK() ---")
    for entry in ask_log:
        print(f"  #{entry['call']:3d}. {entry['prompt']!r}")

    # Показываем снимки UI для режима "start"
    print("\n--- СНИМКИ UI В РЕЖИМЕ 'start' ---")
    for i, entry in enumerate(ui_state_log):
        if entry["mode"] == "start":
            print(f"\n  [Снимок #{i+1}]")
            print(f"    mode: {entry['mode']!r}")
            print(f"    level: {entry['level']}")
            print(f"    message: {entry['message']!r}")
            print(f"    log ({len(entry['log'])} записей):")
            for j, log_entry in enumerate(entry["log"]):
                print(f"      {j}: {log_entry!r}")
            print(f"    prompt: {entry['prompt']!r}")
            print(f"    actions: {entry['actions']}")

    # Показываем ВСЕ снимки UI (сжато)
    print("\n--- ВСЕ СНИМКИ UI (сжато) ---")
    for i, entry in enumerate(ui_state_log):
        print(f"  [{i+1:3d}] mode={entry['mode']!r:8s} level={entry['level']} "
              f"message={entry['message']!r:40s} log={len(entry['log'])} "
              f"prompt={entry['prompt']!r:30s}")

    # Сохраняем лог в файл
    log_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "debug_output.txt")
    with open(log_file, "w", encoding="utf-8") as f:
        f.write("DEBUG LOG: Города против робота\n")
        f.write("=" * 80 + "\n\n")

        f.write(f"Всего вызовов tell(): {len(tell_log)}\n")
        f.write(f"Всего вызовов ask(): {len(ask_log)}\n")
        f.write(f"Всего снимков UI: {len(ui_state_log)}\n\n")

        f.write("--- ВСЕ ВЫЗОВЫ TELL() ---\n")
        for i, entry in enumerate(tell_log, 1):
            text = entry["text"]
            if text.strip():
                for line in text.strip().split("\n"):
                    f.write(f"  {i:3d}. {line}\n")

        f.write("\n--- ВСЕ ВЫЗОВЫ ASK() ---\n")
        for entry in ask_log:
            f.write(f"  #{entry['call']:3d}. {entry['prompt']}\n")

        f.write("\n--- СНИМКИ UI В РЕЖИМЕ 'start' ---\n")
        for i, entry in enumerate(ui_state_log):
            if entry["mode"] == "start":
                f.write(f"\n  [Снимок #{i+1}]\n")
                f.write(f"    mode: {entry['mode']}\n")
                f.write(f"    level: {entry['level']}\n")
                f.write(f"    message: {entry['message']}\n")
                f.write(f"    log ({len(entry['log'])} записей):\n")
                for j, log_entry in enumerate(entry["log"]):
                    f.write(f"      {j}: {log_entry}\n")
                f.write(f"    prompt: {entry['prompt']}\n")
                f.write(f"    actions: {entry['actions']}\n")

        f.write("\n--- ВСЕ СНИМКИ UI (сжато) ---\n")
        for i, entry in enumerate(ui_state_log):
            f.write(f"  [{i+1:3d}] mode={entry['mode']:8s} level={entry['level']} "
                    f"message={entry['message']!r:40s} log={len(entry['log'])} "
                    f"prompt={entry['prompt']!r:30s}\n")

    print(f"\nПолный лог сохранён в: {log_file}")
    print("Скопируйте содержимое файла и отправьте мне.")


if __name__ == "__main__":
    main()
