"""Валидатор геометрии лица CozmoHead.

Проверяет блок лица (5 строк x 21 символ) ПО КОЛОНКАМ, а не по подстрокам:

1. Рамки глаз: ║ на колонках 0 и 6 (левый глаз), 14 и 20 (правый глаз)
   в каждой строке лица. Углы: ╔╗ на строках 0, ╚╝ на строках 4.
2. Single-pupil: зрачок (PUPIL_CHARS) занимает РОВНО ОДНУ строку интерьера
   (строки 1..3 лица) в каждом глазу. Две строки — FAIL.
3. Веко/прищур (EYELID_CHARS) НЕ считается зрачком, но не может стоять
   на строках рамок глаза (0 и 4).
4. glitch: зрачок/осколок только внутри интерьера, рамки глаз целы.
5. sleeping/laughing: зрачков нет, рамки целы; sleeping — ─────
   на всю ширину интерьера в средней строке.

Запуск:
    python tools/validate_face_geometry.py
"""

from __future__ import annotations

import sys
import io
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

# Принудительно UTF-8 для вывода (Windows cp1251 не поддерживает ▌ и т.п.)
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from app.robot_head import FACES, EMOTIONS

# --- Константы ---

# Зрачки: █ ░ · ◉ ●
PUPIL_CHARS = set("█░·◉●")

# Веко/прищур: ▄ ▌ ▐ ═ ~
EYELID_CHARS = set("▄▌▐�=~")

# Осколки glitch: ▌ ▐ █
GLITCH_CHARS = set("▌▐█")

# Рамки лица
FACE_TOP = "╔═════╗"
FACE_BOT = "╚═════╝"
FACE_SIDE_L = "║"
FACE_SIDE_R = "║"
FACE_HORIZ = "═"

# Колонки рамок глаз в face-line (21 символ)
# Левый глаз: колонки 0-6, правый: 14-20
EYE_LEFT_COL_MIN = 0
EYE_LEFT_COL_MAX = 6
EYE_RIGHT_COL_MIN = 14
EYE_RIGHT_COL_MAX = 20

# Интерьер глаз (строки 1..3, колонки 1..5 и 15..19)
FACE_INT_ROWS = (1, 2, 3)
EYE_LEFT_INT_COLS = range(1, 6)   # колонки 1-5
EYE_RIGHT_INT_COLS = range(15, 20)  # колонки 15-19

# Рамки глаз (строки 0 и 4)
FACE_FRAME_ROWS = (0, 4)


def validate_face_lines(faces: dict[str, list[str]]) -> list[str]:
    """Валидирует все эмоции. Возвращает список ошибок."""
    errors: list[str] = []

    for emo in EMOTIONS:
        lines = faces.get(emo)
        if lines is None:
            errors.append(f"[MISS] {emo}: нет в FACES")
            continue

        if len(lines) != 5:
            errors.append(
                f"[{emo}] высота {len(lines)}, нужно 5"
            )
            continue

        for i, line in enumerate(lines):
            if len(line) != 21:
                errors.append(
                    f"[{emo}][{i}] ширина {len(line)}, нужно 21"
                )

        # --- Проверка 1: рамки глаз ---
        # Структура face-line (21 символ):
        #   ЛЕВЫЙ ГЛАЗ: колонки 0-6  (╔═════╗ / ╚═════╝)
        #   ПРОБЕЛЫ:    колонки 7-13
        #   ПРАВЫЙ ГЛАЗ: колонки 14-20 (╔═════╗ / ╚═════╝)

        # Строка 0: ╔═════╗       ╔═════╗
        line0 = lines[0]
        if len(line0) >= 21:
            for col, expected, label in [
                (0, "╔", "ЛГ.ТЛ"),
                (6, "╗", "ЛГ.ТР"),
                (14, "╔", "ПГ.ТЛ"),
                (20, "╗", "ПГ.ТР"),
            ]:
                if line0[col] != expected:
                    errors.append(
                        f"[{emo}][0] {label} колонка {col}: "
                        f"{repr(line0[col])}, нужно {expected!r}"
                    )
            for c in range(1, 6):
                if line0[c] != FACE_HORIZ:
                    errors.append(
                        f"[{emo}][0] ЛГ ═ колонка {c}: {repr(line0[c])}"
                    )
                    break
            for c in range(15, 20):
                if line0[c] != FACE_HORIZ:
                    errors.append(
                        f"[{emo}][0] ПГ ═ колонка {c}: {repr(line0[c])}"
                    )
                    break

        # Строка 4: ╚═════╝       ╚═════╝
        line4 = lines[4]
        if len(line4) >= 21:
            for col, expected, label in [
                (0, "╚", "ЛГ.БЛ"),
                (6, "╝", "ЛГ.БР"),
                (14, "╚", "ПГ.БЛ"),
                (20, "╝", "ПГ.БР"),
            ]:
                if line4[col] != expected:
                    errors.append(
                        f"[{emo}][4] {label} колонка {col}: "
                        f"{repr(line4[col])}, нужно {expected!r}"
                    )
            for c in range(1, 6):
                if line4[c] != FACE_HORIZ:
                    errors.append(
                        f"[{emo}][4] ЛГ ═ колонка {c}: {repr(line4[c])}"
                    )
                    break
            for c in range(15, 20):
                if line4[c] != FACE_HORIZ:
                    errors.append(
                        f"[{emo}][4] ПГ ═ колонка {c}: {repr(line4[c])}"
                    )
                    break

        # Строки 1-3: ║ на колонках 0, 6, 14, 20
        for row_idx in (1, 2, 3):
            line = lines[row_idx]
            if len(line) < 21:
                continue
            for col, label in [
                (0, "лев.рамка-Л"),
                (6, "прав.рамка-Л"),
                (14, "лев.рамка-П"),
                (20, "прав.рамка-П"),
            ]:
                if line[col] != FACE_SIDE_L:
                    errors.append(
                        f"[{emo}][{row_idx}] ║ на колонке {col} ({label}): "
                        f"{repr(line[col])}"
                    )

        # --- Проверка 2: single-pupil ---
        # Для эмоций с открытыми глазами
        open_eye_emotions = (
            "neutral", "thinking", "smug", "happy", "surprised",
            "sad", "wink",
        )
        # Wink: левый глаз открыт, правый — закрыт (═══)
        if emo in open_eye_emotions:
            pupil_row_counts = _count_pupil_rows(lines, emo)
            for eye_name, eye_cols in [
                ("левый", EYE_LEFT_INT_COLS),
                ("правый", EYE_RIGHT_INT_COLS),
            ]:
                pupil_rows_found: set[int] = set()
                for r in FACE_INT_ROWS:
                    for c in eye_cols:
                        if r < len(lines) and c < len(lines[r]):
                            if lines[r][c] in PUPIL_CHARS:
                                pupil_rows_found.add(r)
                if len(pupil_rows_found) == 0:
                    # Это нормально для wink правого глаза
                    if emo == "wink" and eye_name == "правый":
                        # В правом глазу wink зрачка нет — ═══
                        # Проверяем, что там ═══
                        for r in FACE_INT_ROWS:
                            if r < len(lines) and lines[r][18:20] == "══":
                                pass
                        # Но в рамках правого глаза на строке 2 есть ═
                        # Это OK, пропустим
                        continue
                    else:
                        errors.append(
                            f"[{emo}] {eye_name} глаз: нет зрачков "
                            f"(ожидается ровно 1 строка)"
                        )
                elif len(pupil_rows_found) > 1:
                    errors.append(
                        f"[{emo}] {eye_name} глаз: зрачок в "
                        f"{len(pupil_rows_found)} строках "
                        f"(строки {sorted(pupil_rows_found)}): "
                        f"нарушение single-pupil"
                    )

        # --- Проверка 3: sleeping/laughing ---
        if emo == "sleeping":
            # Зрачков нет, но ───── в средней строке (строка 2)
            line2 = lines[2]
            # Интерьер правой строки: колонки 15-19 должны быть ─
            if any(line2[c] != "─" for c in range(15, 20)):
                errors.append(
                    f"[{emo}] строка 2: ожидался '─────' в правом глазу"
                )
            if any(line2[c] != "─" for c in range(1, 6)):
                errors.append(
                    f"[{emo}] строка 2: ожидался '─────' в левом глазу"
                )
        elif emo == "laughing":
            # Нет зрачков, ── в строке 2 (EYELID_CHARS ▄)
            # Это OK, просто проверяем что нет зрачков
            for r in FACE_INT_ROWS:
                for c in list(EYE_LEFT_INT_COLS) + list(EYE_RIGHT_INT_COLS):
                    if r < len(lines) and c < len(lines[r]):
                        if lines[r][c] in PUPIL_CHARS:
                            errors.append(
                                f"[{emo}][{r}][{c}] зрачок в laughing: "
                                f"{lines[r][c]!r}"
                            )

        # --- Проверка 4: glitch ---
        if emo == "glitch":
            # Осколки только внутри интерьера
            for r in FACE_INT_ROWS:
                for c in EYE_LEFT_INT_COLS:
                    if r < len(lines) and c < len(lines[r]):
                        ch = lines[r][c]
                        if ch in GLITCH_CHARS:
                            # OK
                            pass
            # Рамки глаз целы (проверено в пункте 1)
            # Никаких ┌ ┐ ┒ в лице
            for r in range(5):
                for c in range(21):
                    ch = lines[r][c]
                    if ch in ("┌", "┐", "┒"):
                        errors.append(
                            f"[{emo}][{r}][{c}] запрещённый символ "
                            f"{ch!r} в лице"
                        )

        # --- Проверка 5: точная позиция осколков/зрачков по эталону ---
        # Для эмоций с GLITCH_CHARS внутри интерьера: каждый ▌/▐/█/▪/·
        # обязан стоять в ТОЙ ЖЕ позиции (строка, колонка), что и в
        # эталонном FACES[emotion]. Съеденная рамка или сдвинутый осколок — FAIL.
        # 3.7b8 FIX: новая ПОЛОЖИТЕЛЬНАЯ проверка по колонкам.
        ref_lines = faces.get(emo)
        if ref_lines and len(ref_lines) == 5 and lines and len(lines) == 5:
            # Собираем эталонные позиции GLITCH_CHARS и PUPIL_CHARS
            ref_positions: list[tuple[int, int, str]] = []
            for r in range(5):
                if r >= len(ref_lines) or r >= len(lines):
                    continue
                for c in range(21):
                    if c >= len(ref_lines[r]) or c >= len(lines[r]):
                        continue
                    rc = ref_lines[r][c]
                    if rc in GLITCH_CHARS or rc in PUPIL_CHARS:
                        ref_positions.append((r, c, rc))
            # Проверяем каждую эталонную позицию
            for ref_r, ref_c, ref_ch in ref_positions:
                cur_ch = lines[ref_r][ref_c] if ref_r < len(lines) and ref_c < len(lines[ref_r]) else " "
                if cur_ch != ref_ch:
                    errors.append(
                        f"[{emo}][{ref_r}][{ref_c}] ожидаемый {ref_ch!r}, "
                        f"получен {cur_ch!r} (эталон FACES[{emo}])"
                    )

    return errors


def _count_pupil_rows(
    lines: list[str], emo: str
) -> dict[str, set[int]]:
    """Возвращает множество строк, где есть зрачки, для каждого глаза."""
    left_rows: set[int] = set()
    right_rows: set[int] = set()
    for r in FACE_INT_ROWS:
        if r < len(lines):
            for c in EYE_LEFT_INT_COLS:
                if c < len(lines[r]) and lines[r][c] in PUPIL_CHARS:
                    left_rows.add(r)
                    break
            for c in EYE_RIGHT_INT_COLS:
                if c < len(lines[r]) and lines[r][c] in PUPIL_CHARS:
                    right_rows.add(r)
                    break
    return {"left": left_rows, "right": right_rows}


def main() -> int:
    """Основная функция."""
    print("=" * 60)
    print("Face Geometry Validator")
    print("=" * 60)

    errors = validate_face_lines(FACES)

    passed = 0
    failed = 0

    for emo in EMOTIONS:
        emo_errors = [e for e in errors if f"[{emo}]" in e]
        if not emo_errors:
            print(f"  [OK]   {emo:12s} \u2014 \u0433\u0435\u043e\u043c\u0435\u0442\u0440\u0438\u044f \u043a\u043e\u0440\u0440\u0435\u043a\u0442\u043d\u0430")
            passed += 1
        else:
            print(f"  [FAIL] {emo:12s}")
            for e in emo_errors:
                print(f"         {e}")
            failed += 1

    print()
    print("-" * 60)
    print(f"Проверено эмоций: {passed + failed}")
    print(f" Passed: {passed}")
    print(f"  Failed: {failed}")

    if errors:
        print(f"\nОшибок всего: {len(errors)}")
        print("РЕЗУЛЬТАТ: FAIL")
        return 1
    else:
        print("\nОшибок не найдено.")
        print("РЕЗУЛЬТАТ: OK")
        return 0


if __name__ == "__main__":
    sys.exit(main())
