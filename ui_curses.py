"""Экранный терминальный интерфейс игры на стандартном модуле curses.

Модуль ТОЛЬКО отображает состояние (UiState) и передаёт ввод игрока.
Игровая логика в game.py остаётся прежней; здесь печатается экран
с верхней, центральной и нижней панелями, который перерисовывается
после каждого действия вместо бесконечного вывода истории.

Запуск: python main.py --curses  (или python main.py -c)
"""

import curses
from typing import TYPE_CHECKING

from ui_state import UiState

if TYPE_CHECKING:
    from game import Game

# Минимальный размер окна, при котором интерфейс корректно работает
MIN_COLS = 40
MIN_ROWS = 14

def _try_enable_colors(stdscr: "curses._Windows") -> bool:
    """Включить цвета, если терминал их поддерживает."""
    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()
        return True
    return False


def build_color_pairs(stdscr: "curses._Windows") -> dict[str, int]:
    """Собрать цветовые пары. Если цветов нет — все ссылки на пару 0 (по умолчанию)."""
    pairs: dict[str, int] = {k: 0 for k in ("green", "yellow", "red", "cyan", "bold")}
    if not curses.has_colors():
        return pairs
    curses.init_pair(1, curses.COLOR_GREEN, -1)
    curses.init_pair(2, curses.COLOR_YELLOW, -1)
    curses.init_pair(3, curses.COLOR_RED, -1)
    curses.init_pair(4, curses.COLOR_CYAN, -1)
    pairs["green"] = curses.color_pair(1)
    pairs["yellow"] = curses.color_pair(2)
    pairs["red"] = curses.color_pair(3)
    pairs["cyan"] = curses.color_pair(4)
    pairs["bold"] = curses.A_BOLD
    return pairs


def lives_bar(current: int, maximum: int, filled: str, empty: str) -> str:
    """Визуальная шкала жизней: заполненные и пустые ячейки.

    Символы передаются извне, чтобы можно было использовать ASCII-вариант
    (# и .), если юникод (♥ / ⚙) плохо отображается в терминале.
    """
    current = max(0, min(current, maximum))
    return " ".join(filled if i < current else empty for i in range(maximum))


def lives_color(lives: int) -> str:
    """Цвет по остатку жизней: много — зелёный, 2 — жёлтый, 1 — красный."""
    if lives >= 3:
        return "green"
    if lives == 2:
        return "yellow"
    return "red"


def wrap_text(text: str, width: int) -> list[str]:
    """Разбить текст на строки длиной не больше width (для узких окон)."""
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines


class CursesUI:
    """Экранный интерфейс: рендерит UiState и собирает ввод игрока."""

    def __init__(self, stdscr: "curses._Windows", unicode_lives: bool = True) -> None:
        self.stdscr = stdscr
        self.colors = build_color_pairs(stdscr)
        # Символы жизней; при unicode_lives=False — ASCII-заменитель
        if unicode_lives:
            self.player_full, self.player_empty = "♥", "·"
            self.robot_full, self.robot_empty = "⚙", "·"
        else:
            self.player_full, self.player_empty = "#", "."
            self.robot_full, self.robot_empty = "@", "."

    # ---------- Утилиты отрисовки ----------

    def _safe_addstr(self, y: int, x: int, text: str, attr: int = 0) -> None:
        """addstr без падений: обрезка по краям экрана и защита от не-ASCII."""
        max_y, max_x = self.stdscr.getmaxyx()
        if y < 0 or y >= max_y or x >= max_x:
            return
        # В некоторых локалях curses не принимает кириллицу в wide-символах;
        # кодируем с заменой, чтобы не ловить UnicodeEncodeError
        safe = text.encode("utf-8", errors="replace").decode("utf-8", errors="replace")
        try:
            self.stdscr.addnstr(y, x, safe, max_x - 1 - x, attr)
        except curses.error:
            pass  # выход за границы или переполнение строки — просто игнорируем

    def _box(self, top: int, left: int, bottom: int, right: int, title: str = "") -> None:
        """Нарисовать рамку панели (псевдо-ретро стиль: одинарные линии)."""
        max_y, max_x = self.stdscr.getmaxyx()
        bottom = min(bottom, max_y - 1)
        right = min(right, max_x - 1)
        if bottom <= top or right <= left:
            return
        attr = self.colors["cyan"]
        self._safe_addstr(top, left, "┌" + "─" * (right - left - 1) + "┐", attr)
        if title:
            self._safe_addstr(top, left + 2, f" {title} ", self.colors["bold"])
        for y in range(top + 1, bottom):
            self._safe_addstr(y, left, "│", attr)
            self._safe_addstr(y, right, "│", attr)
        self._safe_addstr(bottom, left, "└" + "─" * (right - left - 1) + "┘", attr)

    # ---------- Основной рендер ----------

    def render(self, state: UiState) -> None:
        """Полностью перерисовать экран по состоянию (без скролла истории)."""
        self.stdscr.erase()
        max_y, max_x = self.stdscr.getmaxyx()
        width = max_x - 1

        # Верхняя панель: уровень | ходы | жизни
        status = f"УРОВЕНЬ {state.level} │ Ходы: {state.moves_used} (цель {state.target_moves})"
        self._safe_addstr(0, 0, status.ljust(width)[:width], self.colors["bold"])
        pbar = lives_bar(state.player_lives, state.max_player_lives,
                         self.player_full, self.player_empty)
        rbar = lives_bar(state.robot_lives, state.max_robot_lives,
                         self.robot_full, self.robot_empty)
        pcolor = self.colors[lives_color(state.player_lives)]
        rcolor = self.colors[lives_color(state.robot_lives)]
        # Раскладка верхней строки жизней: "Вы: <шкала> (n)   Робот: <шкала> (n)"
        self._safe_addstr(1, 1, "Вы:", self.colors["bold"])
        self._safe_addstr(1, 5, pbar, pcolor)
        px = 5 + len(pbar) + 1
        self._safe_addstr(1, px, f"({state.player_lives})", pcolor)
        rx = max(px + len(str(state.player_lives)) + 4, 26)
        self._safe_addstr(1, rx, "Робот:", self.colors["bold"])
        bx = rx + 7
        self._safe_addstr(1, bx, rbar, rcolor)
        self._safe_addstr(1, bx + len(rbar) + 1, f"({state.robot_lives})", rcolor)

        # Центральная панель: города, буква, сообщение, короткий лог
        center_top, center_bottom = 3, max_y - 4
        self._box(center_top, 0, center_bottom, width)
        inner_w = width - 6
        y = center_top + 1
        if state.last_player_city:
            self._safe_addstr(y, 2, f"Вы:    {state.last_player_city}", self.colors["green"])
            y += 1
        if state.robot_answer:
            self._safe_addstr(y, 2, f"Робот: {state.robot_answer}", self.colors["bold"])
            y += 1
        if state.required_letter:
            self._safe_addstr(y, 2, f'Нужная буква: "{state.required_letter}"',
                              self.colors["cyan"])
            y += 1
        y += 1
        # Сообщение: цвет зависит от содержания (ложь/потери — красным)
        msg_attr = self.colors["bold"]
        low_msg = state.message.lower()
        if any(w in low_msg for w in ("соврал", "не существует", "теряете", "проигран")):
            msg_attr = self.colors["red"]
        elif any(w in low_msg for w in ("пройден", "поздравляем", "победа")):
            msg_attr = self.colors["green"]
        for line in wrap_text(state.message, inner_w):
            if y >= center_bottom - 1:
                break
            self._safe_addstr(y, 2, line[:inner_w], msg_attr)
            y += 1
        # Короткий лог: максимум 3 последних события
        y += 1
        for ev in state.log[-3:]:
            if y >= center_bottom - 1:
                break
            self._safe_addstr(y, 2, f"• {ev}"[:inner_w + 2], self.colors["cyan"])
            y += 1

        # Нижняя панель: доступные действия (или подсказка про «выход»)
        actions_top = max_y - 5
        self._box(actions_top, 0, max_y - 3, width)
        ay = actions_top + 1
        if state.actions:
            for a in state.actions:
                if ay >= max_y - 1:
                    break
                self._safe_addstr(ay, 2, a[:width - 4])
                ay += 1
        else:
            hint = 'Команды: "выход" — завершить, "рестарт" — заново, "рестарт лвл" — уровень, "тест игры" — авто'[:width - 4]
            self._safe_addstr(ay, 2, hint, self.colors["cyan"])

        # Строка ввода — под нижней панелью
        self._safe_addstr(max_y - 1, 0, state.prompt[:width - 2], self.colors["bold"])
        self.stdscr.move(max_y - 1, min(len(state.prompt) + 1, max_x - 2))
        self.stdscr.refresh()

    # ---------- Ввод ----------

    def read_line(self, state: UiState) -> str:
        """Отрисовать экран и считать строку текста (город / «выход»)."""
        state.mode = "input"
        self.render(state)
        return self._getline(state)

    def read_menu(self, state: UiState) -> str:
        """Отрисовать экран с меню и ждать символ действия (1/2) или «выход».

        Действия доступны клавишами 1 и 2; если игрок начинает вводить
        слово (например, «выход»), запускается полноценный текстовый ввод.
        Неверный выбор не наказывает — просто ждём снова (краевой случай 9).
        """
        state.mode = "menu"
        self.render(state)
        while True:
            ch = self.stdscr.getch()
            if ch in (ord("1"), ord("2")):
                return chr(ch)
            if ch == curses.KEY_RESIZE:
                self.render(state)
                continue
            if ch in (10, 13):  # Enter без символа — ничего не выбираем
                continue
            printable = chr(ch) if ch >= 32 else ""
            if printable.isalpha():
                # Игрок печатает слово — даём ввести его целиком
                line = self._getline(state, first_char=ch)
                if line.strip().lower() == "выход":
                    return "выход"
                # Если после ввода слова это была цифра — принять как выбор
                stripped = line.strip()
                if stripped in ("1", "2"):
                    return stripped
                self.render(state)
                continue

    def read_enter(self, state: UiState) -> str:
        """Ждать нажатие Enter (переход между уровнями); поддерживает «выход»."""
        state.mode = "pause"
        self.render(state)
        while True:
            ch = self.stdscr.getch()
            if ch in (10, 13):
                return ""
            if ch == curses.KEY_RESIZE:
                self.render(state)
                continue
            printable = chr(ch) if ch >= 32 else ""
            if printable.isalpha():
                line = self._getline(state, first_char=ch)
                if line.strip().lower() == "выход":
                    return "выход"
                self.render(state)
                continue

    def _getline(self, state: UiState, first_char: int = -1) -> str:
        """Считать редактируемую строку в нижней строке экрана."""
        max_y, max_x = self.stdscr.getmaxyx()
        try:
            curses.curs_set(0)  # курсор рисуем сами (надёжнее с кириллицей)
        except curses.error:
            pass
        buf = chr(first_char) if first_char not in (-1, curses.ERR) else ""
        x0 = len(state.prompt) + 1
        pos = 0  # позиция редактора: 0..len(buf)

        def draw_input() -> None:
            line = state.prompt + buf
            self._safe_addstr(max_y - 1, 0, line.ljust(max_x - 1)[: max_x - 1],
                              self.colors["bold"])
            self.stdscr.move(max_y - 1, min(x0 + pos, max_x - 2))
            self.stdscr.refresh()

        draw_input()
        while True:
            ch = self.stdscr.getch()
            if ch in (10, 13):  # Enter — конец строки
                return buf
            if ch == curses.KEY_RESIZE:
                self.render(state)
                max_y, max_x = self.stdscr.getmaxyx()
                draw_input()
                continue
            if ch in (curses.KEY_BACKSPACE, 127, 8):
                if pos > 0:
                    buf = buf[: pos - 1] + buf[pos:]
                    pos -= 1
                    draw_input()
                continue
            if ch == curses.KEY_LEFT:
                pos = max(0, pos - 1)
                draw_input()
                continue
            if ch == curses.KEY_RIGHT:
                pos = min(len(buf), pos + 1)
                draw_input()
                continue
            if ch == curses.KEY_DC:  # Delete
                buf = buf[:pos] + buf[pos + 1:]
                draw_input()
                continue
            if ch == 27:
                return ""  # Esc очищает строку
            if ch >= 32:
                symbol = chr(ch)
                buf = buf[:pos] + symbol + buf[pos:]
                pos += 1
                draw_input()


class CursesInputAdapter:
    """Адаптер ввода для игрового ядра поверх curses-экрана.

    Ядро вызывает input_fn(prompt); адаптер определяет фазу по тексту
    приглашения и возвращает либо строку текста, либо символ действия.
    Экран перерисовывается перед каждым ожиданием ввода — история не
    накапливается, игрок всегда видит актуальное состояние.
    """

    def __init__(self, ui: CursesUI, game: "Game") -> None:
        self.ui = ui
        self.game = game  # нужно только для доступа к game.ui

    @property
    def state(self) -> UiState:
        return self.game.ui

    def __call__(self, prompt: str) -> str:
        state = self.state
        state.prompt = prompt
        low = prompt.lower()
        if "действие" in low or "перезапустить" in low:
            # Меню выбора: клавиши 1/2 (или слово «выход»)
            return self.ui.read_menu(state)
        if "enter" in low:
            # Пауза между уровнями: ждём Enter (или слово «выход»)
            return self.ui.read_enter(state)
        # Обычный текстовый ввод (город / команда «выход»)
        return self.ui.read_line(state)


def main_curses(game: "Game") -> None:
    """Запустить игровой цикл game.run() в curses-сессии.

    Корректно обрабатывает выход и восстанавливает терминал через
    curses.wrapper; при слишком маленьком окне — понятное сообщение.
    """
    from game import ExitGame, RestartGame, AutoTest, StartGame

    def session(stdscr: "curses._Windows") -> None:
        curses.curs_set(0)
        stdscr.keypad(True)
        _try_enable_colors(stdscr)
        max_y, max_x = stdscr.getmaxyx()
        if max_y < MIN_ROWS or max_x < MIN_COLS:
            # Не падаем: показываем сообщение и ждём Enter после ресайза
            msg = (f"Терминал слишком мал ({max_x}x{max_y}). "
                   f"Нужно минимум {MIN_COLS}x{MIN_ROWS}. Измените размер окна.")
            stdscr.addstr(0, 0, msg[: max(max_x - 1, 0)])
            stdscr.refresh()
            while True:
                ch = stdscr.getch()
                ny, nx = stdscr.getmaxyx()
                if ny >= MIN_ROWS and nx >= MIN_COLS:
                    break
                if ch in (10, 13):
                    raise SystemExit("Игра завершена.")
        ui = CursesUI(stdscr)
        adapter = CursesInputAdapter(ui, game)
        game.input_fn = adapter
        # В экранном режиме печать в поток не нужна: всё рисует экран.
        game.print_fn = lambda text: None
        finished_message = ""
        try:
            game.run()
            finished_message = "Игра завершена."
        except ExitGame:
            # Вежливый выход по команде «выход» или Ctrl+C/EOF
            finished_message = "Игра завершена."
        except RestartGame:
            # Полный перезапуск игры
            raise
        except AutoTest:
            # Запуск автотестирования
            raise
        except StartGame:
            # Запуск игры (переход от приветствия к первому уровню)
            raise
        except KeyboardInterrupt:
            finished_message = "Игра завершена."
        # Финальный кадр с кратким уведомлением об выходе
        game.ui.message = finished_message
        game.ui.actions = ()
        ui.render(game.ui)
        stdscr.napms(700)

    curses.wrapper(session)
