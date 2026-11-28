"""Генерация дампов для отчёта: эмоции и моргание."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from app.robot_head import CozmoHead

def main():
    # 1. t=0.0 сек после события ответа робота: эмоция thinking
    head1 = CozmoHead(deterministic=False, rng=__import__('random').Random(42))
    head1.set_emotion("thinking", hold=2.0)
    # Принудительно ставим saccade для смещения зрачков
    head1._saccade_dx = 1
    head1._saccade_dy = 0
    frame_thinking = head1.compose()
    print("=== DUMP 1: t=0.0s, emotion=thinking (с смещёнными зрачками) ===")
    for line in frame_thinking:
        print(line)
    print()

    # 2. t=2.5 сек: эмоция neutral (таймер истёк)
    head2 = CozmoHead(deterministic=False, rng=__import__('random').Random(42))
    head2.set_emotion("thinking", hold=2.0)
    head2.update(2.5) # таймер истёк, должна стать neutral
    frame_neutral = head2.compose()
    print("=== DUMP 2: t=2.5s, emotion=neutral (после истечения таймера) ===")
    for line in frame_neutral:
        print(line)
    print()

    # 3. t=момент моргания: глаза закрыты
    head3 = CozmoHead(deterministic=False, rng=__import__('random').Random(42))
    head3.set_emotion("neutral", hold=5.0)
    # Форсируем моргание
    head3._blink_state = "closed"
    head3._blink_t = 0.1
    frame_blink = head3.compose()
    print("=== DUMP 3: t=момент моргания, глаза закрыты ===")
    for line in frame_blink:
        print(line)
    print()

    # 4. Typewriter boot-экрана: t=0.3 сек
    from app.controller import Controller, BOOT_LINES
    from core.database import CityDatabase
    from core.game import Game
    
    db = CityDatabase()
    game = Game(db, random_seed=42)
    ctrl = Controller(game)
    ctrl._boot_phase = True
    ctrl._boot_typewriter_text = "\n".join(BOOT_LINES)
    ctrl.update(0.3)
    print("=== DUMP 4: Boot typewriter t=0.3s ===")
    print(ctrl.boot_visible_text)
    print()

    # 5. Typewriter boot-экрана: t=1.5 сек
    ctrl2 = Controller(game)
    ctrl2._boot_phase = True
    ctrl2._boot_typewriter_text = "\n".join(BOOT_LINES)
    ctrl2.update(1.5)
    print("=== DUMP 5: Boot typewriter t=1.5s ===")
    print(ctrl2.boot_visible_text)
    print()

if __name__ == "__main__":
    main()