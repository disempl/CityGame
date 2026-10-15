"""Pygame-интерфейс игры Города против робота.

Запускается через: python main.py --pygame  (или python main.py -p)

Ретро-терминальный стиль: государственное бюро старого монитора.
"""

import pygame
import sys
import os
from typing import TYPE_CHECKING, Optional, Tuple

from ui_state import UiState

if TYPE_CHECKING:
    from game import Game

# ==================== Константы ====================

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FONT_PATH = os.path.join(os.path.dirname(__file__), "data", "font.ttf")

# ---------- Цветовая палитра ----------

BG_COLOR = (6, 9, 8)
PANEL_COLOR = (12, 19, 15)
PANEL_LIGHT = (18, 28, 22)
BORDER_COLOR = (38, 78, 55)
BORDER_ACTIVE = (86, 255, 138)

TEXT_MAIN = (198, 255, 214)
TEXT_DIM = (102, 158, 126)
TEXT_LABEL = (136, 198, 160)

ACCENT_GREEN = (72, 255, 128)
ACCENT_AMBER = (255, 184, 61)
DANGER_RED = (255, 77, 77)

INPUT_BG = (8, 14, 11)
BUTTON_BG = (16, 27, 21)
BUTTON_HOVER = (24, 42, 32)
BUTTON_ACTIVE = (33, 58, 44)
BUTTON_DISABLED = (14, 20, 17)

# ---------- Layout ----------

PADDING = 24
TOP_PANEL_H = 96
BOTTOM_PANEL_H = 120
CENTER_GAP = 16
PANEL_RADIUS = 8
PANEL_BORDER_W = 2

TOP_X = PADDING
TOP_Y = PADDING
TOP_W = WINDOW_WIDTH - 2 * PADDING
TOP_H = TOP_PANEL_H

CENTER_Y = PADDING + TOP_H + PADDING
CENTER_H = WINDOW_HEIGHT - 2 * PADDING - TOP_H - BOTTOM_PANEL_H

LEFT_PANEL_X = PADDING
LEFT_PANEL_W = 800
LEFT_PANEL_H = CENTER_H

RIGHT_PANEL_X = PADDING + LEFT_PANEL_W + CENTER_GAP
RIGHT_PANEL_W = WINDOW_WIDTH - 2 * PADDING - LEFT_PANEL_W - CENTER_GAP
RIGHT_PANEL_H = CENTER_H

BOTTOM_X = PADDING
BOTTOM_Y = WINDOW_HEIGHT - PADDING - BOTTOM_PANEL_H
BOTTOM_W = WINDOW_WIDTH - 2 * PADDING
BOTTOM_H = BOTTOM_PANEL_H

# ---------- Шрифты ----------

FONT_TITLE = 30
FONT_HUD = 20
FONT_LABEL = 18
FONT_CITY = 36
FONT_BIG_LETTER = 96
FONT_BODY = 22
FONT_BUTTON = 24
FONT_LOG = 18
FONT_MODAL_TITLE = 40
FONT_MODAL_TEXT = 24
FONT_INPUT = 28


def _load_font(size: int, bold: bool = False) -> pygame.font.Font:
    try:
        font = pygame.font.Font(FONT_PATH, size)
        font.set_bold(bold)
        return font
    except (pygame.error, OSError):
        try:
            return pygame.font.SysFont(chr(34) + chr(99) + chr(111) + chr(110) + chr(115) + chr(111) + chr(108) + chr(97) + chr(44) + chr(100) + chr(101) + chr(106) + chr(97) + chr(118) + chr(117) + chr(115) + chr(97) + chr(110) + chr(115) + chr(109) + chr(111) + chr(110) + chr(111) + chr(44) + chr(117) + chr(98) + chr(117) + chr(110) + chr(116) + chr(111) + chr(32) + chr(34), size, bold=bold)
        except pygame.error:
            return pygame.font.Font(None, size)


def _draw_text(surface, text, font, color, x, y):
    surf = font.render(text, True, color)
    surface.blit(surf, (x, y))
    return surf.get_height()


def _draw_text_centered(surface, text, font, color, x, y, width):
    surf = font.render(text, True, color)
    surf_x = x + (width - surf.get_width()) // 2
    surface.blit(surf, (surf_x, y))


def _draw_rounded_panel(surface, x, y, w, h, bg_color, border_color,
                        border_width=2, radius=8):
    pygame.draw.rect(surface, bg_color, (x, y, w, h), border_radius=radius)
    pygame.draw.rect(surface, border_color, (x, y, w, h), border_width, border_radius=radius)


def _draw_lives(surface, current, max_lives, color, x, y, label,
                label_font, life_font, blink_timer=0, blink_active=False):
    if blink_active and blink_timer > 0:
        visible = (blink_timer % 6) < 3
    else:
        visible = True

    lbl_surf = label_font.render(label, True, TEXT_LABEL)
    surface.blit(lbl_surf, (x, y))
    lx = x + lbl_surf.get_width() + 8

    current = max(0, min(current, max_lives))
    sq_size = 22
    gap = 8
    for i in range(max_lives):
        ix = lx + i * (sq_size + gap)
        if i < current and visible:
            pygame.draw.rect(surface, color, (ix, y, sq_size, sq_size), border_radius=4)
        else:
            pygame.draw.rect(surface, BORDER_COLOR, (ix, y, sq_size, sq_size), 2, border_radius=4)


def _draw_button(surface, text, font, x, y, w, h, state=chr(34) + chr(110) + chr(111) + chr(114) + chr(109) + chr(97) + chr(108) + chr(34)):
    colors_map = {
        chr(34) + chr(110) + chr(111) + chr(114) + chr(109) + chr(97) + chr(108) + chr(34): (BUTTON_BG, TEXT_MAIN),
        chr(34) + chr(104) + chr(111) + chr(118) + chr(101) + chr(114) + chr(34): (BUTTON_HOVER, TEXT_MAIN),
        chr(34) + chr(97) + chr(99) + chr(116) + chr(105) + chr(118) + chr(101) + chr(34): (BUTTON_ACTIVE, TEXT_MAIN),
        chr(34) + chr(100) + chr(105) + chr(115) + chr(97) + chr(98) + chr(108) + chr(101) + chr(100) + chr(34): (BUTTON_DISABLED, TEXT_DIM),
    }
    bg, txt_color = colors_map.get(state, colors_map[chr(34) + chr(110) + chr(111) + chr(114) + chr(109) + chr(97) + chr(108) + chr(34)])
    pygame.draw.rect(surface, bg, (x, y, w, h), border_radius=6)
    bc = BORDER_ACTIVE if state != chr(34) + chr(100) + chr(105) + chr(115) + chr(97) + chr(98) + chr(108) + chr(101) + chr(100) + chr(34) else BORDER_COLOR
    pygame.draw.rect(surface, bc, (x, y, w, h), 2, border_radius=6)
    surf = font.render(text, True, txt_color)
    sx = x + (w - surf.get_width()) // 2
    sy = y + (h - surf.get_height()) // 2
    surface.blit(surf, (sx, sy))
    return surf


def _draw_letter_block(surface, letter, active, x, y):
    bg = PANEL_LIGHT
    border = BORDER_ACTIVE if active else BORDER_COLOR
    _draw_rounded_panel(surface, x, y, 160, 160, bg, border, 2, 10)
    if letter:
        font = _load_font(FONT_BIG_LETTER)
        surf = font.render(letter.upper(), True, TEXT_MAIN)
        sx = x + (160 - surf.get_width()) // 2
        sy = y + (160 - surf.get_height()) // 2
        surface.blit(surf, (sx, sy))
def _load_font(size: int, bold=False):
    try:
        font = pygame.font.Font(FONT_PATH, size)
        font.set_bold(bold)
        return font
    except (pygame.error, OSError):
        try:
            return pygame.font.SysFont('consolas,dejavusansmono,ubuntu mono', size, bold=bold)
        except pygame.error:
            return pygame.font.Font(None, size)


def _draw_text(surface, text, font, color, x, y):
    surf = font.render(text, True, color)
    surface.blit(surf, (x, y))
    return surf.get_height()


def _draw_text_centered(surface, text, font, color, x, y, width):
    surf = font.render(text, True, color)
    surf_x = x + (width - surf.get_width()) // 2
    surface.blit(surf, (surf_x, y))


def _draw_rounded_panel(surface, x, y, w, h, bg_color, border_color, border_width=2, radius=8):
    pygame.draw.rect(surface, bg_color, (x, y, w, h), border_radius=radius)
    pygame.draw.rect(surface, border_color, (x, y, w, h), border_width, border_radius=radius)


def _draw_lives(surface, current, max_lives, color, x, y, label, label_font, life_font, blink_timer=0, blink_active=False):
    if blink_active and blink_timer > 0:
        visible = (blink_timer % 6) < 3
    else:
        visible = True
    lbl_surf = label_font.render(label, True, TEXT_LABEL)
    surface.blit(lbl_surf, (x, y))
    lx = x + lbl_surf.get_width() + 8
    current = max(0, min(current, max_lives))
    sq_size = 22
    gap = 8
    for i in range(max_lives):
        ix = lx + i * (sq_size + gap)
        if i < current and visible:
            pygame.draw.rect(surface, color, (ix, y, sq_size, sq_size), border_radius=4)
        else:
            pygame.draw.rect(surface, BORDER_COLOR, (ix, y, sq_size, sq_size), 2, border_radius=4)


def _draw_button(surface, text, font, x, y, w, h, state='normal'):
    colors_map = {'normal': (BUTTON_BG, TEXT_MAIN), 'hover': (BUTTON_HOVER, TEXT_MAIN), 'active': (BUTTON_ACTIVE, TEXT_MAIN), 'disabled': (BUTTON_DISABLED, TEXT_DIM)}
    bg, txt_color = colors_map.get(state, colors_map['normal'])
    pygame.draw.rect(surface, bg, (x, y, w, h), border_radius=6)
    bc = BORDER_ACTIVE if state != 'disabled' else BORDER_COLOR
    pygame.draw.rect(surface, bc, (x, y, w, h), 2, border_radius=6)
    surf = font.render(text, True, txt_color)
    sx = x + (w - surf.get_width()) // 2
    sy = y + (h - surf.get_height()) // 2
    surface.blit(surf, (sx, sy))
    return surf


def _draw_letter_block(surface, letter, active, x, y):
    bg = PANEL_LIGHT
    border = BORDER_ACTIVE if active else BORDER_COLOR
    _draw_rounded_panel(surface, x, y, 160, 160, bg, border, 2, 10)
    if letter:
        font = _load_font(FONT_BIG_LETTER)
        surf = font.render(letter.upper(), True, TEXT_MAIN)
        sx = x + (160 - surf.get_width()) // 2
        sy = y + (160 - surf.get_height()) // 2
        surface.blit(surf, (sx, sy))


def _draw_robot_face(surface, robot_state, x, y, size=120):
    cx = x + size // 2
    head_w = 80
    head_h = 70
    antenna_top = y + 5
    pygame.draw.line(surface, BORDER_COLOR, (cx, y + head_h - 10), (cx, antenna_top), 2)
    pygame.draw.circle(surface, BORDER_COLOR, (cx, antenna_top), 4)
    head_x = cx - head_w // 2
    head_y = antenna_top + 8
    pygame.draw.rect(surface, PANEL_LIGHT, (head_x, head_y, head_w, head_h), border_radius=10)
    pygame.draw.rect(surface, BORDER_COLOR, (head_x, head_y, head_w, head_h), 2, border_radius=10)
    if robot_state == "lie_exposed":
        eye_color = DANGER_RED
        mouth_color = DANGER_RED
    elif robot_state == "player_error":
        eye_color = ACCENT_GREEN
        mouth_color = ACCENT_GREEN
    elif robot_state == "answered":
        eye_color = ACCENT_AMBER
        mouth_color = TEXT_MAIN
    else:
        eye_color = ACCENT_AMBER
        mouth_color = TEXT_DIM
    eye_size = 8
    eye_y = head_y + 22
    left_eye_x = cx - 18
    right_eye_x = cx + 18
    pygame.draw.circle(surface, eye_color, (left_eye_x, eye_y), eye_size)
    pygame.draw.circle(surface, eye_color, (right_eye_x, eye_y), eye_size)
    pygame.draw.circle(surface, BG_COLOR, (left_eye_x, eye_y), 3)
    pygame.draw.circle(surface, BG_COLOR, (right_eye_x, eye_y), 3)
    mouth_y = head_y + 48
    if robot_state == "player_error":
        pygame.draw.arc(surface, mouth_color, (cx - 15, mouth_y - 5, 30, 16), 3.14, 6.28, 2)
    elif robot_state == "lie_exposed":
        pygame.draw.line(surface, mouth_color, (cx - 8, mouth_y), (cx + 8, mouth_y), 2)
    else:
        pygame.draw.line(surface, mouth_color, (cx - 12, mouth_y), (cx + 12, mouth_y), 2)


def _draw_scanlines(surface, width, height):
    scanline_surf = pygame.Surface((width, height))
    scanline_surf.set_alpha(30)
    for y in range(0, height, 3):
        pygame.draw.line(scanline_surf, (0, 0, 0), (0, y), (width, y))
    surface.blit(scanline_surf, (0, 0))


def _draw_flash(surface, color, alpha, duration):
    if duration <= 0:
        return
    flash_surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
    flash_surf.set_alpha(min(60, alpha * duration // 12))
    flash_surf.fill(color)
    surface.blit(flash_surf, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)


def _draw_modal(surface, title, text_lines, accent_color, button_text="ENTER"):
    overlay_surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
    overlay_surf.set_alpha(180)
    overlay_surf.fill(BG_COLOR)
    surface.blit(overlay_surf, (0, 0))
    modal_w = 500
    modal_h = 280
    modal_x = (WINDOW_WIDTH - modal_w) // 2
    modal_y = (WINDOW_HEIGHT - modal_h) // 2
    _draw_rounded_panel(surface, modal_x, modal_y, modal_w, modal_h, PANEL_COLOR, BORDER_ACTIVE, 3, 10)
    title_font = _load_font(FONT_MODAL_TITLE)
    title_surf = title_font.render(title, True, accent_color)
    title_x = modal_x + (modal_w - title_surf.get_width()) // 2
    surface.blit(title_surf, (title_x, modal_y + 30))
    text_font = _load_font(FONT_MODAL_TEXT)
    ty = modal_y + 80
    for line in text_lines:
        line_surf = text_font.render(line, True, TEXT_MAIN)
        line_x = modal_x + (modal_w - line_surf.get_width()) // 2
        surface.blit(line_surf, (line_x, ty))
        ty += 30
    btn_font = _load_font(FONT_BUTTON)
    btn_surf = btn_font.render(button_text, True, TEXT_DIM)
    btn_x = modal_x + (modal_w - btn_surf.get_width()) // 2
    surface.blit(btn_surf, (btn_x, modal_y + modal_h - 40))


def _get_message_color(message):
    if not message:
        return TEXT_MAIN
    low = message.lower()
    if any(w in low for w in ("соврал", "не существует", "теряете", "проигран", "ошиблись", "нет в базе", "уже использовал")):
        return DANGER_RED
    if any(w in low for w in ("пройден", "поздравляем", "победа", "раскрыта", "обвинили")):
        return ACCENT_GREEN
    if any(w in low for w in ("ждет", "введите", "доступных", "замена")):
        return ACCENT_AMBER
    return TEXT_MAIN


def _draw_top_panel(surface, state, fonts):
    title_font = fonts[0]
    hud_font = fonts[1]
    label_font = fonts[2]
    _draw_rounded_panel(surface, TOP_X, TOP_Y, TOP_W, TOP_H, PANEL_COLOR, BORDER_COLOR, 2, PANEL_RADIUS)
    game_title = "ГОРОДА: ЛОЖЬ"
    level_text = f"УРОВЕНЬ {state.level}"
    _draw_text(surface, game_title, hud_font, TEXT_LABEL, TOP_X + 20, TOP_Y + 12)
    _draw_text(surface, level_text, hud_font, TEXT_MAIN, TOP_X + 20, TOP_Y + 40)
    moves_text = f"ХОДОВ: {state.moves_used}"
    target_text = f"ЦЕЛЬ: {state.target_moves}"
    _draw_text_centered(surface, moves_text, hud_font, TEXT_MAIN, TOP_X + TOP_W // 2 - 150, TOP_Y + 12, 300)
    _draw_text_centered(surface, target_text, hud_font, TEXT_LABEL, TOP_X + TOP_W // 2 - 150, TOP_Y + 40, 300)
    player_lives_text = "ИНСПЕКТОР"
    robot_lives_text = "РОБОТ"
    _draw_lives(surface, state.player_lives, state.max_player_lives, ACCENT_GREEN,
                TOP_X + TOP_W - 250, TOP_Y + 12, player_lives_text,
                label_font, _load_font(22),
                state.life_blink_timer, state.life_blink_active)
    _draw_lives(surface, state.robot_lives, state.max_robot_lives, ACCENT_AMBER,
                TOP_X + TOP_W - 250, TOP_Y + 50, robot_lives_text,
                label_font, _load_font(22))


def _draw_left_panel(surface, state, fonts):
    title_font = fonts[0]
    body_font = fonts[3]
    city_font = fonts[4]
    label_font = fonts[2]
    _draw_rounded_panel(surface, LEFT_PANEL_X, CENTER_Y, LEFT_PANEL_W, LEFT_PANEL_H, PANEL_COLOR, BORDER_COLOR, 2, PANEL_RADIUS)
    _draw_text(surface, "ПРОТОКОЛ ПРОВЕРКИ", title_font, TEXT_LABEL, LEFT_PANEL_X + 20, CENTER_Y + 16)
    letter_y = CENTER_Y + 60
    _draw_letter_block(surface, state.required_letter, state.mode == "input", LEFT_PANEL_X + 20, letter_y)
    info_x = LEFT_PANEL_X + 200
    info_y = letter_y + 20
    if state.last_player_city:
        _draw_text(surface, "ВАШ ГОРОД:", label_font, TEXT_LABEL, info_x, info_y)
        _draw_text(surface, state.last_player_city, city_font, TEXT_MAIN, info_x, info_y + 28)
        info_y += 70
    if state.robot_answer:
        _draw_text(surface, "РОБОТ:", label_font, TEXT_LABEL, info_x, info_y)
        _draw_text(surface, state.robot_answer, city_font, ACCENT_AMBER, info_x, info_y + 28)
        info_y += 70
    status_texts = {"input": "ОЖИДАНИЕ ВВОДА", "menu": "ОЖИДАНИЕ РЕШЕНИЯ", "accusation": "ОБВИНЕНИЕ", "lie_missed": "ЛОЖЬ ПРОПУЩЕНА"}
    status = status_texts.get(state.mode, "ОЖИДАНИЕ")
    _draw_text(surface, "СТАТУС:", label_font, TEXT_LABEL, info_x, info_y)
    _draw_text(surface, status, body_font, TEXT_DIM, info_x, info_y + 28)
    msg_color = _get_message_color(state.message)
    msg_y = CENTER_Y + LEFT_PANEL_H - 60
    if state.message:
        for line in state.message.split(chr(10)):
            _draw_text(surface, line, body_font, msg_color, LEFT_PANEL_X + 20, msg_y)
            msg_y += 28


def _draw_right_panel(surface, state, fonts):
    title_font = fonts[0]
    body_font = fonts[3]
    label_font = fonts[2]
    log_font = fonts[5]
    _draw_rounded_panel(surface, RIGHT_PANEL_X, CENTER_Y, RIGHT_PANEL_W, RIGHT_PANEL_H, PANEL_COLOR, BORDER_COLOR, 2, PANEL_RADIUS)
    _draw_text(surface, "РОБОТ-АРХИВАРИУС", title_font, TEXT_LABEL, RIGHT_PANEL_X + 20, CENTER_Y + 16)
    robot_size = 120
    robot_x = RIGHT_PANEL_X + (RIGHT_PANEL_W - robot_size) // 2
    robot_y = CENTER_Y + 60
    _draw_robot_face(surface, state.robot_state, robot_x, robot_y, robot_size)
    status_y = robot_y + robot_size + 30
    status_labels = {"idle": "ОЖИДАНИЕ", "answered": "ОТВЕТ ПОЛУЧЕН", "player_error": "ИГРОК ОШИБСЯ", "lie_exposed": "ЛОЖЬ РАСКРЫТА"}
    status = status_labels.get(state.robot_state, "ОЖИДАНИЕ")
    _draw_text(surface, "СТАТУС:", label_font, TEXT_LABEL, RIGHT_PANEL_X + 20, status_y)
    _draw_text(surface, status, body_font, TEXT_DIM, RIGHT_PANEL_X + 20, status_y + 28)
    log_y = status_y + 70
    for i, log_entry in enumerate(state.log):
        if i >= 3:
            break
        short = log_entry[:60] + "..." if len(log_entry) > 60 else log_entry
        _draw_text(surface, "> " + short, log_font, TEXT_DIM, RIGHT_PANEL_X + 20, log_y + i * 24)


def _draw_bottom_panel(surface, state, fonts, mouse_pos=None):
    input_font = fonts[4]
    button_font = fonts[5]
    log_font = fonts[5]
    _draw_rounded_panel(surface, BOTTOM_X, BOTTOM_Y, BOTTOM_W, BOTTOM_H, PANEL_COLOR, BORDER_COLOR, 2, PANEL_RADIUS)
    if state.mode == "menu":
        btn_w = 180
        btn_h = 40
        btn_y = BOTTOM_Y + 20
        accuse_x = BOTTOM_X + BOTTOM_W - btn_w - 40
        accept_x = accuse_x - btn_w - 20
        hover_accuse = False
        hover_accept = False
        if mouse_pos:
            mx, my = mouse_pos
            hover_accept = accept_x <= mx <= accept_x + btn_w and btn_y <= my <= btn_y + btn_h
            hover_accuse = accuse_x <= mx <= accuse_x + btn_w and btn_y <= my <= btn_y + btn_h
        _draw_button(surface, "[1] ПРИНЯТЬ", button_font, accept_x, btn_y, btn_w, btn_h, "hover" if hover_accept else "normal")
        _draw_button(surface, "[2] ОБВИНИТЬ", button_font, accuse_x, btn_y, btn_w, btn_h, "hover" if hover_accuse else "normal")
        _draw_text(surface, "ENTER -- ПОДТВЕРДИТЬ    F1 -- ОБВИНИТЬ", log_font, TEXT_DIM, BOTTOM_X + 20, BOTTOM_Y + BOTTOM_H - 30)
    elif state.mode == "input":
        input_w = BOTTOM_W - 400
        input_h = 50
        input_x = BOTTOM_X + 20
        input_y = BOTTOM_Y + 20
        border = BORDER_ACTIVE
        _draw_rounded_panel(surface, input_x, input_y, input_w, input_h, INPUT_BG, border, 2, 6)
        if not state.prompt:
            placeholder = "ВВЕДИТЕ ГОРОД..."
            _draw_text(surface, placeholder, input_font, TEXT_DIM, input_x + 15, input_y + 11)
        else:
            _draw_text(surface, state.prompt, input_font, TEXT_MAIN, input_x + 15, input_y + 11)
        btn_w = 220
        btn_h = 50
        btn_x = input_x + input_w + 20
        btn_y = input_y
        hover = False
        if mouse_pos:
            mx, my = mouse_pos
            hover = btn_x <= mx <= btn_x + btn_w and btn_y <= my <= btn_y + btn_h
        _draw_button(surface, "ОБВИНИТЬ ВО ЛЖИ", button_font, btn_x, btn_y, btn_w, btn_h, "hover" if hover else "normal")
    elif state.mode == "pause":
        _draw_text_centered(surface, state.prompt or "НАЖМИТЕ ENTER", button_font, ACCENT_AMBER, BOTTOM_X, BOTTOM_Y + BOTTOM_H // 2 - 15, BOTTOM_W)
    elif state.mode == "start":
        _draw_text_centered(surface, "ВВЕДИТЕ НАЧАТЬ ДЛЯ СТАРТА", log_font, TEXT_DIM, BOTTOM_X, BOTTOM_Y + BOTTOM_H // 2 - 10, BOTTOM_W)


# ==================== Основной рендер ====================

def pygame_render(state, screen, fonts, mouse_pos=None):
    screen.fill(BG_COLOR)

    # Обновление эффектов
    if state.flash_timer > 0:
        state.flash_timer -= 1
    if state.shake_timer > 0:
        state.shake_timer -= 1
    if state.life_blink_timer > 0:
        state.life_blink_timer -= 1
        if state.life_blink_timer <= 0:
            state.life_blink_active = False

    # Тряска
    shake_x, shake_y = 0, 0
    if state.shake_timer > 0:
        import random as rng
        r = rng.Random()
        shake_x = r.randint(-3, 3)
        shake_y = r.randint(-3, 3)

    offset_surf = pygame.transform.scale(screen, (WINDOW_WIDTH, WINDOW_HEIGHT))
    offset_surf.fill(BG_COLOR)

    # Отрисовка панелей
    _draw_top_panel(offset_surf, state, fonts)
    _draw_left_panel(offset_surf, state, fonts)
    _draw_right_panel(offset_surf, state, fonts)
    _draw_bottom_panel(offset_surf, state, fonts, mouse_pos)

    # Вспышка (семантический id цвета -> RGB)
    if state.flash_timer > 0 and state.flash_color:
        flash_rgb = FLASH_COLORS.get(state.flash_color)
        if flash_rgb is not None:
            _draw_flash(offset_surf, flash_rgb, 60, state.flash_timer)

    # Модальное окно
    if state.mode in ("start_level", "level_won", "level_lost", "game_final"):
        modal_colors = {
            "start_level": ACCENT_AMBER,
            "level_won": ACCENT_GREEN,
            "level_lost": DANGER_RED,
            "game_final": ACCENT_GREEN,
        }
        accent = modal_colors.get(state.mode, ACCENT_GREEN)
        titles = {
            "start_level": f"УРОВЕНЬ {state.level}",
            "level_won": "РОБОТ ОТКЛЮЧЁН",
            "level_lost": "ИНСПЕКТОР ОТСТРАНЁН",
            "game_final": "ИГРА ПРОЙДЕНА",
        }
        texts = {
            "start_level": [
                f"УРОВЕНЬ {state.level}",
                "",
                "Начиная с этого уровня робот может солгать.",
            ],
            "level_won": [
                "РОБОТ ОТКЛЮЧЁН",
                "",
                "Уровень пройден.",
            ],
            "level_lost": [
                "ИНСПЕКТОР ОТСТРАНЁН",
                "",
                "Вы потеряли все жизни.",
            ],
            "game_final": [
                "ПОЗДРАВЛЯЕМ!",
                "",
                "Вы прошли все уровни.",
            ],
        }
        _draw_modal(offset_surf, titles.get(state.mode, ""), texts.get(state.mode, [""]), accent)

        # Сканирующие линии
        _draw_scanlines(offset_surf, WINDOW_WIDTH, WINDOW_HEIGHT)

    # Применяем тряску
    if shake_x != 0 or shake_y != 0:
        offset_surf = offset_surf.copy()  # копируем поверхность
        shifted = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        shifted.fill(BG_COLOR)
        shifted.blit(offset_surf, (shake_x, shake_y))
        screen.blit(shifted, (0, 0))
    else:
        screen.blit(offset_surf, (0, 0))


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
        pygame_render(self.state, self.screen, self.fonts, self.mouse_pos)
        pygame.display.flip()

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
            pygame_render(state, self.screen, self.fonts, self.mouse_pos)
            input_y = BOTTOM_Y + 25
            display = state.prompt + text_buf
            if cursor_blink:
                display = display + chr(9608)
            surf = self.font.render(display, True, TEXT_MAIN)
            self.screen.blit(surf, (BOTTOM_X + 35, input_y))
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
            pygame_render(state, self.screen, self.fonts, self.mouse_pos)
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
            pygame_render(state, self.screen, self.fonts, self.mouse_pos)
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
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Города против робота")
    clock = pygame.time.Clock()
    font_regular = _load_font(22)
    font_bold = _load_font(24, bold=True)
    font_small = _load_font(18)
    font_title = _load_font(30)
    font_city = _load_font(36)
    font_input = _load_font(28)
    font_button = _load_font(24)
    fonts = (font_title, font_bold, font_small, font_city, font_input, font_button)

    adapter = PygameInputAdapter(screen, font_regular, game, font_bold, font_regular, font_small)
    adapter.fonts = fonts
    game.input_fn = adapter
    game.print_fn = lambda text: None

    adapter.mouse_pos = None
    running = True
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
            except RestartGame:
                raise
            except AutoTest:
                raise
            except ExitGame:
                finished_message = "Игра завершена."
                break

            pygame_render(game.ui, screen, fonts, adapter.mouse_pos)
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
                    pygame_render(game.ui, screen, fonts, adapter.mouse_pos)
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
    pygame_render(game.ui, screen, fonts, adapter.mouse_pos)
    pygame.display.flip()
    clock.tick(30)
    pygame.time.delay(1500)
    pygame.quit()
