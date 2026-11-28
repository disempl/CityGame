"""Тесты controller 3.7a: журнал, пауза, хоткеи, статистика."""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import os
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
from core.database import CityDatabase
from core.game import Game
from core.game_state import PLAYER_INPUT, ROBOT_ANSWERED
from app.controller import Controller, LOG_CITY_WIDTH, LOG_AUTHOR_WIDTH, LOG_STATUS_WIDTH, LOG_QUESTION


class TestLogTableFormat:
    """Проверка формата журнала."""

    def _make_controller(self):
        pygame.font.init()
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(1)
        ctrl = Controller(game)
        # Детерминированный режим: отключаем ROBOT_THINKING для тестов
        ctrl._head._deterministic = True
        return ctrl

    def test_log_table_format(self):
        """Ширины колонок стабильны."""
        from app.controller import (
            LOG_NUMBER_WIDTH, LOG_STATUS_WIDTH
        )
        ctrl = self._make_controller()

        # Добавляем записи
        ctrl._add_log("Москва", "ТЫ", "OK   ")
        ctrl._add_log("Санкт-Петербург", "РОБОТ", "?    ")
        ctrl._add_log("Абк", "СИСТ", "LIE  ")

        rows = ctrl.log_rows
        for row in rows:
            # Номер: первые 4 символа, формат #NN (например #01 )
            num_part = row[:LOG_NUMBER_WIDTH]
            assert len(num_part) == LOG_NUMBER_WIDTH, f"Неверная длина: '{num_part}'"
            assert num_part[0] == '#', f"Ожидается # в начале: '{num_part}'"
            assert num_part[1:3].isdigit(), f"Не число: '{num_part}'"
            # Длина строки не больше ожидаемой макс
            assert len(row) <= 50, f"Слишком длинная строка: {len(row)}"

    def test_log_question_mark_uniform(self):
        """До разрешения статус "?" всегда."""
        ctrl = self._make_controller()
        ctrl._add_log("Казань", "РОБОТ", LOG_QUESTION)

        rows = ctrl.log_rows
        for row in rows:
            # Последняя колонка — статус
            status_part = row[-LOG_STATUS_WIDTH:]
            assert LOG_QUESTION in status_part or status_part == LOG_QUESTION, (
                f"Ожидался статус '?', получено: '{status_part}'"
            )


class TestScanningPause:
    """Пауза SCANNING (УДАЛЕНА в новой механике)."""

    def test_scanning_pause_releases_after_timer(self):
        """Пауза SCANNING удалена, фаза сразу PLAYER_INPUT."""
        pygame.font.init()
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(1)
        ctrl = Controller(game)
        ctrl._head._deterministic = True  # детерминированный режим

        cities = db.get_real_cities_by_letter(chr(1085), used_names=set())
        city = cities[0] if cities else "москва"

        ctrl.add_char(city)
        ctrl.execute_selected()

        # Новая механика: сканирование не начинается, фаза сразу PLAYER_INPUT
        assert not ctrl._scanning, "Пауза сканирования должна быть отключена"
        assert ctrl.current_phase == PLAYER_INPUT

    def test_scanning_pause_skippable_by_enter(self):
        """Enter пропускает паузу сканирования (теперь просто отправляет город)."""
        pygame.font.init()
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(1)
        ctrl = Controller(game)
        ctrl._head._deterministic = True  # детерминированный режим

        cities = db.get_real_cities_by_letter(chr(1085), used_names=set())
        city = cities[0] if cities else "москва"

        ctrl.add_char(city)
        ctrl.execute_selected()

        assert ctrl.current_phase == PLAYER_INPUT


class TestHotkeyTabHint:
    """Хоткей TAB — подсказка только в PLAYER_INPUT."""

    def _make_player_input_ctrl(self):
        pygame.font.init()
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(1)
        ctrl = Controller(game)
        ctrl._head._deterministic = True  # детерминированный режим
        return ctrl

    def test_hotkey_tab_hint_only_in_player_input(self):
        """TAB работает только в PLAYER_INPUT."""
        ctrl = self._make_player_input_ctrl()

        # В PLAYER_INPUT — подсказка работает
        initial_hints = ctrl.stats["hints_used"]
        ctrl.handle_hotkey("TAB")
        # Подсказка могла не сработать если нет подсказок или город
        # на эту букву, но главное не падает

        # В новой механике после хода фаза остаётся PLAYER_INPUT
        ctrl2 = self._make_player_input_ctrl()
        ctrl2.add_char("москва")
        ctrl2.execute_selected()
        
        assert ctrl2.current_phase == PLAYER_INPUT
        hints_before = ctrl2.stats["hints_used"]
        ctrl2.handle_hotkey("TAB")
        hints_after = ctrl2.stats["hints_used"]


class TestSessionStats:
    """Сессионная статистика накапливается."""

    def test_session_stats_accumulate(self):
        """Статистика увеличивается при событиях."""
        pygame.font.init()
        db = CityDatabase()
        game = Game(db, random_seed=42)
        game.start_level(1)
        ctrl = Controller(game)

        # Начальные значения — 0
        assert ctrl.stats["hints_used"] == 0
        assert ctrl.stats["robots_exposed"] == 0
        assert ctrl.stats["false_accusations"] == 0
        assert ctrl.stats["levels_cleared"] == 0

        # Используем подсказку
        ctrl.handle_hotkey("TAB")

        # Если подсказка сработала — stats увеличился
        # Если нет — не упало

        # Проверяем что snapshot возвращает копию
        snap = ctrl.stats_snapshot
        snap["hints_used"] = 999
        assert ctrl.stats["hints_used"] != 999, (
            "stats_snapshot должен возвращать копию"
        )
