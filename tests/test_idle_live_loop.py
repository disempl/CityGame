"""Интеграционный тест: idle-цикл в живом режиме.

Проверяет, что в живом режиме (deterministic=False) робот моргает и водит
зрачками в течение 12 секунд симулированного времени.
"""

import sys
import os
import random

# Добавляем корень проекта в sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core.database import CityDatabase
from core.game import Game
from app.controller import Controller
from app.renderer import Renderer
from app.theme import Theme


def test_idle_loops_in_live_mode():
    """Проверяет, что idle-цикл работает в живом режиме (det=False)."""
    # Создаём игру и контроллер как в __main__.py
    database = CityDatabase()
    game = Game(database, random_seed=42)
    controller = Controller(game)
    
    # Убеждаемся, что deterministic=False (живой режим)
    assert controller.head.deterministic is False, \
        "В живом режиме deterministic должен быть False"
    
    # Переходим в фазу PLAYER_INPUT (живая фаза)
    controller.start_level(1)
    game.state.phase = "PLAYER_INPUT"
    
    # Симулируем 12 секунд работы игры (720 кадров при 60fps)
    dt = 1.0 / 60.0  # 16.67 мс
    total_time = 12.0
    num_frames = int(total_time / dt)
    
    blink_count = 0
    saccade_count = 0
    last_blink_state = "open"
    last_saccade = (0, 0)
    
    for frame in range(num_frames):
        controller.update(dt)
        
        # Проверяем моргание
        current_blink = controller.head.blink_state
        if current_blink == "closed" and last_blink_state == "open":
            blink_count += 1
        last_blink_state = current_blink
        
        # Проверяем саккаду
        current_saccade = (controller.head.saccade_dx, controller.head.saccade_dy)
        if current_saccade != (0, 0) and last_saccade == (0, 0):
            saccade_count += 1
        last_saccade = current_saccade
    
    # За 12 секунд должно быть минимум 2 моргания (каждые 3-4 сек)
    assert blink_count >= 2, \
        f"За 12 секунд должно быть минимум 2 моргания, но было {blink_count}"
    
    # За 12 секунд должна быть минимум 1 саккада (каждые 2-5 сек)
    assert saccade_count >= 1, \
        f"За 12 секунд должна быть минимум 1 саккада, но было {saccade_count}"


def test_deterministic_mode_no_idle():
    """Проверяет, что в детерминированном режиме idle отключён."""
    database = CityDatabase()
    game = Game(database, random_seed=42)
    controller = Controller(game)
    
    # Явно устанавливаем deterministic=True
    controller._head._deterministic = True
    assert controller.head.deterministic is True
    
    # Переходим в фазу PLAYER_INPUT
    controller.start_level(1)
    game.state.phase = "PLAYER_INPUT"
    
    # Симулируем 12 секунд
    dt = 1.0 / 60.0
    total_time = 12.0
    num_frames = int(total_time / dt)
    
    blink_count = 0
    saccade_count = 0
    last_blink_state = "open"
    last_saccade = (0, 0)
    
    for frame in range(num_frames):
        controller.update(dt)
        
        current_blink = controller.head.blink_state
        if current_blink == "closed" and last_blink_state == "open":
            blink_count += 1
        last_blink_state = current_blink
        
        current_saccade = (controller.head.saccade_dx, controller.head.saccade_dy)
        if current_saccade != (0, 0) and last_saccade == (0, 0):
            saccade_count += 1
        last_saccade = current_saccade
    
    # В детерминированном режиме не должно быть морганий и саккад
    assert blink_count == 0, \
        f"В детерминированном режиме не должно быть морганий, но было {blink_count}"
    assert saccade_count == 0, \
        f"В детерминированном режиме не должно быть саккад, но было {saccade_count}"


def test_print_deterministic_flag():
    """Выводит значение deterministic при старте (для отладки)."""
    database = CityDatabase()
    game = Game(database, random_seed=42)
    controller = Controller(game)
    
    print(f"LIVE deterministic={controller.head.deterministic}")
    
    # В живом режиме должен быть False
    assert controller.head.deterministic is False
