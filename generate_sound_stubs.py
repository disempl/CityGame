#!/usr/bin/env python3
"""
Генератор звуковых заглушек для CRT-терминала CityGame.
Создаёт пустые wav-файлы-заглушки в assets/sounds/.
Все звуки также генерируются программно при первом запуске через SoundManager.
"""

import os
import struct
import sys


def create_empty_wav(filepath: str, duration_sec: float = 0.01,
                     frequency: int = 44100, channels: int = 1,
                     bits_per_sample: int = 16):
    """Создать минимальный валидный WAV-файл с тишиной."""
    sample_rate = frequency
    blocks_per_sample = (channels * bits_per_sample) // 8
    audio_bytes = int(sample_rate * duration_sec) * blocks_per_sample

    with open(filepath, "wb") as f:
        # RIFF header
        f.write(b'RIFF')
        f.write(struct.pack('<I', 36 + audio_bytes))
        f.write(b'WAVE')
        # fmt chunk
        f.write(b'fmt ')
        f.write(struct.pack('<I', 16))  # chunk size
        f.write(struct.pack('<H', 1))   # PCM
        f.write(struct.pack('<H', channels))
        f.write(struct.pack('<I', sample_rate))
        f.write(struct.pack('<I', sample_rate * blocks_per_sample))
        f.write(struct.pack('<H', blocks_per_sample))
        f.write(struct.pack('<H', bits_per_sample))
        # data chunk
        f.write(b'data')
        f.write(struct.pack('<I', audio_bytes))
        # silence
        f.write(b'\x00' * audio_bytes)


def main():
    sound_dir = "assets/sounds"
    os.makedirs(sound_dir, exist_ok=True)

    sounds = [
        # UI SFX
        ("ambient_hum.ogg", 2.0),
        ("ambient_static.ogg", 2.0),
        ("key_press.wav", 0.05),
        ("key_delete.wav", 0.05),
        ("type_char.wav", 0.03),
        ("ui_blip.wav", 0.05),
        ("ui_confirm.wav", 0.08),
        ("ui_cancel.wav", 0.08),
        # Gameplay SFX
        ("error.wav", 0.3),
        ("life_lost.wav", 0.5),
        ("robot_hit.wav", 0.4),
        ("missed_lie.ogg", 1.0),
        ("boot_sequence.wav", 0.8),
        ("power_off.wav", 1.0),
        ("level_complete.wav", 0.6),
        # Music
        ("music_theme.ogg", 5.0),
    ]

    for name, duration in sounds:
        path = os.path.join(sound_dir, name)
        ext = os.path.splitext(name)[1].lower()

        if ext == ".wav":
            create_empty_wav(path, duration_sec=duration)
            print(f"Created: {path} ({duration}s)")
        elif ext == ".ogg":
            # Для ogg создаём wav-заглушку с другим именем
            wav_path = os.path.splitext(path)[0] + ".wav"
            create_empty_wav(wav_path, duration_sec=duration)
            print(f"Created (wav placeholder): {wav_path} (for {name})")
        else:
            print(f"Warning: unknown extension for {name}")

    print(f"\nAll sound stubs created in {sound_dir}/")
    print("Note: sounds will be auto-generated on first run if empty.")


if __name__ == "__main__":
    main()
