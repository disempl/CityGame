"""
Менеджер звуков. Предзагрузка всех звуков, воспроизведение через pygame.mixer.
"""

import os
import pygame
import pygame.sndarray
import numpy as np

# ─── Список всех звуков ──────────────────────────────────────────────

# Фоновый шум (ambience)
SOUND_AMBIENT_HUM = "ambient_hum"
SOUND_AMBIENT_STATIC = "ambient_static"

# UI SFX
SOUND_KEY_PRESS = "key_press"
SOUND_KEY_DELETE = "key_delete"
SOUND_TYPE_CHAR = "type_char"
SOUND_UI_BLIP = "ui_blip"
SOUND_UI_CONFIRM = "ui_confirm"
SOUND_UI_CANCEL = "ui_cancel"

# Gameplay SFX
SOUND_ERROR = "error"
SOUND_LIFE_LOST = "life_lost"
SOUND_ROBOT_HIT = "robot_hit"
SOUND_MISSED_LIE = "missed_lie"
SOUND_BOOT_SEQUENCE = "boot_sequence"
SOUND_POWER_OFF = "power_off"
SOUND_LEVEL_COMPLETE = "level_complete"

# Опционально: музыка
SOUND_MUSIC_THEME = "music_theme"

# ─── Карта имён файлов ───────────────────────────────────────────────

_SOUND_FILES = {
    SOUND_AMBIENT_HUM: "ambient_hum.ogg",
    SOUND_AMBIENT_STATIC: "ambient_static.ogg",
    SOUND_KEY_PRESS: "key_press.wav",
    SOUND_KEY_DELETE: "key_delete.wav",
    SOUND_TYPE_CHAR: "type_char.wav",
    SOUND_UI_BLIP: "ui_blip.wav",
    SOUND_UI_CONFIRM: "ui_confirm.wav",
    SOUND_UI_CANCEL: "ui_cancel.wav",
    SOUND_ERROR: "error.wav",
    SOUND_LIFE_LOST: "life_lost.wav",
    SOUND_ROBOT_HIT: "robot_hit.wav",
    SOUND_MISSED_LIE: "missed_lie.ogg",
    SOUND_BOOT_SEQUENCE: "boot_sequence.wav",
    SOUND_POWER_OFF: "power_off.wav",
    SOUND_LEVEL_COMPLETE: "level_complete.wav",
    SOUND_MUSIC_THEME: "music_theme.ogg",
}

# ─── Громкости ───────────────────────────────────────────────────────

_VOLUME_AMBIENT_HUM = 0.35
_VOLUME_AMBIENT_STATIC = 0.12
_VOLUME_MUSIC_THEME = 0.25

_VOLUME_UI = 0.45
_VOLUME_GAMEPLAY = 0.65
_VOLUME_BOOT = 0.55


class SoundManager:
    """Управление звуками: загрузка, воспроизведение, фоновый шум."""

    def __init__(self, sound_dir: str = "assets/sounds"):
        self.sound_dir = sound_dir
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self._channels: dict[str, pygame.mixer.Channel] = {}
        self._ambient_playing = False
        self._music_playing = False

    def load_all(self):
        """Предзагрузить все звуки из папки sound_dir."""
        if not os.path.isdir(self.sound_dir):
            return

        for name, filename in _SOUND_FILES.items():
            path = os.path.join(self.sound_dir, filename)
            if os.path.exists(path):
                try:
                    self.sounds[name] = pygame.mixer.Sound(path)
                except Exception:
                    pass  # Пропускаем неудачные загрузки

        # Если wav-файлы пусты (0 байт), генерируем заглушки
        for name, filename in _SOUND_FILES.items():
            path = os.path.join(self.sound_dir, filename)
            if os.path.exists(path) and os.path.getsize(path) < 44:
                # Файл слишком маленький для валидного wav — генерируем заглушку
                self._generate_stub(name, path)

    def _generate_stub(self, name: str, path: str):
        """Сгенерировать простую wav-заглушку для звука."""
        try:
            duration = 0.15 if ".ogg" not in name else 0.5
            freq = 44100
            samples = int(freq * duration)
            # Простой синусоидальный тон
            t = np.linspace(0, duration, samples)
            if name == SOUND_KEY_PRESS:
                freq_tone = 800
            elif name == SOUND_UI_BLIP:
                freq_tone = 1200
            elif name == SOUND_ERROR:
                freq_tone = 200
            elif name == SOUND_LIFE_LOST:
                freq_tone = 100
            else:
                freq_tone = 600

            arr = (0.3 * np.sin(2 * np.pi * freq_tone * t)).astype(np.float32)
            arr = (arr * 32767).astype(np.int16)
            buffer = arr.tobytes()
            with open(path, "wb") as f:
                # Минимальный wav-заголовок
                f.write(b'RIFF')
                f.write((36 + len(buffer)).to_bytes(4, 'little'))
                f.write(b'WAVE')
                # fmt chunk
                f.write(b'fmt ')
                f.write((16).to_bytes(4, 'little'))  # chunk size
                f.write((1).to_bytes(2, 'little'))    # PCM
                f.write((1).to_bytes(2, 'little'))    # 1 канал
                f.write(freq.to_bytes(4, 'little'))
                f.write((freq * 2).to_bytes(4, 'little'))
                f.write((2).to_bytes(2, 'little'))    # блок alignment
                f.write((16).to_bytes(2, 'little'))   # 16 бит
                # data chunk
                f.write(b'data')
                f.write((len(buffer)).to_bytes(4, 'little'))
                f.write(buffer)

            self.sounds[name] = pygame.mixer.Sound(path)
        except Exception:
            pass

    def play(self, name: str, volume: float | None = None):
        """Воспроизвести звук."""
        if name not in self.sounds:
            return

        sound = self.sounds[name]
        vol = volume or _VOLUME_UI

        # Находим свободный канал
        channel = pygame.mixer.find_channel(True)
        if channel:
            channel.set_volume(vol)
            sound.play(maxloops=0, channel=channel)
            self._channels[name] = channel

    def play_ui_blip(self):
        self.play(SOUND_UI_BLIP)

    def play_confirm(self):
        self.play(SOUND_UI_CONFIRM)

    def play_cancel(self):
        self.play(SOUND_UI_CANCEL)

    def play_key_press(self):
        self.play(SOUND_KEY_PRESS)

    def play_key_delete(self):
        self.play(SOUND_KEY_DELETE)

    def play_type_char(self):
        self.play(SOUND_TYPE_CHAR)

    def play_error(self):
        self.play(SOUND_ERROR, _VOLUME_GAMEPLAY)

    def play_life_lost(self):
        self.play(SOUND_LIFE_LOST, _VOLUME_GAMEPLAY)

    def play_robot_hit(self):
        self.play(SOUND_ROBOT_HIT, _VOLUME_GAMEPLAY)

    def play_missed_lie(self):
        self.play(SOUND_MISSED_LIE, _VOLUME_GAMEPLAY)

    def play_boot_sequence(self):
        self.play(SOUND_BOOT_SEQUENCE, _VOLUME_BOOT)

    def play_power_off(self):
        self.play(SOUND_POWER_OFF, _VOLUME_BOOT)

    def play_level_complete(self):
        self.play(SOUND_LEVEL_COMPLETE, _VOLUME_BOOT)

    # ─── Фоновый шум ──────────────────────────────────────────────────

    def start_ambience(self):
        """Запустить фоновый шум."""
        if self._ambient_playing:
            return

        if SOUND_AMBIENT_HUM in self.sounds:
            ch = pygame.mixer.find_channel(False)
            if ch is None:
                ch = pygame.mixer.Channel(0)
            ch.set_volume(_VOLUME_AMBIENT_HUM)
            self.sounds[SOUND_AMBIENT_HUM].play(maxloops=-1, channel=ch)
            self._channels[SOUND_AMBIENT_HUM] = ch

        if SOUND_AMBIENT_STATIC in self.sounds:
            ch = pygame.mixer.find_channel(False)
            if ch is None:
                ch = pygame.mixer.Channel(1)
            ch.set_volume(_VOLUME_AMBIENT_STATIC)
            self.sounds[SOUND_AMBIENT_STATIC].play(maxloops=-1, channel=ch)
            self._channels[SOUND_AMBIENT_STATIC] = ch

        self._ambient_playing = True

    def stop_ambience(self):
        """Остановить фоновый шум."""
        for name in (SOUND_AMBIENT_HUM, SOUND_AMBIENT_STATIC):
            if name in self._channels:
                ch = self._channels[name]
                ch.fadeout(500)
        self._ambient_playing = False

    # ─── Музыка ───────────────────────────────────────────────────────

    def start_music(self):
        """Запустить фоновую музыку."""
        if self._music_playing or SOUND_MUSIC_THEME not in self.sounds:
            return
        ch = pygame.mixer.find_channel(False)
        if ch is None:
            ch = pygame.mixer.Channel(2)
        ch.set_volume(_VOLUME_MUSIC_THEME)
        self.sounds[SOUND_MUSIC_THEME].play(maxloops=-1, channel=ch)
        self._channels[SOUND_MUSIC_THEME] = ch
        self._music_playing = True

    def stop_music(self):
        """Остановить музыку."""
        if SOUND_MUSIC_THEME in self._channels:
            self._channels[SOUND_MUSIC_THEME].fadeout(800)
        self._music_playing = False

    # ─── Очистка ──────────────────────────────────────────────────────

    def stop_all(self):
        """Остановить все звуки."""
        pygame.mixer.fadeout(300)
        self._ambient_playing = False
        self._music_playing = False
        self._channels.clear()
