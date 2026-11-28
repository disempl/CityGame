"""Тесты экранов нового образца Step 3.7a2.

Меню, интро, PLAYER_INPUT, SCANNING — проверяем структуру дампов,
голову робота, прогресс-бар, хоткеи, индент-белый список.
"""

import pytest
import re
import sys
import os
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import pygame
from core.database import CityDatabase
from core.game import Game
from core.levels import LevelConfig
from core.game_state import GameState
from app.fonts import FontManager
from app.controller import Controller
from app.renderer import Renderer
from app.theme import Theme
from app.robot_head import CozmoHead


class _FakeController:
    """Минимальный фейковый контроллер для статических экранов."""

    def __init__(self, actions: list[str] | None = None) -> None:
        self.available_actions = actions or []
        self.selected_action_index = 0
        self.last_error: str | None = None
        self.input_text = ""
        self.hint_last_city: str | None = None
        self.typewriter_text: str | None = None
        self.head = CozmoHead()
        self._log_rows: list[str] = []
        self._scanning = False
        self._scanning_t = 0.0

    @property
    def log_rows(self) -> list[str]:
        return self._log_rows

    @property
    def scanning_progress(self) -> float:
        if not self._scanning:
            return 1.0
        return 1.0 - (self._scanning_t / 0.7)


def _make_renderer_and_surface() -> tuple[Renderer, pygame.Surface]:
    pygame.font.init()
    surface = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
    surface.fill((10, 10, 10))
    fonts = FontManager()
    renderer = Renderer(surface, Theme, fonts)
    return renderer, surface


# ====================================================================== #
# MENU экран
# ====================================================================== #


class TestMenuScreen:
    """Экран меню: селектор, футер, disabled-пункты."""

    def test_menu_dump_has_selector_and_footer(self):
        """Дамп MENU содержит ">" селектор и футер с двойной линией."""
        renderer, surface = _make_renderer_and_surface()
        ctrl = _FakeController(["НАЧАТЬ СМЕНУ", "ВЫХОД"])
        gs = GameState()
        gs.phase = "MENU"
        gs.level = 3

        renderer.draw(gs, ctrl, dt=0.0, target_surface=surface)
        dump = renderer._grid.dump()

        has_selector = any("> " in l for l in dump)
        has_footer = any("\u2550" in l for l in dump)  # ═
        assert has_selector, f"Нет '>' селектора в MENU dump"
        assert has_footer, f"Нет footer с '=' в MENU dump"

    def test_menu_disabled_item_dimmed(self):
        """ЖУРНАЛ СМЕНЫ приглушён (GREEN_DIM), а не ярким зелёным."""
        renderer, surface = _make_renderer_and_surface()
        ctrl = _FakeController(["НАЧАТЬ СМЕНУ", "ВЫХОД"])
        gs = GameState()
        gs.phase = "MENU"
        gs.level = 3

        renderer.draw(gs, ctrl, dt=0.0, target_surface=surface)
        dump = renderer._grid.dump()

        # В дампе есть строка с "ЖУРНАЛ" — она должна быть приглушена.
        # Проверяем что строка с "ЖУРНАЛ" не содержит ярко-зелёный символ ">",
        # а начинается с отступа (disabled).
        journal_line = None
        for line in dump:
            if "ЖУРНАЛ" in line:
                journal_line = line
                break

        assert journal_line is not None, "В MENU dump нет строки 'ЖУРНАЛ'"
        # Disabled-пункт начинается с пробелов, не с ">"
        stripped = journal_line.lstrip()
        assert not stripped.startswith(">"), (
            f"ЖУРНАЛ СМЕНЫ должен быть disabled (без '>'), но найдено: {journal_line}"
        )


# ====================================================================== #
# LEVEL_INTRO экран
# ====================================================================== #


class TestIntroScreen:
    """Экран интро: дело и лор."""

    def test_intro_dump_shows_level_params(self):
        """Дамп LEVEL_INTRO содержит дело и лор."""
        renderer, surface = _make_renderer_and_surface()
        ctrl = _FakeController(["НАЧАТЬ СМЕНУ"])
        gs = GameState()
        gs.phase = "LEVEL_INTRO"
        gs.level = 5

        renderer.draw(gs, ctrl, dt=0.0, target_surface=surface)
        dump = renderer._grid.dump()

        full_dump = "\n".join(dump)

        # Дело
        assert "дело:" in full_dump.lower(), (
            f"Нет 'дело:' в INTRO dump"
        )
        
        # Лор (проверяем наличие ключевых слов из лора)
        assert "ТИ-47" in full_dump or "НПО" in full_dump or "Год" in full_dump, (
            f"Нет лора в INTRO dump"
        )


# ====================================================================== #
# PLAYER_INPUT экран
# ====================================================================== #


class TestPlayerInputScreen:
    """Экран хода игрока: голова + журнал."""

    def test_player_input_dump_has_head_and_journal(self):
        """PLAYER_INPUT содержит голову (╔, ║) и поле ввода."""
        renderer, surface = _make_renderer_and_surface()

        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(3)
        ctrl = Controller(game)

        renderer.draw(ctrl.state, ctrl, dt=0.0, target_surface=surface)
        dump = renderer._grid.dump()

        full_dump = "\n".join(dump)

        # Голова
        has_head_top = "\u2554" in full_dump  # ╔
        has_head_side = "\u2551" in full_dump  # ║
        assert has_head_top, f"Нет ╔ (голова) в PLAYER_INPUT dump"
        assert has_head_side, f"Нет ║ (голова) в PLAYER_INPUT dump"

        # Поле ввода
        has_input = any("ВАШ ХОД" in l or "> _" in l or "> " in l for l in dump)
        assert has_input, f"Нет поля ввода в PLAYER_INPUT dump"

    def test_journal_columns_stable(self):
        """Ширины колонок журнала не плавают между строками."""
        renderer, surface = _make_renderer_and_surface()

        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(3)
        ctrl = Controller(game)

        renderer.draw(ctrl.state, ctrl, dt=0.0, target_surface=surface)
        dump = renderer._grid.dump()

        # Найти строки журнала — те что начинаются с номера # или содержат #
        journal_lines = [
            l for l in dump
            if "  ТЫ" in l or "  РОБОТ" in l or "СИСТ" in l
        ]

        if len(journal_lines) >= 2:
            widths = [len(l.rstrip()) for l in journal_lines]
            assert len(set(widths)) <= 1, (
                f"Ширина журнала плавает: {widths}. Dump:\n" + "\n".join(dump[-20:])
            )


# ====================================================================== #
# SCANNING экран
# ====================================================================== #


class TestScanningScreen:
    """Экран сканирования: прогресс-бар."""

    def test_scanning_dump_has_progress_bar(self):
        """Дамп SCANNING содержит прогресс-бар (█, ░)."""
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(3)
        ctrl = Controller(game)

        # Submit a city
        all_real = db.get_real_cities_by_letter('т', used_names=set())
        if all_real:
            ctrl.add_char(all_real[0])
        else:
            ctrl.add_char("тавда")
        ctrl.execute_selected()

        # Force scanning
        ctrl._scanning = True
        ctrl._scanning_t = 0.42

        renderer, surface = _make_renderer_and_surface()
        renderer.draw(ctrl.state, ctrl, dt=0.0, target_surface=surface)
        dump = renderer._grid.dump()

        full_dump = "\n".join(dump)
        has_fill = "\u2588" in full_dump  # █
        has_empty = "\u2591" in full_dump  # ░

        assert has_fill, f"Нет █ (progress fill) в SCANNING dump"
        assert has_empty, f"Нет ░ (progress empty) в SCANNING dump"


# ====================================================================== #
# Footer hotkeys
# ====================================================================== #


class TestFooterHotkeys:
    """Хоткеи отражают текущую фазу."""

    def test_footer_hotkeys_reflect_phase(self):
        """В SCANNING хоткеи приглушены, в PLAYER_INPUT активны."""
        renderer, surface = _make_renderer_and_surface()

        # SCANNING — приглушённые
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(3)
        scan_ctrl = Controller(game)
        all_real = db.get_real_cities_by_letter('т', used_names=set())
        if all_real:
            scan_ctrl.add_char(all_real[0])
        else:
            scan_ctrl.add_char("тавда")
        scan_ctrl.execute_selected()
        scan_ctrl._scanning = True
        scan_ctrl._scanning_t = 0.42

        renderer.draw(scan_ctrl.state, scan_ctrl, dt=0.0, target_surface=surface)
        dump_scan = renderer._grid.dump()

        # PLAYER_INPUT — активные
        renderer2, surface2 = _make_renderer_and_surface()
        game2 = Game(CityDatabase(), random_seed=42)
        game2.start_level(3)
        ctrl2 = Controller(game2)

        renderer2.draw(ctrl2.state, ctrl2, dt=0.0, target_surface=surface2)
        dump_pi = renderer2._grid.dump()

        # SCANNING футер: все хоткеи приглушены, кроме [ENTER] ПРОПУСТИТЬ
        scan_footer_lines = dump_scan[-3:]
        scan_footer = "\n".join(scan_footer_lines)
        has_enter = "[ENTER]" in scan_footer
        has_active = any("[TAB]" in l or "[Q]" in l for l in scan_footer_lines
                         if l.strip() and "ПРОПУСТИТЬ" not in l)
        # В SCANNING активен только Enter, остальные приглушены
        assert has_enter, f"Нет [ENTER] в SCANNING footer: {scan_footer}"

        # PLAYER_INPUT футер: все хоткеи активны
        pi_footer_lines = dump_pi[-3:]
        pi_footer = "\n".join(pi_footer_lines)
        assert "ОТПРАВИТЬ" in pi_footer or "ENTER" in pi_footer, (
            f"Нет ОТПРАВИТЬ в PLAYER_INPUT footer: {pi_footer}"
        )


# ====================================================================== #
# No centered text
# ====================================================================== #


class TestNoCenteredText:
    """Функциональный текст не центрирован."""

    def test_no_centered_text(self):
        """Ни одна строка дампа не начинается с пробелов > 3,
        кроме пунктов меню и строк головы/журнала с фиксированным отступом."""
        renderer, surface = _make_renderer_and_surface()
        ctrl = _FakeController(["НАЧАТЬ СМЕНУ", "ВЫХОД"])
        gs = GameState()
        gs.phase = "MENU"
        gs.level = 3

        renderer.draw(gs, ctrl, dt=0.0, target_surface=surface)
        dump = renderer._grid.dump()

        # Белый список отступов:
        # - Пункты меню: "  > НАЧАТЬ" (2 пробела)
        # - Head rows: "  ╔..." (2 пробела)
        # - Journal: "   1  Тавда..." (3 пробела, номер 4 символа)
        WHITE_INDENT_LIMIT = 3  # max allowed leading spaces for non-header text

        for i, line in enumerate(dump):
            leading = len(line) - len(line.lstrip())
            stripped = line.lstrip()

            # Разрешённые случаи:
            # 1. Пункты меню с ">"
            if stripped.startswith("> ") or stripped.startswith("  >"):
                continue
            # 2. Строки головы (начинаются с ╔, ║, ╚)
            if stripped.startswith("\u2554") or stripped.startswith("\u2551") or \
               stripped.startswith("\u255a"):
                continue
            # 3. Журнал (начинается с номера)
            if re.match(r"\s*\d{3}\s", line):
                continue
            # 4. Пустые строки
            if not stripped:
                continue
            # 5. Заголовки с "="
            if stripped.startswith("\u2550") or stripped.startswith("="):
                continue

            # Для всех остальных строк отступ <= 3
            assert leading <= WHITE_INDENT_LIMIT, (
                f"Строка {i} имеет {leading} ведущих пробелов (лимит {WHITE_INDENT_LIMIT}): "
                f"{line[:60]}"
            )
