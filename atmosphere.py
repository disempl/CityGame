"""Атмосфера терминала: CRT-эффекты и звуки.

Полностью переработано под стиль Fallout Pip-Boy:
— зелёный фосфорный дисплей
— сканлайны, bloom, мерцание, виньетка
— имитация выпуклости CRT-экрана
— побуквенная печать со звуком клика

Используется из ui_pygame.py и ui_curses.py.
"""

import math
import random
from typing import Optional

import pygame

# ==================== Константы звуков ====================

SAMPLE_RATE = 22050

# ==================== Цвета CRT-терминала ====================

# Переопределяем устаревшие цвета — теперь импортируем из ui_state.CRT
# Эти константы оставлены для обратной совместимости, но новые модули
# должны использовать ui_state.CRT.GREEN и т.д.
CRT_GREEN      = (15, 255, 55)
CRT_GREEN_DARK = (10, 140, 25)
CRT_GREEN_DIM  = (8,  70, 12)
CRT_BG         = (2,  5,  2)
CRT_AMBER      = (255, 180, 0)
CRT_RED        = (255, 60, 60)
CRT_WHITE      = (200, 255, 200)


# ==================== Генераторы звуков ====================

def _make_sound(duration: float, freq_fn) -> 'pygame.mixer.Sound':
    """Создать pygame.mixer.Sound из функции амплитуды."""
    import array
    num_samples = int(SAMPLE_RATE * duration)
    raw = array.array('h')
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        val = int(32767 * max(-1.0, min(1.0, freq_fn(t))))
        raw.append(val)
    return pygame.mixer.Sound(buffer=raw.tobytes())


def make_crt_hum() -> 'pygame.mixer.Sound':
    noise = lambda: random.uniform(-0.06, 0.06)
    hum = lambda t: math.sin(2 * math.pi * 60 * t) * 0.15 + noise()
    return _make_sound(10.0, hum)


def make_click() -> 'pygame.mixer.Sound':
    return _make_sound(0.06, lambda t: (1.0 - 4.0 * t) * math.exp(-15 * t) * (t < 0.06))


def make_error() -> 'pygame.mixer.Sound':
    return _make_sound(0.4, lambda t: math.sin(2 * math.pi * 90 * t) * math.exp(-3 * t) * (t < 0.4))


def make_success() -> 'pygame.mixer.Sound':
    return _make_sound(0.3, lambda t: (
        math.sin(2 * math.pi * 880 * t) * 0.7 * math.exp(-4 * t)
        + math.sin(2 * math.pi * 1320 * t) * 0.3 * math.exp(-6 * t)
    ) * (t < 0.3))


def make_life_loss() -> 'pygame.mixer.Sound':
    return _make_sound(0.5, lambda t: math.sin(
        2 * math.pi * (440 - 300 * t) * t
    ) * math.exp(-2 * t) * (t < 0.5))


def make_level_up() -> 'pygame.mixer.Sound':
    return _make_sound(0.5, lambda t: (
        math.sin(2 * math.pi * 330 * t) * 0.4
        + math.sin(2 * math.pi * 415 * t) * 0.4
        + math.sin(2 * math.pi * 494 * t) * 0.4
    ) * math.exp(-2.5 * t) * (t < 0.5))


def make_boot() -> 'pygame.mixer.Sound':
    return _make_sound(0.15, lambda t: (
        math.sin(2 * math.pi * (200 + 600 * t) * t)
    ) * math.exp(-10 * t) * (t < 0.15))


def make_key_click() -> 'pygame.mixer.Sound':
    """Тихий клик клавиши — для побуквенной печати.

    Короткий щелчок ~30мс, громкость 0.08 (очень тихо).
    Имитирует звук печатающей машинки терминала.
    """
    return _make_sound(0.03, lambda t: (
        (1.0 - 30.0 * t) * math.exp(-80 * t) * (t < 0.03)
    ) * 0.3)  # * 0.3 — приглушаем amplitude


def make_tube_flicker() -> 'pygame.mixer.Sound':
    """Звук мерцания лампового экрана (ламповый треск/шипение).

    Короткий шумовой всплеск с лёгким свистом, имитирует нестабильность
    электронно-лучевой трубки при мерцании подсветки.
    """
    return _make_sound(0.25, lambda t: (
        random.uniform(-0.04, 0.04) * math.exp(-8 * t)  # шумовой хвост
        + math.sin(2 * math.pi * 2800 * t) * 0.02 * math.exp(-12 * t)  # свист
        + math.sin(2 * math.pi * 4200 * t) * 0.01 * math.exp(-15 * t)  # писк
    ) * (t < 0.25))


def make_tune_in() -> 'pygame.mixer.Sound':
    """Звук наводки/настройки CRT-изображения.

    Тихий нарастающий свип-тон, как при фокусировке электронного луча
    на старом мониторе. Имитирует «настройка изображения».
    """
    return _make_sound(0.8, lambda t: (
        math.sin(2 * math.pi * (800 + 2000 * t) * t) * 0.03 * (t < 0.8)  # восходящий свип
        + math.sin(2 * math.pi * 1200 * t) * 0.015 * (t < 0.6)  # субгармоника
    ) * math.exp(-1.5 * t))


def make_switch() -> 'pygame.mixer.Sound':
    """Звук переключения — щелчок релейного модуля.

    Короткий металлический щелчок, как при переключении контактов
    релейной панели терминала.
    """
    return _make_sound(0.05, lambda t: (
        (1.0 - 20.0 * t) * math.exp(-40 * t) * (t < 0.05)  # щелчок
        + math.sin(2 * math.pi * 3500 * t) * 0.03 * math.exp(-60 * t) * (t < 0.05)  # металлический звон
    ))


# ==================== Кэш звуков ====================

_sounds: dict[str, pygame.mixer.Sound | None] = {}


def load_sounds(mixer_module: Optional[object] = None) -> None:
    mix = mixer_module or pygame.mixer
    generators = {
        "crt_hum": make_crt_hum,
        "click": make_click,
        "key_click": make_key_click,
        "tube_flicker": make_tube_flicker,
        "tune_in": make_tune_in,
        "switch": make_switch,
        "error": make_error,
        "success": make_success,
        "life_loss": make_life_loss,
        "level_up": make_level_up,
        "boot": make_boot,
    }
    for name, gen in generators.items():
        try:
            _sounds[name] = gen()
        except (pygame.error, TypeError):
            _sounds[name] = None


def get_sound(name: str) -> Optional['pygame.mixer.Sound']:
    return _sounds.get(name)


def play_sound(name: str, volume: float = 1.0, loop: bool = False) -> None:
    sound = _sounds.get(name)
    if sound is None:
        return
    try:
        buf = sound.get_buffer()
        s = pygame.mixer.Sound(buffer=buf)
        s.set_volume(min(1.0, volume))
        if loop:
            s.play(-1)
        else:
            s.play()
    except (pygame.error, AttributeError):
        try:
            sound.set_volume(min(1.0, volume))
            if loop:
                sound.play(-1)
            else:
                sound.play()
        except pygame.error:
            pass


def stop_sound(name: str) -> None:
    sound = _sounds.get(name)
    if sound is None:
        return
    try:
        sound.stop()
    except pygame.error:
        pass


def stop_all() -> None:
    for sound in _sounds.values():
        if sound is not None:
            try:
                sound.stop()
            except pygame.error:
                pass


def play_key_click() -> None:
    """Воспроизвести тихий клик клавиши для эффекта печати."""
    play_sound("key_click", 0.08)


def play_tube_flicker() -> None:
    """Воспроизвести звук мерцания лампового экрана."""
    play_sound("tube_flicker", 0.15)


def play_tune_in() -> None:
    """Воспроизвести звук настройки CRT-изображения."""
    play_sound("tune_in", 0.2)


def play_switch() -> None:
    """Воспроизвести звук переключения релейного модуля."""
    play_sound("switch", 0.12)


# ==================== CRT-визуальные эффекты ====================

_scanline_cache: dict[int, pygame.Surface] = {}
_vignette_cache: dict[int, pygame.Surface] = {}
_cursor_cache: dict[int, pygame.Surface] = {}


def get_scanline_surface(width: int, height: int) -> pygame.Surface:
    """Поверхность сканлайнов — чёткие горизонтальные полосы CRT."""
    key = (width, height)
    if key not in _scanline_cache:
        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        # Чёткие сканлайны — чередование полупрозрачных полос
        for y in range(0, height, 3):
            pygame.draw.line(surf, (0, 0, 0, 35), (0, y), (width, y))
        _scanline_cache[key] = surf
    return _scanline_cache[key].copy()


def get_vignette_surface(width: int, height: int) -> pygame.Surface:
    """Виньетка + имитация выпуклости CRT-экрана."""
    key = (width, height)
    if key not in _vignette_cache:
        # Радиальная виньетка — затемнение по краям
        vignette = pygame.Surface((width, height), pygame.SRCALPHA)
        cx, cy = width // 2, height // 2
        max_r = math.sqrt(cx * cx + cy * cy)

        # Создаём через несколько концентрических кругов
        for r in range(int(max_r), 0, -4):
            alpha = int(100 * (1 - r / max_r))
            pygame.draw.circle(vignette, (0, 0, 0, alpha), (cx, cy), r)
        _vignette_cache[key] = vignette
    return _vignette_cache[key].copy()


def get_flicker_overlay(width: int, height: int, rng: random.Random) -> pygame.Surface:
    """Случайное мерцание — лёгкое затухание яркости."""
    flicker = pygame.Surface((width, height), pygame.SRCALPHA)
    amount = rng.randint(0, 12)
    flicker.fill((0, 0, 0, amount))
    return flicker


def draw_crt_screen(
    surface: pygame.Surface,
    width: int,
    height: int,
    rng: Optional[random.Random] = None,
    brightness: float = 1.0,
) -> None:
    """Наложить ВСЕ CRT-эффекты на поверхность:

    1. Сканлайны — горизонтальные полосы развёртки (полупрозрачные)
    2. Виньетка + curvature — затемнение и выпуклость краёв
    3. Мерцание — случайное затухание
    4. Случайная горизонтальная полоса-артефакт (редко)

    ВыЗЫВАТЬ в КОНЦЕ кадра, ПОСЛЕ отрисовки всего контента.
    """
    r = rng or random.Random()

    # Сканлайны — полупрозрачные (было 120 → 40)
    scan = get_scanline_surface(width, height)
    scan.set_alpha(40)
    surface.blit(scan, (0, 0))

    # Виньетка — мягче (было 160 → 80)
    vig = get_vignette_surface(width, height)
    vig.set_alpha(80)
    surface.blit(vig, (0, 0))

    # Мерцание — лёгкое
    flicker = get_flicker_overlay(width, height, r)
    surface.blit(flicker, (0, 0))

    # Случайная горизонтальная полоса-артефакт (редко)
    if r.random() < 0.02:
        line_y = r.randint(0, height)
        line_surf = pygame.Surface((width, 2))
        line_surf.set_alpha(12)
        line_surf.fill(CRT_GREEN)
        surface.blit(line_surf, (0, line_y))


# ==================== Побуквенная печать текста ====================


class TypewriterState:
    """Состояние побуквенной печати для одного текстового элемента.

    При каждом новом символе воспроизводится тихий звук клика.
    """

    def __init__(self, text: str, speed: int = 35, enable_sound: bool = True):
        self.text = text
        self.speed = speed
        self.enable_sound = enable_sound
        self._elapsed = 0.0
        self._char_index = 0
        self._last_char_index = 0  # для отслеживания прогресса

    @property
    def visible_text(self) -> str:
        if self._char_index >= len(self.text):
            return self.text
        return self.text[:self._char_index]

    @property
    def is_complete(self) -> bool:
        return self._char_index >= len(self.text)

    def update(self, dt: float) -> None:
        if self.is_complete:
            return
        self._elapsed += dt
        if self._elapsed >= self.speed:
            self._elapsed -= self.speed
            self._char_index += 1
            # Звук клика при появлении нового символа
            if self.enable_sound and self._char_index > self._last_char_index:
                play_key_click()
            self._last_char_index = self._char_index

    def render_text(self, surface: pygame.Surface, x: int, y: int,
                    font: pygame.font.Font, color: tuple = CRT_GREEN) -> None:
        surf = font.render(self.visible_text, True, color)
        surface.blit(surf, (x, y))

    def render_cursor(self, surface: pygame.Surface, x: int, y: int,
                      font: pygame.font.Font, blink_on: bool = True) -> None:
        if not self.is_complete and blink_on:
            text_surf = font.render(self.visible_text, True, CRT_GREEN)
            cursor_surf = font.render('█', True, CRT_GREEN)
            surface.blit(cursor_surf, (x + text_surf.get_width(), y))

    def skip(self) -> None:
        """Мгновенно завершить печать (по клику/нажатию клавиши)."""
        prev = self._char_index
        self._char_index = len(self.text)
        self._elapsed = 0.0
        # Звук завершения — короткий скрэтч
        if self.enable_sound and self._char_index > prev:
            play_sound("click", 0.05)


# ==================== Утилиты отрисовки CRT-текста ====================

def _draw_crt_text(surface, text, font, color, x, y):
    """Нарисовать текст с лёгким свечением."""
    # Слой свечения (размытый)
    glow_surf = font.render(text, True, color)
    for ox, oy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        g = glow_surf.copy()
        g.set_alpha(80)
        surface.blit(g, (x + ox, y + oy))
    # Основной слой
    surface.blit(glow_surf, (x, y))


def _draw_crt_text_centered(surface, text, font, color, x, y, width):
    surf = font.render(text, True, color)
    sx = x + (width - surf.get_width()) // 2
    _draw_crt_text(surface, text, font, color, sx, y)
