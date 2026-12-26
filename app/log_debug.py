"""log_debug — отладочный вывод в лог-файл (ADR-0003).

Релизная сборка — windowed (без консоли): print из продакшн-пути
перенаправляется в logs/citygame.log рядом с каталогом данных
(get_app_dir). Диагностика ([SOUND], [ICON], ошибки ядра/рендера)
сохраняется, релизное окно остаётся чистым.

Функция не бросает исключений: проблемы логирования не должны
ронять игру.
"""

from __future__ import annotations

import os
from datetime import datetime

from .paths import get_app_dir

LOG_FILENAME = "citygame.log"


def log_debug(message: str) -> None:
    """Дописывает строку с меткой времени в logs/citygame.log."""
    try:
        path = os.path.join(get_app_dir(), "logs", LOG_FILENAME)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {message}\n")
    except OSError:
        # Логирование не должно ронять игру (ADR-0003): если файл
        # недоступен — молча пропускаем.
        pass