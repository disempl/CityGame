"""
Основной рендерер CRT-терминала.
Компонурует все зоны экрана и применяет CRT-эффекты.
"""

import logging
import pygame
from ui.theme import (
    WINDOW_WIDTH, WINDOW_HEIGHT,
    BG_COLOR, PHOSPHOR_GREEN, PHOSPHOR_DIM, PHOSPHOR_DARK,
    ACCENT_AMBER, ACCENT_RED,
    SELECTED_BG, SELECTED_TEXT,
    BEZEL_THICKNESS, TOP_PANEL_HEIGHT, BOTTOM_PANEL_HEIGHT,
    get_font,
)
from ui.widgets import ActionRowGroup, LivesBar, RobotFace, draw_thin_divider
from ui.crt_effects import CRTEffects
from ui.screens import (
    ScreenMode, BootScreen, StartScreen, LevelStartScreen,
    GameplayScreen, ConfirmScreen, LevelWonScreen,
    LevelLostScreen, GameFinishedScreen,
)

_log = logging.getLogger("citygame.visual")


class CRTRenderer:
    """Основной рендерер CRT-терминала."""

    def __init__(self, screen: pygame.Surface, sound_manager=None):
        _log.info("Инициализация CRTRenderer")
        self.screen = screen
        self.sound_manager = sound_manager

        # CRT-эффекты
        self.crt = CRTEffects(screen)

        # Шрифты
        self.font_hud = get_font(18)
        self.font_body = get_font(20)
        self.font_city = get_font(30)
        self.font_label = get_font(16)
        self.font_log = get_font(16)
        self.font_title = get_font(28)

        # Разделы экрана
        self.top_y = 0
        self.top_bottom = TOP_PANEL_HEIGHT
        self.center_y = TOP_PANEL_HEIGHT + 10
        self.center_bottom = WINDOW_HEIGHT - BOTTOM_PANEL_HEIGHT
        self.bottom_y = WINDOW_HEIGHT - BOTTOM_PANEL_HEIGHT

        # Текущий экран
        self.current_screen = None
        self.screen_mode = None

        # Данные gameplay
        self.level_number = 1
        self.target_moves = 10
        self.moves_used = 0
        self.player_lives = 3
        self.robot_lives = 3
        self.required_letter = "—"
        self.last_player_city = ""
        self.robot_answer = ""
        self.robot_state = "idle"
        self.message_text = ""
        self.message_color = PHOSPHOR_DIM
        self.message_type = "info"
        self.log_lines: list[str] = []
        self.actions_row_group: ActionRowGroup | None = None

        # Жизни (виджеты)
        self.player_lives_bar = LivesBar(
            "ИНСПЕКТОР", self.player_lives, 3,
            color=PHOSPHOR_GREEN,
            dim_color=PHOSPHOR_DARK,
        )
        self.robot_lives_bar = LivesBar(
            "РОБОТ", self.robot_lives, 3,
            color=ACCENT_AMBER,
            dim_color=PHOSPHOR_DARK,
        )

        # Лицо робота
        self.robot_face = RobotFace("idle")

        # Для boot-экрана
        self.boot_screen: BootScreen | None = None

        # Fade-переход
        self.fade_alpha = 0
        self.fade_target = 0
        self.fade_active = False
        self.fade_speed = 8  # альфа-единиц за кадр

    # ─── Управление экранами ──────────────────────────────────────────

    def set_screen_mode(self, mode: str, **kwargs):
        """Установить режим экрана и создать соответствующий экран."""
        _log.info("Переключение экрана: %s", mode)
        self.screen_mode = mode

        if mode == ScreenMode.BOOT:
            self.boot_screen = BootScreen()
            self.current_screen = None
        elif mode == ScreenMode.START_SCREEN:
            self.current_screen = StartScreen()
            self.boot_screen = None
        elif mode == ScreenMode.LEVEL_START:
            self.current_screen = LevelStartScreen(
                kwargs.get("level", 1),
                kwargs.get("target_moves", 10),
                kwargs.get("player_lives", 3),
                kwargs.get("robot_lives", 3),
            )
            self.boot_screen = None
        elif mode == ScreenMode.GAMEPLAY:
            if not isinstance(self.current_screen, GameplayScreen):
                self.current_screen = GameplayScreen()
            self.boot_screen = None
        elif mode == ScreenMode.CONFIRM:
            self.current_screen = ConfirmScreen(
                kwargs.get("question", "ПОДТВЕРДИТЬ?"))
            self.boot_screen = None
        elif mode == ScreenMode.LEVEL_WON:
            self.current_screen = LevelWonScreen(kwargs.get("level", 1))
            self.boot_screen = None
        elif mode == ScreenMode.LEVEL_LOST:
            self.current_screen = LevelLostScreen()
            self.boot_screen = None
        elif mode == ScreenMode.GAME_FINISHED:
            self.current_screen = GameFinishedScreen()
            self.boot_screen = None

    def start_screen_transition(self):
        """Запустить fade-in переход."""
        self.fade_alpha = 255
        self.fade_target = 0
        self.fade_active = True

    def update_fade(self):
        """Обновить fade-переход."""
        if not self.fade_active:
            return
        if self.fade_alpha > self.fade_target:
            self.fade_alpha -= self.fade_speed
            if self.fade_alpha <= self.fade_target:
                self.fade_alpha = self.fade_target
                if self.fade_target == 0:
                    self.fade_active = False
        elif self.fade_alpha < self.fade_target:
            self.fade_alpha += self.fade_speed
            if self.fade_alpha >= self.fade_target:
                self.fade_alpha = self.fade_target

    # ─── Обновление данных ────────────────────────────────────────────

    def update_data(self, level: int, target_moves: int, moves_used: int,
                    player_lives: int, robot_lives: int,
                    required_letter: str, player_city: str,
                    robot_answer: str, robot_state: str,
                    message: str, message_type: str,
                    log_lines: list[str]):
        """Обновить данные для отображения."""
        _log.debug("Обновление данных: level=%d, moves=%d/%d", level, moves_used, target_moves)
        self.level_number = level
        self.target_moves = target_moves
        self.moves_used = moves_used
        self.player_lives = player_lives
        self.robot_lives = robot_lives
        self.required_letter = required_letter.upper() if required_letter else "—"
        self.last_player_city = player_city
        self.robot_answer = robot_answer
        self.robot_state = robot_state
        self.message_text = message
        self.message_type = message_type
        self.log_lines = log_lines[-3:] if log_lines else []

        # Обновить виджеты
        self.player_lives_bar.current = player_lives
        self.player_lives_bar.maximum = 3
        self.robot_lives_bar.current = robot_lives
        self.robot_lives_bar.maximum = 3
        self.robot_face.set_state(robot_state)

        # Обновить gameplay-экран
        if isinstance(self.current_screen, GameplayScreen):
            self.current_screen.set_required_letter(required_letter)
            self.current_screen.set_last_player_city(player_city)
            self.current_screen.set_robot_answer(robot_answer)
            self.current_screen.set_robot_state(robot_state)
            self.current_screen.set_message(message, message_type)

    def set_actions(self, row_group: ActionRowGroup):
        """Установить строки действий."""
        self.actions_row_group = row_group
        if isinstance(self.current_screen, GameplayScreen):
            self.current_screen.set_actions(row_group)

    # ─── Основная отрисовка ───────────────────────────────────────────

    def render(self, elapsed_ms: int = 0):
        """Полная отрисовка экрана."""
        _log.debug("Отрисовка кадра (mode=%s)", self.screen_mode)
        try:
            # 1. Очистка
            self.screen.fill(BG_COLOR)

            # 2. Обновление fade
            self.update_fade()

            # 3. Отрисовка текущего экрана
            if self.screen_mode == ScreenMode.BOOT and self.boot_screen:
                self.boot_screen.update(16)
                self.boot_screen.render(self.screen)
                self.crt.apply_bezel(self.screen)
                self.crt.apply_scanlines(self.screen)
                self.crt.apply_vignette(self.screen)
                self.crt.apply_flicker(self.screen)
                self.crt.apply_sweep(self.screen, elapsed_ms)
                pygame.display.flip()
                return self.boot_screen.is_done()

            if self.current_screen is None:
                self.crt.apply_bezel(self.screen)
                pygame.display.flip()
                return False

            # 4. Отрисовка screen-контента (если не boot)
            if self.screen_mode not in (ScreenMode.BOOT,):
                self._render_game_content(elapsed_ms)

            # 5. CRT-эффекты
            self.crt.apply_bezel(self.screen)
            self.crt.apply_scanlines(self.screen)
            self.crt.apply_vignette(self.screen)
            self.crt.apply_flicker(self.screen)
            self.crt.apply_sweep(self.screen, elapsed_ms)

            # 6. Fade overlay
            if self.fade_active or self.fade_alpha > 0:
                overlay = pygame.Surface(
                    (WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, self.fade_alpha))
                self.screen.blit(overlay, (0, 0))

            pygame.display.flip()
            _log.debug("Кадры отрисованы за %d мс", elapsed_ms)
            return False
        except Exception:
            _log.exception("Ошибка при отрисовке кадра")
            raise

    def _render_game_content(self, elapsed_ms: int):
        """Отрисовка контента игровой сцены (без boot-экрана)."""
        # Для экранов-состояний (start, level_start, won, lost, finished)
        if hasattr(self.current_screen, 'render'):
            screen_type = type(self.current_screen).__name__

            if screen_type in ("StartScreen", "LevelStartScreen",
                               "LevelWonScreen", "LevelLostScreen",
                               "GameFinishedScreen"):
                self.current_screen.render(self.screen)
                return

            if screen_type == "ConfirmScreen":
                self.current_screen.render(self.screen)
                return

        # Gameplay-рендеринг
        if isinstance(self.current_screen, GameplayScreen):
            self.current_screen.update(16)

        # Верхняя панель
        self._render_top_panel()

        # Центральная зона
        self._render_center_zone()

        # Нижняя панель
        self._render_bottom_panel()

    # ─── Верхняя панель ───────────────────────────────────────────────

    def _render_top_panel(self):
        """Отрисовка статусной панели (верх экрана)."""
        y = 8

        # Заголовок
        title = self.font_hud.render(
            "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ", True, PHOSPHOR_DIM)
        self.screen.blit(title, (BEZEL_THICKNESS + 5, y))

        # Номер уровня
        level_text = f"УРОВЕНЬ {self.level_number:02d}"
        level_surf = self.font_hud.render(level_text, True, PHOSPHOR_GREEN)
        self.screen.blit(level_surf,
                         (WINDOW_WIDTH - level_surf.get_width() - BEZEL_THICKNESS - 5, y))

        # Ходы
        moves_text = f"ХОДОВ {self.moves_used:02d}/{self.target_moves}"
        moves_surf = self.font_hud.render(moves_text, True, PHOSPHOR_DIM)
        self.screen.blit(moves_surf,
                         (WINDOW_WIDTH - moves_surf.get_width() - BEZEL_THICKNESS - 5,
                          y + 20))

        # Разделитель
        div_y = self.top_bottom - 5
        div_width = WINDOW_WIDTH - BEZEL_THICKNESS * 2
        div_text = "╔" + "═" * (div_width // 6 - 2) + "╗"
        div_surf = self.font_label.render(div_text, True, PHOSPHOR_DARK)
        div_x = BEZEL_THICKNESS + (WINDOW_WIDTH - BEZEL_THICKNESS * 2 - div_surf.get_width()) // 2
        self.screen.blit(div_surf, (div_x, div_y))

        # Жизни (под разделителем)
        lives_y = self.top_bottom + 5
        self.player_lives_bar.render_separate(
            self.screen, BEZEL_THICKNESS + 10, lives_y)
        self.robot_lives_bar.render_separate(
            self.screen, BEZEL_THICKNESS + 10, lives_y + 22)

    # ─── Центральная зона ─────────────────────────────────────────────

    def _render_center_zone(self):
        """Отрисовка центральной зоны с данными игры."""
        # Буква
        letter_text = self.font_label.render("БУКВА:", True, PHOSPHOR_DIM)
        self.screen.blit(letter_text, (BEZEL_THICKNESS + 10, self.center_y))

        big_letter = get_font(72).render(
            self.required_letter, True, PHOSPHOR_GREEN)
        self.screen.blit(big_letter, (BEZEL_THICKNESS + 10,
                                      self.center_y + 20))

        y = self.center_y + 110

        # Город игрока
        if self.last_player_city:
            player_label = self.font_label.render("ВАШ ГОРОД:", True, PHOSPHOR_DIM)
            self.screen.blit(player_label, (BEZEL_THICKNESS + 10, y))
            y += 22

            player_surf = get_font(26).render(
                self.last_player_city, True, PHOSPHOR_GREEN)
            self.screen.blit(player_surf, (BEZEL_THICKNESS + 10, y))
            y += 35

        # Ответ робота
        if self.robot_answer:
            robot_label = self.font_label.render("РОБОТ:", True, ACCENT_AMBER)
            self.screen.blit(robot_label, (BEZEL_THICKNESS + 10, y))
            y += 22

            robot_surf = get_font(26).render(
                self.robot_answer, True, ACCENT_AMBER)
            self.screen.blit(robot_surf, (BEZEL_THICKNESS + 10, y))
            y += 40

        # Сообщение
        if self.message_text:
            msg_y = y + 10
            msg_label = self.font_label.render("СООБЩЕНИЕ:", True, PHOSPHOR_DARK)
            self.screen.blit(msg_label, (BEZEL_THICKNESS + 10, msg_y))

            msg_surf = self.font_body.render(
                self.message_text, True, self.message_color)
            msg_x = BEZEL_THICKNESS + 10
            msg_w = WINDOW_WIDTH - BEZEL_THICKNESS * 2 - 20
            # Перенос длинных сообщений
            self._wrap_text(msg_surf, msg_x, msg_y + 20, msg_w)

            y = msg_y + 50

        # Лицо робота (справа)
        face_x = WINDOW_WIDTH - BEZEL_THICKNESS - 120
        self.robot_face.render(face_x, self.center_y + 10, self.screen)

        # Лог
        log_y = max(y + 20, self.center_y + 80)
        if self.log_lines or True:  # Всегда показывать заголовок лога
            log_label = self.font_label.render("ЛОГ:", True, PHOSPHOR_DARK)
            self.screen.blit(log_label, (BEZEL_THICKNESS + 10, log_y))

            for i, line in enumerate(self.log_lines[-3:]):
                line_surf = self.font_log.render(f"> {line}", True, PHOSPHOR_DARK)
                self.screen.blit(line_surf,
                                 (BEZEL_THICKNESS + 10, log_y + 20 + i * 20))

    def _wrap_text(self, surf: pygame.Surface, x: int, y: int, max_width: int):
        """Перенести текст, если он слишком длинный."""
        if surf.get_width() <= max_width:
            self.screen.blit(surf, (x, y))
        else:
            # Показываем обрезанный вариант
            cropped = surf.subsurface(0, 0, max_width, surf.get_height())
            self.screen.blit(cropped, (x, y))

    # ─── Нижняя панель ────────────────────────────────────────────────

    def _render_bottom_panel(self):
        """Отрисовка нижней панели с действиями."""
        y = self.bottom_y + 10

        # Действия
        if self.actions_row_group:
            self.actions_row_group.render(self.screen)

    # ─── Специальные эффекты ──────────────────────────────────────────

    def trigger_flash(self, color: tuple):
        """Запустить вспышку экрана."""
        flash_surf = pygame.Surface(
            (WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        flash_surf.fill((*color, 80))
        self.screen.blit(flash_surf, (0, 0))

    def trigger_life_lost_effect(self):
        """Запустить эффект потери жизни (красная вспышка + тряска)."""
        self.player_lives_bar.trigger_flash(ACCENT_RED)
        if isinstance(self.current_screen, GameplayScreen):
            self.current_screen.trigger_shake(3)
            self.current_screen.trigger_life_blink()

    def trigger_lie_exposed_effect(self):
        """Запустить эффект раскрытия лжи (зелёная вспышка)."""
        if isinstance(self.current_screen, GameplayScreen):
            self.current_screen.trigger_banner(
                "ЛОЖЬ РАСКРЫТА", PHOSPHOR_GREEN, 800)

    def trigger_life_lost_banner(self):
        """Показать баннер потери жизни."""
        if isinstance(self.current_screen, GameplayScreen):
            self.current_screen.trigger_banner(
                "ВЫ ПОТЕРЯЛИ ЖИЗНЬ", ACCENT_RED, 800)

    def trigger_robot_hit_banner(self):
        """Показать баннер потери жизни робота."""
        if isinstance(self.current_screen, GameplayScreen):
            self.current_screen.trigger_banner(
                "РОБОТ ПОТЕРЯЛ ЖИЗНЬ", ACCENT_AMBER, 800)
