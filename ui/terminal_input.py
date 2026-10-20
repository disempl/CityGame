"""
Терминальный ввод: ввод города с мигающим курсором, поддержка русского текста.
"""

import pygame
from ui.theme import WINDOW_WIDTH, WINDOW_HEIGHT, PHOSPHOR_GREEN, PHOSPHOR_DIM, get_font


class TerminalInput:
    """Адаптер ввода для Pygame-режима.

    Обрабатывает:
    - Ввод текста города (с мигающим курсором)
    - Меню выбора (стрелки + Enter)
    - Подтверждение (Да/Нет)
    - Ожидание Enter
    """

    def __init__(self, screen: pygame.Surface, sound_manager=None):
        self.screen = screen
        self.sound_manager = sound_manager
        self.font = get_font(22)
        self.cursor_visible = True
        self.cursor_timer = 0
        self.cursor_interval = 520  # мс

    def __call__(self, prompt: str) -> str:
        """Вызывается game.py для получения ввода.

        Анализирует prompt и вызывает нужный метод ввода.
        """
        prompt_lower = prompt.lower()

        # Определение режима ввода
        if "обвин" in prompt_lower or "подтверд" in prompt_lower:
            return self._read_confirm(prompt)
        elif "принять" in prompt_lower or "обвинить" in prompt_lower:
            return self._read_menu(prompt)
        elif "ожидание нажатия" in prompt_lower or "нажмите" in prompt_lower:
            return self._read_enter(prompt)
        elif "введите" in prompt_lower or "город" in prompt_lower or "букв" in prompt_lower:
            return self._read_text_line(prompt)
        else:
            # По умолчанию — текстовый ввод
            return self._read_text_line(prompt)

    def _read_text_line(self, prompt: str) -> str:
        """Ввод текстовой строки (города) с мигающим курсором."""
        text = ""
        running = True

        while running:
            # Обработка событий
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return ""

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        # Отправить текст
                        running = False
                    elif event.key == pygame.K_BACKSPACE:
                        if text:
                            text = text[:-1]
                            if self.sound_manager:
                                self.sound_manager.play_key_delete()
                    elif event.key == pygame.K_ESCAPE:
                        # Esc — отмена, пустой ввод
                        return ""
                    elif event.key == pygame.K_SPACE:
                        text += " "
                        if self.sound_manager:
                            self.sound_manager.play_key_press()
                    elif event.unicode and len(event.unicode) == 1:
                        # Символ — только печатные
                        text += event.unicode
                        if self.sound_manager:
                            self.sound_manager.play_key_press()

            # Отрисовка
            self.screen.fill((5, 5, 5))

            # Prompt + текст + курсор
            cursor = "_" if self.cursor_visible else " "
            display = prompt + " " + text + cursor

            surf = self.font.render(display, True, PHOSPHOR_GREEN)
            x = WINDOW_WIDTH // 2 - surf.get_width() // 2
            y = WINDOW_HEIGHT - 80
            self.screen.blit(surf, (x, y))

            # Мигание курсора
            self.cursor_timer += 16.67  # ~60fps
            if self.cursor_timer >= self.cursor_interval:
                self.cursor_timer = 0
                self.cursor_visible = not self.cursor_visible

            pygame.display.flip()

        return text.strip()

    def _read_menu(self, prompt: str) -> str:
        """Текстовое меню: 1 -- принять / 2 -- обвинить."""
        selected = 0  # 0 = первое действие, 1 = второе
        running = True
        result = ""

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return ""

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_UP or event.key == pygame.K_LEFT:
                        selected = max(0, selected - 1)
                        if self.sound_manager:
                            self.sound_manager.play_ui_blip()
                    elif event.key == pygame.K_DOWN or event.key == pygame.K_RIGHT:
                        selected = min(1, selected + 1)
                        if self.sound_manager:
                            self.sound_manager.play_ui_blip()
                    elif event.key == pygame.K_RETURN:
                        # Выбранный результат
                        result = "1" if selected == 0 else "2"
                        if self.sound_manager:
                            self.sound_manager.play_confirm()
                        running = False
                    elif event.key == pygame.K_ESCAPE:
                        return ""
                    elif event.unicode in ("1", "2"):
                        result = event.unicode
                        if self.sound_manager:
                            self.sound_manager.play_confirm()
                        running = False

            # Отрисовка
            self._draw_menu(prompt, selected)
            pygame.display.flip()

        return result

    def _draw_menu(self, prompt: str, selected_index: int):
        """Отрисовать текстовое меню."""
        self.screen.fill((5, 5, 5))

        lines = prompt.split("\n") if "\n" in prompt else [prompt]

        y = WINDOW_HEIGHT - 140
        for line in lines:
            surf = self.font.render(line, True, PHOSPHOR_DIM)
            x = WINDOW_WIDTH // 2 - surf.get_width() // 2
            self.screen.blit(surf, (x, y))
            y += 28

        # Опции меню
        options = ["ПРИНЯТЬ (1)", "ОБВИНИТЬ РОБОТА (2)"]
        for i, option in enumerate(options):
            if i == selected_index:
                color = (5, 5, 5)  # SELECTED_TEXT
                prefix = "> "
            else:
                color = PHOSPHOR_DIM
                prefix = "  "

            opt_text = prefix + option
            surf = self.font.render(opt_text, True, color)
            x = WINDOW_WIDTH // 2 - surf.get_width() // 2
            self.screen.blit(surf, (x, y + i * 30))

    def _read_confirm(self, prompt: str) -> str:
        """Режим подтверждения: ДА / НЕТ. По умолчанию — НЕТ."""
        selected = 1  # 0 = ДА, 1 = НЕТ (по умолчанию НЕТ)
        running = True
        result = "no"

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return "no"

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_UP or event.key == pygame.K_LEFT:
                        selected = max(0, selected - 1)
                        if self.sound_manager:
                            self.sound_manager.play_ui_blip()
                    elif event.key == pygame.K_DOWN or event.key == pygame.K_RIGHT:
                        selected = min(1, selected + 1)
                        if self.sound_manager:
                            self.sound_manager.play_ui_blip()
                    elif event.key == pygame.K_RETURN:
                        result = "yes" if selected == 0 else "no"
                        if self.sound_manager:
                            self.sound_manager.play_confirm()
                        running = False
                    elif event.key == pygame.K_ESCAPE:
                        return "no"

            # Отрисовка
            self.screen.fill((5, 5, 5))

            # Заголовок
            title_surf = get_font(36).render(prompt, True, (255, 180, 0))
            tx = WINDOW_WIDTH // 2 - title_surf.get_width() // 2
            self.screen.blit(title_surf, (tx, WINDOW_HEIGHT // 2 - 60))

            # Опции
            options = ["ДА", "НЕТ"]
            for i, opt in enumerate(options):
                if i == selected:
                    color = (5, 5, 5)
                    prefix = "> "
                else:
                    color = PHOSPHOR_DIM
                    prefix = "  "

                opt_text = prefix + opt
                surf = self.font.render(opt_text, True, color)
                ox = WINDOW_WIDTH // 2 - surf.get_width() // 2
                self.screen.blit(surf, (ox, WINDOW_HEIGHT // 2 + 10 + i * 35))

            pygame.display.flip()

        return result

    def _read_enter(self, prompt: str):
        """Ожидание нажатия Enter."""
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return ""
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        if self.sound_manager:
                            self.sound_manager.play_confirm()
                        return ""

            # Отрисовка подсказки
            self.screen.fill((5, 5, 5))
            surf = self.font.render(prompt, True, PHOSPHOR_DIM)
            x = WINDOW_WIDTH // 2 - surf.get_width() // 2
            y = WINDOW_HEIGHT // 2
            self.screen.blit(surf, (x, y))
            pygame.display.flip()
