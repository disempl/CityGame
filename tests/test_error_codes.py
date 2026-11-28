"""Тесты для Error Directory-style кодов ошибок (Step 5).

Проверяют:
- Маппинг ошибок -> коды
- Стилизованные сообщения
- Журнал содержит коды
"""

import pytest

from app.controller import (
    format_error_code,
    ERROR_CODES,
    LOG_OK,
    LOG_ERR,
    LOG_LIE,
    LOG_MISS,
)


class TestErrorCodesMapping:
    """Тест: конкретные ошибки дают конкретные коды."""

    def test_err_0x12_city_not_found(self):
        """Город не найден -> ERR 0x12."""
        result = format_error_code('!! "СИДНЕЙ" НЕ НАЙДЕН В БАЗЕ.')
        assert "ERR 0x12" in result
        assert "ОБЪЕКТ НЕ НАЙДЕН В РЕЕСТРЕ" in result

    def test_err_0x18_already_used(self):
        """Город уже использован -> ERR 0x18."""
        result = format_error_code("ЭТОТ ГОРОД УЖЕ ИСПОЛЬЗОВАЛСЯ")
        assert "ERR 0x18" in result
        assert "ЗАПИСЬ УЖЕ ОБРАБОТАНА" in result

    def test_err_0x21_wrong_letter(self):
        """Несоответствие буквы -> ERR 0x21."""
        result = format_error_code("ГОРОД ДОЛЖЕН НАЧИНАТЬСЯ НА БУКВУ А")
        assert "ERR 0x21" in result
        assert "НЕСОВПАДЕНИЕ ТОПОЛОГИЧЕСКОГО КОДА" in result

    def test_err_0x33_wrong_accusation(self):
        """Ошибочное обвинение -> ERR 0x33."""
        result = format_error_code("ОБВИНЕНИЕ НЕ ПОДТВЕРДИЛОСЬ")
        assert "ERR 0x33" in result
        assert "ПРОТОКОЛ ЛОЖНОГО ОБВИНЕНИЯ" in result

    def test_warn_0x42_lie_missed(self):
        """Пропущенная ложь -> WARN 0x42."""
        result = format_error_code("РОБОТ СОВРАЛ: Москва")
        assert "WARN 0x42" in result
        assert "ОБНАРУЖЕНА АНОМАЛИЯ В ОТВЕТЕ" in result

    def test_unknown_error_passthrough(self):
        """Неизвестная ошибка проходит без изменений."""
        result = format_error_code("НЕИЗВЕСТНАЯ ОШИБКА")
        assert result == "НЕИЗВЕСТНАЯ ОШИБКА"


class TestErrorCodesInJournal:
    """Тест: журнал содержит коды ошибок."""

    def test_error_code_format(self):
        """Проверяем что все коды в формате ERR/WARN 0xNN."""
        for pattern, (code, desc) in ERROR_CODES.items():
            assert code.startswith("ERR 0x") or code.startswith("WARN 0x")
            # Код должен быть 2-х значным hex
            hex_part = code.split("0x")[1]
            assert len(hex_part) == 2
            int(hex_part, 16)  # должен парситься

    def test_all_error_patterns_defined(self):
        """Все 5 паттернов определены."""
        assert len(ERROR_CODES) >= 5
        assert "НЕ НАЙДЕН" in ERROR_CODES
        assert "УЖЕ ИСПОЛЬЗОВАЛ" in ERROR_CODES
        assert "ДОЛЖЕН НАЧИНАТЬСЯ" in ERROR_CODES
        assert "НЕ ПОДТВЕРДИЛ" in ERROR_CODES
        assert "СОВРАЛ" in ERROR_CODES


class TestLogStatusConstants:
    """Тест: константы статусов журнала."""

    def test_log_ok(self):
        assert LOG_OK == "OK   "

    def test_log_err(self):
        assert LOG_ERR == "ERR  "

    def test_log_lie(self):
        assert LOG_LIE == "LIE  "

    def test_log_miss(self):
        assert LOG_MISS == "MISS "
