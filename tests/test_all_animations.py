"""Тест Слой A: доказывает чистоту head-слоя.

Собирает ОДИН текстовый экран со всеми анимациями и проверяет,
что подписанные фазы парами НЕ идентичны.
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.robot_head import CozmoHead


def get_face(emotion: str, blink: str, saccade_dx: int, saccade_dy: int, y_off: int) -> list[str]:
    """Возвращает compose() с явно заданными параметрами."""
    head = CozmoHead(deterministic=False)
    head._emotion = emotion
    head._blink_state = blink
    head._saccade_dx = saccade_dx
    head._saccade_dy = saccade_dy
    head._face_y_off = y_off
    return head.compose()


class TestAllAnimations:
    """Проверяет что все IDLE-фазы различимы."""
    
    def test_neutral_open_vs_blink(self):
        """Моргание != открыт."""
        open_face = get_face("neutral", "open", 0, 0, 0)
        blink_face = get_face("neutral", "closed", 0, 0, 0)
        assert open_face != blink_face, "blink должен отличаться от open"
    
    def test_saccade_right_vs_left(self):
        """Саккада-вправо != саккада-влево."""
        right = get_face("neutral", "open", 1, 0, 0)
        left = get_face("neutral", "open", -1, 0, 0)
        assert right != left, "saccade-right != saccade-left"
    
    def test_saccade_up_vs_down(self):
        """Саккада-вверх != саккада-вниз."""
        up = get_face("neutral", "open", 0, -1, 0)
        down = get_face("neutral", "open", 0, 1, 0)
        assert up != down, "saccade-up != saccade-down"
    
    def test_breath_up_vs_down(self):
        """Дыхание-вверх != дыхание-вниз."""
        up = get_face("neutral", "open", 0, 0, -1)
        down = get_face("neutral", "open", 0, 0, 1)
        assert up != down, "breath-up != breath-down"
    
    def test_breath_center_vs_up(self):
        """Дыхание-центр != дыхание-вверх."""
        center = get_face("neutral", "open", 0, 0, 0)
        up = get_face("neutral", "open", 0, 0, -1)
        assert center != up, "breath-center != breath-up"
    
    def test_saccade_left_works(self):
        """Саккада-влево меняет лицо (dx=-1)."""
        center = get_face("neutral", "open", 0, 0, 0)
        left = get_face("neutral", "open", -1, 0, 0)
        assert center != left, "center != saccade-left"
    
    def test_all_emotions_present(self):
        """Все эмоции из FACES рендерятся без ошибок."""
        head = CozmoHead(deterministic=False)
        from app.robot_head import FACES
        for emo in FACES:
            head._emotion = emo
            head._blink_state = "open"
            head._saccade_dx = 0
            head._saccade_dy = 0
            head._face_y_off = 0
            lines = head.compose()
            assert len(lines) == 11, f"{emo}: должно быть 11 строк"
            for line in lines:
                assert len(line) == 35, f"{emo}: строка должна быть 35 символов"
    
    def test_dump_all_animations(self):
        """Создаёт дамп всех анимаций для визуальной проверки."""
        from tools.render_all_animations import render_all_animations
        output = render_all_animations()
        assert "NEUTRAL" in output
        assert "blink" in output
        assert "saccade" in output
        assert "breath" in output
