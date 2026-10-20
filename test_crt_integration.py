#!/usr/bin/env python3
"""Тест интеграции CRT-терминала."""
import sys
import os

# Force UTF-8
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

print("=" * 60, flush=True)
print("TEST: CRT Terminal Integration", flush=True)
print("=" * 60, flush=True)

try:
    print("\n[1/5] Loading city_utils...", flush=True)
    from city_utils import load_game_data
    print("  OK", flush=True)

    print("\n[2/5] Loading game...", flush=True)
    from game import Game, ExitGame, StartGame
    print("  OK", flush=True)

    print("\n[3/5] Loading ui modules...", flush=True)
    from ui.pygame_crt import pygame_session_crt
    from ui.renderer import CRTRenderer
    from ui.terminal_input import TerminalInput
    from ui.screens import ScreenMode
    from ui.theme import WINDOW_WIDTH, WINDOW_HEIGHT
    print(f"  WINDOW: {WINDOW_WIDTH}x{WINDOW_HEIGHT}", flush=True)
    print("  OK", flush=True)

    print("\n[4/5] Loading audio...", flush=True)
    from audio.sound_manager import SoundManager
    print("  OK", flush=True)

    print("\n[5/5] Creating Game instance...", flush=True)
    real_cities, fake_cities = load_game_data()
    print(f"  Cities: {len(real_cities)}, Fakes: {len(fake_cities)}", flush=True)

    game = Game(real_cities=real_cities, fake_cities=fake_cities)
    print(f"  Game created, level={game.level_config.number}", flush=True)
    print("  OK", flush=True)

    print("\n" + "=" * 60, flush=True)
    print("ALL TESTS PASSED!", flush=True)
    print("=" * 60, flush=True)

except Exception as e:
    print(f"\nERROR: {e}", flush=True)
    import traceback
    traceback.print_exc()
    sys.exit(1)
