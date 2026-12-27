"""Headless-сценарии контроллера и цикла событий (карточка 0007, подзадача «в»).

Урок F-02: все автоматические проверки были зелёными (тесты, render-пруфы,
smoke сборки), но реальный путь ввода — цикл событий app/__main__.py +
Controller с настоящими клавишами — не тронут ни разу. Итог: exe падал на
первом Enter (pygame 2.6.1 не даёт event.repeat у KEYDOWN).

Этот инструмент прогоняет логику приложения БЕЗ окна:
  1. Сценарии контроллера: boot, меню, ввод, подсказки, обвинения,
     настройки, журнал, сохранения, спам хоткеев.
  2. Сценарии цикла событий: тот же process_input_events() из
     app/__main__.py с настоящими объектами pygame.event.Event —
     без атрибута .repeat, ровно как в pygame 2.6.1 (режим F-02).

Все пользовательские файлы (сохранения, настройки) — во временном
каталоге; каталог проекта не замусоривается.

Запуск:
    python tools/controller_scenarios.py           # все сценарии
    python tools/controller_scenarios.py --list    # список сценариев
    python tools/controller_scenarios.py -k enter  # фильтр по имени

Код возврата: 0 — багов не найдено; 1 — хотя бы один сценарий упал.
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import tempfile
import traceback

# Корень репозитория и tools/ (autoplay.pick_city)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from app.__main__ import (
    AUTO_REPEAT_GAP_SEC,
    _is_key_repeat,
    process_input_events,
)
from app.controller import Controller, MAX_INPUT_LENGTH, ROBOT_THINKING
from app.save_manager import SaveManager
from app.settings import SettingsManager, SETTINGS_ITEMS
from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    LEVEL_WON,
    LEVEL_LOST,
    GAME_FINISHED,
)
from autoplay import pick_city

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

pygame.init()

# Все фазы, в которых контроллер может оказаться в легальном состоянии
KNOWN_PHASES = {
    "BOOT", "MENU", "LEVEL_INTRO", "PLAYER_INPUT", ROBOT_THINKING,
    "ROBOT_ANSWERED", "SCANNING", "LEVEL_WON", "LEVEL_LOST",
    "GAME_FINISHED", "SETTINGS", "JOURNAL",
}


class ScenarioError(Exception):
    """Сценарий провалился: найден баг или несогласованность."""


# ------------------------------------------------------------------ #
# Хелперы
# ------------------------------------------------------------------ #

def make_db() -> CityDatabase:
    db = CityDatabase()
    if not db.real_cities:
        raise ScenarioError("база реальных городов пуста (data/)")
    return db


def make_controller(
    db: CityDatabase, seed: int = 42, deterministic: bool = True,
    boot: bool = False,
) -> Controller:
    """Контроллер без звука и сохранений (save_manager=None — ничего
    не пишется на диск). deterministic — голова без анимационных пауз,
    робот отвечает сразу после отправки (тест-инструменту, как autoplay,
    положено знать внутренности)."""
    game = Game(db, random_seed=seed)
    ctrl = Controller(game)
    if deterministic:
        ctrl._head._deterministic = True
    if boot:
        # _boot_phase=True уже в __init__ — boot-секвенция активна
        return ctrl
    ctrl._boot_phase = False
    ctrl._game.state.phase = "MENU"
    ctrl._game.state.available_actions = [
        "НАЧАТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД",
    ]
    return ctrl


def start_level(ctrl: Controller, level: int = 1) -> None:
    """Запускает смену через реальный метод контроллера."""
    ctrl.start_level(level)
    if ctrl.state.phase != PLAYER_INPUT:
        raise ScenarioError(
            f"после start_level({level}) фаза {ctrl.state.phase!r}, "
            "ожидалась PLAYER_INPUT"
        )


def type_city(ctrl: Controller, name: str) -> None:
    for ch in name:
        ctrl.add_char(ch)


def pick_city_for(ctrl: Controller, db: CityDatabase, rng: random.Random) -> str:
    """Город под требуемую букву (логика авто-игрока)."""
    city = pick_city(ctrl.game, db, "honest", rng)
    if not city:
        raise ScenarioError("тупик: нет городов под требуемую букву")
    return city


def check_lives(ctrl: Controller, where: str) -> None:
    s = ctrl.game.state
    if s.player_lives < 0 or s.robot_lives < 0:
        raise ScenarioError(f"{where}: жизни ушли в минус (игрок {s.player_lives}, робот {s.robot_lives})")


def play_until_fake(ctrl: Controller, db: CityDatabase, rng: random.Random,
                    max_moves: int = 25) -> bool:
    """Делает ходы до первого ложного ответа робота. True — нашёл."""
    for _ in range(max_moves):
        pending = ctrl.pending_robot_answer
        if pending is not None and pending.is_fake and not pending.resolved:
            return True
        type_city(ctrl, pick_city_for(ctrl, db, rng))
        ctrl.execute_selected()
        check_lives(ctrl, "play_until_fake")
        if ctrl.state.phase in (LEVEL_WON, LEVEL_LOST, GAME_FINISHED):
            return False
    pending = ctrl.pending_robot_answer
    return bool(pending and pending.is_fake and not pending.resolved)


def play_until_truth(ctrl: Controller, db: CityDatabase, rng: random.Random,
                     max_moves: int = 10) -> bool:
    """Делает ходы до первого правдивого ответа робота. True — нашёл."""
    for _ in range(max_moves):
        pending = ctrl.pending_robot_answer
        if pending is not None and not pending.is_fake and not pending.resolved:
            return True
        type_city(ctrl, pick_city_for(ctrl, db, rng))
        ctrl.execute_selected()
        check_lives(ctrl, "play_until_truth")
        if ctrl.state.phase in (LEVEL_WON, LEVEL_LOST, GAME_FINISHED):
            return False
    pending = ctrl.pending_robot_answer
    return bool(pending and not pending.is_fake and not pending.resolved)


def press_key(repeat_state: dict, key: int) -> pygame.event.Event:
    """Реальное нажатие с интервалом больше AUTO_REPEAT_GAP_SEC —
    имитирует живого игрока (автоповтор не срабатывает)."""
    repeat_state["last_key_t"] -= AUTO_REPEAT_GAP_SEC + 0.05
    return pygame.event.Event(pygame.KEYDOWN, key=key)


def fresh_repeat_state() -> dict:
    return {"last_key": None, "last_key_t": 0.0}


# ------------------------------------------------------------------ #
# Сценарии контроллера
# ------------------------------------------------------------------ #

def scen_boot_typewriter(db: CityDatabase) -> None:
    """Boot: typewriter печатается постепенно, скип, Enter → MENU."""
    ctrl = make_controller(db, boot=True)
    if not ctrl.boot_phase_active:
        raise ScenarioError("boot-фаза не активна при старте")
    ctrl.boot_update(0.2)
    partial = ctrl.boot_visible_text
    full = ctrl.boot_text
    if not partial or len(partial) >= len(full):
        raise ScenarioError("boot-typewriter не печатается постепенно")
    ctrl.skip_boot_typewriter()
    if not ctrl.boot_done:
        raise ScenarioError("skip_boot_typewriter не завершил текст")
    ctrl.handle_hotkey("ENTER")
    if ctrl.boot_phase_active:
        raise ScenarioError("Enter не завершил boot-фазу")
    if ctrl.state.phase != "MENU":
        raise ScenarioError(f"boot перешёл в {ctrl.state.phase!r}, ожидался MENU")


def scen_menu_start_level(db: CityDatabase) -> None:
    """MENU → НАЧАТЬ СМЕНУ → LEVEL_INTRO → PLAYER_INPUT."""
    ctrl = make_controller(db)
    if ctrl.available_actions[0] != "НАЧАТЬ СМЕНУ":
        raise ScenarioError(f"первое действие меню: {ctrl.available_actions}")
    ctrl.execute_selected()
    if ctrl.state.phase != "LEVEL_INTRO":
        raise ScenarioError(f"после выбора: фаза {ctrl.state.phase!r}")
    ctrl.execute_selected()
    if ctrl.state.phase != PLAYER_INPUT:
        raise ScenarioError(f"после старта: фаза {ctrl.state.phase!r}")
    if ctrl.game.state.level != 1:
        raise ScenarioError("смена не первая")
    # Действия свежей смены — UI-шные (фикс: ядро ставит «ВВЕСТИ ГОРОД»)
    if ctrl.available_actions != ["ОТПРАВИТЬ", "ПОДСКАЗКА"]:
        raise ScenarioError(f"действия fresh-смены: {ctrl.available_actions}")


def scen_fresh_level_empty_enter(db: CityDatabase) -> None:
    """Пустой Enter на свежей смене → явный отказ «ВВЕДИТЕ ГОРОД» (F-15).
    Регрессия: без нормализации действий контроллер молча ничего не делал."""
    ctrl = make_controller(db)
    start_level(ctrl)
    ctrl.execute_selected()  # ОТПРАВИТЬ с пустым вводом
    if not ctrl.last_error or "ВВЕДИТЕ ГОРОД" not in ctrl.last_error:
        raise ScenarioError(
            f"пустой Enter не дал отказа: last_error={ctrl.last_error!r}"
        )


def scen_submit_city_robot_answers(db: CityDatabase) -> None:
    """Ввод города → ОТПРАВИТЬ → город принят, робот ответил, журнал."""
    ctrl = make_controller(db, seed=42)
    start_level(ctrl)
    rng = random.Random(43)
    city = pick_city_for(ctrl, db, rng)
    type_city(ctrl, city)
    ctrl.execute_selected()
    s = ctrl.game.state
    if s.moves_used != 1:
        raise ScenarioError(f"moves_used={s.moves_used}, ожидался 1")
    if s.phase != PLAYER_INPUT:
        raise ScenarioError(f"после отправки фаза {s.phase!r} (deterministic — ожидался PLAYER_INPUT)")
    if ctrl.pending_robot_answer is None:
        raise ScenarioError("робот не ответил (pending пуст)")
    if ctrl.input_text != "":
        raise ScenarioError("ввод не очищен после отправки")
    log = ctrl.log_rows
    if not any("ТЫ" in row for row in log) or not any("РОБОТ" in row for row in log):
        raise ScenarioError(f"журнал без записей ТЫ/РОБОТ: {log}")
    check_lives(ctrl, "submit")


def scen_accuse_fake_exposed(db: CityDatabase) -> None:
    """Обвинение лжи («1»): ложь раскрыта, жизнь робота снята,
    фейк убран из used_names, выдан truthful-замена (уровень 3:
    robot_lives=3, замена гарантированно)."""
    ctrl = make_controller(db, seed=11)
    start_level(ctrl, level=3)
    rng = random.Random(101)
    lives_before = ctrl.game.state.robot_lives
    if not play_until_fake(ctrl, db, rng):
        raise ScenarioError("за 25 ходов на уровне 3 не возникло лжи")
    fake_name = ctrl.pending_robot_answer.display_name
    ctrl.handle_hotkey("1")
    s = ctrl.game.state
    if ctrl.stats["robots_exposed"] != 1:
        raise ScenarioError(f"robots_exposed={ctrl.stats['robots_exposed']}, ожидался 1")
    if s.robot_lives != lives_before - 1:
        raise ScenarioError(f"robot_lives={s.robot_lives}, ожидался {lives_before - 1}")
    if fake_name in ctrl.game.used_names:
        raise ScenarioError("разоблачённый фейк остался в used_names")
    if s.phase != PLAYER_INPUT:
        raise ScenarioError(f"после раскрытия лжи фаза {s.phase!r}, ожидался PLAYER_INPUT")
    pending = ctrl.pending_robot_answer
    if pending is None or pending.is_fake:
        raise ScenarioError("после раскрытия лжи не выдана truthful-замена")
    check_lives(ctrl, "accuse_fake")


def scen_accuse_truth_wrong(db: CityDatabase) -> None:
    """Обвинение правды: потеря жизни, pending resolved; повторное «1» —
    отказ без потери жизни (защита от спама, баг F-02 в ядре)."""
    ctrl = make_controller(db, seed=12)
    start_level(ctrl)
    rng = random.Random(102)
    # «1» до ответа робота — отказ, жизни не тратятся
    lives0 = ctrl.game.state.player_lives
    ctrl.handle_hotkey("1")
    if ctrl.game.state.player_lives != lives0:
        raise ScenarioError("«1» без ответа робота съел жизнь")
    if not ctrl.last_error or "РОБОТ ЕЩЁ НЕ ОТВЕТИЛ" not in ctrl.last_error:
        raise ScenarioError(f"«1» без ответа: last_error={ctrl.last_error!r}")
    # Ждём правдивый ответ и обвиняем
    if not play_until_truth(ctrl, db, rng):
        raise ScenarioError("за 10 ходов не возникло правдивого ответа")
    lives_before = ctrl.game.state.player_lives
    false0 = ctrl.stats["false_accusations"]
    ctrl.handle_hotkey("1")
    s = ctrl.game.state
    if s.player_lives != lives_before - 1:
        raise ScenarioError(f"ложное обвинение не сняло жизнь ({lives_before} → {s.player_lives})")
    if ctrl.stats["false_accusations"] != false0 + 1:
        raise ScenarioError("false_accusations не увеличился")
    if not ctrl.pending_robot_answer.resolved:
        raise ScenarioError("pending не помечен resolved после ложного обвинения")
    if s.phase != PLAYER_INPUT:
        raise ScenarioError(f"после ложного обвинения фаза {s.phase!r}")
    # Повторное «1» — отказ already_resolved, жизни не тратятся (F-02)
    lives_now = s.player_lives
    ctrl.handle_hotkey("1")
    if s.player_lives != lives_now:
        raise ScenarioError("повторное обвинение съело жизнь (спам не защищён)")
    if not ctrl.last_error or "ОБВИНЕНИЕ УЖЕ РАЗРЕШЕНО" not in ctrl.last_error:
        raise ScenarioError(f"повторное «1»: last_error={ctrl.last_error!r}")


def scen_hint_flow(db: CityDatabase) -> None:
    """TAB: подсказка выдаётся, блок активен; исчерпание — явный отказ."""
    ctrl = make_controller(db)
    start_level(ctrl)
    hints0 = ctrl.stats["hints_used"]
    ctrl.handle_hotkey("TAB")
    if ctrl.stats["hints_used"] != hints0 + 1:
        raise ScenarioError("первый TAB не выдал подсказку")
    if not ctrl.hint_last_city:
        raise ScenarioError("подсказка выдана, но город не показан")
    if not ctrl._hint_block_active:
        raise ScenarioError("блок подсказки не активирован")
    # Level 1: hints_per_level=1 — второй TAB должен дать отказ
    ctrl.handle_hotkey("TAB")
    if not ctrl.last_error:
        raise ScenarioError("исчерпанная подсказка не дала отказа")


def scen_input_limits_and_garbage(db: CityDatabase) -> None:
    """Лимит ввода, мусор, не та буква — всё с явными ошибками."""
    ctrl = make_controller(db, seed=42)
    start_level(ctrl)
    # Лимит: 40 символов, сообщение видимое (F-15)
    for ch in "абвгд" * 10:
        ctrl.add_char(ch)
    if len(ctrl.input_text) != MAX_INPUT_LENGTH:
        raise ScenarioError(f"ввод вырос до {len(ctrl.input_text)} символов")
    if not ctrl.last_error or "ЛИМИТ ВВОДА" not in ctrl.last_error:
        raise ScenarioError(f"лимит без сообщения: {ctrl.last_error!r}")
    ctrl.backspace()
    if len(ctrl.input_text) != MAX_INPUT_LENGTH - 1:
        raise ScenarioError("backspace не сработал на пределе")
    # Мусор вместо города → ERR 0x12
    ctrl.clear_input()
    type_city(ctrl, "кзмчп")
    ctrl.execute_selected()
    if not ctrl.last_error or "ERR 0x12" not in ctrl.last_error:
        raise ScenarioError(f"мусорный ввод: last_error={ctrl.last_error!r}")
    # Не та буква → ERR 0x21 (после первого принятого хода)
    rng = random.Random(44)
    ctrl.clear_input()
    type_city(ctrl, pick_city_for(ctrl, db, rng))
    ctrl.execute_selected()
    required = ctrl.game.state.required_letter
    if not required:
        raise ScenarioError("после ответа робота required_letter пуст")
    wrong = [
        c for c in ctrl.game.database.get_all_unused_real_cities(ctrl.game.used_names)
        if c and c[0] != required
    ]
    if wrong:
        ctrl.clear_input()
        type_city(ctrl, rng.choice(wrong))
        ctrl.execute_selected()
        if not ctrl.last_error or "ERR 0x21" not in ctrl.last_error:
            raise ScenarioError(f"не та буква: last_error={ctrl.last_error!r}")


def scen_esc_confirm_exit(db: CityDatabase) -> None:
    """ESC в PLAYER_INPUT: подтверждение, отмена, модалка сохранения
    (ENTER = слот в архив + меню, ESC = меню без слота)."""
    ctrl = make_controller(db)
    with tempfile.TemporaryDirectory() as tmp:
        sm = SaveManager(os.path.join(tmp, "savegame.json"))
        ctrl.save_manager = sm
        start_level(ctrl)
        ctrl.handle_hotkey("ESC")
        if not ctrl.confirm_exit_to_menu:
            raise ScenarioError("ESC не показал подтверждение выхода")
        ctrl.handle_hotkey("ESC")
        if ctrl.confirm_exit_to_menu:
            raise ScenarioError("второй ESC не отменил подтверждение")
        ctrl.handle_hotkey("ESC")
        ctrl.handle_hotkey("ENTER")
        if not ctrl.save_on_exit_modal:
            raise ScenarioError("ENTER не показал модалку сохранения")
        # Модалка: ENTER = сохранить слот и выйти в меню
        ctrl.handle_hotkey("ENTER")
        if ctrl.state.phase != "MENU":
            raise ScenarioError(
                f"save_on_exit_yes не привёл в меню: {ctrl.state.phase!r}"
            )
        if len(sm.list_slots()) != 1:
            raise ScenarioError(f"слот не сохранён: {sm.list_slots()}")
        # Модалка: ESC = выйти без сохранения
        start_level(ctrl)
        ctrl.handle_hotkey("ESC")
        ctrl.handle_hotkey("ENTER")
        if not ctrl.save_on_exit_modal:
            raise ScenarioError("повторный выход не показал модалку")
        before = len(sm.list_slots())
        ctrl.handle_hotkey("ESC")
        if ctrl.state.phase != "MENU":
            raise ScenarioError("save_on_exit_no не привёл в меню")
        if len(sm.list_slots()) != before:
            raise ScenarioError("выход без сохранения изменил архив слотов")


def scen_settings_cycle_and_reset(db: CityDatabase) -> None:
    """Настройки: циклическое изменение, сброс модалкой, ESC → меню."""
    with tempfile.TemporaryDirectory() as tmp:
        sm = SettingsManager(None, settings_file=os.path.join(tmp, "settings.json"))
        ctrl = make_controller(db)
        ctrl.settings = sm
        # В меню: НАСТРОЙКИ (индекс 2)
        ctrl.selected_action_index = 2
        ctrl.execute_selected()
        if ctrl.state.phase != "SETTINGS":
            raise ScenarioError(f"НАСТРОЙКИ не открылись: {ctrl.state.phase!r}")
        # _cycle_setting берёт пункт по selected_action_index —
        # ставим первый (CRT)
        ctrl.selected_action_index = 0
        # RIGHT циклически меняет CRT (True → False) и синхронизирует флаг (F-07)
        ctrl.handle_hotkey("RIGHT")
        if sm.get("crt_enabled") is not False or ctrl.effects_enabled is not False:
            raise ScenarioError("RIGHT не переключил CRT")
        ctrl.handle_hotkey("LEFT")
        if sm.get("crt_enabled") is not True:
            raise ScenarioError("LEFT не вернул CRT")
        # До последнего пункта «СБРОСИТЬ НАСТРОЙКИ»
        for _ in range(len(SETTINGS_ITEMS) + 1):
            if ctrl.selected_action_index >= len(SETTINGS_ITEMS):
                break
            ctrl.handle_hotkey("DOWN")
        if ctrl.selected_action_index < len(SETTINGS_ITEMS):
            raise ScenarioError("не удалось дойти до пункта сброса настроек")
        sm.set("master_volume", 0.1)
        ctrl.handle_hotkey("ENTER")
        if not ctrl._reset_settings_modal:
            raise ScenarioError("ENTER на сбросе не показал модалку")
        ctrl.handle_hotkey("ENTER")
        if sm.get("master_volume") != 0.7:
            raise ScenarioError(f"сброс настроек не сработал: {sm.get('master_volume')}")
        if ctrl._reset_settings_modal:
            raise ScenarioError("модалка сброса не закрылась")
        # ESC из настроек — в меню
        ctrl.handle_hotkey("ESC")
        if ctrl.state.phase != "MENU":
            raise ScenarioError(f"ESC из настроек: фаза {ctrl.state.phase!r}")


def scen_journal_slot_roundtrip(db: CityDatabase) -> None:
    """Журнал: слот сохраняется, загружается через ENTER, удаляется."""
    with tempfile.TemporaryDirectory() as tmp:
        sm = SaveManager(os.path.join(tmp, "savegame.json"))
        ctrl = make_controller(db, seed=45)
        ctrl.save_manager = sm
        start_level(ctrl, level=2)
        rng = random.Random(46)
        type_city(ctrl, pick_city_for(ctrl, db, rng))
        ctrl.execute_selected()  # ход + автосохранение
        moves_before = ctrl.game.state.moves_used
        sm.save_slot(ctrl)
        if len(sm.list_slots()) != 1:
            raise ScenarioError("слот не создался")
        # В меню: ЖУРНАЛ СМЕНЫ (индекс 2)
        ctrl._go_to_menu()
        ctrl.selected_action_index = ctrl.available_actions.index("ЖУРНАЛ СМЕНЫ")
        ctrl.execute_selected()
        if ctrl.state.phase != "JOURNAL":
            raise ScenarioError(f"ЖУРНАЛ не открылся: {ctrl.state.phase!r}")
        if len(ctrl.journal_slots) != 1:
            raise ScenarioError(f"журнал не показал слот: {ctrl.journal_slots}")
        ctrl.handle_hotkey("ENTER")  # загрузить слот
        if ctrl.state.phase != PLAYER_INPUT:
            raise ScenarioError(f"загрузка слота: фаза {ctrl.state.phase!r}")
        if ctrl.game.state.moves_used != moves_before:
            raise ScenarioError("состояние слота не восстановилось")
        # Удаление: модалка подтверждения → да
        ctrl._game.state.phase = "JOURNAL"
        ctrl._load_journal_slots()
        ctrl.journal_delete_selected_confirm()
        if not ctrl.delete_slot_modal:
            raise ScenarioError("модалка удаления не показалась")
        ctrl.handle_hotkey("ENTER")
        if ctrl.delete_slot_modal:
            raise ScenarioError("модалка удаления не закрылась")
        if len(ctrl.journal_slots) != 0:
            raise ScenarioError("слот не удалился")


def scen_save_load_roundtrip(db: CityDatabase) -> None:
    """Сохранение после хода → загрузка новым контроллером (F-09/F-19)."""
    with tempfile.TemporaryDirectory() as tmp:
        save_path = os.path.join(tmp, "savegame.json")
        sm1 = SaveManager(save_path)
        ctrl1 = make_controller(db, seed=47)
        ctrl1.save_manager = sm1
        start_level(ctrl1, level=2)
        rng = random.Random(48)
        type_city(ctrl1, pick_city_for(ctrl1, db, rng))
        ctrl1.execute_selected()  # автосохранение после хода
        if not sm1.has_valid_savegame():
            raise ScenarioError("автосохранение после хода не сработало")
        # Новый контроллер загружает сохранение
        ctrl2 = make_controller(db, seed=77)
        ctrl2.save_manager = sm1
        ctrl2.load_game()
        s2 = ctrl2.game.state
        if s2.phase != PLAYER_INPUT:
            raise ScenarioError(f"load_game: фаза {s2.phase!r}")
        if s2.level != 2 or s2.moves_used != 1:
            raise ScenarioError(f"load_game: уровень {s2.level}, ходов {s2.moves_used}")
        p1 = ctrl1.pending_robot_answer
        p2 = ctrl2.pending_robot_answer
        if (p1 is None) != (p2 is None) or (p1 and p1.display_name != p2.display_name):
            raise ScenarioError("pending_robot_answer не восстановился")
        if ctrl2.game.used_names != ctrl1.game.used_names:
            raise ScenarioError("used_names не восстановился")
        # Битый savegame — явное сообщение, а не тишина (F-19)
        with open(save_path, "w", encoding="utf-8") as f:
            f.write("[1, 2]")
        ctrl3 = make_controller(db)
        ctrl3.save_manager = SaveManager(save_path)
        ctrl3.load_game()
        if not ctrl3.last_error or "ПОВРЕЖДЕНО" not in ctrl3.last_error:
            raise ScenarioError(f"битый savegame без сообщения: {ctrl3.last_error!r}")


def scen_hotkey_spam(db: CityDatabase) -> None:
    """Спам случайными хоткеями/символами: ни исключений, ни минуса
    жизней, фаза всегда из легального списка, ввод не растёт мимо лимита."""
    ctrl = make_controller(db, seed=49)
    rng = random.Random(99)
    keys = ["ENTER", "ESC", "UP", "DOWN", "LEFT", "RIGHT", "TAB", "1", "DELETE"]
    for i in range(300):
        try:
            ctrl.handle_hotkey(rng.choice(keys))
        except Exception as exc:
            raise ScenarioError(f"шаг {i}: handle_hotkey бросил {exc!r}")
        if rng.random() < 0.3:
            ctrl.add_char(rng.choice("абвгдe"))
        if rng.random() < 0.2:
            ctrl.backspace()
        if len(ctrl.input_text) > MAX_INPUT_LENGTH:
            raise ScenarioError(f"шаг {i}: ввод {len(ctrl.input_text)} > лимита")
        try:
            ctrl.update(0.016)
        except Exception as exc:
            raise ScenarioError(f"шаг {i}: update бросил {exc!r}")
        phase = ctrl.state.phase
        if phase not in KNOWN_PHASES:
            raise ScenarioError(f"шаг {i}: неизвестная фаза {phase!r}")
        check_lives(ctrl, f"spam шаг {i}")


# ------------------------------------------------------------------ #
# Сценарии цикла событий (process_input_events + настоящие pygame.Event)
# ------------------------------------------------------------------ #

def scen_event_boot_enter_f02(db: CityDatabase) -> None:
    """F-02 регрессия: KEYDOWN-событие БЕЗ .repeat (pygame 2.6.1) —
    boot: первый Enter скипает typewriter, второй (с интервалом) → MENU.
    Раньше здесь был AttributeError и закрытие окна."""
    ctrl = make_controller(db, boot=True)
    rs = fresh_repeat_state()
    ev1 = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
    if hasattr(ev1, "repeat"):
        raise ScenarioError("событие получило .repeat — режим F-02 не воспроизведён")
    process_input_events([ev1], ctrl, None, rs)
    if not ctrl.boot_done or not ctrl.boot_phase_active:
        raise ScenarioError("первый Enter не скипнул boot-typewriter")
    process_input_events([press_key(rs, pygame.K_RETURN)], ctrl, None, rs)
    if ctrl.state.phase != "MENU":
        raise ScenarioError(f"второй Enter: фаза {ctrl.state.phase!r}, ожидался MENU")


def scen_event_repeat_suppressed(db: CityDatabase) -> None:
    """Автоповтор гасится: ESC-модалка не переключается повторами,
    но Backspace exempt; с интервалом — новое нажатие."""
    ctrl = make_controller(db)
    start_level(ctrl)
    rs = fresh_repeat_state()
    ev_esc = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    process_input_events([ev_esc], ctrl, None, rs)
    if not ctrl.confirm_exit_to_menu:
        raise ScenarioError("первый ESC не показал модалку")
    # Повтор гасится. Метка «предыдущего нажатия» — в будущее: дельта
    # отрицательная, повтор гарантирован независимо от нагрузки машины
    # (иначе пауза > AUTO_REPEAT_GAP_SEC между вызовами дала бы ложный
    # FAIL — замечание ревью 0007в).
    rs["last_key_t"] = pygame.time.get_ticks() / 1000.0 + 1.0
    process_input_events([ev_esc], ctrl, None, rs)
    if not ctrl.confirm_exit_to_menu:
        raise ScenarioError("повтор ESC отменил модалку (автоповтор не погашен)")
    # С интервалом > AUTO_REPEAT_GAP_SEC — новое нажатие, отменяет
    process_input_events(
        [press_key(rs, pygame.K_ESCAPE)], ctrl, None, rs
    )
    if ctrl.confirm_exit_to_menu:
        raise ScenarioError("ESC с интервалом не отменил модалку")
    # Backspace не гасится даже повтором
    ctrl.input_text = "АБВГ"
    ev_bk = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE)
    process_input_events([ev_bk, ev_bk], ctrl, None, rs)
    if ctrl.input_text != "АБ":
        raise ScenarioError(f"два Backspace подряд: ввод {ctrl.input_text!r} (ожидался 'АБ')")
    # Сам детектор: границы интервала
    if _is_key_repeat(pygame.K_1, pygame.K_1, 1.0, 1.0 + AUTO_REPEAT_GAP_SEC):
        raise ScenarioError("интервал == AUTO_REPEAT_GAP_SEC посчитан повтором")


def scen_event_textinput_gating(db: CityDatabase) -> None:
    """TEXTINPUT: во время ROBOT_THINKING игнорируется; после — печатает;
    многобуквенный текст игнорируется."""
    ctrl = make_controller(db)
    start_level(ctrl)
    rs = fresh_repeat_state()
    ctrl._robot_thinking_timer = 1.0
    process_input_events(
        [pygame.event.Event(pygame.TEXTINPUT, text="я")], ctrl, None, rs
    )
    if ctrl.input_text != "":
        raise ScenarioError("ввод прошёл во время ROBOT_THINKING")
    ctrl._robot_thinking_timer = 0.0
    process_input_events(
        [pygame.event.Event(pygame.TEXTINPUT, text="я")], ctrl, None, rs
    )
    if ctrl.input_text != "я":
        raise ScenarioError(f"кириллица не набралась: {ctrl.input_text!r}")
    process_input_events(
        [pygame.event.Event(pygame.TEXTINPUT, text="йц")], ctrl, None, rs
    )
    if ctrl.input_text != "я":
        raise ScenarioError("многобуквенный TEXTINPUT попал во ввод")


def scen_event_quit_exits(db: CityDatabase) -> None:
    """QUIT-событие останавливает цикл."""
    ctrl = make_controller(db)
    rs = fresh_repeat_state()
    result = process_input_events(
        [pygame.event.Event(pygame.QUIT)], ctrl, None, rs
    )
    if result is not False:
        raise ScenarioError(f"QUIT вернул {result!r}, ожидался False")


def scen_event_full_keyboard_session(db: CityDatabase) -> None:
    """Сквозной сеанс только клавиатурой через process_input_events:
    boot → меню → смена → ввод города (TEXTINPUT, кириллица) → отправка →
    обвинение «1». Тип F-02 должен ловиться на каждом шаге."""
    ctrl = make_controller(db, seed=55, boot=True)
    rs = fresh_repeat_state()
    process_input_events(
        [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)], ctrl, None, rs
    )
    if not ctrl.boot_done:
        raise ScenarioError("Enter не скипнул boot")
    process_input_events([press_key(rs, pygame.K_RETURN)], ctrl, None, rs)
    if ctrl.state.phase != "MENU":
        raise ScenarioError(f"boot → {ctrl.state.phase!r}, ожидался MENU")
    process_input_events([press_key(rs, pygame.K_RETURN)], ctrl, None, rs)
    if ctrl.state.phase != "LEVEL_INTRO":
        raise ScenarioError(f"МЕНЮ → {ctrl.state.phase!r}, ожидался LEVEL_INTRO")
    process_input_events([press_key(rs, pygame.K_RETURN)], ctrl, None, rs)
    if ctrl.state.phase != PLAYER_INPUT:
        raise ScenarioError(f"старт смены: фаза {ctrl.state.phase!r}")
    # Печать города посимвольно (кириллица через TEXTINPUT)
    rng = random.Random(56)
    city = pick_city_for(ctrl, db, rng)
    for ch in city:
        process_input_events(
            [pygame.event.Event(pygame.TEXTINPUT, text=ch)], ctrl, None, rs
        )
    if ctrl.input_text != city:
        raise ScenarioError(f"печать: {ctrl.input_text!r} != {city!r}")
    # Enter — отправка; робот отвечает сразу (deterministic)
    process_input_events([press_key(rs, pygame.K_RETURN)], ctrl, None, rs)
    if ctrl.game.state.moves_used != 1:
        raise ScenarioError("Enter не отправил город")
    if ctrl.pending_robot_answer is None:
        raise ScenarioError("после отправки нет ответа робота")
    # «1» — обвинение; фаза остаётся валидной
    process_input_events([press_key(rs, pygame.K_1)], ctrl, None, rs)
    if ctrl.state.phase not in (PLAYER_INPUT, LEVEL_WON, LEVEL_LOST):
        raise ScenarioError(f"после обвинения фаза {ctrl.state.phase!r}")
    check_lives(ctrl, "full_session")


# ------------------------------------------------------------------ #
# Регистр и прогон
# ------------------------------------------------------------------ #

SCENARIOS = [
    ("boot_typewriter", "boot: typewriter, скип, Enter → меню", scen_boot_typewriter),
    ("menu_start_level", "меню → смена: фазы и UI-действия", scen_menu_start_level),
    ("fresh_level_empty_enter", "пустой Enter на свежей смене → отказ (F-15)", scen_fresh_level_empty_enter),
    ("submit_city_robot_answers", "отправка города: ход, ответ робота, журнал", scen_submit_city_robot_answers),
    ("accuse_fake_exposed", "обвинение лжи: жизнь робота, замена, used_names", scen_accuse_fake_exposed),
    ("accuse_truth_wrong", "ложное обвинение: жизнь игрока; спам «1» защищён (F-02)", scen_accuse_truth_wrong),
    ("hint_flow", "подсказка: выдача, блок, исчерпание", scen_hint_flow),
    ("input_limits_and_garbage", "лимит ввода, мусор, не та буква (ERR 0x12/0x21)", scen_input_limits_and_garbage),
    ("esc_confirm_exit", "ESC: подтверждение, отмена, модалка сохранения", scen_esc_confirm_exit),
    ("settings_cycle_and_reset", "настройки: циклы, сброс, ESC → меню", scen_settings_cycle_and_reset),
    ("journal_slot_roundtrip", "журнал: слот создан, загружен, удалён", scen_journal_slot_roundtrip),
    ("save_load_roundtrip", "сохранение/загрузка, битый файл (F-09/F-19)", scen_save_load_roundtrip),
    ("hotkey_spam", "спам хоткеев: 300 шагов без исключений и софтлоков", scen_hotkey_spam),
    ("event_boot_enter_f02", "F-02: KEYDOWN без .repeat, boot → меню", scen_event_boot_enter_f02),
    ("event_repeat_suppressed", "F-02: автоповтор гасится, Backspace exempt", scen_event_repeat_suppressed),
    ("event_textinput_gating", "TEXTINPUT: блокировка в ROBOT_THINKING", scen_event_textinput_gating),
    ("event_quit_exits", "QUIT останавливает цикл", scen_event_quit_exits),
    ("event_full_keyboard_session", "сквозной сеанс только клавиатурой", scen_event_full_keyboard_session),
]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Headless-сценарии контроллера и цикла событий"
    )
    parser.add_argument("--list", action="store_true",
                        help="только список сценариев")
    parser.add_argument("-k", "--keyword", default="",
                        help="фильтр сценариев по подстроке имени")
    args = parser.parse_args()

    if args.list:
        for name, desc, _ in SCENARIOS:
            print(f"{name:<32} {desc}")
        return 0

    selected = [
        (name, desc, func)
        for name, desc, func in SCENARIOS
        if args.keyword in name
    ]
    if not selected:
        print(f"Сценарии по фильтру {args.keyword!r} не найдены")
        return 2

    try:
        db = make_db()
    except ScenarioError as exc:
        print(f"ОШИБКА ОКРУЖЕНИЯ: {exc}")
        return 2

    print(f"HEADLESS-СЦЕНАРИИ | запущено: {len(selected)}")
    print("=" * 72)
    passed = failed = 0
    for name, desc, func in selected:
        try:
            func(db)
            print(f"[PASS] {name:<32} {desc}")
            passed += 1
        except ScenarioError as exc:
            print(f"[FAIL] {name:<32} {desc}")
            print(f"       {exc}")
            failed += 1
        except Exception:
            print(f"[FAIL] {name:<32} {desc}")
            print(traceback.format_exc())
            failed += 1
    print("=" * 72)
    print(f"ИТОГ: {passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())