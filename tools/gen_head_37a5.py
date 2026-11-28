#!/usr/bin/env python
"""Generate robot_head.py — zero Unicode literals, zero backslash escapes."""

import os

# All special chars via chr()
T  = chr(0x2554)  # ╔
B  = chr(0x255a)  # ╚
L  = chr(0x2551)  # ║
H  = chr(0x2550)  # ═
R  = chr(0x2557)  # ╗
U  = chr(0x255d)  # ╝
BL = chr(0x2588)  # █
BD = chr(0x2584)  # ▄
BS = chr(0x2500)  # ─
C1 = chr(0x250c)  # ┌
C2 = chr(0x2591)  # ░
C3 = chr(0x2512)  # ┒
DOT = chr(0x00b7)  # ·
NL = chr(10)  # newline
SP = chr(32)  # space

def eye_top():
    return T + H*5 + R + SP*7 + T + H*5 + R

def eye_bot():
    return B + H*5 + U + SP*7 + B + H*5 + U

def eye_mid():
    return L + SP*5 + L + SP*7 + L + SP*5 + L

def eye_row(left, right):
    """L + left(5) + L + 7sp + L + right(5) + L"""
    ll = left.ljust(5)[:5]
    rl = right.ljust(5)[:5]
    return L + ll + L + SP*7 + L + rl + L

def mk_face(center_rows):
    """Build a face from center row content.
    center_rows is a list of (left_content, right_content) tuples."""
    return [
        eye_top(),
        eye_mid(),
        eye_row(*center_rows[0]) if len(center_rows) > 0 else eye_mid(),
        eye_row(*center_rows[1]) if len(center_rows) > 1 else eye_mid(),
        eye_bot(),
    ]

# Build FACES dict
FACES = {
    "neutral":     mk_face([("  " + BL*2 + " ", "  " + BL*2 + " ")]),
    "thinking":    mk_face([("  " + BL*2 + " ", "  " + BL*2 + " "),
                            ("  " + BL*2 + " ", "  " + BL*2 + " ")]),
    "caught":      mk_face([("  " + DOT + "  ", "   " + DOT + " ")]),
    "laughing":    mk_face([("  " + BD*5 + " ", "  " + BD*5 + " ")]),
    "sleeping":    mk_face([("  " + BS*5 + " ", "  " + BS*5 + " ")]),
    "glitch":      [
        eye_top(),
        eye_row("     ", "   " + C3 + " "),
        eye_row(C1 + BL + "   ", " " + C2*2 + "   "),
        eye_row("  " + C3 + "  ", "     "),
        eye_bot(),
    ],
    "smug":        mk_face([("  " + BL*2 + " ", "  " + BL*2 + " ")]),
    "happy":       mk_face([("  " + BL*2 + " ", "  " + BL*2 + " "),
                            ("  " + BL*2 + " ", "  " + BL*2 + " ")]),
    "surprised":   mk_face([("  " + C2*2 + "  ", "  " + C2*2 + "  ")]),
    "sad":         mk_face([("  " + BL*2 + " ", "  " + BL*2 + " ")]),
    "wink":        mk_face([("  " + BL*2 + " ", "  " + H*3 + " ")]),
}

# Verify
for name, lines in FACES.items():
    assert len(lines) == 5, f"{name}: {len(lines)} rows"
    for i, line in enumerate(lines):
        assert len(line) == 21, f"{name}[{i}]: {len(line)} chars (need 21): {repr(line)}"

# ========= Build the Python source file =========

# Escape function for Python string literals
def py_escape(s):
    """Convert string to Python string literal using repr, but ensure UTF-8."""
    return repr(s)

# PUPIL_BBOX (hardcoded, no Unicode needed)
PUPIL_BBOX = '''\
PUPIL_BBOX: dict[str, dict[str, Optional[Tuple[int, int, int, int]]]] = {
    "neutral": {
        "left":  (2, 3, 2, 4),    # pupil bl at fr=2, col=2-3
        "right": (2, 3, 18, 20),  # pupil bl at fr=2, col=18-19
    },
    "thinking": {
        "left":  (1, 2, 2, 4),    # pupil bl at fr=1, col=2-3
        "right": (1, 2, 18, 20),  # pupil bl at fr=1, col=18-19
    },
    "caught": {
        "left":  (2, 3, 2, 3),    # dot at fr=2, col=2
        "right": (2, 3, 18, 19),  # dot at fr=2, col=18
    },
    "laughing": {
        "left":  None,
        "right": None,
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
        "left":  (2, 3, 2, 4),    # pupil bl at fr=2, col=2-3
        "right": (2, 3, 18, 20),  # pupil bl at fr=2, col=18-19
    },
    "happy": {
        "left":  (1, 2, 2, 4),    # pupil bl at fr=1, col=2-3
        "right": (1, 2, 18, 20),  # pupil bl at fr=1, col=18-19
    },
    "surprised": {
        "left":  (3, 4, 2, 4),    # gray at fr=3, col=2-3
        "right": (3, 4, 18, 20),  # gray at fr=3, col=18-19
    },
    "sad": {
        "left":  (3, 4, 2, 4),    # pupil bl at fr=3, col=2-3
        "right": (3, 4, 18, 20),  # pupil bl at fr=3, col=18-19
    },
    "wink": {
        "left":  (2, 3, 2, 4),    # pupil bl at fr=2, col=2-3
        "right": (2, 3, 18, 21),  # eq at fr=2, col=18-20
    },
}
'''

# FACES dict using repr()
FACES_SRC = "FACES: dict[str, List[str]] = {" + NL
for name in ("neutral", "thinking", "caught", "laughing", "sleeping",
             "glitch", "smug", "happy", "surprised", "sad", "wink"):
    FACES_SRC += f'    "{name}": [' + NL
    for line in FACES[name]:
        FACES_SRC += f"        {py_escape(line)}," + NL
    FACES_SRC += "    ]," + NL
FACES_SRC += "}" + NL

# FRAME_LINES using chr()
FRAME_SRC = '''\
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
'''

# Full source code
# Uses chr() everywhere to avoid backslash issues

SRC = f'''\"\"\"CozmoHead -- ASCII-golova robota dlya terminalnogo renderinga.

Karkas 35x11 simvolov. 4 LED po ugolam, zona lica 21x5.
Idle-sloI: dyhanie, morganie, puls LED, saccady.
Emocii: neutral, thinking, caught, laughing, sleeping, glitch,
        smug, happy, surprised, sad, wink.

compose() NE prinimaet i NE chitaet is_fake, should_lie, pending_answer.
Emociya vystavlyaetsya TOTALNO cherez set_emotion().

3.7a4: FACES literal, compose_static from litarals.
3.7b: emocii smug, happy, surprised, sad, wink.
3.7a5: DVE SISTEMY ZRAЧKOV ISPRAVLENY:
    - zraчok beretsya IZ litarala lica (naprimer "{BL}{BL}" dlya neutral);
    - saccada zadayet smeshchenie (dx, dy) i sdvigayet zraчok na (dx, dy);
    - zraчok clampitsya k interieru glaza (nikogda ne vikhodit na stroki
      ramki 3/7 golovy i na bokovye kolonki glaz);
    - marker 'o' UDALEN kak otdeal'nyy zraчok; 'o' dopustim tol'ko esli
      chast' litarala lica (seychas ne chast');
    - determinirivannyy rezhim: saccade=(0,0), blink=open, breath y_off=0.
\"\"\"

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
BLINK_MAX = 6.0
BLINK_DUR = 0.5
PULSE_CYCLE = 2.0

EYE_INTERIOR_ROW_MIN = 1
EYE_INTERIOR_ROW_MAX = 3
EYE_LEFT_INT_COL_MIN = 1
EYE_LEFT_INT_COL_MAX = 5
EYE_RIGHT_INT_COL_MIN = 15
EYE_RIGHT_INT_COL_MAX = 19

LED_ROW_INDICES = (1, 9)
LED_COL_INDICES = (2, 32)

SACCADE_INTERVAL = 2.0


{PUPIL_BBOX}

{FACES_SRC}

# Proverka: kazhdaya stroka rovno 21 simvol
for _emo, _lines in FACES.items():
    assert len(_lines) == 5, f"FACES[{{_emo}}]: {{len(_lines)}} rows"
    for _i, _line in enumerate(_lines):
        assert len(_line) == 21, (
            f"FACES[{{_emo}}][{{_i}}]: {{len(_line)}}, nuzhno 21"
        )


# ---------------------------------------------------------------------------
# Mrganie -- NE risuem 'o' kak marker zrachka
# open = None -> ne zamenyaem glaza (zrachki ostayutsya iz FACES literal)
# ---------------------------------------------------------------------------

_BLINK_OVERRIDE: dict[str, Optional[Tuple[str, str]]] = {{
    "open":     None,
    "half":     ("~", "~"),
    "closed":   ("=", "="),
}}


{FRAME_SRC}

# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _clamp(value: int, lo: int, hi: int) -> int:
    return max(lo, min(value, hi))


# ---------------------------------------------------------------------------
# Class
# ---------------------------------------------------------------------------


class CozmoHead:
    """ASCII-golova robota 35x11 simvolov.\"\"\"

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
        self._blink_cycle: float = self._rng.uniform(BLINK_MIN, BLINK_MAX)
        self._blink_t: float = 0.0
        self._blink_state: str = "open"
        self._pulse_t: float = 0.0
        self._led_level: int = 1
        self._face_y_off: int = 0
        self._saccade_dx: int = 0
        self._saccade_dy: int = 0
        self._saccade_t: float = 0.0

    def set_emotion(self, name: str, hold: float = 1.5) -> None:
        if name not in EMOTIONS:
            raise ValueError(f"Neizvestnaya emociya: {{name}}. Dostupno: {{EMOTIONS}}")
        self._emotion = name
        self._emotion_hold = hold
        self._emotion_timer = hold

    @property
    def emotion(self) -> str:
        return self._emotion

    @property
    def led_level(self) -> int:
        return self._led_level

    def update(self, dt: float) -> None:
        if self._emotion_timer > 0:
            self._emotion_timer -= dt
        if self._deterministic:
            self._face_y_off = 0
            self._blink_state = "open"
            self._pulse_t = 0.0
            self._saccade_dx = 0
            self._saccade_dy = 0
            self._saccade_t = 0.0
            return
        self._breath_t = (self._breath_t + dt) % BREATH_CYCLE
        breath_phase = self._breath_t / BREATH_CYCLE
        breath_idx = int(breath_phase * 4) % 4
        self._face_y_off = [0, 1, 2, 1][breath_idx]
        self._blink_t += dt
        if self._blink_t >= self._blink_cycle:
            self._blink_t = 0.0
            self._blink_cycle = self._rng.uniform(BLINK_MIN, BLINK_MAX)
            self._blink_state = "open"
            return
        blink_phase = (self._blink_t / BLINK_DUR
                       if self._blink_t < BLINK_DUR else 1.0)
        if blink_phase < 0.25:
            self._blink_state = "half"
        elif blink_phase < 0.5:
            self._blink_state = "closed"
        elif blink_phase < 0.75:
            self._blink_state = "half"
        else:
            self._blink_state = "open"
        self._pulse_t = (self._pulse_t + dt) % PULSE_CYCLE
        self._saccade_t += dt
        if self._saccade_t >= SACCADE_INTERVAL:
            self._saccade_t = 0.0
            self._saccade_dx = self._rng.choice([-1, 0, 1])
            self._saccade_dy = self._rng.choice([-1, 0, 1])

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
            bbox = PUPIL_BBOX.get(emotion, {{}}).get(eye)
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
                for fr in (0, 2):
                    if 0 <= fr < len(face_lines):
                        face_lines[fr][2] = le
                        face_lines[fr][18] = re_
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
                            f"row={{r}}, col={{col}}"
                        )
                    row[col] = ch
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
'''

# Write the file
output = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "app", "robot_head.py"
)
with open(output, "w", encoding="utf-8") as f:
    f.write(SRC)

print(f"Written {output}")

# Quick verify
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if "app.robot_head" in sys.modules:
    del sys.modules["app.robot_head"]
if "app" in sys.modules:
    del sys.modules["app"]

from app.robot_head import FACES, HEAD_ROWS, HEAD_COLS, CozmoHead
print(f"HEAD_ROWS={HEAD_ROWS}, HEAD_COLS={HEAD_COLS}")
for name, lines in FACES.items():
    assert len(lines) == 5, f"{name}: {len(lines)} rows"
    for i, line in enumerate(lines):
        assert len(line) == 21, f"{name}[{i}]: {len(line)} chars"
print(f"OK: {len(FACES)} emotions, all 5x21")

head = CozmoHead(deterministic=True)
frame = head.compose()
assert len(frame) == HEAD_ROWS
for i, row in enumerate(frame):
    assert len(row) == HEAD_COLS, f"Row {i}: {len(row)}"
print("compose() OK: 11x35")
frame_static = head.compose_static()
print("compose_static() OK")
assert frame == frame_static, "compose() != compose_static() in deterministic mode"
print("compose() == compose_static() in deterministic mode")
