"""
Терминальный ввод: ввод города с мигающим курсором, поддержка русского текста.

TerminalInput работает в паре с pygame_crt.py:
- TerminalInput.__call__ заполняет input_event и ждёт
- pygame_crt.py обрабатывает pygame-события и возвращает результат
"""

import pygame


class TerminalInput:
    """Адаптер ввода для Pygame-режима.

    Работает с pygame_crt.py через input_event.
    TerminalInput.__call__ заполняет input_event и блокируется.
    pygame_crt.py обрабатывает pygame-события и возвращает результат.
    """

    def __init__(self, screen, sound_manager=None):
        self.screen = screen
        self.sound_manager = sound_manager
        self._input_event = None

    def set_input_event(self, input_event):
        """Установить event-объект от pygame_crt.py."""
        self._input_event = input_event

    def __call__(self, prompt: str) -> str:
        """Вызывается game.py для получения ввода.

        Устанавливает prompt в input_event и ждёт результата.
        """
        ie = self._input_event
        if ie is None:
            # Fallback для тестов
            return prompt

        ie.prompt = prompt
        ie.text = ""
        ie.waiting = True
        ie.enter = False
        ie.escape = False

        # Ждём пока pygame_crt нажмёт Enter/Escape
        ie.event.wait()

        if ie.escape:
            ie.waiting = False
            return ""
        if ie.enter:
            ie.waiting = False
            return ie.result

        ie.waiting = False
        return ie.result
