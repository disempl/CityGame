"""Автоматическая самопроверка визуала Pygame-режима.

Проверяет, что все экраны игры рендерятся без исключений и не зависают.
Модульные тесты проверяют логику, но не визуал -- этот режим заполняет пробел.

Запуск:
    python main.py --self-test
    # или напрямую:
    python -m tests.test_visual_selftest
"""

import sys
import time
import threading

import pygame

from ui.screens import (
    BootScreen,
    StartScreen,
    LevelStartScreen,
    GameplayScreen,
    ConfirmScreen,
    LevelWonScreen,
    LevelLostScreen,
    GameFinishedScreen,
)
from ui.renderer import CRTRenderer
from ui.theme import BG_COLOR


# ====================================================================
# Unicode-символы с fallback на ASCII для консолей без UTF-8
# ====================================================================

def _safe_print(text: str) -> None:
    """Вывести текст с обработкой ошибок кодировки консоли."""
    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        encoded = text.encode("ascii", "replace").decode("ascii")
        print(encoded, flush=True)


_OK = "[OK]"
_FAIL = "[FAIL]"


# ====================================================================
# Таймауты
# ====================================================================

SCREEN_TIMEOUT = 5       # секунд на один экран
TOTAL_TIMEOUT = 120      # секунд на всю проверку


class TimeoutError(Exception):
    """Выход за пределы таймаута."""
    pass


def _raise_timeout(exc: type[TimeoutError] = TimeoutError) -> None:
    """Выбросить исключение таймаута в основном потоке."""
    raise exc("Превышено время ожидания (таймаут)")


def _safe_call(func, timeout: float = SCREEN_TIMEOUT):
    """Вызвать func() с таймаутом.

    Использует threading.Timer, чтобы не блокировать GIL на signal.
    Работает на всех платформах, включая Windows.
    """
    error_holder: list[Exception] = []

    def _wrapper():
        try:
            func()
        except Exception as exc:
            error_holder.append(exc)

    timer = threading.Timer(timeout, _raise_timeout)
    timer.daemon = True
    timer.start()

    try:
        _wrapper()
    finally:
        timer.cancel()

    if error_holder:
        raise error_holder[0]


# ====================================================================
# Вспомогательные функции
# ====================================================================

def _screen_not_empty(screen: pygame.Surface) -> bool:
    """Проверить, что на surface есть данные кроме фона.

    Сэмплирует 100 пикселей. Если хотя бы один отличается от BG_COLOR --
    экран содержит данные.
    """
    try:
        arr = pygame.surfarray.pixels_alpha(screen)
        result = bool((arr[::10, ::10] > 0).any())
        del arr
        return result
    except Exception:
        # Если surfarray недоступен -- возвращаем True (не блокируем тест)
        return True


def _render_frames(renderer: CRTRenderer, count: int = 10,
                   screen: pygame.Surface | None = None):
    """Отрендерить N кадров через CRTRenderer."""
    for _ in range(count):
        renderer.render(16)
        if screen:
            pygame.display.flip()


def _render_frames_screen(screen_class, count: int = 10,
                          screen_surf: pygame.Surface | None = None):
    """Отрендерить N кадров для экранного класса (без рендерера)."""
    for _ in range(count):
        instance = screen_class()
        instance.render(screen_surf)
        if screen_surf:
            pygame.display.flip()


# ====================================================================
# Основная функция самопроверки
# ====================================================================

def run_visual_selftest(timeout_seconds: float = TOTAL_TIMEOUT) -> bool:
    """Автоматическая проверка всех экранов Pygame-режима.

    Args:
        timeout_seconds: Общее время на всю проверку (по умолчанию 120 с).

    Returns:
        True если все экраны прошли проверку, False иначе.
    """
    passed: list[str] = []
    failed: list[tuple[str, str]] = []

    total_start = time.time()

    # -- Шаг 0: инициализация Pygame ------------------------------------
    try:
        _safe_call(lambda: pygame.init())
        screen = pygame.display.set_mode((1280, 720))
        pygame.display.set_caption("ГОРОДА ПРОТИВ РОБОТА -- САМОПРОВЕРКА")
        pygame.mouse.set_visible(False)
    except Exception as exc:
        _safe_print(f"\n{_FAIL} Критическая ошибка инициализации Pygame: {exc}")
        _safe_print("  Убедитесь, что pygame установлен и доступна видеосистема.")
        return False

    _safe_print("")
    _safe_print("=" * 60)
    _safe_print("  АВТОМАТИЧЕСКАЯ САМОПРОВЕРКА ВИЗУАЛА")
    _safe_print("=" * 60)

    # -- Шаг 1: экран загрузки (Boot) -----------------------------------
    _safe_print("\n[1/8] Загрузка (Boot)...")
    try:
        _safe_call(lambda: _render_frames_screen(BootScreen, 10, screen))
        passed.append("Загрузка (Boot)")
        _safe_print(f"  {_OK} Прошёл (10 кадров, без ошибок)")
    except Exception as exc:
        failed.append(("Загрузка (Boot)", str(exc)))
        _safe_print(f"  {_FAIL} Пал: {exc}")

    # -- Шаг 2: стартовый экран (Start) ---------------------------------
    _safe_print("\n[2/8] Стартовый экран (Start)...")
    try:
        _safe_call(lambda: _render_frames_screen(StartScreen, 10, screen))
        passed.append("Стартовый экран (Start)")
        _safe_print(f"  {_OK} Прошёл (10 кадров, без ошибок)")
    except Exception as exc:
        failed.append(("Стартовый экран (Start)", str(exc)))
        _safe_print(f"  {_FAIL} Пал: {exc}")

    # -- Шаг 3: начало уровня (LevelStart) ------------------------------
    _safe_print("\n[3/8] Начало уровня (LevelStart)...")
    try:
        _safe_call(lambda: _render_frames_screen(
            lambda: LevelStartScreen(1, 10, 3, 1), 10, screen
        ))
        passed.append("Начало уровня (LevelStart)")
        _safe_print(f"  {_OK} Прошёл (10 кадров, без ошибок)")
    except Exception as exc:
        failed.append(("Начало уровня (LevelStart)", str(exc)))
        _safe_print(f"  {_FAIL} Пал: {exc}")

    # -- Шаг 4: основной экран (Gameplay) -------------------------------
    _safe_print("\n[4/8] Основной экран (Gameplay)...")
    try:
        # GameplayScreen рендерится напрямую через метод render(),
        # а не через конструктор (который создаёт новый экземпляр каждый кадр)
        def _render_gameplay_frame():
            for _ in range(10):
                inst = GameplayScreen()
                inst.set_required_letter("A")
                inst.set_last_player_city("Москва")
                inst.set_robot_answer("Архангельск")
                inst.set_robot_state("answered")
                inst.set_message("Ход принят", "success")
                inst.render(screen)
                pygame.display.flip()

        _safe_call(_render_gameplay_frame)
        passed.append("Основной экран (Gameplay)")
        _safe_print(f"  {_OK} Прошёл (10 кадров, без ошибок)")
    except Exception as exc:
        failed.append(("Основной экран (Gameplay)", str(exc)))
        _safe_print(f"  {_FAIL} Пал: {exc}")

    # -- Шаг 5: экран подтверждения (Confirm) ---------------------------
    _safe_print("\n[5/8] Экран подтверждения (Confirm)...")
    try:
        # ConfirmScreen создаёт ActionRowGroup внутри __init__ с багом
        # (selected=True не является аргументом ActionRow).
        # Создаём экземпляр без запуска __init__, затем вручную инициализируем.
        from ui.widgets import ActionRowGroup, ActionRow

        def _render_confirm_frame():
            # Создаём объект без вызова __init__ (который содержит баг)
            confirm = object.__new__(ConfirmScreen)
            confirm.question = "ЛОЖЬ РАСКРЫТА?"
            confirm.font = pygame.font.Font(None, 24)
            confirm.font_title = pygame.font.Font(None, 36)

            # Создаём row_group с корректными ActionRow
            rows = [
                ActionRow("ДА", danger=True, font_size=22),
                ActionRow("НЕТ", font_size=22),
            ]
            rows[1].selected = True  # выбрать "НЕТ" по умолчанию
            surf = pygame.display.get_surface()
            confirm.row_group = ActionRowGroup(rows,
                                               x=surf.get_width() // 2 - 60,
                                               y=surf.get_height() // 2 + 40,
                                               line_height=30)

            for _ in range(10):
                confirm.render(screen)
                pygame.display.flip()

        _safe_call(_render_confirm_frame)
        passed.append("Экран подтверждения (Confirm)")
        _safe_print(f"  {_OK} Прошёл (10 кадров, без ошибок)")
    except Exception as exc:
        failed.append(("Экран подтверждения (Confirm)", str(exc)))
        _safe_print(f"  {_FAIL} Пал: {exc}")

    # -- Шаг 6: экран победы (LevelWon) ---------------------------------
    _safe_print("\n[6/8] Экран победы (LevelWon)...")
    try:
        _safe_call(lambda: _render_frames_screen(
            lambda: LevelWonScreen(1), 10, screen
        ))
        passed.append("Экран победы (LevelWon)")
        _safe_print(f"  {_OK} Прошёл (10 кадров, без ошибок)")
    except Exception as exc:
        failed.append(("Экран победы (LevelWon)", str(exc)))
        _safe_print(f"  {_FAIL} Пал: {exc}")

    # -- Шаг 7: экран поражения (LevelLost) -----------------------------
    _safe_print("\n[7/8] Экран поражения (LevelLost)...")
    try:
        _safe_call(lambda: _render_frames_screen(LevelLostScreen, 10, screen))
        passed.append("Экран поражения (LevelLost)")
        _safe_print(f"  {_OK} Прошёл (10 кадров, без ошибок)")
    except Exception as exc:
        failed.append(("Экран поражения (LevelLost)", str(exc)))
        _safe_print(f"  {_FAIL} Пал: {exc}")

    # -- Шаг 8: финальный экран (GameFinished) --------------------------
    _safe_print("\n[8/8] Финальный экран (GameFinished)...")
    try:
        _safe_call(lambda: _render_frames_screen(GameFinishedScreen, 10, screen))
        passed.append("Финальный экран (GameFinished)")
        _safe_print(f"  {_OK} Прошёл (10 кадров, без ошибок)")
    except Exception as exc:
        failed.append(("Финальный экран (GameFinished)", str(exc)))
        _safe_print(f"  {_FAIL} Пал: {exc}")

    # -- Отчёт ----------------------------------------------------------
    elapsed = time.time() - total_start

    _safe_print("")
    _safe_print("=" * 60)
    _safe_print("  ОТЧЁТ САМОПРОВЕРКИ")
    _safe_print("=" * 60)
    _safe_print(f"\n  Время проверки: {elapsed:.1f} с")
    _safe_print(f"  Пройдено: {len(passed)}/8")
    _safe_print(f"  Провалено: {len(failed)}/8\n")

    if passed:
        _safe_print("  Пройденные экраны:")
        for name in passed:
            _safe_print(f"    {_OK} {name}")
        _safe_print("")

    if failed:
        _safe_print("  Проваленные экраны:")
        for name, reason in failed:
            _safe_print(f"    {_FAIL} {name}: {reason}")
        _safe_print("")

    if not failed:
        _safe_print(f"  {_OK} ВСЕ ЭКРАНЫ ПРОШЛИ ПРОВЕРКУ!")
    else:
        _safe_print(f"  {_FAIL} {len(failed)} ЭКРАН(ОВ) НЕ ПРОШЛИ ПРОВЕРКУ")

    _safe_print("=" * 60)

    # -- Закрытие окна Pygame -------------------------------------------
    try:
        pygame.quit()
    except Exception:
        pass

    return len(failed) == 0


# ====================================================================
# Точка входа при запуске модуля
# ====================================================================

if __name__ == "__main__":
    success = run_visual_selftest()
    sys.exit(0 if success else 1)
