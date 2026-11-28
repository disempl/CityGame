import json
import os

DEFAULT_SETTINGS = {
    "crt_enabled": True,
    "master_volume": 0.7,
    "music_volume": 0.5,
    "sfx_volume": 1.0,
    "typewriter_speed": 1.0,
    "fullscreen": False,
}

# Для обратной совместимости
SETTINGS_FILE = "settings.json"

class SettingsManager:
    def __init__(self, sound_manager=None, settings_file: str | None = None):
        self.sound_manager = sound_manager
        self.settings_file = settings_file or SETTINGS_FILE
        self.settings = self._load()
    
    def _load(self):
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # Оставляем только ключи из DEFAULT_SETTINGS
                filtered = {k: v for k, v in loaded.items() if k in DEFAULT_SETTINGS}
                return {**DEFAULT_SETTINGS, **filtered}
            except (json.JSONDecodeError, IOError):
                pass
        return dict(DEFAULT_SETTINGS)
    
    def save(self):
        with open(self.settings_file, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, indent=2, ensure_ascii=False)
    
    def get(self, key, default=None):
        return self.settings.get(key, default)
    
    def set(self, key, value):
        self.settings[key] = value
        self.save()
        self._apply(key, value)
    
    def _apply(self, key, value):
        if key == "master_volume" and self.sound_manager:
            self.sound_manager.set_master_volume(value)
        elif key == "music_volume" and self.sound_manager:
            self.sound_manager.set_music_volume(value)
        elif key == "sfx_volume" and self.sound_manager:
            self.sound_manager.set_sfx_volume(value)
        elif key == "fullscreen":
            try:
                import pygame
                if value:
                    pygame.display.set_mode((1280, 720), pygame.FULLSCREEN)
                else:
                    pygame.display.set_mode((1280, 720))
            except:
                pass
        elif key == "crt_enabled":
            pass  # CRT toggled via controller.effects_enabled / renderer

    def reset_to_defaults(self):
        """Сбрасывает все настройки к DEFAULT_SETTINGS и применяет их."""
        self.settings = dict(DEFAULT_SETTINGS)
        self.save()
        # Применяем каждую настройку
        for key, value in DEFAULT_SETTINGS.items():
            self._apply(key, value)