"""
Pygame-сессия CRT-терминала.
"""

import pygame

from ui.theme import WINDOW_WIDTH, WINDOW_HEIGHT, BG_COLOR
from ui.renderer import CRTRenderer
from ui.terminal_input import TerminalInput
from ui.screens import ScreenMode
from ui.widgets import ActionRowGroup, ActionRow
from audio.sound_manager import SoundManager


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

    # Ввод
    terminal_input = TerminalInput(screen, sound_manager)
    game.input_fn = terminal_input
    game.print_fn = lambda *args, **kwargs: None

    # Запуск game.run() в потоке
    import threading

    game_finished = threading.Event()

    def _run_game():
        """Запуск game.run() в фоновом потоке."""
        try:
            game.run()
        except Exception:
            pass
        finally:
            game_finished.set()

    game_thread = threading.Thread(target=_run_game, daemon=True)
    game_thread.start()

    # Главный цикл рендеринга
    while not game_finished.is_set():
        dt_ms = clock.tick(60)

        # ─── События ───────────────────────────────────────────────
        events = pygame.event.get()

        for event in events:
            if event.type == pygame.QUIT:
                game_finished.set()
                break

            if event.type == pygame.KEYDOWN:
                # Skip typewriter
                if hasattr(renderer, 'current_screen') and renderer.current_screen:
                    if hasattr(renderer.current_screen, 'skip_typewriter'):
                        renderer.current_screen.skip_typewriter()

        # ─── Обработка ввода ───────────────────────────────────────
        if terminal_input.is_waiting():
            # Передаём события в TerminalInput
            for event in events:
                if event.type == pygame.QUIT:
                    terminal_input._waiting = False
                    terminal_input._event.set()
                    break

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        if terminal_input.sound_manager:
                            terminal_input.sound_manager.play_confirm()
                        terminal_input._result = terminal_input._text.strip()
                        terminal_input._waiting = False
                        terminal_input._event.set()
                        break
                    elif event.key == pygame.K_BACKSPACE:
                        if terminal_input._text:
                            terminal_input._text = terminal_input._text[:-1]
                            if terminal_input.sound_manager:
                                terminal_input.sound_manager.play_key_delete()
                    elif event.key == pygame.K_ESCAPE:
                        terminal_input._result = ""
                        terminal_input._waiting = False
                        terminal_input._event.set()
                        break
                    elif event.unicode and len(event.unicode) == 1:
                        terminal_input._text += event.unicode
                        if terminal_input.sound_manager:
                            terminal_input.sound_manager.play_key_press()

        # ─── Обновление данных из game.ui ──────────────────────────
        if hasattr(game, 'ui') and game.ui:
            ui = game.ui

            # Определяем режим экрана
            is_start = ui.mode == "start"
            is_input = ui.mode in ("input", "menu")
            is_game = ui.level and ui.level > 0 and is_input

            if is_start:
                renderer.set_screen_mode(ScreenMode.START_SCREEN)
            elif is_game:
                if not isinstance(renderer.current_screen, object) or \
                   type(renderer.current_screen).__name__ != "GameplayScreen":
                    renderer.set_screen_mode(ScreenMode.GAMEPLAY)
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

            # Effects
            if ui.flash_timer and ui.flash_timer > 0:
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

        # ─── Отрисовка ─────────────────────────────────────────────
        screen.fill(BG_COLOR)

        if renderer.current_screen:
            screen_type = type(renderer.current_screen).__name__

            if screen_type == "StartScreen":
                renderer.current_screen.render(screen)
            elif screen_type == "GameplayScreen":
                renderer._render_game_content(dt_ms)

        # CRT-эффекты
        renderer.crt.apply_bezel(screen)
        renderer.crt.apply_scanlines(screen)
        renderer.crt.apply_vignette(screen)
        renderer.crt.apply_flicker(screen)

        pygame.display.flip()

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
