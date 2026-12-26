import json
import os

from .paths import get_app_dir, atomic_write_json
from .log_debug import log_debug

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

# Единый источник списка настроек (баг F-16): renderer рисует из него,
# контроллер по нему ходит (UP/DOWN) и циклически меняет значения
# (LEFT/RIGHT). Формат: (метка, ключ, циклические варианты).
VOLUME_STEPS = [round(i / 10, 1) for i in range(11)]

SETTINGS_ITEMS = [
    ("ВИЗУАЛЬНЫЕ ЭФФЕКТЫ (CRT)", "crt_enabled", [True, False]),
    ("ПОЛНЫЙ ЭКРАН", "fullscreen", [True, False]),
    ("СКОРОСТЬ ТЕКСТА", "typewriter_speed", [0.5, 1.0, 2.0]),
    ("ГРОМКОСТЬ ЗВУКОВ", "master_volume", VOLUME_STEPS),
    ("ГРОМКОСТЬ МУЗЫКИ", "music_volume", VOLUME_STEPS),
    ("ГРОМКОСТЬ SFX", "sfx_volume", VOLUME_STEPS),
]

# Пункт «СБРОСИТЬ НАСТРОЙКИ» — последняя строка меню, значений не имеет.
RESET_SETTINGS_LABEL = "СБРОСИТЬ НАСТРОЙКИ"

class SettingsManager:
    def __init__(
        self,
        sound_manager=None,
        settings_file: str | None = None,
        display_callback=None,
    ):
        self.sound_manager = sound_manager
        # Путь от каталога данных, а не от «рабочей папки» ярлыка (F-09)
        self.settings_file = settings_file or os.path.join(
            get_app_dir(), SETTINGS_FILE
        )
        # Callback(value: bool) для применения fullscreen без падения
        # внутри менеджера (F-08): __main__ пересоздаёт режим окна
        # и обновляет surface рендерера.
        self.display_callback = display_callback
        self.settings = self._load()
    
    def _load(self):
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # Битые настройки (не словарь, например [1,2]) — дефолты,
                # без AttributeError (review-0002 finding 1; симметрично
                # F-19 в save_manager)
                if not isinstance(loaded, dict):
                    return dict(DEFAULT_SETTINGS)
                # Оставляем только ключи из DEFAULT_SETTINGS
                filtered = {k: v for k, v in loaded.items() if k in DEFAULT_SETTINGS}
                return {**DEFAULT_SETTINGS, **filtered}
            except (json.JSONDecodeError, IOError, UnicodeDecodeError):
                pass
        return dict(DEFAULT_SETTINGS)
    
    def save(self):
        # Атомарная запись: temp + os.replace (F-09)
        atomic_write_json(self.settings_file, self.settings)
    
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
            # F-08: fullscreen применяется через callback — __main__
            # пересоздаёт режим окна (размеры из Theme, не хардкод) и
            # обновляет surface рендерера. Без callback — fallback ниже.
            if self.display_callback:
                self.display_callback(bool(value))
            else:
                _apply_fullscreen_pygame(bool(value))
        elif key == "crt_enabled":
            # Runtime-флаг живёт в controller.effects_enabled (баг F-07):
            # __main__ применяет настройку при старте, контроллер
            # синхронизирует его в toggle_effects/_cycle_setting.
            pass

    def reset_to_defaults(self):
        """Сбрасывает все настройки к DEFAULT_SETTINGS и применяет их."""
        self.settings = dict(DEFAULT_SETTINGS)
        self.save()
        # Применяем каждую настройку
        for key, value in DEFAULT_SETTINGS.items():
            self._apply(key, value)


def _apply_fullscreen_pygame(value: bool) -> None:
    """Fallback применения fullscreen без display_callback.

    Размеры — из Theme (F-08: раньше было захардкожено (1280, 720)
    и голый except: pass проглатывал ошибки). Вызывается, когда
    callback не задан (тесты, headless-инструменты).
    """
    try:
        import pygame
        from .theme import Theme

        flags = pygame.FULLSCREEN if value else 0
        pygame.display.set_mode((Theme.WIDTH, Theme.HEIGHT), flags)
    except Exception as exc:
        log_debug(f"[SETTINGS] fullscreen apply failed: {exc}")
