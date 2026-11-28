"""Golden dumps — построчное сравжение actual/golden для всех 11 фаз.

Генерирует actual дамп через render-логику render_proof и сравнивает
с golden файлами из tests/golden_dumps/.

3.7b4: полная структура, не только ключевые строки.
"""

import difflib
import sys
from pathlib import Path

import pytest
import pygame

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from app.theme import Theme
from app.fonts import FontManager
from app.renderer import Renderer
from app.effects import CRTEffects
from app.tty_grid import TTYTextGrid
from app.robot_head import CozmoHead
from tools.render_proof import (
    _build_boot_controller,
    _build_menu_controller,
    _build_intro_controller,
    _build_player_input_controller,
    _build_scanning_controller,
    _build_robot_answered_controller,
    _build_confirm_accusation_controller,
    _build_hint_used_controller,
    _build_input_error_controller,
    _build_level_won_controller,
    _build_level_lost_controller,
    _build_game_finished_controller,
)

GOLDEN_DIR = ROOT / "tests" / "golden_dumps"
PHASES = [
    "00_boot",
    "01_menu",
    "02_level_intro",
    "03_player_input",
    "04_scanning",
    "05_robot_answered",
    "06_confirm_accusation",
    "07_hint_used",
    "08_input_error",
    "09_level_won",
    "10_level_lost",
    "12_game_finished",
]


def _dump_grid(rows: int, cols: int) -> list[str]:
    """Генерирует дамп сетки из заданных строк/столбцов."""
    grid = TTYTextGrid(cols, rows)
    grid.clear()
    return grid.dump()


def _render_phase(label: str) -> list[str]:
    """Рендерит фазу и возвращает дамп."""
    pygame.font.init()
    surface = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
    surface.fill((10, 10, 10))

    fonts = FontManager()
    import random as _random
    rng = _random.Random(42)
    effects = CRTEffects(Theme.WIDTH, Theme.HEIGHT, Theme, rng)
    effects.enabled = False

    renderer = Renderer(surface, Theme, fonts, effects)

    ctrl = None
    state = None

    if label == "00_boot":
        ctrl = _build_boot_controller()
        from core.game_state import GameState
        gs = GameState()
        gs.phase = "BOOT"
        renderer.draw(gs, ctrl, dt=0.0, effects_enabled=False, target_surface=surface)
    elif label == "01_menu":
        ctrl = _build_menu_controller()
        # Golden dump: устанавливаем deterministic режим для стабильности
        ctrl.head._deterministic = True
        state = ctrl.state if hasattr(ctrl, 'state') else None
        from core.game_state import GameState
        gs = GameState()
        gs.phase = "MENU"
        gs.level = 3
        renderer.draw(gs, ctrl, dt=0.0, effects_enabled=False, target_surface=surface)
    elif label == "02_level_intro":
        ctrl = _build_intro_controller()
        from core.game_state import GameState
        gs = GameState()
        gs.phase = "LEVEL_INTRO"
        gs.level = 3
        gs.target_moves = 20
        gs.player_lives = 3
        gs.robot_lives = 3
        gs.hints_remaining = 3
        gs.moves_used = 0
        from core.levels import LevelConfig
        gs.level_config = LevelConfig(3)
        renderer.draw(gs, ctrl, dt=0.0, effects_enabled=False, target_surface=surface)
    elif label == "03_player_input":
        ctrl = _build_player_input_controller()
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
    elif label == "04_scanning":
        ctrl, _ = _build_scanning_controller()
        ctrl.head.set_emotion("thinking")
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
    elif label == "05_robot_answered":
        ctrl = _build_robot_answered_controller()
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
    elif label == "06_confirm_accusation":
        ctrl, _ = _build_confirm_accusation_controller()
        ctrl._game.state.phase = "CONFIRM_ACCUSATION"
        ctrl.head.set_emotion("neutral")
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
    elif label == "07_hint_used":
        ctrl = _build_hint_used_controller()
        ctrl.state.phase = "PLAYER_INPUT"
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
    elif label == "08_input_error":
        ctrl = _build_input_error_controller()
        ctrl.state.phase = "PLAYER_INPUT"
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
    elif label == "09_level_won":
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
        # Golden dump: deterministic режим (статичный sleeping без левитации)
        ctrl.head._deterministic = True
        ctrl.head.set_emotion("sleeping")
        ctrl.head.update(0.0)  # Применяем deterministic reset
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
    elif label == "10_level_lost":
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
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )
    elif label == "12_game_finished":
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
        renderer.draw(
            ctrl.state, ctrl, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )

    return renderer._grid.dump()


class TestGoldenDumpsExist:
    """Проверка: все golden файлы существуют."""

    @pytest.mark.parametrize("label", PHASES)
    def test_golden_file_exists(self, label: str):
        path = GOLDEN_DIR / f"{label}.golden.txt"
        assert path.exists(), f"Golden файл не найден: {path}"


class TestGoldenDumpsFullMatch:
    """Построчное сравнение actual dump с golden."""

    @pytest.mark.parametrize("label", PHASES)
    def test_exact_match(self, label: str):
        """Actual dump полностью совпадает с golden построчно."""
        golden_path = GOLDEN_DIR / f"{label}.golden.txt"
        if not golden_path.exists():
            pytest.skip(f"Golden файл отсутствует: {golden_path}")

        golden = golden_path.read_text(encoding="utf-8").splitlines()

        # Генерируем actual dump
        actual = _render_phase(label)

        # Проверка высоты
        assert len(actual) == len(golden), (
            f"{label}: высота actual={len(actual)}, golden={len(golden)}"
        )

        # Проверка ширины каждой строки
        for i, (a_line, g_line) in enumerate(zip(actual, golden)):
            assert len(a_line) == len(g_line), (
                f"{label} строка {i}: ширина actual={len(a_line)}, "
                f"golden={len(g_line)}"
            )

        # Построчное сравнение
        if actual != golden:
            diff = difflib.unified_diff(
                golden, actual,
                fromfile=f"golden/{label}",
                tofile=f"actual/{label}",
                lineterm="",
            )
            diff_text = "\n".join(diff)
            pytest.fail(
                f"{label}: дамп не совпадает с golden.\n"
                f"{''.join(diff_text[:2000])}"
            )
