"""Точка входа Pygame-интерфейса.

Запуск:
    python -m app

Создаёт окно, контроллер, рендерер и запускает игровой цикл.
Никаких потоков, никаких game.run().
"""

import sys
import os
import random

import pygame

from .theme import Theme
from .fonts import FontManager
from .controller import Controller
from .renderer import Renderer
from .effects import CRTEffects
from .sound_manager import SoundManager
from .sound_events import get_sound_for_event
from .settings import SettingsManager
from .save_manager import SaveManager
from .version import VERSION
from .log_debug import log_debug, log_critical

from core.database import CityDatabase
from core.game import Game

# F-02 (фикс): pygame 2.6.1 не даёт event.repeat у KEYDOWN — в
# src_c/event.c key-событие получает только unicode/key/mod/scancode.
# Старая проверка `event.repeat` валила на любом нажатии клавиши
# (AttributeError → критическая ошибка → окно закрывается).
# Автоповтор ловим по интервалу: тот же ключ быстрее
# AUTO_REPEAT_GAP_SEC после предыдущего нажатия — автоповтор.
# Типематика Windows даёт ~30 мс между повторами, ручной
# дабл-тап — не быстрее 80 мс.
AUTO_REPEAT_GAP_SEC = 0.05


def _is_key_repeat(
    key: int, prev_key: int | None, prev_t: float, now: float
) -> bool:
    """True, если `key` пришёл быстрее AUTO_REPEAT_GAP_SEC после
    предыдущего нажатия того же ключа (автоповтор)."""
    return (
        prev_key is not None
        and key == prev_key
        and (now - prev_t) < AUTO_REPEAT_GAP_SEC
    )


def process_input_events(
    events,
    controller: Controller,
    sound_manager: SoundManager | None,
    repeat_state: dict,
) -> bool:
    """Обрабатывает события ввода (QUIT, KEYDOWN, TEXTINPUT) — вводная
    часть игрового цикла.

    Вынесено из main(), чтобы headless-сценарии
    (tools/controller_scenarios.py, карточка 0007 подзадача «в») прогоняли
    тот же код-путь, что и реальный цикл. Урок F-02: цикл событий не был
    покрыт автоматикой, и exe падал на первом нажатии клавиши.

    Args:
        events: итерируемый набор pygame-событий (остальные типы
            игнорируются).
        controller: контроллер игры.
        sound_manager: SoundManager или None (звук опционален).
        repeat_state: мутабельный dict {"last_key", "last_key_t"} —
            состояние детектора автоповтора между вызовами.

    Returns:
        False если игра должна завершиться (QUIT или выход через ESC),
        иначе True.
    """
    for event in events:
        if event.type == pygame.QUIT:
            return False

        if event.type == pygame.KEYDOWN:
            # Повтор клавиши (удержание): разрешён только
            # Backspace — им удобно стирать текст. Остальные
            # клавиши гасим, иначе зажатая «1» сжигает жизни
            # пачкой (баг F-02).
            # У pygame 2.6.1 нет event.repeat — детект по
            # интервалу (см. _is_key_repeat).
            now = pygame.time.get_ticks() / 1000.0
            is_repeat = _is_key_repeat(
                event.key,
                repeat_state["last_key"],
                repeat_state["last_key_t"],
                now,
            )
            repeat_state["last_key"] = event.key
            repeat_state["last_key_t"] = now
            if is_repeat and event.key != pygame.K_BACKSPACE:
                continue
            try:
                # _handle_keydown возвращает False только при выходе
                # через ESC (когда should_exit() уже True) — проверка
                # ниже покрывает этот путь, присваивание не нужно
                _handle_keydown(event, controller, None, sound_manager)
                if controller.should_exit():
                    return False
            except Exception as exc:
                controller.last_error = f"ОШИБКА ЯДРА: {exc}"
                log_debug(f"ОШИБКА ЯДРА: {exc}")

        elif event.type == pygame.TEXTINPUT:
            # Блокируем ввод во время ROBOT_THINKING
            if getattr(controller, "_robot_thinking_timer", 0) > 0:
                continue
            ch = event.text
            if len(ch) == 1:
                controller.add_char(ch)
                if sound_manager is not None and sound_manager.enabled:
                    sound_manager.play_key_press()
    return True


def main() -> None:
    clock = pygame.time.Clock()

    try:
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        screen = pygame.display.set_mode(
            (Theme.WIDTH, Theme.HEIGHT)
        )
        pygame.display.set_caption(f"Города против робота v{VERSION}")

        # D1: Устанавливаем иконку приложения (процедурно сгенерированная)
        _icon_path = os.path.join(
            os.path.dirname(__file__), "..", "assets", "icon.ico"
        )
        if os.path.exists(_icon_path):
            try:
                _icon_surf = pygame.image.load(_icon_path)
                pygame.display.set_icon(_icon_surf)
                log_debug(f"[ICON] set_icon: {_icon_surf.get_size()}")
            except Exception as e:
                log_debug(f"[ICON] Failed to set icon: {e}")
        else:
            log_debug(f"[ICON] icon.ico not found at {_icon_path}")

        theme = Theme
        fonts = FontManager()

        database = CityDatabase()
        # F-10: пустая база реальных городов — явная ошибка, а не
        # тихая деградация («любой город НЕ НАЙДЕН», мгновенный
        # «АРХИВ ИСТОЩЁН»). Smoke-тест build.ps1 ловит этот выход:
        # exe с пустой/отсутствующей data/ завершается сразу.
        if not database.real_cities:
            # ADR-0003: windowed-сборка не имеет консоли — сообщение
            # уходит в logs/citygame.log + дубль в %TEMP% (неписемый
            # каталог рядом с exe не должен давать тихий выход без
            # диагностики, review-0002 finding 3); smoke build.ps1
            # ловит этот выход.
            log_critical(
                "КРИТИЧЕСКАЯ ОШИБКА: база реальных городов пуста "
                f"(ожидался файл: {database.cities_path}). "
                "Проверьте каталог data/ или сборку (data включается в exe)."
            )
            pygame.quit()
            sys.exit(1)
        # Сид случайный при каждом запуске (баг F-01): без этого игра
        # от запуска к запуску одинакова и реиграбельность мертва.
        rng = random.Random()
        game = Game(database, random_seed=None)

        controller = Controller(game)
        # Начинаем с BOOT фазы
        controller._game.state.phase = "BOOT"
        controller._boot_phase = True

        effects = CRTEffects(Theme.WIDTH, Theme.HEIGHT, theme, rng)

        renderer = Renderer(screen, theme, fonts, effects)

        # 4.0: инициализация звукового менеджера
        sound_manager = SoundManager()
        controller.sound_manager = sound_manager

        # F-08: fullscreen применяется через пересоздание режима окна
        # (размеры из Theme) и обновление surface рендерера — иначе
        # рендер рисовал в устаревшую Surface (чёрный/застывший экран).
        def apply_display_mode(fullscreen: bool) -> None:
            flags = pygame.FULLSCREEN if fullscreen else 0
            new_screen = pygame.display.set_mode(
                (Theme.WIDTH, Theme.HEIGHT), flags
            )
            renderer.set_screen(new_screen)

        # 6.0: инициализация настроек и сохранений
        settings = SettingsManager(
            sound_manager, display_callback=apply_display_mode
        )
        save_manager = SaveManager()
        controller.settings = settings
        controller.save_manager = save_manager
        # Единый источник правды о CRT — настройка (баг F-07):
        # сохранённое значение применяется при старте.
        controller.effects_enabled = bool(settings.get("crt_enabled", True))
        # F-08: сохранённый fullscreen применяется при старте
        if settings.get("fullscreen", False):
            apply_display_mode(True)

        running = True
        last_phase = controller.state.phase
        # F-02 (фикс): состояние детектора автоповтора по интервалу
        repeat_state = {"last_key": None, "last_key_t": 0.0}
        import time
        renderdbg_start = time.time()
        while running:
            dt = clock.tick(Theme.FPS) / 1000.0

            # Обновляем UI-состояние
            controller.update(dt)

            # Обработка событий ввода и звука (вводная часть цикла —
            # та же функция, что гоняют headless-сценарии 0007в)
            running = process_input_events(
                pygame.event.get(), controller, sound_manager, repeat_state
            )

            # 4.0: обработка звуковых событий из контроллера
            sound_events_list = controller.drain_events()
            for ev in sound_events_list:
                sound_requests = get_sound_for_event(ev)
                for request in sound_requests:
                    sound_manager.play(request.name, request.volume)

            # 4.0: Музыка при смене фаз
            current_phase = controller.state.phase
            
            # При переходе в MENU (из игры или boot) запускаем музыку меню
            if current_phase == "MENU" and last_phase != "MENU":
                sound_manager.stop_music()
                sound_manager.start_menu_music()
            
            # При переходе в игру из MENU или JOURNAL запускаем игровую
            # музыку (баг F-20: загрузка смены из журнала раньше
            # оставляла музыку меню)
            elif current_phase in ("LEVEL_INTRO", "PLAYER_INPUT", "SCANNING") and last_phase in ("MENU", "JOURNAL"):
                sound_manager.stop_music()
                sound_manager.start_game_music()
            
            last_phase = current_phase

            # Рисуем
            try:
                state = controller.state
                renderer.draw(
                    state,
                    controller,
                    dt=dt,
                    effects_enabled=controller.effects_enabled,
                )
                
                # RENDERDBG: отладка idle-анимаций в PLAYER_INPUT
                if os.environ.get("CITYGAME_IDLE_DEBUG") and state.phase == "PLAYER_INPUT":
                    t = time.time() - renderdbg_start
                    head = controller.head
                    compose_lines = head.compose()
                    compose_hash = hash(tuple(compose_lines))
                    log_debug(
                        f"RENDERDBG t={t:.2f} det={head.deterministic} "
                        f"blink_t={head._blink_t:.3f} sacc_t={head._saccade_t:.3f} "
                        f"eye_closed={head._blink_state == 'closed'} "
                        f"pupil=({head._saccade_dx},{head._saccade_dy}) "
                        f"y_off={head._face_y_off} compose_hash={compose_hash}"
                    )
                
                pygame.display.flip()
            except Exception as exc:
                log_debug(f"ОШИБКА РЕНДЕРА: {exc}")
                running = False

        # 4.0: остановка звука при выходе
        if sound_manager is not None:
            sound_manager.stop_ambience()
            sound_manager.stop_all()

        pygame.quit()
    except Exception as exc:
        import traceback
        log_critical(f"КРИТИЧЕСКАЯ ОШИБКА: {exc}")
        log_critical(traceback.format_exc())
        if sound_manager is not None:
            sound_manager.stop_all()
        pygame.quit()
        sys.exit(1)


def _handle_keydown(
    event,
    controller: Controller,
    renderer: Renderer,
    sound_manager: SoundManager | None = None,
) -> bool:
    """Мажит pygame.KEYDOWN в методы controller.

    Returns:
        True если игра должна продолжать работать.
    """
    import pygame

    # Boot фаза: Enter работает в ДВЕ стадии
    if controller.boot_phase_active:
        if event.key == pygame.K_RETURN:
            if not controller.boot_done:
                # Стадия А: typewriter ещё печатается — скип анимации
                controller.skip_boot_typewriter()
                if sound_manager is not None and sound_manager.enabled:
                    sound_manager.play_ui_confirm()
                return True
            else:
                # Стадия Б: весь текст появился — переход в MENU
                controller.handle_hotkey("ENTER")
                if sound_manager is not None and sound_manager.enabled:
                    sound_manager.play_ui_confirm()
                return True

    # Служебные клавиши
    if event.key == pygame.K_F2:
        # F2 — CRT вкл/выкл (баг F-07): toggle синхронизирует
        # runtime-флаг и сохранённую настройку crt_enabled.
        controller.toggle_effects()
        return True

    # Пропускаем typewriter
    if event.key == pygame.K_RETURN and not controller.typewriter_visible:
        pass  # continue to execute
    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
        if controller.typewriter_visible and controller.typewriter_text:
            controller.skip_typewriter()
            return True

    if event.key == pygame.K_RETURN:
        controller.handle_hotkey("ENTER")
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_confirm()
    elif event.key == pygame.K_BACKSPACE:
        controller.backspace()
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_key_delete()
    elif event.key == pygame.K_UP:
        controller.move_up()
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_blip()
    elif event.key == pygame.K_DOWN:
        controller.move_down()
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_blip()
    elif event.key == pygame.K_LEFT:
        controller.handle_hotkey("LEFT")
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_blip()
    elif event.key == pygame.K_RIGHT:
        controller.handle_hotkey("RIGHT")
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_blip()
    elif event.key == pygame.K_1:
        # Новая механика: обвинение по клавише 1
        controller.handle_hotkey("1")
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_confirm()
    elif event.key == pygame.K_TAB:
        controller.handle_hotkey("TAB")
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_blip()
    elif event.key == pygame.K_DELETE:
        controller.handle_hotkey("DELETE")
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_blip()
    elif event.key == pygame.K_ESCAPE:
        controller.handle_hotkey("ESC")
        if controller.should_exit():
            return False
        if sound_manager is not None and sound_manager.enabled:
            sound_manager.play_ui_cancel()

    return True


if __name__ == "__main__":
    main()
