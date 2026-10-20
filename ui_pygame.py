"""Терминальный интерфейс «Бюро Топонимической Проверки».

CRT-терминал без кнопок — только текст, строки и псевдографика.
Все действия через стрелки + Enter.
Полностью совместим с game.run().

Запуск: python main.py --pygame
"""

import sys
import random
import math
import threading
import queue
from typing import TYPE_CHECKING, Optional, Tuple

import pygame
import os

from ui_state import UiState, CRT
from atmosphere import (
    TypewriterState, load_sounds,
    play_sound, stop_all, play_key_click,
    play_tube_flicker, play_tune_in, play_switch,
)

if TYPE_CHECKING:
    from game import Game

# ================================================================
#  Константы
# ================================================================

WINDOW_W = 1280
WINDOW_H = 720

ZONE_MARGIN_X = 48
ZONE_TOP_H = 105
ZONE_SEP = 2
ZONE_BOTTOM_Y = WINDOW_H - 140

# Шрифты
FONT_PATH = os.path.join(os.path.dirname(__file__), "data", "font.ttf")

FNT_TITLE = 30
FNT_STATUS = 20
FNT_BODY = 22
FNT_CITY = 34
FNT_BIG_LETTER = 90
FNT_CMD = 24
FNT_LOG = 18
FNT_MODAL = 36
FNT_FACE = 20


def _font(size: int) -> pygame.font.Font:
    if not hasattr(_font, "_cache"):
        _font._cache = {}
    if size not in _font._cache:
        try:
            _font._cache[size] = pygame.font.Font(FONT_PATH, size)
        except (pygame.error, OSError):
            _font._cache[size] = pygame.font.SysFont(
                'dejavusansmono,consolas,ubuntu mono', size
            )
    return _font._cache[size]


# ================================================================
#  Утилиты отрисовки
# ================================================================

def _draw_text(surf, text: str, color: Tuple[int, int, int],
               x: int, y: int, font_size: int):
    f = _font(font_size)
    s = f.render(text, True, color)
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        g = s.copy()
        g.set_alpha(50)
        surf.blit(g, (x + dx, y + dy))
    surf.blit(s, (x, y))
    return y + s.get_height() + 4


def _draw_text_cx(surf, text: str, color: Tuple[int, int, int],
                  cx: int, y: int, font_size: int):
    f = _font(font_size)
    s = f.render(text, True, color)
    x = cx - s.get_width() // 2
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        g = s.copy()
        g.set_alpha(50)
        surf.blit(g, (x + dx, y + dy))
    surf.blit(s, (x, y))


def _draw_line(surf, x1: int, y: int, x2: int, color=None):
    if color is None:
        color = CRT.BORDER
    pygame.draw.line(surf, color, (x1, y), (x2, y))


# ================================================================
#  CRT-оверлеи
# ================================================================

_scanline_surf: Optional[pygame.Surface] = None


def _get_scanline(w: int, h: int) -> pygame.Surface:
    global _scanline_surf
    if _scanline_surf is None or _scanline_surf.get_size() != (w, h):
        _scanline_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(0, h, 3):
            pygame.draw.line(_scanline_surf, (0, 0, 0, 30), (0, y), (w, y))
    return _scanline_surf


def _apply_crt_effects(surf: pygame.Surface, w: int, h: int, ui: UiState):
    """Наложить все CRT-эффекты в конце кадра."""
    # Сканлайны
    scan = _get_scanline(w, h)
    scan.set_alpha(28)
    surf.blit(scan, (0, 0))

    # Виньетка
    vig = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    max_r = math.sqrt(cx * cx + cy * cy)
    for r in range(int(max_r), 0, -8):
        alpha = int(70 * (1 - r / max_r))
        pygame.draw.circle(vig, (0, 0, 0, alpha), (cx, cy), r)
    surf.blit(vig, (0, 0))

    # Мерцание
    if random.random() < 0.004:
        flk = pygame.Surface((w, h), pygame.SRCALPHA)
        flk.fill((0, 0, 0, random.randint(2, 5)))
        surf.blit(flk, (0, 0))

    # Вспышка
    if ui.flash_timer > 0 and ui.flash_color:
        fl = pygame.Surface((w, h), pygame.SRCALPHA)
        intensity = int(200 * (ui.flash_timer / 0.25))
        fl.fill((*ui.flash_color, max(0, min(255, intensity))))
        surf.blit(fl, (0, 0))


# ================================================================
#  Лицо робота
# ================================================================

ROBOT_FACES = {
    "waiting":   "[-_-]",
    "answered":  "[o_o]",
    "player_ok": "[^_^]",
    "player_bad":"[!_!]",
    "caught":    "[x_x]",
    "damaged":   "[>_<]",
    "idle":      "[___]",
}

ROBOT_FACES_BLINK = {
    "waiting":   "[-_-]",
    "answered":  "[-_-]",
    "player_ok": "[^-_]",
    "player_bad":"[!_-]",
    "caught":    "[x_x]",
    "damaged":   "[>-_]",
    "idle":      "[___]",
}


def _get_robot_face(ui: UiState) -> str:
    if ui.robot_blinking:
        return ROBOT_FACES_BLINK.get(ui.robot_face, "[___]")
    return ROBOT_FACES.get(ui.robot_face, "[___]")


# ================================================================
#  Индикаторы жизней
# ================================================================

def _life_str(lives: int, total: int, char: str = "#", blank: str = "-") -> str:
    if total <= 0:
        return blank * max(total, 1)
    return char * max(0, lives) + blank * max(0, total - lives)


# ================================================================
#  Терминальная строка
# ================================================================

def _draw_terminal_item(surf, text: str, selected: bool, enabled: bool,
                        w: int, y: int, font_size: int = FNT_CMD,
                        danger: bool = False):
    x = ZONE_MARGIN_X + 20
    f = _font(font_size)
    tw = f.size(text)[0]
    pad = 10
    h = f.get_linesize() + 6

    if selected and enabled:
        bg = CRT.SELECT_AMBER if danger else CRT.SELECT_BG
        fg = CRT.SELECT_TEXT
        rect = pygame.Rect(x - pad, y - 4, tw + pad * 2, h)
        pygame.draw.rect(surf, bg, rect)
        txt_color = fg
    else:
        txt_color = CRT.DIM

    _draw_text(surf, text, txt_color, x, y, font_size)


# ================================================================
#  Отрисовка экрана
# ================================================================

def _draw_status(surf, ui: UiState, w: int):
    """Верхняя статусная зона."""
    x = ZONE_MARGIN_X

    _draw_text(surf, "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", CRT.BORDER_ON, x, 12, FNT_TITLE)
    _draw_line(surf, x, 42, w - x)

    y = 58
    _draw_text(surf, f"УРОВЕНЬ  {ui.level:02d}", CRT.LABEL, x, y, FNT_STATUS)
    _draw_text(surf, f"ХОДОВ   {ui.moves_made}/{ui.target_moves}", CRT.LABEL, x + 280, y, FNT_STATUS)

    player_color = CRT.GREEN
    if ui.life_blink_timer > 0 and ui.life_blink_side == "player":
        player_color = CRT.RED

    robot_color = CRT.AMBER
    if ui.life_blink_timer > 0 and ui.life_blink_side == "robot":
        robot_color = CRT.RED

    plives = _life_str(ui.player_lives, ui.max_player_lives, "#", "-")
    rlive = _life_str(ui.robot_lives, ui.max_robot_lives, "#", "-")

    _draw_text(surf, f"ИНСПЕКТОР [{plives}]", player_color, x, y + 22, FNT_STATUS)
    _draw_text(surf, f"РОБОТ     [{rlive}]", robot_color, x + 420, y + 22, FNT_STATUS)


def _draw_data(surf, ui: UiState, w: int):
    """Основная зона данных."""
    x = ZONE_MARGIN_X
    y = ZONE_TOP_H + ZONE_SEP + 10

    # БУКВА
    _draw_text(surf, "БУКВА:", CRT.LABEL, x, y, FNT_BODY)
    if ui.required_letter:
        big = ui.required_letter.upper()
        f = _font(FNT_BIG_LETTER)
        s = f.render(big, True, CRT.GREEN)
        glow = s.copy()
        glow.set_alpha(50)
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            surf.blit(glow, (40 + dx, y - 10 + dy))
        surf.blit(s, (40, y - 10))
    else:
        _draw_text(surf, "—", CRT.DIM, 140, y, FNT_BODY)
    y += 45

    # Разделитель
    _draw_line(surf, x, y, w - x)
    y += 12

    # Город игрока
    if ui.player_city:
        _draw_text(surf, "ВАШ ГОРОД:", CRT.LABEL, x, y, FNT_BODY)
        _draw_text(surf, ui.player_city.upper(), CRT.MAIN, 160, y, FNT_CITY)
        y += 44

    # Ответ робота
    if ui.robot_answer:
        _draw_text(surf, "РОБОТ:", CRT.LABEL, x, y, FNT_BODY)
        _draw_text(surf, ui.robot_answer.upper(), CRT.AMBER, 120, y, FNT_CITY)
        y += 44

    # Сообщение
    if ui.message:
        msg_color = CRT.DIM
        low = ui.message.lower()
        if any(w in low for w in ("ошибк", "не существ", "теряет", "неверн")):
            msg_color = CRT.RED
        elif any(w in low for w in ("соврал", "ложь", "нарушен")):
            msg_color = CRT.AMBER
        elif any(w in low for w in ("раскрыт", "поздрав", "побед", "отключ")):
            msg_color = CRT.GREEN

        _draw_text(surf, "СООБЩЕНИЕ:", CRT.LABEL, x, y, FNT_BODY)
        _draw_text(surf, ui.message, msg_color, 160, y, FNT_BODY)
        y += 32

    # Лицо робота
    y += 6
    face = _get_robot_face(ui)
    _draw_text(surf, f"РОБОТ: {face}   СТАТУС: {ui.robot_face.upper()}",
               CRT.DIM, x, y, FNT_FACE)
    y += 24

    # Разделитель
    _draw_line(surf, x, y, w - x)
    y += 10

    # Лог
    if ui.log:
        _draw_text(surf, "ЛОГ:", CRT.LABEL, x, y, FNT_BODY)
        y += 18
        for entry in ui.log:
            _draw_text(surf, f"> {entry}", CRT.DIM, x + 10, y, FNT_LOG)
            y += 18
    y += 8


def _draw_bottom(surf, ui: UiState, w: int, h: int):
    """Нижняя командная зона."""
    mode = ui.mode
    y = h - 10

    if mode == "playing_input":
        prompt = ui.input_prompt or ">"
        text = prompt + ui.input_text
        blink = (int(pygame.time.get_ticks() / 500) % 2) == 1
        if blink:
            text += chr(9608)
        _draw_text(surf, text, CRT.INPUT_TEXT, ZONE_MARGIN_X, h - 55, FNT_CMD)

    elif mode == "playing_menu":
        y = h - 10 - len(ui.menu_items) * 28
        for i, item in enumerate(ui.menu_items):
            _draw_terminal_item(surf, item, i == ui.menu_index, True, w, y, FNT_CMD)
            y += 28

    elif mode == "playing_confirm":
        cx = w // 2
        _draw_text_cx(surf, "ПОДТВЕРДИТЬ ОБВИНЕНИЕ?", CRT.AMBER, cx, h - 100, FNT_MODAL)
        y = h - 65
        _draw_terminal_item(surf, "НЕТ", True, True, w, y, FNT_CMD)
        y += 30
        _draw_terminal_item(surf, "ДА", False, True, w, y, FNT_CMD, danger=True)

    elif mode == "playing_waiting":
        blink = (int(pygame.time.get_ticks() / 500) % 2) == 0
        text = "[ НАЖМИТЕ ENTER ]" if blink else "[           ]"
        _draw_text_cx(surf, text, CRT.LABEL, w // 2, h - 50, FNT_CMD)

    elif mode == "loading_level":
        cx = w // 2
        ly = h // 2 - 60
        for i, line in enumerate(ui.loading_lines[:ui.loading_index + 1]):
            _draw_text_cx(surf, f"> {line}", CRT.MAIN, cx, ly + i * 24, FNT_CMD)

    elif mode == "level_complete":
        cx = w // 2
        y = h // 2 - 25
        _draw_text_cx(surf, "РОБОТ ОТКЛЮЧЁН", CRT.GREEN, cx, y - 35, FNT_MODAL)
        _draw_text_cx(surf, f"УРОВЕНЬ {ui.level:02d} ПРОЙДЕН", CRT.MAIN, cx, y, FNT_MODAL)
        _draw_text_cx(surf, "> СЛЕДУЮЩИЙ УРОВЕНЬ", True, True, w, y + 50, FNT_CMD)

    elif mode == "level_defeated":
        cx = w // 2
        y = h // 2 - 25
        _draw_text_cx(surf, "ИНСПЕКТОР ОТСТРАНЁН", CRT.RED, cx, y - 35, FNT_MODAL)
        _draw_text_cx(surf, "ВЫ ПОТЕРЯЛИ ВСЕ ЖИЗНИ", CRT.AMBER, cx, y, FNT_MODAL)
        _draw_text_cx(surf, "> ПОВТОРИТЬ УРОВЕНЬ", True, True, w, y + 50, FNT_CMD)
        _draw_text_cx(surf, "  ВЫЙТИ", False, False, w, y + 80, FNT_CMD)

    elif mode == "final_victory":
        cx = w // 2
        _draw_text_cx(surf, "★ ПОБЕДА ★", CRT.GREEN, cx, h // 2 - 60, FNT_MODAL)
        _draw_text_cx(surf, "ВЫ ПОБЕДИЛИ РОБОТА НА ВСЕХ 10 УРОВНЯХ", CRT.AMBER, cx, h // 2 - 25, FNT_BODY)
        y = h // 2 + 10
        _draw_text_cx(surf, f"ХОДОВ: {ui.moves_made}", CRT.DIM, cx, y, FNT_CMD)
        _draw_text_cx(surf, "[ ENTER — В МЕНЮ ]", CRT.LABEL, cx, y + 50, FNT_CMD)

    elif mode == "final_defeat":
        cx = w // 2
        _draw_text_cx(surf, "ИНСПЕКТОР ОТСТРАНЁН НАВСЕГДА", CRT.RED, cx, h // 2 - 20, FNT_MODAL)
        _draw_text_cx(surf, "[ ENTER — В МЕНЮ ]", CRT.LABEL, cx, h // 2 + 30, FNT_CMD)

    elif mode == "start_screen":
        # Старт не рисуем — есть boot screen
        pass


def render_frame(surf, ui: UiState, w: int, h: int):
    surf.fill(CRT.BG)
    if ui.mode != "start_screen":
        _draw_status(surf, ui, w)
        _draw_line(surf, 0, ZONE_TOP_H, w, CRT.BORDER)
        _draw_data(surf, ui, w)
        _draw_line(surf, 0, ZONE_TOP_H + 520, w, CRT.BORDER)
        _draw_bottom(surf, ui, w, h)
    _apply_crt_effects(surf, w, h, ui)


# ================================================================
#  Адаптер ввода (TerminalInput)
# ================================================================

class TerminalInput:
    """Адаптер ввода: стрелки+Enter → строки для game.run().

    Работает как callable: game.run() вызывает self(prompt) и получает
    результат, предварительно обработанный через on_key/on_char.
    """

    def __init__(self, screen, game):
        self.screen = screen
        self.game = game
        self._prev_face = "idle"
        self._prev_lives_p = 0
        self._prev_mode = ""
        self._pending_result: Optional[str] = None  # результат, ждущий прочтения
        self.input_queue: queue.Queue = queue.Queue()  # очередь для ввода из pygame-цикла
        self._prev_pressed: set = set()  # клавиши, нажатые в предыдущем кадре

    @property
    def state(self):
        return self.game.ui

    # ---- Звуки ----

    def _check_sounds(self):
        ui = self.state
        if ui.robot_face == "player_ok" and self._prev_face != "player_ok":
            play_sound("success", 0.5)
        if ui.robot_face == "player_bad" and self._prev_face != "player_bad":
            play_sound("error", 0.5)
        if ui.player_lives < self._prev_lives_p:
            play_sound("life_loss", 0.5)
        if ui.mode != self._prev_mode and self._prev_mode:
            play_switch()
        self._prev_face = ui.robot_face
        self._prev_lives_p = ui.player_lives
        self._prev_mode = ui.mode

    # ---- Обновление таймеров ----

    def update_timers(self, dt: float):
        ui = self.state
        if ui.mode not in ("start_screen",):
            ui.robot_blink_timer -= dt
            if ui.robot_blink_timer <= 0:
                ui.robot_blinking = False
            if not ui.robot_blinking:
                ui.robot_next_blink -= dt
                if ui.robot_next_blink <= 0:
                    ui.robot_blinking = True
                    ui.robot_blink_timer = 0.1
                    ui.robot_next_blink = random.uniform(2.5, 5.0)
        if ui.flash_timer > 0:
            ui.flash_timer -= dt
            if ui.flash_timer < 0:
                ui.flash_timer = 0
        if ui.shake_timer > 0:
            ui.shake_timer -= dt
            if ui.shake_timer < 0:
                ui.shake_timer = 0
            else:
                ui.shake_offset_x = random.randint(-2, 2)
                ui.shake_offset_y = random.randint(-2, 2)
        if ui.life_blink_timer > 0:
            ui.life_blink_timer -= dt
        if ui.mode == "loading_level":
            ui.loading_timer -= dt
            if ui.loading_timer <= 0 and ui.loading_index < len(ui.loading_lines) - 1:
                ui.loading_index += 1
                ui.loading_timer = 0.2

    # ---- Обработка клавиатуры (кадр за кадром) ----

    def _key_to_char(self, key: int) -> Optional[str]:
        """Преобразовать pygame keycode в символ буквы."""
        if pygame.K_a <= key <= pygame.K_z:
            return chr(ord('a') + key - pygame.K_a)
        if pygame.K_0 <= key <= pygame.K_9:
            return chr(ord('0') + key - pygame.K_0)
        return None

    def process_keyboard(self):
        """Обработать нажатия клавиш через pygame.key.get_pressed().

        Добавляем букву ТОЛЬКО при нажатии (edge detection), не при удержании.
        ENTER отправляет результат в input_queue.
        """
        ui = self.state
        if ui.mode not in ("input", "playing_input"):
            return

        pressed = {k for k, v in pygame.key.get_pressed().items() if v}
        new_presses = pressed - self._prev_pressed

        for key in new_presses:
            if key == pygame.K_RETURN:
                city = ui.input_text.strip()
                ui.input_text = ""
                self.input_queue.put(city if city else "1")
            elif key == pygame.K_BACKSPACE:
                ui.input_text = ui.input_text[:-1]
            elif key == pygame.K_ESCAPE:
                ui.input_text = ""
            else:
                ch = self._key_to_char(key)
                if ch:
                    ui.input_text += ch

        # Обновляем множество нажатых клавиш
        self._prev_pressed = pressed

    # ---- Обработка клавиш ----

    def on_key(self, key: int) -> Optional[str]:
        """Обработать клавишу. Вернуть строку для game.run() или None."""
        ui = self.state
        mode = ui.mode

        # game.run() напрямую ставит режим "input" (через player_move).
        # Обработка ввода города в этом режиме.
        if mode == "input":
            if key == pygame.K_RETURN:
                city = ui.input_text.strip()
                ui.input_text = ""
                return city if city else None
            if key == pygame.K_BACKSPACE:
                ui.input_text = ui.input_text[:-1]
                return None
            if key == pygame.K_ESCAPE:
                ui.input_text = ""
                return None
            return None  # навигация или ничего

        # game.run() напрямую ставит режим "menu" (через wait_for_choice)
        if mode == "menu":
            if key == pygame.K_UP:
                ui.menu_index = max(0, ui.menu_index - 1)
                play_switch()
            elif key == pygame.K_DOWN:
                ui.menu_index = min(len(ui.menu_items) - 1, ui.menu_index + 1)
                play_switch()
            elif key == pygame.K_RETURN:
                return "1" if ui.menu_index == 0 else "2"
            return None

        # game.run() напрямую ставит режим "pause" (через ask для перехода между уровнями)
        if mode == "pause":
            if key == pygame.K_RETURN:
                return "continue"
            return None

        if mode == "start_screen":
            if key == pygame.K_RETURN:
                self.game.ui._start_done = True
                return "start"  # сигнал начать игру

        elif mode == "loading_level":
            if key == pygame.K_RETURN:
                if ui.loading_index < len(ui.loading_lines) - 1:
                    ui.loading_index += 1
                    ui.loading_timer = 0.1
                    play_switch()
                return None

        elif mode == "playing_menu":
            if key == pygame.K_UP:
                ui.menu_index = max(0, ui.menu_index - 1)
                play_switch()
                return None  # просто навигация
            if key == pygame.K_DOWN:
                ui.menu_index = min(len(ui.menu_items) - 1, ui.menu_index + 1)
                play_switch()
                return None
            if key == pygame.K_RETURN:
                # Возвращаем "1" или "2" — то, что expect game.run()
                idx = ui.menu_index
                return "1" if idx == 0 else "2"

        elif mode == "playing_input":
            if key == pygame.K_RETURN:
                city = ui.input_text.strip()
                ui.input_text = ""
                return city if city else None  # город для game.run()
            if key == pygame.K_BACKSPACE:
                ui.input_text = ui.input_text[:-1]
                return None
            if key == pygame.K_ESCAPE:
                ui.input_text = ""
                return None

        elif mode == "playing_confirm":
            if key == pygame.K_UP:
                ui.menu_index = 0
                play_switch()
            elif key == pygame.K_DOWN:
                ui.menu_index = 1
                play_switch()
            elif key == pygame.K_RETURN:
                # "2" = подтвердить обвинение (ДА)
                return "2" if ui.menu_index == 1 else "1"
            elif key == pygame.K_ESCAPE:
                return "1"  # отмена = НЕТ
            return None

        elif mode == "playing_waiting":
            if key == pygame.K_RETURN:
                return "continue"  # переход к след. уровню

        elif mode == "level_complete":
            if key == pygame.K_RETURN:
                return "next_level"

        elif mode == "level_defeated":
            if key == pygame.K_RETURN:
                return "retry" if ui.menu_index == 0 else "menu"

        elif mode == "final_victory":
            if key == pygame.K_RETURN:
                return "menu"

        return None

    # ==== TERMINAL SIGNALS (не передавать в game.run) ====
    TERMINAL_SIGNALS = frozenset(["start", "continue", "next_level", "retry", "menu"])

    # Режимы, которые game.run() устанавливает напрямую.
    # Они НЕ обрабатываются через on_key — просто показываются на экране.
    GAME_SET_MODES = frozenset(["input", "menu", "pause", "start",
                                 "level_complete", "level_defeated",
                                 "final_victory", "final_defeat"])

    def is_terminal_signal(self, result: str) -> bool:
        """Проверить, является ли результат сигналом терминала."""
        return result in self.TERMINAL_SIGNALS

    def on_char(self, ch: str):
        ui = self.state
        if ui.mode == "playing_input":
            ui.input_text += ch
            play_key_click()
            return ""
        if ui.mode == "playing_menu":
            ui.mode = "playing_input"
            ui.input_text = ch
            return ""
        return ""

    # ---- Callable для game.run() ----

    def __call__(self, prompt: str) -> str:
        """Вызывается game.run() когда нужен ввод.

        Блокируется на input_queue.get() пока pygame-цикл не отправит ввод.
        """
        return self.input_queue.get()  # блокируется пока pygame-цикл не put()


# ================================================================
#  Стартовый экран
# ================================================================

def _draw_boot(surf, timer: float, w: int, h: int):
    cx = w // 2
    y = h // 2 - 80

    lines = [
        ("СИСТЕМА ЗАГРУЗКИ БЮРО v2.047", CRT.BORDER_ON, 0),
        ("ИНИЦИАЛИЗАЦИЯ МОНИТОРА...", CRT.MAIN, 400),
        ("ПРОВЕРКА ПАМЯТИ... OK", CRT.MAIN, 800),
        ("ЗАГРУЗКА БАЗЫ ГОРОДОВ... 12847 ЗАПИСЕЙ", CRT.MAIN, 1200),
        ("СИСТЕМА ГОТОВА.", CRT.GREEN, 1800),
    ]

    for text, color, delay in lines:
        if timer < delay:
            continue
        _draw_text_cx(surf, text, color, cx, y, FNT_CMD)
        y += 32

    if timer >= 2400:
        blink = (int(timer / 500) % 2) == 0
        if blink:
            _draw_text_cx(surf, "[ НАЖМИТЕ ENTER ]", CRT.LABEL, cx, y + 20, FNT_CMD)


# ================================================================
#  Правила
# ================================================================

def _draw_rules(surf, w: int, h: int):
    x = ZONE_MARGIN_X
    cx = w // 2
    y = 40

    _draw_text_cx(surf, "ПРАВИЛА ИГРЫ", CRT.BORDER_ON, cx, y, FNT_MODAL)
    y += 10
    _draw_line(surf, x, y, w - x)
    y += 18

    rules = [
        "ВЫ И РОБОТ ПО ОЧЕРЕДИ НАЗЫВАЕТЕ РОССИЙСКИЕ ГОРОДА.",
        "КАЖДЫЙ СЛЕДУЮЩИЙ ГОРОД ДОЛЖЕН НАЧИНАТЬСЯ НА",
        "ПОСЛЕДНЮЮ БУКВУ ПРЕДЫДУЩЕГО ГОРОДА.",
        "",
        "РОБОТ ИНОГДА ОТВЕЧАЕТ ВЫДУМАННЫМИ ГОРОДАМИ.",
        "ВАША ЗАДАЧА — РАСКРЫТЬ ЛОЖЬ И ОБВИНИТЬ РОБОТА.",
        "",
        "ЕСЛИ РОБОТ СОВРАЛ, А ВЫ НЕ ЗАМЕТИЛИ — ТЕРЯЕТЕ ЖИЗНЬ.",
        "ЕСЛИ ОШИБОЧНО ОБВИНИЛИ ЧЕСТНОГО РОБОТА — ТЕРЯЕТЕ ЖИЗНЬ.",
        "",
        "УРОВНЕЙ: 10    ЖИЗНИ ИНСПЕКТОРА: 3",
        "ЖИЗНИ РОБОТА: 1 (УР.1), 3 (УР.2-10)",
    ]

    for rule in rules:
        if rule == "":
            y += 5
        elif rule.startswith("УРОВНЕЙ:") or rule.startswith("ЖИЗНИ"):
            _draw_text_cx(surf, rule, CRT.AMBER, cx, y, FNT_CMD)
        else:
            _draw_text_cx(surf, rule, CRT.DIM, cx, y, FNT_BODY)
        y += 22

    y += 15
    _draw_text_cx(surf, "[ BACKSPACE — В МЕНЮ ]", CRT.LABEL, cx, y, FNT_CMD)


# ================================================================
#  Главный цикл
# ================================================================

def pygame_session(game):
    from game import ExitGame, RestartGame, AutoTest, StartGame, RestartLevel

    pygame.init()
    pygame.mouse.set_visible(False)
    load_sounds()
    play_sound("boot", 0.3)
    pygame.time.delay(200)
    play_tune_in()

    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    pygame.display.set_caption("ГОРОДА ПРОТИВ РОБОТА — БЮРО ТПП")
    clock = pygame.time.Clock()

    inp = TerminalInput(screen, game)

    phase = "boot"   # boot → menu → rules → game
    menu_index = 0
    boot_start = pygame.time.get_ticks()
    game_running = False  # флаг чтобы не вызывать game.run() каждый кадр
    game_thread: Optional[threading.Thread] = None  # поток для game.run()

    while True:
        now = pygame.time.get_ticks()
        dt = (now - boot_start) / 1000.0  # время в секундах от начала цикла
        boot_start = now

        # ===== ОБРАБОТКА СОБЫТИЙ =====
        if phase == "game":
            # В фазе игры НЕ обрабатываем события здесь —
            # все события обрабатываются ВНЕШНЕ через inp.__call__()
            # внутри game.run() → ask() → input_fn()
            # Здесь ТОЛЬКО проверяем Quit БЕЗ очистки очереди событий
            if pygame.event.peek(pygame.QUIT):
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        pygame.quit()
                        stop_all()
                        sys.exit(0)
        else:
            # Вне фазы игры — полная обработка событий
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    stop_all()
                    sys.exit(0)

                if event.type == pygame.KEYDOWN:
                    if phase == "boot":
                        if event.key == pygame.K_RETURN and now >= 2400:
                            phase = "menu"
                            play_switch()

                    elif phase == "game":
                        # Клавиатура обрабатывается через process_keyboard() каждый кадр
                        pass

                    elif phase == "menu":
                        if event.key == pygame.K_UP:
                            menu_index = max(0, menu_index - 1)
                        elif event.key == pygame.K_DOWN:
                            menu_index = min(1, menu_index + 1)
                        elif event.key == pygame.K_RETURN:
                            if menu_index == 0:
                                phase = "game"
                                play_switch()
                            elif menu_index == 1:
                                phase = "rules"

                    elif phase == "rules":
                        if event.key == pygame.K_BACKSPACE:
                            phase = "menu"
                            menu_index = 0
                            play_switch()

                    elif phase in ("victory", "defeat"):
                        if event.key == pygame.K_RETURN:
                            phase = "menu"
                            play_switch()

                elif event.type == pygame.TEXTINPUT:
                    if phase == "menu":
                        ch = event.text
                        if ch and len(ch) == 1 and menu_index == 0:
                            phase = "game"
                            play_switch()

        # ===== ОТРИСОВКА =====
        screen.fill(CRT.BG)

        if phase == "boot":
            _draw_boot(screen, now, WINDOW_W, WINDOW_H)

        elif phase == "menu":
            x = ZONE_MARGIN_X
            y = 60
            _draw_text(screen, "ГОРОДА ПРОТИВ РОБОТА", CRT.BORDER_ON, x, y, FNT_TITLE)
            y += 15
            _draw_text(screen, "[ терминал инспектора // bureau v2.047 ]", CRT.DIM, x, y, FNT_STATUS)
            y += 45
            _draw_line(screen, x, y, WINDOW_W - x)
            y += 25

            items = ["НАЧАТЬ ИГРУ", "ПРАВИЛА"]
            for i, label in enumerate(items):
                _draw_terminal_item(screen, label, i == menu_index, True, WINDOW_W, y, FNT_CMD)
                y += 32

            blink = (int(pygame.time.get_ticks() / 500) % 2) == 0
            if blink:
                _draw_text(screen, "СТРЕЛКИ ВВЕРХ/ВНИЗ + ENTER", CRT.DIM, x, y, FNT_STATUS)

        elif phase == "rules":
            _draw_rules(screen, WINDOW_W, WINDOW_H)

        elif phase == "game":
            inp.update_timers(dt)
            inp._check_sounds()
            inp.process_keyboard()
            render_frame(screen, game.ui, WINDOW_W, WINDOW_H)

            # game.run() вызывается в отдельном потоке
            if not game_running:
                game.input_fn = inp
                game.print_fn = lambda text: None
                game_running = True
                game_thread = threading.Thread(target=game.run, daemon=True)
                game_thread.start()

            # Проверка завершения game-потока
            if game_thread and not game_thread.is_alive():
                # game.run() завершилась — проверить результат
                if phase == "game":
                    if game.ui.player_lives <= 0:
                        phase = "defeat"
                    elif game.level_config.number >= config.TOTAL_LEVELS:
                        phase = "victory"
                    else:
                        phase = "menu"
                game_running = False
                game_thread = None

        elif phase == "victory":
            render_frame(screen, game.ui, WINDOW_W, WINDOW_H)

        elif phase == "defeat":
            render_frame(screen, game.ui, WINDOW_W, WINDOW_H)

        # CRT-эффекты поверх всего
        _apply_crt_effects(screen, WINDOW_W, WINDOW_H, game.ui)

        pygame.display.flip()
        clock.tick(60)


# ================================================================
#  Экспорт
# ================================================================
# main.py делает: from ui_pygame import pygame_session

