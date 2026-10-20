"""Pygame-интерфейс игры «Города против робота».

Зелёный фосфорный CRT-терминал в стиле Fallout Pip-Boy.
Запускается через: python main.py --pygame  (или python main.py -p)

Архитектура экрана (панельная):
  ┌─────────────────────────────────────────────────────────────────┐
  │  [HUD-ПАНЕЛЬ: уровень, цель, жизни]                             │
  ├───────────────────────────────┬─────────────────────────────────┤
  │  ЦЕНТРАЛЬНАЯ ЗОНА             │  ПРАВАЯ ПАНЕЛЬ                  │
  │  (город игрока, робота,      │  (история последних 6 городов)  │
  │   буква, сообщения)          │                                 │
  ├───────────────────────────────┴─────────────────────────────────┤
  │  [ЛОГ: последние события]                                       │
  ├─────────────────────────────────────────────────────────────────┤
  │  [ФУТЕР: ввод / меню действий]                                  │
  └─────────────────────────────────────────────────────────────────┘

CRT-эффекты (сканлайны, виньетка, мерцание) накладываются ОДИН РАЗ
в конце кадра поверх всего контента.
"""

import sys
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional, List, Tuple

import pygame
import os

from ui_state import UiState, CRT
from atmosphere import (
    TypewriterState, draw_crt_screen, load_sounds, play_sound, stop_all, play_key_click,
    play_tube_flicker, play_tune_in, play_switch,
    play_success, play_error, play_level_up,
)

if TYPE_CHECKING:
    from game import Game

# ==================== Константы ====================

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FONT_PATH = os.path.join(os.path.dirname(__file__), "data", "font.ttf")

# Layout
TERMINAL_MARGIN = 40
LINE_HEIGHT = 24          # увеличенный межстрочный интервал

# Размеры шрифтов
FONT_SIZE_TITLE = 22      # заголовки
FONT_SIZE_BODY = 16       # основной текст
FONT_SIZE_SMALL = 12      # подписи


def _load_font(size: int = FONT_SIZE_BODY, bold: bool = False) -> pygame.font.Font:
    """Загрузить шрифт после pygame.init()."""
    try:
        font = pygame.font.Font(FONT_PATH, size)
        font.set_bold(bold)
        return font
    except (pygame.error, OSError):
        try:
            return pygame.font.SysFont(
                'consolas,dejavusansmono,ubuntu mono,share tech mono',
                size, bold=bold,
            )
        except pygame.error:
            return pygame.font.Font(None, size)


# ==================== Утилиты отрисовки ====================

def _draw_text(surf, text: str, color: Tuple[int, int, int], x: int, y: int, font: pygame.font.Font):
    """Нарисовать одну строку с лёгким CRT-свечением."""
    s = font.render(text, True, color)
    # Glow layer
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        g = s.copy()
        g.set_alpha(40)
        surf.blit(g, (x + dx, y + dy))
    # Main layer
    surf.blit(s, (x, y))


def _draw_text_centered(surf, text: str, color: Tuple[int, int, int],
                        cx: int, y: int, font: pygame.font.Font):
    """Нарисовать текст по горизонтали центрированно."""
    s = font.render(text, True, color)
    x = cx - s.get_width() // 2
    _draw_text(surf, text, color, x, y, font)


def _draw_panel(surf, x: int, y: int, w: int, h: int, border_color=None, fill_alpha=20):
    """Рисовать прямоугольную панель с рамкой."""
    if border_color is None:
        border_color = CRT.PANEL_BORDER

    # Fill
    if fill_alpha > 0:
        fill_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        fill_surf.fill((*CRT.BG, fill_alpha))
        surf.blit(fill_surf, (x, y))

    # Border
    pygame.draw.rect(surf, border_color, (x, y, w, h), 1)


def _draw_progress_bar(surf, x: int, y: int, w: int, filled: int, total: int,
                       color: Tuple[int, int, int] = CRT.GREEN):
    """Нарисовать прогресс-бар ████░░░░."""
    if total <= 0:
        _draw_text(surf, "[░░░░░░░░]", CRT.GREEN_DIM, x, y, _load_font(FONT_SIZE_SMALL))
        return
    block_w = max(1, w // total)
    full = min(filled, total)
    empty = total - full
    bar = "█" * full + "░" * empty
    # Масштабируем символы до нужной ширины
    char_w = 0
    text_surf = font_cache(FONT_SIZE_SMALL)
    try:
        char_w = text_surf.get_height() * 0.6
    except Exception:
        char_w = 8
    if char_w <= 0:
        char_w = 8
    total_slots = int(w / char_w)
    if total_slots <= 0:
        total_slots = 1
    step = total / total_slots
    blocks = ""
    for i in range(total_slots):
        threshold = i * step + step
        if i * step < filled:
            blocks += "█"
        else:
            blocks += "░"
    _draw_text(surf, f"[{blocks}]", color, x, y, _load_font(FONT_SIZE_SMALL))


def font_cache(size: int) -> pygame.font.Font:
    """Кэш шрифтов — не создавать каждый раз."""
    if not hasattr(font_cache, "_cache"):
        font_cache._cache = {}
    if size not in font_cache._cache:
        font_cache._cache[size] = _load_font(size)
    return font_cache._cache[size]


def _heart(lives: int) -> str:
    return "♥" * max(0, lives) + "░" * max(0, 3 - lives)


def _gear(lives: int) -> str:
    """Жизни робота — ASCII: R=жив, r=потерян."""
    return "R" * max(0, lives) + "r" * max(0, 3 - lives)


# ==================== Стартовые экраны ====================

def _draw_boot_screen(surf, boot_timer: float):
    """Boot sequence — BIOS загрузка с приглашением Enter."""
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    boot_lines = [
        ("BIOS v2.047 — БЮРО КОНТРОЛЯ МОНИТОР МТ-12", CRT.GREEN, 0),
        ("ЗАГРУЗКА СИСТЕМЫ...", CRT.GREEN_DIM, 400),
        ("ИНИЦИАЛИЗАЦИЯ МОДУЛЕЙ... OK", CRT.GREEN_DARK, 800),
        ("ЗАГРУЗКА БАЗЫ ГОРОДОВ... 12847 записей", CRT.GREEN_DIM, 1200),
        ("СИСТЕМА ГОТОВА.", CRT.GREEN, 1800),
    ]

    x = TERMINAL_MARGIN
    y = TERMINAL_MARGIN
    for text, color, delay in boot_lines:
        if boot_timer < delay:
            continue
        _draw_text(surf, text, color, x, y, font_b)
        y += LINE_HEIGHT

    # Приглашение нажать Enter — показываем после полной загрузки
    if boot_timer >= 2400:
        blink_on = (int(boot_timer / 500) % 2) == 0
        prompt = "[ НАЖМИТЕ ENTER ДЛЯ ПРОДОЛЖЕНИЯ ]"
        color = CRT.GREEN if blink_on else CRT.GREEN_DIM
        _draw_text(surf, prompt, color, x, y + 10, font_s)


def _draw_menu(surf, menu_index: int):
    """Главное меню — НАЧАТЬ / ПРАВИЛА."""
    font_h = font_cache(FONT_SIZE_TITLE)
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    cx = WINDOW_WIDTH // 2

    # Заголовок
    _draw_text_centered(surf, "▌ ГОРОДА ПРОТИВ РОБОТА ▌", CRT.GREEN, cx, TERMINAL_MARGIN, font_h)

    # Подзаголовок
    _draw_text_centered(surf, "[ терминал инспектора // bureau v2.047 ]",
                        CRT.GREEN_DIM, cx, TERMINAL_MARGIN + 40, font_s)

    # Разделитель
    y = TERMINAL_MARGIN + 80
    pygame.draw.line(surf, CRT.GREEN_DIM,
                     (TERMINAL_MARGIN, y), (WINDOW_WIDTH - TERMINAL_MARGIN, y))
    y += 20

    # Пункты меню
    items = ["НАЧАТЬ ИГРУ", "ПРАВИЛА"]
    for i, label in enumerate(items):
        if i == menu_index:
            text = "> " + label + " <"
            color = CRT.AMBER
            f = font_h
        else:
            text = "  " + label + "  "
            color = CRT.GREEN_DIM
            f = font_b
        _draw_text_centered(surf, text, color, cx, y, f)
        y += 50

    # Подсказка
    y += 15
    _draw_text_centered(surf, "СТРЕЛКИ ВВЕРХ/ВНИЗ + ENTER", CRT.GREEN_DIM, cx, y, font_s)


def _draw_rules(surf):
    """Экран правил игры."""
    font_h = font_cache(FONT_SIZE_TITLE)
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    cx = WINDOW_WIDTH // 2

    _draw_text_centered(surf, "▌ ПРАВИЛА ИГРЫ ▌", CRT.GREEN, cx, TERMINAL_MARGIN, font_h)

    rules = [
        "",
        "Вы и робот по очереди называете российские города.",
        "Каждый следующий город должен начинаться на",
        "последнюю букву предыдущего города.",
        "",
        "Робот иногда отвечает выдуманными городами.",
        "Ваша задача — раскрыть ложь и обвинить робота!",
        "",
        "Если робот соврал, а вы не заметили — теряете жизнь.",
        "Если ошибочно обвинили честного робота — теряете жизнь.",
        "",
        "УРОВНЕЙ: 10",
        "ЖИЗНИ ИГРОКА: 3 (на каждый уровень)",
        "ЖИЗНИ РОБОТА: 1 (ур.1), 3 (ур.2-10)",
    ]

    y = TERMINAL_MARGIN + 50
    for rule in rules:
        if rule in ("УРОВНЕЙ: 10", "ЖИЗНИ ИГРОКА:", "ЖИЗНИ РОБОТА:"):
            _draw_text_centered(surf, rule, CRT.GREEN_DARK, cx, y, font_b)
        elif rule == "":
            y += 5
        else:
            _draw_text_centered(surf, rule, CRT.GREEN_DIM, cx, y, font_s)
        y += LINE_HEIGHT

    y += 15
    _draw_text_centered(surf, "[ BACKSPACE — В МЕНЮ ]", CRT.AMBER, cx, y, font_s)


# ==================== HUD-панель ====================

def _draw_hud_panel(surf, state: UiState):
    """Отрисовать верхнюю панель: уровень, цель, жизни."""
    font_h = font_cache(FONT_SIZE_TITLE)
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    panel_x = TERMINAL_MARGIN
    panel_y = TERMINAL_MARGIN
    panel_w = WINDOW_WIDTH - TERMINAL_MARGIN * 2

    # Фон панели
    _draw_panel(surf, panel_x, panel_y, panel_w, 70, CRT.PANEL_BORDER_ACTIVE, 30)

    # Заголовок панели
    title = f"▌ УРОВЕНЬ {state.level} — ТЕРМИНАЛ ИНСПЕКТОРА ▌"
    _draw_text(surf, title, CRT.GREEN, panel_x + 15, panel_y + 8, font_h)

    # Цель (опущена на 15px)
    target_text = f"ЦЕЛЬ: {state.moves_used}/{state.target_moves} ходов"
    _draw_text(surf, target_text, CRT.GREEN_DARK, panel_x + 15, panel_y + 51, font_s)

    # Жизни (опущена на 15px)
    lives_text = f"ИНСПЕКТОР: {_heart(state.player_lives)}  │  РОБОТ: {_gear(state.robot_lives)}"
    _draw_text(surf, lives_text, CRT.GREEN, panel_x + 400, panel_y + 51, font_s)


# ==================== Центральная зона ====================

def _draw_central_zone(surf, state: UiState, typewriter_entries: list):
    """Отрисовать центральную зону: города, буква, сообщения."""
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    left_x = TERMINAL_MARGIN
    right_panel_x = WINDOW_WIDTH - TERMINAL_MARGIN - 240
    panel_w = 240

    y = TERMINAL_MARGIN + 85  # После HUD

    # Разделитель
    pygame.draw.line(surf, CRT.GREEN_DIM,
                     (left_x, y), (WINDOW_WIDTH - TERMINAL_MARGIN, y))
    y += LINE_HEIGHT

    # Город игрока
    if state.last_player_city:
        _draw_text(surf, "ВЫ:", CRT.GREEN, left_x, y, font_b)
        city_text = state.last_player_city.upper()
        _draw_text(surf, city_text, CRT.GREEN, left_x + 70, y, font_b)
        y += LINE_HEIGHT

    # Ответ робота с typewriter-эффектом
    if state.robot_answer:
        _draw_text(surf, "РОБОТ:", CRT.AMBER, left_x, y, font_b)
        answer_text = state.robot_answer.upper()
        _draw_text(surf, answer_text, CRT.AMBER, left_x + 70, y, font_b)
        y += LINE_HEIGHT

    # Буква
    if state.required_letter and state.moves_used > 0:
        letter_text = f'БУКВА: {state.required_letter.upper()}'
        color = CRT.GREEN if state.mode == "input" else CRT.GREEN_DIM
        _draw_text(surf, letter_text, color, left_x, y, font_b)
        y += LINE_HEIGHT + 10

    # Разделитель
    pygame.draw.line(surf, CRT.GREEN_DIM,
                     (left_x, y), (WINDOW_WIDTH - TERMINAL_MARGIN, y))
    y += LINE_HEIGHT

    # Сообщения / лог
    if state.log:
        for log_line in state.log[-3:]:
            msg_color = CRT.GREEN_DIM
            low = log_line.lower()
            if any(w in low for w in ("соврал", "не существует", "теряете", "ошиблись")):
                msg_color = CRT.RED
            elif any(w in low for w in ("пройден", "поздравляем", "победа", "раскрыта")):
                msg_color = CRT.GREEN
            elif any(w in low for w in ("ждет", "введите", "доступных", "замена")):
                msg_color = CRT.AMBER
            _draw_text(surf, f"> {log_line}", msg_color, left_x, y, font_s)
            y += LINE_HEIGHT

    # Главное сообщение (если есть и не input)
    if state.message and state.mode != "input":
        y += 10
        msg_color = CRT.GREEN
        low = state.message.lower()
        if any(w in low for w in ("соврал", "не существует", "теряете", "ошиблись")):
            msg_color = CRT.RED
        elif any(w in low for w in ("пройден", "поздравляем", "победа", "раскрыта")):
            msg_color = CRT.GREEN
        elif any(w in low for w in ("ждет", "введите", "доступных", "замена")):
            msg_color = CRT.AMBER
        _draw_text(surf, state.message, msg_color, left_x, y, font_b)
        y += LINE_HEIGHT + 15

    # Правая панель — история городов
    _draw_right_panel(surf, state, right_panel_x, panel_w, y)


def _draw_right_panel(surf, state: UiState, rx: int, pw: int, base_y: int):
    """Правая панель с историей последних 6 городов."""
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    if not state.city_history:
        return

    panel_y = TERMINAL_MARGIN + 85

    # Заголовок
    _draw_text(surf, "▌ ГОРОДА ▌", CRT.GREEN, rx, panel_y, font_s)
    pygame.draw.line(surf, CRT.GREEN_DIM, (rx, panel_y + 16), (rx + pw, panel_y + 16))

    cities = state.city_history[-6:]
    for i, city in enumerate(cities):
        idx = len(state.city_history) - 6 + i
        is_player = (idx % 2 == 0)  # чётные — игрок, нечётные — робот

        color = CRT.GREEN if is_player else CRT.AMBER
        prefix = "▸" if is_player else "◂"
        text = f"  {prefix} {city}"

        _draw_text(surf, text, color, rx, panel_y + 25 + (i + 1) * LINE_HEIGHT, font_s)


# ==================== Футер / ввод ====================

def _draw_footer(surf, state: UiState):
    """Нижняя панель: командная строка ввода или меню действий."""
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    footer_y = WINDOW_HEIGHT - 120

    # Статус
    status = f"[ ТЕРМИНАЛ ИНСПЕКТОРА // BUREAU v2.047 ]"
    _draw_text(surf, status, CRT.GREEN_DIM, TERMINAL_MARGIN, footer_y, font_s)

    # Меню или ввод
    if state.mode == "menu":
        # Кнопки 1 / 2
        btn_y = WINDOW_HEIGHT - 72
        _draw_text(surf, "1 — ПРИНЯТЬ", CRT.GREEN, TERMINAL_MARGIN, btn_y, font_b)
        _draw_text(surf, "2 — ОБВИНИТЬ", CRT.RED, TERMINAL_MARGIN, btn_y + LINE_HEIGHT, font_b)
    elif state.mode == "pause":
        _draw_text(surf, state.prompt or ">>> ENTER <<<", CRT.GREEN,
                   TERMINAL_MARGIN, WINDOW_HEIGHT // 2, font_b)
    # else — prompt рисуется в _read_text с курсором


# ==================== Экран «Уровень пройден» ====================

def _draw_level_complete(surf, state: UiState, stats, next_level=None):
    """Экран завершения уровня."""
    font_h = font_cache(FONT_SIZE_TITLE)
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    cx = WINDOW_WIDTH // 2
    cy = WINDOW_HEIGHT // 2

    surf.fill(CRT.BG)

    # Заголовок
    title = f"▌ УРОВЕНЬ {state.level} — ПРОЙДЕН ▌"
    _draw_text_centered(surf, title, CRT.GREEN, cx, cy - 100, font_h)

    # Подзаголовок
    _draw_text_centered(surf, "Инспектор: задание выполнено.",
                        CRT.GREEN_DARK, cx, cy - 60, font_b)

    # Разделитель
    pygame.draw.line(surf, CRT.GREEN_DIM, (cx - 200, cy - 30), (cx + 200, cy - 30))

    # Статистика
    y = cy - 10
    lines = [
        f"Ходов:           {_pad_right(f'{stats.moves_used}', 22)} {_bar(state.moves_used, state.target_moves)}",
        f"Раскрыто лжи:    {_pad_right(f'{stats.lies_revealed}', 22)}",
        f"Пропущено лжи:   {_pad_right(f'{stats.lies_missed}', 22)}",
        f"Невпр. обвин:    {_pad_right(f'{stats.wrong_accusations}', 22)}",
    ]
    for line in lines:
        _draw_text_centered(surf, line, CRT.GREEN_DARK, cx, y, font_s)
        y += 28

    # Превью следующего уровня
    if next_level is not None:
        y += 20
        pygame.draw.line(surf, CRT.GREEN_DIM, (cx - 200, y), (cx + 200, y))
        y += 20
        _draw_text_centered(surf, "СЛЕДУЮЩИЙ УРОВЕНЬ", CRT.AMBER, cx, y, font_s)
        y += 5
        _draw_text_centered(surf, f"УРОВЕНЬ {next_level} — Цель: {next_level * 5 + 5} ходов, Робот: 3 жизни",
                            CRT.GREEN_DARK, cx, y, font_s)

    # CTA
    _draw_text_centered(surf, "[ ENTER — ПРОДОЛЖИТЬ ]", CRT.GREEN,
                        cx, WINDOW_HEIGHT - 80, font_b)


# ==================== Экран «Уровень проигран» ====================

def _draw_level_lost(surf, state: UiState, stats):
    """Экран поражения."""
    font_h = font_cache(FONT_SIZE_TITLE)
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    cx = WINDOW_WIDTH // 2
    cy = WINDOW_HEIGHT // 2

    surf.fill(CRT.BG)

    # Заголовок
    title = f"▌ УРОВЕНЬ {state.level} — ПРОИГРАН ▌"
    _draw_text_centered(surf, title, CRT.RED, cx, cy - 90, font_h)

    msg = "Робот оказался сильнее... Или вы сдались?"
    _draw_text_centered(surf, msg, CRT.GREEN_DIM, cx, cy - 50, font_b)

    # Разделитель
    pygame.draw.line(surf, CRT.GREEN_DIM, (cx - 200, cy - 20), (cx + 200, cy - 20))

    # Статистика
    y = cy
    lines = [
        f"Ходов: {stats.moves_used}  |  Ложь раскрыта: {stats.lies_revealed}",
        f"Ложь пропущена: {stats.lies_missed}  |  Ошибочных обвин: {stats.wrong_accusations}",
    ]
    for line in lines:
        _draw_text_centered(surf, line, CRT.GREEN_DARK, cx, y, font_s)
        y += 28

    # Кнопки
    y += 25
    pygame.draw.line(surf, CRT.GREEN_DIM, (cx - 200, y), (cx + 200, y))
    y += 20
    _draw_text_centered(surf, "[ 1 ] — ПОПРОБОВАТЬ СНОВА", CRT.GREEN, cx, y, font_b)
    _draw_text_centered(surf, "[ 2 ] — В МЕНЮ / ВЫХОД", CRT.RED, cx, y + LINE_HEIGHT, font_b)


# ==================== Экран «ПОБЕДА» ====================

def _draw_victory(surf, total_stats, level=10):
    """Финальный экран победы после 10 уровня."""
    font_h = font_cache(FONT_SIZE_TITLE)
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    cx = WINDOW_WIDTH // 2
    cy = WINDOW_HEIGHT // 2

    surf.fill(CRT.BG)

    title = "★ ПОБЕДА ★"
    _draw_text_centered(surf, title, CRT.GREEN, cx, cy - 110, font_h)

    sub = "Вы победили робота на всех 10 уровнях!"
    _draw_text_centered(surf, sub, CRT.AMBER, cx, cy - 70, font_b)

    pygame.draw.line(surf, CRT.GREEN_DIM, (cx - 250, cy - 40), (cx + 250, cy - 40))

    # Статистика
    total_lies = total_stats.lies_revealed + total_stats.lies_missed
    accuracy = total_stats.lies_revealed / max(1, total_lies) * 100

    y = cy - 20
    lines = [
        f"Всего ходов:             {total_stats.moves_used}",
        f"Робот солгал:            {total_stats.robot_lies}",
        f"Раскрыто лжи:           {total_stats.lies_revealed}  ← Вы!",
        f"Пропущено лжи:          {total_stats.lies_missed}",
        f"Ошибочных обвинений:    {total_stats.wrong_accusations}",
        "",
        f"ТОЧНОСТЬ ОБВИНЕНИЙ:     {accuracy:.0f}%",
    ]
    for i, line in enumerate(lines):
        color = CRT.GREEN if "Вы!" in line else CRT.GREEN_DARK
        _draw_text_centered(surf, line, color, cx, y + i * 30, font_s)

    pygame.draw.line(surf, CRT.GREEN_DIM, (cx - 250, cy + 190), (cx + 250, cy + 190))
    _draw_text_centered(surf, "[ ENTER — В МЕНЮ ]", CRT.GREEN, cx, cy + 220, font_b)


# ==================== Экран «Настройки» ====================

@dataclass
class GameSettings:
    """Настройки игры."""
    difficulty: int = 0       # 0=Обучение, 1=Лёгкий, 2=Средний, 3=Сложный, 4=Хардкор
    sound_on: bool = True
    crt_on: bool = True
    typewriter_speed: int = 35  # мс на символ

DIFFICULTY_NAMES = ["ОБУЧЕНИЕ", "ЛЁГКИЙ", "СРЕДНИЙ", "СЛОЖНЫЙ", "ХАРАКТЕР"]


def _draw_settings(surf, settings: GameSettings):
    """Экран настроек терминала."""
    font_h = font_cache(FONT_SIZE_TITLE)
    font_b = font_cache(FONT_SIZE_BODY)
    font_s = font_cache(FONT_SIZE_SMALL)

    cx = WINDOW_WIDTH // 2
    cy = WINDOW_HEIGHT // 2

    surf.fill(CRT.BG)

    _draw_text_centered(surf, "▌ НАСТРОЙКИ ТЕРМИНАЛА ▌", CRT.GREEN, cx, cy - 120, font_h)

    options = [
        ("Сложность", DIFFICULTY_NAMES, settings.difficulty),
        ("Звуки", ["ВКЛ", "ВЫКЛ"], 0 if settings.sound_on else 1),
        ("CRT-эффекты", ["ВКЛ", "ВЫКЛ"], 0 if settings.crt_on else 1),
        ("Скорость печати", ["НИЗКАЯ", "СРЕДНЯЯ", "ВЫСОКАЯ"], settings.typewriter_speed // 15),
    ]

    y = cy - 70
    for label, choices, current_idx in options:
        _draw_text_centered(surf, label, CRT.GREEN_DARK, cx, y, font_b)
        y += 30
        _draw_text_centered(surf, f"← [{choices[current_idx]}] → ", CRT.GREEN, cx, y, font_b)
        y += 50

    pygame.draw.line(surf, CRT.GREEN_DIM, (cx - 200, y), (cx + 200, y))
    y += 15
    _draw_text_centered(surf, "[ 1 ] СОХРАНИТЬ  [ 2 ] ОТМЕНА", CRT.AMBER, cx, y, font_b)


# ==================== Вспышки и эффекты ====================

def _apply_flash(surf, state: UiState):
    """Наложить цветовую вспышку экрана."""
    if state.flash_timer > 0 and state.flash_color:
        overlay = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        alpha = 40 * (state.flash_timer / 15)
        overlay.fill((*state.flash_color, int(alpha)))
        surf.blit(overlay, (0, 0))


def _apply_shake(surf, state: UiState) -> pygame.Surface:
    """Возвращает поверхность с эффектом тряски."""
    if state.shake_timer > 0:
        dx = random.randint(-2, 2)
        dy = random.randint(-2, 2)
        shifted = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        shifted.blit(surf, (dx, dy))
        return shifted
    return surf


# ==================== Утилиты текста ====================

def _pad_right(text: str, width: int) -> str:
    """Отобрать строку до указанной ширины."""
    return text[:width]


def _bar(filled: int, total: int) -> str:
    """ASCII-прогресс бар."""
    blocks = 10
    full = min(filled, blocks) if total <= blocks else int(max(0, filled / total * blocks))
    return "█" * full + "░" * (blocks - full)


# ==================== Основной render ====================

def pygame_render(state: UiState, surf, fonts: dict):
    """Отрисовать кадр — панельная структура + CRT-эффекты."""
    surf.fill(CRT.BG)

    if state.mode == "start":
        return

    # Случайное мерцание лампового экрана (шанс ~3% на кадр)
    if random.random() < 0.03:
        play_tube_flicker()

    # 1. HUD-панель
    _draw_hud_panel(surf, state)

    # 2. Центральная зона + правая панель
    _draw_central_zone(surf, state, [])

    # 3. Футер
    _draw_footer(surf, state)

    # 4. Вспышки
    _apply_flash(surf, state)

    # 5. CRT-эффекты (ОДИН РАЗ в конце кадра)
    rng = random.Random(42)
    draw_crt_screen(surf, WINDOW_WIDTH, WINDOW_HEIGHT, rng)


# ==================== Ввод ====================

class PygameInputAdapter:
    def __init__(self, screen, fonts, game):
        self.screen = screen
        self.fonts = fonts
        self.game = game
        self._prev_robot_state = ""
        self._prev_player_lives = 0
        self._prev_mode = ""
        self.typewriter = None
        self.key_buffer = ""
        self._typing_start_time = 0

    @property
    def state(self):
        return self.game.ui

    def _check_sounds(self):
        ui = self.state
        if ui.robot_state == "lie_exposed" and self._prev_robot_state != "lie_exposed":
            play_sound("success", 0.6)
        if ui.robot_state == "player_error" and self._prev_robot_state != "player_error":
            play_sound("error", 0.5)
        if ui.player_lives < self._prev_player_lives:
            play_sound("life_loss", 0.5)

    def _update_typewriter(self, dt):
        """Обновить typewriter для ответа робота."""
        answer = self.state.robot_answer
        if answer:
            if self.typewriter and self.typewriter.text == answer:
                self.typewriter.update(dt)
            else:
                self.typewriter = TypewriterState(answer, speed=30, enable_sound=True)
                self.typewriter.update(dt)
        else:
            self.typewriter = None

    def _render_frame(self):
        self._check_sounds()
        self._update_typewriter(16.0)
        
        # Звук переключения при смене фазы
        if self._prev_mode != self.state.mode and self._prev_mode != "":
            play_switch()
        
        pygame_render(self.state, self.screen, self.fonts)
        pygame.display.flip()
        self._prev_robot_state = self.state.robot_state
        self._prev_player_lives = self.state.player_lives
        self._prev_mode = self.state.mode

    def _read_text(self, clock):
        """Текстовый ввод с курсором."""
        text = ""
        blink = False
        timer = 0
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit(0)
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        return text.strip()
                    if event.key == pygame.K_BACKSPACE:
                        text = text[:-1]
                    elif event.unicode and len(event.unicode) == 1:
                        text += event.unicode
                        play_key_click()  # звук клика при вводе

            dt = clock.get_time()
            timer += dt
            if timer > 500:
                blink = not blink
                timer = 0

            self._render_frame()

            # Рисуем prompt + текст + курсор
            prompt = self.state.prompt or ""
            full_text = prompt + text + (chr(9608) if blink else "")
            surf = self.fonts[FONT_SIZE_BODY].render(full_text, True, CRT.GREEN)
            self.screen.blit(surf, (TERMINAL_MARGIN, WINDOW_HEIGHT - 55))
            pygame.display.flip()
            clock.tick(60)

        return text.strip()

    def _read_menu(self, clock):
        """Меню выбора 1/2."""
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
                        return self._read_text(clock)
            self._render_frame()
            clock.tick(60)
        return ""

    def __call__(self, prompt):
        state = self.state
        state.prompt = prompt
        low = prompt.lower()
        if "действие" in low:
            return self._read_menu(pygame.time.Clock())
        if "enter" in low:
            return ""
        return self._read_text(pygame.time.Clock())


# ==================== Игровой цикл ====================

def pygame_session(game):
    from game import ExitGame, RestartGame, AutoTest, StartGame

    pygame.init()
    load_sounds()
    play_sound("boot", 0.4)
    pygame.time.delay(300)
    play_sound("tune_in", 0.15)  # настройка CRT после загрузки
    play_sound("crt_hum", 0.075, loop=True)  # тише на 50% (было 0.15)

    # Кэш шрифтов
    font_cache(FONT_SIZE_TITLE)
    font_cache(FONT_SIZE_BODY)
    font_cache(FONT_SIZE_SMALL)
    fonts = {
        FONT_SIZE_TITLE: font_cache(FONT_SIZE_TITLE),
        FONT_SIZE_BODY: font_cache(FONT_SIZE_BODY),
        FONT_SIZE_SMALL: font_cache(FONT_SIZE_SMALL),
    }

    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("ГОРОДА ПРОТИВ РОБОТА")
    clock = pygame.time.Clock()

    # === СТАРТОВЫЙ ЭКРАН ===
    phase = "boot"
    menu_index = 0
    boot_timer = 0.0
    settings = GameSettings()

    running = True
    while running:
        dt = clock.get_time()
        boot_timer += dt

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit(0)

            if event.type == pygame.KEYDOWN:
                if phase == "boot" and event.key == pygame.K_RETURN and boot_timer >= 2400:
                    phase = "menu"
                elif phase == "menu":
                    if event.key == pygame.K_UP:
                        menu_index = max(0, menu_index - 1)
                    elif event.key == pygame.K_DOWN:
                        menu_index = min(1, menu_index + 1)
                    elif event.key == pygame.K_RETURN:
                        if menu_index == 0:  # НАЧАТЬ
                            game.ui._start_done = True
                            phase = "game"
                            running = False
                        elif menu_index == 1:  # ПРАВИЛА
                            phase = "rules"
                elif phase == "rules" and event.key == pygame.K_BACKSPACE:
                    phase = "menu"
                    menu_index = 0
                elif phase == "settings" and event.key == pygame.K_RETURN:
                    phase = "menu"

        screen.fill(CRT.BG)
        if phase == "boot":
            _draw_boot_screen(screen, boot_timer)
        elif phase == "menu":
            _draw_menu(screen, menu_index)
        elif phase == "rules":
            _draw_rules(screen)
        elif phase == "settings":
            _draw_settings(screen, settings)

        draw_crt_screen(screen, WINDOW_WIDTH, WINDOW_HEIGHT, random.Random(42))
        pygame.display.flip()
        clock.tick(60)

    # === ИГРА — через game.run() ===
    adapter = PygameInputAdapter(screen, fonts, game)
    game.input_fn = adapter
    game.print_fn = lambda text: None  # вывод через UI

    finished = ""
    # Счётчик для случайных звуков переключения
    _switch_counter = 0

    try:
        game.run()
        finished = "ИГРА ЗАВЕРШЕНА."
    except ExitGame:
        play_switch()  # звук выключения
        finished = "ИГРА ЗАВЕРШЕНА."
    except StartGame:
        play_tune_in()  # настройка при старте
        game._start_done = True
        game.run()
        finished = "ИГРА ЗАВЕРШЕНА."
    except RestartGame:
        play_switch()  # звук перезапуска
        raise
    except AutoTest:
        raise

    # === ФИНАЛЬНЫЙ ЭКРАН ===
    if finished == "ПОЗДРАВЛЯЕМ!":
        play_level_up()  # звук победы (из atmosphere)
        _draw_victory(screen, game.total_stats)
    elif finished == "УРОВЕНЬ ПРОИГРАН.":
        play_error()  # звук поражения (из atmosphere)
        _draw_level_lost(screen, game.ui, game.total_stats)
    else:
        screen.fill(CRT.BG)
        cx = WINDOW_WIDTH // 2
        _draw_text_centered(screen, "ИГРА ЗАВЕРШЕНА.", CRT.GREEN, cx, WINDOW_HEIGHT // 2 - 30,
                            font_cache(FONT_SIZE_TITLE))

    draw_crt_screen(screen, WINDOW_WIDTH, WINDOW_HEIGHT, random.Random(42))
    pygame.display.flip()

    # Ожидание Enter для возврата в меню
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit(0)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                break
        clock.tick(60)

    pygame.quit()
    stop_all()


# ==================== Экспорт для main.py ====================

# Перенаправляем pygame_session из этого модуля
# main.py делает: from ui_pygame import pygame_session