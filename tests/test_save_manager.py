"""Тесты SaveManager с изоляцией через tmp_path.

Все тесты работают во временной директории и НЕ трогают реальный savegame.json.
"""

import json
import pytest

from app.save_manager import SaveManager, SAVEGAME_VERSION


@pytest.fixture
def save_file(tmp_path):
    """Возвращает путь к временному файлу сохранения."""
    return tmp_path / "savegame.json"


def test_savegame_created_after_action(save_file):
    """SaveManager создаёт файл после сохранения."""
    manager = SaveManager(save_file=str(save_file))
    assert not manager.has_savegame(), "Файл не должен существовать в начале теста"

    class MockState:
        level = 3
        moves_used = 5
        player_lives = 2
        robot_lives = 1
        hints_remaining = 2
        used_cities = {"москва", "казань"}
        log = ["log1", "log2"]

    class MockController:
        def __init__(self):
            self.state = MockState()
            self.stats = {
                "robots_exposed": 1,
                "false_accusations": 0,
                "hints_used": 1,
                "levels_cleared": 2,
            }
            self._log_rows = ["log1", "log2"]

        @property
        def game(self):
            class MockGame:
                used_names = {"москва", "казань"}
            return MockGame()

    controller = MockController()
    manager.save(controller)

    assert manager.has_savegame()
    assert save_file.exists()

    with open(save_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["version"] == SAVEGAME_VERSION
    assert data["level"] == 3
    assert data["turn"] == 5
    assert "москва" in data["used_cities"]


def test_savegame_loads_correctly(save_file):
    """SaveManager корректно загружает сохранение в контроллер."""
    manager = SaveManager(save_file=str(save_file))

    class MockState:
        level = 1
        moves_used = 0
        player_lives = 3
        robot_lives = 1
        hints_remaining = 1
        used_cities = set()

    class MockController:
        def __init__(self):
            self.state = MockState()
            self.stats = {
                "robots_exposed": 0,
                "false_accusations": 0,
                "hints_used": 0,
                "levels_cleared": 0,
            }
            self._log_rows = []

        @property
        def game(self):
            class MockGame:
                used_names = set()
            return MockGame()

    controller = MockController()

    # Сначала сохраним
    controller.state.level = 5
    controller.state.moves_used = 10
    controller.stats["robots_exposed"] = 2
    manager.save(controller)

    # Сбросим состояние
    controller.state.level = 1
    controller.stats["robots_exposed"] = 0

    # Загрузим
    success = manager.load_into_controller(controller)
    assert success is True
    assert controller.state.level == 5
    assert controller.state.moves_used == 10
    assert controller.stats["robots_exposed"] == 2


def test_savegame_deleted(save_file):
    """SaveManager корректно удаляет файл сохранения."""
    manager = SaveManager(save_file=str(save_file))

    class MockState:
        level = 1
        moves_used = 0
        player_lives = 3
        robot_lives = 1
        hints_remaining = 1
        used_cities = set()
        log = []

    class MockController:
        def __init__(self):
            self.state = MockState()
            self.stats = {}
            self._log_rows = []

        @property
        def game(self):
            class MockGame:
                used_names = set()
            return MockGame()

    controller = MockController()
    manager.save(controller)
    assert manager.has_savegame()

    manager.delete()
    assert not manager.has_savegame()
    assert not save_file.exists()
