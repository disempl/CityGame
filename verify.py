#!/usr/bin/env python3
"""
verify.py — Единый скрипт проверки проекта.

Запускает все проверки и выводит итоговый отчёт.
Используй эту команду перед тем, как сказать "готово".

Запуск:
    python verify.py
    python verify.py --skip-visual   # без проверки визуала (быстрее)
    python verify.py --quick         # только модульные тесты (самый быстрый)
"""

import subprocess
import sys
import os
import time
from pathlib import Path

# Цвета для вывода
class Colors:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    BOLD = "\033[1m"
    RESET = "\033[0m"


def print_header(text):
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'=' * 60}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}  {text}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'=' * 60}{Colors.RESET}\n")


def print_result(name, passed, details=""):
    icon = f"{Colors.GREEN}✓{Colors.RESET}" if passed else f"{Colors.RED}✗{Colors.RESET}"
    status = f"{Colors.GREEN}OK{Colors.RESET}" if passed else f"{Colors.RED}FAIL{Colors.RESET}"
    print(f"  {icon} {name}: {status}")
    if details:
        print(f"    {details}")


def run_command(cmd, description, timeout=120):
    """Запускает команду и возвращает (успех, вывод)."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=isinstance(cmd, str),
        )
        success = result.returncode == 0
        output = result.stdout + result.stderr
        return success, output
    except subprocess.TimeoutExpired:
        return False, f"Таймаут: {description} занял больше {timeout} секунд"
    except Exception as e:
        return False, f"Ошибка: {e}"


def check_module_tests():
    """Шаг 1: Модульные тесты."""
    print_header("Шаг 1. Модульные тесты")
    
    success, output = run_command(
        [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short"],
        "Модульные тесты",
        timeout=60,
    )
    
    # Подсчёт результатов
    if success:
        # Ищем строку с результатами
        for line in output.split("\n"):
            if "passed" in line.lower():
                print_result("Модульные тесты", True, line.strip())
                return True
    
    print_result("Модульные тесты", False)
    # Выводим последние 20 строк ошибки
    error_lines = output.strip().split("\n")[-20:]
    for line in error_lines:
        print(f"    {line}")
    
    return False


def check_visual_selftest():
    """Шаг 2: Самопроверка визуала."""
    print_header("Шаг 2. Самопроверка визуала (--self-test)")
    
    success, output = run_command(
        [sys.executable, "main.py", "--self-test"],
        "Самопроверка визуала",
        timeout=60,
    )
    
    if success:
        print_result("Самопроверка визуала", True, "Все экраны прошли")
        return True
    else:
        print_result("Самопроверка визуала", False)
        error_lines = output.strip().split("\n")[-10:]
        for line in error_lines:
            print(f"    {line}")
        return False


def check_renderer_integration():
    """Шаг 3: Интеграционные тесты рендерера."""
    print_header("Шаг 3. Интеграционные тесты рендерера")
    
    test_file = Path("tests/test_renderer_integration.py")
    if not test_file.exists():
        print_result(
            "Интеграционные тесты рендерера",
            False,
            "Файл tests/test_renderer_integration.py не найден",
        )
        return False
    
    success, output = run_command(
        [sys.executable, "-m", "pytest", "tests/test_renderer_integration.py", "-v"],
        "Интеграционные тесты рендерера",
        timeout=60,
    )
    
    if success:
        print_result("Интеграционные тесты рендерера", True)
        return True
    else:
        print_result("Интеграционные тесты рендерера", False)
        error_lines = output.strip().split("\n")[-10:]
        for line in error_lines:
            print(f"    {line}")
        return False


def check_data_files():
    """Шаг 4: Проверка файлов данных."""
    print_header("Шаг 4. Файлы данных")
    
    all_ok = True
    
    # Города
    cities_path = Path("data/cities_ru.txt")
    if cities_path.exists():
        with open(cities_path, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        print_result("База городов", True, f"{len(lines)} записей")
    else:
        print_result("База городов", False, "Файл не найден")
        all_ok = False
    
    # Фейки
    fakes_path = Path("data/fakes_ru.txt")
    if fakes_path.exists():
        with open(fakes_path, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        print_result("База фейков", True, f"{len(lines)} записей")
    else:
        print_result("База фейков", False, "Файл не найден (будет использоваться генератор)")
    
    # Шрифт
    font_path = Path("data/font.ttf")
    if font_path.exists():
        size_kb = font_path.stat().st_size / 1024
        print_result("Шрифт", True, f"{size_kb:.0f} КБ")
    else:
        print_result("Шрифт", False, "Файл не найден")
        all_ok = False
    
    # Звуки
    sounds_dir = Path("assets/sounds")
    if sounds_dir.exists():
        sound_files = list(sounds_dir.glob("*.wav")) + list(sounds_dir.glob("*.ogg"))
        print_result("Звуковые файлы", True, f"{len(sound_files)} файлов")
    else:
        print_result("Звуковые файлы", False, "Папка не найдена")
        all_ok = False
    
    return all_ok


def check_no_migrated_files():
    """Шаг 5: Проверка, что нет удалённых файлов."""
    print_header("Шаг 5. Проверка структуры")
    
    forbidden_files = [
        "ui_pygame.py",
        "ui_state.py",
        "ui_curses.py",
        "generate_sound_stubs.py",
        "test_crt_quick.py",
        "test_crt_integration.py",
    ]
    
    forbidden_dirs = [
        ".gigacode_vsc",
    ]
    
    all_ok = True
    
    for f in forbidden_files:
        if Path(f).exists():
            print_result(f"Файл {f}", False, "Должен быть удалён")
            all_ok = False
    
    for d in forbidden_dirs:
        if Path(d).exists():
            print_result(f"Папка {d}", False, "Должна быть удалена")
            all_ok = False
    
    if all_ok:
        print_result("Структура проекта", True, "Мусорных файлов нет")
    
    return all_ok


def check_log_files():
    """Шаг 6: Проверка логов."""
    print_header("Шаг 6. Логи")
    
    log_dir = Path("logs")
    if log_dir.exists():
        log_files = list(log_dir.glob("*.log"))
        if log_files:
            for lf in log_files:
                size_kb = lf.stat().st_size / 1024
                print(f"  {lf.name}: {size_kb:.1f} КБ")
            print_result("Логи", True, f"{len(log_files)} файлов")
        else:
            print_result("Логи", True, "Логов нет (нормально, если не было запуска с --verbose)")
    else:
        print_result("Логи", True, "Папка logs/ не создана (нормально)")
    
    return True


def main():
    start_time = time.time()
    
    # Парсинг аргументов
    skip_visual = "--skip-visual" in sys.argv
    quick = "--quick" in sys.argv
    
    print(f"\n{Colors.BOLD}ПРОВЕРКА ПРОЕКТА CityGame{Colors.RESET}")
    print(f"Время: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    if quick:
        print(f"Режим: {Colors.YELLOW}быстрый (только модульные тесты){Colors.RESET}")
    elif skip_visual:
        print(f"Режим: {Colors.YELLOW}без проверки визуала{Colors.RESET}")
    else:
        print(f"Режим: {Colors.GREEN}полный{Colors.RESET}")
    
    results = {}
    
    # Шаг 1: Модульные тесты (всегда)
    results["Модульные тесты"] = check_module_tests()
    
    if not quick:
        # Шаг 2: Самопроверка визуала
        if not skip_visual:
            results["Самопроверка визуала"] = check_visual_selftest()
        
        # Шаг 3: Интеграционные тесты рендерера
        results["Интеграционные тесты рендерера"] = check_renderer_integration()
    
    # Шаг 4: Файлы данных (всегда)
    results["Файлы данных"] = check_data_files()
    
    # Шаг 5: Структура проекта (всегда)
    results["Структура проекта"] = check_no_migrated_files()
    
    # Шаг 6: Логи (всегда)
    results["Логи"] = check_log_files()
    
    # Итоговый отчёт
    elapsed = time.time() - start_time
    
    print_header("ИТОГОВЫЙ ОТЧЁТ")
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    
    for name, result in results.items():
        print_result(name, result)
    
    print()
    
    if passed == total:
        print(f"  {Colors.GREEN}{Colors.BOLD}ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ ({passed}/{total}){Colors.RESET}")
        print(f"  Время: {elapsed:.1f} сек")
        print(f"\n  {Colors.GREEN}Можно говорить «готово».{Colors.RESET}\n")
        return 0
    else:
        print(f"  {Colors.RED}{Colors.BOLD}ЕСТЬ ПРОБЛЕМЫ ({passed}/{total} прошло){Colors.RESET}")
        print(f"  Время: {elapsed:.1f} сек")
        print(f"\n  {Colors.RED}НЕ говори «готово», пока не исправишь проблемы.{Colors.RESET}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())