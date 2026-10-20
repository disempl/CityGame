"""Атмосфера терминала: CRT-эффекты и звуки.

Генерирует все звуки программно через pygame.sndarray (без внешних файлов).
Визуальные эффекты — CRT-свечение, мерцание, рамка-безель, улучшенные
сканирующие линии.

Используется из ui_pygame.py.
"""

import math
import random
from typing import Optional

import pygame

# ==================== Константы звуков ====================

SAMPLE_RATE = 22050
AMPLITUDE = 16384  # 32768 / 2 — полумасштаб чтобы не кликовало


# ==================== Генераторы звуков ====================

def _make_sound(duration: float, freq_fn) -> 'pygame.mixer.Sound':
    """Создать pygame.mixer.Sound из функции амплитуды.

    freq_fn(t) — возвращает амплитуду в диапазоне [-1.0, 1.0] для времени t в секундах.
    """
    import array
    num_samples = int(SAMPLE_RATE * duration)
    # Используем signed short (16-bit) — стандарт для pygame.mixer
    raw = array.array('h')
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        val = int(32767 * max(-1.0, min(1.0, freq_fn(t))))
        raw.append(val)
    # pygame.mixer.Sound принимает buffer
    return pygame.mixer.Sound(buffer=raw.tobytes())


def make_crt_hum() -> 'pygame.mixer.Sound':
    """Фоновый CRT-шум (низкий гудящий тон с шипением)."""
    noise = lambda: random.uniform(-0.06, 0.06)
    hum = lambda t: math.sin(2 * math.pi * 60 * t) * 0.15 + noise()
    return _make_sound(10.0, hum)


def make_click() -> 'pygame.mixer.Sound':
    """Короткий клик клавиши терминала."""
    return _make_sound(0.06, lambda t: (1.0 - 4.0 * t) * math.exp(-15 * t) * (t < 0.06))


def make_error() -> 'pygame.mixer.Sound':
    """Низкий «бззз» — ошибка / неправильное обвинение."""
    return _make_sound(0.4, lambda t: math.sin(2 * math.pi * 90 * t) * math.exp(-3 * t) * (t < 0.4))


def make_success() -> 'pygame.mixer.Sound':
    """Высокий «динь» — верное обвинение / успех."""
    return _make_sound(0.3, lambda t: (
        math.sin(2 * math.pi * 880 * t) * 0.7 * math.exp(-4 * t)
        + math.sin(2 * math.pi * 1320 * t) * 0.3 * math.exp(-6 * t)
    ) * (t < 0.3))


def make_life_loss() -> 'pygame.mixer.Sound':
    """Нисходящий тон — потеря жизни."""
    return _make_sound(0.5, lambda t: math.sin(
        2 * math.pi * (440 - 300 * t) * t
    ) * math.exp(-2 * t) * (t < 0.5))


def make_level_up() -> 'pygame.mixer.Sound':
    """Восходящий аккорд — переход уровня."""
    return _make_sound(0.5, lambda t: (
        math.sin(2 * math.pi * 330 * t) * 0.4
        + math.sin(2 * math.pi * 415 * t) * 0.4
        + math.sin(2 * math.pi * 494 * t) * 0.4
    ) * math.exp(-2.5 * t) * (t < 0.5))


def make_boot() -> 'pygame.mixer.Sound':
    """CRT boot — короткое «вжик» при запуске."""
    return _make_sound(0.15, lambda t: (
        math.sin(2 * math.pi * (200 + 600 * t) * t)
    ) * math.exp(-10 * t) * (t < 0.15))


# ==================== Кэш звуков ====================

_sounds: dict[str, pygame.mixer.Sound | None] = {}


def load_sounds(mixer_module: Optional[object] = None) -> None:
    """Загрузить все звуки в кэш. Вызвать один раз после pygame.init()."""
    mix = mixer_module or pygame.mixer
    generators = {
        "crt_hum": make_crt_hum,
        "click": make_click,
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
    """Получить звук из кэша."""
    return _sounds.get(name)


def play_sound(name: str, volume: float = 1.0, loop: bool = False) -> None:
    """Проиграть звук с заданной громкостью.

    Каждый вызов создаёт новый экземпляр из буфера, чтобы звуки
    могли накладываться (например, несколько кликов одновременно).
    """
    sound = _sounds.get(name)
    if sound is None:
        return
    try:
        # pygame 2.6: Sound не имеет .copy() — создаём из буфера
        buf = sound.get_buffer()
        s = pygame.mixer.Sound(buffer=buf)
        s.set_volume(min(1.0, volume))
        if loop:
            s.play(-1)
        else:
            s.play()
    except (pygame.error, AttributeError):
        # fallback: играем оригинал
        try:
            sound.set_volume(min(1.0, volume))
            if loop:
                sound.play(-1)
            else:
                sound.play()
        except pygame.error:
            pass


def stop_sound(name: str) -> None:
    """Остановить зацикленный звук."""
    sound = _sounds.get(name)
    if sound is None:
        return
    try:
        sound.stop()
    except pygame.error:
        pass


def stop_all() -> None:
    """Остановить все звуки."""
    for sound in _sounds.values():
        if sound is not None:
            try:
                sound.stop()
            except pygame.error:
                pass


# ==================== CRT-визуальные эффекты ====================

# Cached surfaces for performance
_scanline_cache: dict[int, pygame.Surface] = {}
_glow_cache: dict[int, pygame.Surface] = {}


def get_scanline_surface(width: int, height: int) -> pygame.Surface:
    """Получить кэшированную поверхность сканирующих линий."""
    key = (width, height)
    if key not in _scanline_cache:
        surf = pygame.Surface((width, height))
        surf.set_alpha(25)
        for y in range(0, height, 2):
            pygame.draw.line(surf, (0, 0, 0), (0, y), (width, y))
        # Мягкая виньетка — затемнение по краям
        vignette = pygame.Surface((width, height), pygame.SRCALPHA)
        vignette.set_alpha(40)
        for dy in range(0, height // 2, 4):
            alpha = int(40 * (1 - dy / (height / 2)))
            color = (0, 0, 0, alpha)
            pygame.draw.line(vignette, color, (0, dy), (width, dy))
            pygame.draw.line(vignette, color, (0, height - dy), (width, height - dy))
        surf.blit(vignette, (0, 0))
        _scanline_cache[key] = surf
    return _scanline_cache[key].copy()


def get_glow_surface(width: int, height: int, color: tuple = (72, 255, 128)) -> pygame.Surface:
    """Получить кэшированную поверхность свечения экрана."""
    key = (width, height, color)
    if key not in _glow_cache:
        # Создаём градиентное свечение по краям
        glow = pygame.Surface((width, height), pygame.SRCALPHA)
        # Центральная область — прозрачная
        # Краевая область — мягкое свечение
        margin = 80
        for dx in range(margin):
            alpha = int(12 * (1 - dx / margin))
            pygame.draw.line(glow, (*color, alpha), (dx, 0), (dx, height))
            pygame.draw.line(glow, (*color, alpha), (width - dx, 0), (width - dx, height))
        for dy in range(margin):
            alpha = int(8 * (1 - dy / margin))
            pygame.draw.line(glow, (*color, alpha), (0, dy), (width, dy))
            pygame.draw.line(glow, (*color, alpha), (0, height - dy), (width, height - dy))
        _glow_cache[key] = glow
    return _glow_cache[key].copy()


def draw_monitor_bezel(screen: pygame.Surface, width: int, height: int) -> None:
    """Нарисовать рамку-безель монитора вокруг игрового поля.

    Создаёт эффект корпуса старого ЭЛТ-монитора.
    """
    bezel_w = 40  # толщина рамки
    bezel_color = (25, 28, 24)
    bezel_highlight = (40, 45, 38)
    bezel_shadow = (15, 18, 15)

    # Верхняя рамка
    pygame.draw.rect(screen, bezel_highlight, (0, 0, width, bezel_w))
    # Нижняя рамка
    pygame.draw.rect(screen, bezel_shadow, (0, height - bezel_w, width, bezel_w))
    # Левая рамка
    pygame.draw.rect(screen, bezel_highlight, (0, 0, bezel_w, height))
    # Правая рамка
    pygame.draw.rect(screen, bezel_shadow, (width - bezel_w, 0, bezel_w, height))

    # Логотип / надпись на рамке (снизу по центру)
    try:
        label_font = pygame.font.Font(None, 14)
        label = label_font.render("БЮРО КОНТРОЛЯ // МОНИТОР МТ-12", True, (55, 65, 55))
        lx = (width - label.get_width()) // 2
        ly = height - bezel_w // 2 - 5
        screen.blit(label, (lx, ly))
    except pygame.error:
        pass


def draw_crt_glow(
    surface: pygame.Surface,
    intensity: float = 0.03,
    color: tuple = (72, 255, 128),
) -> None:
    """Наложить мягкое фосфорное свечение поверх экрана.

    Имитирует свечение ЭЛТ-фосфора.
    """
    if intensity <= 0:
        return
    glow = get_glow_surface(surface.get_width(), surface.get_height(), color)
    glow.set_alpha(int(40 * intensity))
    surface.blit(glow, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)


def apply_flicker(screen: pygame.Surface, rng: Optional[random.Random] = None) -> None:
    """Применить лёгкое мерцание экрана.

    Случайное затухание на 1-2% от яркости — имитация нестабильного ЭЛТ.
    """
    r = rng or random
    flicker_amount = r.uniform(0.97, 1.0)
    if flicker_amount < 1.0:
        overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        overlay.set_alpha(int(255 * (1.0 - flicker_amount)))
        overlay.fill((0, 0, 0, 6))
        screen.blit(overlay, (0, 0))


def apply_scanlines(
    screen: pygame.Surface,
    rng: Optional[random.Random] = None,
) -> None:
    """Наложить сканирующие линии с виньеткой."""
    surf = get_scanline_surface(screen.get_width(), screen.get_height())
    screen.blit(surf, (0, 0))

    # Случайная горизонтальная полоса-артефакт (редко)
    r = rng or random
    if r.random() < 0.02:
        line_y = r.randint(0, screen.get_height())
        line_surf = pygame.Surface((screen.get_width(), 2))
        line_surf.set_alpha(15)
        line_surf.fill((100, 200, 130))
        screen.blit(line_surf, (0, line_y))


def apply_crt_screen(surface: pygame.Surface, rng: Optional[random.Random] = None) -> None:
    """Комбинировать все CRT-эффекты: мерцание, свечение, скан-лайны."""
    apply_flicker(surface, rng)
    draw_crt_glow(surface)
    apply_scanlines(surface, rng)


# ==================== Побуквенная печать текста ====================


class TypewriterState:
    """Состояние побуквенной печати для одного текстового элемента.

    Используется для анимации появления ответа робота и сообщений.
    """

    def __init__(self, font: pygame.font.Font, text: str, speed: int = 35):
        """
        Args:
            font: шрифт для рендера текста
            text: полный текст для постепенного показа
            speed: мс между появлением каждой буквы (чем меньше — быстрее)
        """
        self.font = font
        self.full_text = text
        self.speed = speed
        self._elapsed = 0.0
        self._char_index = 0

    @property
    def visible_text(self) -> str:
        """Текущий видимый текст (полный или частичный)."""
        if self._char_index >= len(self.full_text):
            return self.full_text
        return self.full_text[:self._char_index]

    @property
    def is_complete(self) -> bool:
        """Полностью ли напечатан текст."""
        return self._char_index >= len(self.full_text)

    def update(self, dt: float) -> None:
        """Обновить состояние. Вызывать каждый кадр с dt в мс."""
        if self.is_complete:
            return
        self._elapsed += dt
        if self._elapsed >= self.speed:
            self._elapsed -= self.speed
            self._char_index += 1

    def render_partial(self, surface: pygame.Surface, x: int, y: int,
                       color: tuple = (198, 255, 214)) -> None:
        """Нарисовать текущий видимый текст."""
        surf = self.font.render(self.visible_text, True, color)
        surface.blit(surf, (x, y))

    def render_cursor(self, surface: pygame.Surface, x: int, y: int,
                      blink_on: bool = True) -> None:
        """Нарисовать курсор (мигающий символ) после напечатанного текста."""
        if not self.is_complete and blink_on:
            cursor_surf = self.font.render(chr(9608), True, (198, 255, 214))
            text_surf = self.font.render(self.visible_text, True, (198, 255, 214))
            surface.blit(cursor_surf, (x + text_surf.get_width(), y))

    def skip(self) -> None:
        """Мгновенно показать весь текст (по клику/нажатию)."""
        self._char_index = len(self.full_text)
        self._elapsed = 0.0
