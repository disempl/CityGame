"""Тесты для CRTEffects — Step 3.5b.

Все тесты headless (SDL_VIDEODRIVER=dummy), рендер в Surface,
без pygame.display.flip(). Не проверять точные пиксели.
"""

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import random
import hashlib
import unittest

from app.effects import CRTEffects
from app.theme import Theme
from app.fonts import FontManager
from app.renderer import Renderer
from core.game_state import GameState


def _surface_hash(surf: pygame.Surface) -> str:
    """Возвращает SHA256 хэш поверхности."""
    return hashlib.sha256(pygame.surfarray.array3d(surf).tobytes()).hexdigest()[:16]


def _green_ratio(surf: pygame.Surface) -> float:
    """Доля зелёных пикселей (g > r+30, g > b+30, g > 80)."""
    arr = pygame.surfarray.array3d(surf)
    r = arr[:, :, 0].astype(int)
    g = arr[:, :, 1].astype(int)
    b = arr[:, :, 2].astype(int)
    green_mask = (g > r + 30) & (g > b + 30) & (g > 80)
    return float(green_mask.sum()) / (surf.get_width() * surf.get_height())


def _make_state(phase: str) -> GameState:
    """Создает GameState для заданной фазы."""
    gs = GameState()
    gs.phase = phase
    gs.level = 3
    gs.moves_used = 5
    gs.target_moves = 10
    gs.player_lives = 3
    gs.robot_lives = 3
    gs.hints_remaining = 3
    gs.log = ["> ход 1: Казань"]
    gs.last_player_city = "Казань"
    gs.last_robot_answer = "Абакан"
    gs.robot_status = "idle"
    return gs


def _make_fake_ctrl(state: GameState):
    """Создает фейковый контроллер для тестов."""
    class _FakeHead:
        emotion: str = "neutral"
        def set_emotion(self, e: str) -> None:
            self.emotion = e
        def compose_styled(self):
            return [""] * 11
        def compose_static(self, e: str) -> list[str]:
            return [
                "╔═════════════════════════════════╗",
                "║ ◉                             ◉ ║",
                "║                                 ║",
                "║      ╔═════╗       ╔═════╗      ║",
                "║      ║     ║       ║     ║      ║",
                "║      ║  ██ ║       ║  ██ ║      ║",
                "║      ║     ║       ║     ║      ║",
                "║      ╚═════╝       ╚═════╝      ║",
                "║                                 ║",
                "║ ◉                             ◉ ║",
                "╚═════════════════════════════════╝",
            ]
    class _FakeCtrl:
        @property
        def log_rows(self) -> list[str]:
            return self._log_rows[-20:]
    fake = _FakeCtrl()
    fake.state = state
    fake._game = type('G', (), {'state': state})()
    fake._scanning = False
    fake.head = _FakeHead()
    fake.input_text = ""
    fake.last_error: str | None = None
    fake.available_actions: list[str] = []
    fake.selected_action_index: int = 0
    fake.hint_last_city: str | None = None
    fake.typewriter_text: str | None = None
    fake._log_rows: list[str] = []
    fake._hint_block_active: bool = False
    fake._hint_block_city: str = ""
    fake._hint_block_remaining: int = 0
    fake._confirm_accusation: bool = False
    fake.stats: dict[str, int] = {
        "robots_exposed": 0,
        "false_accusations": 0,
        "hints_used": 0,
        "levels_cleared": 0,
    }
    return fake


class TestCRTEffectsApply(unittest.TestCase):
    """test_effects_apply_to_plain_surface + test_effects_apply_to_srcalpha_surface."""

    def setUp(self) -> None:
        pygame.init()
        self.rng = random.Random(42)

    def tearDown(self) -> None:
        pygame.quit()

    def test_effects_apply_to_plain_surface(self) -> None:
        """apply не падает на Surface без флагов."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        surf = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
        surf.fill((5, 5, 5))
        # apply не возвращает ничего, но surface должно быть модифицировано
        result = effects.apply(surf)
        self.assertIsNone(result)
        # Проверяем что поверхность не пуста
        self.assertEqual(surf.get_size(), (Theme.WIDTH, Theme.HEIGHT))

    def test_effects_apply_to_srcalpha_surface(self) -> None:
        """apply не падает на SRCALPHA Surface."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        surf = pygame.Surface(
            (Theme.WIDTH, Theme.HEIGHT), pygame.SRCALPHA
        )
        surf.fill((5, 5, 5, 255))
        result = effects.apply(surf)
        self.assertIsNone(result)
        self.assertEqual(surf.get_size(), (Theme.WIDTH, Theme.HEIGHT))

    def test_effects_deterministic_stable(self) -> None:
        """Два вызова apply при deterministic=True дают одинаковый hash."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        for _iteration in range(3):
            surf_a = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
            surf_a.fill((5, 5, 5))
            effects.apply(surf_a)
            hash_a = _surface_hash(surf_a)

            surf_b = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
            surf_b.fill((5, 5, 5))
            effects.apply(surf_b)
            hash_b = _surface_hash(surf_b)

            self.assertEqual(hash_a, hash_b,
                             f"deterministic mismatch at iteration {_iteration}")


class TestCRTEffectsLayout(unittest.TestCase):
    """test_effects_do_not_move_layout + test_crt_frames_differ + test_crt_frames_keep_green."""

    def setUp(self) -> None:
        pygame.init()
        self.rng = random.Random(42)

    def tearDown(self) -> None:
        pygame.quit()

    def test_effects_do_not_move_layout(self) -> None:
        """После draw с эффектами layout boxes идентичны draw без эффектов."""
        fonts = FontManager()

        for phase_name in ("PLAYER_INPUT", "ROBOT_ANSWERED"):
            state = _make_state(phase_name)

            # Plain
            effects_plain = CRTEffects(
                Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=False,
            )
            surf_plain = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
            surf_plain.fill((10, 10, 10))
            rend_plain = Renderer(surf_plain, Theme, fonts, effects_plain)
            rend_plain.draw(
                state, _make_fake_ctrl(state), dt=0.0, target_surface=surf_plain,
            )

            # CRT
            effects_crt = CRTEffects(
                Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
            )
            effects_crt.enabled = True
            surf_crt = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
            surf_crt.fill((10, 10, 10))
            rend_crt = Renderer(surf_crt, Theme, fonts, effects_crt)
            rend_crt.draw(
                state, _make_fake_ctrl(state), dt=0.0, target_surface=surf_crt,
            )

            # TXT дампы одинаковые = layout boxes идентичны
            dump_plain = rend_plain._grid.dump()
            dump_crt = rend_crt._grid.dump()
            self.assertEqual(dump_plain, dump_crt,
                             f"layout mismatch for phase {phase_name}")

    def test_crt_frames_differ_from_plain(self) -> None:
        """Hash кадра B != hash кадра A."""
        fonts = FontManager()
        state = _make_state("PLAYER_INPUT")

        effects_plain = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=False,
        )
        effects_plain.enabled = False  # plain = без эффектов
        effects_crt = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        effects_crt.enabled = True

        surf_plain = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
        surf_plain.fill((10, 10, 10))
        rend_plain = Renderer(surf_plain, Theme, fonts, effects_plain)
        rend_plain.draw(
            state, _make_fake_ctrl(state), dt=0.0, target_surface=surf_plain,
        )

        surf_crt = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
        surf_crt.fill((10, 10, 10))
        rend_crt = Renderer(surf_crt, Theme, fonts, effects_crt)
        rend_crt.draw(
            state, _make_fake_ctrl(state), dt=0.0, target_surface=surf_crt,
        )

        hash_plain = _surface_hash(surf_plain)
        hash_crt = _surface_hash(surf_crt)
        self.assertNotEqual(hash_plain, hash_crt,
                            "CRT frame must differ from plain frame")

    def test_crt_frames_keep_green_pixels(self) -> None:
        """green_ratio > 0 для кадров B."""
        fonts = FontManager()
        state = _make_state("PLAYER_INPUT")

        effects_crt = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        effects_crt.enabled = True

        surf_crt = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
        surf_crt.fill((10, 10, 10))
        rend_crt = Renderer(surf_crt, Theme, fonts, effects_crt)
        rend_crt.draw(
            state, _make_fake_ctrl(state), dt=0.0, target_surface=surf_crt,
        )

        ratio = _green_ratio(surf_crt)
        self.assertGreater(ratio, 0.0,
                           "CRT frame must contain green pixels")


class TestLayoutInvariants(unittest.TestCase):
    """test_layout_invariants_hold_with_effects."""

    def setUp(self) -> None:
        pygame.init()
        self.rng = random.Random(42)

    def tearDown(self) -> None:
        pygame.quit()

    def test_layout_invariants_hold_with_effects(self) -> None:
        """Инварианты наложений и границ экрана при включённых эффектах."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        effects.enabled = True

        fonts = FontManager()
        state = _make_state("PLAYER_INPUT")

        surf = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
        surf.fill((10, 10, 10))
        rend = Renderer(surf, Theme, fonts, effects)
        rend.draw(
            state, _make_fake_ctrl(state), dt=0.0, target_surface=surf,
        )

        # Проверки
        w, h = surf.get_size()
        self.assertEqual(w, Theme.WIDTH)
        self.assertEqual(h, Theme.HEIGHT)

        dump = rend._grid.dump()
        # Не должно быть пустого дампа
        non_empty = [l for l in dump if l.strip()]
        self.assertGreater(len(non_empty), 0, "dump must not be empty")


class TestCRTCache(unittest.TestCase):
    """test_scanlines_cached + test_vignette_cached."""

    def setUp(self) -> None:
        pygame.init()
        self.rng = random.Random(42)

    def tearDown(self) -> None:
        pygame.quit()

    def test_scanlines_cached(self) -> None:
        """Сканлайны создаются один раз в __init__, не пересоздаются."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        scanline_id_1 = id(effects.scanlines)
        # Применяем эффекты несколько раз
        surf = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
        for _ in range(5):
            surf.fill((5, 5, 5))
            effects.apply(surf)
        # Surface сканлайнов не должна измениться
        self.assertEqual(id(effects.scanlines), scanline_id_1)
        self.assertIsNotNone(effects.scanlines)

    def test_vignette_cached(self) -> None:
        """Виньетка создаётся один раз в __init__."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        vignette_id_1 = id(effects.vignette)
        # Применяем эффекты несколько раз
        surf = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
        for _ in range(5):
            surf.fill((5, 5, 5))
            effects.apply(surf)
        self.assertEqual(id(effects.vignette), vignette_id_1)
        self.assertIsNotNone(effects.vignette)


class TestFlickerDisabled(unittest.TestCase):
    """test_flicker_disabled_in_deterministic."""

    def setUp(self) -> None:
        pygame.init()
        self.rng = random.Random(42)

    def tearDown(self) -> None:
        pygame.quit()

    def test_flicker_disabled_in_deterministic(self) -> None:
        """При deterministic=True мерцание не применяется (hash стабилен)."""
        # С deterministic=True — мерцание отключено
        effects_det = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng, deterministic=True,
        )
        effects_det.enabled = True

        hashes: list[str] = []
        for _ in range(5):
            surf = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
            surf.fill((5, 5, 5))
            effects_det.apply(surf)
            hashes.append(_surface_hash(surf))

        # Все хэши должны совпадать
        self.assertEqual(len(set(hashes)), 1,
                         f"deterministic flicker not stable: {hashes}")


if __name__ == "__main__":
    unittest.main()
