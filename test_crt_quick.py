#!/usr/bin/env python
"""Быстрый тест CRT-интерфейса."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

print("=== CRT Test ===", flush=True)

try:
    from city_utils import load_game_data
    print("[1/4] Cities loaded", flush=True)
    
    from game import Game
    real_cities, fake_cities = load_game_data()
    game = Game(real_cities=real_cities, fake_cities=fake_cities)
    print(f"[2/4] Game created (level={game.level_config.number})", flush=True)
    
    from ui.pygame_crt import pygame_session_crt
    print("[3/4] Starting pygame...", flush=True)
    
    pygame_session_crt(game)
    
    print("[4/4] Finished", flush=True)
except Exception as e:
    print(f"\nERROR: {e}", flush=True)
    import traceback
    traceback.print_exc()
