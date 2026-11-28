"""Debug: show lengths of all face lines."""
import sys
sys.stdout.reconfigure(encoding='utf-8')

T = "\u2554"
B = "\u255a"
H = "\u2550"
V = "\u2551"
X = "\u2557"
D = "\u255d"

ef = T + H*5 + X
bf = B + H*5 + D
print(f"ef len={len(ef)}: {ef!r}")
print(f"bf len={len(bf)}: {bf!r}")

# eye_frame (7) + 7 spaces + eye_frame (7) = 21
print(f"ef+s7+ef len={len(ef + '       ' + ef)}: should be 21")

# Now test each line
lines = [
    "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",  # top
    "\u2551     \u2551       \u2551   \u2512  \u2551",  # glitch1
    "\u2551\u250c \u2591         \u2551 \u2591\u2591     \u2551",  # glitch2
    "\u2551  \u2512  \u2551       \u2551     \u2551",  # glitch3
    "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",  # bottom
]

for i, l in enumerate(lines):
    print(f"glitch[{i}]: len={len(l)}: {l!r}")

# Let me build glitch properly using the same mk() pattern
# mk uses: empty_half + space7 + empty_half.replace("     ", row_content)
# empty_half = V + "     " + V = 7 chars
# row_content for glitch row 1 = "   \u2512  " (7 chars)
# So it should be: V+"     "+V + "       " + V+"   \u2512  "+V
# = "║     ║" + "       " + "║   ▒  ║"
# = 7 + 7 + 7 = 21

V = "\u2551"
row1 = "   \u2512  "  # 7 chars
row2 = "\u250c \u2591         "  # need to count
print(f"\nrow1 len={len(row1)}: {row1!r}")

# Let me just build line by line
line1 = V + "     " + V + "       " + V + "   \u2512  " + V
print(f"glitch[1] built: len={len(line1)}: {line1!r}")

line2 = V + "\u250c \u2591         " + V + " " + "\u2591\u2591     " + V
# Wait, the format is V + content + V
# Original from 3.7a4: "║▌ █        ║ ██    ║"
# which is V + "▌ █        " + V + " ██    " + V
# Let me count: ▌(1) + (1) + █(1) + 8 spaces + V + 1 space + ██(2) + 4 spaces + V = ?
# No - let me re-read the 3.7a4 format
# ║▌ █        ║ ██    ║
# Position: 0=║ 1=▌ 2=(space) 3=█ 4-11=(8 spaces) 12=║ 13=(space) 14=█ 15=█ 16-19=(4 spaces) 20=║
# That's V + "▌ █        " + V + " ██    " + V

line2b = V + "\u250c \u2591         " + V + " \u2591\u2591     " + V
# Hmm that doesn't match. Let me re-derive from 3.7a4:
# The working 3.7a4 glitch was:
# line0: ╔═════╗       ╔═════╗  (21)
# line1: ║     ║       ║   ▐ ║  (21)
# line2: ║▌ █        ║ ██    ║  (21)  
# line3: ║  ▐  ║       ║     ║  (21)
# line4: ╚═════╝       ╚═════╝  (21)

line2_actual = V + "\u250c \u2591         " + V + " \u2591\u2591     " + V
print(f"line2 attempt: len={len(line2_actual)}: {line2_actual!r}")

# Let me manually construct each:
# V = ║, ▌ = \u250c, █ = \u2588, ▐ = \u2512
# line1: ║ + "     " + ║ + "       " + ║ + "   ▐  " + ║
line1b = "\u2551" + "     " + "\u2551" + "       " + "\u2551" + "   \u2512  " + "\u2551"
print(f"line1b: len={len(line1b)}: {line1b!r}")

# line2: ║ + "▌ █         " + ║ + " ██    " + ║
line2b = "\u2551" + "\u250c \u2588         " + "\u2551" + " \u2588\u2588     " + "\u2551"
print(f"line2b: len={len(line2b)}: {line2b!r}")

# line3: ║ + "  ▐  " + ║ + "       " + ║ + "     " + ║
line3b = "\u2551" + "  \u2512  " + "\u2551" + "       " + "\u2551" + "     " + "\u2551"
print(f"line3b: len={len(line3b)}: {line3b!r}")

# Now build the full glitch face
glitch = [
    "\u2554\u2550\u2550\u2550\u2550\u2550\u2557       \u2554\u2550\u2550\u2550\u2550\u2550\u2557",
    line1b,
    line2b,
    line3b,
    "\u255a\u2550\u2550\u2550\u2550\u2550\u255d       \u255a\u2550\u2550\u2550\u2550\u255d",
]
for i, l in enumerate(glitch):
    print(f"glitch[{i}]: len={len(l)}")

# Check wink
# wink line 2: ║  ██ ║       ║ ═══  ║
wink2 = "\u2551" + "  ██ " + "\u2551" + "       " + "\u2551" + " \u2550\u2550\u2550  " + "\u2551"
print(f"wink[2]: len={len(wink2)}: {wink2!r}")
