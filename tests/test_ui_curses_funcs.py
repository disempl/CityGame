"""Тесты для вспомогательных функций ui_curses.py (без реального curses)."""

import unittest
from ui.curses_ui import lives_bar, lives_color, wrap_text


class TestLivesBar(unittest.TestCase):
    """Визуальная шкала жизней."""

    def test_all_fully_filled(self) -> None:
        self.assertEqual(
            lives_bar(3, 3, "♥", "·"),
            "♥ ♥ ♥"
        )

    def test_half_filled(self) -> None:
        self.assertEqual(
            lives_bar(2, 3, "♥", "·"),
            "♥ ♥ ·"
        )

    def test_no_lives(self) -> None:
        self.assertEqual(
            lives_bar(0, 3, "♥", "·"),
            "· · ·"
        )

    def test_single_life(self) -> None:
        self.assertEqual(
            lives_bar(1, 1, "♥", "·"),
            "♥"
        )

    def test_clamp_negative(self) -> None:
        self.assertEqual(
            lives_bar(-1, 3, "♥", "·"),
            "· · ·"
        )

    def test_clamp_over_maximum(self) -> None:
        self.assertEqual(
            lives_bar(5, 3, "♥", "·"),
            "♥ ♥ ♥"
        )

    def test_ascii_symbols(self) -> None:
        self.assertEqual(
            lives_bar(2, 3, "#", "."),
            "# # ."
        )

    def test_empty_if_maximum_zero(self) -> None:
        self.assertEqual(lives_bar(0, 0, "♥", "·"), "")


class TestLivesColor(unittest.TestCase):
    """Цвет по остатку жизней."""

    def test_three_or_more_green(self) -> None:
        self.assertEqual(lives_color(3), "green")
        self.assertEqual(lives_color(5), "green")
        self.assertEqual(lives_color(10), "green")

    def test_two_yellow(self) -> None:
        self.assertEqual(lives_color(2), "yellow")

    def test_one_red(self) -> None:
        self.assertEqual(lives_color(1), "red")

    def test_zero_red(self) -> None:
        self.assertEqual(lives_color(0), "red")


class TestWrapText(unittest.TestCase):
    """Разбиение текста на строки ограниченной ширины."""

    def test_empty_text(self) -> None:
        self.assertEqual(wrap_text("", 20), [""])

    def test_short_text(self) -> None:
        self.assertEqual(wrap_text("Привет мир", 20), ["Привет мир"])

    def test_long_text_wraps(self) -> None:
        result = wrap_text("Очень длинный текст который нужно разбить", 10)
        self.assertTrue(len(result) > 1)
        for line in result:
            self.assertLessEqual(len(line), 10)

    def test_single_word_longer_than_width(self) -> None:
        result = wrap_text("супердлинное", 5)
        self.assertEqual(result, ["супердлинное"])

    def test_multiple_words_fit(self) -> None:
        result = wrap_text("А Б В", 20)
        self.assertEqual(result, ["А Б В"])

    def test_words_split_at_width(self) -> None:
        result = wrap_text("АБ ВГ ДЕ", 5)
        self.assertTrue(len(result) > 0)

    def test_empty_list_words(self) -> None:
        # Текст состоит только из пробелов
        result = wrap_text("   ", 20)
        self.assertEqual(result, [""])

    def test_wrap_preserves_word_order(self) -> None:
        result = wrap_text("раз два три четыре пять", 10)
        full_text = " ".join(result)
        self.assertEqual(full_text, "раз два три четыре пять")


if __name__ == "__main__":
    unittest.main()
