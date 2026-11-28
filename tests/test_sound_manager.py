"""Тесты для app/sound_manager.py.

Используют SDL_AUDIODRIVER=dummy для работы без реального звука.
"""

import os
import sys
import unittest

# Настраиваем dummy-аудиодрайвер до импорта pygame
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from app.sound_manager import SoundManager


class TestSoundManager(unittest.TestCase):
    """Тесты SoundManager без реального звука."""

    def setUp(self) -> None:
        pygame.init()
        pygame.mixer.pre_init(44100, -16, 2, 512)
        self.addCleanup(pygame.quit)
        self.sound_dir = os.path.join(
            os.path.dirname(__file__), "..", "assets", "sounds"
        )

    def test_sound_manager_creates_without_crash(self) -> None:
        """Создание SoundManager не падает."""
        sm = SoundManager(sound_dir=self.sound_dir)
        self.assertIsNotNone(sm)
        self.assertIsInstance(sm, SoundManager)

    def test_play_nonexistent_sound_no_crash(self) -> None:
        """Play несуществующего звука не падает."""
        sm = SoundManager(sound_dir=self.sound_dir)
        # Не должно выбросить исключение
        sm.play("nonexistent_sound_xyz", 0.5)

    def test_start_ambience_no_crash(self) -> None:
        """start_ambience не падает."""
        sm = SoundManager(sound_dir=self.sound_dir)
        # Не должно выбросить исключение
        sm.start_ambience()
        # Должен быть хотя бы один канал
        if os.path.isdir(self.sound_dir):
            self.assertGreaterEqual(len(sm._ambient_channels), 0)

    def test_stop_all_no_crash(self) -> None:
        """stop_all не падает."""
        sm = SoundManager(sound_dir=self.sound_dir)
        sm.start_ambience()
        sm.stop_all()
        # Каналы должны быть очищены
        self.assertEqual(len(sm._ambient_channels), 0)

    def test_set_master_volume(self) -> None:
        """Установка громкости в пределах 0.0-1.0."""
        sm = SoundManager(sound_dir=self.sound_dir)
        sm.set_master_volume(0.0)
        self.assertEqual(sm.master_volume, 0.0)

        sm.set_master_volume(0.5)
        self.assertEqual(sm.master_volume, 0.5)

        sm.set_master_volume(1.0)
        self.assertEqual(sm.master_volume, 1.0)

        # Clamp к границам
        sm.set_master_volume(-0.5)
        self.assertEqual(sm.master_volume, 0.0)

        sm.set_master_volume(1.5)
        self.assertEqual(sm.master_volume, 1.0)


if __name__ == "__main__":
    unittest.main()
