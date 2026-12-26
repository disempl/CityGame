"""Менеджер звукового сопровождения.

Загружает WAV-файлы из assets/sounds/, предоставляет методы
для воспроизведения звуков и управления фоновой атмосферой.
Не падает при отсутствии файлов.
"""

from __future__ import annotations

import io
import os
from typing import Optional

import numpy as np
import pygame

from .log_debug import log_debug


class SoundManager:
    """Управляет загрузкой и воспроизведением звуков."""

    # Громкости по умолчанию для каждого типа звука (увеличены в 2 раза для диагностики)
    DEFAULT_VOLUMES: dict[str, float] = {
        "ambient_hum": 0.60,
        "ambient_static": 0.24,
        "key_press": 0.90,
        "key_delete": 0.90,
        "type_char": 0.50,
        "ui_blip": 0.70,
        "ui_confirm": 0.90,
        "ui_cancel": 0.80,
        "error": 1.0,
        "life_lost": 1.0,
        "robot_hit": 1.0,
        "missed_lie": 1.0,
        "level_complete": 1.0,
        "power_off": 1.0,
        "boot_sequence": 0.80,
        "terminal_pulse": 0.50,
        "static_loop": 0.40,
    }

    def __init__(self, sound_dir: str | None = None, enabled: bool = True) -> None:
        """Инициализирует менеджер звуков.

        Args:
            sound_dir: Путь к папке с WAV-файлами. По умолчанию assets/sounds/.
            enabled: Флаг включения/выключения звука.
        """
        self.enabled = enabled
        self.master_volume: float = 1.0
        self.music_volume: float = 0.5
        self.sfx_volume: float = 1.0
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._ambient_channels: list[pygame.mixer.Channel] = []
        # Кеш процедурно-сгенерированных звуков
        self._procedural_cache: dict[str, pygame.mixer.Sound] = {}

        if sound_dir is None:
            sound_dir = os.path.join(
                os.path.dirname(__file__), "..", "assets", "sounds"
            )
        self._sound_dir = os.path.normpath(sound_dir)
        log_debug(f"[SOUND] Mixer initialized: {pygame.mixer.get_init()}")
        self._load_all_sounds()

    def _load_all_sounds(self) -> None:
        """Загружает все доступные WAV и MP3 файлы из sound_dir."""
        if not os.path.isdir(self._sound_dir):
            log_debug(f"[SOUND] Directory not found: {self._sound_dir}")
            return

        for filename in os.listdir(self._sound_dir):
            if not filename.lower().endswith((".wav", ".mp3")):
                continue
            # Убираем расширение (.wav или .mp3)
            sound_name = os.path.splitext(filename)[0]
            filepath = os.path.join(self._sound_dir, filename)
            try:
                if os.path.exists(filepath):
                    self._sounds[sound_name] = pygame.mixer.Sound(filepath)
                    log_debug(f"[SOUND] Loaded: {sound_name}")
            except Exception as e:
                # Если файл повреждён или не может быть загружен — пропускаем
                log_debug(f"[SOUND] Failed to load {sound_name}: {e}")

    def play(self, sound_name: str, volume: float = 1.0) -> None:
        """Воспроизводит звук.

        Args:
            sound_name: Имя звука (без .wav).
            volume: Локальная громкость 0.0-1.0.
        """
        if not self.enabled:
            log_debug(f"[SOUND] Disabled, skipping: {sound_name}")
            return
        if sound_name not in self._sounds:
            log_debug(f"[SOUND] Not found: {sound_name}")
            return

        final_vol = self.master_volume * self.sfx_volume * volume
        log_debug(f"[SOUND] Playing: {sound_name} (vol={final_vol:.2f}, sfx_vol={self.sfx_volume:.2f})")
        sound = self._sounds[sound_name]
        ch = sound.play()
        if ch is not None:
            ch.set_volume(final_vol)

    def play_key_press(self, volume: float = 0.45) -> None:
        """Воспроизводит звук нажатия клавиши."""
        self.play("key_press", volume)

    def play_key_delete(self, volume: float = 0.45) -> None:
        """Воспроизводит звук удаления символа."""
        self.play("key_delete", volume)

    def play_type_char(self, volume: float = 0.25) -> None:
        """Воспроизводит звук печатания символа (типографский)."""
        self.play("type_char", volume)

    def play_ui_blip(self, volume: float = 0.35) -> None:
        """Воспроизводит звук выбора в меню."""
        self.play("ui_blip", volume)

    def play_ui_confirm(self, volume: float = 0.45) -> None:
        """Воспроизводит звук подтверждения."""
        self.play("ui_confirm", volume)

    def play_ui_cancel(self, volume: float = 0.40) -> None:
        """Воспроизводит звук отмены."""
        self.play("ui_cancel", volume)

    def play_error(self, volume: float = 0.65) -> None:
        """Воспроизводит звук ошибки."""
        self.play("error", volume)

    def play_life_lost(self, volume: float = 0.75) -> None:
        """Воспроизводит звук потери жизни."""
        self.play("life_lost", volume)

    def play_robot_hit(self, volume: float = 0.65) -> None:
        """Воспроизводит звук попадания по роботу."""
        self.play("robot_hit", volume)

    def play_missed_lie(self, volume: float = 0.65) -> None:
        """Воспроизводит звук пропущенной лжи."""
        self.play("missed_lie", volume)

    def play_level_complete(self, volume: float = 0.55) -> None:
        """Воспроизводит звук завершения уровня."""
        self.play("level_complete", volume)

    def play_power_off(self, volume: float = 0.60) -> None:
        """Воспроизводит звук выключения."""
        self.play("power_off", volume)

    def play_boot_sequence(self, volume: float = 0.40) -> None:
        """Воспроизводит звук загрузки."""
        self.play("boot_sequence", volume)

    def start_ambience(self) -> None:
        """Запускает зацикленную фоновую атмосферу (hum + static)."""
        if not self.enabled:
            return

        self.stop_ambience()
        for name in ("ambient_hum", "ambient_static"):
            if name in self._sounds:
                sound = self._sounds[name]
                vol = self.DEFAULT_VOLUMES.get(name, 0.2)
                ch = sound.play(-1)  # -1 = бесконечное повторение
                if ch is not None:
                    ch.set_volume(self.master_volume * self.music_volume * vol)
                    self._ambient_channels.append(ch)

    def stop_ambience(self) -> None:
        """Останавливает фоновую атмосферу."""
        for ch in self._ambient_channels:
            try:
                ch.stop()
            except Exception:
                pass
        self._ambient_channels.clear()

    def start_menu_music(self) -> None:
        """Запускает музыку главного меню (Terminal Pulse)."""
        if not self.enabled:
            return
        self.stop_music()
        if "Terminal Pulse" in self._sounds:
            sound = self._sounds["Terminal Pulse"]
            vol = self.DEFAULT_VOLUMES.get("terminal_pulse", 0.50)
            ch = sound.play(-1)
            if ch is not None:
                ch.set_volume(self.master_volume * self.music_volume * vol)
                self._ambient_channels.append(ch)

    def start_game_music(self) -> None:
        """Запускает игровую музыку (Static Loop)."""
        if not self.enabled:
            return
        self.stop_music()
        if "Static Loop" in self._sounds:
            sound = self._sounds["Static Loop"]
            vol = self.DEFAULT_VOLUMES.get("static_loop", 0.40)
            ch = sound.play(-1)
            if ch is not None:
                ch.set_volume(self.master_volume * self.music_volume * vol)
                self._ambient_channels.append(ch)

    def stop_music(self) -> None:
        """Останавливает фоновую музыку (Terminal Pulse / Static Loop)."""
        # Останавливаем только музыкальные каналы, если они есть в _ambient_channels
        # (упрощённо: очищаем все ambient-каналы, так как они используются для музыки и эмбиента)
        self.stop_ambience()

    def stop_all(self) -> None:
        """Останавливает все воспроизводимые звуки."""
        self.stop_ambience()
        try:
            pygame.mixer.stop()
        except Exception:
            pass

    def set_master_volume(self, volume: float) -> None:
        """Устанавливает мастер-громкость.

        Args:
            volume: Громкость 0.0 (тишина) — 1.0 (максимум).
        """
        volume = max(0.0, min(1.0, volume))
        self.master_volume = volume
        # Обновляем громкость ambient-каналов (музыка)
        for ch in self._ambient_channels:
            try:
                ch.set_volume(self.master_volume * self.music_volume)
            except Exception:
                pass
    
    def set_music_volume(self, volume: float) -> None:
        """Устанавливает громкость музыки (меню и игры).

        Args:
            volume: Громкость 0.0 (тишина) — 1.0 (максимум).
        """
        volume = max(0.0, min(1.0, volume))
        self.music_volume = volume
        # Применяем к музыкальным каналам (Terminal Pulse, Static Loop)
        # Используем master_volume * music_volume для финальной громкости
        for ch in self._ambient_channels:
            try:
                ch.set_volume(self.master_volume * self.music_volume)
            except Exception:
                pass

    def set_sfx_volume(self, volume: float) -> None:
        """Устанавливает громкость SFX (отдельно от музыки).

        Args:
            volume: Громкость 0.0 (тишина) — 1.0 (максимум).
        """
        self.sfx_volume = max(0.0, min(1.0, volume))

    def _numpy_to_sound(self, samples: np.ndarray, sample_rate: int = 44100) -> pygame.mixer.Sound:
        """Конвертирует numpy-массив float32 [-1,1] в pygame.mixer.Sound."""
        # Нормализация и конвертация в int16
        samples = np.clip(samples, -1.0, 1.0)
        int_samples = (samples * 32767).astype(np.int16)
        # Стерео: дублируем моно в оба канала
        stereo = np.column_stack((int_samples, int_samples))
        return pygame.sndarray.make_sound(stereo)

    def _get_or_create_procedural(self, name: str, generator) -> pygame.mixer.Sound | None:
        """Возвращает кешированный процедурный звук или создаёт новый."""
        if name in self._procedural_cache:
            return self._procedural_cache[name]
        try:
            samples = generator()
            sound = self._numpy_to_sound(samples)
            self._procedural_cache[name] = sound
            return sound
        except Exception as e:
            log_debug(f"[SOUND] Procedural generation failed for {name}: {e}")
            return None

    def _gen_hint_sfx(self) -> np.ndarray:
        """Короткий восходящий «дзинь/скан» для подсказки."""
        sr = 44100
        duration = 0.35
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)
        # Восходящая частота: 800 -> 1600 Hz
        freq = 800 + 800 * (t / duration)
        wave = np.sin(2 * np.pi * freq * t)
        # Быстрая атака и затухание
        envelope = np.exp(-3.0 * t) * (1.0 - np.exp(-30.0 * t))
        return (wave * envelope * 0.6).astype(np.float32)

    def _gen_accuse_sfx(self) -> np.ndarray:
        """Удар/разоблачение для обвинения."""
        sr = 44100
        duration = 0.4
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)
        # Низкая частота с шумовым компонентом
        wave = np.sin(2 * np.pi * 150 * t) + 0.3 * np.sin(2 * np.pi * 300 * t)
        # Добавляем короткий шумовой всплеск в начале
        noise = np.random.RandomState(42).uniform(-0.3, 0.3, len(t))
        noise_env = np.exp(-15.0 * t)
        wave = wave + noise * noise_env
        envelope = np.exp(-4.0 * t)
        return (wave * envelope * 0.5).astype(np.float32)

    def _gen_correct_accusation_sfx(self) -> np.ndarray:
        """Короткий низкий «баун» при правильном обвинении."""
        sr = 44100
        duration = 0.35
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)
        # Низкочастотный синус 80 Hz с быстрым затуханием
        wave = np.sin(2 * np.pi * 80 * t)
        envelope = np.exp(-6.0 * t) * (1.0 - np.exp(-40.0 * t))
        return (wave * envelope * 0.7).astype(np.float32)

    def _gen_victory_jingle(self) -> np.ndarray:
        """Победный джингл: мажорное арпеджио (C-E-G-C) 2 секунды."""
        sr = 44100
        note_duration = 0.4
        pause = 0.05
        # Частоты нот C4, E4, G4, C5 (мажорное арпеджио)
        notes = [261.63, 329.63, 392.00, 523.25]
        total_samples = int(sr * (len(notes) * (note_duration + pause)))
        result = np.zeros(total_samples, dtype=np.float32)

        for i, freq in enumerate(notes):
            start = int(i * (note_duration + pause) * sr)
            end = min(start + int(note_duration * sr), total_samples)
            if start >= total_samples:
                break
            t = np.arange(end - start) / sr
            wave = np.sin(2 * np.pi * freq * t)
            # Добавляем гармонику для богатства
            wave += 0.3 * np.sin(2 * np.pi * freq * 2 * t)
            wave += 0.1 * np.sin(2 * np.pi * freq * 3 * t)
            # Envelope: быстрая атака, плавное затухание
            env = np.exp(-2.0 * t) * (1.0 - np.exp(-50.0 * t))
            result[start:end] += (wave * env * 0.3).astype(np.float32)

        # Финальное затухание
        fade_len = int(0.2 * sr)
        if len(result) > fade_len:
            fade = np.linspace(1.0, 0.0, fade_len)
            result[-fade_len:] *= fade.astype(np.float32)
        return result

    def play_hint_sfx(self) -> None:
        """Воспроизводит звук подсказки (процедурный)."""
        if not self.enabled:
            return
        sound = self._get_or_create_procedural("hint_sfx", self._gen_hint_sfx)
        if sound:
            ch = sound.play()
            if ch is not None:
                ch.set_volume(self.master_volume * self.sfx_volume * 0.8)
            log_debug(f"[SOUND] Procedural hint_sfx: len={len(sound.get_raw())} bytes")

    def play_accuse_sfx(self) -> None:
        """Воспроизводит звук обвинения (процедурный)."""
        if not self.enabled:
            return
        sound = self._get_or_create_procedural("accuse_sfx", self._gen_accuse_sfx)
        if sound:
            ch = sound.play()
            if ch is not None:
                ch.set_volume(self.master_volume * self.sfx_volume * 0.7)
            log_debug(f"[SOUND] Procedural accuse_sfx: len={len(sound.get_raw())} bytes")

    def play_correct_accusation_sfx(self) -> None:
        """Воспроизводит звук правильного обвинения (низкий «баун»)."""
        if not self.enabled:
            return
        sound = self._get_or_create_procedural("correct_accusation_sfx", self._gen_correct_accusation_sfx)
        if sound:
            ch = sound.play()
            if ch is not None:
                ch.set_volume(self.master_volume * self.sfx_volume * 0.9)
            log_debug(f"[SOUND] Procedural correct_accusation_sfx: len={len(sound.get_raw())} bytes")

    def play_victory_jingle(self) -> None:
        """Воспроизводит победный джингл (процедурный) или victory.wav если есть."""
        if not self.enabled:
            return
        # Проверяем наличие victory.wav
        victory_path = os.path.join(self._sound_dir, "victory.wav")
        if os.path.exists(victory_path) and "victory" in self._sounds:
            self.play("victory", 0.8)
            log_debug("[SOUND] Playing victory.wav")
        else:
            sound = self._get_or_create_procedural("victory_jingle", self._gen_victory_jingle)
            if sound:
                ch = sound.play()
                if ch is not None:
                    ch.set_volume(self.master_volume * self.sfx_volume * 0.6)
                log_debug(f"[SOUND] Procedural victory_jingle: len={len(sound.get_raw())} bytes (victory.wav not found)")
