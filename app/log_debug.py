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
import tempfile
from datetime import datetime

from .paths import get_app_dir

LOG_FILENAME = "citygame.log"
# Дубль критических ошибок в системном временном каталоге
# (review-0002 finding 3): если каталог рядом с exe не записываем
# (установка в Program Files), log_debug молча проглотит OSError —
# пользователь получил бы тихий выход без диагностики.
CRITICAL_LOG_FILENAME = "citygame_critical.log"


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


def log_critical(message: str) -> None:
    """Критическая ошибка: лог рядом с exe + дубль в %TEMP%.

    Не бросает исключений. Дубль в системном временном каталоге
    гарантирует, что сообщение доживёт до диагностики даже при
    неписемом каталоге рядом с exe (review-0002 finding 3).
    """
    log_debug(message)
    try:
        path = os.path.join(tempfile.gettempdir(), CRITICAL_LOG_FILENAME)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {message}\n")
    except OSError:
        pass
