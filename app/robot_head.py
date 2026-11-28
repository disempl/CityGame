"""CozmoHead -- ASCII-golova robota dlya terminalnogo renderinga.

Karkas 35x11 simvolov. 4 LED po ugolam, zona lica 21x5.
Idle-sloI: dyhanie, morganie, puls LED, saccady.
Emocii: neutral, thinking, caught, laughing, sleeping, glitch,
        smug, happy, surprised, sad, wink.

compose() NE prinimaet i NE chitaet is_fake, should_lie, pending_answer.
Emociya vystavlyaetsya TOTALNO cherez set_emotion().

3.7a4: FACES literal, compose_static from litarals.
3.7b: emocii smug, happy, surprised, sad, wink.
3.7a5: DVE SISTEMY ZRAЧKOV ISPRAVLENY:
    - zraчok beretsya IZ litarala lica (naprimer "██" dlya neutral);
    - saccada zadayet smeshchenie (dx, dy) i sdvigayet zraчok na (dx, dy);
    - zraчok clampitsya k interieru glaza (nikogda ne vikhodit na stroki
      ramki 3/7 golovy i na bokovye kolonki glaz);
    - marker 'o' UDALEN kak otdeal'nyy zraчok; 'o' dopustim tol'ko esli
      chast' litarala lica (seychas ne chast');
    - determinirivannyy rezhim: saccade=(0,0), blink=open, breath y_off=0.
"""

from __future__ import annotations

import random
from typing import List, Tuple, Optional

from pygame import Color


# ---------------------------------------------------------------------------
# Konstanty
# ---------------------------------------------------------------------------

HEAD_COLS = 35
HEAD_ROWS = 11

FACE_ZONE_ROWS = 5
FACE_BASE_ABS_ROW = 3
FACE_ABS_COL = 7

EMOTIONS = ("neutral", "thinking", "caught", "laughing", "sleeping",
            "glitch", "smug", "happy", "surprised", "sad", "wink")

BREATH_CYCLE = 3.0
BLINK_MIN = 3.0
BLINK_MAX = 4.0
BLINK_DUR = 0.12
PULSE_CYCLE = 2.0

EYE_INTERIOR_ROW_MIN = 1
EYE_INTERIOR_ROW_MAX = 3
EYE_LEFT_INT_COL_MIN = 1
EYE_LEFT_INT_COL_MAX = 5
EYE_RIGHT_INT_COL_MIN = 15
EYE_RIGHT_INT_COL_MAX = 19

LED_ROW_INDICES = (1, 9)
LED_COL_INDICES = (2, 32)

SACCADE_MIN = 2.0
SACCADE_MAX = 5.0
SACCADE_HOLD_MIN = 0.3
SACCADE_HOLD_MAX = 0.6


PUPIL_BBOX: dict[str, dict[str, Optional[Tuple[int, int, int, int]]]] = {
    "neutral": {
        "left":  (2, 3, 3, 5),    # fr=2, col=3-4
        "right": (2, 3, 17, 19),  # fr=2, col=17-18
    },
    "thinking": {
        "left":  (1, 2, 3, 5),    # fr=1, col=3-4
        "right": (1, 2, 17, 19),  # fr=1, col=17-18
    },
    "caught": {
        "left":  (2, 3, 3, 4),    # fr=2, col=3
        "right": (2, 3, 17, 18),  # fr=2, col=17
    },
    "laughing": {
        "left":  (2, 3, 3, 6),    # fr=2, col=3-5
        "right": (2, 3, 17, 20),  # fr=2, col=17-19
    },
    "sleeping": {
        "left":  None,
        "right": None,
    },
    "glitch": {
        "left":  None,
        "right": None,
    },
    "smug": {
        "left":  (1, 2, 3, 5),    # fr=1, col=3-4
        "right": (1, 2, 17, 19),  # fr=1, col=17-18
    },
    "happy": {
        "left":  (1, 2, 3, 5),    # fr=1, col=3-4
        "right": (1, 2, 17, 19),  # fr=1, col=17-18
    },
    "surprised": {
        "left":  (2, 3, 3, 5),    # fr=2, col=3-4
        "right": (2, 3, 17, 19),  # fr=2, col=17-18
    },
    "sad": {
        "left":  (3, 4, 3, 5),    # fr=3, col=3-4
        "right": (3, 4, 17, 19),  # fr=3, col=17-18
    },
    "wink": {
        "left":  (2, 3, 3, 5),    # fr=2, col=3-4
        "right": (2, 3, 17, 20),  # fr=2, col=17-19
    },
}


FACES: dict[str, List[str]] = {
    "neutral": [
        '╔═════╗       ╔═════╗',
        '║     ║       ║     ║',
        '║  ██ ║       ║  ██ ║',
        '║     ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
    "thinking": [
        '╔═════╗       ╔═════╗',
        '║  ██ ║       ║  ██ ║',  # зрачки в верхней строке интерьера (fr=1)
        '║     ║       ║     ║',  # пустая средняя строка
        '║     ║       ║     ║',  # пустая нижняя строка
        '╚═════╝       ╚═════╝',
    ],
    "caught": [
        '╔═════╗       ╔═════╗',
        '║     ║       ║     ║',
        '║  ·  ║       ║   · ║',
        '║     ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
    "laughing": [
        '╔═════╗       ╔═════╗',
        '║     ║       ║     ║',
        '║  ▄▄▄║       ║  ▄▄▄║',
        '║     ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
    "sleeping": [
        '╔═════╗       ╔═════╗',
        '║     ║       ║     ║',
        '║─────║       ║─────║',
        '║     ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
    "glitch": [
        '╔═════╗       ╔═════╗',
        '║     ║       ║   ▐ ║',
        '║▌ █  ║       ║ ██  ║',
        '║  ▐  ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
    "smug": [
        '╔═════╗       ╔═════╗',
        '║  ██ ║       ║  ██ ║',  # зрачки в одном ряду (spec: ровно 1 строка)
        '║  ▄▄ ║       ║  ▄▄ ║',  # полузакрытый глаз (отличие от neutral)
        '║     ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
    "happy": [
        '╔═════╗       ╔═════╗',
        '║  ██ ║       ║  ██ ║',
        '║     ║       ║     ║',
        '║     ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
    "surprised": [
        '╔═════╗       ╔═════╗',
        '║     ║       ║     ║',
        '║  ░░ ║       ║  ░░ ║',
        '║     ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
    "sad": [
        '╔═════╗       ╔═════╗',
        '║     ║       ║     ║',
        '║     ║       ║     ║',
        '║  ██ ║       ║  ██ ║',
        '╚═════╝       ╚═════╝',
    ],
    "wink": [
        '╔═════╗       ╔═════╗',
        '║     ║       ║     ║',
        '║  ██ ║       ║  ═══║',
        '║     ║       ║     ║',
        '╚═════╝       ╚═════╝',
    ],
}


# Proverka: kazhdaya stroka rovno 21 simvol
for _emo, _lines in FACES.items():
    assert len(_lines) == 5, f"FACES[{_emo}]: {len(_lines)} rows"
    for _i, _line in enumerate(_lines):
        assert len(_line) == 21, (
            f"FACES[{_emo}][{_i}]: {len(_line)}, nuzhno 21"
        )


# ---------------------------------------------------------------------------
# Mrganie -- NE risuem 'o' kak marker zrachka
# open = None -> ne zamenyaem glaza (zrachki ostayutsya iz FACES literal)
# ---------------------------------------------------------------------------

_BLINK_OVERRIDE: dict[str, Optional[Tuple[str, str]]] = {
    "open":     None,
    "half":     ("~", "~"),
    "closed":   ("=", "="),
}


_FRAME_LINES: List[str] = [
    chr(0x2554) + chr(0x2550) * 33 + chr(0x2557),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x2551) + " " * 33 + chr(0x2551),
    chr(0x255a) + chr(0x2550) * 33 + chr(0x255d),
]


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _clamp(value: int, lo: int, hi: int) -> int:
    return max(lo, min(value, hi))


# ---------------------------------------------------------------------------
# Class
# ---------------------------------------------------------------------------


class CozmoHead:
    """ASCII-golova robota 35x11 simvolov."""

    FIXED_EMOTIONS = {"glitch", "offline", "poweroff"}
    ACTIVE_EMOTIONS = {"thinking", "caught", "laughing", "sad"}

    def __init__(
        self,
        rng: random.Random | None = None,
        deterministic: bool = False,
    ) -> None:
        self._rng = rng or random.Random(42)
        self._deterministic = deterministic
        self._emotion: str = "neutral"
        self._emotion_hold: float = 0.0
        self._emotion_timer: float = 0.0
        self._breath_t: float = 0.0
        self._blink_cycle: float = self._rng.uniform(3.0, 4.0)
        self._blink_t: float = 0.0
        self._blink_state: str = "open"
        self._blink_active_t: float = 0.0
        self._pulse_t: float = 0.0
        self._led_level: int = 1
        self._face_y_off: int = 0
        self._saccade_dx: int = 0
        self._saccade_dy: int = 0
        self._saccade_t: float = 0.0
        self._saccade_cycle: float = self._rng.uniform(2.0, 5.0)
        self._saccade_active: bool = False
        self._saccade_active_t: float = 0.0
        self._saccade_hold: float = self._rng.uniform(0.3, 0.6)
        # B3: sleeping levitation and glitch (live mode only)
        self._sleep_t: float = 0.0
        self._sleep_y_off: int = 0
        self._glitch_t: float = 0.0
        self._glitch_active: bool = False
        self._glitch_chars: list[tuple[int, int, str, str]] = []  # (row, col, orig_char, glitch_char)

    def set_emotion(self, name: str, hold: float = 1.5) -> None:
        if name not in EMOTIONS:
            raise ValueError(f"Neizvestnaya emociya: {name}. Dostupno: {EMOTIONS}")
        self._emotion = name
        self._emotion_hold = hold
        self._emotion_timer = hold if hold > 0 else float('inf')
        self._saccade_dx = 0
        self._saccade_dy = 0
        self._saccade_t = 0.0

    @property
    def emotion(self) -> str:
        return self._emotion

    @property
    def deterministic(self) -> bool:
        return self._deterministic

    @property
    def led_level(self) -> int:
        return self._led_level

    def update(self, dt: float) -> None:
        if self._deterministic:
            self._face_y_off = 0
            self._blink_state = "open"
            self._pulse_t = 0.0
            self._saccade_dx = 0
            self._saccade_dy = 0
            self._saccade_t = 0.0
            # B3: reset sleeping state in deterministic mode
            self._sleep_t = 0.0
            self._sleep_y_off = 0
            self._glitch_t = 0.0
            self._glitch_active = False
            self._glitch_chars = []
            # Sleeping in deterministic: closed eyes, no levitation
            if self._emotion == "sleeping":
                self._blink_state = "closed"
            return

        # 1. Таймер эмоции
        if self._emotion_timer > 0 and self._emotion_timer != float('inf'):
            self._emotion_timer -= dt
            if self._emotion_timer <= 0 and self._emotion != "neutral":
                self._emotion = "neutral"
                self._emotion_hold = 0.0
                self._emotion_timer = 0.0
                # Сброс к чистому нейтральному состоянию (как в детерминированном)
                self._breath_t = 0.0
                self._pulse_t = 0.0
                self._blink_t = 0.0
                self._blink_state = "open"
                self._blink_cycle = self._rng.uniform(3.0, 4.0)
                self._blink_active_t = 0.0

        # 2. Фиксированные эмоции: idle выключен
        if self._emotion in self.FIXED_EMOTIONS:
            self._blink_state = "open"
            self._saccade_dx = 0
            self._saccade_dy = 0
            return

        # 2.5 B3: sleeping - левитация и глюки (только в live-режиме)
        if self._emotion == "sleeping":
            self._blink_state = "closed"
            self._saccade_dx = 0
            self._saccade_dy = 0
            # Левитация: медленная синусоида ±1 клетка
            import math
            self._sleep_t += dt
            # Синусоида с периодом ~4 секунды, амплитуда ±1
            self._sleep_y_off = int(round(math.sin(self._sleep_t * math.pi / 2.0)))
            # Глюк-эффекты: редкая подмена символов
            self._glitch_t += dt
            if self._glitch_t > 0.3:  # Каждые 0.3 сек
                self._glitch_t = 0.0
                # 20% шанс глюка
                if self._rng.random() < 0.2:
                    self._glitch_active = True
                    # Выбираем случайную позицию для подмены
                    glitch_row = self._rng.randint(1, 9)
                    glitch_col = self._rng.randint(1, 33)
                    glitch_char = self._rng.choice(["▌", "▐", "░", "▒", "▓"])
                    self._glitch_chars = [(glitch_row, glitch_col, " ", glitch_char)]
                else:
                    self._glitch_active = False
                    self._glitch_chars = []
            # Применяем y_off к face_y_off для левитации
            self._face_y_off = self._sleep_y_off
            return

        # 3. Дыхание
        self._breath_t = (self._breath_t + dt) % BREATH_CYCLE
        breath_phase = self._breath_t / BREATH_CYCLE
        breath_idx = int(breath_phase * 4) % 4
        self._face_y_off = [0, 1, 2, 1][breath_idx]

        # 4. Моргание (каждые 3.0-4.0 сек на 0.12 сек)
        if self._blink_state == "open":
            self._blink_t += dt
            if self._blink_t >= self._blink_cycle:
                self._blink_state = "closed"
                self._blink_active_t = 0.0
        elif self._blink_state == "closed":
            self._blink_active_t += dt
            if self._blink_active_t >= 0.12:
                self._blink_state = "open"
                self._blink_t = 0.0
                self._blink_cycle = self._rng.uniform(3.0, 4.0)
                self._blink_active_t = 0.0

        # 5. Пульс LED
        self._pulse_t = (self._pulse_t + dt) % PULSE_CYCLE

        # 6. Саккада: НЕ накладываем во время ACTIVE_EMOTIONS
        if self._emotion in self.ACTIVE_EMOTIONS:
            self._saccade_dx = 0
            self._saccade_dy = 0
            self._saccade_active = False
            self._saccade_active_t = 0.0
            # Продолжаем отсчёт таймера, чтобы сразу после выхода из эмоции могла случиться саккада
            self._saccade_t += dt
        else:
            if self._saccade_active:
                self._saccade_active_t += dt
                if self._saccade_active_t >= self._saccade_hold:
                    self._saccade_active = False
                    self._saccade_dx = 0
                    self._saccade_dy = 0
                    self._saccade_t = 0.0
                    self._saccade_cycle = self._rng.uniform(2.0, 5.0)
                    self._saccade_hold = self._rng.uniform(0.3, 0.6)
            else:
                self._saccade_t += dt
                if self._saccade_t >= self._saccade_cycle:
                    self._saccade_active = True
                    self._saccade_active_t = 0.0
                    direction = self._rng.choice(["left", "right", "up", "down"])
                    if direction == "left":
                        self._saccade_dx, self._saccade_dy = -1, 0
                    elif direction == "right":
                        self._saccade_dx, self._saccade_dy = 1, 0
                    elif direction == "up":
                        self._saccade_dx, self._saccade_dy = 0, -1
                    else:
                        self._saccade_dx, self._saccade_dy = 0, 1

    @staticmethod
    def led_color(level: int) -> Color:
        if level <= 3:
            return Color(70, 255, 120)
        if level <= 7:
            return Color(255, 220, 0)
        return Color(255, 50, 50)

    def _clamp_pupil_col(
        self, min_col: int, max_col: int, dx: int, eye: str
    ) -> tuple[int, int]:
        if eye == "left":
            lo, hi = EYE_LEFT_INT_COL_MIN, EYE_LEFT_INT_COL_MAX
        else:
            lo, hi = EYE_RIGHT_INT_COL_MIN, EYE_RIGHT_INT_COL_MAX
        w = max_col - min_col
        new_min = min_col + dx
        new_max = new_min + w
        if new_min < lo:
            new_min = lo
            new_max = new_min + w
        if new_max > hi:
            new_max = hi
            new_min = new_max - w
        return new_min, new_max

    def _clamp_pupil_row(
        self, min_row: int, max_row: int, dy: int
    ) -> tuple[int, int]:
        h = max_row - min_row
        new_min = min_row + dy
        new_max = new_min + h
        if new_min < EYE_INTERIOR_ROW_MIN:
            new_min = EYE_INTERIOR_ROW_MIN
            new_max = new_min + h
        if new_max > EYE_INTERIOR_ROW_MAX:
            new_max = EYE_INTERIOR_ROW_MAX
            new_min = new_max - h
        return new_min, new_max

    def _apply_saccade(
        self,
        face_lines: List[List[str]],
        emotion: str,
    ) -> List[List[str]]:
        dx = self._saccade_dx
        dy = self._saccade_dy
        for eye in ("left", "right"):
            bbox = PUPIL_BBOX.get(emotion, {}).get(eye)
            if bbox is None:
                continue
            fr_start, fr_end, col_start, col_end = bbox
            height = fr_end - fr_start
            width = col_end - col_start
            pupil_chars: List[List[str]] = []
            for r in range(fr_start, fr_end):
                row_chars = list(face_lines[r][col_start:col_end])
                pupil_chars.append(row_chars)
            for r in range(fr_start, fr_end):
                for c in range(col_start, col_end):
                    face_lines[r][c] = " "
            new_col_start, new_col_end = self._clamp_pupil_col(
                col_start, col_end, dx, eye
            )
            new_row_start, new_row_end = self._clamp_pupil_row(
                fr_start, fr_end, dy
            )
            for dr, row_chars in enumerate(pupil_chars):
                r = new_row_start + dr
                if r < 0 or r >= HEAD_ROWS:
                    continue
                for dc, ch in enumerate(row_chars):
                    c = new_col_start + dc
                    if c < 0 or c >= HEAD_COLS:
                        continue
                    face_lines[r][c] = ch
        return face_lines

    def compose_static(self, emotion: str | None = None) -> List[str]:
        emo = emotion or self._emotion
        face_lines_str = FACES[emo]
        y_off = 0
        result: List[str] = []
        for r in range(HEAD_ROWS):
            row = list(_FRAME_LINES[r])
            if r == 0:
                row[0] = chr(0x2554)
                row[34] = chr(0x2557)
            elif r == 10:
                row[0] = chr(0x255a)
                row[34] = chr(0x255d)
            else:
                row[0] = chr(0x2551)
                row[34] = chr(0x2551)
            if r in LED_ROW_INDICES:
                row[LED_COL_INDICES[0]] = chr(0x25c9)
                row[LED_COL_INDICES[1]] = chr(0x25c9)
            face_start = FACE_BASE_ABS_ROW + y_off
            face_end = face_start + FACE_ZONE_ROWS
            if face_start <= r < face_end:
                fr = r - face_start
                face_line = face_lines_str[fr]
                for c2, ch in enumerate(face_line):
                    row[FACE_ABS_COL + c2] = ch
            result.append("".join(row))
        return result

    def compose(self) -> List[str]:
        face_key = self._emotion
        face_lines_str = FACES[face_key]
        y_off = self._face_y_off
        face_lines: List[List[str]] = [list(line) for line in face_lines_str]
        if self._blink_state in _BLINK_OVERRIDE:
            blink_chars = _BLINK_OVERRIDE[self._blink_state]
            if blink_chars is not None:
                le, re_ = blink_chars
                bbox = PUPIL_BBOX.get(face_key, {})
                left_bbox = bbox.get("left")
                if left_bbox:
                    fr_start, fr_end, col_start, col_end = left_bbox
                    for fr in range(fr_start, fr_end):
                        for col in range(col_start, col_end):
                            face_lines[fr][col] = le[0]
                right_bbox = bbox.get("right")
                if right_bbox:
                    fr_start, fr_end, col_start, col_end = right_bbox
                    for fr in range(fr_start, fr_end):
                        for col in range(col_start, col_end):
                            face_lines[fr][col] = re_[0]
        if self._saccade_dx != 0 or self._saccade_dy != 0:
            face_lines = self._apply_saccade(face_lines, face_key)
        pulse_on = (self._pulse_t / PULSE_CYCLE) < 0.5
        led_char = chr(0x25c9) if pulse_on else chr(0x25cb)
        result: List[str] = []
        for r in range(HEAD_ROWS):
            row = list(_FRAME_LINES[r])
            if r == 0:
                row[0] = chr(0x2554)
                row[34] = chr(0x2557)
            elif r == 10:
                row[0] = chr(0x255a)
                row[34] = chr(0x255d)
            else:
                row[0] = chr(0x2551)
                row[34] = chr(0x2551)
            if r in LED_ROW_INDICES:
                row[LED_COL_INDICES[0]] = led_char
                row[LED_COL_INDICES[1]] = led_char
            face_start = FACE_BASE_ABS_ROW + y_off
            face_end = face_start + FACE_ZONE_ROWS
            if face_start <= r < face_end:
                fr = r - face_start
                face_line = "".join(face_lines[fr])
                for c2, ch in enumerate(face_line):
                    col = FACE_ABS_COL + c2
                    if col < 0 or col >= HEAD_COLS:
                        raise ValueError(
                            f"Popytka zapisat' litso za predely golovy: "
                            f"row={r}, col={col}"
                        )
                    row[col] = ch
            # B3: Применяем глюк-символы для sleeping (live-режим)
            if self._glitch_active and self._glitch_chars:
                for glitch_row, glitch_col, orig_char, glitch_char in self._glitch_chars:
                    if r == glitch_row and 0 <= glitch_col < HEAD_COLS:
                        row[glitch_col] = glitch_char
            result.append("".join(row))
        return result

    def compose_styled(
        self,
        force_pulse: bool | None = None,
    ) -> List[List[Tuple[str, Color]]]:
        if force_pulse is True:
            pulse_on = False
        elif force_pulse is False:
            pulse_on = True
        else:
            pulse_on = (self._pulse_t / PULSE_CYCLE) < 0.5
        led_char = chr(0x25c9) if pulse_on else chr(0x25cb)
        led_fg = Color(*self.led_color(self._led_level))
        dim_fg = Color(40, 40, 40)
        face_fg = Color(70, 255, 120)
        face_key = self._emotion
        face_lines_str = FACES[face_key]
        blink_chars = None
        if self._blink_state in _BLINK_OVERRIDE:
            blink_chars = _BLINK_OVERRIDE[self._blink_state]
        y_off = self._face_y_off
        result: List[List[Tuple[str, Color]]] = []
        for r in range(HEAD_ROWS):
            cell_fg: List[Color | None] = [face_fg] * HEAD_COLS
            cell_ch: List[str] = list(_FRAME_LINES[r])
            if r == 0:
                cell_ch[0] = chr(0x2554)
                cell_ch[34] = chr(0x2557)
            elif r == 10:
                cell_ch[0] = chr(0x255a)
                cell_ch[34] = chr(0x255d)
            else:
                cell_ch[0] = chr(0x2551)
                cell_ch[34] = chr(0x2551)
            if r in LED_ROW_INDICES:
                cell_ch[LED_COL_INDICES[0]] = led_char
                cell_ch[LED_COL_INDICES[1]] = led_char
                cell_fg[LED_COL_INDICES[0]] = (
                    led_fg if led_char == chr(0x25c9) else dim_fg)
                cell_fg[LED_COL_INDICES[1]] = (
                    led_fg if led_char == chr(0x25c9) else dim_fg)
            face_start = FACE_BASE_ABS_ROW + y_off
            face_end = face_start + FACE_ZONE_ROWS
            if face_start <= r < face_end:
                fr = r - face_start
                face_line = list(face_lines_str[fr])
                if blink_chars is not None:
                    le, re_ = blink_chars
                    if fr == 0 or fr == 2:
                        face_line[2] = le
                        face_line[18] = re_
                for c2, ch in enumerate(face_line):
                    col = FACE_ABS_COL + c2
                    cell_ch[col] = ch
            # B3: Применяем глюк-символы для sleeping (live-режим)
            if self._glitch_active and self._glitch_chars:
                for glitch_row, glitch_col, orig_char, glitch_char in self._glitch_chars:
                    if r == glitch_row and 0 <= glitch_col < HEAD_COLS:
                        cell_ch[glitch_col] = glitch_char
            segments: List[Tuple[str, Color]] = []
            text_buf = ""
            prev_fg: Color | None = None
            for c in range(HEAD_COLS):
                ch = cell_ch[c]
                fg = cell_fg[c]
                if fg != prev_fg:
                    if text_buf:
                        segments.append((text_buf, prev_fg))
                    text_buf = ch
                    prev_fg = fg
                else:
                    text_buf += ch
            if text_buf:
                segments.append((text_buf, prev_fg))
            result.append(segments)
        return result

    @property
    def blink_state(self) -> str:
        return self._blink_state

    @property
    def face_y_off(self) -> int:
        return self._face_y_off

    @property
    def saccade_dx(self) -> int:
        return self._saccade_dx

    @property
    def saccade_dy(self) -> int:
        return self._saccade_dy

    def set_led_level(self, level: int) -> None:
        self._led_level = max(1, min(10, level))
