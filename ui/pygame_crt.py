"""
Pygame-сессия CRT-терминала.
Полноценный графический интерфейс, полностью совместимый с game.run().

Архитектура:
- game.run() выполняется в ФОНОВОМ потоке (логика)
- pygame_crt.py рендерит в ОСНОВНОМ потоке (видео/ввод)
- TerminalInput передаёт ввод через event-механизм
"""

import threading
import pygame
import time

from ui.theme import WINDOW_WIDTH, WINDOW_HEIGHT, BG_COLOR
from ui.renderer import CRTRenderer
from ui.terminal_input import TerminalInput
from ui.screens import ScreenMode
from ui.widgets import ActionRowGroup, ActionRow
from audio.sound_manager import SoundManager


class InputEvent:
    """Синхронизация ввода между game.run() (поток) и pygame_crt (основной поток)."""

    def __init__(self):
        self.waiting = False
        self.prompt = ""
        self.text = ""
        self.result = ""
        self.event = threading.Event()
        self.backspace = False
        self.enter = False
        self.escape = False


def pygame_session_crt(game):
    """Запустить игру в режиме CRT-терминала."""
    # Инициализация Pygame
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("ГОРОДА ПРОТИВ РОБОТА — CRT")
    pygame.mouse.set_visible(False)
    clock = pygame.time.Clock()

    # Звуки
    sound_manager = SoundManager("assets/sounds")
    sound_manager.load_all()
    sound_manager.start_ambience()

    # Рендерер
    renderer = CRTRenderer(screen, sound_manager)

    # Обработчик ввода
    input_event = InputEvent()

    def _draw_terminal_input(prompt: str, text: str):
        """Отрисовать терминальный ввод поверх gameplay."""
        from ui.theme import PHOSPHOR_GREEN, PHOSPHOR_DIM, get_font

        font = get_font(22)
        display = prompt + " " + text

        # Перенос строк
        max_chars = 80
        lines = []
        current_line = ""
        for ch in display:
            if len(current_line) < max_chars:
                current_line += ch
            else:
                lines.append(current_line)
                current_line = ch
        if current_line:
            lines.append(current_line)

        term_margin_x = 30
        term_margin_y = WINDOW_HEIGHT - 120
        term_line_height = 28

        y = term_margin_y
        for line in lines:
            surf = font.render(line, True, PHOSPHOR_GREEN)
            screen.blit(surf, (term_margin_x, y))
            y += term_line_height

    # Ввод
    terminal_input = TerminalInput(screen, sound_manager)
    terminal_input.set_input_event(input_event)
    game.input_fn = terminal_input
    game.print_fn = lambda *args, **kwargs: None

    # Сохраняем оригинальные исключения
    from game import ExitGame, RestartGame, AutoTest, StartGame

    # Состояние
    running = True
    game_finished = threading.Event()
    # Инициализируем начальный экран
    renderer.set_screen_mode(ScreenMode.START_SCREEN)
    renderer.start_screen_transition()

    def _run_game():
        """Запуск game.run() в фоновом потоке."""
        import sys
        sys.stdout.reconfigure(encoding='utf-8')
        try:
            print("[pygame_crt] starting game.run()...", flush=True)
            game.run()
            print("[pygame_crt] game.run() finished normally", flush=True)
        except ExitGame:
            print("[pygame_crt] ExitGame", flush=True)
        except RestartGame:
            print("[pygame_crt] RestartGame", flush=True)
            try:
                from city_utils import load_game_data
                real_cities, fake_cities = load_game_data()
                game.__init__(real_cities=real_cities, fake_cities=fake_cities)
                game.input_fn = terminal_input
                game.print_fn = lambda *args, **kwargs: None
            except Exception as e:
                print(f"[pygame_crt] RestartGame error: {e}", flush=True)
        except AutoTest:
            print("[pygame_crt] AutoTest", flush=True)
            from auto_test import run_auto_test
            run_auto_test(real_cities=game.real_cities, fake_cities=game.fake_cities)
        except (EOFError, KeyboardInterrupt):
            print("[pygame_crt] EOFError/KeyboardInterrupt", flush=True)
        except Exception as e:
            print(f"[pygame_crt] ERROR: {e}", flush=True)
            import traceback
            traceback.print_exc()
        finally:
            print("[pygame_crt] game_finished.set()", flush=True)
            game_finished.set()

    # Запуск потока игры
    game_thread = threading.Thread(target=_run_game, daemon=True)
    game_thread.start()

    # Главный цикл рендеринга
    prev_flash_timer = 0
    prev_mode = ""

    while not game_finished.is_set():
        dt_ms = clock.tick(60)
        elapsed_ms = pygame.time.get_ticks()

        # ─── События ───────────────────────────────────────────────
        events = pygame.event.get()

        for event in events:
            if event.type == pygame.QUIT:
                running = False
                break

            if event.type == pygame.KEYDOWN:
                # Skip typewriter
                if hasattr(renderer, 'current_screen') and renderer.current_screen:
                    if hasattr(renderer.current_screen, 'skip_typewriter'):
                        renderer.current_screen.skip_typewriter()

        # ─── Обновление fade ───────────────────────────────────────
        renderer.update_fade()

        # ─── Обработка ввода (если TerminalInput ожидает) ───────────
        # ДО обновления данных из game.ui — чтобы события были обработаны
        if input_event.waiting:
            for event in events:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        input_event.result = input_event.text.strip()
                        input_event.enter = True
                        input_event.waiting = False
                        input_event.event.set()
                        break
                    elif event.key == pygame.K_BACKSPACE:
                        if input_event.text:
                            input_event.text = input_event.text[:-1]
                            sound_manager.play_key_delete()
                    elif event.key == pygame.K_ESCAPE:
                        input_event.text = ""
                        input_event.escape = True
                        input_event.waiting = False
                        input_event.event.set()
                        break
                    elif event.unicode and len(event.unicode) == 1:
                        input_event.text += event.unicode
                        sound_manager.play_key_press()

        # ─── Обновление данных из game.ui ──────────────────────────
        if hasattr(game, 'ui') and game.ui:
            ui = game.ui

            # Определяем режим экрана — всегда обновляем current_screen
            if ui.mode == "start":
                if not isinstance(renderer.current_screen, object) or \
                   type(renderer.current_screen).__name__ != "StartScreen":
                    renderer.set_screen_mode(ScreenMode.START_SCREEN)

            elif ui.mode in ("input", "menu"):
                if ui.level and ui.level > 0:
                    if not isinstance(renderer.current_screen, object) or \
                       type(renderer.current_screen).__name__ != "GameplayScreen":
                        renderer.set_screen_mode(ScreenMode.GAMEPLAY)

            # Если current_screen ещё не установлен — рисуем заглушку
            elif not renderer.current_screen:
                renderer.set_screen_mode(ScreenMode.START_SCREEN)

            # Обновляем данные рендерера
            renderer.update_data(
                level=ui.level or 1,
                target_moves=ui.target_moves or 10,
                moves_used=ui.moves_used or 0,
                player_lives=ui.player_lives or 3,
                robot_lives=ui.robot_lives or 3,
                required_letter=ui.required_letter or "",
                player_city=ui.last_player_city or "",
                robot_answer=ui.robot_answer or "",
                robot_state=ui.robot_state or "idle",
                message=ui.message or "",
                message_type=_get_message_type(ui.message or ""),
                log_lines=list(ui.log) if ui.log else [],
            )

            # Actions
            if ui.actions:
                rows = []
                for i, action_text in enumerate(ui.actions):
                    selected = (i == 0)
                    rows.append(ActionRow(action_text, selected=selected))
                if rows:
                    x = WINDOW_WIDTH // 2 - 150
                    y = WINDOW_HEIGHT - 100
                    renderer.set_actions(ActionRowGroup(rows, x=x, y=y, line_height=30))

            # Effects — проигрываем звуки один раз при изменении
            if ui.flash_timer and ui.flash_timer > 0 and ui.flash_timer != prev_flash_timer:
                if ui.flash_timer > 10:
                    if ui.flash_color == "bad":
                        sound_manager.play_life_lost()
                        renderer.trigger_life_lost_effect()
                    elif ui.flash_color == "good":
                        sound_manager.play_robot_hit()
                        renderer.trigger_lie_exposed_effect()

            # Жизни
            renderer.player_lives_bar.current = ui.player_lives or 3
            renderer.player_lives_bar.maximum = ui.max_player_lives or 3
            renderer.robot_lives_bar.current = ui.robot_lives or 3
            renderer.robot_lives_bar.maximum = ui.max_robot_lives or 3

            prev_flash_timer = ui.flash_timer
            prev_mode = ui.mode

        # ─── Отрисовка ─────────────────────────────────────────────
        screen.fill(BG_COLOR)

        if renderer.current_screen:
            screen_type = type(renderer.current_screen).__name__

            # Terminal input — рисуем поверх
            if input_event.waiting:
                # Сначала рисуем gameplay
                if screen_type == "GameplayScreen":
                    renderer._render_game_content(elapsed_ms)
                # Потом поверх — терминальный ввод
                _draw_terminal_input(input_event.prompt, input_event.text)
            elif screen_type == "GameplayScreen":
                if hasattr(renderer.current_screen, 'update'):
                    renderer.current_screen.update(dt_ms)
                renderer._render_game_content(elapsed_ms)
            elif screen_type == "StartScreen":
                renderer.current_screen.render(screen)

        # CRT-эффекты
        renderer.crt.apply_bezel(screen)
        renderer.crt.apply_scanlines(screen)
        renderer.crt.apply_vignette(screen)
        renderer.crt.apply_flicker(screen)

        # Fade overlay
        if renderer.fade_active or renderer.fade_alpha > 0:
            overlay = pygame.Surface(
                (WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, renderer.fade_alpha))
            screen.blit(overlay, (0, 0))

        pygame.display.flip()

        # Проверка завершения
        if not game_thread.is_alive() and game_finished.is_set():
            break

    # ─── Cleanup ───────────────────────────────────────────────────
    sound_manager.stop_all()
    pygame.quit()


def _get_message_type(message: str) -> str:
    """Определить тип сообщения по тексту."""
    low = message.lower()
    if any(w in low for w in ("соврал", "ложь", "не существует", "нет в базе",
                               "уже использовал", "ошиблись", "потерял")):
        return "error"
    if any(w in low for w in ("пройден", "поздравляем", "победа", "раскрыта",
                               "обвинили", "засчитан")):
        return "success"
    if any(w in low for w in ("ждет", "введите", "доступных", "замена",
                               "букв")):
        return "warning"
    return "info"
