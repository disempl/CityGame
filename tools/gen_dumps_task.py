import random
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.robot_head import CozmoHead

def dump_to_file(path, head):
    lines = head.compose()
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(line + "\n")

def run_idle_series():
    rng = random.Random(42)
    head = CozmoHead(deterministic=False, rng=rng)
    
    # Initial state: neutral, t=0.0s
    head.update(0.0)
    dump_to_file("logs/idle_t0.0.txt", head)
    
    # t=3.5s (expect blink)
    head._blink_cycle = 3.49
    head._blink_t = 0.0
    head.update(3.5)
    dump_to_file("logs/idle_t3.5.txt", head)
    
    # t=6.0s (expect saccade)
    head._saccade_cycle = 2.49
    head._saccade_t = 0.0
    head._saccade_active = False
    head.update(2.5)
    dump_to_file("logs/idle_t6.0.txt", head)
    
    # t=9.5s (expect second blink)
    head._blink_cycle = 3.49
    head._blink_t = 0.0
    head.update(3.5)
    dump_to_file("logs/idle_t9.5.txt", head)

def run_sleeping_series():
    rng = random.Random(42)
    head = CozmoHead(deterministic=False, rng=rng)
    head.set_emotion("sleeping", hold=float('inf'))
    
    head.update(0.0)
    dump_to_file("logs/sleeping_t0.txt", head)
    
    head.update(5.0)
    dump_to_file("logs/sleeping_t5.txt", head)
    
    head.update(5.0)
    dump_to_file("logs/sleeping_t10.txt", head)

def run_dump2_dump4():
    rng = random.Random(42)
    head = CozmoHead(deterministic=False, rng=rng)
    
    head.set_emotion("thinking", hold=0.1)
    head.update(0.1)
    dump_to_file("dump2.txt", head)
    
    # DUMP 4: deterministic neutral
    head_static = CozmoHead(deterministic=True, rng=rng)
    head_static.update(0.0)
    dump_to_file("dump4.txt", head_static)

if __name__ == "__main__":
    run_idle_series()
    run_sleeping_series()
    run_dump2_dump4()
    print("Dumps generated successfully.")
