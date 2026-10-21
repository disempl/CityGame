"""Пакет UI-компонентов игры «Города против робота»."""

from ui.curses_ui import (
    CursesInputAdapter,
    CursesUI,
    lives_bar,
    lives_color,
    wrap_text,
    main_curses,
)
from ui.state import UiState

__all__ = [
    "CursesInputAdapter",
    "CursesUI",
    "lives_bar",
    "lives_color",
    "wrap_text",
    "main_curses",
    "UiState",
]
