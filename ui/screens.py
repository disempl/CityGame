"""
Экраны состояний CRT-терминала.
Каждый экран отвечает за отображение одного режима игры.
"""

import logging

import random
import pygame
from ui.theme import (
    WINDOW_WIDTH, WINDOW_HEIGHT,
    PHOSPHOR_GREEN, PHOSPHOR_DIM, PHOSPHOR_DARK,
    ACCENT_AMBER, ACCENT_RED,
    SELECTED_BG, SELECTED_TEXT,
    get_font,
)
from ui.widgets import ActionRowGroup, ActionRow, LivesBar, RobotFace, draw_thin_divider
from ui.crt_effects import CRTEffects

# Логгер визуального слоя
_log = logging.getLogger("citygame.visual")


# ─── Режимы экрана ───────────────────────────────────────────────────

class ScreenMode:
    BOOT = "BOOT"
    LEVEL_START = "LEVEL_START"
    GAMEPLAY = "GAMEPLAY"
    INPUT_CITY = "INPUT_CITY"
    CONFIRM = "CONFIRM"
    RESULT = "RESULT"
    LEVEL_WON = "LEVEL_WON"
    LEVEL_LOST = "LEVEL_LOST"
    GAME_FINISHED = "GAME_FINISHED"
    START_SCREEN = "START_SCREEN"


# ─── Утилиты ─────────────────────────────────────────────────────────

def _blit_centered(screen: pygame.Surface, surf: pygame.Surface, y: int,
                   x_center: int = WINDOW_WIDTH // 2):
    """Разместить surface по горизонтали по центру."""
    x = x_center - surf.get_width() // 2
    screen.blit(surf, (x, y))


def _blit_right(screen: pygame.Surface, surf: pygame.Surface, x: int, y: int):
    """Разместить surface справа."""
    screen.blit(surf, (x, y))


# ─── Экран загрузки (BOOT) ───────────────────────────────────────────

class BootScreen:
    """Экран загрузки уровня с последовательным появлением строк."""

    BOOT_LINES = [
        "ЗАГРУЗКА ПРОТОКОЛА...",
        "ПРОВЕРКА БАЗЫ ГОРОДОВ",
        "ПОДКЛЮЧЕНИЕ РОБОТА",
        "ГОТОВО",
    ]

    def __init__(self):
        _log.info("Создание экрана BootScreen")
        self.lines = list(self.BOOT_LINES)
        self.current_line = 0
        self.char_index = 0
        self.line_timer = 0
        self.line_interval = 180  # мс между строками
        self.char_interval = 30   # мс между символами
        self.finished = False
        self.delay_after_finish = 400  # мс задержки перед завершением
        self.finish_timer = 0
        self.font = get_font(20)

    def update(self, dt_ms: int):
        if self.finished:
            self.finish_timer += dt_ms
            if self.finish_timer >= self.delay_after_finish:
                self.finished = True
            return

        self.line_timer += dt_ms
        if self.line_timer >= self.line_interval:
            self.line_timer = 0
            if self.current_line < len(self.lines):
                self.char_index = 0
                self.current_line += 1

    def render(self, screen: pygame.Surface):
        try:
            y = WINDOW_HEIGHT // 2 - 40
            for i in range(min(self.current_line, len(self.lines))):
                if i < self.current_line - 1:
                    text = self.lines[i]
                else:
                    # Текущая строка — печатается по символам
                    text = self.lines[i][:self.char_index]

                # Досчитываем символы за кадр
                if i == self.current_line - 1 and self.char_index < len(self.lines[i]):
                    self.char_index += max(1, len(self.lines[i]) // 10)
                    if self.char_index > len(self.lines[i]):
                        self.char_index = len(self.lines[i])
                    text = self.lines[i][:self.char_index]

                surf = self.font.render(text, True, PHOSPHOR_GREEN)
                screen.blit(surf, (WINDOW_WIDTH // 2 - surf.get_width() // 2, y + i * 30))
        except Exception:
            _log.exception("BootScreen.render упал с исключением")
            raise

    def is_done(self) -> bool:
        return self.finished


# ─── Стартовый экран ─────────────────────────────────────────────────

class StartScreen:
    """Экран с правилами игры и командой «начать»."""

    def __init__(self):
        _log.info("Создание экрана StartScreen")
        self.font_title = get_font(28)
        self.font_body = get_font(20)
        self.font_cmd = get_font(22)
        self.row_group = ActionRowGroup(
            [ActionRow("НАЧАТЬ", font_size=22)],
            x=WINDOW_WIDTH // 2 - 80,
            y=WINDOW_HEIGHT - 120,
            line_height=30,
        )

    def render(self, screen: pygame.Surface):
        try:
            # Заголовок
            title = self.font_title.render(
                "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", True, PHOSPHOR_GREEN)
            _blit_centered(screen, title, 120)

            subtitle = self.font_body.render(
                'ИГРА "ГОРОДА ПРОТИВ РОБОТА"', True, PHOSPHOR_DIM)
            _blit_centered(screen, subtitle, 160)

            # Правила
            rules = [
                "",
                "ПРАВИЛА:",
                "– По очереди называйте города России.",
                "– Следующий город начинается на",
                "  последнюю букву предыдущего.",
                "– Робот может соврать. Раскройте!",
                "– Обвинение: клавиша 2 или выбор.",
                "",
                "УРОВЕНЕЙ: 10",
                "ЖИЗНЕЙ ИНСПЕКТОРА: 3",
            ]

            y = 220
            for rule in rules:
                if rule == "ПРАВИЛА:":
                    color = ACCENT_AMBER
                else:
                    color = PHOSPHOR_DIM
                surf = self.font_body.render(rule, True, color)
                screen.blit(surf, (WINDOW_WIDTH // 2 - surf.get_width() // 2, y))
                y += 26

            # Команда
            self.row_group.render(screen)
        except Exception:
            _log.exception("StartScreen.render упал с исключением")
            raise

    def get_actions(self) -> ActionRowGroup:
        return self.row_group

    def is_entered(self) -> bool:
        selected = self.row_group.get_selected()
        return selected is not None and selected.selected


# ─── Экран начала уровня ────────────────────────────────────────────

class LevelStartScreen:
    """Экран начала уровня."""

    def __init__(self, level: int, target_moves: int,
                 player_lives: int, robot_lives: int):
        _log.info("Создание экрана LevelStartScreen")
        self.level = level
        self.target_moves = target_moves
        self.player_lives = player_lives
        self.robot_lives = robot_lives

        self.font_title = get_font(36)
        self.font_body = get_font(24)
        self.font_cmd = get_font(22)

        self.row_group = ActionRowGroup(
            [ActionRow("НАЧАТЬ ПРОТОКОЛ", font_size=22)],
            x=WINDOW_WIDTH // 2 - 100,
            y=WINDOW_HEIGHT - 100,
            line_height=30,
        )

    def render(self, screen: pygame.Surface):
        try:
            y = 150

            title = self.font_title.render(f"УРОВЕНЬ {self.level:02d}", True, PHOSPHOR_GREEN)
            _blit_centered(screen, title, y)
            y += 50

            target = self.font_body.render(f"ЦЕЛЬ: {self.target_moves}", True, PHOSPHOR_DIM)
            _blit_centered(screen, target, y)
            y += 40

            # Жизни
            pl = self.font_body.render(
                f"ЖИЗНИ ИНСПЕКТОРА: [{'#' * self.player_lives}{'-' * (3 - self.player_lives)}]",
                True, PHOSPHOR_GREEN)
            _blit_centered(screen, pl, y)
            y += 30

            rl = self.font_body.render(
                f"ЖИЗНИ РОБОТА: [{'#' * self.robot_lives}{'-' * (3 - self.robot_lives)}]",
                True, ACCENT_AMBER)
            _blit_centered(screen, rl, y)

            # Команда
            self.row_group.render(screen)
        except Exception:
            _log.exception("LevelStartScreen.render упал с исключением")
            raise

    def get_actions(self) -> ActionRowGroup:
        return self.row_group

    def is_entered(self) -> bool:
        selected = self.row_group.get_selected()
        return selected is not None and selected.selected


# ─── Экран gameplay ──────────────────────────────────────────────────

class GameplayScreen:
    """Основной игровой экран."""

    def __init__(self):
        _log.info("Создание экрана GameplayScreen")
        self.font_hud = get_font(18)
        self.font_body = get_font(20)
        self.font_city = get_font(30)
        self.font_label = get_font(16)
        self.font_log = get_font(16)
        self.font_command = get_font(22)

        self.robot_face = RobotFace("idle")
        self.message_color = PHOSPHOR_DIM
        self.message_text = ""
        self.message_type = "info"

        # Для effects (вспышки, тряска)
        self.flash_timer = 0
        self.flash_color = None
        self.shake_timer = 0
        self.shake_amount = 0
        self.life_blink_timer = 0
        self.life_blink_active = False

        # Large banner for important events
        self.banner_text = ""
        self.banner_timer = 0
        self.banner_color = PHOSPHOR_GREEN

        # Typewriter effect
        self.typewriter_text = ""
        self.typewriter_target = ""
        self.typewriter_index = 0
        self.typewriter_timer = 0
        self.typewriter_speed = 35  # символов/сек
        self.typewriter_active = False

    def set_robot_state(self, state: str):
        self.robot_face.set_state(state)

    def set_message(self, text: str, msg_type: str = "info"):
        self.message_text = text
        self.message_type = msg_type
        colors = {
            "info": PHOSPHOR_DIM,
            "error": ACCENT_RED,
            "warning": ACCENT_AMBER,
            "success": PHOSPHOR_GREEN,
        }
        self.message_color = colors.get(msg_type, PHOSPHOR_DIM)

        # Запуск typewriter для важных сообщений
        if len(text) > 10:
            self.typewriter_target = text
            self.typewriter_index = 0
            self.typewriter_active = True

    def set_required_letter(self, letter: str):
        self.required_letter = letter.upper() if letter else "—"

    def set_last_player_city(self, city: str):
        self.last_player_city = city

    def set_robot_answer(self, city: str):
        self.robot_answer = city

    def set_actions(self, row_group: ActionRowGroup):
        self.row_group = row_group

    def trigger_flash(self, color: tuple):
        self.flash_color = color
        self.flash_timer = 15

    def trigger_shake(self, amount: int = 3):
        self.shake_timer = 12
        self.shake_amount = amount

    def trigger_life_blink(self):
        self.life_blink_active = True
        self.life_blink_timer = 15

    def trigger_banner(self, text: str, color: tuple = PHOSPHOR_GREEN, duration_ms: int = 700):
        self.banner_text = text
        self.banner_color = color
        self.banner_timer = duration_ms // 16.67  # в кадры при 60fps

    def update(self, dt_ms: int):
        _log.debug("GameplayScreen.update(dt_ms=%d)", dt_ms)
        # Robot face
        self.robot_face.update(dt_ms)

        # Flash
        if self.flash_timer > 0:
            self.flash_timer -= dt_ms // 16.67

        # Shake
        if self.shake_timer > 0:
            self.shake_timer -= dt_ms // 16.67

        # Life blink
        if self.life_blink_timer > 0:
            self.life_blink_timer -= dt_ms // 16.67
            if self.life_blink_timer <= 0:
                self.life_blink_active = False

        # Banner
        if self.banner_timer > 0:
            self.banner_timer -= dt_ms // 16.67
            if self.banner_timer <= 0:
                self.banner_text = ""

        # Typewriter
        if self.typewriter_active:
            self.typewriter_timer += dt_ms
            if self.typewriter_timer >= 1000 / self.typewriter_speed:
                self.typewriter_timer = 0
                if self.typewriter_index < len(self.typewriter_target):
                    self.typewriter_index += 1

    def skip_typewriter(self):
        """Мгновенно показать полный текст typewriter."""
        if self.typewriter_active:
            self.typewriter_index = len(self.typewriter_target)
            self.typewriter_active = False

    def render(self, screen: pygame.Surface):
        try:
            # Тряска
            sx, sy = 0, 0
            if self.shake_timer > 0:
                sx = random.randint(-self.shake_amount, self.shake_amount)
                sy = random.randint(-self.shake_amount, self.shake_amount)

            # --- Сообщение об ошибке/успехе (крупный баннер) ---
            if self.banner_text:
                banner_surf = get_font(48).render(
                    self.banner_text, True, self.banner_color)
                _blit_centered(screen, banner_surf, WINDOW_HEIGHT // 2 - 80)

            # --- Typewriter-сообщение ---
            if self.typewriter_active and self.typewriter_index < len(self.typewriter_target):
                display_text = self.typewriter_target[:self.typewriter_index]
            else:
                self.typewriter_active = False
                display_text = self.typewriter_target

            if self.typewriter_active:
                msg_surf = get_font(20).render(display_text, True, self.message_color)
                _blit_centered(screen, msg_surf, WINDOW_HEIGHT // 2 - 30)

            # Actions row
            if hasattr(self, 'row_group'):
                self.row_group.render(screen)
        except Exception:
            _log.exception("GameplayScreen.render упал с исключением")
            raise

    def get_actions(self) -> ActionRowGroup | None:
        return getattr(self, 'row_group', None)


# ─── Экран подтверждения (CONFIRM) ───────────────────────────────────

class ConfirmScreen:
    """Экран подтверждения действия."""

    def __init__(self, question: str):
        _log.info("Создание экрана ConfirmScreen")
        self.question = question
        self.font = get_font(24)
        self.font_title = get_font(36)

        self.row_group = ActionRowGroup(
            [
                ActionRow("ДА", danger=True, font_size=22),
                ActionRow("НЕТ", selected=True, font_size=22),
            ],
            x=WINDOW_WIDTH // 2 - 60,
            y=WINDOW_HEIGHT // 2 + 40,
            line_height=30,
        )

    def render(self, screen: pygame.Surface):
        try:
            title = self.font_title.render(self.question, True, ACCENT_AMBER)
            _blit_centered(screen, title, WINDOW_HEIGHT // 2 - 40)
            self.row_group.render(screen)
        except Exception:
            _log.exception("ConfirmScreen.render упал с исключением")
            raise

    def get_actions(self) -> ActionRowGroup:
        return self.row_group

    def is_yes(self) -> bool:
        selected = self.row_group.get_selected()
        return selected is not None and "ДА" in selected.text

    def is_no(self) -> bool:
        selected = self.row_group.get_selected()
        return selected is not None and "НЕТ" in selected.text


# ─── Экран победы на уровне ──────────────────────────────────────────

class LevelWonScreen:
    """Экран успешного прохождения уровня."""

    def __init__(self, level: int):
        _log.info("Создание экрана LevelWonScreen")
        self.level = level
        self.font_title = get_font(36)
        self.font_body = get_font(24)
        self.font_cmd = get_font(22)

        self.row_group = ActionRowGroup(
            [ActionRow("СЛЕДУЮЩИЙ УРОВЕНЬ", font_size=22)],
            x=WINDOW_WIDTH // 2 - 110,
            y=WINDOW_HEIGHT - 100,
            line_height=30,
        )

    def render(self, screen: pygame.Surface):
        try:
            y = 200

            title = self.font_title.render("РОБОТ ОТКЛЮЧЁН", True, PHOSPHOR_GREEN)
            _blit_centered(screen, title, y)
            y += 45

            subtitle = self.font_body.render(f"УРОВЕНЬ {self.level} ПРОЙДЕН", True, PHOSPHOR_DIM)
            _blit_centered(screen, subtitle, y)

            self.row_group.render(screen)
        except Exception:
            _log.exception("LevelWonScreen.render упал с исключением")
            raise

    def get_actions(self) -> ActionRowGroup:
        return self.row_group

    def is_entered(self) -> bool:
        selected = self.row_group.get_selected()
        return selected is not None and selected.selected


# ─── Экран поражения ─────────────────────────────────────────────────

class LevelLostScreen:
    """Экран проигрыша на уровне."""

    def __init__(self):
        _log.info("Создание экрана LevelLostScreen")
        self.font_title = get_font(36)
        self.font_body = get_font(24)
        self.font_cmd = get_font(22)

        self.row_group = ActionRowGroup(
            [
                ActionRow("ПОВТОРИТЬ УРОВЕНЬ", font_size=22),
                ActionRow("ВЫЙТИ", font_size=22),
            ],
            x=WINDOW_WIDTH // 2 - 110,
            y=WINDOW_HEIGHT // 2 + 20,
            line_height=30,
        )

    def render(self, screen: pygame.Surface):
        try:
            y = 200

            title = self.font_title.render("ИНСПЕКТОР ОТСТРАНЁН", True, ACCENT_RED)
            _blit_centered(screen, title, y)
            y += 45

            subtitle = self.font_body.render("ВЫ ПОТЕРЯЛИ ВСЕ ЖИЗНИ", True, ACCENT_RED)
            _blit_centered(screen, subtitle, y)

            self.row_group.render(screen)
        except Exception:
            _log.exception("LevelLostScreen.render упал с исключением")
            raise

    def get_actions(self) -> ActionRowGroup:
        return self.row_group

    def is_retry(self) -> bool:
        selected = self.row_group.get_selected()
        return selected is not None and "ПОВТОРИТЬ" in selected.text

    def is_exit(self) -> bool:
        selected = self.row_group.get_selected()
        return selected is not None and "ВЫЙТИ" in selected.text


# ─── Финальный экран ─────────────────────────────────────────────────

class GameFinishedScreen:
    """Финальный экран после 10 уровня."""

    def __init__(self):
        _log.info("Создание экрана GameFinishedScreen")
        self.font_title = get_font(36)
        self.font_body = get_font(24)
        self.font_cmd = get_font(22)

        self.row_group = ActionRowGroup(
            [ActionRow("ВЫЙТИ", font_size=22)],
            x=WINDOW_WIDTH // 2 - 60,
            y=WINDOW_HEIGHT - 100,
            line_height=30,
        )

    def render(self, screen: pygame.Surface):
        try:
            y = 220

            title = self.font_title.render("ПРОВЕРКА ЗАВЕРШЕНА", True, PHOSPHOR_GREEN)
            _blit_centered(screen, title, y)
            y += 45

            subtitle = self.font_body.render("ВЫ ПРОШЛИ ВСЕ УРОВНИ", True, PHOSPHOR_DIM)
            _blit_centered(screen, subtitle, y)

            self.row_group.render(screen)
        except Exception:
            _log.exception("GameFinishedScreen.render упал с исключением")
            raise

    def get_actions(self) -> ActionRowGroup:
        return self.row_group

    def is_entered(self) -> bool:
        selected = self.row_group.get_selected()
        return selected is not None and selected.selected


# ─── Фабрика экранов ─────────────────────────────────────────────────

def create_screen(mode: str, **kwargs) -> object:
    """Создать экран по режиму."""
    _log.info("Создание экрана через фабрику: %s", mode)
    factories = {
        ScreenMode.BOOT: lambda: BootScreen(),
        ScreenMode.LEVEL_START: lambda: LevelStartScreen(
            kwargs.get("level", 1),
            kwargs.get("target_moves", 10),
            kwargs.get("player_lives", 3),
            kwargs.get("robot_lives", 3),
        ),
        ScreenMode.GAMEPLAY: lambda: GameplayScreen(),
        ScreenMode.CONFIRM: lambda: ConfirmScreen(kwargs.get("question", "ПОДТВЕРДИТЬ?")),
        ScreenMode.LEVEL_WON: lambda: LevelWonScreen(kwargs.get("level", 1)),
        ScreenMode.LEVEL_LOST: lambda: LevelLostScreen(),
        ScreenMode.GAME_FINISHED: lambda: GameFinishedScreen(),
        ScreenMode.START_SCREEN: lambda: StartScreen(),
    }
    factory = factories.get(mode)
    if factory:
        return factory()
    raise ValueError(f"Неизвестный режим экрана: {mode}")
