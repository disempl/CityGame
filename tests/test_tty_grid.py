"""Тесты TTYTextGrid — клеточная сетка."""

import pytest
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import pygame


class TestTTYTextGridBasic:
    """Базовые операции put и dump."""

    def test_put_and_dump_roundtrip(self):
        """put + dump возвращает исходный текст."""
        from app.tty_grid import TTYTextGrid
        import pygame
        pygame.init()
        font = pygame.font.Font(None, 20)

        grid = TTYTextGrid(20, 5)
        grid.put(0, 0, "ПРИВЕТ")
        grid.put(1, 0, "МИР")

        lines = grid.dump()
        assert lines[0].startswith("ПРИВЕТ")
        assert lines[1].startswith("МИР")
        assert len(lines) == 5

    def test_put_right(self):
        """put_right прижимает текст вправо."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(20, 3)
        grid.put_right(0, 5, "ABCD")  # 5 символов от правого края

        line = grid.dump()[0]
        # ABCD должно быть справа
        assert line.rstrip().endswith("ABCD")

    def test_center(self):
        """center центрирует текст."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(20, 3)
        grid.center(1, "X")

        line = grid.dump()[1]
        stripped = line.strip()
        assert stripped == "X"
        # X должен быть не у самого левого края
        idx = line.index("X")
        assert idx >= 1, f"X слишком близко к левому краю: '{line}'"


class TestTTYTextGridBounds:
    """Обрезка по границам."""

    def test_truncate_right(self):
        """put обрезает по правой границе."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(10, 3)
        grid.put(0, 7, "12345678")  # больше чем осталось

        line = grid.dump()[0]
        # dump делает rstrip, так что считаем непустые символолы
        filled = len(line.rstrip())
        assert filled <= 10
        assert filled >= 3  # хотя бы 3 символа заполнено (позиции 7,8,9)

    def test_put_out_of_bounds_row(self):
        """put при row >= rows не падает."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(10, 3)
        grid.put(100, 0, "OUT")  # далеко за пределами
        # dump должен вернуть пустые строки
        lines = grid.dump()
        assert all(l.strip() == "" for l in lines)

    def test_put_negative_row(self):
        """put при row < 0 не падает."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(10, 3)
        grid.put(-5, 0, "NEG")
        lines = grid.dump()
        assert all(l.strip() == "" for l in lines)


class TestTTYTextGridFrame:
    """Рамка из '+', '-', '|'."""

    def test_frame_corners(self):
        """Рамка имеет '+' в четырёх углах."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(20, 10)
        grid.frame(0, 0, 10, 20)

        lines = grid.dump()
        # Углы
        assert lines[0][0] == "+"
        assert lines[0][-1] == "+"
        assert lines[-1][0] == "+"
        assert lines[-1][-1] == "+"

    def test_frame_borders(self):
        """Рамка имеет '-' сверху/снизу и '|' слева/справа."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(30, 10)
        grid.frame(0, 0, 10, 30)

        lines = grid.dump()
        # Верхняя и нижняя линии содержат '-'
        assert "-" in lines[0]
        assert "-" in lines[-1]
        # Левый и правый столбцы содержат '|'
        for line in lines[1:-1]:
            if line.strip():
                assert line[0] == "|"
                assert line.rstrip()[-1] == "|"

    def test_frame_closed(self):
        """Рамка замкнута: углы '+' и стороны не пустые."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(20, 10)
        grid.frame(0, 0, 10, 20)

        lines = grid.dump()
        # Первая строка не пуста
        assert lines[0].strip()
        # Последняя строка не пуста
        assert lines[-1].strip()
        # Содержит '-' на горизонтали
        assert "-" in lines[0]


class TestTTYTextGridLastWritesWin:
    """Последняя запись побеждает в клетке."""

    def test_overwrite(self):
        """Два put в одну клетку — виден второй."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(10, 3)
        grid.put(0, 0, "ABC")
        grid.put(0, 0, "XY")

        line = grid.dump()[0]
        assert line.startswith("XY")

    def test_partial_overwrite(self):
        """Частичное перекрытие."""
        from app.tty_grid import TTYTextGrid

        grid = TTYTextGrid(10, 1)
        grid.put(0, 0, "HELLO")
        grid.put(0, 2, "XY")

        line = grid.dump()[0]
        # H E X Y O -> HEXYO...
        assert line[2] == "X"
        assert line[3] == "Y"
        assert line[4] == "O"


class TestTTYTextGridRender:
    """Render не падает и рисует зелёные пиксели."""

    def test_render_headless(self):
        """Render создаёт зелёные пиксели в headless surface."""
        from app.tty_grid import TTYTextGrid

        pygame.init()
        font = pygame.font.Font(None, 20)

        grid = TTYTextGrid(20, 5)
        grid.put(0, 0, "TEST")

        surface = pygame.Surface((400, 200))
        surface.fill((5, 5, 5))

        grid.render(surface, font, 0, 0, {})

        arr = pygame.surfarray.array3d(surface)
        # Должны быть не-чёрные пиксели
        r = arr[:, :, 0].astype(int)
        g = arr[:, :, 1].astype(int)
        b = arr[:, :, 2].astype(int)

        # Зелёные пиксели: G > R + 30 и G > B + 30
        green_mask = (g > r + 30) & (g > b + 30) & (g > 80)
        green_count = int(green_mask.sum())

        assert green_count > 0, (
            f"Render не создал зелёных пикселей, count={green_count}"
        )


class TestPutStyled:
    """Тесты put_styled."""

    def test_put_styled_colors(self):
        """put_styled кладёт несколько кусков разными цветами."""
        from app.tty_grid import TTYTextGrid
        from pygame import Color

        grid = TTYTextGrid(20, 3)
        green = Color(70, 255, 120)
        amber = Color(255, 180, 0)

        grid.put_styled(0, 0, [
            ("HELLO ", green),
            ("WORLD", amber),
        ])

        lines = grid.dump()
        line = lines[0]
        assert line.startswith("HELLO WORLD")

        # put_styled кладёт 2 сегмента подряд — проверяем что текст записан
        # и что второй сегмент начинается с ожидаемой позиции
        assert "HELLO " in line
        assert "WORLD" in line
        hello_idx = line.index("HELLO ")
        world_idx = line.index("WORLD")
        assert world_idx == hello_idx + len("HELLO "), (
            f"Сегменты не идут подряд: 'HELLO '={hello_idx}, 'WORLD'={world_idx}"
        )

    def test_put_styled_overwrite(self):
        """put_styled перезаписывает существующие клетки."""
        from app.tty_grid import TTYTextGrid
        from pygame import Color

        grid = TTYTextGrid(20, 1)
        green = Color(70, 255, 120)
        amber = Color(255, 180, 0)

        grid.put(0, 0, "AAAAAAAAAA")
        grid.put_styled(0, 2, [("XY", amber)])

        line = grid.dump()[0]
        assert line[2] == "X"
        assert line[3] == "Y"


class TestHlineDouble:
    """Тесты hline_double."""

    def test_hline_double_render(self):
        """hline_double рисует символ '='."""
        from app.tty_grid import TTYTextGrid
        from pygame import Color

        grid = TTYTextGrid(30, 3)
        green = Color(70, 255, 120)

        grid.hline_double(0, 0, 10, fg=green)

        lines = grid.dump()
        line = lines[0]
        assert "═" in line
        assert line[:10].count("═") == 10

    def test_hline_double_colors(self):
        """hline_double рисует символ '=' определённой длины."""
        from app.tty_grid import TTYTextGrid
        from pygame import Color

        grid = TTYTextGrid(30, 3)
        amber = Color(255, 180, 0)

        grid.hline_double(0, 5, 15, fg=amber)

        lines = grid.dump()
        line = lines[0]
        # Должно быть 10 символов '=' от col 5 до col 14
        assert line[5:15] == "══════════", (
            f"Ожидалось 10 '=', получено: '{line[5:15]}'"
        )
