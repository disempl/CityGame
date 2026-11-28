"""CRTEffects — ретро-CRT эффекты поверх основного рендера.

Сканлайны, виньетка, мерцание, свечение текста.
Все поверхности создаются один раз в __init__.
"""

import pygame
import random


class CRTEffects:
    """Применяет CRT-эффекты к экрану после отрисовки."""

    def __init__(
        self,
        width: int,
        height: int,
        theme: type,
        rng: random.Random | None = None,
        deterministic: bool = False,
    ) -> None:
        self.width = width
        self.height = height
        self.theme = theme
        self.rng = rng or random.Random()
        self.deterministic = deterministic

        self.enabled = True

        self.scanlines: pygame.Surface | None = None
        self.vignette: pygame.Surface | None = None
        self._flicker_surface: pygame.Surface | None = None
        self._last_flicker_frame = 0
        self._flicker_alpha = 0

        self._create_scanlines()
        self._create_vignette()

    # ------------------------------------------------------------------ #
    # Инициализация поверхностей
    # ------------------------------------------------------------------ #

    def _create_scanlines(self) -> None:
        """Создаёт поверхность сканлайнов один раз."""
        self.scanlines = pygame.Surface(
            (self.width, self.height), pygame.SRCALPHA
        )
        spacing = self.theme.SCANLINE_SPACING
        alpha = self.theme.SCANLINE_ALPHA
        self.scanlines.fill((0, 0, 0, 0))
        for y in range(0, self.height, spacing):
            pygame.draw.line(
                self.scanlines,
                (0, 0, 0, alpha),
                (0, y),
                (self.width, y),
                1,
            )

    def _create_vignette(self) -> None:
        """Создаёт виньетку один раз."""
        self.vignette = pygame.Surface(
            (self.width, self.height), pygame.SRCALPHA
        )
        strength = self.theme.VIGNETTE_STRENGTH

        cx = self.width / 2
        cy = self.height / 2
        max_r = max(cx, cy)

        for x in range(self.width):
            for y in range(self.height):
                dx = x - cx
                dy = y - cy
                dist = (dx * dx + dy * dy) ** 0.5
                ratio = min(dist / max_r, 1.0)
                alpha = int(strength * 255 * ratio)
                if alpha > 0:
                    self.vignette.set_at((x, y), (0, 0, 0, alpha))

    # ------------------------------------------------------------------ #
    # Публичный API
    # ------------------------------------------------------------------ #

    def toggle(self) -> None:
        """Включает/выключает эффекты."""
        self.enabled = not self.enabled

    def apply(self, screen: pygame.Surface) -> None:
        """Применяет все активные эффекты к screen.

        Работает на любой pygame.Surface:
          - pygame.Surface((1280, 720)) без флагов;
          - pygame.Surface((1280, 720), pygame.SRCALPHA);
          - surface из pygame.display.set_mode(...).
        """
        if not self.enabled:
            return

        self._apply_scanlines(screen)
        self._apply_vignette(screen)
        self._apply_flicker(screen)

    def render_text_glow(
        self,
        text: str,
        font: pygame.font.Font,
        color: tuple,
    ) -> pygame.Surface:
        """Рендерит текст со свечением.

        Свечение subtle, не мыльное.
        Работает на любой Surface, не меняет геометрию текста.
        """
        glow_alpha = self.theme.GLOW_ALPHA
        offset = self.theme.GLOW_OFFSET

        # Базовый текст
        base = font.render(text, True, color)

        # Слой свечения — слегка ярче, с прозрачностью
        glow_color = (
            min(color[0] + 60, 255),
            min(color[1] + 60, 255),
            min(color[2] + 60, 255),
        )
        glow_surf = font.render(text, True, glow_color)
        glow_surf.set_alpha(glow_alpha)

        result = pygame.Surface(
            (base.get_width() + offset * 2,
             base.get_height() + offset * 2),
            pygame.SRCALPHA,
        )
        # Свечение со смещением
        result.blit(glow_surf, (offset, offset))
        # Основной текст
        result.blit(base, (0, 0))

        return result

    # ------------------------------------------------------------------ #
    # Внутренние эффекты
    # ------------------------------------------------------------------ #

    def _apply_scanlines(self, screen: pygame.Surface) -> None:
        """Наллаживает сканлайны через обычный blit."""
        if self.scanlines is None:
            return
        screen.blit(self.scanlines, (0, 0))

    def _apply_vignette(self, screen: pygame.Surface) -> None:
        """Наллаживает виньетку через обычный blit (без BLEND_RGBA_MULT)."""
        if self.vignette is None:
            return
        # Обычный blit — SRCALPHA surface поверх любой surface
        screen.blit(self.vignette, (0, 0))

    def _apply_flicker(self, screen: pygame.Surface) -> None:
        """Редкое слабое мерцание.

        В deterministic=True режиме мерцание полностью отключено.
        """
        if self.deterministic:
            return

        if self._flicker_surface is None:
            self._flicker_surface = pygame.Surface(
                (self.width, self.height), pygame.SRCALPHA
            )

        frame_count = pygame.time.get_ticks()
        if frame_count - self._last_flicker_frame > 100:
            chance = self.theme.FLICKER_CHANCE
            if self.rng.random() < chance:
                self._flicker_alpha = self.theme.FLICKER_ALPHA
            else:
                self._flicker_alpha = 0
            self._last_flicker_frame = frame_count

        if self._flicker_alpha > 0:
            self._flicker_surface.fill((255, 255, 255, self._flicker_alpha))
            screen.blit(self._flicker_surface, (0, 0))
        else:
            self._flicker_surface.fill((0, 0, 0, 0))
