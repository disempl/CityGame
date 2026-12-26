"""Renderer — рисует UI через TTY-сетку с моноширинным шрифтом.

Renderer только рисует. Не вызывает методы Game.
Использует TTYTextGrid для клеточного layout.

3.7a2: четыре экрана нового образца + голова робота.
3.7a3: фиксы — SCANNING скрывает pending, интро из LevelConfig, hline_single.
3.7b4: починен порядок рамки (frame before overlay), фиксы end-screen, overlay.
3.7b6: полный оверлей 05, без-дублей 06/07, single-pupil лица, без-хвостов 08/09.
3.7b8: двухколоночный layout для ВСЕХ игровых фаз.
"""

from __future__ import annotations

import pygame

from .fonts import FontManager
from .tty_grid import TTYTextGrid
from .theme import Theme
from .settings import SETTINGS_ITEMS, RESET_SETTINGS_LABEL
from .version import VERSION


# Форматтеры значений настроек для экрана НАСТРОЙКИ (F-16: список
# настроек — единый источник SETTINGS_ITEMS, здесь только отображение)
SETTINGS_FORMATTERS: dict = {
    "crt_enabled": lambda v: "ВКЛ" if v else "ВЫКЛ",
    "fullscreen": lambda v: "ВКЛ" if v else "ВЫКЛ",
    "typewriter_speed": lambda v: (
        "НОРМ" if v == 1.0 else ("БЫСТРО" if v > 1.0 else "МЕДЛЕННО")
    ),
    "master_volume": lambda v: f"{int(v * 100)}%",
    "music_volume": lambda v: f"{int(v * 100)}%",
    "sfx_volume": lambda v: f"{int(v * 100)}%",
}


# Эмоции для отображения над головой
EMOTION_LABELS: dict[str, str] = {
    "neutral": "NEUTRAL",
    "thinking": "THINKING",
    "caught": "CAUGHT",
    "laughing": "LAUGHING",
    "sleeping": "SLEEPING",
    "glitch": "GLITCH",
    "smug": "SMUG",
    "happy": "HAPPY",
    "surprised": "SURPRISED",
    "sad": "SAD",
    "wink": "WINK",
}


class Renderer:
    """Рендерер с TTY-сеткой и CRT-эффектами."""

    def __init__(
        self,
        screen: pygame.Surface,
        theme: type[Theme],
        fonts: FontManager,
        effects=None,
    ) -> None:
        self._screen = screen
        self._theme = theme
        self._fonts = fonts
        self._effects = effects

        # 3.7a: динамический подбор cell_w/cell_h через Theme
        cell_w, cell_h = theme.find_best_cell_size(
            width=theme.WIDTH, height=theme.HEIGHT
        )

        self._cols = (theme.WIDTH - 2 * theme.MARGIN_X) // cell_w
        self._rows = (theme.HEIGHT - 2 * theme.MARGIN_Y) // cell_h
        self._cell_w = cell_w
        self._cell_h = cell_h

        self._grid = TTYTextGrid(self._cols, self._rows)
        self._glyph_cache: dict = {}

    def set_screen(self, screen: pygame.Surface) -> None:
        """Обновляет surface после смены режима окна (баг F-08).

        pygame.display.set_mode при fullscreen/окон возвращает НОВУЮ
        Surface; без обновления рендер рисовал бы в устаревшую
        (чёрный/застывший экран).
        """
        self._screen = screen

    # ------------------------------------------------------------------ #
    # Публичный API
    # ------------------------------------------------------------------ #

    def draw(
        self,
        state,
        controller,
        dt: float = 0.0,
        effects_enabled: bool = True,
        target_surface: pygame.Surface | None = None,
    ) -> None:
        """Рисует всё состояние через TTY-сетку."""
        surface = target_surface or self._screen
        surface.fill(self._theme.BG)

        self._grid.clear()
        self._glyph_cache = {}

        # Определяем фазу (учитываем stale state)
        phase = self._resolve_phase(state, controller)

        # --- End-screen: единственное содержимое ---
        if phase in ("LEVEL_WON", "LEVEL_LOST", "GAME_FINISHED"):
            self._draw_end_screen(state, controller)
        elif phase == "BOOT":
            self._draw_boot_screen(state, controller)
        elif phase == "MENU":
            self._draw_menu_screen(state, controller)
        elif phase == "LEVEL_INTRO":
            self._draw_intro_screen(state, controller)
        elif phase == "SETTINGS":
            self._draw_settings_screen(state, controller)
        elif phase in ("PLAYER_INPUT", "ROBOT_ANSWERED", "HINT_USED", "INPUT_ERROR", "ROBOT_THINKING"):
            self._draw_two_column_layout(state, controller)
        elif phase == "SCANNING":
            self._draw_scanning_screen(state, controller)
        elif phase == "JOURNAL":
            self._draw_journal_screen(state, controller)
        else:
            self._draw_two_column_layout(state, controller)

        # --- Рамка ПОСЛЕДНИМ — поверх фона контента ---
        # Не рисуем для end-screen (frame внутри) и BOOT
        if phase not in ("LEVEL_WON", "LEVEL_LOST", "GAME_FINISHED", "BOOT"):
            self._grid.frame(0, 0, self._rows, self._cols,
                             fg=pygame.Color(*self._theme.GREEN_DARK))

        # --- Сообщение об ошибке (ui_error) — центральная зона, НЕ footer ---
        if controller.last_error:
            # P1 FIX: основная ошибка ВЫШЕ (строка 15), детали НИЖЕ (строка 16), ввод НИЖЕ (строка 17)
            error_row = 15
            if error_row > 5:
                self._grid.put(
                    error_row,
                    1,
                    controller.last_error[:self._cols - 2],
                    fg=pygame.Color(255, 50, 50),
                )
                details = getattr(controller, '_error_message_details', '')
                if details:
                    detail_row = error_row + 1
                    if detail_row < self._rows - 3:
                        self._grid.put(
                            detail_row,
                            2,
                            details[:self._cols - 3],
                            fg=pygame.Color(255, 150, 100),
                        )

        # --- Рендер сетки ---
        default_font = self._fonts.get_default_font()
        self._grid.render(
            surface,
            default_font,
            self._theme.MARGIN_X,
            self._theme.MARGIN_Y,
            self._glyph_cache,
        )

        # B1: вспышка "ЛОЖЬ РАСКРЫТА" (только в live-режиме)
        flash_text = getattr(controller, '_flash_text', None)
        flash_timer = getattr(controller, '_flash_timer', 0.0)
        if flash_text and flash_timer > 0 and effects_enabled:
            # Рисуем вспышку поверх экрана
            flash_surface = pygame.Surface((surface.get_width(), surface.get_height()), pygame.SRCALPHA)
            # Белая вспышка с прозрачностью
            alpha = int(200 * min(1.0, flash_timer / 0.3))  # Затухание
            flash_surface.fill((255, 255, 255, alpha))
            surface.blit(flash_surface, (0, 0))
            # Текст по центру
            text_surf = default_font.render(flash_text, True, (255, 50, 50))
            text_rect = text_surf.get_rect(center=(surface.get_width() // 2, surface.get_height() // 3))
            surface.blit(text_surf, text_rect)

        # --- Оверлей подтверждения выхода ---
        if getattr(controller, 'confirm_exit_to_menu', False):
            self._draw_exit_confirmation(surface)

        # --- Оверлей "СОХРАНИТЬ СМЕНУ В АРХИВ?" ---
        if getattr(controller, 'save_on_exit_modal', False):
            self._draw_save_on_exit_modal(surface)

        # --- Оверлей "СБРОСИТЬ ВСЕ НАСТРОЙКИ?" ---
        if getattr(controller, '_reset_settings_modal', False):
            self._draw_reset_settings_modal(surface)

        # --- Оверлей "УДАЛИТЬ СЛОТ?" ---
        if getattr(controller, '_delete_slot_modal', False):
            self._draw_delete_slot_modal(surface)

        # --- CRT-эффекты поверх ---
        if self._effects and effects_enabled:
            self._effects.apply(surface)

    # ------------------------------------------------------------------ #
    # Фаза
    # ------------------------------------------------------------------ #

    def _resolve_phase(self, state, controller) -> str:
        """Определяет текущую фазу, учитывая stale state и _scanning."""
        phase = getattr(controller, '_game', None)
        if phase is not None:
            phase = phase.state.phase
        else:
            phase = state.phase

        is_scanning = getattr(controller, '_scanning', False)
        if is_scanning:
            return "SCANNING"
        return phase

    # ------------------------------------------------------------------ #
    # BOOT экран
    # ------------------------------------------------------------------ #

    def _draw_boot_screen(self, state, controller) -> None:
        """Рисует boot-секвенцию с typewriter-эффектом."""
        g = self._grid
        theme = self._theme
        cols = self._cols

        visible = controller.boot_visible_text
        lines = visible.split("\n")

        y = 0
        max_y = self._rows - 4

        for line in lines:
            if y > max_y:
                break
            g.put(y, 1, line[:cols - 2],
                  fg=pygame.Color(*theme.GREEN))
            y += 1

    # ------------------------------------------------------------------ #
    # MENU экран
    # ------------------------------------------------------------------ #

    def _draw_menu_screen(self, state, controller) -> None:
        """Рисует экран меню."""
        g = self._grid
        theme = self._theme
        cols = self._cols

        y = 0
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1
        title = f"БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ            v{VERSION} [OK]"
        g.put(y, 1, title[:cols - 2], fg=pygame.Color(*theme.GREEN))
        y += 1
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1

        # B4: живая системная строка в меню (live mode only)
        is_live = not getattr(getattr(controller, 'head', None), '_deterministic', True)
        if is_live:
            # Бегущая "системная строка" / индикатор "ОЖИДАНИЕ"
            import time
            t = time.time() % 2.0  # 2-секундный цикл
            if t < 1.0:
                status_text = "● СИСТЕМА ОЖИДАЕТ ВВОДА"
            else:
                status_text = "○ СИСТЕМА ОЖИДАЕТ ВВОДА"
            g.put(y, 1, f"дело № 0451/А        {status_text:<40}CRT: ПОДКЛЮЧЁН",
                  fg=pygame.Color(*theme.GREEN_DIM))
        else:
            g.put(y, 1, 'дело № 0451/А        терминал готов     CRT: ПОДКЛЮЧЁН',
                  fg=pygame.Color(*theme.GREEN_DIM))
        y += 2

        has_save = False
        if hasattr(controller, 'save_manager') and controller.save_manager:
            has_save = controller.save_manager.has_savegame()

        if has_save:
            menu_items = [
                "ПРОДОЛЖИТЬ СМЕНУ",
                "НАЧАТЬ НОВУЮ СМЕНУ",
                "ЖУРНАЛ СМЕНЫ",
                "НАСТРОЙКИ",
                "ВЫХОД",
            ]
        else:
            menu_items = [
                "НАЧАТЬ СМЕНУ",
                "ЖУРНАЛ СМЕНЫ",
                "НАСТРОЙКИ",
                "ВЫХОД",
            ]
        
        selected_idx = getattr(controller, 'selected_action_index', 0)

        for i, item in enumerate(menu_items):
            if i == selected_idx:
                g.put(y, 2, f"> {item}", fg=pygame.Color(*theme.GREEN))
            else:
                # C3: все пункты меню используют GREEN (включая ЖУРНАЛ СМЕНЫ)
                g.put(y, 2, f"  {item}", fg=pygame.Color(*theme.GREEN))
            y += 1

        g.hline(self._rows - 3, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        g.put(self._rows - 2, 1, '(c) 2087 БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ',
              fg=pygame.Color(*theme.GREEN_DIM))

    # ------------------------------------------------------------------ #
    # LEVEL_INTRO экран
    # ------------------------------------------------------------------ #

    def _draw_intro_screen(self, state, controller) -> None:
        """Рисует экран интро уровня с лором."""
        from .lore import LORE
        
        g = self._grid
        theme = self._theme
        cols = self._cols

        y = 0
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1
        g.put(y, 1, f"УРОВЕНЬ {state.level:02d}/10        СТАТУС: ИНТРО",
              fg=pygame.Color(*theme.GREEN))
        y += 1
        g.hline_single(y, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        y += 2

        g.put(y, 1, 'дело: "ПОДОЗРИТЕЛЬНЫЙ РАЙОН"',
              fg=pygame.Color(*theme.GREEN))
        y += 2

        # Добавляем лор для текущего уровня
        level_lore = LORE.get(state.level, LORE[1])
        lore_lines = self._wrap_text(level_lore, cols - 4)
        for line in lore_lines:
            g.put(y, 3, line, fg=pygame.Color(*theme.GREEN_DIM))
            y += 1

        y_footer = self._rows - 2
        g.hline_single(y_footer - 2, 0, cols, fg=pygame.Color(*theme.GREEN))
        g.hline_single(y_footer - 1, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        g.put(y_footer, 1, "[ENTER] НАЧАТЬ СМЕНУ        [ESC] МЕНЮ",
              fg=pygame.Color(*theme.GREEN))

    def _wrap_text(self, text: str, max_width: int) -> list[str]:
        """Разбивает текст на строки заданной ширины."""
        words = text.split()
        lines = []
        current_line = ""
        for word in words:
            if len(current_line) + len(word) + 1 <= max_width:
                current_line += (word + " ") if current_line else word
            else:
                lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)
        return lines

    # ------------------------------------------------------------------ #
    # SETTINGS экран
    # ------------------------------------------------------------------ #

    def _draw_settings_screen(self, state, controller) -> None:
        """Рисует экран настроек."""
        g = self._grid
        theme = self._theme
        cols = self._cols

        y = 0
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1
        g.put(y, 1, f"БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ            v{VERSION} [OK]",
              fg=pygame.Color(*theme.GREEN))
        y += 1
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1

        g.put(y, 1, "НАСТРОЙКИ", fg=pygame.Color(*theme.GREEN))
        y += 2

        left_col = 1
        right_col = 64

        # Левая колонка: настройки (единый список SETTINGS_ITEMS, F-16)
        settings_items = [
            (label, key, SETTINGS_FORMATTERS.get(key))
            for label, key, _options in SETTINGS_ITEMS
        ]
        settings_items.append((RESET_SETTINGS_LABEL, None, None))

        selected_idx = getattr(controller, 'selected_action_index', 0)

        for i, (label, key, formatter) in enumerate(settings_items):
            if key is None:
                # Пункт "СБРОСИТЬ НАСТРОЙКИ" — без значения
                line = label
                if i == selected_idx:
                    g.put(y, left_col, f"> {line}", fg=pygame.Color(*theme.GREEN))
                else:
                    g.put(y, left_col, f"  {line}", fg=pygame.Color(*theme.GREEN_DIM))
                y += 1
                continue
            
            if controller.settings:
                val = controller.settings.get(key, False)
                val_str = formatter(val)
            else:
                val_str = "Н/Д"
            
            line = f"{label:<30} [{val_str:>5}]"
            if i == selected_idx:
                g.put(y, left_col, f"> {line}", fg=pygame.Color(*theme.GREEN))
            else:
                g.put(y, left_col, f"  {line}", fg=pygame.Color(*theme.GREEN_DIM))
            y += 1

        # Правая колонка: Голова робота (нейтральная)
        g.put(6, right_col, "ROBOT: NEUTRAL", fg=pygame.Color(*theme.AMBER))
        head_styled = controller.head.compose_styled()
        for i, segments in enumerate(head_styled):
            if 7 + i < self._rows - 4:
                g.put_styled(7 + i, right_col, segments)

        # Правая колонка: Журнал (показывать "НАСТРОЙКА СОХРАНЕНА" если есть сообщение)
        g.put(19, right_col, "СИСТЕМНЫЙ ЖУРНАЛ:", fg=pygame.Color(*theme.GREEN))
        msg = state.message or ""
        if msg and "НАСТРОЙКА" in msg:
            g.put(20, right_col, msg[:cols - right_col - 2], fg=pygame.Color(*theme.AMBER))

        y_footer = self._rows - 2
        g.hline_single(y_footer - 1, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        hotkeys = ["[ENTER] ИЗМЕНИТЬ", "[ESC] НАЗАД"]
        self._write_hotkeys(g, y_footer, hotkeys, active=True)

    # ------------------------------------------------------------------ #
    # SCANNING экран (двухколоночный)
    # ------------------------------------------------------------------ #

    def _draw_scanning_screen(self, state, controller) -> None:
        """Рисует экран сканирования в двухколоночном формате."""
        g = self._grid
        theme = self._theme
        cols = self._cols

        y = 0
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1
        g.put(y, 1, f"БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ            v{VERSION} [OK]",
              fg=pygame.Color(*theme.GREEN))
        y += 1
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1

        g.put(y, 1,
              f"УРОВЕНЬ {state.level:02d}/10   "
              f"ХОД {state.moves_used}/{state.target_moves}   "
              f"СТАТУС: СКАНИРОВАНИЕ",
              fg=pygame.Color(*theme.GREEN))
        y += 1

        insp_lives = f"ИНСПЕКТОР [{self._lives_str(state.player_lives, 3)}]"
        robot_max = 1 if state.level == 1 else 3
        robot_lives = f"РОБОТ [{self._lives_str(state.robot_lives, robot_max)}]"
        hints_bar = self._hints_bar(state.level, state.hints_remaining)
        g.put(y, 1, f"{insp_lives} {robot_lives} ПОДСКАЗКИ [{hints_bar}]",
              fg=pygame.Color(*theme.GREEN))
        y += 1
        g.hline_single(y, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        y += 1

        left_col = 1
        right_col = 64

        # Правая колонка: Голова робота (thinking)
        g.put(6, right_col, "ROBOT: THINKING", fg=pygame.Color(*theme.AMBER))
        head_styled = controller.head.compose_styled()
        for i, segments in enumerate(head_styled):
            if 7 + i < self._rows - 4:
                g.put_styled(7 + i, right_col, segments)

        # Левая колонка
        if state.last_player_city:
            g.put(6, left_col, f"ВАШ ГОРОД:          {state.last_player_city}", fg=pygame.Color(*theme.GREEN))
        else:
            g.put(6, left_col, "ВАШ ГОРОД:", fg=pygame.Color(*theme.GREEN))
            
        # СКРЫВАЕМ требуемую букву во время SCANNING (спойлер)
        # Буква будет показана после завершения загрузки
        # if state.required_letter:
        #     g.put(11, left_col, f"ТРЕБУЕМАЯ БУКВА:    [{state.required_letter.upper()}]", fg=pygame.Color(*theme.GREEN))
        # else:
        #     g.put(11, left_col, "ТРЕБУЕМАЯ БУКВА:", fg=pygame.Color(*theme.GREEN))
            
        g.put(15, left_col, "СООБЩЕНИЕ: РОБОТ СКАНИРУЕТ БАЗУ...", fg=pygame.Color(*theme.GREEN_DIM))
        
        progress = controller.scanning_progress
        bar_width = 20
        filled = int(bar_width * progress)
        empty = bar_width - filled
        bar = f"|{'█' * filled}{'░' * empty}| {int(progress * 100):3d}%"
        g.put(16, left_col, f"поиск... {bar}", fg=pygame.Color(*theme.GREEN))

        # Правая колонка: Журнал
        g.put(19, right_col, "СИСТЕМНЫЙ ЖУРНАЛ:", fg=pygame.Color(*theme.GREEN))
        log_rows = controller.log_rows
        for i, log_entry in enumerate(log_rows[-6:]):
            if 20 + i < self._rows - 4:
                g.put(20 + i, right_col, log_entry[:cols - right_col - 2], fg=pygame.Color(*theme.GREEN_DIM))

        y_footer = self._rows - 2
        g.hline_single(y_footer - 1, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        hotkeys = ["[ENTER] ПРОПУСТИТЬ"]
        self._write_hotkeys(g, y_footer, hotkeys, active=True)

    # ------------------------------------------------------------------ #
    # Двухколоночный layout для PLAYER_INPUT, ROBOT_ANSWERED, HINT_USED, INPUT_ERROR
    # ------------------------------------------------------------------ #

    def _draw_two_column_layout(self, state, controller) -> None:
        """Рисует двухколоночный layout для основных игровых фаз."""
        g = self._grid
        theme = self._theme
        cols = self._cols
        phase = state.phase

        # --- Header ---
        y = 0
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1
        g.put(y, 1, f"БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ            v{VERSION} [OK]",
              fg=pygame.Color(*theme.GREEN))
        y += 1
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1

        phase_label = {
            "PLAYER_INPUT": "АКТИВЕН",
            "ROBOT_ANSWERED": "ВЫБОР",
            "HINT_USED": "ПОДСКАЗКА",
            "INPUT_ERROR": "ОШИБКА",
        }.get(phase, "АКТИВЕН")
        
        g.put(y, 1,
              f"УРОВЕНЬ {state.level:02d}/10   "
              f"ХОД {state.moves_used}/{state.target_moves}   "
              f"СТАТУС: {phase_label}",
              fg=pygame.Color(*theme.GREEN))
        y += 1

        insp_lives = f"ИНСПЕКТОР [{self._lives_str(state.player_lives, 3)}]"
        robot_max = 1 if state.level == 1 else 3
        robot_lives = f"РОБОТ [{self._lives_str(state.robot_lives, robot_max)}]"
        hints_bar = self._hints_bar(state.level, state.hints_remaining)
        g.put(y, 1, f"{insp_lives} {robot_lives} ПОДСКАЗКИ [{hints_bar}]",
              fg=pygame.Color(*theme.GREEN))
        y += 1
        g.hline_single(y, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        y += 1

        # --- Двухколоночная часть ---
        left_col = 1
        right_col = 64
        
        # Правая колонка: Голова робота
        emotion = getattr(controller.head, 'emotion', 'neutral')
        g.put(6, right_col, f"ROBOT: {EMOTION_LABELS.get(emotion, 'NEUTRAL').upper()}", fg=pygame.Color(*theme.AMBER))
        
        head_styled = controller.head.compose_styled()
        for i, segments in enumerate(head_styled):
            if 7 + i < self._rows - 4:
                g.put_styled(7 + i, right_col, segments)

        # Левая колонка: Данные игрока
        if state.last_player_city:
            g.put(6, left_col, f"ВАШ ГОРОД:          {state.last_player_city}", fg=pygame.Color(*theme.GREEN))
        else:
            g.put(6, left_col, "ВАШ ГОРОД:", fg=pygame.Color(*theme.GREEN))
            
        # РОБОТ ГОВОРИТ: с прогрессбаром для ROBOT_THINKING
        if phase == "ROBOT_THINKING":
            # Показываем прогрессбар "ДУМАЮ [////............] NN%"
            timer = getattr(controller, '_robot_thinking_timer', 0.0)
            initial_timer = getattr(controller, '_robot_thinking_initial_timer', 3.0)
            if initial_timer <= 0:
                initial_timer = 3.0  # fallback
            progress = max(0.0, min(1.0, (initial_timer - timer) / initial_timer))
            percent = int(progress * 100)
            bar_width = 16
            filled = int(progress * bar_width)
            bar = '/' * filled + '.' * (bar_width - filled)
            progress_text = f"ДУМАЮ [{bar}] {percent:3d}%"
            g.put(10, left_col, f"РОБОТ ГОВОРИТ:      {progress_text}", fg=pygame.Color(*theme.AMBER))
        elif state.last_robot_answer:
            g.put(10, left_col, f"РОБОТ ГОВОРИТ:      {state.last_robot_answer}", fg=pygame.Color(*theme.AMBER))
        else:
            g.put(10, left_col, "РОБОТ ГОВОРИТ:", fg=pygame.Color(*theme.GREEN))
            
        # СКРЫВАЕМ требуемую букву во время ROBOT_THINKING (спойлер)
        # Буква показывается только после завершения загрузки робота
        # Показываем ТОЛЬКО в фазах, где игрок реально должен видеть букву
        if phase in ("PLAYER_INPUT", "ROBOT_ANSWERED", "HINT_USED", "INPUT_ERROR"):
            if state.required_letter:
                g.put(11, left_col, f"ТРЕБУЕМАЯ БУКВА:    [{state.required_letter.upper()}]", fg=pygame.Color(*theme.GREEN))
            else:
                g.put(11, left_col, "ТРЕБУЕМАЯ БУКВА:", fg=pygame.Color(*theme.GREEN))
            
        msg = state.message or ""
        # P1 FIX: когда активен блок подсказки ИЛИ есть last_error, НЕ дублируем город из state.message
        # (город уже показан в hint_block ниже ИЛИ в ошибке)
        if msg and not controller.last_error and not getattr(controller, 'hint_block_active', False):
            g.put(15, left_col, f"СООБЩЕНИЕ: {msg}", fg=pygame.Color(*theme.AMBER))
            
        if phase == "PLAYER_INPUT":
            cursor = "_" if self._cursor_visible() else " "
            input_text = controller.input_text
            full_line = f"ВАШ ХОД: > {input_text}{cursor}"
            input_row = 17 if controller.last_error else 16
            g.put(input_row, left_col, full_line[:cols - 4], fg=pygame.Color(*theme.GREEN))
            
        if getattr(controller, 'hint_block_active', False):
            hint_city = controller.hint_block_city
            hint_rem = controller.hint_block_remaining
            g.put(17, left_col, " ★ ПОДСКАЗКА АКТИВНА", fg=pygame.Color(*theme.AMBER))
            g.put(18, left_col, f"   попробуйте город:   {hint_city}", fg=pygame.Color(*theme.GREEN))
            g.put(19, left_col, f"   осталось подсказок: {hint_rem}", fg=pygame.Color(*theme.GREEN))

        # Правая колонка: Журнал
        g.put(19, right_col, "СИСТЕМНЫЙ ЖУРНАЛ:", fg=pygame.Color(*theme.GREEN))
        log_rows = controller.log_rows
        for i, log_entry in enumerate(log_rows[-6:]):
            if 20 + i < self._rows - 4:
                g.put(20 + i, right_col, log_entry[:cols - right_col - 2], fg=pygame.Color(*theme.GREEN_DIM))

        # --- Footer ---
        y_footer = self._rows - 2
        g.hline_single(y_footer - 1, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        
        if phase == "PLAYER_INPUT":
            hotkeys = [
                "[ENTER] ОТПРАВИТЬ",
                f"[TAB] ПОДСКАЗКА({state.hints_remaining})",
                "[1] ОБВИНИТЬ",
                "[ESC] МЕНЮ",
            ]
        elif phase == "ROBOT_THINKING":
            hotkeys = [
                "> РОБОТ АНАЛИЗИРУЕТ...",
                "[ESC] МЕНЮ",
            ]
        elif phase == "ROBOT_ANSWERED":
            hotkeys = [
                "[ENTER] ПРИНЯТЬ",
                "[Q] ОБВИНИТЬ",
                "[ESC] МЕНЮ",
            ]
        else:
            hotkeys = ["[ESC] МЕНЮ"]
            
        self._write_hotkeys(g, y_footer, hotkeys, active=True)

    # ------------------------------------------------------------------ #
    # JOURNAL экран (Журнал смен)
    # ------------------------------------------------------------------ #

    def _draw_journal_screen(self, state, controller) -> None:
        """Рисует экран журнала смен: двухколоночный layout."""
        from datetime import datetime
        g = self._grid
        theme = self._theme
        cols = self._cols

        y = 0
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1
        g.put(y, 1, f"БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ            v{VERSION} [OK]",
              fg=pygame.Color(*theme.GREEN))
        y += 1
        g.hline_double(y, 0, cols, fg=pygame.Color(*theme.GREEN))
        y += 1

        g.put(y, 1, "ЖУРНАЛ СМЕН (АРХИВ)", fg=pygame.Color(*theme.GREEN))
        y += 2

        left_col = 1
        right_col = 64

        # Получаем слоты из контроллера
        slots = getattr(controller, 'journal_slots', [])
        selected_idx = getattr(controller, 'journal_selected_index', 0)

        if not slots:
            g.put(y, left_col, "  АРХИВ ПУСТ", fg=pygame.Color(*theme.GREEN_DIM))
        else:
            for i, slot in enumerate(slots):
                case_no = slot.get("case_no", i + 1)
                level = slot.get("level", 0)
                turn = slot.get("turn", 0)
                saved_at_str = slot.get("saved_at", "")
                
                # Форматируем дату
                try:
                    dt = datetime.fromisoformat(saved_at_str)
                    date_str = dt.strftime("%d.%m.%Y %H:%M")
                except (ValueError, TypeError):
                    date_str = "н/д"
                
                line = f"ДЕЛО №{case_no:04d}/А   УР.{level:02d}  ХОД {turn:02d}  {date_str}"
                
                if i == selected_idx:
                    g.put(y, left_col, f"> {line}", fg=pygame.Color(*theme.GREEN))
                else:
                    g.put(y, left_col, f"  {line}", fg=pygame.Color(*theme.GREEN_DIM))
                y += 1

        # Правая колонка: Голова робота
        g.put(6, right_col, "ROBOT: NEUTRAL", fg=pygame.Color(*theme.AMBER))
        head_styled = controller.head.compose_styled()
        for i, segments in enumerate(head_styled):
            if 7 + i < self._rows - 4:
                g.put_styled(7 + i, right_col, segments)

        # Правая колонка: Системный журнал
        g.put(19, right_col, "СИСТЕМНЫЙ ЖУРНАЛ:", fg=pygame.Color(*theme.GREEN))
        log_rows = controller.log_rows
        for i, log_entry in enumerate(log_rows[-6:]):
            if 20 + i < self._rows - 4:
                g.put(20 + i, right_col, log_entry[:cols - right_col - 2], fg=pygame.Color(*theme.GREEN_DIM))

        # Footer
        y_footer = self._rows - 2
        g.hline_single(y_footer - 1, 0, cols, fg=pygame.Color(*theme.GREEN_DARK))
        hotkeys = [
            "[↑↓] ВЫБОР",
            "[ENTER] ЗАГРУЗИТЬ",
            "[DEL] УДАЛИТЬ",
            "[ESC] МЕНЮ",
        ]
        self._write_hotkeys(g, y_footer, hotkeys, active=True)

    # ------------------------------------------------------------------ #
    # CONFIRM_ACCUSATION overlay (УДАЛЁН в новой механике)
    # ------------------------------------------------------------------ #

    def _draw_exit_confirmation(self, surface: pygame.Surface) -> None:
        """Рисует центрированный оверлей подтверждения выхода."""
        theme = self._theme
        g = self._grid
        
        # 1. Затемнение всего экрана
        overlay = pygame.Surface((surface.get_width(), surface.get_height()), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        surface.blit(overlay, (0, 0))
        
        # 2. Текст панели
        panel_lines = [
            "ВЕРНУТЬСЯ В МЕНЮ?",
            "",
            "[ENTER] ДА    [ESC] НЕТ"
        ]
        
        # 3. Вычислить размер панели в клетках
        max_line_len = max(len(line) for line in panel_lines)
        panel_width_cells = max_line_len + 4  # +2 пробела с каждой стороны
        panel_height_cells = len(panel_lines) + 2  # +2 для рамки
        
        # 4. Центрировать по горизонтали и вертикали на ВЕСЬ экран
        start_col = (self._cols - panel_width_cells) // 2
        start_row = (self._rows - panel_height_cells) // 2
        
        # 5. Нарисовать рамку панели
        frame_top = "╔" + "═" * (panel_width_cells - 2) + "╗"
        g.put(start_row, start_col, frame_top, fg=theme.GREEN)
        
        frame_bottom = "╚" + "═" * (panel_width_cells - 2) + "╝"
        g.put(start_row + panel_height_cells - 1, start_col, frame_bottom, fg=theme.GREEN)
        
        # 6. Нарисовать каждую строку текста по центру внутри панели
        for i, line in enumerate(panel_lines):
            padding = (panel_width_cells - 2 - len(line)) // 2
            centered_line = " " * padding + line + " " * (panel_width_cells - 2 - len(line) - padding)
            g.put(start_row + 1 + i, start_col, f"║{centered_line}║", fg=theme.GREEN)
        
        # Перерисовываем сетку поверх оверлея
        default_font = self._fonts.get_default_font()
        g.render(
            surface,
            default_font,
            self._theme.MARGIN_X,
            self._theme.MARGIN_Y,
            self._glyph_cache,
        )

    def _draw_save_on_exit_modal(self, surface: pygame.Surface) -> None:
        """Рисует центрированный оверлей 'СОХРАНИТЬ СМЕНУ В АРХИВ?'"""
        theme = self._theme
        g = self._grid
        
        # 1. Затемнение всего экрана
        overlay = pygame.Surface((surface.get_width(), surface.get_height()), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        surface.blit(overlay, (0, 0))
        
        # 2. Текст панели
        panel_lines = [
            "СОХРАНИТЬ СМЕНУ В АРХИВ?",
            "",
            "[ENTER] ДА   [ESC] НЕТ"
        ]
        
        # 3. Вычислить размер панели в клетках
        max_line_len = max(len(line) for line in panel_lines)
        panel_width_cells = max_line_len + 4
        panel_height_cells = len(panel_lines) + 2
        
        # 4. Центрировать
        start_col = (self._cols - panel_width_cells) // 2
        start_row = (self._rows - panel_height_cells) // 2
        
        # 5. Рамка
        frame_top = "╔" + "═" * (panel_width_cells - 2) + "╗"
        g.put(start_row, start_col, frame_top, fg=theme.GREEN)
        
        frame_bottom = "╚" + "═" * (panel_width_cells - 2) + "╝"
        g.put(start_row + panel_height_cells - 1, start_col, frame_bottom, fg=theme.GREEN)
        
        # 6. Текст
        for i, line in enumerate(panel_lines):
            padding = (panel_width_cells - 2 - len(line)) // 2
            centered_line = " " * padding + line + " " * (panel_width_cells - 2 - len(line) - padding)
            g.put(start_row + 1 + i, start_col, f"║{centered_line}║", fg=theme.GREEN)
        
        # Перерисовываем сетку
        default_font = self._fonts.get_default_font()
        g.render(
            surface,
            default_font,
            self._theme.MARGIN_X,
            self._theme.MARGIN_Y,
            self._glyph_cache,
        )

    def _draw_reset_settings_modal(self, surface: pygame.Surface) -> None:
        """Рисует центрированный оверлей 'СБРОСИТЬ ВСЕ НАСТРОЙКИ?'"""
        theme = self._theme
        g = self._grid
        
        # 1. Затемнение
        overlay = pygame.Surface((surface.get_width(), surface.get_height()), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        surface.blit(overlay, (0, 0))
        
        # 2. Текст
        panel_lines = [
            "СБРОСИТЬ ВСЕ НАСТРОЙКИ",
            "ДО ЗАВОДСКИХ?",
            "",
            "[ENTER] ДА   [ESC] НЕТ"
        ]
        
        max_line_len = max(len(line) for line in panel_lines)
        panel_width_cells = max_line_len + 4
        panel_height_cells = len(panel_lines) + 2
        
        start_col = (self._cols - panel_width_cells) // 2
        start_row = (self._rows - panel_height_cells) // 2
        
        # Рамка
        frame_top = "╔" + "═" * (panel_width_cells - 2) + "╗"
        g.put(start_row, start_col, frame_top, fg=theme.GREEN)
        frame_bottom = "╚" + "═" * (panel_width_cells - 2) + "╝"
        g.put(start_row + panel_height_cells - 1, start_col, frame_bottom, fg=theme.GREEN)
        
        for i, line in enumerate(panel_lines):
            padding = (panel_width_cells - 2 - len(line)) // 2
            centered_line = " " * padding + line + " " * (panel_width_cells - 2 - len(line) - padding)
            g.put(start_row + 1 + i, start_col, f"║{centered_line}║", fg=theme.GREEN)
        
        default_font = self._fonts.get_default_font()
        g.render(
            surface,
            default_font,
            self._theme.MARGIN_X,
            self._theme.MARGIN_Y,
            self._glyph_cache,
        )

    def _draw_delete_slot_modal(self, surface: pygame.Surface) -> None:
        """Рисует оверлей 'УДАЛИТЬ?' для слота."""
        theme = self._theme
        g = self._grid
        
        overlay = pygame.Surface((surface.get_width(), surface.get_height()), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        surface.blit(overlay, (0, 0))
        
        panel_lines = [
            "УДАЛИТЬ СЛОТ?",
            "",
            "[ENTER] ДА   [ESC] НЕТ"
        ]
        
        max_line_len = max(len(line) for line in panel_lines)
        panel_width_cells = max_line_len + 4
        panel_height_cells = len(panel_lines) + 2
        
        start_col = (self._cols - panel_width_cells) // 2
        start_row = (self._rows - panel_height_cells) // 2
        
        frame_top = "╔" + "═" * (panel_width_cells - 2) + "╗"
        g.put(start_row, start_col, frame_top, fg=theme.GREEN)
        frame_bottom = "╚" + "═" * (panel_width_cells - 2) + "╝"
        g.put(start_row + panel_height_cells - 1, start_col, frame_bottom, fg=theme.GREEN)
        
        for i, line in enumerate(panel_lines):
            padding = (panel_width_cells - 2 - len(line)) // 2
            centered_line = " " * padding + line + " " * (panel_width_cells - 2 - len(line) - padding)
            g.put(start_row + 1 + i, start_col, f"║{centered_line}║", fg=theme.GREEN)
        
        default_font = self._fonts.get_default_font()
        g.render(
            surface,
            default_font,
            self._theme.MARGIN_X,
            self._theme.MARGIN_Y,
            self._glyph_cache,
        )

    # ------------------------------------------------------------------ #
    # End-screen
    # ------------------------------------------------------------------ #

    def _draw_end_screen(self, state, controller=None) -> None:
        """Рисует end-screen: ЕДИНСТВЕННОЕ содержимое кадра."""
        g = self._grid
        theme = self._theme

        if controller and hasattr(controller, 'last_error'):
            controller.last_error = None

        g.frame(0, 0, self._rows, self._cols,
                fg=pygame.Color(*theme.GREEN_DARK))

        phase = state.phase

        if phase == "LEVEL_WON":
            self._draw_level_won(state, controller)
        elif phase == "LEVEL_LOST":
            self._draw_level_lost(state, controller)
        elif phase == "GAME_FINISHED":
            self._draw_game_finished(state, controller)
        else:
            return

    def _draw_level_won(self, state, controller=None) -> None:
        """Рисует LEVEL_WON экран с полной статистикой."""
        from .lore import LEVEL_WON_PHRASES
        g = self._grid
        theme = self._theme
        cols = self._cols

        # P1 FIX: начинаем с y=1 (внутри рамки), не перезаписываем верхнюю ═
        y = 1
        g.put(y, 1,
              f"УРОВЕНЬ {state.level:02d}/10   "
              f"ХОД {state.moves_used}/{state.target_moves}   "
              f"СТАТУС: ЗАВЕРШЁН",
              fg=pygame.Color(*theme.GREEN))
        y += 1

        g.put(y, 63, "ROBOT: SLEEPING", fg=pygame.Color(*theme.AMBER))
        y += 1
        head_styled = None
        if controller and hasattr(controller, 'head'):
            controller.head.set_emotion("sleeping")
            head_styled = controller.head.compose_styled()
        if head_styled:
            for head_row in head_styled:
                if y < self._rows - 4:
                    g.put_styled(y, 63, head_row)
                    y += 1
            y += 1

        # B2: лор-фраза вместо скучного "СМЕНА ЗАКРЫТА"
        lore_phrase = LEVEL_WON_PHRASES.get(state.level, LEVEL_WON_PHRASES[1])
        g.put(y, 1, lore_phrase[:cols - 2],
              fg=pygame.Color(*theme.GREEN))
        y += 1

        # P1 FIX: hline от 1 до cols-2, не залезаем на внешнюю рамку
        g.hline_single(y, 1, cols - 2, fg=pygame.Color(*theme.GREEN_DARK))
        y += 1

        hints_display = self._hints_used_display(state)
        stats_lines = [
            f"ходов:                  {state.moves_used}/{state.target_moves}",
            f"жизни инспектора:       [{self._lives_str(state.player_lives, 3)}]",
            f"жизни робота:           [{self._lives_str(state.robot_lives, 3)}]",
            f"подсказок использовано:  {hints_display}",
            f"рейтинг:                {self._rating_stars(state.player_lives)}",
        ]

        for line in stats_lines:
            if y < self._rows - 4:
                g.put(y, 1, line, fg=pygame.Color(*theme.GREEN))
                y += 1

        # P1 FIX: футер в self._rows - 2 (над нижней рамкой), без пустых строк
        g.put(self._rows - 2, 1, "[ENTER] СЛЕДУЮЩИЙ УРОВЕНЬ        [ESC] МЕНЮ",
              fg=pygame.Color(*theme.GREEN))

    def _hints_used_display(self, state) -> str:
        hints_per_level = state.level
        used = hints_per_level - state.hints_remaining
        return f"{used}/{hints_per_level}"

    def _rating_stars(self, player_lives: int) -> str:
        if player_lives >= 3:
            return "***"
        if player_lives == 2:
            return "**"
        if player_lives == 1:
            return "*"
        return ""

    def _draw_level_lost(self, state, controller=None) -> None:
        """Рисует LEVEL_LOST экран."""
        g = self._grid
        theme = self._theme
        cols = self._cols

        # P1 FIX: начинаем с y=1 (внутри рамки), не перезаписываем верхнюю ═
        y = 1
        g.put(y, 1, "ИНСПЕКТОР: 0 ЖИЗНЕЙ.",
              fg=pygame.Color(*theme.RED))
        y += 1

        g.put(y, 63, "ROBOT: GLITCH", fg=pygame.Color(*theme.RED))
        y += 1
        head_styled = None
        if controller and hasattr(controller, 'head'):
            controller.head.set_emotion("glitch")
            head_styled = controller.head.compose_styled()
        if head_styled:
            for head_row in head_styled:
                if y < self._rows - 4:
                    g.put_styled(y, 63, head_row)
                    y += 1
            y += 1

        # P1 FIX: hline от 1 до cols-2, не залезаем на внешнюю рамку
        g.hline_single(y, 1, cols - 2, fg=pygame.Color(*theme.GREEN_DARK))
        y += 1

        reason = self._get_lost_reason(controller)
        # P1 FIX: УБРАН дубль "ИНСПЕКТОР: 0 ЖИЗНЕЙ." — причина вместо него
        g.put(y, 1, f"причина: {reason}", fg=pygame.Color(*theme.GREEN_DIM))
        y += 1

        # P1 FIX: hline от 1 до cols-2, не залезаем на внешнюю рамку
        g.hline_single(y, 1, cols - 2, fg=pygame.Color(*theme.GREEN_DARK))
        y += 1

        g.put(y, 1, f"контрольная точка: ПОВТОР УРОВНЯ {state.level:02d}",
              fg=pygame.Color(*theme.GREEN))
        y += 1
        # P1 FIX: футер в self._rows - 2 (над нижней рамкой), без пустых строк
        g.put(self._rows - 2, 1, "[ENTER] ПОВТОРИТЬ УРОВЕНЬ        [ESC] МЕНЮ",
              fg=pygame.Color(*theme.GREEN))

    def _get_lost_reason(self, controller) -> str:
        """Возвращает конкретную причину поражения из событий."""
        if controller and hasattr(controller, 'last_events_trace'):
            trace = controller.last_events_trace[-5:]
            for name in reversed(trace):
                if "WrongAccusation" in name:
                    return "ОБВИНЕНИЕ НЕ ПОДТВЕРДИЛОСЬ"
                if "LieMissed" in name:
                    return "ЛОЖЬ НЕ РАСКРЫТА"
                if "RobotLostLife" in name:
                    return "ПОТЕРЯНА ЖИЗНЬ ИНСПЕКТОРА"
        return "ИГРОК ПОРАЖЁН"

    def _draw_game_finished(self, state, controller=None) -> None:
        """Рисует GAME_FINISHED экран с финальным твистом."""
        from .lore import FINAL_TWIST
        
        g = self._grid
        theme = self._theme
        cols = self._cols

        stats = {}
        if controller and hasattr(controller, 'stats'):
            stats = controller.stats

        false_acc = stats.get('false_accusations', 0)
        hints_used = stats.get('hints_used', 0)
        robots_exposed = stats.get('robots_exposed', 0)
        
        twist_text = FINAL_TWIST.format(
            robot_caught=robots_exposed,
            wrong_accusations=false_acc
        )

        # P1 FIX: начинаем с y=1 (внутри рамки), не перезаписываем верхнюю ═
        y = 1
        
        # Рисуем твист по центру
        lines = twist_text.strip().split('\n')
        for line in lines:
            if y < self._rows - 2:
                g.put(y, 1, line, fg=pygame.Color(*theme.GREEN))
                y += 1

        # P1 FIX: добавляем футер с хоткеями (привязан к y, не к self._rows - 2)
        if y < self._rows - 3:
            g.put(y + 1, 1, "[ENTER] НОВАЯ СМЕНА        [ESC] ВЫХОД",
                  fg=pygame.Color(*theme.GREEN))

    def _compute_rank(self, false_accusations: int, hints_used: int) -> str:
        if false_accusations == 0 and hints_used == 0:
            return "ИНСПЕКТОР 1-ГО КЛАССА"
        if false_accusations == 0:
            return "СТАРШИЙ ИНСПЕКТОР ТОПОНИМИКИ"
        return "ИНСПЕКТОР ТОПОНИМИКИ"

    # ------------------------------------------------------------------ #
    # Утилиты
    # ------------------------------------------------------------------ #

    def _draw_footer_hotkeys(self, g: TTYTextGrid, phase: str, state,
                              controller) -> None:
        """Рисует строку хоткеев в футере (над рамкой)."""
        y = self._rows - 2

        if phase == "PLAYER_INPUT":
            hotkeys = [
                "[ENTER] ОТПРАВИТЬ",
                f"[TAB] ПОДСКАЗКА({state.hints_remaining})",
                "[1] ОБВИНИТЬ",
                "[ESC] МЕНЮ",
            ]
            self._write_hotkeys(g, y, hotkeys, active=True)
        elif phase == "ROBOT_ANSWERED":
            hotkeys = [
                "[ENTER] ПРИНЯТЬ",
                "[Q] ОБВИНИТЬ",
                "[ESC] МЕНЮ",
            ]
            self._write_hotkeys(g, y, hotkeys, active=True)
        else:
            hotkeys = ["[ESC] МЕНЮ"]
            self._write_hotkeys(g, y, hotkeys, active=True)

    @staticmethod
    def _write_hotkeys(g: TTYTextGrid, row: int, hotkeys: list[str],
                       active: bool = False, active_only_first: bool = False) -> None:
        """Записывает хоткеи."""
        theme = Theme
        if active:
            g.put(row, 1, "     ".join(hotkeys)[:g.cols - 2],
                  fg=pygame.Color(*theme.GREEN))
        else:
            g.put(row, 1, "     ".join(hotkeys)[:g.cols - 2],
                  fg=pygame.Color(*theme.GREEN_DIM))

    @staticmethod
    def _lives_str(count: int, max_count: int) -> str:
        return "#" * count + "-" * max(max_count - count, 0)

    @staticmethod
    def _hints_bar(hints_per_level: int, hints_remaining: int) -> str:
        used = hints_per_level - hints_remaining
        return "*" * hints_remaining + "-" * used

    @staticmethod
    def _msg_color(msg_type: str | None) -> tuple[int, int, int]:
        if msg_type == "error":
            return (255, 50, 50)
        if msg_type == "success":
            return (50, 255, 50)
        return (255, 200, 0)

    @staticmethod
    def _cursor_visible() -> bool:
        return True
