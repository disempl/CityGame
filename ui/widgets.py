"""
Виджет-элементы CRT-терминала: строки выбора, индикаторы жизней, лицо робота.
"""

import random
import pygame
from ui.theme import (
    PHOSPHOR_GREEN, PHOSPHOR_DIM, PHOSPHOR_DARK,
    ACCENT_AMBER, ACCENT_RED, SELECTED_BG, SELECTED_TEXT,
    get_font,
)


# ─── Строка выбора (TerminalActionRow) ───────────────────────────────

class ActionRow:
    """Одна строка выбора терминала.

    Состояния:
    - normal: тусклый текст, без '>'
    - selected: зелёный фон, чёрный текст, '>' слева
    - disabled: очень тусклый текст
    """

    def __init__(self, text: str, disabled: bool = False,
                 danger: bool = False, font_size: int = 22):
        self.text = text
        self.disabled = disabled
        self.selected = False
        self.danger = danger
        self.font_size = font_size
        self.font = get_font(font_size)

    def render(self, x: int, y: int) -> pygame.Surface:
        """Создать surface строки."""
        if self.disabled:
            color = PHOSPHOR_DARK
        elif self.selected:
            color = SELECTED_TEXT
        else:
            color = PHOSPHOR_DIM if not self.selected else PHOSPHOR_GREEN

        # Текст с '>' или пробелом слева
        prefix = "> " if self.selected and not self.disabled else "  "
        full_text = prefix + self.text

        surf = self.font.render(full_text, True, color)
        return surf

    def get_rect(self, x: int, y: int) -> pygame.Rect:
        """Получить Rect для позиционирования."""
        surf = self.render(x, y)
        rect = surf.get_rect(topleft=(x, y))
        return rect

    def contains_point(self, rect: pygame.Rect, point: tuple[int, int]) -> bool:
        """Проверить, находится ли точка внутри Rect строки."""
        return rect.collidepoint(point)


class ActionRowGroup:
    """Группа строк выбора с навигацией стрелками."""

    def __init__(self, rows: list[ActionRow], x: int, y: int,
                 line_height: int = 28):
        self.rows = rows
        self.x = x
        self.y = y
        self.line_height = line_height
        self.active_index = self._find_first_enabled()

    def _find_first_enabled(self) -> int:
        for i, row in enumerate(self.rows):
            if not row.disabled:
                return i
        return 0

    def render(self, screen: pygame.Surface):
        """Отрисовать все строки."""
        for i, row in enumerate(self.rows):
            y = self.y + i * self.line_height
            surf = row.render(self.x, y)
            screen.blit(surf, (self.x, y))

    def get_rect(self, index: int) -> pygame.Rect:
        """Получить Rect для строки по индексу."""
        y = self.y + index * self.line_height
        row = self.rows[index]
        surf = row.render(self.x, y)
        return surf.get_rect(topleft=(self.x, y))

    def move_up(self):
        """Переместить выделение вверх."""
        for i in range(len(self.rows) - 1, -1, -1):
            if i == self.active_index:
                continue
            if not self.rows[i].disabled:
                self.rows[i].selected = True
                self.rows[self.active_index].selected = False
                self.active_index = i
                return True
        return False

    def move_down(self):
        """Переместить выделение вниз."""
        for i in range(len(self.rows)):
            if i == self.active_index:
                continue
            if not self.rows[i].disabled:
                self.rows[i].selected = True
                self.rows[self.active_index].selected = False
                self.active_index = i
                return True
        return False

    def get_selected(self) -> ActionRow | None:
        """Вернуть выбранную строку или None."""
        return self.rows[self.active_index] if not self.rows[self.active_index].disabled else None


# ─── Индикатор жизней (LivesBar) ─────────────────────────────────────

class LivesBar:
    """Текстовый индикатор жизней: [###] или [##-]"""

    def __init__(self, label: str, current: int, maximum: int,
                 color: tuple = PHOSPHOR_GREEN, dim_color: tuple = PHOSPHOR_DARK,
                 blink_timer: int = 0, blink_active: bool = False):
        self.label = label
        self.current = current
        self.maximum = maximum
        self.color = color
        self.dim_color = dim_color
        self.blink_timer = blink_timer
        self.blink_active = blink_active
        self.font = get_font(18)
        self.flash_color = None
        self.flash_timer = 0

    def render(self, x: int, y: int) -> pygame.Surface:
        """Создать surface с индикатором."""
        # Формируем строку жизней
        parts = []
        for i in range(self.maximum):
            if i < self.current:
                if self.blink_active and self.blink_timer % 6 < 3:
                    parts.append("?")  # мигание
                else:
                    parts.append("#")
            else:
                parts.append("-")

        lives_str = f"[{''.join(parts)}]"

        # Цвет метки
        label_color = PHOSPHOR_DIM
        # Цвет жизней
        life_color = self.color
        if self.flash_color and self.flash_timer > 0:
            life_color = self.flash_color

        # Формируем строку
        full_text = f"{self.label:12s} {lives_str}"
        surf = self.font.render(full_text, True, life_color)
        return surf

    def render_separate(self, screen: pygame.Surface, x: int, y: int):
        """Отрисовать label и lives отдельно для разного цвета."""
        parts = []
        for i in range(self.maximum):
            if i < self.current:
                if self.blink_active and self.blink_timer % 6 < 3:
                    parts.append("?")
                else:
                    parts.append("#")
            else:
                parts.append("-")

        lives_str = f"[{''.join(parts)}]"

        label_surf = self.font.render(self.label + "     ", True, PHOSPHOR_DIM)
        life_surf = self.font.render(lives_str, True, self.color)

        screen.blit(label_surf, (x, y))
        screen.blit(life_surf, (x + label_surf.get_width(), y))

        if self.flash_color and self.flash_timer > 0:
            # Перерисовываем lives.flash-цветом
            life_surf = self.font.render(lives_str, True, self.flash_color)
            screen.blit(life_surf, (x + label_surf.get_width(), y))

    def trigger_flash(self, color: tuple):
        """Запустить вспышку индикатора."""
        self.flash_color = color
        self.flash_timer = 10

    def update(self):
        """Обновить таймеры."""
        if self.flash_timer > 0:
            self.flash_timer -= 1
            if self.flash_timer <= 0:
                self.flash_color = None


# ─── Лицо робота (RobotFace) ─────────────────────────────────────────

ROBOT_FACES = {
    "idle": "[-_-]",
    "answered": "[o_o]",
    "player_error": "[^_^]",
    "lie_exposed": "[x_x]",
    "lost_life": "[>_<]",
}

ROBOT_STATUSES = {
    "idle": "ОЖИДАНИЕ",
    "answered": "ОТВЕТ",
    "player_error": "ИГРОК ОШИБСЯ",
    "lie_exposed": "ПОЙМАН НА ЛЖИ",
    "lost_life": "ПОТЕРЯЛ ЖИЗНЬ",
}


class RobotFace:
    """Текстовое лицо робота с морганием."""

    def __init__(self, state: str = "idle"):
        self.state = state
        self.font = get_font(20)
        self.big_font = get_font(28)
        # Моргание
        self.blink_timer = 0
        self.blink_interval = 150 + random.randint(0, 150)  # 2.5–4 сек при 60fps
        self.is_blinking = False
        self.blink_duration = 5  # 80-130мс при 60fps ≈ 5 кадров
        self.blink_counter = 0
        # Смена лица на 500-900мс при событии
        self.event_timer = 0
        self.event_duration = 0

    def render(self, x: int, y: int, screen: pygame.Surface):
        """Отрисовать лицо робота."""
        face = self._get_face()
        status = ROBOT_STATUSES.get(self.state, "???")

        # Лицо
        face_surf = self.big_font.render(face, True, ACCENT_AMBER)
        screen.blit(face_surf, (x, y))

        # Статус рядом
        status_surf = self.font.render(status, True, PHOSPHOR_DIM)
        screen.blit(status_surf, (x + face_surf.get_width() + 10, y + 5))

    def _get_face(self) -> str:
        """Получить текущее лицо (с учётом моргания)."""
        base = ROBOT_FACES.get(self.state, "[-_-]")

        if self.is_blinking:
            # Сплющенные глаза
            face_char = base[0] + "[__]" + base[4]
            return face_char

        return base

    def update(self, dt_ms: int):
        """Обновить таймеры моргания."""
        # Моргание
        self.blink_timer += dt_ms
        if not self.is_blinking and self.blink_timer >= self.blink_interval:
            self.is_blinking = True
            self.blink_counter = 0
            self.blink_timer = 0

        if self.is_blinking:
            self.blink_counter += dt_ms
            if self.blink_counter >= 100:  # ~100мс
                self.is_blinking = False
                self.blink_timer = 0
                self.blink_interval = 150 + random.randint(0, 150)

        # Событийный таймер
        if self.event_duration > 0:
            self.event_duration -= dt_ms

    def set_state(self, state: str):
        """Установить состояние робота."""
        self.state = state

    def trigger_event(self, duration_ms: int = 700):
        """Запустить событийное отображение на duration_ms."""
        self.event_duration = duration_ms


# ─── Разделитель (Divider) ───────────────────────────────────────────

def draw_divider(screen: pygame.Surface, x: int, y: int, width: int,
                 char: str = "─", color: tuple = PHOSPHOR_DIM):
    """Нарисовать горизонтальную линию-разделитель."""
    surf = char * (width // 5)  # ~5 пикселей на символ моноширинного шрифта
    font = get_font(16)
    text = "╔" + "═" * (width - 4) + "╗"
    surf = font.render(text, True, color)
    screen.blit(surf, (x, y))


def draw_thin_divider(screen: pygame.Surface, x: int, y: int, width: int,
                      color: tuple = PHOSPHOR_DARK):
    """Нарисовать тонкую линию из тире."""
    line = "─" * (width // 6)
    font = get_font(16)
    surf = font.render(line, True, color)
    screen.blit(surf, (x, y))


# ─── Буква-индикатор (LetterDisplay) ─────────────────────────────────

class LetterDisplay:
    """Большая буква для текущего хода."""

    def __init__(self, letter: str = ""):
        self.letter = letter.upper() if letter else "—"
        self.font = get_font(72)
        self.label_font = get_font(16)

    def render(self, x: int, y: int, screen: pygame.Surface):
        """Отрисовать букву."""
        label = self.label_font.render("БУКВА:", True, PHOSPHOR_DIM)
        screen.blit(label, (x, y))

        letter_surf = self.font.render(self.letter, True, PHOSPHOR_GREEN)
        # Центрируем букву под label
        letter_x = x + label.get_width() + 15
        screen.blit(letter_surf, (letter_x, y + 20))

    def set_letter(self, letter: str):
        self.letter = letter.upper() if letter else "—"
