#!/usr/bin/env python
"""Overwrite robot_head.py with ALL 11 emotions."""
import sys

# Все символы псевдографики через Unicode-escape
# ╔ ╗ ╚ ╝ ║ ═ ─ █ ▄ ░ ▪ · ○ ◉ ◎ ┌ ┐ └ ┘ ├ ┤ ┬ ┴ ┼
T = "\u2554"  # ╔
B = "\u255a"  # ╚
H = "\u2550"  # ═
V = "\u2551"  # ║
X = "\u2557"  # ╗
D = "\u255d"  # ╝
BLOCK = "\u2588"  # █
LOWER = "\u2584"  # ▄
LIGHT = "\u2591"  # ░
MEDIUM = "\u2593"  # ▓
DOT = "\u00b7"  # ·
BOX_LIGHT = "\u2591"  # ░
TRADE = "\u2512"  # ▒
BACK = "\u250c"  # ┌
UP = "\u25bc"
CIRCLE = "\u25cb"
BULLET = "\u25cf"

# Каждая строка = 21 символ
def eye_line():
    return f"{T}{H*5}{X}       {T}{H*5}{X}"

def empty_line():
    return f"{V}     {V}       {V}     {V}"

def pupil_top():
    """Строка лица с зрачками в строке 2 (индекс 2): ██ на позиции 2-3, 18-19"""
    return f"{V}  ██ {V}       {V}  ██ {V}"

def pupil_bottom():
    """Строка лица с зрачками внизу: ██ на позиции 2-3, 18-19"""
    return f"{V} {BLOCK}{BLOCK}  {V}       {V} {BLOCK}{BLOCK}  {V}"

def pupil_lower():
    """Зрачки в строке 3 (нижняя строка лица) — для sad"""
    return f"{V}  ██ {V}       {V}  ██ {V}"

def mouth():
    return f"{V}{BLOCK*5}{V}       {V}{BLOCK*5}{V}"

def mouth_lower():
    return f"{V}{LOWER*5}{V}       {V}{LOWER*5}{V}"

def line_closed():
    """Закрытые глаза: ═════"""
    return f"{V}{H*5}{V}       {V}{H*5}{V}"

def line_dots():
    """caught: ▪ на позиции 2, 18"""
    return f"{V}  {DOT}  {V}       {V}   {DOT} {V}"

def bottom_line():
    return f"{B}{H*5}{D}       {B}{H*5}{D}"

def top_line():
    return f"{T}{H*5}{X}       {T}{H*5}{X}"

def blink_line_left():
    """wink: левый глаз ██, правый ═══"""
    return f"{V}  ██ {V}       {V} {H*3} {V}"

def glitch_line1():
    """glitch строка 1"""
    return f"{V}     {V}       {V}   {TRADE} {V}"

def glitch_line2():
    """glitch строка 2"""
    return f"{V}{BACK} {LIGHT}        {V} {LIGHT}{LIGHT}    {V}"

def glitch_line3():
    """glitch строка 3"""
    return f"{V}  {TRADE}  {V}       {V}     {V}"

FAKE = [
    eye_line(),
    empty_line(),
    pupil_top(),
    empty_line(),
    bottom_line(),
]

FAKE2 = [
    eye_line(),
    pupil_top(),
    empty_line(),
    empty_line(),
    bottom_line(),
]

FACES = {
    "neutral": FAKE[:],
    "thinking": FAKE2[:],
    "caught": [
        eye_line(),
        empty_line(),
        line_dots(),
        empty_line(),
        bottom_line(),
    ],
    "laughing": [
        eye_line(),
        empty_line(),
        mouth_lower(),
        empty_line(),
        bottom_line(),
    ],
    "sleeping": [
        eye_line(),
        empty_line(),
        line_closed(),
        empty_line(),
        bottom_line(),
    ],
    "glitch": [
        top_line(),
        glitch_line1(),
        glitch_line2(),
        glitch_line3(),
        bottom_line(),
    ],
    "smug": FAKE[:],  # smug == neutral по лицу (отличается через LED)
    "happy": FAKE2[:],  # happy == thinking по лицу (отличается через LED)
    "surprised": [
        eye_line(),
        empty_line(),
        empty_line(),
        pupil_bottom(),
        bottom_line(),
    ],
    "sad": [
        eye_line(),
        empty_line(),
        empty_line(),
        pupil_lower(),
        bottom_line(),
    ],
    "wink": [
        eye_line(),
        empty_line(),
        blink_line_left(),
        empty_line(),
        bottom_line(),
    ],
}

# Проверка
for name, lines in FACES.items():
    if len(lines) != 5:
        print(f"FAIL: {name} has {len(lines)} rows, expected 5")
        sys.exit(1)
    for i, line in enumerate(lines):
        if len(line) != 21:
            print(f"FAIL: {name}[{i}] len={len(line)}, expected 21")
            sys.exit(1)

print(f"OK: {len(FACES)} emotions, all 5x21")
for name, lines in FACES.items():
    print(f"  {name}: {[len(l) for l in lines]}")
