"""Тест целостности footer для всех фаз.

Footer — священная зона. В footer-регионе запрещены:
  "!!", "НЕ НАЙДЕН", "ОШИБКА", "ЖУРНАЛ", "ПОДСКАЗКА АКТИВНА",
  "робот сказал", "РОБОТ ГОВОРИТ", "СООБЩЕНИЕ", "поиск...",
  "#0", "★"
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_golden_dumps import _render_phase


# Ожидаемые подстроки хоткей для каждой фазы
PHASE_FOOTER_TEXT: dict[str, str] = {
    "00_boot": "",  # boot не имеет footer hotkeys
    "01_menu": "",  # menu не имеет footer hotkeys
    "02_level_intro": "НАЧАТЬ СМЕНУ",
    "03_player_input": "ОТПРАВИТЬ",
    "04_scanning": "ПРОПУСТИТЬ",
    "05_robot_answered": "ОТПРАВИТЬ",  # заглушка: теперь это PLAYER_INPUT
    "06_confirm_accusation": "МЕНЮ",  # заглушка: теперь это PLAYER_INPUT с [ESC] МЕНЮ
    "07_hint_used": "ОТПРАВИТЬ",  # фаза остаётся PLAYER_INPUT
    "08_input_error": "ОТПРАВИТЬ",  # фаза остаётся PLAYER_INPUT
    "09_level_won": "СЛЕДУЮЩИЙ УРОВЕНЬ",
    "10_level_lost": "ПОВТОРИТЬ УРОВЕНЬ",
    "12_game_finished": "НОВАЯ СМЕНА",
}

# Запрещённые подстроки
FORBIDDEN_IN_FOOTER = [
    "!!",
    "НЕ НАЙДЕН",
    "ОШИБКА",
    "ЖУРНАЛ",
    "ПОДСКАЗКА АКТИВНА",
    "робот сказал",
    "РОБОТ ГОВОРИТ",
    "СООБЩЕНИЕ",
    "поиск...",
    "#0",
    "★",
]


def _find_footer_line(dump: list[str], label: str) -> tuple[int, str]:
    """Находит строку с footer hotkeys.

    Возвращает (индекс, строка).
    Ищем строку, содержащую ожидаемый текст фазы.
    Если не нашли — ищем строку с [ENTER]/[ESC] в последних 10 строках.
    """
    expected = PHASE_FOOTER_TEXT.get(label, "")
    if not expected:
        return -1, ""

    # Ищем точное совпадение
    for i, line in enumerate(dump):
        if expected in line:
            return i, line

    # Fallback: ищем строку с хоткеями в последних 10 строках
    for i in range(max(0, len(dump) - 10), len(dump) - 1):
        line = dump[i]
        if "[ENTER]" in line or "[ESC]" in line:
            return i, line

    return -1, ""


def _get_footer_region(dump: list[str], footer_idx: int) -> list[str]:
    """Возвращает footer-регион (1-2 строки вокруг footer)."""
    if footer_idx < 0:
        return []
    region = [dump[footer_idx]]
    if footer_idx > 0:
        region.append(dump[footer_idx - 1])
    return region


class TestFooterIntegrity:
    """Проверка целостности footer для всех 11 фаз."""

    @pytest.mark.parametrize("label", [k for k in PHASE_FOOTER_TEXT if k not in ("00_boot", "01_menu")])
    def test_footer_exists(self, label: str) -> None:
        """Footer существует в дампе."""
        dump = _render_phase(label)
        idx, line = _find_footer_line(dump, label)
        assert idx >= 0, f"{label}: footer не найден"
        assert line.strip(), f"{label}: footer пуст"

    @pytest.mark.parametrize("label", [k for k in PHASE_FOOTER_TEXT if k not in ("00_boot", "01_menu")])
    def test_footer_no_forbidden_substrings(self, label: str) -> None:
        """В footer-регионе нет запрещённых подстрок."""
        dump = _render_phase(label)
        idx, footer_line = _find_footer_line(dump, label)
        assert idx >= 0, f"{label}: footer не найден"
        region = _get_footer_region(dump, idx)
        footer_text = " ".join(region)
        for forbidden in FORBIDDEN_IN_FOOTER:
            assert forbidden not in footer_text, (
                f"{label}: footer-регион содержит '{forbidden}': {footer_text[:80]}"
            )

    @pytest.mark.parametrize("label", [k for k in PHASE_FOOTER_TEXT if k not in ("00_boot", "01_menu")])
    def test_footer_has_expected_text(self, label: str) -> None:
        """Footer содержит ожидаемый текст для фазы."""
        dump = _render_phase(label)
        idx, footer_line = _find_footer_line(dump, label)
        expected = PHASE_FOOTER_TEXT.get(label, "")
        if expected:
            assert expected in footer_line, (
                f"{label}: footer не содержит '{expected}'"
            )

    @pytest.mark.parametrize("label", [k for k in PHASE_FOOTER_TEXT if k not in ("00_boot", "01_menu")])
    def test_message_not_in_footer_region(self, label: str) -> None:
        """Ни одна строка сообщения не пересекает footer-регион."""
        dump = _render_phase(label)
        idx, footer_line = _find_footer_line(dump, label)
        if idx < 0:
            return  # menu без footer
        region = _get_footer_region(dump, idx)
        for line in region:
            for forbidden in FORBIDDEN_IN_FOOTER:
                assert forbidden not in line, (
                    f"{label}: footer-region '{line[:50]}' содержит '{forbidden}'"
                )


class TestInputErrorSpecific:
    """Специфичные тесты для 08_input_error."""

    def test_08_error_not_in_footer(self) -> None:
        """Ошибка не рисуется в footer строке."""
        dump = _render_phase("08_input_error")
        idx, footer_line = _find_footer_line(dump, "08_input_error")
        assert "!!" not in footer_line, "Ошибка '!!' в footer строке"
        assert "НЕ НАЙДЕН" not in footer_line, "Ошибка 'НЕ НАЙДЕН' в footer строке"

    def test_08_input_preserved(self) -> None:
        """Input содержит введённый текст после ошибки."""
        dump = _render_phase("08_input_error")
        found = False
        for line in dump:
            if "ВАШ ХОД:" in line and "СИДНЕЙ" in line:
                found = True
                break
        assert found, "Поле ввода не содержит 'СИДНЕЙ'"

    def test_08_error_appears_once(self) -> None:
        """Строка 'ERR 0x12' встречается ровно один раз."""
        dump = _render_phase("08_input_error")
        full_text = "\n".join(dump)
        count = full_text.count("ERR 0x12")
        assert count == 1, f"'ERR 0x12' встречается {count} раз(а), ожидаем 1"
