"""Pygame-интерфейс игры Города против робота.

Зелёный фосфорный CRT-терминал в стиле Fallout Pip-Boy.
Запускается через: python main.py --pygame  (или python main.py -p)
"""

import math
import random
import pygame
import sys
import os
from typing import TYPE_CHECKING, Optional

from ui_state import UiState
import atmosphere

if TYPE_CHECKING:
    from game import Game

# ==================== Константы ====================

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FONT_PATH = os.path.join(os.path.dirname(__file__), "data", "font.ttf")

# Цвета — все из atmosphere
CRT_GREEN = atmosphere.CRT_GREEN
CRT_GREEN_DARK = atmosphere.CRT_GREEN_DARK
CRT_GREEN_DIM = atmosphere.CRT_GREEN_DIM
CRT_BG = atmosphere.CRT_BG
CRT_AMBER = atmosphere.CRT_AMBER
CRT_RED = atmosphere.CRT_RED
CRT_WHITE = atmosphere.CRT_WHITE

# Layout
TERMINAL_LEFT = 40
TERMINAL_RIGHT = WINDOW_WIDTH - 40
TERMINAL_TOP = 25
TERMINAL_W = TERMINAL_RIGHT - TERMINAL_LEFT

# Шрифты
FONT_TITLE = 28
FONT_HUD = 22
FONT_LABEL = 18
FONT_CITY = 26
FONT_BODY = 20
FONT_BUTTON = 20
FONT_MODAL_TITLE = 32
FONT_MODAL_TEXT = 22
FONT_INPUT = 24
FONT_SMALL = 16
FONT_BIG = 40


def _load_font(size: int, bold: bool = False) -> pygame.font.Font:
    try:
        font = pygame.font.Font(FONT_PATH, size)
        font.set_bold(bold)
        return font
    except (pygame.error, OSError):
        try:
            return pygame.font.SysFont('consolas,dejavusansmono,ubuntu mono,share tech mono', size, bold=bold)
        except pygame.error:
            return pygame.font.Font(None, size)


# ==================== Отрисовка текста ====================

def _draw_text(surface, text, font, color, x, y):
    glow_surf = font.render(text, True, color)
    for ox, oy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        g = glow_surf.copy()
        g.set_alpha(60)
        surface.blit(g, (x + ox, y + oy))
    surface.blit(glow_surf, (x, y))


# ==================== Отрисовка панели HUD ====================

def _draw_hud(surface, state, fonts):
    hud_font = fonts[1]  # 22
    label_font = fonts[2]  # 18

    # Верхняя строка: название + уровень
    _draw_text(surface, "ГОРОДА ПРОТИВ РОБОТА", hud_font, CRT_GREEN_DIM, TERMINAL_LEFT, TERMINAL_TOP)
    _draw_text(surface, f"УРОВЕНЬ {state.level}  |  ЦЕЛЬ: {state.target_moves} ХОДОВ", hud_font, CRT_GREEN, TERMINAL_LEFT, TERMINAL_TOP + 28)

    # Жизни — справа
    lives_text = f"ИНСПЕКТОР: {'█' * state.player_lives}{'░' * (state.max_player_lives - state.player_lives)}"
    robot_text = f"РОБОТ:     {'█' * state.robot_lives}{'░' * (state.max_robot_lives - state.robot_lives)}"
    if state.player_lives <= 1:
        _draw_text(surface, lives_text, label_font, CRT_RED, TERMINAL_RIGHT - 260, TERMINAL_TOP)
    else:
        _draw_text(surface, lives_text, label_font, CRT_GREEN, TERMINAL_RIGHT - 260, TERMINAL_TOP)
    if state.robot_lives <= 1:
        _draw_text(surface, robot_text, label_font, CRT_RED, TERMINAL_RIGHT - 260, TERMINAL_TOP + 22)
    else:
        _draw_text(surface, robot_text, label_font, CRT_GREEN, TERMINAL_RIGHT - 260, TERMINAL_TOP + 22)


# ==================== Основной рендер ====================

def pygame_render(state, screen, fonts, mouse_pos=None, typewriter=None):
    """Отрисовать кадр в стиле зелёного CRT-терминала."""
    # Кадровый счётчик
    if not hasattr(pygame_render, "_frame"):
        pygame_render._frame = 0
    pygame_render._frame += 1
    frame = pygame_render._frame

    # Очистка — чёрный фон
    screen.fill(CRT_BG)

    # Стартовый экран — отдельная отрисовка
    if state.mode == "start":
        _draw_start_screen(screen, fonts, frame)
        atmosphere.draw_crt_screen(screen, WINDOW_WIDTH, WINDOW_HEIGHT)
        return

    # === Основной экран игры ===

    # 1. HUD
    _draw_hud(screen, state, fonts)

    # 2. Текущий город игрока + буква
    city_y = TERMINAL_TOP + 70
    if state.last_player_city:
        _draw_text(screen, f"ВЫ:       {state.last_player_city.upper()}", fonts[4], CRT_GREEN, TERMINAL_LEFT, city_y)
    if state.required_letter:
        letter_text = f"БУКВА:    {state.required_letter.upper()}"
        if state.mode == "input":
            _draw_text(screen, letter_text, fonts[5], CRT_AMBER, TERMINAL_LEFT, city_y + 28)
        else:
            _draw_text(screen, letter_text, fonts[5], CRT_GREEN_DIM, TERMINAL_LEFT, city_y + 28)

    # 3. Ответ робота
    if state.robot_answer:
        _draw_text(screen, f"РОБОТ:    {state.robot_answer.upper()}", fonts[4], CRT_AMBER, TERMINAL_LEFT, city_y + 60)

    # 4. Статус
    status_texts = {
        "input": "ОЖИДАНИЕ ВВОДА",
        "menu": "ОЖИДАНИЕ РЕШЕНИЯ",
        "pause": "ПЕРЕХОД К СЛЕДУЮЩЕМУ УРОВНЮ",
    }
    status = status_texts.get(state.mode, "ОЖИДАНИЕ")
    status_color = CRT_GREEN if state.mode == "input" else CRT_GREEN_DIM
    _draw_text(screen, f"СТАТУС:   {status}", fonts[2], status_color, TERMINAL_LEFT, city_y + 100)

    # 5. Сообщение (лог)
    msg_y = TERMINAL_TOP + 200
    for line in state.log[-3:]:
        _draw_text(screen, f"> {line}", fonts[6], CRT_GREEN_DIM, TERMINAL_LEFT, msg_y)
        msg_y += 24

    # 6. Текущее сообщение
    if state.message:
        msg_color = CRT_WHITE
        low = state.message.lower()
        if any(w in low for w in ("соврал", "не существует", "теряете")):
            msg_color = CRT_RED
        elif any(w in low for w in ("пройден", "поздравляем", "победа")):
            msg_color = CRT_GREEN
        elif any(w in low for w in ("ждет", "введите", "доступных")):
            msg_color = CRT_AMBER
        _draw_text(screen, state.message, fonts[4], msg_color, TERMINAL_LEFT, msg_y + 10)

    # 7. Ввод / кнопки
    if state.mode == "input":
        input_text = f"> {state.prompt or 'ВВЕДИТЕ ГОРОД...'}"
        _draw_text(screen, input_text, fonts[5], CRT_GREEN, TERMINAL_LEFT, WINDOW_HEIGHT - 100)
    elif state.mode == "menu":
        _draw_text(screen, "1 — ПРИНЯТЬ И ПРОДОЛЖИТЬ", fonts[5], CRT_GREEN, TERMINAL_LEFT, WINDOW_HEIGHT - 100)
        _draw_text(screen, "2 — ОБВИНИТЬ РОБОТА ВО ЛЖИ", fonts[5], CRT_RED, TERMINAL_LEFT, WINDOW_HEIGHT - 72)

    # CRT-эффекты поверх
    crt_rng = _crt_rng()
    atmosphere.draw_crt_screen(screen, WINDOW_WIDTH, WINDOW_HEIGHT, crt_rng)


# ==================== CRT RNG ====================

_crt_rng_state: list[random.Random] = []


def _crt_rng() -> random.Random:
    if not _crt_rng_state:
        _crt_rng_state.append(random.Random(42))
    return _crt_rng_state[0]


# ==================== Стартовый экран ====================

def _draw_start_screen(surface, fonts, frame: int):
    """Нарисовать CRT-стартовый экран."""
    title_font = fonts[0]  # 28
    body_font = fonts[4]   # 26
    label_font = fonts[2]  # 18
    button_font = fonts[5] # 20

    # Заголовок
    title_text = "ГОРОДА ПРОТИВ РОБОТА"
    _draw_text(surface, title_text, title_font, CRT_GREEN, WINDOW_WIDTH // 2 - 200, 100)

    # Подзаголовок
    subtitle = "[ терминал инспектора // бюро контроля ]"
    _draw_text(surface, subtitle, label_font, CRT_GREEN_DIM, WINDOW_WIDTH // 2 - 160, 145)

    # Разделитель
    pygame.draw.line(surface, CRT_GREEN_DIM, (300, 170), (WINDOW_WIDTH - 300, 170))

    # Лор
    lore_lines = [
        "КОРПОРАЦИЯ-ГОСУДАРСТВО, год 2047.",
        "",
        "Роботы заменили людей на рабочих местах.",
        "Но роботы начали лениться, ошибаться и врать.",
        "",
        "Вас наняли как инспектора для проверки",
        "работы роботов-архивариусов.",
        "",
        "Ваша задача — играть с роботом в города",
        "и ловить его на выдуманном городе.",
        "",
        "Робот может солгать в любой момент.",
        "Обвините его — получите бонус.",
        "Промахнётесь — потеряете жизнь.",
    ]

    lore_y = 190
    for line in lore_lines:
        if line.startswith("КОРПОРАЦИЯ") or line.startswith("Роботы"):
            color = CRT_GREEN_DARK
        elif line.startswith("Вас наняли"):
            color = CRT_GREEN
        elif line.startswith("Робот может"):
            color = CRT_AMBER
        else:
            color = CRT_GREEN_DIM
        surf = label_font.render(line, True, color)
        surface.blit(surf, (WINDOW_WIDTH // 2 - surf.get_width() // 2, lore_y))
        lore_y += 22

    # Правила
    pygame.draw.line(surface, CRT_GREEN_DIM, (300, lore_y + 10), (WINDOW_WIDTH - 300, lore_y + 10))
    lore_y += 30
    rules = [
        "ПРАВИЛА:",
        "  •  Город на последнюю букву предыдущего",
        "  •  Робот иногда ждёт — ловите!",
        "  •  1 — принять  |  2 — обвинить",
        "  •  3 жизни у вас, 1-3 у робота",
    ]
    for rule in rules:
        if rule == "ПРАВИЛА:":
            surf = label_font.render(rule, True, CRT_GREEN)
        else:
            surf = label_font.render(rule, True, CRT_GREEN_DIM)
        surface.blit(surf, (WINDOW_WIDTH // 2 - surf.get_width() // 2, lore_y))
        lore_y += 22

    # Кнопка с пульсацией
    btn_y = WINDOW_HEIGHT - 140
    pulse = int(16 + 12 * math.sin(frame * 0.08))
    btn_color = tuple(min(255, c + pulse) for c in CRT_GREEN)

    btn_text = ">>> НАЧАТЬ >>>"
    btn_surf = button_font.render(btn_text, True, btn_color)
    surface.blit(btn_surf, (WINDOW_WIDTH // 2 - btn_surf.get_width() // 2, btn_y))

    hint = "НАЖМИТЕ ENTER ИЛИ ВВЕДИТЕ «НАЧАТЬ»"
    _draw_text(surface, hint, label_font, CRT_GREEN_DIM, WINDOW_WIDTH // 2 - 120, WINDOW_HEIGHT - 80)


# ==================== Модальное окно ====================

def _draw_modal(surface, title, text_lines, accent_color=CRT_GREEN):
    overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
    overlay.fill((2, 5, 2, 180))
    surface.blit(overlay, (0, 0))

    modal_w = 500
    modal_h = 240
    modal_x = (WINDOW_WIDTH - modal_w) // 2
    modal_y = (WINDOW_HEIGHT - modal_h) // 2

    # Рамка — тонкая зелёная линия
    pygame.draw.rect(surface, accent_color, (modal_x, modal_y, modal_w, modal_h), 2)
    pygame.draw.rect(surface, CRT_BG, (modal_x + 2, modal_y + 2, modal_w - 4, modal_h - 4))

    title_surf = _load_font(FONT_MODAL_TITLE).render(title, True, accent_color)
    surface.blit(title_surf, (modal_x + (modal_w - title_surf.get_width()) // 2, modal_y + 25))

    ty = modal_y + 70
    for line in text_lines:
        line_surf = _load_font(FONT_MODAL_TEXT).render(line, True, CRT_GREEN)
        surface.blit(line_surf, (modal_x + (modal_w - line_surf.get_width()) // 2, ty))
        ty += 28

    btn_surf = _load_font(FONT_BUTTON).render("ENTER", True, CRT_GREEN_DIM)
    surface.blit(btn_surf, (modal_x + (modal_w - btn_surf.get_width()) // 2, modal_y + modal_h - 35))


# ==================== Вспышка ====================

def _draw_flash(surface, color, alpha, duration):
    if duration <= 0:
        return
    flash_surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
    flash_surf.set_alpha(min(60, alpha * duration // 12))
    flash_surf.fill(color)
    surface.blit(flash_surf, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)


# ==================== Ввод ====================

class PygameInputAdapter:
    """Адаптер ввода: превращает pygame-события в input_fn для game.Game."""

    def __init__(self, screen, font, game, font_bold=None, font_regular=None, font_small=None):
        self.screen = screen
        self.font = font
        self.game = game
        self.font_bold = font_bold or font
        self.font_regular = font_regular or font
        self.font_small = font_small or font
        # Для звуковых триггеров
        self._prev_robot_state: str = ""
        self._prev_player_lives: int = 0
        self._prev_robot_lives: int = 0
        self._prev_mode: str = ""
        # Для побуквенной печати
        self._typewriter: Optional[atmosphere.TypewriterState] = None

    @property
    def state(self):
        return self.game.ui

    def _check_sounds(self) -> None:
        ui = self.state
        if ui.robot_state == "lie_exposed" and self._prev_robot_state != "lie_exposed":
            atmosphere.play_sound("success", 0.6)
        if ui.robot_state == "player_error" and self._prev_robot_state != "player_error":
            atmosphere.play_sound("error", 0.5)
        if ui.player_lives < self._prev_player_lives:
            atmosphere.play_sound("life_loss", 0.5)
        if ui.mode == "pause" and self._prev_mode != "pause":
            atmosphere.play_sound("level_up", 0.4)

    def _update_typewriter(self, dt: float) -> None:
        answer = self.state.robot_answer
        if answer and self._typewriter:
            if self._typewriter.text == answer:
                self._typewriter.update(dt)
            else:
                self._typewriter = atmosphere.TypewriterState(answer, speed=30)
                self._typewriter.update(dt)
        elif not answer:
            self._typewriter = None

    def _render(self):
        self._check_sounds()
        self._update_typewriter(16.0)
        pygame_render(self.state, self.screen, self.fonts, self.mouse_pos, self._typewriter)
        pygame.display.flip()
        # Сохраняем состояния
        self._prev_robot_state = self.state.robot_state
        self._prev_player_lives = self.state.player_lives
        self._prev_robot_lives = self.state.robot_lives
        self._prev_mode = self.state.mode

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
                        atmosphere.play_sound("click", 0.3)
                        return text_buf.strip()
                    if event.key == pygame.K_BACKSPACE:
                        text_buf = text_buf[:-1]
                        atmosphere.play_sound("click", 0.2)
                    elif event.key == pygame.K_ESCAPE:
                        text_buf = ""
                    elif event.unicode and len(event.unicode) == 1:
                        text_buf += event.unicode
                        atmosphere.play_sound("click", 0.3)
            dt = clock.get_time()
            cursor_timer += dt
            if cursor_timer > 500:
                cursor_blink = not cursor_blink
                cursor_timer = 0
            pygame_render(state, self.screen, self.fonts, self.mouse_pos, self._typewriter)
            input_y = WINDOW_HEIGHT - 80
            display = state.prompt + text_buf
            if cursor_blink:
                display += chr(9608)
            surf = self.font.render(display, True, CRT_GREEN)
            self.screen.blit(surf, (TERMINAL_LEFT, input_y))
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
            pygame_render(state, self.screen, self.fonts, self.mouse_pos, self._typewriter)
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
            pygame_render(state, self.screen, self.fonts, self.mouse_pos, self._typewriter)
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


# ==================== Игровой цикл ====================

def pygame_session(game):
    from game import ExitGame, RestartGame, AutoTest, StartGame

    pygame.init()

    # Инициализация звуков
    atmosphere.load_sounds()
    atmosphere.play_sound("boot", 0.4)
    pygame.time.delay(300)
    atmosphere.play_sound("crt_hum", 0.15, loop=True)

    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Города против робота")
    clock = pygame.time.Clock()
    font_regular = _load_font(FONT_BODY)
    font_bold = _load_font(FONT_HUD, bold=True)
    font_small = _load_font(FONT_LABEL)
    font_title = _load_font(FONT_TITLE)
    font_city = _load_font(FONT_CITY)
    font_input = _load_font(FONT_INPUT)
    font_button = _load_font(FONT_BUTTON)
    fonts = (font_title, font_bold, font_small, font_city, font_input, font_button)

    adapter = PygameInputAdapter(screen, font_regular, game, font_bold, font_regular, font_small)
    adapter.fonts = fonts
    game.input_fn = adapter
    game.print_fn = lambda text: None

    adapter.mouse_pos = None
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
        for level in range(1, 11):
            game.ui.mode = "input"
            game.ui.last_player_city = ""
            game.ui.robot_answer = ""
            game.ui.required_letter = ""
            game.ui.message = f"УРОВЕНЬ {level}. Назовите любой российский город."
            game.ui.actions = ()
            game.ui.log.clear()

            try:
                result = game.play_level(level)
            except (RestartGame, AutoTest):
                raise
            except ExitGame:
                finished_message = "Игра завершена."
                break

            pygame_render(game.ui, screen, fonts, adapter.mouse_pos, adapter._typewriter)
            pygame.display.flip()
            clock.tick(30)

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
                    pygame_render(game.ui, screen, fonts, adapter.mouse_pos, adapter._typewriter)
                    pygame.display.flip()
                    clock.tick(60)
                if not waiting:
                    break
                continue

            finished_message = "УРОВЕНЬ ПРОИГРАН."
            break

    game.ui.message = finished_message
    game.ui.actions = ()
    game.ui.prompt = ""
    pygame_render(game.ui, screen, fonts, adapter.mouse_pos, adapter._typewriter)
    pygame.display.flip()
    clock.tick(30)
    pygame.time.delay(1500)

    # Очистка
    atmosphere.stop_all()
    pygame.quit()
