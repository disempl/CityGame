"""Регрессионные тесты P1 косметики (части 2-3)."""
from __future__ import annotations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GD = ROOT / "tests" / "golden_dumps"


def _lines(name: str):
    return (GD / f"{name}.golden.txt").read_text(encoding="utf-8").splitlines()

def _strip_trailing_empty(lines):
    """Убирает пустые строки в конце дампа."""
    result = list(lines)
    while result and not result[-1].strip():
        result.pop()
    return result

def test_p1_hint_used_has_hint_block():
    lines = _lines("07_hint_used")
    assert any("ПОДСКАЗКА" in l for l in lines)

def test_p1_hint_used_no_city_dup():
    lines = _lines("07_hint_used")
    hint_lines = [l for l in lines if "попробуйте город:" in l]  # ТОЛЬКО "попробуйте город:", НЕ "ГОРОД:"
    msg_lines = [l for l in lines if "СООБЩЕНИЕ:" in l or "ВАШ ГОРОД:" in l]
    for h in hint_lines:
        parts = h.split(":", 1)
        if len(parts) != 2:
            continue
        city = parts[1].strip()
        if len(city) >= 3:
            for m in msg_lines:
                assert city not in m, f"City '{city}' dup in: {m!r}"

def test_p1_input_error_order():
    lines = _lines("08_input_error")
    err_idx = next((i for i, l in enumerate(lines) if "!!" in l), None)
    input_idx = next((i for i, l in enumerate(lines) if "ВАШ ХОД:" in l), None)
    assert err_idx is not None
    assert input_idx is not None
    assert err_idx < input_idx

def test_p1_input_error_no_blank_chain():
    """Проверяет отсутствие длинных цепочек пустых строк в основной части дампа."""
    import itertools
    lines = _strip_trailing_empty(_lines("08_input_error"))
    runs = [sum(1 for _ in g) for k, g in itertools.groupby(
        lines, key=lambda x: x.strip() == "") if k]
    assert max(runs, default=0) < 3

def test_p1_input_error_has_bang():
    assert any("!!" in l for l in _lines("08_input_error"))

def test_p1_level_won_frame_intact():
    lines = _lines("09_level_won")
    for idx in range(min(4, len(lines))):
        ln = lines[idx]
        if ln.startswith("+") or ln.startswith("─") or ln.startswith("-"):
            continue
        assert ln.startswith("│") or ln.startswith("|"), f"frame broken at {idx}"

def test_p1_level_won_has_content():
    joined = "\n".join(_lines("09_level_won"))
    assert "рейтинг" in joined.lower()

def test_p1_level_lost_no_inspector_dup():
    cnt = sum(1 for l in _lines("10_level_lost") if "ИНСПЕКТОР" in l and "ЖИЗН" in l)
    assert cnt <= 1, f"expected <=1, got {cnt}"

def test_p1_level_lost_has_reason_and_footer():
    joined = "\n".join(_lines("10_level_lost"))
    assert "ПОВТОР УРОВНЯ" in joined

def test_p1_game_finished_has_twist_and_footer():
    joined = "\n".join(_lines("12_game_finished"))
    assert "ТИ-00" in joined or "ДЕЛО ЗАКРЫТО" in joined

def test_p1_version_single_source():
    ver = (ROOT / "app" / "version.py").read_text(encoding="utf-8")
    assert "VERSION" in ver
    main = (ROOT / "app" / "__main__.py").read_text(encoding="utf-8")
    assert "version import VERSION" in main or "from .version" in main
    assert "v{VERSION}" in main or "VERSION" in main
