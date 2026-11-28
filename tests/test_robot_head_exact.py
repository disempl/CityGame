"""Тесты точной формы головы (литералы).

3.7a4: compose_static("neutral") == HEAD_NEUTRAL ПОСИМВОЛЬНО.
3.7b: расширен на 11 эмоций, test_faces_distinct.
"""

import pytest
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app.robot_head import CozmoHead, FACES, EMOTIONS


# ====================================================================== #
# Эталон головы neutral (11 строк по 35 символов)
# ====================================================================== #

HEAD_NEUTRAL = [
"╔═════════════════════════════════╗",
"║ ◉                             ◉ ║",
"║                                 ║",
"║      ╔═════╗       ╔═════╗      ║",
"║      ║     ║       ║     ║      ║",
"║      ║  ██ ║       ║  ██ ║      ║",
"║      ║     ║       ║     ║      ║",
"║      ╚═════╝       ╚═════╝      ║",
"║                                 ║",
"║ ◉                             ◉ ║",
"╚═════════════════════════════════╝",
]

# Проверка: 11 строк по 35 символов
assert len(HEAD_NEUTRAL) == 11
for _i, _line in enumerate(HEAD_NEUTRAL):
    assert len(_line) == 35, f"HEAD_NEUTRAL[{_i}]: {len(_line)} символов"


class TestHeadNeutralExact:
    """compose_static("neutral") == HEAD_NEUTRAL посимвольно."""

    def test_neutral_exact(self):
        head = CozmoHead(deterministic=True)
        result = head.compose_static("neutral")
        if result != HEAD_NEUTRAL:
            diff_lines = []
            for i in range(min(len(result), len(HEAD_NEUTRAL))):
                if result[i] != HEAD_NEUTRAL[i]:
                    diff_lines.append(
                        f"  line {i}: actual={result[i][:40]!r} expected={HEAD_NEUTRAL[i][:40]!r}"
                    )
            raise AssertionError("Compose differ:\n" + "\n".join(diff_lines))


class TestHeadTwoEyesEveryEmotion:
    """Строка 3 головы содержит ╔═════╗ РОВНО ДВА раза."""

    def test_two_eyes_every_emotion(self):
        for emo in EMOTIONS:
            head = CozmoHead(deterministic=True)
            lines = head.compose_static(emo)
            row3 = lines[3]
            two_eyes = "\u2554\u2550\u2550\u2550\u2550\u2550\u2557"
            row7 = lines[7]
            two_eyes_bottom = "\u255a\u2550\u2550\u2550\u2550\u2550\u255d"
            cnt3 = row3.count(two_eyes)
            cnt7 = row7.count(two_eyes_bottom)
            assert cnt3 == 2, f"{emo}: ╔═════╗ = {cnt3} (строка 3)"
            assert cnt7 == 2, f"{emo}: ╚═════╝ = {cnt7} (строка 7)"


class TestHeadNoMouthRow:
    """Строка 8 головы — только ║ и пробелы."""

    def test_no_mouth_row(self):
        for emo in EMOTIONS:
            head = CozmoHead(deterministic=True)
            lines = head.compose_static(emo)
            row8 = lines[8]
            for ch in row8:
                if ch not in (" ", "\u2551"):
                    raise AssertionError(
                        f"{emo} row8: недопустимый '{ch}' ({ord(ch)})"
                    )


class TestFaceWidths:
    """Все строки FACES всех эмоций длиной 21."""

    def test_face_widths(self):
        for emo, lines in FACES.items():
            assert len(lines) == 5, f"{emo}: {len(lines)} строк"
            for i, line in enumerate(lines):
                assert len(line) == 21, f"{emo}[{i}]: {len(line)} символов"


class TestFacesDistinct:
    """Попарное различие ВСЕХ 11 эмоций FACES.

    3.7b6 EXCEPTION: (happy, thinking) — одинаковое лицо.
    Отличие только в LED-режиме (ярче/ритм), не в лице.
    Оба имеют single-pupil в строке 1 (взгляд вверх).
    """

    KNOWN_EQUAL_PAIRS = {("happy", "thinking"), ("thinking", "happy")}

    def test_faces_distinct(self):
        all_emotions = ("neutral", "thinking", "caught", "laughing",
                        "sleeping", "glitch", "smug", "happy",
                        "surprised", "sad", "wink")
        for i, e1 in enumerate(all_emotions):
            for e2 in all_emotions[i + 1:]:
                pair = (e1, e2)
                if pair in self.KNOWN_EQUAL_PAIRS:
                    continue  # Known exception: happy == thinking by face
                assert FACES[e1] != FACES[e2], f"{e1} == {e2}"
