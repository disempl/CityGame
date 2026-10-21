"""
Терминальный ввод: ввод города с мигающим курсором, поддержка русского текста.

TerminalInput обрабатывает ввод через pygame-события.
process_events(events) принимает список событий и обрабатывает клавиатуру.
__call__ заполняет буфер и ждёт threading.Event.
pygame_crt.py:
1. Вызывает __call__(prompt) — TerminalInput устанавливает _waiting
2. Вызывает process_events(events) — обрабатывает pygame события
3. Когда Enter нажат — устанавливает result и event.set()
4. __call__ разблокируется и возвращает result
"""

import threading

import pygame


class TerminalInput:
    """Адаптер ввода для Pygame-режима.

    pygame_crt.py передаёт pygame-события в process_events(),
    который обрабатывает клавиатуру и устанавливает результат.
    """

    def __init__(self, screen, sound_manager=None):
        self.screen = screen
        self.sound_manager = sound_manager
        self._prompt = ""
        self._text = ""
        self._result = ""
        self._waiting = False
        self._event = threading.Event()

    def set_prompt(self, prompt: str):
        """Установить промпт для ввода и переключиться в режим ожидания."""
        self._prompt = prompt
        self._text = ""
        self._result = ""
        self._waiting = True
        self._event.clear()

    def process_events(self, events):
        """Обработать pygame события. Возвращает True если ввод завершён."""
        if not self._waiting:
            return False

        for event in events:
            if event.type == pygame.QUIT:
                self._waiting = False
                self._event.set()
                return True

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    if self.sound_manager:
                        self.sound_manager.play_confirm()
                    self._result = self._text.strip()
                    self._waiting = False
                    self._event.set()
                    return True
                elif event.key == pygame.K_BACKSPACE:
                    if self._text:
                        self._text = self._text[:-1]
                        if self.sound_manager:
                            self.sound_manager.play_key_delete()
                elif event.key == pygame.K_ESCAPE:
                    self._result = ""
                    self._waiting = False
                    self._event.set()
                    return True
                elif event.unicode and len(event.unicode) == 1:
                    self._text += event.unicode
                    if self.sound_manager:
                        self.sound_manager.play_key_press()

        return False

    def __call__(self, prompt: str) -> str:
        """Вызывается game.py для получения ввода."""
        self.set_prompt(prompt)
        # Ждём пока pygame_crt обработает события
        self._event.wait()
        return self._result

    def is_waiting(self):
        """Проверяем, ждём ли мы ввод."""
        return self._waiting
