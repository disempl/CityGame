#!/usr/bin/env python
"""Generate the correct robot_head.py file."""

content = r'''"""CozmoHead — ASCII-голова робота для терминального рендеринга.

Каркас 35x11 символов. 4 LED по углам, зона лица 21x5.
Idle-слои: дыхание, моргание, пульс LED.
Эмоции: neutral, thinking, caught, laughing, sleeping, glitch,
        smug, happy, surprised, sad, wink.

compose() НЕ принимает и НЕ читает is_fake, should_lie, pending_answer.
Эмоция выставляется ТОЛЬКО через set_emotion().

3.7a4: FACES literal, compose_static из литералов, детерминированный режим.
3.7b: добавлены эмоции smug, happy, surprised, sad, wink.
"""

from __future__ import annotations

import random
from typing import List, Tuple

from pygame import Color


# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------

HEAD_COLS = 35
HEAD_ROWS = 11

FACE_ZONE_ROWS = 5
FACE_BASE_ABS_ROW = 3  # абсолютная строка лица при y_off=0
FACE_ABS_COL = 7

EMOTIONS = ("neutral", "thinking", "caught", "laughing", "sleeping",
            "glitch", "smug", "happy", "surprised", "sad", "wink")

BREATH_CYCLE = 3.0
BLINK_MIN = 3.0
BLINK_MAX = 6.0
BLINK_DUR = 0.5
PULSE_CYCLE = 2.0

# Позиции LED: только строки 1 и 9, колонки 2 и 32
LED_ROW_INDICES = (1, 9)
LED_COL_INDICES = (2, 32)

# Позиции внутренних рамок глаз: колонки 15-19 (внутрь рамки)
EYE_FRAME_LEFT = 15  # колонка ║ левого глаза
EYE_FRAME_RIGHT = 19  # колонка ║ правого глаза


# ---------------------------------------------------------------------------
# FACES literal — точные лица эмоций 21x5
# Каждая строка ровно 21 символ. 5 строк на эмоцию.
# ---------------------------------------------------------------------------

FACES: dict[str, List[str]] = {
    "neutral": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551  ██ \u2551       \u2551  ██ \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "thinking": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551  ██ \u2551       \u2551  ██ \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "caught": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551  \u00b7  \u2551       \u2551   \u00b7 \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "laughing": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551\u2584\u2584\u2584\u2584\u2584\u2551       \u2551\u2584\u2584\u2584\u2584\u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "sleeping": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551\u2500\u2500\u2500\u2500\u2500\u2551       \u2551\u2500\u2500\u2500\u2500\u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "glitch": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551   \u2512 \u2551",
        "\u2551\u250c \u2591        \u2551 \u2591\u2591    \u2551",
        "\u2551  \u2512  \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "smug": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551  ██ \u2551       \u2551  ██ \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "happy": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551  ██ \u2551       \u2551  ██ \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "surprised": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551 \u2591\u2591  \u2551       \u2551 \u2591\u2591  \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "sad": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551  ██ \u2551       \u2551  ██ \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
    "wink": [
        "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
        "\u2551     \u2551       \u2551     \u2551",
        "\u2551  ██ \u2551       \u2551 \u2550\u2550\u2550 \u2551",
        "\u2551     \u2551       \u2551     \u2551",
        "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
    ],
}

# Проверка: каждая строка ровно 21 символ
for _emo, _lines in FACES.items():
    assert len(_lines) == 5, f"FACES[{_emo}]: {len(_lines)} строк, ожидалось 5"
    for _i, _line in enumerate(_lines):
        assert len(_line) == 21, (
            f"FACES[{_emo}][{_i}]: {len(_line)} символов, ожидалось 21"
        )

_BLINK_OVERRIDE: dict[str, Tuple[str, str]] = {
    "open":     ("o", "o"),
    "half":     ("~", "~"),
    "closed":   ("=", "="),
}


# ---------------------------------------------------------------------------
# Кадр головы: 11 строк по 35 символов
# ---------------------------------------------------------------------------

_FRAME_LINES: List[str] = [
    "\u2554" + "\u2550" * 33 + "\u2557",  # 0  ╔═...═╗
    "\u2551" + " " * 33 + "\u2551",        # 1
    "\u2551" + " " * 33 + "\u2551",        # 2
    "\u2551" + " " * 33 + "\u2551",        # 3
    "\u2551" + " " * 33 + "\u2551",        # 4
    "\u2551" + " " * 33 + "\u2551",        # 5
    "\u2551" + " " * 33 + "\u2551",        # 6
    "\u2551" + " " * 33 + "\u2551",        # 7
    "\u2551" + " " * 33 + "\u2551",        # 8
    "\u2551" + " " * 33 + "\u2551",        # 9
    "\u255a" + "\u2550" * 33 + "\u255d",   # 10
]


# ---------------------------------------------------------------------------
# Класс
# ---------------------------------------------------------------------------


class CozmoHead:
    """ASCII-голова робота 35x11 символов."""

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
        self._face_y_off: int = 0  # базовое

    # ------------------------------------------------------------------ #
    # Эмоции
    # ------------------------------------------------------------------ #

    def set_emotion(self, name: str, hold: float = 1.5) -> None:
        """Устанавливает эмоцию с удержанием."""
        if name not in EMOTIONS:
            raise ValueError(
                f"Неизвестная эмоция: {name}. Доступно: {EMOTIONS}"
            )
        self._emotion = name
        self._emotion_hold = hold
        self._emotion_timer = hold

    @property
    def emotion(self) -> str:
        return self._emotion

    @property
    def led_level(self) -> int:
        return self._led_level

    # ------------------------------------------------------------------ #
    # Обновление
    # ------------------------------------------------------------------ #

    def update(self, dt: float) -> None:
        """Обновляет idle-слои."""
        if self._emotion_timer > 0:
            self._emotion_timer -= dt

        if self._deterministic:
            self._face_y_off = 0
            self._blink_state = "open"
            self._pulse_t = 0.0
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

    # ------------------------------------------------------------------ #
    # Цвет LED
    # ------------------------------------------------------------------ #

    @staticmethod
    def led_color(level: int) -> Color:
        if level <= 3:
            return Color(70, 255, 120)
        if level <= 7:
            return Color(255, 220, 0)
        return Color(255, 50, 50)

    # ------------------------------------------------------------------ #
    # compose_static: из FACES literal
    # ------------------------------------------------------------------ #

    def compose_static(self, emotion: str | None = None) -> List[str]:
        """Возвращает эталонный кадр эмоции из FACES literal.

        idle-слои: y_off=0 (базовая позиция), blink=open, pulse=on.
        """
        emo = emotion or self._emotion
        face_lines = FACES[emo]  # 5 строк по 21 символ
        y_off = 0
        blink_state = "open"

        # Моргание переопределяет глаза (только в compose)
        if blink_state in _BLINK_OVERRIDE:
            le, re_ = _BLINK_OVERRIDE[blink_state]
        else:
            le, re_ = "o", "o"

        # Применяем моргание к face_lines для compose_static?
        # Нет: compose_static = эталон без idle-слоёв.
        # Моргание — это idle-слой. compose_static = чистый эталон.

        result: List[str] = []
        for r in range(HEAD_ROWS):
            row = list(_FRAME_LINES[r])

            # Углы рамки
            if r == 0:
                row[0] = "\u2554"
                row[34] = "\u2557"
            elif r == 10:
                row[0] = "\u255a"
                row[34] = "\u255d"
            else:
                row[0] = "\u2551"
                row[34] = "\u2551"

            # LED только на строках 1 и 9
            if r in LED_ROW_INDICES:
                row[LED_COL_INDICES[0]] = "\u25c9"
                row[LED_COL_INDICES[1]] = "\u25c9"

            # Лицо: строки лица = FACE_BASE_ABS_ROW + y_off + fr
            face_start = FACE_BASE_ABS_ROW + y_off
            face_end = face_start + FACE_ZONE_ROWS

            if face_start <= r < face_end:
                fr = r - face_start  # 0..4
                face_line = face_lines[fr]  # 21 символ
                # Вставляем лицо в row: колонка 7
                for c2, ch in enumerate(face_line):
                    row[7 + c2] = ch
            elif r > face_end and r < 10:
                # Строки между лицом и нижней рамкой — только рамка
                pass

            result.append("".join(row))

        return result

    # ------------------------------------------------------------------ #
    # compose: из FACES literal + blink
    # ------------------------------------------------------------------ #

    def compose(self) -> List[str]:
        """Возвращает кадр головы из FACES literal + blink."""
        face_key = self._emotion
        face_lines = FACES[face_key]

        # Моргание
        if self._blink_state in _BLINK_OVERRIDE:
            le, re_ = _BLINK_OVERRIDE[self._blink_state]
        else:
            eye_char = "o"  # default для blink open
            le, re_ = eye_char, eye_char

        y_off = self._face_y_off
        pulse_on = (self._pulse_t / PULSE_CYCLE) < 0.5
        led_char = "\u25c9" if pulse_on else "\u25cb"

        result: List[str] = []
        for r in range(HEAD_ROWS):
            row = list(_FRAME_LINES[r])

            if r == 0:
                row[0] = "\u2554"
                row[34] = "\u2557"
            elif r == 10:
                row[0] = "\u255a"
                row[34] = "\u255d"
            else:
                row[0] = "\u2551"
                row[34] = "\u2551"

            if r in LED_ROW_INDICES:
                row[LED_COL_INDICES[0]] = led_char
                row[LED_COL_INDICES[1]] = led_char

            face_start = FACE_BASE_ABS_ROW + y_off
            face_end = face_start + FACE_ZONE_ROWS

            if face_start <= r < face_end:
                fr = r - face_start
                face_line = face_lines[fr]

                # Моргание переопределяет глаза в строках 0 и 2 лица
                if fr == 0 or fr == 2:
                    # Глаза в face_line — это позиция 2 и 18 внутри 21
                    # ╔══eye══╗ → eye на позиции 2 и 18
                    # Но моргание — это один глиф, заменяющий оба глаза
                    # В FACES literal глаз "██" на позиции 2-3 и 18-19
                    # Моргание заменяет на "o" (один символ на каждый глаз)
                    face_list = list(face_line)
                    face_list[2] = le  # левый глаз
                    face_list[18] = re_  # правый глаз
                    face_line = "".join(face_list)

                for c2, ch in enumerate(face_line):
                    row[7 + c2] = ch

            result.append("".join(row))

        return result

    # ------------------------------------------------------------------ #
    # compose_styled: из FACES literal
    # ------------------------------------------------------------------ #

    def compose_styled(
        self,
        force_pulse: bool | None = None,
    ) -> List[List[Tuple[str, Color]]]:
        """Возвращает сегменты кадра из FACES literal + blink."""
        if force_pulse is True:
            pulse_on = False
        elif force_pulse is False:
            pulse_on = True
        else:
            pulse_on = (self._pulse_t / PULSE_CYCLE) < 0.5

        led_char = "\u25c9" if pulse_on else "\u25cb"
        led_fg = Color(*self.led_color(self._led_level))
        dim_fg = Color(40, 40, 40)
        face_fg = Color(70, 255, 120)

        face_key = self._emotion
        face_lines = FACES[face_key]

        if self._blink_state in _BLINK_OVERRIDE:
            le, re_ = _BLINK_OVERRIDE[self._blink_state]
        else:
            le, re_ = "o", "o"

        y_off = self._face_y_off

        result: List[List[Tuple[str, Color]]] = []
        for r in range(HEAD_ROWS):
            cell_fg: List[Color | None] = [face_fg] * HEAD_COLS
            cell_ch: List[str] = list(_FRAME_LINES[r])

            if r == 0:
                cell_ch[0] = "\u2554"
                cell_ch[34] = "\u2557"
            elif r == 10:
                cell_ch[0] = "\u255a"
                cell_ch[34] = "\u255d"
            else:
                cell_ch[0] = "\u2551"
                cell_ch[34] = "\u2551"

            if r in LED_ROW_INDICES:
                cell_ch[LED_COL_INDICES[0]] = led_char
                cell_ch[LED_COL_INDICES[1]] = led_char
                cell_fg[LED_COL_INDICES[0]] = (
                    led_fg if led_char == "\u25c9" else dim_fg)
                cell_fg[LED_COL_INDICES[1]] = (
                    led_fg if led_char == "\u25c9" else dim_fg)

            face_start = FACE_BASE_ABS_ROW + y_off
            face_end = face_start + FACE_ZONE_ROWS
            if face_start <= r < face_end:
                fr = r - face_start
                face_line = face_lines[fr]

                # Моргание
                if fr == 0 or fr == 2:
                    face_list = list(face_line)
                    face_list[2] = le
                    face_list[18] = re_
                    face_line = "".join(face_list)

                for c2, ch in enumerate(face_line):
                    col = 7 + c2
                    cell_ch[col] = ch

            # Сегменты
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

    # ------------------------------------------------------------------ #
    # Утилиты
    # ------------------------------------------------------------------ #

    @property
    def blink_state(self) -> str:
        return self._blink_state

    @property
    def face_y_off(self) -> int:
        return self._face_y_off

    def set_led_level(self, level: int) -> None:
        self._led_level = max(1, min(10, level))

'''

with open('app/robot_head.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Written app/robot_head.py")

# Verify
exec(compile(content, '<string>', 'exec'))
from app.robot_head import FACES, EMOTIONS
assert len(EMOTIONS) == 11
for name, lines in FACES.items():
    assert len(lines) == 5
    for l in lines:
        assert len(l) == 21
print(f"OK: {len(FACES)} emotions, all 5x21")
