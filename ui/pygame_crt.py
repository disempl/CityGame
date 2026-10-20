"""
Pygame-сессия CRT-терминала.
Полноценный графический интерфейс, полностью совместимый с game.run().

Архитектура:
- game.run() управляет логикой через input_fn / print_fn
- CRT-рендерер рисует game.ui в своём цикле
- TerminalInput перехватывает ввод и возвращает результаты в game.run()
"""

import pygame
import time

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
    game.print_fn = lambda *args, **kwargs: None  # вся отрисовка через renderer

    # Сохраняем оригинальные исключения
    from game import ExitGame, RestartGame, AutoTest, StartGame

    # Состояние
    running = True
    game_finished = False
    transition_alpha = 0  # 255 = полный переход (чёрный экран)
    in_transition = False

    def _do_transition():
        nonlocal in_transition, transition_alpha
        in_transition = True
        transition_alpha = 255
        time.sleep(250)
        transition_alpha = 0
        time.sleep(250)
        in_transition = False

    # Главный цикл
    while running:
        dt_ms = clock.tick(60)
        elapsed_ms = pygame.time.get_ticks()

        # ─── События ───────────────────────────────────────────────
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break

            if event.type == pygame.KEYDOWN:
                # Skip typewriter on any key
                if hasattr(renderer, 'current_screen') and renderer.current_screen:
                    if hasattr(renderer.current_screen, 'skip_typewriter'):
                        renderer.current_screen.skip_typewriter()

        # ─── Обновление fade ───────────────────────────────────────
        renderer.update_fade()

        # ─── Запуск game.run() ─────────────────────────────────────
        if not game_finished:
            try:
                game.run()
            except ExitGame:
                pass
            except RestartGame:
                # Перезапуск
                try:
                    from city_utils import load_game_data
                    real_cities, fake_cities = load_game_data()
                    game.__init__(real_cities=real_cities, fake_cities=fake_cities)
                    game.input_fn = terminal_input
                    game.print_fn = lambda *args, **kwargs: None
                except Exception:
                    pass
            except AutoTest:
                from auto_test import run_auto_test
                run_auto_test(real_cities=game.real_cities, fake_cities=game.fake_cities)
            except (EOFError, KeyboardInterrupt):
                pass
            finally:
                game_finished = True

        # ─── Обновление данных из game.ui ──────────────────────────
        if hasattr(game, 'ui') and game.ui:
            ui = game.ui

            # Определяем режим экрана
            if ui.mode == "start":
                if not isinstance(renderer.current_screen, object) or \
                   type(renderer.current_screen).__name__ != "StartScreen":
                    renderer.set_screen_mode(ScreenMode.START_SCREEN)

            elif ui.mode in ("input", "menu"):
                if ui.level and ui.level > 0:
                    if not isinstance(renderer.current_screen, object) or \
                       type(renderer.current_screen).__name__ != "GameplayScreen":
                        renderer.set_screen_mode(ScreenMode.GAMEPLAY)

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
            if ui.flash_timer and ui.flash_timer > 0:
                # Проверяем, нужно ли играть звук (только что началось)
                if ui.flash_timer > 10:  # первые кадры вспышки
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

            # Boot экран
            if screen_type == "BootScreen":
                if renderer.boot_screen and not renderer.boot_screen.is_done():
                    renderer.boot_screen.update(dt_ms)
                    renderer.boot_screen.render(screen)

            # Start экран
            elif screen_type == "StartScreen":
                renderer.current_screen.render(screen)

            # Gameplay
            elif screen_type == "GameplayScreen":
                if hasattr(renderer.current_screen, 'update'):
                    renderer.current_screen.update(dt_ms)
                renderer._render_game_content(elapsed_ms)

            # Подтверждение
            elif screen_type == "ConfirmScreen":
                renderer.current_screen.render(screen)

            # Level won
            elif screen_type == "LevelWonScreen":
                renderer.current_screen.render(screen)

            # Level lost
            elif screen_type == "LevelLostScreen":
                renderer.current_screen.render(screen)

            # Game finished
            elif screen_type == "GameFinishedScreen":
                renderer.current_screen.render(screen)

        # CRT-эффекты
        renderer.crt.apply_bezel(screen)
        renderer.crt.apply_scanlines(screen)
        renderer.crt.apply_vignette(screen)
        renderer.crt.apply_flicker(screen)

        # Fade overlay
        if transition_alpha > 0:
            overlay = pygame.Surface(
                (WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, transition_alpha))
            screen.blit(overlay, (0, 0))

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
