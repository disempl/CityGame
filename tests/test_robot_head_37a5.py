"""Тесты Step 3.7a5: система зрачков, саккады, детерминированный режим.

0 skipped, 0 TODO.
3.7b4: усилен test_single_pupil_per_eye — ровно ОДНА строка с зрачком.
"""

import pytest
import random
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from app.robot_head import (
    CozmoHead,
    FACES,
    EMOTIONS,
    HEAD_ROWS,
    HEAD_COLS,
    FACE_BASE_ABS_ROW,
    FACE_ZONE_ROWS,
    PUPIL_BBOX,
)


# ==================================================================== #
# Вспомогательные
# ==================================================================== #

# Открывающие глаза эмоции (с зрачками)
OPEN_EYE_EMOTIONS = [
    "neutral", "thinking", "caught",
    "smug", "happy", "surprised", "sad", "wink",
]

# Символы, которые считаются "зрачок"
PUPIL_CHARS = set("█o▪▐▌░·")
# Полный набор для count_blocks (включая ═ из wink)
ALL_PUPIL_BLOCK_CHARS = set("█o▪▐▌░·═")


def _get_frame(head: CozmoHead, emotion: str | None = None) -> list[str]:
    """Получает кадр головы для указанной эмоции."""
    if emotion is not None:
        head.set_emotion(emotion)
    return head.compose()


# ==================================================================== #
# test_saccade_clamped: зрачок НЕ выходит на строки рамки
# ==================================================================== #

class TestSaccadeClamped:
    """Зрачок clampится к интерьеру глаза: не выходит на строки рамки 3/7 и
    боковые колонки глаз."""

    @pytest.mark.parametrize("emotion", EMOTIONS)
    @pytest.mark.parametrize("dx", [-1, 0, 1])
    @pytest.mark.parametrize("dy", [-1, 0, 1])
    def test_saccade_clamped(self, emotion: str, dx: int, dy: int):
        """Для всех 9 смещений саккад и всех эмоций ни один символ зрачка
        ('█', 'o', '▪', '▐', '▌', '░', '.') не появляется на строках
        3 и 7 головы и на боковых колонках глаз."""
        head = CozmoHead(deterministic=True)
        head.set_emotion(emotion)
        # Форсируем саккаду
        head._saccade_dx = dx
        head._saccade_dy = dy
        frame = head.compose()

        # Строки рамки головы: row 3 и row 7 (абсолютные)
        # Боковые колонки глаз внутри головы:
        #   левый глаз: col 7 (рамка слева) и col 13 (рамка справа)
        #   правый глаз: col 21 (рамка слева) и col 27 (рамка справа)
        frame_rows = {3, 7}
        eye_side_cols = {7, 13, 21, 27}

        for r in frame_rows:
            row_str = frame[r]
            for c, ch in enumerate(row_str):
                if ch in PUPIL_CHARS:
                    pytest.fail(
                        f"Зрачок '{ch}' найден на строке рамки r={r}, "
                        f"c={c} для emotion={emotion}, saccade=({dx},{dy})"
                    )

        for c in eye_side_cols:
            for r in range(HEAD_ROWS):
                ch = frame[r][c]
                if ch in PUPIL_CHARS:
                    pytest.fail(
                        f"Зрачок '{ch}' найден на боковой колонке глаза "
                        f"c={c}, r={r} для emotion={emotion}, "
                        f"saccade=({dx},{dy})"
                    )


# ==================================================================== #
# test_single_pupil_per_eye: ровно одна строка с зрачком в каждом глазу
# ==================================================================== #

class TestSinglePupilPerEye:
    """Для эмоций с открытыми глазами: ровно одна строка, содержащая зрачок
    в каждой половине глаза (интерьер)."""

    # Интерьер глаза: строки 4..6 головы, колонки 8..12 (левый) и 22..26 (правый)
    EYE_INTERIOR_ROWS = {4, 5, 6}
    LEFT_EYE_INTERIOR_COLS = {8, 9, 10, 11, 12}
    RIGHT_EYE_INTERIOR_COLS = {22, 23, 24, 25, 26}

    @pytest.mark.parametrize("emotion", OPEN_EYE_EMOTIONS)
    def test_single_pupil_per_eye(self, emotion: str):
        """Для эмоции с открытыми глазами: ровно одна строка с зрачком в каждом глазу.

        Зрачок может быть шириной 1-5 символов (█, ██, ░░, ▄▄▄▄▄ и т.д.),
        поэтому считаем НЕ символы, а КОНТИГУАЛЬНЫЕ блоки.

        Дополнительно: ровно ОДНА строка (из 3 строк интерьера) должна содержать
        хотя бы один зрачковый символ.
        """
        head = CozmoHead(deterministic=True)
        head.set_emotion(emotion)
        frame = head.compose()

        def count_blocks_and_rows(
            interior_rows: set[int],
            interior_cols: set[int],
            frame: list[str],
        ) -> tuple[int, set[int]]:
            """Возвращает (число блоков зрачка, множество строк с зрачком)."""
            pupil_cells: set[tuple[int, int]] = set()
            for r in interior_rows:
                for c in interior_cols:
                    ch = frame[r][c]
                    if ch in ALL_PUPIL_BLOCK_CHARS:
                        pupil_cells.add((r, c))

            if not pupil_cells:
                return 0, set()

            # BFS для подсчёта контигуальных блоков
            visited: set[tuple[int, int]] = set()
            blocks = 0
            pupil_rows: set[int] = set()
            for start in pupil_cells:
                if start in visited:
                    continue
                blocks += 1
                pupil_rows.add(start[0])
                # BFS
                queue = [start]
                while queue:
                    cr, cc = queue.pop(0)
                    if (cr, cc) in visited:
                        continue
                    visited.add((cr, cc))
                    # Соседи (8 directions)
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            nr, nc = cr + dr, cc + dc
                            if (nr, nc) in pupil_cells and (nr, nc) not in visited:
                                queue.append((nr, nc))
            return blocks, pupil_rows

        left_blocks, left_rows = count_blocks_and_rows(
            self.EYE_INTERIOR_ROWS, self.LEFT_EYE_INTERIOR_COLS, frame
        )
        right_blocks, right_rows = count_blocks_and_rows(
            self.EYE_INTERIOR_ROWS, self.RIGHT_EYE_INTERIOR_COLS, frame
        )

        # Ровно один блок зрачка
        assert left_blocks == 1, (
            f"Левый глаз: {left_blocks} зрачковых блоков "
            f"для emotion={emotion}"
        )
        assert right_blocks == 1, (
            f"Правый глаз: {right_blocks} зрачковых блоков "
            f"для emotion={emotion}"
        )

        # Ровно одна СТРОКА с зрачком (для эмоций с открытыми глазами)
        assert len(left_rows) == 1, (
            f"Левый глаз emotion={emotion}: {len(left_rows)} строк "
            f"с зрачком, нужна 1. Строки: {sorted(left_rows)}"
        )
        assert len(right_rows) == 1, (
            f"Правый глаз emotion={emotion}: {len(right_rows)} строк "
            f"с зрачком, нужна 1. Строки: {sorted(right_rows)}"
        )


# ==================================================================== #
# test_frame_rows_constant: строки рамки глаз постоянны
# ==================================================================== #

class TestFrameRowsConstant:
    """Строки 3 и 7 головы равны эталонным для всех эмоций с открытыми
    глазами и всех idle-состояний."""

    FRAME_ROW_3 = "║      ╔═════╗       ╔═════╗      ║"
    FRAME_ROW_7 = "║      ╚═════╝       ╚═════╝      ║"

    @pytest.mark.parametrize("emotion", OPEN_EYE_EMOTIONS)
    def test_frame_rows_constant(self, emotion: str):
        """Строки 3 и 7 головы равны эталонным."""
        head = CozmoHead(deterministic=True)
        head.set_emotion(emotion)
        frame = head.compose()

        assert frame[3] == self.FRAME_ROW_3, (
            f"Строка 3 для emotion={emotion}:\n"
            f"  ожидалось: {self.FRAME_ROW_3}\n"
            f"  получено:  {frame[3]}"
        )
        assert frame[7] == self.FRAME_ROW_7, (
            f"Строка 7 для emotion={emotion}:\n"
            f"  ожидалось: {self.FRAME_ROW_7}\n"
            f"  получено:  {frame[7]}"
        )

    @pytest.mark.parametrize("emotion", OPEN_EYE_EMOTIONS)
    def test_frame_rows_blink_states(self, emotion: str):
        """Проверка для blink=open (half/closed меняют рамку глаз — это ОК)."""
        head = CozmoHead(deterministic=True)
        head.set_emotion(emotion)

        head._blink_state = "open"
        frame = head.compose()
        assert frame[3] == self.FRAME_ROW_3, (
            f"Строка 3 blink=open, emotion={emotion}"
        )
        assert frame[7] == self.FRAME_ROW_7, (
            f"Строка 7 blink=open, emotion={emotion}"
        )


# ==================================================================== #
# test_deterministic_equals_static: compose() == compose_static()
# ==================================================================== #

class TestDeterministicEqualsStatic:
    """compose() при deterministic=True == compose_static(emotion) посимвольно."""

    @pytest.mark.parametrize("emotion", EMOTIONS)
    def test_deterministic_equals_static(self, emotion: str):
        """В детерминированном режиме compose() идентичен compose_static()."""
        head = CozmoHead(deterministic=True)
        head.set_emotion(emotion)

        compose_result = head.compose()
        static_result = head.compose_static(emotion)

        assert compose_result == static_result, (
            f"compose() != compose_static() для emotion={emotion}"
        )

        # Посимвольная проверка
        for i, (c_line, s_line) in enumerate(zip(compose_result, static_result)):
            assert len(c_line) == len(s_line) == HEAD_COLS, (
                f"Row {i} length mismatch: {len(c_line)} vs {len(s_line)}"
            )
            for j, (c_ch, s_ch) in enumerate(zip(c_line, s_line)):
                assert c_ch == s_ch, (
                    f"Row {i}, col {j} mismatch: '{c_ch}' vs '{s_ch}'"
                )


# ==================================================================== #
# test_neutral_exact: из 3.7a4
# ==================================================================== #

class TestNeutralExact:
    """Сохранён из 3.7a4: neutral должен совпадать с эталоном."""

    NEUTRAL_EXACT = [
        "╔" + "═" * 33 + "╗",  # 0
        "║ " + "◉" + " " * 29 + "◉ " + "║",  # 1 с LED
        "║" + " " * 33 + "║",  # 2
        "║" + " " * 6 + "╔" + "═" * 5 + "╗" + " " * 7 + "╔" + "═" * 5 + "╗" + " " * 6 + "║",  # 3
        "║" + " " * 6 + "║" + " " * 5 + "║" + " " * 7 + "║" + " " * 5 + "║" + " " * 6 + "║",  # 4
        "║" + " " * 6 + "║" + "  ██ " + "║" + " " * 7 + "║" + "  ██ " + "║" + " " * 6 + "║",  # 5
        "║" + " " * 6 + "║" + " " * 5 + "║" + " " * 7 + "║" + " " * 5 + "║" + " " * 6 + "║",  # 6
        "║" + " " * 6 + "╚" + "═" * 5 + "╝" + " " * 7 + "╚" + "═" * 5 + "╝" + " " * 6 + "║",  # 7
        "║" + " " * 33 + "║",  # 8
        "║ " + "◉" + " " * 29 + "◉ " + "║",  # 9 с LED
        "╚" + "═" * 33 + "╝",  # 10
    ]

    def test_neutral_exact(self):
        """Neutral emotion exact frame."""
        head = CozmoHead(deterministic=True)
        head.set_emotion("neutral")
        frame = head.compose()

        for i, (got, expected) in enumerate(zip(frame, self.NEUTRAL_EXACT)):
            assert got == expected, (
                f"Row {i}:\n  got:      {repr(got)}\n"
                f"  expected: {repr(expected)}"
            )

    def test_neutral_dimensions(self):
        """11 строк, 35 символов."""
        head = CozmoHead(deterministic=True)
        head.set_emotion("neutral")
        frame = head.compose()

        assert len(frame) == HEAD_ROWS
        for i, row in enumerate(frame):
            assert len(row) == HEAD_COLS, (
                f"Row {i}: length {len(row)}, expected {HEAD_COLS}"
            )

    def test_neutral_frame_chars(self):
        """Угловые символы рамки правильные."""
        head = CozmoHead(deterministic=True)
        head.set_emotion("neutral")
        frame = head.compose()

        assert frame[0][0] == "╔"
        assert frame[0][34] == "╗"
        assert frame[10][0] == "╚"
        assert frame[10][34] == "╝"
        for r in range(1, 10):
            assert frame[r][0] == "║"
            assert frame[r][34] == "║"
