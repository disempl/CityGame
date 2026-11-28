"""Terminal widgets — ASCII-стиль, без кнопок и GUI-элементов.

Используются Renderer для отрисовки.
Все виджеты только рисуют, не вызывают игровую логику.
"""

import pygame
from app.layout import LayoutBox


# -------------------------------------------------------------------- #
# ActionRow
# -------------------------------------------------------------------- #

class ActionRow:
    """Одна строка действия.

    Состояния: normal, selected, disabled.
    """

    STATE_NORMAL = "normal"
    STATE_SELECTED = "selected"
    STATE_DISABLED = "disabled"

    def __init__(
        self,
        text: str,
        enabled: bool = True,
        state: str = STATE_NORMAL,
    ) -> None:
        self.text = text
        self.enabled = enabled
        self.state = state
        if not enabled:
            self.state = self.STATE_DISABLED

    def select(self) -> None:
        if self.enabled:
            self.state = self.STATE_SELECTED

    def deselect(self) -> None:
        if self.enabled and self.state == self.STATE_SELECTED:
            self.state = self.STATE_NORMAL

    def draw(
        self,
        screen: pygame.Surface,
        x: int,
        y: int,
        font_name: str,
        theme: type,
        boxes: list[LayoutBox] | None = None,
    ) -> int:
        """Рисует строку действия. Возвращает занимаемую высоту."""
        if self.state == self.STATE_DISABLED:
            color = (15, 60, 25)
            prefix = "  "
            text_to_render = f"{prefix}{self.text}"
            surf = pygame.font.Font(
                pygame.font.get_default_font(),
                theme.FONT_NORMAL,
            ).render(text_to_render, True, color)
            screen.blit(surf, (x, y))
            box = LayoutBox(
                text_to_render, x, y,
                surf.get_width(), surf.get_height(),
                "footer",
            )
            if boxes is not None:
                boxes.append(box)
            return theme.FONT_NORMAL + 4

        if self.state == self.STATE_SELECTED:
            prefix_text = f"> {self.text}"
            text_surf = pygame.font.Font(
                pygame.font.get_default_font(),
                theme.FONT_NORMAL,
            ).render(prefix_text, True, theme.ACTION_SELECTED_FG)
            row_height = theme.FONT_NORMAL + 4
            surf = pygame.Surface(
                (max(400, text_surf.get_width() + 8), row_height),
                pygame.SRCALPHA,
            )
            surf.fill(theme.ACTION_SELECTED_BG)
            surf.blit(text_surf, (4, 2))
            screen.blit(surf, (x, y))
            box = LayoutBox(prefix_text, x, y,
                            surf.get_width(), surf.get_height(),
                            "footer")
            if boxes is not None:
                boxes.append(box)
            return theme.FONT_NORMAL + 4

        # Normal
        color = theme.GREEN
        prefix = "> "
        text_to_render = f"{prefix}{self.text}"
        surf = pygame.font.Font(
            pygame.font.get_default_font(),
            theme.FONT_NORMAL,
        ).render(text_to_render, True, color)
        screen.blit(surf, (x, y))
        box = LayoutBox(text_to_render, x, y,
                        surf.get_width(), surf.get_height(),
                        "footer")
        if boxes is not None:
            boxes.append(box)
        return theme.FONT_NORMAL + 4


# -------------------------------------------------------------------- #
# ActionRowGroup
# -------------------------------------------------------------------- #

class ActionRowGroup:
    """Группа строк действий.

    Selected индекс синхронизируется с controller.selected_action_index.
    """

    def __init__(self, rows: list[ActionRow] | None = None) -> None:
        self.rows: list[ActionRow] = rows or []
        self._selected_index: int = 0

    def set_rows(self, actions: list[str], selected_index: int) -> None:
        """Обновляет действия из списка строк + индекс выбора."""
        self.rows = [ActionRow(text=a) for a in actions]
        self._filter_disabled()
        self._selected_index = selected_index
        self._sync_selected()

    def _filter_disabled(self) -> None:
        """Удаляет disabled действия из списка для навигации."""
        self.rows = [r for r in self.rows if r.enabled]

    def _sync_selected(self) -> None:
        """Синхронизирует состояние rows с selected_index."""
        for i, row in enumerate(self.rows):
            if i == self._selected_index:
                row.select()
            else:
                row.deselect()

    def move_up(self) -> None:
        if len(self.rows) <= 1:
            return
        self._selected_index -= 1
        if self._selected_index < 0:
            self._selected_index = len(self.rows) - 1

    def move_down(self) -> None:
        if len(self.rows) <= 1:
            return
        self._selected_index = (self._selected_index + 1) % len(self.rows)

    def get_selected_index(self) -> int:
        return self._selected_index

    def set_selected_index(self, index: int) -> None:
        if 0 <= index < len(self.rows):
            self._selected_index = index
            self._sync_selected()

    def get_selected_text(self) -> str | None:
        if 0 <= self._selected_index < len(self.rows):
            return self.rows[self._selected_index].text
        return None

    def draw(
        self,
        screen: pygame.Surface,
        x: int,
        y: int,
        font_name: str,
        theme: type,
        boxes: list[LayoutBox] | None = None,
    ) -> int:
        """Рисует все строки. Возвращает занимаемую высоту."""
        if not self.rows:
            return 0
        start_y = y
        for row in self.rows:
            row_height = row.draw(
                screen, x, y, font_name, theme, boxes=boxes,
            )
            y += row_height
        return y - start_y


# -------------------------------------------------------------------- #
# LivesBar
# -------------------------------------------------------------------- #

class LivesBar:
    """Рисует жизни игрока и робота.

    ИНСПЕКТОР [###]  — зелёный
    РОБОТ     [##-]  — янтарный
    """

    def draw(
        self,
        screen: pygame.Surface,
        state,
        x: int,
        y: int,
        theme: type,
        boxes: list[LayoutBox] | None = None,
    ) -> int:
        """Рисует строки жизней. Возвращает y следующей строки."""
        y = self._draw_lives_row(
            screen, "ИНСПЕКТОР", state.player_lives, 3,
            theme.GREEN, theme.FONT_NORMAL, x, y, theme, boxes,
        )

        robot_max = 1 if state.level == 1 else 3
        y = self._draw_lives_row(
            screen, "РОБОТ    ", state.robot_lives, robot_max,
            theme.AMBER, theme.FONT_NORMAL, x, y, theme, boxes,
        )

        return y

    def _draw_lives_row(
        self,
        screen: pygame.Surface,
        label: str,
        current: int,
        maximum: int,
        color: tuple,
        font_size: int,
        x: int,
        y: int,
        theme: type,
        boxes: list[LayoutBox] | None = None,
    ) -> int:
        active = "#" * current
        lost = "-" * (maximum - current)
        lives_str = active + lost

        font = pygame.font.Font(pygame.font.get_default_font(), font_size)

        # Префикс
        prefix = f"{label} ["
        surf_prefix = font.render(prefix, True, color)
        screen.blit(surf_prefix, (x, y))

        # Жизни посимвольно
        offset_x = surf_prefix.get_width() + 2
        offset_y = y + 2
        char_width = font_size // 3

        for i, ch in enumerate(lives_str):
            ch_color = color if i < current else tuple(c // 2 for c in color)
            ch_surf = font.render(ch, True, ch_color)
            screen.blit(ch_surf, (offset_x + i * char_width, offset_y))

        # Закрывающая скобка
        bracket_surf = font.render("]", True, color)
        screen.blit(bracket_surf, (offset_x + len(lives_str) * char_width, offset_y))

        # Собираем бокс
        total_width = (surf_prefix.get_width()
                       + len(lives_str) * char_width
                       + bracket_surf.get_width() + 2)
        text = f"{label}[{lives_str}]"
        box = LayoutBox(text, x, y, total_width, font_size + 4, "header")
        if boxes is not None:
            boxes.append(box)

        return y + font_size + 6


# -------------------------------------------------------------------- #
# HintCounter
# -------------------------------------------------------------------- #

class HintCounter:
    """Рисует счётчик подсказок: ПОДСКАЗКИ [X]."""

    def draw(
        self,
        screen: pygame.Surface,
        count: int,
        x: int,
        y: int,
        theme: type,
        boxes: list[LayoutBox] | None = None,
    ) -> int:
        text = f"ПОДСКАЗКИ [{count}]"

        if count == 0:
            color = (15, 60, 25)
        else:
            color = theme.GREEN_DIM

        surface = pygame.font.Font(
            pygame.font.get_default_font(),
            theme.FONT_NORMAL,
        ).render(text, True, color)
        screen.blit(surface, (x, y))

        box = LayoutBox(text, x, y,
                        surface.get_width(), surface.get_height(),
                        "header")
        if boxes is not None:
            boxes.append(box)

        return y + theme.FONT_NORMAL + 6


# -------------------------------------------------------------------- #
# RobotFace
# -------------------------------------------------------------------- #

class RobotFace:
    """ASCII-лицо робота.

    Не показывает is_fake до обвинения!
    """

    FACES: dict[str, str] = {
        "idle":         "[-_-] ОЖИДАНИЕ",
        "answered":     "[o_o] ОТВЕТ ПОЛУЧЕН",
        "caught":       "[x_x] ЛОЖЬ РАСКРЫТА",
        "player_error": "[^_^] ОШИБКА ИНСПЕКТОРА",
    }

    def draw(
        self,
        screen: pygame.Surface,
        robot_status: str,
        x: int,
        y: int,
        theme: type,
        boxes: list[LayoutBox] | None = None,
    ) -> int:
        face_text = self.FACES.get(robot_status, "[-_-] Работаю")
        color = theme.AMBER
        surface = pygame.font.Font(
            pygame.font.get_default_font(),
            theme.FONT_SMALL,
        ).render(face_text, True, color)
        screen.blit(surface, (x, y))

        box = LayoutBox(face_text, x, y,
                        surface.get_width(), surface.get_height(),
                        "face")
        if boxes is not None:
            boxes.append(box)

        return theme.FONT_SMALL + 4


# -------------------------------------------------------------------- #
# BlinkingCursor
# -------------------------------------------------------------------- #

class BlinkingCursor:
    """Мигающий курсор для поля ввода."""

    def __init__(self, blink_min_ms: float = 500, blink_max_ms: float = 550) -> None:
        self.blink_min_ms = blink_min_ms
        self.blink_max_ms = blink_max_ms
        self._visible = True
        self._last_toggle = 0.0
        self._timer = self._random_blink_period()

    def _random_blink_period(self) -> float:
        return (self.blink_min_ms + self.blink_max_ms) / 2 / 1000.0

    def update(self, dt: float) -> bool:
        """Обновляет мигание. Возвращает текущую видимость."""
        self._timer -= dt
        if self._timer <= 0:
            self._visible = not self._visible
            self._timer = self._random_blink_period()
        return self._visible

    @property
    def visible(self) -> bool:
        return self._visible

    def draw(
        self,
        screen: pygame.Surface,
        x: int,
        y: int,
        height: int,
        color: tuple,
        theme: type,
    ) -> None:
        """Рисует курсор. Рисуется всегда, если метод вызван —
        видимость управляется снаружи (через вызов/невызов)."""
        if self._visible:
            cursor_surf = pygame.Surface((theme.FONT_NORMAL // 3, height),
                                         pygame.SRCALPHA)
            cursor_surf.fill(color)
            screen.blit(cursor_surf, (x, y))


# -------------------------------------------------------------------- #
# Typewriter
# -------------------------------------------------------------------- #

class Typewriter:
    """Печатает сообщение посимвольно."""

    def __init__(self) -> None:
        self._full_text: str = ""
        self._current_index: int = 0
        self._speed: float = 0.025
        self._accum: float = 0.0
        self._done: bool = True

    @property
    def done(self) -> bool:
        return self._done

    def set_text(self, text: str) -> None:
        """Запускает typewriter с новым текстом."""
        self._full_text = text
        self._current_index = 0
        self._accum = 0.0
        self._done = False

    def update(self, dt: float) -> None:
        """Обновляет печать. Вызывать каждый кадр."""
        if self._done:
            return

        self._accum += dt
        while self._accum >= self._speed and self._current_index < len(
                self._full_text):
            self._current_index += 1
            self._accum -= self._speed

        if self._current_index >= len(self._full_text):
            self._done = True

    def skip(self) -> None:
        """Мгновенно показывает весь текст."""
        self._current_index = len(self._full_text)
        self._done = True

    def get_visible_text(self) -> str:
        """Возвращает текущий видимый текст."""
        if self._done or self._current_index >= len(self._full_text):
            return self._full_text
        return self._full_text[:self._current_index]
