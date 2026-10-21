"""
Pygame-сессия CRT-терминала.

Архитектура:
- Главный поток: pygame-цикл (события, рендеринг).
- Фоновый поток: game.run() — игровая логика, блокируется на вводе.
- TerminalInput: адаптер ввода, работает через threading.Event.

game.run() блокируется на каждом вызове input_fn() → TerminalInput.__call__()
ожидает threading.Event. pygame-цикл обрабатывает события и передаёт их
через terminal_input.process_events(), который устанавливает Event при
нажатии Enter. После этого game.run() продолжается.

Таким образом, рендеринг и игровая логика не мешают друг другу:
pygame-поток рисует кадры, game-поток выполняет игровую логику.
"""

import logging
import random
import threading

import pygame

from ui.theme import WINDOW_WIDTH, WINDOW_HEIGHT, BG_COLOR, PHOSPHOR_GREEN, PHOSPHOR_DIM, PHOSPHOR_DARK, ACCENT_AMBER, ACCENT_RED, get_font
from ui.renderer import CRTRenderer
from ui.terminal_input import TerminalInput
from ui.screens import ScreenMode
from ui.widgets import ActionRowGroup, ActionRow
from audio.sound_manager import SoundManager

_log = logging.getLogger("citygame.visual")


# ================================================================
#  Вспомогательные функции
# ================================================================


def _render_gameplay(screen, renderer, terminal_input=None):
    """Отрисовать gameplay-контент на основе данных из renderer."""
    BEZEL = 25
    level = renderer.level_number
    target_moves = renderer.target_moves
    moves_used = renderer.moves_used
    player_lives = renderer.player_lives
    robot_lives = renderer.robot_lives
    required_letter = renderer.required_letter
    player_city = renderer.last_player_city
    robot_answer = renderer.robot_answer
    log_lines = renderer.log_lines

    y = 90

    # --- Верхняя статусная панель ---
    title = get_font(18).render("БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", True, PHOSPHOR_DIM)
    screen.blit(title, (BEZEL + 5, 8))

    level_text = get_font(18).render(f"УРОВЕНЬ {level:02d}", True, PHOSPHOR_GREEN)
    screen.blit(level_text, (WINDOW_WIDTH - level_text.get_width() - BEZEL - 5, 8))

    moves_text = get_font(18).render(f"ХОДОВ {moves_used:02d}/{target_moves}", True, PHOSPHOR_DIM)
    screen.blit(moves_text, (WINDOW_WIDTH - moves_text.get_width() - BEZEL - 5, 28))

    div = get_font(16).render("═" * 180, True, PHOSPHOR_DARK)
    screen.blit(div, (BEZEL + 10, 75))

    # --- Строка ввода (текст, набранный игроком) ---
    if terminal_input is not None and terminal_input.is_waiting():
        shown = terminal_input._text + ("█" if (pygame.time.get_ticks() // 400) % 2 == 0 else " ")
        inp_line = f"> {shown}"
        screen.blit(get_font(22).render(inp_line, True, PHOSPHOR_GREEN), (BEZEL + 5, 110))

    pl = f"ИНСПЕКТОР [{'#' * player_lives}{'-' * (3 - player_lives)}]"
    rl = f"РОБОТ     [{'#' * robot_lives}{'-' * (3 - robot_lives)}]"
    screen.blit(get_font(18).render(pl, True, PHOSPHOR_GREEN), (BEZEL + 5, 85))
    screen.blit(get_font(18).render(rl, True, ACCENT_AMBER), (BEZEL + 5, 107))

    # --- Центральная зона ---
    y = 140

    letter_label = get_font(16).render("БУКВА:", True, PHOSPHOR_DIM)
    screen.blit(letter_label, (BEZEL + 10, y))
    big_letter = get_font(72).render(required_letter, True, PHOSPHOR_GREEN)
    screen.blit(big_letter, (BEZEL + 10, y + 25))
    y += 130

    if player_city:
        player_label = get_font(16).render("ВАШ ГОРОД:", True, PHOSPHOR_DIM)
        screen.blit(player_label, (BEZEL + 10, y))
        y += 22
        player_surf = get_font(26).render(player_city, True, PHOSPHOR_GREEN)
        screen.blit(player_surf, (BEZEL + 10, y))
        y += 40

    if robot_answer:
        robot_label = get_font(16).render("РОБОТ:", True, ACCENT_AMBER)
        screen.blit(robot_label, (BEZEL + 10, y))
        y += 22
        robot_surf = get_font(26).render(robot_answer, True, ACCENT_AMBER)
        screen.blit(robot_surf, (BEZEL + 10, y))
        y += 50

    msg = renderer.message_text or ""
    message_color = PHOSPHOR_DIM
    low = msg.lower()
    if any(w in low for w in ("соврал", "ложь", "не существует", "нет в базе")):
        message_color = ACCENT_AMBER
    elif any(w in low for w in ("пройден", "победа", "раскрыта")):
        message_color = PHOSPHOR_GREEN
    elif any(w in low for w in ("ошиблись", "потерял", "неверн")):
        message_color = (255, 50, 50)

    if msg:
        msg_surf = get_font(20).render(msg, True, message_color)
        screen.blit(msg_surf, (BEZEL + 10, y))
        y += 40

    log_y = y + 15
    log_label = get_font(16).render("ЛОГ:", True, PHOSPHOR_DARK)
    screen.blit(log_label, (BEZEL + 10, log_y))
    for i, line in enumerate(log_lines[-3:]):
        line_surf = get_font(16).render(f"> {line}", True, PHOSPHOR_DARK)
        screen.blit(line_surf, (BEZEL + 10, log_y + 20 + i * 20))

    if hasattr(renderer, 'actions_row_group') and renderer.actions_row_group:
        renderer.actions_row_group.render(screen)


def _get_message_type(message: str) -> str:
    """Определить семантический тип сообщения для выбора цвета."""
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


# ================================================================
#  Игровая сессия
# ================================================================


def pygame_session_crt(game):
    """Запустить игру в режиме CRT-терминала.

    Игровая логика выполняется в фоновом потоке (game.run),
    рендеринг — в основном потоке. TerminalInput связывает
    оба потока через threading.Event.
    """
    _log.info("=== Запуск pygame_session_crt ===")
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    _log.info("Pygame инициализирован")
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    _log.info("Создано окно %dx%d", WINDOW_WIDTH, WINDOW_HEIGHT)
    pygame.display.set_caption("ГОРОДА ПРОТИВ РОБОТА — CRT")
    pygame.mouse.set_visible(False)
    clock = pygame.time.Clock()

    sound_manager = SoundManager("assets/sounds")
    sound_manager.load_all()
    sound_manager.start_ambience()

    renderer = CRTRenderer(screen, sound_manager)
    _log.info("CRTRenderer создан")
    renderer.set_screen_mode(ScreenMode.START_SCREEN)

    terminal_input = TerminalInput(screen, sound_manager)
    game.input_fn = terminal_input
    game.print_fn = lambda *args, **kwargs: None

    # Сигнал завершения игры (нажатие «выход» или закрытие окна)
    game_finished = threading.Event()

    def _run_game():
        try:
            game.run()
        except Exception:
            import traceback
            traceback.print_exc()
        finally:
            game_finished.set()

    game_thread = threading.Thread(target=_run_game, daemon=True)
    game_thread.start()

    # --- Главный pygame-цикл ---
    while not game_finished.is_set():
        try:
            dt_ms = clock.tick(60)
            _log.debug("Начало кадра, dt_ms=%d", dt_ms)
            events = pygame.event.get()

            # Обработка ввода (передаём события в TerminalInput)
            if terminal_input.is_waiting():
                terminal_input.process_events(events)

            # Обновляем данные из game.ui
            if hasattr(game, 'ui') and game.ui:
                ui = game.ui

                # "pause" — тоже gameplay-режим (например, «нажмите Enter» между уровнями)
                is_start = ui.mode == "start"
                is_input = ui.mode in ("input", "menu", "pause")
                is_game = ui.level and ui.level > 0 and is_input

                if is_start:
                    if not isinstance(renderer.current_screen, object) or \
                       type(renderer.current_screen).__name__ != "StartScreen":
                        renderer.set_screen_mode(ScreenMode.START_SCREEN)
                elif is_game:
                    if not isinstance(renderer.current_screen, object) or \
                       type(renderer.current_screen).__name__ != "GameplayScreen":
                        renderer.set_screen_mode(ScreenMode.GAMEPLAY)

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

                if ui.actions:
                    rows = []
                    for i, action_text in enumerate(ui.actions):
                        row = ActionRow(action_text)
                        row.selected = (i == 0)
                        rows.append(row)
                    if rows:
                        x = WINDOW_WIDTH // 2 - 150
                        y = WINDOW_HEIGHT - 100
                        renderer.set_actions(ActionRowGroup(rows, x=x, y=y, line_height=30))

                if ui.flash_timer and ui.flash_timer > 0:
                    if ui.flash_color == "bad":
                        sound_manager.play_life_lost()
                    elif ui.flash_color == "good":
                        sound_manager.play_robot_hit()

                renderer.player_lives_bar.current = ui.player_lives or 3
                renderer.player_lives_bar.maximum = ui.max_player_lives or 3
                renderer.robot_lives_bar.current = ui.robot_lives or 3
                renderer.robot_lives_bar.maximum = ui.max_robot_lives or 3

                # Уменьшаем таймеры визуальных эффектов
                if ui.flash_timer > 0:
                    ui.flash_timer -= 1
                if ui.shake_timer > 0:
                    ui.shake_timer -= 1
                if ui.life_blink_timer > 0:
                    ui.life_blink_timer -= 1
                    if ui.life_blink_timer <= 0:
                        ui.life_blink_active = False

            # Отрисовка
            screen.fill(BG_COLOR)
            _log.debug("Очистка экрана")

            if hasattr(game, 'ui') and game.ui:
                ui = game.ui
                is_game = ui.mode in ("input", "menu", "pause") and ui.level and ui.level > 0
                is_start = ui.mode == "start"

                if is_start:
                    if not isinstance(renderer.current_screen, object) or \
                       type(renderer.current_screen).__name__ != "StartScreen":
                        renderer.set_screen_mode(ScreenMode.START_SCREEN)
                    if renderer.current_screen:
                        renderer.current_screen.render(screen)
                elif is_game:
                    if not isinstance(renderer.current_screen, object) or \
                       type(renderer.current_screen).__name__ != "GameplayScreen":
                        renderer.set_screen_mode(ScreenMode.GAMEPLAY)
                    if renderer.current_screen:
                        _render_gameplay(screen, renderer)
                else:
                    # Резервная ветка: никогда не оставляем экран пустым (чёрный экран)
                    if not isinstance(renderer.current_screen, object) or \
                       type(renderer.current_screen).__name__ not in ("StartScreen", "GameplayScreen"):
                        renderer.set_screen_mode(ScreenMode.START_SCREEN)
                    if renderer.current_screen:
                        name = type(renderer.current_screen).__name__
                        if name == "GameplayScreen":
                            _render_gameplay(screen, renderer)
                        else:
                            renderer.current_screen.render(screen)

            renderer.crt.apply_bezel(screen)
            renderer.crt.apply_scanlines(screen)
            renderer.crt.apply_vignette(screen)
            renderer.crt.apply_flicker(screen)

            # Визуальные эффекты из game.ui
            if hasattr(game, 'ui') and game.ui:
                ui = game.ui

                # --- Вспышка экрана ---
                if ui.flash_timer > 0:
                    colors = {
                        "good": (0, 255, 0),     # зелёная
                        "bad":  (255, 60, 60),   # красная
                    }
                    flash_rgb = colors.get(ui.flash_color, (0, 255, 0))
                    flash_surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
                    alpha = min(80, ui.flash_timer * 8)  # затухание
                    flash_surf.fill((*flash_rgb, alpha))
                    screen.blit(flash_surf, (0, 0))

                # --- Тряска экрана ---
                if ui.shake_timer > 0:
                    shake_x = random.randint(-3, 3) * ui.shake_timer
                    shake_y = random.randint(-3, 3) * ui.shake_timer
                    if shake_x != 0 or shake_y != 0:
                        shake_surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
                        shake_surf.blit(screen, (shake_x, shake_y))
                        screen.blit(shake_surf, (0, 0))

                # --- Мигание индикатора жизни ---
                if ui.life_blink_active and ui.life_blink_timer > 0:
                    # Переключаем видимость каждый второй кадр
                    if ui.life_blink_timer % 2 == 0:
                        # Мигание — рисуем пустые жизни красным поверх существующих
                        blink_surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
                        blink_surf.fill((255, 0, 0, 40))
                        screen.blit(blink_surf, (0, 0))

            _log.debug("renderer.render завершён")
            pygame.display.flip()

            # Quit — завершаем игру при закрытии окна
            for event in events:
                if event.type == pygame.QUIT:
                    game_finished.set()
                    break
        except Exception:
            _log.exception("Ошибка в игровом цикле")

    sound_manager.stop_all()
    _log.info("=== Остановка pygame_session_crt ===")
    pygame.quit()
