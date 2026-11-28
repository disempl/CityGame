"""Тесты для app/effects.py — CRTEffects.

Используем dummy video driver для headless-режима.
"""

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import random
import unittest

from app.effects import CRTEffects
from app.theme import Theme


class TestCRTEffects(unittest.TestCase):
    """Тесты CRT-эффектов."""

    def setUp(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((Theme.WIDTH, Theme.HEIGHT))
        self.rng = random.Random(42)

    def tearDown(self) -> None:
        pygame.quit()

    def test_creates(self) -> None:
        """CRTEffects создаётся без ошибок."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng,
        )
        self.assertIsNotNone(effects.scanlines)
        self.assertIsNotNone(effects.vignette)
        self.assertTrue(effects.enabled)

    def test_apply_no_error(self) -> None:
        """apply() не падает."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng,
        )
        self.screen.fill((5, 5, 5))
        effects.apply(self.screen)
        # Должно вернуть поверхность без исключения

    def test_apply_disabled(self) -> None:
        """apply() с disabled не меняет экран."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng,
        )
        effects.enabled = False
        self.screen.fill((255, 255, 255))
        original = self.screen.get_at((0, 0))
        effects.apply(self.screen)
        # При отключённых эффектах экран не должен меняться
        self.assertEqual(self.screen.get_at((0, 0)), original)

    def test_toggle(self) -> None:
        """toggle() переключает enabled."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng,
        )
        self.assertTrue(effects.enabled)
        effects.toggle()
        self.assertFalse(effects.enabled)
        effects.toggle()
        self.assertTrue(effects.enabled)

    def test_render_text_glow_returns_surface(self) -> None:
        """render_text_glow() возвращает Surface."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng,
        )
        font = pygame.font.Font(pygame.font.get_default_font(), 20)
        surface = effects.render_text_glow("Привет", font, (70, 255, 120))
        self.assertIsInstance(surface, pygame.Surface)
        self.assertGreater(surface.get_width(), 0)
        self.assertGreater(surface.get_height(), 0)

    def test_render_text_glow_not_empty(self) -> None:
        """render_text_glow() возвращает непустую поверхность."""
        effects = CRTEffects(
            Theme.WIDTH, Theme.HEIGHT, Theme, self.rng,
        )
        font = pygame.font.Font(pygame.font.get_default_font(), 20)
        surface = effects.render_text_glow("A", font, (70, 255, 120))

        # Проверяем что есть хотя бы один пиксель с цветом
        has_color = False
        for y in range(surface.get_height()):
            for x in range(surface.get_width()):
                pixel = surface.get_at((x, y))
                if pixel[3] > 0:  # alpha > 0
                    has_color = True
                    break
            if has_color:
                break
        self.assertTrue(has_color)


if __name__ == "__main__":
    unittest.main()
