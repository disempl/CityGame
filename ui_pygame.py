"""Pygame-интерфейс игры Города против робота.

Запускается через: python main.py --pygame  (или python main.py -p)
"""

import pygame
import sys
import os
from typing import TYPE_CHECKING

from ui_state import UiState

if TYPE_CHECKING:
    from game import Game

# ==================== Константы ====================

WINDOW_WIDTH = 900
WINDOW_HEIGHT = 600
FONT_PATH = os.path.join(os.path.dirname(__file__), "data", "font.ttf")
FONT_SIZE = 20
BG_COLOR = (25, 25, 40)
TEXT_COLOR = (220, 220, 220)
ACCENT_COLOR = (100, 180, 255)
PLAYER_COLOR = (80, 200, 120)
ROBOT_COLOR = (200, 150, 80)
FAKE_COLOR = (220, 80, 80)
SUCCESS_COLOR = (80, 200, 120)
PANEL_BG = (35, 35, 55)
PANEL_BORDER = (60, 60, 90)
COMMAND_COLOR = (150, 150, 180)

# Правила игры для стартового экрана — показываем напрямую, не через log
RULES_TEXT = [
    "ГОРОДА ПРОТИВ РОБОТА",
    "",
    "ПРАВИЛА ИГРЫ:",
    "- Вы и робот по очереди называете российские города",
    "- Каждый следующий город должен начинаться на",
    "  последнюю букву предыдущего города",
    "- Робот иногда отвечает выдуманными городами",
    "- Ваша задача - раскрыть ложь и обвинить робота!",
    "- Если робот соврал, а вы не заметили - теряете жизнь",
    "- Если ошибочно обвинили честного робота - теряете жизнь",
    "",
    "УРОВНЕЙ: 10",
    "ЖИЗНИ ИГРОКА: 3 на каждый уровень",
    "ЖИЗНИ РОБОТА: 1 (уровень 1), 3 (уровни 2-10)",
    "",
    "КОМАНДЫ:",
    "- начать - начать игру",
    "- рестарт - начать игру заново",
    "- рестарт лвл - перезапустить текущий уровень",
    "- тест игры - автоматическое тестирование",
    "- выход - завершить игру",
]


# ==================== Утилиты ====================

def _load_font(size: int = FONT_SIZE) -> pygame.font.Font:
    try:
        return pygame.font.Font(FONT_PATH, size)
    except (pygame.error, OSError):
        return pygame.font.SysFont("arial", size)


def _draw_text(surface, text, font, color, x, y):
    """Нарисовать текст. Без обрезки, без отступов."""
    surf = font.render(text, True, color)
    surface.blit(surf, (x, y))
    return surf.get_height()


def _draw_panel(surface, x, y, width, height):
    pygame.draw.rect(surface, PANEL_BG, (x, y, width, height), border_radius=4)
    pygame.draw.rect(surface, PANEL_BORDER, (x, y, width, height), 2, border_radius=4)


def _lives_bar(current, maximum, symbol, color):
    current = max(0, min(current, maximum))
    filled = symbol * current
    empty = "·" * (maximum - current)
    return filled + empty


# ==================== Рендер ====================

def pygame_render(state, screen, font):
    screen.fill(BG_COLOR)
    width = WINDOW_WIDTH
    height = WINDOW_HEIGHT

    # Верхняя панель
    _draw_panel(screen, 0, 0, width, 50)
    status = f"УРОВЕНЬ {state.level}  |  Ходы: {state.moves_used}/{state.target_moves}"
    _draw_text(screen, status, font, TEXT_COLOR, 10, 10)

    p_lives = _lives_bar(state.player_lives, state.max_player_lives, "♥", PLAYER_COLOR)
    r_lives = _lives_bar(state.robot_lives, state.max_robot_lives, "⚙", ROBOT_COLOR)
    _draw_text(screen, f"Вы: {p_lives} ({state.player_lives})", font, PLAYER_COLOR, 10, 30)
    _draw_text(screen, f"Робот: {r_lives} ({state.robot_lives})", font, ROBOT_COLOR, width // 2, 30)

    # Центральная панель
    center_y = 60
    center_h = 380
    _draw_panel(screen, 0, center_y, width, center_h)
    cy = center_y + 8

    if state.mode == "start":
        # Показываем правила напрямую, а не из log (лог ограничен 3 записями!)
        for line in RULES_TEXT:
            if cy > center_y + center_h - 10:
                break
            if line == "":
                cy += 5
            elif line == "ГОРОДА ПРОТИВ РОБОТА":
                _draw_text(screen, line, font, ACCENT_COLOR, 10, cy)
                cy += 22
            elif line in ("ПРАВИЛА ИГРЫ:", "КОМАНДЫ:"):
                _draw_text(screen, line, font, ACCENT_COLOR, 10, cy)
                cy += 20
            else:
                _draw_text(screen, line, font, TEXT_COLOR, 10, cy)
                cy += 18
    else:
        # Обычный режим
        if state.last_player_city:
            _draw_text(screen, f"Вы:    {state.last_player_city}", font, PLAYER_COLOR, 10, cy)
            cy += 20
        if state.robot_answer:
            low_msg = state.message.lower()
            if any(w in low_msg for w in ("соврал", "не существует")):
                _draw_text(screen, f"Робот: {state.robot_answer}", font, FAKE_COLOR, 10, cy)
            else:
                _draw_text(screen, f"Робот: {state.robot_answer}", font, TEXT_COLOR, 10, cy)
            cy += 20
        if state.required_letter:
            _draw_text(screen, f'Буква: "{state.required_letter}"', font, ACCENT_COLOR, 10, cy)
            cy += 18

        cy += 3
        msg_color = TEXT_COLOR
        low_msg = state.message.lower()
        if any(w in low_msg for w in ("соврал", "не существует", "теряете", "проигран")):
            msg_color = FAKE_COLOR
        elif any(w in low_msg for w in ("пройден", "поздравляем", "победа")):
            msg_color = SUCCESS_COLOR
        for line in state.message.split("\n"):
            if cy > center_y + center_h - 10:
                break
            _draw_text(screen, line, font, msg_color, 10, cy)
            cy += 18

        cy += 3
        for ev in state.log:
            if cy > center_y + center_h - 10:
                break
            _draw_text(screen, f"• {ev}", font, COMMAND_COLOR, 10, cy)
            cy += 18

    # Нижняя панель
    bottom_y = height - 110
    _draw_panel(screen, 0, bottom_y, width, 110)
    by = bottom_y + 8

    if not state.actions:
        hint = 'Команды: выход, рестарт, рестарт лвл, тест игры'
        _draw_text(screen, hint, font, COMMAND_COLOR, 10, by)
        by += 18

    if state.actions:
        for action in state.actions:
            if by > bottom_y + 95:
                break
            _draw_text(screen, action, font, TEXT_COLOR, 10, by)
            by += 18

    if state.mode == "menu":
        btn_y = height - 90
        _draw_panel(screen, width // 2 - 150, btn_y, 140, 45)
        _draw_text(screen, "[1] Принять", font, PLAYER_COLOR, width // 2 - 140, btn_y + 12)
        _draw_panel(screen, width // 2 + 10, btn_y, 140, 45)
        _draw_text(screen, "[2] Обвинить", font, FAKE_COLOR, width // 2 + 20, btn_y + 12)
    elif state.mode == "pause":
        _draw_text(screen, state.prompt, font, ACCENT_COLOR, width // 2 - 100, height - 80)
    elif state.mode == "start":
        _draw_text(screen, 'Введите начать для старта', font, ACCENT_COLOR, 10, bottom_y + 8)
    elif state.mode == "input":
        _draw_text(screen, state.prompt, font, TEXT_COLOR, 10, bottom_y + 8)


# ==================== Ввод ====================

class PygameInputAdapter:
    def __init__(self, screen, font, game):
        self.screen = screen
        self.font = font
        self.game = game

    @property
    def state(self):
        return self.game.ui

    def _read_text_line(self, state, clock):
        text_buf = ""
        cursor_blink = False
        cursor_timer = 0

        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit(0)
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        return text_buf.strip()
                    if event.key == pygame.K_BACKSPACE:
                        text_buf = text_buf[:-1]
                    elif event.key == pygame.K_ESCAPE:
                        text_buf = ""
                    elif event.unicode and len(event.unicode) == 1:
                        text_buf += event.unicode

            dt = clock.get_time()
            cursor_timer += dt
            if cursor_timer > 500:
                cursor_blink = not cursor_blink
                cursor_timer = 0

            pygame_render(state, self.screen, self.font)
            input_y = WINDOW_HEIGHT - 110 + 8
            display = state.prompt + text_buf
            if cursor_blink:
                display += "█"
            surf = self.font.render(display, True, TEXT_COLOR)
            self.screen.blit(surf, (10, input_y))
            pygame.display.flip()
            clock.tick(60)

    def _read_menu(self, state, clock):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit(0)
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_1:
                        return "1"
                    if event.key == pygame.K_2:
                        return "2"
                    if event.key == pygame.K_RETURN:
                        continue
                    if event.unicode and len(event.unicode) == 1:
                        return self._read_text_line(state, clock)

            pygame_render(state, self.screen, self.font)
            pygame.display.flip()
            clock.tick(60)

    def _read_enter(self, state, clock):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit(0)
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        return ""
                    if event.unicode and len(event.unicode) == 1:
                        return self._read_text_line(state, clock)

            pygame_render(state, self.screen, self.font)
            pygame.display.flip()
            clock.tick(60)

    def __call__(self, prompt):
        state = self.state
        state.prompt = prompt
        low = prompt.lower()
        if "действие" in low or "перезапустить" in low:
            return self._read_menu(state, pygame.time.Clock())
        if "enter" in low:
            return self._read_enter(state, pygame.time.Clock())
        return self._read_text_line(state, pygame.time.Clock())


def pygame_session(game):
    from game import ExitGame, RestartGame, AutoTest, StartGame

    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Города против робота")
    clock = pygame.time.Clock()
    font = _load_font()

    adapter = PygameInputAdapter(screen, font, game)
    game.input_fn = adapter
    game.print_fn = lambda text: None

    finished_message = ""

    try:
        game.run()
        finished_message = "Игра завершена."
    except ExitGame:
        finished_message = "Игра завершена."
    except RestartGame:
        raise
    except AutoTest:
        raise
    except StartGame:
        raise
    except KeyboardInterrupt:
        finished_message = "Игра завершена."

    game.ui.message = finished_message
    game.ui.actions = ()
    game.ui.prompt = ""
    pygame_render(game.ui, screen, font)
    pygame.display.flip()
    clock.tick(30)
    pygame.time.delay(1500)

    pygame.quit()
