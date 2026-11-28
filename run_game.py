"""Entry point для сборки Windows .exe через PyInstaller.

Тонкая обёртка над app.__main__.main(). Игровую логику НЕ дублирует.
Dev-запуск остаётся: python -m app
Собранный exe запускает этот файл как точку входа.
"""
import sys

from app.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
