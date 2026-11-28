"""Generatsiya zhivykh dampov golovy robota (idle-tsikl) - dinamicheskiy poisk."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.robot_head import CozmoHead


def generate_idle_dumps_dynamic():
    """Sozdayot seriyu dampov, dinamisheki lovyaya morganiya i sakkady."""
    head = CozmoHead()
    
    # Ubezhdayemsya, chto det=False (zhivoy rezhim)
    assert head.deterministic is False
    
    # Perekhodim v neutral
    head.set_emotion("neutral")
    
    # DUMP 1: t=0.0s posle sbrosa (neutral, glaza otkryty)
    head.update(0.0)
    dump1 = head.compose()
    print("=== DUMP 1: t=0.0s (neutral, glaza otkryty) ===")
    for line in dump1:
        print(line)
    print()
    
    # Simuliruyem 12 sekund, lovyaya sobytiya
    dt = 1.0 / 60.0
    total_time = 12.0
    num_frames = int(total_time / dt)
    
    blink_count = 0
    saccade_count = 0
    last_blink_state = "open"
    last_saccade = (0, 0)
    
    dump_blink1 = None
    dump_saccade1 = None
    dump_blink2 = None
    
    for frame in range(num_frames):
        head.update(dt)
        
        current_blink = head.blink_state
        current_saccade = (head.saccade_dx, head.saccade_dy)
        
        # Lovim pervoye morganiye
        if current_blink == "closed" and last_blink_state == "open":
            blink_count += 1
            if blink_count == 1 and dump_blink1 is None:
                dump_blink1 = head.compose()
                print(f"=== DUMP 2: t={frame*dt:.2f}s (pervoye morganiye) ===")
                for line in dump_blink1:
                    print(line)
                print()
            elif blink_count == 2 and dump_blink2 is None:
                dump_blink2 = head.compose()
                print(f"=== DUMP 4: t={frame*dt:.2f}s (vtoroye morganiye) ===")
                for line in dump_blink2:
                    print(line)
                print()
        
        # Lovim pervuyu sakkadu
        if current_saccade != (0, 0) and last_saccade == (0, 0):
            saccade_count += 1
            if saccade_count == 1 and dump_saccade1 is None:
                dump_saccade1 = head.compose()
                print(f"=== DUMP 3: t={frame*dt:.2f}s (pervaya sakkada) ===")
                for line in dump_saccade1:
                    print(line)
                print()
        
        last_blink_state = current_blink
        last_saccade = current_saccade
    
    print(f"\nItogo za 12 sekund: {blink_count} morganiy, {saccade_count} sakkad")


def generate_sleeping_dumps():
    """Sozdayot 3 dampa sleeping (t=0, t=5, t=10)."""
    head = CozmoHead()
    head.set_emotion("sleeping", hold=float('inf'))
    
    dt = 1.0 / 60.0
    
    # DUMP 1: t=0s
    head.update(0.0)
    dump1 = head.compose()
    print("=== SLEEPING DUMP 1: t=0s ===")
    for line in dump1:
        print(line)
    print()
    
    # Simuliruyem 5 sekund (300 kadrov)
    for _ in range(300):
        head.update(dt)
    
    # DUMP 2: t=5s
    dump2 = head.compose()
    print("=== SLEEPING DUMP 2: t=5s ===")
    for line in dump2:
        print(line)
    print()
    
    # Simuliruyem eshche 5 sekund (300 kadrov)
    for _ in range(300):
        head.update(dt)
    
    # DUMP 3: t=10s
    dump3 = head.compose()
    print("=== SLEEPING DUMP 3: t=10s ===")
    for line in dump3:
        print(line)
    print()


if __name__ == "__main__":
    generate_idle_dumps_dynamic()
    generate_sleeping_dumps()
