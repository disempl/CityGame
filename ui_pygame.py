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

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 800
FONT_PATH = os.path.join(os.path.dirname(__file__), "data", "font.ttf")

# Layout
MARGIN = 20
PANEL_PADDING = 20
TOP_PANEL_HEIGHT = 80
BOTTOM_PANEL_HEIGHT = 140
CENTER_GAP = 15

# Button positions for start mode
START_BTN_X = WINDOW_WIDTH // 2 - 100
START_BTN_Y_OFFSET = -50
START_BTN_W = 200
START_BTN_H = 40

# Colors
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
INPUT_BG = (20, 20, 35)
BUTTON_HOVER = (50, 50, 80)

# Правила игры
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

def _load_font(size: int, bold: bool = False) -> pygame.font.Font:
    try:
        font = pygame.font.Font(FONT_PATH, size)
        font.set_bold(bold)
        return font
    except (pygame.error, OSError):
        return pygame.font.SysFont("arial", size, bold=bold)


def _draw_text(surface, text, font, color, x, y):
    surf = font.render(text, True, color)
    surface.blit(surf, (x, y))
    return surf.get_height()


def _draw_panel(surface, x, y, width, height):
    pygame.draw.rect(surface, PANEL_BG, (x, y, width, height), border_radius=8)
    pygame.draw.rect(surface, PANEL_BORDER, (x, y, width, height), 2, border_radius=8)


def _draw_button(surface, text, font, x, y, width, height, color, hover=False):
    btn_color = BUTTON_HOVER if hover else PANEL_BG
    pygame.draw.rect(surface, btn_color, (x, y, width, height), border_radius=8)
    pygame.draw.rect(surface, color, (x, y, width, height), 2, border_radius=8)
    _draw_text(surface, text, font, color, x + 15, y + height // 2 - 12)


def _lives_bar(current, maximum, symbol, color):
    current = max(0, min(current, maximum))
    filled = symbol * current
    empty = "·" * (maximum - current)
    return filled + empty


# ==================== Рендер ====================

def pygame_render(state, screen, font_bold, font_regular, font_small):
    screen.fill(BG_COLOR)
    width = WINDOW_WIDTH
    height = WINDOW_HEIGHT

    # Верхняя панель
    _draw_panel(screen, MARGIN, MARGIN, width - 2 * MARGIN, TOP_PANEL_HEIGHT)
    status = f"УРОВЕНЬ {state.level}  |  Ходы: {state.moves_used}/{state.target_moves}"
    _draw_text(screen, status, font_bold, TEXT_COLOR, MARGIN + 20, MARGIN + 15)

    p_lives = _lives_bar(state.player_lives, state.max_player_lives, "♥", PLAYER_COLOR)
    r_lives = _lives_bar(state.robot_lives, state.max_robot_lives, "⚙", ROBOT_COLOR)
    _draw_text(screen, f"Вы: {p_lives} ({state.player_lives})", font_regular, PLAYER_COLOR, MARGIN + 20, MARGIN + 45)
    _draw_text(screen, f"Робот: {r_lives} ({state.robot_lives})", font_regular, ROBOT_COLOR, width // 2 + 40, MARGIN + 45)

    # Центральная панель
    center_y = MARGIN + TOP_PANEL_HEIGHT + CENTER_GAP
    center_h = height - TOP_PANEL_HEIGHT - BOTTOM_PANEL_HEIGHT - 2 * CENTER_GAP - 2 * MARGIN
    _draw_panel(screen, MARGIN, center_y, width - 2 * MARGIN, center_h)
    cy = center_y + PANEL_PADDING

    if state.mode == "start":
        for line in RULES_TEXT:
            if cy > center_y + center_h - 20:
                break
            if line == "":
                cy += 8
            elif line == "ГОРОДА ПРОТИВ РОБОТА":
                _draw_text(screen, line, font_bold, ACCENT_COLOR, width // 2 - 150, cy)
                cy += 30
            elif line in ("ПРАВИЛА ИГРЫ:", "КОМАНДЫ:"):
                _draw_text(screen, line, font_bold, ACCENT_COLOR, MARGIN + 20, cy)
                cy += 25
            else:
                _draw_text(screen, line, font_regular, TEXT_COLOR, MARGIN + 20, cy)
                cy += 22
    else:
        if state.last_player_city:
            _draw_text(screen, f"Вы:    {state.last_player_city}", font_bold, PLAYER_COLOR, MARGIN + 20, cy)
            cy += 28
        if state.robot_answer:
            low_msg = state.message.lower()
            if any(w in low_msg for w in ("соврал", "не существует")):
                _draw_text(screen, f"Робот: {state.robot_answer}", font_bold, FAKE_COLOR, MARGIN + 20, cy)
            else:
                _draw_text(screen, f"Робот: {state.robot_answer}", font_bold, TEXT_COLOR, MARGIN + 20, cy)
            cy += 28
        if state.required_letter:
            badge_w = 80
            badge_h = 30
            badge_x = MARGIN + 20
            badge_y = cy
            pygame.draw.rect(screen, ACCENT_COLOR, (badge_x, badge_y, badge_w, badge_h), border_radius=6)
            _draw_text(screen, f'Буква: {state.required_letter}', font_small, BG_COLOR, badge_x + 10, badge_y + 6)
            cy += badge_h + 15

        cy += 8
        msg_color = TEXT_COLOR
        low_msg = state.message.lower()
        if any(w in low_msg for w in ("соврал", "не существует", "теряете", "проигран")):
            msg_color = FAKE_COLOR
        elif any(w in low_msg for w in ("пройден", "поздравляем", "победа")):
            msg_color = SUCCESS_COLOR
        for line in state.message.split("\n"):
            if cy > center_y + center_h - 20:
                break
            _draw_text(screen, line, font_regular, msg_color, MARGIN + 20, cy)
            cy += 24

        cy += 8
        for ev in state.log:
            if cy > center_y + center_h - 20:
                break
            _draw_text(screen, f"• {ev}", font_small, COMMAND_COLOR, MARGIN + 20, cy)
            cy += 22

    # Нижняя панель
    bottom_y = center_y + center_h + CENTER_GAP
    _draw_panel(screen, MARGIN, bottom_y, width - 2 * MARGIN, BOTTOM_PANEL_HEIGHT)
    by = bottom_y + PANEL_PADDING

    if not state.actions:
        hint = 'Команды: выход, рестарт, рестарт лвл, тест игры'
        _draw_text(screen, hint, font_small, COMMAND_COLOR, MARGIN + 20, by)
        by += 22

    if state.actions:
        for action in state.actions:
            if by > bottom_y + BOTTOM_PANEL_HEIGHT - 20:
                break
            _draw_text(screen, action, font_regular, TEXT_COLOR, MARGIN + 20, by)
            by += 24

    if state.mode == "menu":
        btn_y = bottom_y + BOTTOM_PANEL_HEIGHT - 60
        btn_w = 180
        btn_h = 40
        hover_0 = False  # можно добавить отслеживание мыши
        hover_1 = False
        _draw_button(screen, "[1] Принять", font_bold, width // 2 - btn_w - 20, btn_y, btn_w, btn_h, PLAYER_COLOR, hover_0)
        _draw_button(screen, "[2] Обвинить", font_bold, width // 2 + 20, btn_y, btn_w, btn_h, FAKE_COLOR, hover_1)
    elif state.mode == "pause":
        _draw_text(screen, state.prompt, font_bold, ACCENT_COLOR, width // 2 - 150, bottom_y + BOTTOM_PANEL_HEIGHT // 2 - 15)
    elif state.mode == "start":
        btn_y = bottom_y + BOTTOM_PANEL_HEIGHT + START_BTN_Y_OFFSET
        _draw_button(screen, "[НАЧАТЬ]", font_bold, START_BTN_X, btn_y, START_BTN_W, START_BTN_H, ACCENT_COLOR)
        _draw_text(screen, "Нажмите кнопку НАЧАТЬ или введите «начать» и нажмите Enter", font_small, COMMAND_COLOR, MARGIN + 20, bottom_y + 15)
    elif state.mode == "input":
        input_rect = pygame.Rect(MARGIN + 20, bottom_y + 15, width - 2 * MARGIN - 40, 40)
        pygame.draw.rect(screen, INPUT_BG, input_rect, border_radius=6)
        pygame.draw.rect(screen, PANEL_BORDER, input_rect, 2, border_radius=6)
        _draw_text(screen, state.prompt, font_regular, TEXT_COLOR, MARGIN + 30, bottom_y + 22)


# ==================== Ввод ====================

class PygameInputAdapter:
    def __init__(self, screen, font, game, font_bold=None, font_regular=None, font_small=None):
        self.screen = screen
        self.font = font
        self.game = game
        self.font_bold = font_bold or font
        self.font_regular = font_regular or font
        self.font_small = font_small or font

    @property
    def state(self):
        return self.game.ui

    def _render(self):
        """Перерисовать экран после возврата из ввода."""
        pygame_render(self.state, self.screen, self.font_bold, self.font_regular, self.font_small)
        pygame.display.flip()

    def _read_text_line(self, state, clock):
        text_buf = ""
        cursor_blink = False
        cursor_timer = 0
        # Координаты кнопки "начать" для режима start
        bottom_y = WINDOW_HEIGHT - BOTTOM_PANEL_HEIGHT - MARGIN
        start_btn_y = bottom_y + BOTTOM_PANEL_HEIGHT + START_BTN_Y_OFFSET

        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit(0)
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    # Проверяем клик по кнопке "начать"
                    mx, my = event.pos
                    if (START_BTN_X <= mx <= START_BTN_X + START_BTN_W and
                            start_btn_y <= my <= start_btn_y + START_BTN_H):
                        return "начать"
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

            pygame_render(state, self.screen, self.font_bold, self.font_regular, self.font_small)
            input_y = WINDOW_HEIGHT - BOTTOM_PANEL_HEIGHT + 22
            display = state.prompt + text_buf
            if cursor_blink:
                display += "█"
            surf = self.font.render(display, True, TEXT_COLOR)
            self.screen.blit(surf, (WINDOW_WIDTH // 2 - 200, input_y))
            pygame.display.flip()
            clock.tick(60)

        return text_buf.strip()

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

            pygame_render(state, self.screen, self.font_bold, self.font_regular, self.font_small)
            pygame.display.flip()
            clock.tick(60)

        return ""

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

            pygame_render(state, self.screen, self.font_bold, self.font_regular, self.font_small)
            pygame.display.flip()
            clock.tick(60)

        return ""

    def __call__(self, prompt):
        state = self.state
        state.prompt = prompt
        low = prompt.lower()
        if "действие" in low or "перезапустить" in low:
            result = self._read_menu(state, pygame.time.Clock())
            self._render()
            return result
        if "enter" in low:
            result = self._read_enter(state, pygame.time.Clock())
            self._render()
            return result
        result = self._read_text_line(state, pygame.time.Clock())
        self._render()
        return result


def pygame_session(game):
    from game import ExitGame, RestartGame, AutoTest, StartGame

    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Города против робота")
    clock = pygame.time.Clock()
    font_regular = _load_font(20)
    font_bold = _load_font(22, bold=True)
    font_small = _load_font(16)

    adapter = PygameInputAdapter(screen, font_regular, game, font_bold, font_regular, font_small)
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
        # Стартовый экран пройден — запускаем уровни напрямую
        for level in range(1, 11):
            # Сброс состояния UI перед уровнем
            game.ui.mode = "input"
            game.ui.last_player_city = ""
            game.ui.robot_answer = ""
            game.ui.required_letter = ""
            game.ui.message = f"Уровень {level}. Назовите любой российский город."
            game.ui.actions = ()
            game.ui.log.clear()

            try:
                result = game.play_level(level)
            except RestartGame:
                raise
            except AutoTest:
                raise
            except ExitGame:
                finished_message = "Игра завершена."
                break

            # Рендер после уровня
            pygame_render(game.ui, screen, font_bold, font_regular, font_small)
            pygame.display.flip()
            clock.tick(30)

            # Накопление статистики
            game.total_stats.moves_used += result.stats.moves_used
            game.total_stats.robot_lies += result.stats.robot_lies
            game.total_stats.lies_revealed += result.stats.lies_revealed
            game.total_stats.lies_missed += result.stats.lies_missed
            game.total_stats.wrong_accusations += result.stats.wrong_accusations

            if result.won:
                if level == 10:
                    game.print_final()
                    finished_message = "Поздравляем! Вы прошли все уровни."
                    break
                # Ждём Enter для перехода к следующему уровню
                game.ui.mode = "pause"
                game.ui.actions = ()
                game.ui.prompt = ""
                waiting = True
                while waiting:
                    for event in pygame.event.get():
                        if event.type == pygame.QUIT:
                            finished_message = "Игра завершена."
                            waiting = False
                            break
                        if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                            waiting = False
                            break
                    if not waiting:
                        break
                    pygame_render(game.ui, screen, font_bold, font_regular, font_small)
                    pygame.display.flip()
                    clock.tick(60)
                if not waiting:
                    break
                continue

            finished_message = "Уровень проигран."
            break

    game.ui.message = finished_message
    game.ui.actions = ()
    game.ui.prompt = ""
    pygame_render(game.ui, screen, font_bold, font_regular, font_small)
    pygame.display.flip()
    clock.tick(30)
    pygame.time.delay(1500)

    pygame.quit()
