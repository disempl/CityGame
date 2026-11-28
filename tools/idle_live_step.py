"""Живое доказательство idle: step_frame с реальным dt."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import pygame
from app.controller import Controller
from app.renderer import Renderer
from app.fonts import FontManager
from app.theme import Theme
from app.settings import SettingsManager
from app.save_manager import SaveManager


def step_frame(controller: Controller, renderer: Renderer, dt: float) -> None:
    """Один шаг главного цикла (из __main__.py)."""
    controller.update(dt)
    state = controller.state
    renderer.draw(state, controller, dt=dt, effects_enabled=False)


def main():
    pygame.init()
    pygame.font.init()
    
    # Создаём surface для рендера (headless)
    screen = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
    
    # Инициализируем компоненты (как в __main__.py)
    theme = Theme
    fonts = FontManager(base_size=20)
    from app.effects import CRTEffects
    import random
    rng = random.Random(42)
    effects = CRTEffects(Theme.WIDTH, Theme.HEIGHT, theme, rng)
    
    # Создаём минимальную игру
    from core.game import Game
    from core.robot import Robot
    from core.database import CityDatabase
    db = CityDatabase()
    db.load_real_cities()
    db.load_fake_cities()
    robot = Robot(db)
    game = Game(db, robot, level=1)
    
    controller = Controller(game)
    controller._game.state.phase = "PLAYER_INPUT"
    controller._boot_phase = False
    
    sound_manager = None
    settings = SettingsManager(sound_manager)
    save_manager = SaveManager()
    controller.settings = settings
    controller.save_manager = save_manager
    
    renderer = Renderer(screen, theme, fonts, effects)
    
    print(f"LIVE deterministic={controller.head.deterministic}")
    print()
    
    # Гоняем 12 секунд с dt=0.016 (60fps)
    dt = 0.016
    total_time = 12.0
    frames = int(total_time / dt)
    
    blinks = []
    saccades = []
    
    for i in range(frames):
        t = i * dt
        step_frame(controller, renderer, dt)
        
        # Проверяем состояние глаза
        head_lines = controller.head.compose()
        
        # Ищем моргание (строка с '==')
        has_blink = any('==' in line for line in head_lines)
        if has_blink and t not in [b[0] for b in blinks]:
            blinks.append((t, 'BLINK'))
        
        # Ищем саккаду (зрачок смещён от центра)
        # В neutral зрачки в позициях 5 и 15 (внутри глаза)
        # Саккада = зрачок в другой позиции
        for line in head_lines:
            if '║' in line and '██' in line:
                # Нашли строку с глазом
                idx = line.index('██')
                # Проверяем, смещён ли зрачок
                if idx not in [13, 23]:  # Центральные позиции для neutral
                    if t not in [s[0] for s in saccades]:
                        saccades.append((t, f'SACCADE idx={idx}'))
                break
    
    print(f"За {total_time}с ({frames} кадров):")
    print(f"  Морганий: {len(blinks)}")
    for t, event in blinks[:5]:
        print(f"    t={t:.2f}с: {event}")
    
    print(f"  Саккад: {len(saccades)}")
    for t, event in saccades[:5]:
        print(f"    t={t:.2f}с: {event}")
    
    print()
    
    # Assert: минимум 2 моргания и 1 саккада
    if len(blinks) >= 2 and len(saccades) >= 1:
        print(f"✅ IDLE LIVE LOOP PASSED: {len(blinks)} морганий, {len(saccades)} саккад")
        return 0
    else:
        print(f"❌ IDLE LIVE LOOP FAILED: только {len(blinks)} морганий, {len(saccades)} саккад")
        return 1


if __name__ == "__main__":
    sys.exit(main())
