"""Тесты SettingsManager с изоляцией через tmp_path.

Все тесты работают во временной директории и НЕ трогают реальный settings.json.
"""

import json
import pytest

from app.settings import SettingsManager, DEFAULT_SETTINGS


@pytest.fixture
def settings_file(tmp_path):
    """Возвращает путь к временному файлу настроек."""
    return tmp_path / "settings.json"


def test_settings_loads_defaults(settings_file):
    """SettingsManager загружает дефолты, если файла нет."""
    assert not settings_file.exists(), "Файл не должен существовать в начале теста"

    manager = SettingsManager(settings_file=str(settings_file))

    assert manager.settings == DEFAULT_SETTINGS
    assert manager.get("crt_enabled") is True
    assert manager.get("master_volume") == 0.7


def test_settings_saves_and_loads(settings_file):
    """SettingsManager корректно сохраняет и загружает настройки."""
    manager = SettingsManager(settings_file=str(settings_file))
    manager.set("crt_enabled", False)
    manager.set("master_volume", 0.9)

    # Проверяем, что файл создан во временной директории
    assert settings_file.exists(), "Файл должен быть создан"

    # Проверяем содержимое файла
    with open(settings_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["crt_enabled"] is False
    assert data["master_volume"] == 0.9

    # Проверяем, что новый менеджер загружает эти значения
    manager2 = SettingsManager(settings_file=str(settings_file))
    assert manager2.get("crt_enabled") is False
    assert manager2.get("master_volume") == 0.9


def test_settings_applies_volume(settings_file):
    """SettingsManager применяет громкость к sound_manager."""
    class MockSoundManager:
        def __init__(self):
            self.master_vol = 0.0
            self.music_vol = 0.0

        def set_master_volume(self, vol):
            self.master_vol = vol

        def set_music_volume(self, vol):
            self.music_vol = vol

    mock_sound = MockSoundManager()
    manager = SettingsManager(
        sound_manager=mock_sound,
        settings_file=str(settings_file),
    )

    manager.set("master_volume", 0.8)
    assert mock_sound.master_vol == 0.8

    manager.set("music_volume", 0.4)
    assert mock_sound.music_vol == 0.4
