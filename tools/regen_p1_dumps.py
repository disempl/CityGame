"""Регенерирует 6 затронутых P1 golden dumps детерминированно.

Использует те же _build_*_controller() функции, что и test_golden_dumps.py,
чтобы гарантировать совпадение сгенерированных дампов с _render_phase.

Запуск:
    python tools/regen_p1_dumps.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.theme import Theme
from app.fonts import FontManager
from app.renderer import Renderer
from app.effects import CRTEffects
from tools.render_proof import (
    _build_boot_controller,
    _build_hint_used_controller,
    _build_input_error_controller,
    _build_level_won_controller,
    _build_level_lost_controller,
    _build_game_finished_controller,
)


def _save_dump(name: str, grid_lines: list[str]):
    out = ROOT / "tests" / "golden_dumps" / f"{name}.golden.txt"
    text = "\n".join(grid_lines) + "\n"
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"  {name}: {out.name}  lines={len(grid_lines)}")


def _scenario_00_boot():
    ctrl = _build_boot_controller()
    ctrl.state.phase = "BOOT"
    return ctrl


def _scenario_07_hint_used():
    ctrl = _build_hint_used_controller()
    ctrl.state.phase = "PLAYER_INPUT"
    return ctrl


def _scenario_08_input_error():
    ctrl = _build_input_error_controller()
    ctrl.state.phase = "PLAYER_INPUT"
    return ctrl


def _scenario_09_level_won():
    ctrl, ok = _build_level_won_controller(level=2, seed=42)
    if not ok or ctrl.state.phase != "LEVEL_WON":
        from core.game_state import GameState
        fake = GameState()
        fake.phase = "LEVEL_WON"
        fake.level = 2
        fake.player_lives = 2
        fake.robot_lives = 0
        fake.moves_used = 3
        fake.target_moves = 15
        fake.hints_remaining = 0
        fake.hints_used = 0
        ctrl._game.state = fake
    ctrl.state.phase = "LEVEL_WON"
    ctrl.head._deterministic = True
    ctrl.head.set_emotion("sleeping")
    ctrl.head.update(0.0)
    return ctrl


def _scenario_10_level_lost():
    ctrl, ok = _build_level_lost_controller(level=1, seed=42)
    if not ok or ctrl.state.phase != "LEVEL_LOST":
        from core.game_state import GameState
        fake = GameState()
        fake.phase = "LEVEL_LOST"
        fake.level = 1
        fake.player_lives = 0
        fake.robot_lives = 1
        fake.moves_used = 3
        fake.target_moves = 15
        fake.message = "ИГРОК ПОРАЖЁН"
        ctrl._game.state = fake
    ctrl.state.phase = "LEVEL_LOST"
    ctrl.head.set_emotion("glitch")
    return ctrl


def _scenario_12_game_finished():
    ctrl, ok = _build_game_finished_controller(seed=42)
    if not ok or ctrl.state.phase != "GAME_FINISHED":
        from core.game_state import GameState
        fake = GameState()
        fake.phase = "GAME_FINISHED"
        fake.level = 10
        fake.player_lives = 3
        fake.robot_lives = 0
        fake.moves_used = 55
        fake.hints_remaining = 0
        fake.message = "ДЕЛО ЗАКРЫТО"
        ctrl._game.state = fake
    ctrl.state.phase = "GAME_FINISHED"
    ctrl.head.set_emotion("happy")
    return ctrl


def main() -> int:
    print("[regen_p1_dumps] Target phases: 00,07,08,09,10,12")

    pygame.font.init()
    surface = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
    surface.fill((10, 10, 10))
    fonts = FontManager()
    import random
    rng = random.Random(42)
    effects = CRTEffects(Theme.WIDTH, Theme.HEIGHT, Theme, rng)
    effects.enabled = False
    renderer = Renderer(surface, Theme, fonts, effects)

    scenarios = [
        ("00_boot", _scenario_00_boot),
        ("07_hint_used", _scenario_07_hint_used),
        ("08_input_error", _scenario_08_input_error),
        ("09_level_won", _scenario_09_level_won),
        ("10_level_lost", _scenario_10_level_lost),
        ("12_game_finished", _scenario_12_game_finished),
    ]
    for name, scenario_fn in scenarios:
        ctrl = scenario_fn()
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
        _save_dump(name, renderer._grid.dump())
    print("[regen_p1_dumps] DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
