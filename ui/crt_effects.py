"""
CRT-эффекты: сканлайны, виньетка, свечение текста, bezel, мерцание, дрожание.
Все поверхности кэшируются один раз при инициализации.
"""

import random
import logging
import pygame
from ui.theme import (
    WINDOW_WIDTH, WINDOW_HEIGHT,
    BEZEL_COLOR, BEZEL_INNER, BEZEL_THICKNESS,
    PHOSPHOR_DIM, GLOW_ALPHA,
    PHOSPHOR_GREEN,
)

_log = logging.getLogger("citygame.visual")

# ─── Параметры CRT ───────────────────────────────────────────────────

SCANLINE_SPACING = 3          # пикселей между линиями
SCANLINE_ALPHA = 70           # прозрачность сканлайнов
VIGNETTE_STRENGTH = 120       # максимальная прозрачность виньетки по краям
FLICKER_CHANCE = 0.07         # вероятность мерцания (5–10%)
FLICKER_ALPHA = 15            # прозрачность мерцания
JITTER_CHANCE = 0.02          # вероятность дрожания (2%)
JITTER_AMOUNT = 2             # пиксели дрожания
SWEEP_SPEED = 0.4             # скорость бегущей полосы (пикселей/кадр при 60fps)
SWEEP_ALPHA = 8               # прозрачность бегущей полосы


class CRTEffects:
    """Управление всеми CRT-эффектами."""

    def __init__(self, screen: pygame.Surface):
        _log.info("Инициализация CRTEffects")
        self.screen = screen
        self.width = WINDOW_WIDTH
        self.height = WINDOW_HEIGHT

        # Кэшированные поверхности
        self._scanlines: pygame.Surface | None = None
        self._vignette: pygame.Surface | None = None
        self._bezel: pygame.Surface | None = None
        self._sweep: pygame.Surface | None = None

        # Флаги
        self.enabled = True
        self.fps_ok = True

        self._build_scanlines()
        self._build_vignette()
        self._build_bezel()
        self._build_sweep()

    # ─── Построение кэшированных поверхностей ─────────────────────────

    def _build_scanlines(self):
        """Создать поверхность сканлайнов."""
        _log.debug("Построение сканлайнов")
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 0))
        for y in range(0, self.height, SCANLINE_SPACING):
            pygame.draw.line(surf, (0, 0, 0, SCANLINE_ALPHA),
                             (0, y), (self.width, y))
        surf = surf.convert_alpha()
        self._scanlines = surf

    def _build_vignette(self):
        """Создать поверхность виньетки (затемнение по краям)."""
        _log.debug("Построение виньетки")
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        cx, cy = self.width // 2, self.height // 2
        max_r = int((cx ** 2 + cy ** 2) ** 0.5)

        # Рисуем концентрические эллипсы от центра к краям
        for r in range(max_r, 0, -2):
            alpha = int(VIGNETTE_STRENGTH * (1 - r / max_r))
            alpha = min(alpha, VIGNETTE_STRENGTH)
            a, b = int(cx * r / max_r), int(cy * r / max_r)
            if a < 1 or b < 1:
                continue
            rect = pygame.Rect(cx - a, cy - b, a * 2, b * 2)
            pygame.draw.ellipse(surf, (0, 0, 0, alpha), rect, 2)

        surf = surf.convert_alpha()
        self._vignette = surf

    def _build_bezel(self):
        """Создать поверхность bezel (рамка вокруг экрана)."""
        _log.debug("Построение bezel-рамки")
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)

        # Основная рамка
        inner = BEZEL_THICKNESS

        # Внешняя часть
        surf.fill(BEZEL_COLOR + (255,), special_flags=pygame.BLEND_RGBA_ADD)

        # Внутренняя фаска
        pygame.draw.rect(surf, BEZEL_INNER + (255,),
                         (inner, inner, self.width - inner * 2, self.height - inner * 2), 2)

        self._bezel = surf

    def _build_sweep(self):
        """Создать поверхность бегущей полосы."""
        _log.debug("Построение бегущей полосы")
        surf = pygame.Surface((self.width, 60), pygame.SRCALPHA)
        # Градиент сверху вниз
        for y in range(60):
            t = 1 - abs(y - 30) / 30
            alpha = int(SWEEP_ALPHA * t * t)
            pygame.draw.line(surf, (70, 255, 120, alpha), (0, y), (self.width, y))
        self._sweep = surf.convert_alpha()

    def rebuild_all(self, screen: pygame.Surface):
        """Перестроить все поверхности (при ресайзе)."""
        self.screen = screen
        self._build_scanlines()
        self._build_vignette()
        self._build_bezel()
        self._build_sweep()

    # ─── Применение эффектов ──────────────────────────────────────────

    def apply_bezel(self, screen: pygame.Surface):
        """Нарисовать рамку bezel поверх экрана."""
        _log.debug("Применение bezel-рамки")
        if not self.enabled or self._bezel is None:
            return
        screen.blit(self._bezel, (0, 0))

    def apply_scanlines(self, screen: pygame.Surface):
        """Наложить сканлайны поверх всего."""
        _log.debug("Применение сканлайнов")
        if not self.enabled or self._scanlines is None:
            return
        screen.blit(self._scanlines, (0, 0))

    def apply_vignette(self, screen: pygame.Surface):
        """Наложить виньетку поверх всего."""
        _log.debug("Применение виньетки")
        if not self.enabled or self._vignette is None:
            return
        screen.blit(self._vignette, (0, 0))

    def apply_flicker(self, screen: pygame.Surface):
        """Случайное мерцание экрана."""
        _log.debug("Применение мерцания")
        if not self.enabled or random.random() > FLICKER_CHANCE:
            return
        flicker_surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        flicker_surf.fill((0, 0, 0, FLICKER_ALPHA))
        screen.blit(flicker_surf, (0, 0))

    def get_jitter_offset(self) -> tuple[int, int]:
        """Вернуть смещение экрана при дрожании (0,0 если нет)."""
        if not self.enabled or random.random() > JITTER_CHANCE:
            return (0, 0)
        dx = random.randint(-JITTER_AMOUNT, JITTER_AMOUNT)
        dy = random.randint(-JITTER_AMOUNT, JITTER_AMOUNT)
        return (dx, dy)

    def get_sweep_position(self, elapsed_ms: int) -> int:
        """Вернуть Y-координату бегущей полосы для текущего времени."""
        if not self.enabled:
            return -100
        speed = SWEEP_SPEED * (60.0 / 1000.0)  # пикселей/мс
        y = (elapsed_ms * speed) % (self.height + 60) - 30
        return int(y)

    def apply_sweep(self, screen: pygame.Surface, elapsed_ms: int):
        """Наложить бегущую полосу."""
        _log.debug("Применение бегущей полосы")
        if not self.enabled or self._sweep is None:
            return
        y = self.get_sweep_position(elapsed_ms)
        if 0 <= y < self.height:
            screen.blit(self._sweep, (0, y))

    # ─── Свечение текста ──────────────────────────────────────────────

    @staticmethod
    def render_text_glow(font: pygame.font.Font, text: str, color: tuple,
                         shadow: bool = True) -> pygame.Surface:
        """
        Рендер текста с эффектом свечения.

        shadow=True — создаёт размытый glow вокруг текста (для статичных заголовков).
        shadow=False — только чистый текст (для динамического).
        """
        if not shadow:
            return font.render(text, True, color)

        primary = font.render(text, True, color)
        pw, ph = primary.get_size()

        # Создаём слой свечения: рендерим текст в меньшем размере, увеличиваем обратно
        small_scale = 0.5
        sw, sh = int(pw * small_scale), int(ph * small_scale)
        if sw < 2 or sh < 2:
            return primary

        shadow_font = pygame.font.Font(font.get_file(), sw) if font.get_file() else pygame.font.SysFont(font.get_family(), sw)
        try:
            shadow_surf = shadow_font.render(text, True, color)
        except Exception:
            return primary

        # Масштабируем обратно
        glow_surf = pygame.transform.smoothscale(shadow_surf, (pw, ph))
        glow_surf.set_alpha(GLOW_ALPHA)

        # Складываем
        result = pygame.Surface((pw, ph), pygame.SRCALPHA)
        result.blit(glow_surf, (0, 0))
        result.blit(primary, (0, 0))

        return result

    @staticmethod
    def render_text_offset_glow(font: pygame.font.Font, text: str, color: tuple,
                                offset: int = 2, alpha: int = 100) -> pygame.Surface:
        """
        Альтернативное свечение через смещение (для динамического текста).
        Рендерит копию текста со смещением в 4 стороны.
        """
        primary = font.render(text, True, color)
        pw, ph = primary.get_size()
        result = pygame.Surface((pw, ph), pygame.SRCALPHA)

        # Смещённые копии
        for dx, dy in [(-offset, -offset), (offset, -offset),
                        (-offset, offset), (offset, offset)]:
            shadow = font.render(text, True, color)
            shadow.set_alpha(alpha)
            result.blit(shadow, (offset + dx, offset + dy))

        result.blit(primary, (0, 0))
        return result

    # ─── Управление производительностью ────────────────────────────────

    def check_fps(self, fps: float):
        """Проверка FPS и отключение эффектов при необходимости."""
        if fps < 50 and self.enabled:
            # Последовательное отключение
            self.enabled = False  # в реальном коде — можно отключать по одному

    def disable(self):
        """Отключить все CRT-эффекты."""
        self.enabled = False

    def enable(self):
        """Включить все CRT-эффекты."""
        self.enabled = True
