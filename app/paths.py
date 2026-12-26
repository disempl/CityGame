"""Пути пользовательских данных и атомарная запись JSON (баги F-09).

F-09: относительные пути «savegame.json»/«settings.json» зависели от
«рабочей папки» ярлыка — сохранения «пропадали». Теперь каталог данных
детерминирован: frozen-сборка (PyInstaller) — каталог рядом с exe,
разработка — каталог проекта.

Атомарная запись: savegame пишется каждый ход; обрыв записи (выключение,
нехватка места) обрезал файл — «ПРОДОЛЖИТЬ» исчезал. Пишем во временный
файл и заменяем через os.replace (атомарен на одной томи Windows).
"""

from __future__ import annotations

import json
import os
import sys


def get_app_dir() -> str:
    """Каталог пользовательских данных (сохранения, настройки).

    Frozen-сборка: каталог рядом с exe, чтобы ярлык с любой
    «рабочей папкой» не терял сохранения (F-09).
    Разработка (python -m app): каталог проекта — родитель app/.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def atomic_write_json(path: str, data) -> None:
    """Пишет JSON атомарно: temp-файл в той же директории + os.replace.

    os.replace атомарен в пределах одного тома: читатель видит либо
    старый файл, либо новый целиком — обрезка исключена (F-09).
    flush+fsync перед replace — данные на диске до переименования
    (review-0002 finding 2). При ошибке сериализации temp-файл
    удаляется, мусорный .tmp не остаётся.
    """
    tmp_path = f"{path}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise
    os.replace(tmp_path, path)
