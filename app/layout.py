"""LayoutBox — рамка нарисованного текстового элемента для проверки наложений."""

__slots__ = ("text", "x", "y", "width", "height", "zone")


class LayoutBox:
    """Рамка нарисованного текстового элемента для проверки наложений."""

    __slots__ = ("text", "x", "y", "width", "height", "zone")

    def __init__(
        self,
        text: str,
        x: int,
        y: int,
        width: int,
        height: int,
        zone: str,
    ) -> None:
        self.text = text
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.zone = zone

    def intersect_rect(self) -> tuple[int, int, int, int]:
        """Возвращает прямоугольник (x, y, w, h) для проверки пересечений."""
        return (self.x, self.y, self.width, self.height)
