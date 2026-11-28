"""Тесты головы робота: Баг 1 — LED только на строках 1,9; рамки глаз;
детерминированный режим; compose_static; без '?'.

3.7a4: позиционирование лица — строки 3-7.
"""

import pytest
import sys
import os

os.environ["SDL_VIDEODRIVER"] = "dummy"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app.robot_head import CozmoHead, EMOTIONS, HEAD_ROWS, HEAD_COLS


# ====================================================================== #
# compose_static: эталон neutral
# ====================================================================== #


class TestHeadNeutralStatic:
    """Эталонный кадр neutral: рамки глаз на строках 3 и 7."""

    def test_head_neutral_static_exact(self):
        """compose_static('neutral') — структура с рамками глаз."""
        head = CozmoHead(deterministic=True)
        lines = head.compose_static("neutral")

        assert len(lines) == HEAD_ROWS
        assert all(len(line) == HEAD_COLS for line in lines)

        # Рамка верх/низ
        assert lines[0][0] == "\u2554"  # ╔
        assert lines[0][-1] == "\u2557"  # ╗
        assert lines[10][0] == "\u255a"  # ╚
        assert lines[10][-1] == "\u255d"  # ╝

        # Боковины рамки
        for r in range(1, 10):
            assert lines[r][0] == "\u2551"  # ║
            assert lines[r][34] == "\u2551"  # ║

        # Рамки глаз: ╔══eye══╗ на строке 3, ╚═════╝ на строке 7
        assert "\u2554" in lines[3], f"нет ╔ в строке 3: {lines[3]}"
        assert "\u2557" in lines[3], f"нет ╗ в строке 3: {lines[3]}"
        assert "\u255a" in lines[7], f"нет ╚ в строке 7: {lines[7]}"
        assert "\u255d" in lines[7], f"нет ╝ в строке 7: {lines[7]}"

    def test_head_eye_frames_present(self):
        """Для всех 6 эмоций ╔/╗ на строке 3, ╚/╝ на строке 7."""
        for emo in EMOTIONS:
            head = CozmoHead(deterministic=True)
            lines = head.compose_static(emo)

            # Строка 3: ╔ и ╗
            assert "\u2554" in lines[3], f"{emo}: нет ╔ в строке 3"
            assert "\u2557" in lines[3], f"{emo}: нет ╗ в строке 3"
            # Строка 7: ╚ и ╝
            assert "\u255a" in lines[7], f"{emo}: нет ╚ в строке 7"
            assert "\u255d" in lines[7], f"{emo}: нет ╝ в строке 7"

    def test_head_no_question_marks(self):
        """Ни одна строка compose_static НЕ содержит '?':"""
        for emo in EMOTIONS:
            head = CozmoHead(deterministic=True)
            lines = head.compose_static(emo)
            for line in lines:
                assert "?" not in line, (
                    f"compose_static({emo}) содержит '?': {line}"
                )

    def test_head_deterministic_stable(self):
        """compose() при deterministic=True идентичен между вызовами."""
        head = CozmoHead(deterministic=True)
        head.set_emotion("thinking")
        frame1 = head.compose()
        frame2 = head.compose()
        assert frame1 == frame2


# ====================================================================== #
# LED только на строках 1 и 9
# ====================================================================== #


class TestHeadLedOnlyCorners:
    """LED символы ◉/○ только на строках 1 и 9."""

    def test_head_led_only_corners(self):
        """compose_static любой эмоции: LED только на строках 1 и 9."""
        led_chars = {"\u25c9", "\u25cb"}  # ◉ ○
        for emo in EMOTIONS:
            head = CozmoHead(deterministic=True)
            lines = head.compose_static(emo)
            for i, line in enumerate(lines):
                if i in (1, 9):
                    # На строках 1 и 9 LED есть
                    assert line[2] in led_chars or line[32] in led_chars, (
                        f"{emo} строка {i}: нет LED на строке 1/9"
                    )
                else:
                    # На остальных строках LED НЕТ
                    for ch in line:
                        assert ch not in led_chars, (
                            f"{emo} строка {i}: LED '{ch}' там где не надо"
                        )

    def test_head_led_only_corners_compose(self):
        """compose() при deterministic=True: LED только на строках 1 и 9."""
        led_chars = {"\u25c9", "\u25cb"}
        head = CozmoHead(deterministic=True)
        head.set_emotion("caught")
        lines = head.compose()
        for i, line in enumerate(lines):
            if i in (1, 9):
                assert line[2] in led_chars or line[32] in led_chars
            else:
                for ch in line:
                    assert ch not in led_chars


# ====================================================================== #
# Детерминированный режим
# ====================================================================== #


class TestHeadDeterministic:
    """Детерминированный режим фиксирует все idle-слои."""

    def test_deterministic_no_idle_variation(self):
        """compose() при deterministic=True не меняется после update()."""
        head = CozmoHead(deterministic=True)
        head.set_emotion("sleeping")
        frame_before = head.compose()

        # Даже после вызова update
        head.update(1.0)
        head.update(2.0)
        frame_after = head.compose()

        assert frame_before == frame_after

    def test_deterministic_all_emotions(self):
        """Все 6 эмоций стабильны в deterministic-режиме."""
        for emo in EMOTIONS:
            head = CozmoHead(deterministic=True)
            head.set_emotion(emo)
            frame1 = head.compose()
            frame2 = head.compose()
            assert frame1 == frame2, f"{emo} нестабилен"


# ====================================================================== #
# compose_styled: LED only corners
# ====================================================================== #


class TestHeadStyledLed:
    """compose_styled: LED только на строках 1 и 9."""

    def test_styled_led_only_corners(self):
        """compose_styled(): символы ◉○ только на строках 1 и 9."""
        led_chars = {"\u25c9", "\u25cb"}
        head = CozmoHead(deterministic=True)
        segments = head.compose_styled()

        for i, segs in enumerate(segments):
            # Разбиваем сегменты на отдельные символы
            chars_in_row = set()
            for ch, _ in segs:
                for c in ch:
                    chars_in_row.add(c)
            if i in (1, 9):
                assert chars_in_row & led_chars, f"строка {i}: нет LED"
            else:
                assert not (chars_in_row & led_chars), (
                    f"строка {i}: LED '{chars_in_row & led_chars}' не должен"
                )
