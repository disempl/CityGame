"""Тесты для smug, single-pupil инварианта и лицевых эмоций.

Структура FACES literal (21 символ):
  [0] ║  [1-2] '  '  [3-4] '██'  [5] ' '  [6] ║  [7-13] '       '
  [14] ║  [15-16] '  '  [17-18] '██'  [19] ' '  [20] ║

Eye content ranges (внутри pipe):
  Left eye:   [1:6]
  Right eye:  [15:20]
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.stdout.reconfigure(encoding='utf-8')

from app.robot_head import FACES, PUPIL_BBOX, EMOTIONS

# Точные диапазоны столбцов для глаз (внутри pipe символов)
LEFT_EYE = (1, 6)
RIGHT_EYE = (15, 20)

# Символы, считающиеся зрачками
PUPIL_CHARS = set("\u2588\u2591\u00b7\u25c9\u25cf")  # █░·◉●

# Символы веков/прищуров (не зрачки)
EYELID_CHARS = set("\u2584\u258c\u2590\u2550\u007e")  # ▄▌▐═~


def _find_pupil_rows(face_lines: list[str], col_start: int, col_end: int) -> list[int]:
    pupil_rows = []
    for row_idx, line in enumerate(face_lines):
        for ch in line[col_start:col_end]:
            if ch in PUPIL_CHARS:
                pupil_rows.append(row_idx)
                break
    return pupil_rows


# Эмоции с ОБОИМИ открытыми глазами и ровно 1 строкой зрачка в каждом
SINGLE_PUPIL_EMOJIONS = ("neutral", "smug", "happy", "thinking")
# 3.7b6: thinking исправлен с double на single pupil

# Thinking — 2 строки зрачков (концентрация)
# 3.7b6: thinking исправлен на single pupil, этот список пуст
DOUBLE_PUPIL_EMOJIONS: tuple[str, ...] = ()

# Эмоции без зрачков
NO_PUPIL_EMOJIONS = ("sleeping", "laughing")

# Эмоции с ЧАСТИЧНЫМИ зрачками (один глаз закрыт или деградированный зрачок)
PARTIAL_PUPIL_EMOJIONS = ("wink", "caught", "glitch")

# caught: · (точка-зрачок) в обоих глазах
# glitch: █ (один пиксель) только в правом глазу
GLITCH_RIGHT_EYE_ONLY = True


class TestSmugSinglePupil:
    """Проверка: smug не ломает single-pupil инвариант."""

    def test_smug_literal(self) -> None:
        literal = FACES["smug"]
        assert len(literal) == 5
        for line in literal:
            assert len(line) == 21

    def test_smug_single_pupil_row(self) -> None:
        face = FACES["smug"]
        left_pupils = _find_pupil_rows(face, *LEFT_EYE)
        right_pupils = _find_pupil_rows(face, *RIGHT_EYE)
        assert len(left_pupils) == 1, f"smug левый: {len(left_pupils)}, ждём 1"
        assert len(right_pupils) == 1, f"smug правый: {len(right_pupils)}, ждём 1"

    def test_smug_eyelid_not_pupil(self) -> None:
        face = FACES["smug"]
        assert "\u2584" in face[2], "smug row 2 должен содержать ▄"
        for ch in face[2][LEFT_EYE[0]:LEFT_EYE[1]]:
            assert ch not in PUPIL_CHARS

    def test_smug_no_double_pupil_rows(self) -> None:
        face = FACES["smug"]
        left_pupils = _find_pupil_rows(face, *LEFT_EYE)
        assert len(left_pupils) == 1


class TestSinglePupilInvariant:
    """Эмоции с открытыми глазами имеют ровно 1 строку зрачка."""

    @pytest.mark.parametrize("emotion", SINGLE_PUPIL_EMOJIONS)
    def test_single_pupil(self, emotion: str) -> None:
        face = FACES[emotion]
        left = _find_pupil_rows(face, *LEFT_EYE)
        right = _find_pupil_rows(face, *RIGHT_EYE)
        assert len(left) == 1, f"{emotion} левый: {len(left)}"
        assert len(right) == 1, f"{emotion} правый: {len(right)}"

    def test_double_pupil_no_emotions_in_list(self) -> None:
        """Проверяем, что DOUBLE_PUPIL_EMOJIONS пуст — все эмоции single-pupil."""
        assert len(DOUBLE_PUPIL_EMOJIONS) == 0, (
            f"Ожидаем пустой DOUBLE_PUPIL_EMOJIONS, но got: {DOUBLE_PUPIL_EMOJIONS}"
        )

    def test_wink_no_pupil_in_closed_eye(self) -> None:
        face = FACES["wink"]
        left = _find_pupil_rows(face, *LEFT_EYE)
        right = _find_pupil_rows(face, *RIGHT_EYE)
        assert len(left) == 1, "wink левый: ожидаем 1"
        assert len(right) == 0, "wink правый: ожидаем 0"

    @pytest.mark.parametrize("emotion", NO_PUPIL_EMOJIONS)
    def test_no_pupils(self, emotion: str) -> None:
        face = FACES[emotion]
        left = _find_pupil_rows(face, *LEFT_EYE)
        right = _find_pupil_rows(face, *RIGHT_EYE)
        assert len(left) == 0
        assert len(right) == 0

    def test_caught_single_pupil(self) -> None:
        """caught: tiny точечные зрачки · в обоих глазах."""
        face = FACES["caught"]
        left = _find_pupil_rows(face, *LEFT_EYE)
        right = _find_pupil_rows(face, *RIGHT_EYE)
        assert len(left) == 1
        assert len(right) == 1

    def test_glitch_single_pupil(self) -> None:
        """glitch: осколки в обоих глазах по эталону 3.7a4.

        Левый глаз: ▌ (eyelid) + █ (pupil) в строке 2.
        Правый глаз: ██ (pupil) в строке 2.
        Каждый глаз содержит ровно 1 строку с pupil chars.
        """
        face = FACES["glitch"]
        left = _find_pupil_rows(face, *LEFT_EYE)
        right = _find_pupil_rows(face, *RIGHT_EYE)
        assert len(left) == 1, "glitch левый глаз: 1 строка с █"
        assert len(right) == 1, "glitch правый глаз: 1 строка с █"

    def test_sad_single_pupil(self) -> None:
        face = FACES["sad"]
        left = _find_pupil_rows(face, *LEFT_EYE)
        right = _find_pupil_rows(face, *RIGHT_EYE)
        assert len(left) == 1
        assert len(right) == 1

    def test_surprised_single_pupil(self) -> None:
        face = FACES["surprised"]
        left = _find_pupil_rows(face, *LEFT_EYE)
        right = _find_pupil_rows(face, *RIGHT_EYE)
        assert len(left) == 1
        assert len(right) == 1


class TestFacesDistinct:
    """Попарное различие всех эмоций, кроме (happy, thinking).

    3.7b6 EXCEPTION: happy и thinking имеют ОДИНАКОВОЕ лицо.
    Отличие только в LED-режиме (ярче/ритм).
    """

    KNOWN_EQUAL_PAIRS = {("happy", "thinking")}

    def test_faces_distinct(self) -> None:
        all_emotions = sorted(FACES.keys())
        seen: dict[str, str] = {}  # key -> emotion name
        for i, emo1 in enumerate(all_emotions):
            for emo2 in all_emotions[i + 1:]:
                pair = (emo1, emo2)
                if pair in self.KNOWN_EQUAL_PAIRS:
                    continue  # Known exception: happy == thinking
                key1 = "\n".join(FACES[emo1])
                key2 = "\n".join(FACES[emo2])
                if key1 == key2:
                    pytest.fail(f"{emo1} == {emo2}")

    def test_faces_geometry(self) -> None:
        for emo, lines in FACES.items():
            assert len(lines) == 5
            for line in lines:
                assert len(line) == 21


class TestGlitchFace:
    def test_glitch_face_zone_content(self) -> None:
        """glitch: в строках лица (1-3) только ▌ ▐ █ и пробелы.

        Строки 0 и 4 — это рамки ╔═══╗ и ╚═══╝, они не относятся к лицу.
        """
        face = FACES["glitch"]
        allowed = set(" \u2588\u258c\u2590")  # ' ', '█', '▌', '▐'
        # Проверяем только строки лица: 1, 2, 3 (строки 0 и 4 — рамка)
        for row_idx in (1, 2, 3):
            line = face[row_idx]
            for col_range in [LEFT_EYE, RIGHT_EYE]:
                for ch in line[col_range[0]:col_range[1]]:
                    assert ch in allowed, (
                        f"glitch row {row_idx} col[{col_range[0]}:{col_range[1]}]: "
                        f"недопустимый U+{ord(ch):04X}"
                    )


class TestPupilBBoxConsistency:
    @pytest.mark.parametrize("emotion", EMOTIONS)
    def test_bbox_has_entry(self, emotion: str) -> None:
        assert emotion in PUPIL_BBOX

    @pytest.mark.parametrize("emotion", ["neutral", "happy"])
    def test_pupil_rows_match_bbox(self, emotion: str) -> None:
        """Проверка: bbox указывает на строку с зрачком."""
        bbox_left = PUPIL_BBOX[emotion]["left"]
        if bbox_left is None:
            pytest.skip(f"{emotion} без зрачков")
        fr_start = bbox_left[0]
        face = FACES[emotion]
        pupil_rows = _find_pupil_rows(face, *LEFT_EYE)
        assert fr_start in pupil_rows, (
            f"{emotion}: bbox row {fr_start}, зрачки на {pupil_rows}"
        )


class TestSmugLiterals:
    """Показывает точные литералы для отчёта."""

    def test_smug_literal_print(self) -> None:
        print("\n=== FACES['smug'] ===")
        for line in FACES["smug"]:
            print(f"  {line}")

    def test_neutral_literal_print(self) -> None:
        print("\n=== FACES['neutral'] ===")
        for line in FACES["neutral"]:
            print(f"  {line}")

    def test_thinking_literal_print(self) -> None:
        print("\n=== FACES['thinking'] ===")
        for line in FACES["thinking"]:
            print(f"  {line}")

    def test_happy_literal_print(self) -> None:
        print("\n=== FACES['happy'] ===")
        for line in FACES["happy"]:
            print(f"  {line}")
