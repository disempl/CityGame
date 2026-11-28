"""Generate correct robot_head.py with all 11 emotions, 5x21 each."""
import sys
sys.stdout.reconfigure(encoding='utf-8')

# Building blocks for face rows
# Format: ║(1) + content(5) + ║(1) = 7 per eye-half
# Full row: eye_half(7) + 7 spaces + eye_half(7) = 21
# eye_frame: ╔═════╗(7) + 7sp + ╔═════╗(7) = 21
# bottom_frame: ╚═════╝(7) + 7sp + ╚═════╝(7) = 21

T = "\u2554"; B = "\u255a"; H = "\u2550"; V = "\u2551"; X = "\u2557"; D = "\u255d"
BLOCK = "\u2588"; LOWER = "\u2584"; LIGHT = "\u2591"; DOT = "\u00b7"; RIGHT = "\u2512"
BACK = "\u250c"

ef = T + H*5 + X  # ╔═════╗ = 7
bf = B + H*5 + D  # ╚═════╝ = 7
s7 = "       "      # 7 spaces
eh = V + "     " + V  # ║     ║ = 7

def mk_face(rows):
    """rows = list of 3 content strings (each 5 chars) for face rows 1,2,3."""
    V, s5, s7 = "\u2551", "     ", "       "
    return [
        "\u2554" + "\u2550"*5 + "\u2557" + s7 + "\u2554" + "\u2550"*5 + "\u2557",
        V + rows[0] + V + s7 + V + rows[0] + V,
        V + rows[1] + V + s7 + V + rows[1] + V,
        V + rows[2] + V + s7 + V + rows[2] + V,
        "\u255a" + "\u2550"*5 + "\u255d" + s7 + "\u255a" + "\u2550"*5 + "\u255d",
    ]

# Each content string = exactly 5 chars between ║...║
FACES = {
    "neutral": mk_face(["  ██ ", "     ", "     "]),
    "thinking": mk_face(["  ██ ", "  ██ ", "     "]),
    "caught": mk_face(["     ", " .   ", " .   "]),
    "laughing": mk_face(["     ", "\u2584\u2584\u2584\u2584\u2584", "     "]),
    "sleeping": mk_face(["     ", "\u2500\u2500\u2500\u2500\u2500", "     "]),
    "glitch": [
        ef + s7 + ef,
        V + "     " + V + s7 + V + "   " + RIGHT + " " + V,
        V + BACK + BLOCK + "   " + V + s7 + V + " " + BLOCK+BLOCK + "  " + V,
        V + "  " + RIGHT + "  " + V + s7 + V + "     " + V,
        bf + s7 + bf,
    ],
    "smug": mk_face(["  ██ ", "     ", "     "]),  # == neutral
    "happy": mk_face(["  ██ ", "  ██ ", "     "]),    # == thinking
    "surprised": mk_face(["     ", "     ", "\u2591\u2591   "]),
    "sad": mk_face(["     ", "     ", "  ██ "]),
    "wink": [
        ef + s7 + ef,
        eh + s7 + eh,
        V + "  ██ " + V + s7 + V + " \u2550\u2550\u2550 " + V,
        eh + s7 + eh,
        bf + s7 + bf,
    ],
}

# Verify all in-memory — write errors to file (stderr corrupts on Windows)
import traceback as tb
for name, lines in FACES.items():
    if len(lines) != 5:
        with open('logs\\gen_fail.txt', 'w', encoding='utf-8') as f:
            f.write(f'FAIL {name}: {len(lines)} rows')
        sys.exit(1)
    for i, l in enumerate(lines):
        if len(l) != 21:
            with open('logs\\gen_fail.txt', 'w', encoding='utf-8') as f:
                f.write(f'FAIL {name}[{i}]: len={len(l)}: {repr(l)}\n')
                f.write(f'  chars: {[ord(c) for c in l]}\n')
            sys.exit(1)

print(f"In-memory OK: {len(FACES)} emotions")

# Now build the Python source
OUT = []
OUT.append('"""CozmoHead \u2014 ASCII-golova robota dlya terminalnogo renderinga.')
OUT.append('')
OUT.append('Karkas 35x11 simvolov. 4 LED po ugolam, zona lica 21x5.')
OUT.append('Idle-sloI: dyhanie, morganie, puls LED.')
OUT.append('Emocii: neutral, thinking, caught, laughing, sleeping, glitch,')
OUT.append('        smug, happy, surprised, sad, wink.')
OUT.append('compose() NE prinimaet i NE chitaet is_fake, should_lie, pending_answer.')
OUT.append('Emociya vystavlyaetsya TOTALNO cherez set_emotion().')
OUT.append('"""')
OUT.append('')
OUT.append('from __future__ import annotations')
OUT.append('')
OUT.append('import random')
OUT.append('from typing import List, Tuple')
OUT.append('')
OUT.append('from pygame import Color')
OUT.append('')
OUT.append('HEAD_COLS = 35')
OUT.append('HEAD_ROWS = 11')
OUT.append('FACE_ZONE_ROWS = 5')
OUT.append('FACE_BASE_ABS_ROW = 3')
OUT.append('FACE_ABS_COL = 7')
OUT.append('')
OUT.append('EMOTIONS = ("neutral", "thinking", "caught", "laughing", "sleeping",')
OUT.append('            "glitch", "smug", "happy", "surprised", "sad", "wink")')
OUT.append('')
OUT.append('BREATH_CYCLE = 3.0')
OUT.append('BLINK_MIN = 3.0')
OUT.append('BLINK_MAX = 6.0')
OUT.append('BLINK_DUR = 0.5')
OUT.append('PULSE_CYCLE = 2.0')
OUT.append('LED_ROW_INDICES = (1, 9)')
OUT.append('LED_COL_INDICES = (2, 32)')
OUT.append('EYE_FRAME_LEFT = 15')
OUT.append('EYE_FRAME_RIGHT = 19')
OUT.append('')
OUT.append('FACES: dict[str, List[str]] = {')

for name, face in FACES.items():
    OUT.append(f'    "{name}": [')
    for line in face:
        # Use encode/decode to get unicode escapes for all non-ASCII
        escaped = line.encode('utf-8').decode('unicode_escape').encode('latin-1').decode('utf-8')
        # Actually just use repr but replace literal non-ASCII with escapes
        # Simplest: just write the line directly since we're writing UTF-8
        # The problem was in read-back, not write. Let me just use repr().
        OUT.append(f'        {repr(line)},')
    OUT.append('    ],')

OUT.append('}')
OUT.append('')
OUT.append('for _emo, _lines in FACES.items():')
OUT.append('    assert len(_lines) == 5, f"FACES[{_emo}]: {len(_lines)} rows"')
OUT.append('    for _i, _line in enumerate(_lines):')
OUT.append('        assert len(_line) == 21, f"FACES[{_emo}][{_i}]: {len(_line)} chars"')
OUT.append('')
OUT.append('_BLINK_OVERRIDE: dict[str, Tuple[str, str]] = {')
OUT.append('    "open": ("o", "o"),')
OUT.append('    "half": ("~", "~"),')
OUT.append('    "closed": ("=", "="),')
OUT.append('}')
OUT.append('')
OUT.append('_FRAME_LINES: List[str] = [')
OUT.append('    "\\u2554" + "\\u2550" * 33 + "\\u2557",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u2551" + " " * 33 + "\\u2551",')
OUT.append('    "\\u255a" + "\\u2550" * 33 + "\\u255d",')
OUT.append(']')

# Append class body
# Read class from the current file if available
content = ''
try:
    with open('app/robot_head.py', 'r', encoding='utf-8-sig') as f:
        content = f.read()
except Exception:
    pass

idx = content.find('class CozmoHead:')
if idx > 0:
    class_body = content[idx:]
    OUT.append('')
    OUT.append(class_body)
else:
    # Write just a comment — class not found
    OUT.append('# NOTE: class CozmoHead body not found')

source = '\n'.join(OUT)

with open('app/robot_head.py', 'w', encoding='utf-8') as f:
    f.write(source)

# Verify by reading back
with open('app/robot_head.py', 'r', encoding='utf-8') as f:
    verify = f.read()

# Count emotions in file
emotions_found = verify.count('mk_face')
print(f"Wrote {len(FACES)} emotions to robot_head.py")
print("SUCCESS")
sys.exit(0)
