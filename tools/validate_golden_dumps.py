"""Валидатор golden dumps.

Проверяет каждый golden-файл на:
- отсутствие запрещённых паттернов в footer-регионе;
- наличие полной шапки там, где она обязательна;
- отсутствие дефектов рамки;
- корректность footer-строки;
- структурные инварианты для каждой фазы.

Запуск:
    python tools/validate_golden_dumps.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

GOLDEN_DIR = ROOT / "tests" / "golden_dumps"

# Запрещённые паттерны (могут встречаться на некоторых этапах, но не в зоне footer)
FORBIDDEN_PATTERNS_FOOTER = [
    "!!",
    "НЕ НАЙДЕН",
    "ОШИБКА",
    "ПОДСКАЗКА АКТИВНА",
    "робот сказал",
    "СООБЩЕНИЕ",
    "поиск...",
    "#0",
    "сиdney",
]

# Ошибки рамки — должно быть ║, а не │
BAD_FRAME_CHARS = ["│"]  # ASCII vertical line

# Golden файлы и их обязательные секции (используются canonical labels)
GOLDEN_REQUIREMENTS: dict[str, list[str]] = {
    "01_menu": ["БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", "НАЧАТЬ СМЕНУ"],
    "02_level_intro": ["БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", "УРОВЕНЬ", "ИНТРО"],
    "03_player_input": ["БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", "ВАШ ХОД:", "ОТПРАВИТЬ"],
    "04_scanning": ["БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", "СКАНИРОВАНИЕ", "поиск..."],
    "05_robot_answered": ["БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", "РОБОТ ГОВОРИТ"],
    "06_confirm_accusation": [
        "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ",
        "УРОВЕНЬ",
        "ИНСПЕКТОР",
        "ROBOT: NEUTRAL",
        "║ ◉",           # head frame with eyes
        "╔═════╗",       # head inner frame
        "╚═════╝",       # head inner frame bottom
        "РОБОТ ГОВОРИТ",  # robot city display
        "ТРЕБУЕМАЯ БУКВА",
        "ВАШ ГОРОД",
        "СООБЩЕНИЕ: ВЫБЕРИТЕ ДЕЙСТВИЕ",
        "ЖУРНАЛ:",
        "ОБВИНИТЬ",
        "ОТМЕНА",
        "ОТМЕНИТЬ",      # footer hotkey
    ],
    "07_hint_used": [
        "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ",
        "ПОДСКАЗКА АКТИВНА",
        "ВАШ ХОД:",
        "ОТПРАВИТЬ",
        "попробуйте город:",
        "осталось подсказок:",
    ],
    "08_input_error": [
        "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ",
        "ОТПРАВИТЬ",
        "!",              # error message marker
    ],
    "09_level_won": [
        "УРОВЕНЬ",
        "ЗАВЕРШЁН",
        "ROBOT: SLEEPING",
        "╔═════╗",       # sleeping head
        "╚═════╝",
        "СМЕНА ЗАКРЫТА",
        "ходов:",
        "жизни инспектора:",
        "жизни робота:",
        "подсказок использовано:",
        "рейтинг:",
        "★",             # rating stars
        "СЛЕДУЮЩИЙ УРОВЕНЬ",
    ],
    "10_level_lost": [
        "ROBOT: GLITCH",
        "╔═════╗",       # glitch head (different from sleeping)
        "ПОВТОРИТЬ УРОВЕНЬ",
        "ЖИЗНЕЙ",        # lives display
        "причина:",
    ],
    "12_game_finished": [
        "ROBOT: HAPPY",
        "╔═════╗",       # happy head (single pupil row)
        "ДЕЛО ЗАКРЫТО",
        "ранг:",
        "НОВАЯ СМЕНА",
        "ИНСПЕКТОР",      # rank title contains this
    ],
}


def validate_file(filepath: Path) -> list[str]:
    """Валидирует один golden-файл. Возвращает список ошибок."""
    errors: list[str] = []
    content = filepath.read_text(encoding="utf-8")
    lines = content.split("\n")

    # Убираем пустые строки в конце (до 5 строк — допустимо)
    while lines and not lines[-1].strip():
        lines.pop()

    if not lines:
        errors.append(f"Пустой файл: {filepath.name}")
        return errors

    name = filepath.stem  # e.g. "07_input_error"

    # 1. Проверяем footer-регион (последние 2 строки — hotkey + frame)
    # Исключаем пустые строки из расчёта
    footer_start = max(0, len(lines) - 3)
    footer_region = lines[footer_start:]
    footer_text = " ".join(footer_region)
    for pattern in FORBIDDEN_PATTERNS_FOOTER:
        if pattern.lower() in footer_text.lower():
            errors.append(
                f"{filepath.name}: '{pattern}' найден в footer-регионе"
            )

    # 2. Проверяем обязательные секции
    requirements = GOLDEN_REQUIREMENTS.get(name, [])
    for req in requirements:
        if req not in content:
            errors.append(f"{filepath.name}: отсутствует '{req}'")

    # 3. Проверяем количество строк (не пустой хвост)
    non_empty = [l for l in lines if l.strip()]
    empty_trail = len(lines) - len(non_empty)
    if empty_trail > 3:
        errors.append(
            f"{filepath.name}: слишком много пустых строк в хвосте ({empty_trail})"
        )

    # 4. Проверяем что нижняя рамка корректна
    # Для всех экранов: предпоследняя строка — это ─ линия, последняя — hotkey
    last_line = lines[-1] if lines else ""
    second_last = lines[-2] if len(lines) >= 2 else ""
    
    if name == "06_confirm_accusation":
        # 06 confirm_accusation: overlay style
        # Предпоследняя строка = ─ линия, последняя = hotkey [ESC] ОТМЕНИТЬ
        if not ("─" in second_last or "+" in second_last):
            errors.append(
                f"{filepath.name}: footer должна содержать ─ или + "
                f"(строка -2: {second_last[:30]!r}, строка -1: {last_line[:30]!r})"
            )
    else:
        # Остальные экраны: +---+ frame на последней строке
        if not last_line.startswith("+"):
            errors.append(
                f"{filepath.name}: нижняя рамка отсутствует или некорректна "
                f"(ждём '+', got: {last_line[:20]!r})"
            )

    # 5. Проверяем что в header используется ║ (не │)
    for i, line in enumerate(lines[:20]):  # только первые 20 строк
        if "│" in line and "║" not in line:
            # Проверяем что это не декоративная линия без рамки
            if "═══" not in line and "─" not in line:
                errors.append(
                    f"{filepath.name} строка {i+1}: ASCII '│' вместо '║': "
                    f"{line[:60]!r}"
                )

    # 6. Специфические проверки для 06
    if name == "06_confirm_accusation":
        # 06 должен иметь head neutral (11 строк между header и footer)
        # Проверяем наличие ROBOT: NEUTRAL
        if "ROBOT: NEUTRAL" not in content:
            errors.append(f"{filepath.name}: отсутствует 'ROBOT: NEUTRAL'")

        # Проверяем наличие journal
        if "ЖУРНАЛ:" not in content:
            errors.append(f"{filepath.name}: отсутствует 'ЖУРНАЛ:'")

        # Проверяем наличие overlay panel с ╔ ╗ ╚ ╝
        has_overlay_top = any("╔" in l and "║" in l for l in lines)
        has_overlay_bottom = any("╚" in l and "╝" in l for l in lines)
        if not has_overlay_top:
            errors.append(f"{filepath.name}: отсутствует верхняя панель overlay (╔)")
        if not has_overlay_bottom:
            errors.append(f"{filepath.name}: отсутствует нижняя панель overlay (╚)")

    # 7. Специфические проверки для 07
    if name == "07_hint_used":
        # Hint bar должен иметь формат [**-]
        has_hint_bar = any("**-" in l or "**+" in l for l in lines)
        if not has_hint_bar:
            errors.append(f"{filepath.name}: отсутствует hint bar [**-]")

    # 8. Специфические проверки для 09
    if name == "09_level_won":
        # Sleeping head: ── внутри глаз
        has_sleeping_eyelid = any("─────" in l or "────" in l for l in lines)
        if not has_sleeping_eyelid:
            errors.append(f"{filepath.name}: отсутствует sleeping eyelid (────)")

    # 9. Специфические проверки для 10
    if name == "10_level_lost":
        # Glitch head должен содержать ▌ ▐ █
        has_glitch_glyphs = any("▌" in l or "▐" in l or "█" in l for l in lines)
        if not has_glitch_glyphs:
            errors.append(f"{filepath.name}: отсутствуют глифы glitch (▌▐█)")

    # 10. Специфические проверки для 12
    if name == "12_game_finished":
        # Happy head: single pupil row (██)
        has_happy_pupil = any("██" in l for l in lines)
        if not has_happy_pupil:
            errors.append(f"{filepath.name}: отсутствует happy pupil (██)")

    return errors


def main() -> int:
    """Основная функция валидации."""
    # Fix encoding for Windows console
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    
    print("=" * 60)
    print("Golden Dumps Validator")
    print("=" * 60)

    all_errors: dict[str, list[str]] = {}
    total_files = 0

    for fp in sorted(GOLDEN_DIR.glob("*.golden.txt")):
        total_files += 1
        errors = validate_file(fp)
        if errors:
            all_errors[fp.name] = errors
            print(f"\n[FAIL] {fp.name}")
            for err in errors:
                print(f"  - {err}")
        else:
            print(f"[OK]   {fp.name}")

    print()
    print("-" * 60)
    print(f"Проверено файлов: {total_files}")

    if all_errors:
        print(f"Ошибок найдено: {sum(len(v) for v in all_errors.values())}")
        print("РЕЗУЛЬТАТ: FAIL")
        return 1
    else:
        print("Ошибок не найдено.")
        print("РЕЗУЛЬТАТ: OK")
        return 0


if __name__ == "__main__":
    sys.exit(main())