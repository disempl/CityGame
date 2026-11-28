"""Тесты Step 3.7b: эмоции, controller emotion mapping, no-leak.

3.7b: все 11 эмоций покрыты тестами.
"""

import pytest
import sys
import os

os.environ["SDL_VIDEODRIVER"] = "dummy"

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
    GAME_FINISHED,
)
from core.events import (
    LieExposed,
    LieMissed,
    WrongAccusation,
)
from app.controller import Controller, SCANNING_PHASE
from app.robot_head import CozmoHead, FACES, EMOTIONS, HEAD_ROWS, HEAD_COLS


class TestAll11EmotionsFaces:
    """Каждая эмоция: 5 строк по 21 символу. Проверка на импорте — уже есть,
    здесь дополнительно убеждаемся при создании головы."""

    def test_all_emotions_face_dimensions(self):
        for emo in EMOTIONS:
            assert len(FACES[emo]) == 5, f"{emo}: {len(FACES[emo])} строк"
            for i, line in enumerate(FACES[emo]):
                assert len(line) == 21, f"{emo}[{i}]: {len(line)} символов"

    def test_all_emotions_head_compose(self):
        """compose_static для всех эмоций возвращает 11x35."""
        head = CozmoHead(deterministic=True)
        for emo in EMOTIONS:
            lines = head.compose_static(emo)
            assert len(lines) == HEAD_ROWS
            for line in lines:
                assert len(line) == HEAD_COLS


class TestAllEmotionsTwoEyes:
    """Строки с ╔═════╗ и ╚═════╝ по два раза для всех 11 эмоций."""

    def test_two_eyes_all_emotions(self):
        eye_top = "\u2554\u2550\u2550\u2550\u2550\u2550\u2557"
        eye_bot = "\u255a\u2550\u2550\u2550\u2550\u2550\u255d"
        head = CozmoHead(deterministic=True)
        for emo in EMOTIONS:
            lines = head.compose_static(emo)
            row3 = lines[3]
            row7 = lines[7]
            assert row3.count(eye_top) == 2, f"{emo} row3: {row3.count(eye_top)}"
            assert row7.count(eye_bot) == 2, f"{emo} row7: {row7.count(eye_bot)}"


class TestFrameRowsConstant:
    """Строки 3 и 7 головы НЕ зависят от эмоции и idle-состояния."""

    def test_frame_rows_constant_all_emotions(self):
        head = CozmoHead(deterministic=True)
        # Берём neutral как референс
        ref = head.compose_static("neutral")
        ref_row3 = ref[3]
        ref_row7 = ref[7]

        for emo in EMOTIONS:
            lines = head.compose_static(emo)
            assert lines[3] == ref_row3, f"{emo} row3 отличается"
            assert lines[7] == ref_row7, f"{emo} row7 отличается"

    def test_frame_rows_constant_with_saccade(self):
        """blink меняет строки 3/7 (~) — проверяем что без blink = constant."""
        head_open = CozmoHead(deterministic=True)
        head_open.set_emotion("neutral")
        lines_open = head_open.compose_static("neutral")

        # Детерминированный — blink=open, saccade=(0,0) -> frames constant
        head_det = CozmoHead(deterministic=True)
        head_det.set_emotion("neutral")
        head_det.update(0.0)
        lines_det = head_det.compose()

        # В детерминированном режиме blink=open -> frame rows constant
        assert lines_det[3] == lines_open[3]
        assert lines_det[7] == lines_open[7]


class TestNoLeakController:
    """Эмоция на ROBOT_ANSWERED для fake и real игр = neutral.

    Также проверяем пост-фактумные эмоции:
    - после LieExposed -> caught
    - после LieMissed -> smug
    - после WrongAccusation -> laughing
    """

    def _make_controller_with_fake(self, level: int = 2) -> Controller:
        """Создаёт контроллер с fake-ответом робота (seed=1, level=2)."""
        db = CityDatabase()
        game = Game(db, random_seed=1)
        controller = Controller(game)
        controller.start_level(level)
        # Детерминированный режим: отключаем ROBOT_THINKING для тестов
        controller._head._deterministic = True
        controller.add_char("Казань")
        controller.execute_selected()
        return controller

    def test_no_leak_robot_answered_fake(self):
        """Новая механика: после fake-ответа остаемся в PLAYER_INPUT, эмоция = thinking (2.0 сек)."""
        controller = self._make_controller_with_fake(2)
        assert controller.current_phase == PLAYER_INPUT
        assert controller._last_emotion == "thinking"
        assert controller._head.emotion == "thinking"

    def test_no_leak_robot_answered_real(self):
        """Новая механика: после real-ответа остаемся в PLAYER_INPUT, эмоция = thinking (2.0 сек)."""
        # Level 3, seed=42 — найдем ход где ответ реальный
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller.start_level(3)
        # Детерминированный режим: отключаем ROBOT_THINKING для тестов
        controller._head._deterministic = True
        # Submit cities until we get a real answer
        controller.add_char("Казань")
        controller.execute_selected()
        # After reaching PLAYER_INPUT, emotion must be thinking
        assert controller.current_phase == PLAYER_INPUT
        assert controller._last_emotion == "thinking"
        assert controller._head.emotion == "thinking"

    def test_post_event_lie_exposed(self):
        """Сразу после LieExposed (обвинение по клавише 1) эмоция = caught или sad (если потеряна жизнь)."""
        # seed=1, level=2: первый ответ робота — fake
        db = CityDatabase()
        game = Game(db, random_seed=1)
        controller = Controller(game)
        controller.start_level(2)
        controller._head._deterministic = True  # детерминированный режим
        controller.add_char("Казань")
        controller.execute_selected()
        # Now PLAYER_INPUT with fake
        assert controller.current_phase == PLAYER_INPUT
        assert controller._game.pending_robot_answer.is_fake
        # Accuse robot using hotkey '1' (new mechanic)
        controller.handle_hotkey("1")
        # Обновляем эмоции
        controller.update(0.0)
        # After accuse, emotion should be caught or sad (if robot lost life)
        assert controller._last_emotion in ("caught", "sad"), \
            f"expect caught or sad, got {controller._last_emotion}"

    def test_post_event_lie_missed(self):
        """Сразу после LieMissed (пропуск хода) эмоция = laughing (2.5 сек)."""
        # seed=1, level=2: первый ответ робота — fake
        db = CityDatabase()
        game = Game(db, random_seed=1)
        controller = Controller(game)
        controller.start_level(2)
        controller._head._deterministic = True  # детерминированный режим
        controller.add_char("Казань")
        controller.execute_selected()
        assert controller.current_phase == PLAYER_INPUT
        assert controller._game.pending_robot_answer.is_fake
        # В новой механике ложь пропускается, если игрок вводит другой город,
        # но для теста эмулируем событие напрямую
        from core.events import LieMissed
        controller._add_events_trace([LieMissed("Москва", "Ложь пропущена")])
        controller._update_emotion()
        # After lie missed, emotion should be laughing
        assert controller._last_emotion == "laughing", \
            f"expect laughing, got {controller._last_emotion}"

    def test_post_event_wrong_accusation(self):
        """Сразу после WrongAccusation (обвинение по клавише 1) эмоция = laughing."""
        db = CityDatabase()
        game = Game(db, random_seed=42)
        controller = Controller(game)
        controller.start_level(3)
        controller._head._deterministic = True  # детерминированный режим
        # Submit a city to get PLAYER_INPUT with a real answer
        controller.add_char("Казань")
        controller.execute_selected()
        assert controller.current_phase == PLAYER_INPUT
        # Now accuse using hotkey '1' (robot is honest on level 3, seed 42)
        controller.handle_hotkey("1")
        controller.update(0.0)
        assert controller._last_emotion == "laughing", \
                f"expect laughing, got {controller._last_emotion}"
