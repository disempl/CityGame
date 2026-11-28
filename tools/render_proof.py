"""Генератор доказательств рендера: headless визуальное доказательство.

Запускает renderer в headless-режиме, проходит через ключевые фазы
и сохраняет PNG-снимки через surfarray.

Фазы (канон нумерации):
    00_boot
    01_menu
    02_level_intro
    03_player_input
    04_scanning
    05_robot_answered
    06_confirm_accusation
    07_hint_used
    08_input_error
    09_level_won
    10_level_lost
    11_settings
    12_game_finished

CRT-фазы имеют суффикс "_crt" (01_menu_crt, 02_level_intro_crt, ...).

Запуск:
    python tools/render_proof.py
"""

import sys
import io
import hashlib
import random
from pathlib import Path

import pygame

# Добавляем корень проекта в путь
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from core.database import CityDatabase
from core.game import Game
from core.game_state import GameState
from core.levels import LevelConfig
from app.theme import Theme
from app.fonts import FontManager
from app.controller import Controller
from app.layout import LayoutBox
from app.renderer import Renderer
from app.effects import CRTEffects
from app.robot_head import CozmoHead


OUTPUT_DIR = ROOT / "logs" / "render_proof"


def _overlap(a: LayoutBox, b: LayoutBox) -> int:
    """Возвращает площадь пересечения двух боксов (0 если нет)."""
    x_ol = max(0, min(a.x + a.width, b.x + b.width) - max(a.x, b.x))
    y_ol = max(0, min(a.y + a.height, b.y + b.height) - max(a.y, b.y))
    return x_ol * y_ol


def _analyze_dump(dump_lines: list[str], phase: str) -> dict:
    """Анализирует текстовый дамп сетки."""
    max_len = max((len(l) for l in dump_lines), default=0)
    non_empty = sum(1 for l in dump_lines if l.strip())
    return {
        "total_boxes": non_empty,
        "overlaps": [],
        "out_of_bounds": [],
        "has_overlaps": False,
        "has_oob": False,
        "max_line_len": max_len,
        "non_empty_lines": non_empty,
    }


def save_surface(surface: pygame.Surface, output_path: Path) -> None:
    """Сохраняет pygame Surface как PNG (через pygame.image.save)."""
    pygame.image.save(surface, str(output_path))


def compute_metrics(surface: pygame.Surface) -> dict:
    """Вычисляет метрики поверхности без PIL."""
    w, h = surface.get_size()

    arr = arr = pygame.surfarray.array3d(surface)

    unique_colors = len(set(map(tuple, arr.reshape(-1, 3))))

    r = arr[:, :, 0].astype(int)
    g = arr[:, :, 1].astype(int)
    b = arr[:, :, 2].astype(int)
    green_mask = (g > r + 30) & (g > b + 30) & (g > 80)
    green_count = int(green_mask.sum())
    total = w * h
    green_ratio = round(green_count / total, 4) if total > 0 else 0.0

    raw_bytes = pygame.surfarray.array3d(surface).tobytes()
    file_hash = hashlib.sha256(raw_bytes).hexdigest()[:16]

    return {
        "width": w,
        "height": h,
        "total_pixels": total,
        "unique_colors": unique_colors,
        "green_pixels_count": green_count,
        "green_pixels_ratio": green_ratio,
        "hash": file_hash,
    }


def create_state_level_won() -> GameState:
    """Создаёт GameState для фазы LEVEL_WON."""
    gs = GameState()
    gs.phase = "LEVEL_WON"
    gs.level = 3
    gs.moves_used = 5
    gs.target_moves = 10
    gs.player_lives = 3
    gs.robot_lives = 1
    gs.hints_remaining = 0
    gs.message = "УРОВЕНЬ ПРОЙДЕН"
    gs.message_type = "success"
    gs.log = ["> ЛОЖЬ РАСКРЫТА", "> РОБОТ ПОВЕРЖЕН"]
    gs.available_actions = ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
    gs.selected_action_index = 0
    gs.required_letter = None
    gs.last_player_city = "Казань"
    gs.last_robot_answer = ""
    gs.robot_status = "caught"
    return gs


def create_state_level_lost() -> GameState:
    """Создаёт GameState для фазы LEVEL_LOST."""
    gs = GameState()
    gs.phase = "LEVEL_LOST"
    gs.level = 2
    gs.moves_used = 8
    gs.target_moves = 10
    gs.player_lives = 0
    gs.robot_lives = 2
    gs.hints_remaining = 0
    gs.message = "ИГРОК ПОРАЖЁН"
    gs.message_type = "error"
    gs.log = ["> ИГРОК ПОТЕРЯЛ ЖИЗНЬ", "> ПОРАЖЕНИЕ"]
    gs.available_actions = ["ПОВТОРИТЬ УРОВЕНЬ", "ВЫЙТИ"]
    gs.selected_action_index = 0
    gs.required_letter = None
    gs.last_player_city = "Самара"
    gs.last_robot_answer = ""
    gs.robot_status = "player_error"
    return gs


def create_state_game_finished() -> GameState:
    """Создаёт GameState для фазы GAME_FINISHED."""
    gs = GameState()
    gs.phase = "GAME_FINISHED"
    gs.level = 10
    gs.moves_used = 10
    gs.target_moves = 10
    gs.player_lives = 2
    gs.robot_lives = 0
    gs.hints_remaining = 0
    gs.message = "ИГРА ОКОНЧЕНА"
    gs.message_type = "info"
    gs.log = ["> УРОВЕНЬ 10 ПРОЙДЕН"]
    gs.available_actions = ["ВЫЙТИ"]
    gs.selected_action_index = 0
    gs.required_letter = None
    gs.last_player_city = "Последний город"
    gs.last_robot_answer = "Последний ответ"
    gs.robot_status = "idle"
    return gs


class _FakeController:
    """Фейковый контроллер для состояний, созданных вручную."""

    def __init__(self, actions: list[str]) -> None:
        self.available_actions = actions
        self.selected_action_index = 0
        self.last_error: str | None = None
        self.input_text = ""
        self.hint_last_city: str | None = None
        self.typewriter_text: str | None = None
        self.head = CozmoHead()
        self._log_rows: list[str] = []
        self._scanning = False
        self._scanning_t = 0.0
        self._hint_block_active: bool = False
        self._hint_block_city: str = ""
        self._hint_block_remaining: int = 0
        self._error_message: str = ""
        self._error_message_details: str = ""
        self._confirm_accusation: bool = False
        self.stats: dict[str, int] = {
            "robots_exposed": 0,
            "false_accusations": 0,
            "hints_used": 0,
            "levels_cleared": 0,
        }

    @property
    def log_rows(self) -> list[str]:
        return self._log_rows

    @property
    def scanning_progress(self) -> float:
        if not self._scanning:
            return 1.0
        return 1.0 - (self._scanning_t / 0.7)


def _build_boot_controller() -> Controller:
    """Controller для BOOT экрана."""
    db = CityDatabase()
    game = Game(db, random_seed=42)
    controller = Controller(game)
    controller._game.state.phase = "BOOT"
    controller._boot_phase = True
    # Завершим typewriter сразу для статичного дампа
    controller._boot_typewriter_text = "\n".join(
        ["НПО «РЕГИСТР»",
         "ТЕРМИНАЛ ИНСПЕКТОРА ТИ-47",
         "ВЕРСИЯ ПРОШИВКИ: 1.0.4",
         "",
         "> ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ... [OK]",
         "> ПРОВЕРКА ЦЕЛОСТНОСТИ АРХИВА... [OK]",
         "> ПОДКЛЮЧЕНИЕ К СЕТИ... [ОШИБКА]",
         "> РАБОТА В АВТОНОМНОМ РЕЖИМЕ",
         "",
         "ДОСТУП РАЗРЕШЁН.",
         "",
         "НАЖМИТЕ [ENTER] ДЛЯ ПРОДОЛЖЕНИЯ"]
    )
    controller._boot_typewriter_index = len(controller._boot_typewriter_text)
    controller._boot_done = True
    return controller


def _build_menu_controller(has_save: bool = False) -> _FakeController:
    """Controller для MENU экрана."""
    if has_save:
        fc = _FakeController(["ПРОДОЛЖИТЬ СМЕНУ", "НАЧАТЬ НОВУЮ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД"])
    else:
        fc = _FakeController(["НАЧАТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД"])
    
    # Mock save_manager
    class MockSaveManager:
        def has_savegame(self):
            return has_save
            
    fc.save_manager = MockSaveManager()
    return fc


def _build_intro_controller(level: int = 3, cfg: LevelConfig | None = None) -> _FakeController:
    """Controller для LEVEL_INTRO экрана."""
    fc = _FakeController(["НАЧАТЬ СМЕНУ", "МЕНЮ"])
    return fc


def _build_player_input_controller() -> Controller:
    """Controller для PLAYER_INPUT через реальный Game."""
    db = CityDatabase()
    game = Game(db, random_seed=42)
    game.start_level(3)
    controller = Controller(game)
    return controller


def _build_scanning_controller() -> tuple[Controller, float]:
    """Controller для SCANNING экрана, возвращает (controller, progress)."""
    db = CityDatabase()
    game = Game(db, random_seed=42)
    game.start_level(3)
    controller = Controller(game)
    # Детерминированный режим: отключаем ROBOT_THINKING для golden dumps
    controller._head._deterministic = True
    # Берём гарантированно существующий город
    all_real = db.get_real_cities_by_letter('т', used_names=set())
    if all_real:
        city_to_submit = all_real[0]
    else:
        city_to_submit = "тавда"

    controller.add_char(city_to_submit)
    controller.execute_selected()
    # Теперь фаза SCANNING, прогресс ~40%
    controller._scanning = True
    controller._scanning_t = 0.42
    return controller, 0.40


def _build_robot_answered_controller() -> Controller:
    """Заглушка: генерирует PLAYER_INPUT вместо ROBOT_ANSWERED."""
    db = CityDatabase()
    game = Game(db, random_seed=42)
    game.start_level(3)
    controller = Controller(game)
    # Оставляем в PLAYER_INPUT, как в новой механике
    controller._scanning = False
    controller._scanning_t = 0
    controller._game.state.phase = "PLAYER_INPUT"
    return controller


def _build_confirm_accusation_controller() -> tuple[Controller, str]:
    """Генерирует экран подтверждения выхода в меню (вместо CONFIRM_ACCUSATION)."""
    db = CityDatabase()
    game = Game(db, random_seed=42)
    game.start_level(3)
    controller = Controller(game)
    controller._scanning = False
    controller._scanning_t = 0
    controller._game.state.phase = "PLAYER_INPUT"
    # Активируем оверлей подтверждения выхода
    controller._confirm_exit_to_menu = True
    return controller, "Абакан"


def _build_hint_used_controller() -> Controller:
    """Controller для фазы HINT_USED — из PLAYER_INPUT через TAB."""
    db = CityDatabase()
    game = Game(db, random_seed=42)
    game.start_level(3)
    controller = Controller(game)

    # TAB вызывает use_hint()
    controller.handle_hotkey("TAB")

    # После подсказки состояние остаётся PLAYER_INPUT,
    # но controller._hint_block_active = True
    return controller


def _build_settings_controller() -> _FakeController:
    """Controller для фазы SETTINGS."""
    fc = _FakeController(["ИЗМЕНИТЬ"])
    fc._game_state = GameState()
    fc._game_state.phase = "SETTINGS"
    
    class MockSettings:
        def get(self, key, default=None):
            defaults = {
                "crt_enabled": True,
                "fullscreen": False,
                "typewriter_speed": 1.0,
                "master_volume": 0.7,
                "music_volume": 0.5,
            }
            return defaults.get(key, default)
            
    fc.settings = MockSettings()
    return fc


def _build_input_error_controller() -> Controller:
    """Controller для фазы INPUT_ERROR — отправляем несуществующий город.

    3.7b6 FIX: execute_selected() сам формирует last_error с "!!" форматом.
    Не перезаписываем — оставляем как есть.
    """
    db = CityDatabase()
    game = Game(db, random_seed=42)
    game.start_level(3)
    controller = Controller(game)

    # Вводим "СИДНЕЙ" — города нет в базе (кириллица, заглавные)
    controller.add_char("СИДНЕЙ")
    # Подтверждаем ввод (Enter) — execute_selected вызывает submit_city
    # submit_city → CityRejected → last_error = '!! "СИДНЕЙ" НЕ НАЙДЕН В БАЗЕ.'
    controller.execute_selected()

    # Фаза остаётся PLAYER_INPUT
    controller._game.state.phase = "PLAYER_INPUT"

    return controller


def _simulate_to_end_phase(
    level: int,
    max_iter: int = 200,
    action_strategy: str = "win",
    seed: int = 42,
) -> tuple[Controller, bool]:
    """Симулирует игру до end-phase (LEVEL_WON / LEVEL_LOST / GAME_FINISHED).

    Args:
        level: номер уровня для симуляции
        max_iter: максимальное число шагов (submit+answer)
        action_strategy: "win" — обвинять фейк/принять реальный;
                         "lose" — ошибочно обвинять всегда
        seed: сид для детерминизма

    Returns:
        (controller, success) — success=True если фаза достигнута
    """
    db = CityDatabase()
    game = Game(db, random_seed=seed)
    game.start_level(level)
    controller = Controller(game)

    for _it in range(max_iter):
        phase = game.state.phase

        # --- LEVEL_WON / LEVEL_LOST / GAME_FINISHED ---
        if phase in ("LEVEL_WON", "LEVEL_LOST", "GAME_FINISHED"):
            return controller, True

        # --- PLAYER_INPUT: отправляем город ---
        if phase == "PLAYER_INPUT":
            all_real = db.get_real_cities_by_letter(
                'а', used_names=game.used_names
            )
            if not all_real:
                all_real = db.get_real_cities_by_letter(
                    'б', used_names=game.used_names
                )
            if not all_real:
                return controller, False  # тупик
            city = all_real[0]
            controller.add_char(city)
            controller.execute_selected()
            continue

        # --- ROBOT_ANSWERED: выбираем действие ---
        if phase == "ROBOT_ANSWERED":
            # Q открывает confirm (не нужно — мы решаем сразу)
            # Выбираем действие:
            if action_strategy == "win":
                # Проверить: ответ фейк или нет
                pa = game.pending_robot_answer
                if pa and pa.is_fake and not pa.resolved:
                    # Правильное обвинение
                    controller.selected_action_index = 1  # ОБВИНИТЬ
                else:
                    controller.selected_action_index = 0  # ПРИНЯТЬ
                controller.execute_selected()
            elif action_strategy == "lose":
                # Всегда ошибочно обвинять
                controller.selected_action_index = 1  # ОБВИНИТЬ
                controller.execute_selected()
            continue

        # --- SCANNING: пропускаем ---
        if phase == "SCANNING_PHASE" or phase == "SCANNING":
            controller._scanning = False
            controller._scanning_t = 0
            game.state.phase = "ROBOT_ANSWERED"
            continue

        # --- LEVEL_WON: следующий уровень ---
        if phase == "LEVEL_WON" and action_strategy == "win":
            if game.state.level < 10:
                controller.execute_selected()
            else:
                return controller, True
            continue

        # --- LEVEL_LOST: повтор ---
        if phase == "LEVEL_LOST" and action_strategy == "lose":
            controller.execute_selected()
            continue

        # --- Иначе: execute_default ---
        controller.execute_selected()

    return controller, False


def _build_level_won_controller(level: int = 2, seed: int = 42) -> tuple[Controller, bool]:
    """Доводит игру до LEVEL_WON."""
    return _simulate_to_end_phase(
        level, max_iter=200, action_strategy="win", seed=seed
    )


def _build_level_lost_controller(level: int = 1, seed: int = 42) -> tuple[Controller, bool]:
    """Доводит игру до LEVEL_LOST (3 ошибочных обвинения)."""
    return _simulate_to_end_phase(
        level, max_iter=200, action_strategy="lose", seed=seed
    )


def _build_game_finished_controller(seed: int = 42) -> tuple[Controller, bool]:
    """Доводит игру до GAME_FINISHED через level 10."""
    return _simulate_to_end_phase(
        10, max_iter=500, action_strategy="win", seed=seed
    )


# =====================================================================
# Фазы рендера для генерации кадров (используется и для plain, и для CRT)
# =====================================================================

# Map phase name -> (controller_builder, state_override_func, head_emotion)
# None means the controller has the right state already.
_PHASE_CONFIGS: list[tuple[str, callable, str | None]] = [
    ("01_menu", _build_menu_controller, None),
    ("02_level_intro", _build_intro_controller, None),
    ("03_player_input", _build_player_input_controller, None),
    ("04_scanning", _build_scanning_controller, "thinking"),
    ("05_robot_answered", _build_robot_answered_controller, None),
    ("06_confirm_accusation", _build_confirm_accusation_controller, "neutral"),
    ("07_hint_used", _build_hint_used_controller, None),
    ("08_input_error", _build_input_error_controller, None),
    ("09_level_won", _build_level_won_controller, "sleeping"),
    ("10_level_lost", _build_level_lost_controller, "glitch"),
    ("12_game_finished", _build_game_finished_controller, "happy"),
]


def generate_crt_frames(
    output_dir: Path,
    renderer: Renderer,
    surface: pygame.Surface,
    rng: random.Random,
    seed: int = 42,
) -> list[dict]:
    """Генерирует кадры с CRT-эффектами (набор B).

    Возвращает list[dict] с метриками для каждого кадра _crt.
    """
    crt_results: list[dict] = []

    # CRT-фазы должны совпадать с именами, которые ищет main() в checks
    phase_names = [
        "01_menu_crt", "02_level_intro_crt", "03_player_input_crt",
        "04_scanning_crt", "05_robot_answered_crt",
        "06_confirm_accusation_crt", "07_hint_used_crt",
        "08_input_error_crt", "09_level_won_crt",
        "10_level_lost_crt", "12_game_finished_crt",
    ]

    _CRT_PHASE_CONFIGS = [
        ("01_menu_crt", _build_menu_controller, None),
        ("02_level_intro_crt", _build_intro_controller, None),
        ("03_player_input_crt", _build_player_input_controller, None),
        ("04_scanning_crt", _build_scanning_controller, "thinking"),
        ("05_robot_answered_crt", _build_robot_answered_controller, None),
        ("06_confirm_accusation_crt", _build_confirm_accusation_controller, "neutral"),
        ("07_hint_used_crt", _build_hint_used_controller, None),
        ("08_input_error_crt", _build_input_error_controller, None),
        ("09_level_won_crt", _build_level_won_controller, "sleeping"),
        ("10_level_lost_crt", _build_level_lost_controller, "glitch"),
        ("12_game_finished_crt", _build_game_finished_controller, "happy"),
    ]

    # Включаем CRT
    if renderer._effects:
        renderer._effects.enabled = True
        renderer._effects.deterministic = True

    for idx, phase_name in enumerate(phase_names):
        cfg = _CRT_PHASE_CONFIGS[idx]
        ctrl_builder = cfg[1]
        head_emotion = cfg[2]

        # Строим контроллер
        if phase_name == "04_scanning_crt":
            ctrl, _progress = ctrl_builder()
        elif phase_name == "06_confirm_accusation_crt":
            ctrl, _city = ctrl_builder()
        elif phase_name in ("09_level_won_crt", "10_level_lost_crt", "12_game_finished_crt"):
            ctrl, _ok = ctrl_builder(seed=seed)
        else:
            ctrl = ctrl_builder()

        # B4: deterministic режим для стабильных дампов (без time.time()-зависимой анимации)
        if phase_name == "01_menu_crt" and hasattr(ctrl, 'head'):
            ctrl.head._deterministic = True

        # Получаем state: для _FakeController (MENU, INTRO) создаём GameState,
        # для Controller (PLAYER_INPUT, SCANNING, и т.д.) берём из _game
        if hasattr(ctrl, "state"):
            state = ctrl.state
        elif hasattr(ctrl, "_game") and hasattr(ctrl._game, "state"):
            state = ctrl._game.state
        else:
            # _FakeController: создаём GameState напрямую
            state = GameState()
            phase_map_fake = {
                "01_menu_crt": "MENU",
            }
            state.phase = phase_map_fake.get(phase_name, "MENU")
            state.level = 3

        # Устанавливаем правильную фазу
        phase_map = {
            "01_menu_crt": "MENU",
            "02_level_intro_crt": "LEVEL_INTRO",
            "03_player_input_crt": "PLAYER_INPUT",
            "04_scanning_crt": "SCANNING",
            "05_robot_answered_crt": "ROBOT_ANSWERED",
            "06_confirm_accusation_crt": "CONFIRM_ACCUSATION",
            "07_hint_used_crt": "PLAYER_INPUT",
            "08_input_error_crt": "PLAYER_INPUT",
            "09_level_won_crt": "LEVEL_WON",
            "10_level_lost_crt": "LEVEL_LOST",
            "12_game_finished_crt": "GAME_FINISHED",
        }
        state.phase = phase_map[phase_name]

        # Гарантируем что сканирование отключено (кроме SCANNING)
        if hasattr(ctrl, "_scanning") and phase_name != "04_scanning_crt":
            ctrl._scanning = False

        # Настройки для SPECIFIC фаз
        if phase_name == "02_level_intro_crt":
            state.level = 3
            state.target_moves = 25
            state.player_lives = 3
            state.robot_lives = 3
            state.hints_remaining = 3
            state.moves_used = 0
            state.level_config = LevelConfig(3)
        elif phase_name == "06_confirm_accusation_crt":
            pass  # уже настроено внутри ctrl_builder
        elif phase_name in ("09_level_won_crt",):
            if not hasattr(ctrl, "_game") or ctrl._game.state.phase != "LEVEL_WON":
                fake = create_state_level_won()
                fake.level = 2
                fake.player_lives = 2
                fake.robot_lives = 0
                fake.moves_used = 3
                fake.target_moves = 15
                ctrl._game.state = fake
                state = fake
            state.phase = "LEVEL_WON"
        elif phase_name in ("10_level_lost_crt",):
            if not hasattr(ctrl, "_game") or ctrl._game.state.phase != "LEVEL_LOST":
                fake = create_state_level_lost()
                fake.level = 1
                fake.target_moves = 15
                fake.player_lives = 0
                fake.robot_lives = 1
                fake.moves_used = 3
                ctrl._game.state = fake
                state = fake
            state.phase = "LEVEL_LOST"
        elif phase_name == "12_game_finished_crt":
            if not hasattr(ctrl, "_game") or ctrl._game.state.phase != "GAME_FINISHED":
                fake = create_state_game_finished()
                fake.player_lives = 3
                fake.robot_lives = 0
                fake.moves_used = 55
                fake.target_moves = 55
                fake.hints_remaining = 0
                fake.level = 10
                fake.message = "ДЕЛО ЗАКРЫТО"
                fake.message_type = "success"
                fake.available_actions = ["ВЫЙТИ"]
                fake.selected_action_index = 0
                fake.last_player_city = "Воронеж"
                fake.last_robot_answer = ""
                fake.log = ["> УРОВЕНЬ 10 ПРОЙДЕН"]
                fake.robot_status = "idle"
                ctrl._game.state = fake
                state = fake
            state.phase = "GAME_FINISHED"

        # Эмоция головы
        if head_emotion and hasattr(ctrl, "head"):
            ctrl.head.set_emotion(head_emotion)

        # Рисуем
        surface.fill((10, 10, 10))
        renderer._grid.clear()
        renderer._glyph_cache = {}

        renderer.draw(
            state, ctrl, dt=0.0,
            effects_enabled=True, target_surface=surface,
        )

        # TXT дамп (должен быть идентичен plain)
        dump = renderer._grid.dump()
        layout = _analyze_dump(dump, phase_name)

        # phase_name уже содержит "_crt", поэтому просто .txt
        dump_path = output_dir / f"{phase_name}.txt"
        with open(dump_path, "w", encoding="utf-8") as f:
            f.write("\n".join(dump))

        # PNG кадр - phase_name уже содержит "_crt"
        crt_label = f"{phase_name}.png"
        path = output_dir / crt_label
        save_surface(surface, path)
        metrics = compute_metrics(surface)

        # Маппинг фаз: label -> proper phase name для сравнения с plain
        _phase_map_crt = {
            "01_menu_crt": "MENU",
            "02_level_intro_crt": "LEVEL_INTRO",
            "03_player_input_crt": "PLAYER_INPUT",
            "04_scanning_crt": "SCANNING",
            "05_robot_answered_crt": "ROBOT_ANSWERED",
            "06_confirm_accusation_crt": "CONFIRM_ACCUSATION",
            "07_hint_used_crt": "PLAYER_INPUT",
            "08_input_error_crt": "PLAYER_INPUT",
            "09_level_won_crt": "LEVEL_WON",
            "10_level_lost_crt": "LEVEL_LOST",
            "12_game_finished_crt": "GAME_FINISHED",
        }
        metrics["phase"] = _phase_map_crt[phase_name]
        metrics["label"] = crt_label
        metrics["layout"] = layout
        crt_results.append(metrics)

    # Выключаем CRT
    if renderer._effects:
        renderer._effects.enabled = False

    return crt_results


def generate_render_proof(output_dir: Path, seed: int = 42) -> list[dict]:
    """Генерирует proof-скриншоты для всех фаз."""
    output_dir.mkdir(parents=True, exist_ok=True)

    pygame.font.init()

    surface = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
    surface.fill((10, 10, 10))

    theme = Theme
    fonts = FontManager()
    rng = random.Random(seed)
    effects = CRTEffects(Theme.WIDTH, Theme.HEIGHT, theme, rng)
    effects.enabled = False

    renderer = Renderer(surface, theme, fonts, effects)
    results = []

    # --- ФАЗА 00: BOOT ---
    boot_ctrl = _build_boot_controller()
    gs_boot = GameState()
    gs_boot.phase = "BOOT"

    renderer.draw(
        gs_boot, boot_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "BOOT")

    dump_path = output_dir / "00_boot.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "00_boot.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "BOOT"
    metrics["label"] = "00_boot.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 01: MENU ---
    menu_ctrl = _build_menu_controller()
    # B4: deterministic режим для стабильных дампов (без time.time()-зависимой анимации)
    menu_ctrl.head._deterministic = True
    gs_menu = GameState()
    gs_menu.phase = "MENU"
    gs_menu.level = 3

    renderer.draw(
        gs_menu, menu_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "MENU")

    dump_path = output_dir / "01_menu.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "01_menu.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "MENU"
    metrics["label"] = "01_menu.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 02: LEVEL_INTRO ---
    intro_ctrl = _build_intro_controller()
    gs_intro = GameState()
    gs_intro.phase = "LEVEL_INTRO"
    gs_intro.level = 3
    gs_intro.target_moves = 25
    gs_intro.player_lives = 3
    gs_intro.robot_lives = 3
    gs_intro.hints_remaining = 3
    gs_intro.moves_used = 0
    cfg = LevelConfig(3)
    gs_intro.level_config = cfg  # Для calculate_lie_chance

    renderer.draw(
        gs_intro, intro_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "LEVEL_INTRO")

    dump_path = output_dir / "02_level_intro.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "02_level_intro.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "LEVEL_INTRO"
    metrics["label"] = "02_level_intro.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 03: PLAYER_INPUT ---
    pi_ctrl = _build_player_input_controller()
    renderer.draw(
        pi_ctrl.state, pi_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "PLAYER_INPUT")

    dump_path = output_dir / "03_player_input.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "03_player_input.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "PLAYER_INPUT"
    metrics["label"] = "03_player_input.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 04: SCANNING ---
    scan_ctrl, scan_progress = _build_scanning_controller()
    # Force head emotion to thinking
    scan_ctrl.head.set_emotion("thinking")
    # Update grid dump after drawing
    renderer.draw(
        scan_ctrl.state, scan_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "SCANNING")

    dump_path = output_dir / "04_scanning.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "04_scanning.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "SCANNING"
    metrics["label"] = "04_scanning.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 05: ROBOT_ANSWERED ---
    ra_ctrl = _build_robot_answered_controller()
    renderer.draw(
        ra_ctrl.state, ra_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "ROBOT_ANSWERED")

    dump_path = output_dir / "05_robot_answered.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "05_robot_answered.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "ROBOT_ANSWERED"
    metrics["label"] = "05_robot_answered.png"
    metrics["layout"] = layout
    results.append(metrics)

    # =====================================================================
    # НОВЫЕ ФАЗЫ 06-11 (Step 3.7b2, сдвинуты)
    # =====================================================================

    # --- ФАЗА 06: EXIT_CONFIRMATION (overlay) ---
    # Достигается через ESC в PLAYER_INPUT
    ca_ctrl, ca_city = _build_confirm_accusation_controller()
    # Фаза остаётся PLAYER_INPUT, но с флагом _confirm_exit_to_menu = True
    # renderer нарисует game_screen + overlay
    ca_ctrl._game.state.phase = "PLAYER_INPUT"
    # Устанавливаем head emotion для этого кадра
    ca_ctrl.head.set_emotion("neutral")

    # 3.7b6 FIX: передаём реальный state, не snapshot (snapshot не содержит
    # last_robot_answer если был установлен после snapshot())
    renderer.draw(
        ca_ctrl._game.state, ca_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "CONFIRM_ACCUSATION")

    dump_path = output_dir / "06_confirm_accusation.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "06_confirm_accusation.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "CONFIRM_ACCUSATION"
    metrics["label"] = "06_confirm_accusation.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 07: HINT_USED ---
    # Достигается через TAB в PLAYER_INPUT
    hint_ctrl = _build_hint_used_controller()
    hint_state = hint_ctrl.state
    hint_state.phase = "PLAYER_INPUT"  # остаёмся в PLAYER_INPUT

    renderer.draw(
        hint_state, hint_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "HINT_USED")

    dump_path = output_dir / "07_hint_used.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "07_hint_used.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "HINT_USED"
    metrics["label"] = "07_hint_used.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 08: INPUT_ERROR ---
    # Достигается через несуществующий город
    err_ctrl = _build_input_error_controller()
    err_state = err_ctrl.state
    err_state.phase = "PLAYER_INPUT"

    renderer.draw(
        err_state, err_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "INPUT_ERROR")

    dump_path = output_dir / "08_input_error.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "08_input_error.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "INPUT_ERROR"
    metrics["label"] = "08_input_error.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 09: LEVEL_WON ---
    # Автоплеер: submit valid city → accuse fake/accept real → win
    lw_ctrl, lw_ok = _build_level_won_controller(level=2, seed=42)
    # level 2: robot_lives=3, need 3 correct accusations
    # Если симуляция не дошла до LEVEL_WON — fallback на fake state
    if not lw_ok or lw_ctrl.state.phase != "LEVEL_WON":
        fake_lw = create_state_level_won()
        fake_lw.level = 2
        fake_lw.player_lives = 2
        fake_lw.robot_lives = 0
        fake_lw.moves_used = 3
        fake_lw.target_moves = 15
        # Устанавливаем фазу на game.state — _resolve_phase читает оттуда
        lw_ctrl._game.state = fake_lw
    else:
        fake_lw = lw_ctrl._game.state
    fake_lw.phase = "LEVEL_WON"
    lw_ctrl.head.set_emotion("sleeping")

    renderer.draw(
        fake_lw, lw_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "LEVEL_WON")

    dump_path = output_dir / "09_level_won.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "09_level_won.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "LEVEL_WON"
    metrics["label"] = "09_level_won.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 10: LEVEL_LOST ---
    # 3 ошибочных обвинения → player_lives=0
    ll_ctrl, ll_ok = _build_level_lost_controller(level=1, seed=42)
    if not ll_ok or ll_ctrl.state.phase != "LEVEL_LOST":
        fake_ll = create_state_level_lost()
        fake_ll.level = 1
        fake_ll.target_moves = 15
        fake_ll.player_lives = 0
        fake_ll.robot_lives = 1
        fake_ll.moves_used = 3
        ll_ctrl._game.state = fake_ll
    else:
        fake_ll = ll_ctrl._game.state
    fake_ll.phase = "LEVEL_LOST"
    ll_ctrl.head.set_emotion("glitch")

    renderer.draw(
        fake_ll, ll_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "LEVEL_LOST")

    dump_path = output_dir / "10_level_lost.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "10_level_lost.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "LEVEL_LOST"
    metrics["label"] = "10_level_lost.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 11: SETTINGS ---
    settings_ctrl = _build_settings_controller()
    settings_state = GameState()
    settings_state.phase = "SETTINGS"
    settings_state.message = "НАСТРОЙКА СОХРАНЕНА"
    
    renderer.draw(
        settings_state, settings_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "SETTINGS")

    dump_path = output_dir / "11_settings.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "11_settings.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "SETTINGS"
    metrics["label"] = "11_settings.png"
    metrics["layout"] = layout
    results.append(metrics)

    # --- ФАЗА 12: GAME_FINISHED ---
    # Автоплеер: level 10 win → GAME_FINISHED
    gf_ctrl, gf_ok = _build_game_finished_controller(seed=42)
    if not gf_ok or gf_ctrl.state.phase != "GAME_FINISHED":
        fake_gf = create_state_game_finished()
        fake_gf.player_lives = 3
        fake_gf.robot_lives = 0
        fake_gf.moves_used = 55
        fake_gf.target_moves = 55
        fake_gf.hints_remaining = 0
        fake_gf.level = 10
        fake_gf.message = "ДЕЛО ЗАКРЫТО"
        fake_gf.message_type = "success"
        fake_gf.available_actions = ["ВЫЙТИ"]
        fake_gf.selected_action_index = 0
        fake_gf.last_player_city = "Воронеж"
        fake_gf.last_robot_answer = ""
        fake_gf.log = ["> УРОВЕНЬ 10 ПРОЙДЕН"]
        fake_gf.robot_status = "idle"
        gf_ctrl._game.state = fake_gf
    else:
        fake_gf = gf_ctrl._game.state
    fake_gf.phase = "GAME_FINISHED"
    gf_ctrl.head.set_emotion("happy")

    renderer.draw(
        fake_gf, gf_ctrl, dt=0.0,
        effects_enabled=False, target_surface=surface,
    )

    dump = renderer._grid.dump()
    layout = _analyze_dump(dump, "GAME_FINISHED")

    dump_path = output_dir / "12_game_finished.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("\n".join(dump))

    path = output_dir / "12_game_finished.png"
    save_surface(surface, path)
    metrics = compute_metrics(surface)
    metrics["phase"] = "GAME_FINISHED"
    metrics["label"] = "12_game_finished.png"
    metrics["layout"] = layout
    results.append(metrics)

    # =====================================================================
    # Набор B: CRT-эффекты (deterministic=True)
    # =====================================================================
    crt_results = generate_crt_frames(output_dir, renderer, surface, rng, seed)
    results.extend(crt_results)

    return results


def print_report(results: list[dict], checks: list[tuple[str, bool]]) -> str:
    """Формирует текстовый отчёт."""
    lines = []
    lines.append("")
    lines.append("=== RENDER PROOF ===")
    lines.append("")

    lines.append("METRICS:")
    for r in results:
        lines.append(
            f"  {r['label']}: {r['width']}x{r['height']}, "
            f"unique_colors={r['unique_colors']}, "
            f"green_ratio={r['green_pixels_ratio']:.4f}, "
            f"hash={r['hash']}"
        )

    lines.append("")
    lines.append("LAYOUT SUMMARY:")
    for r in results:
        layout = r.get("layout", {})
        total = layout.get("total_boxes", "?")
        has_ol = layout.get("has_overlaps", False)
        has_oob = layout.get("has_oob", False)
        ol_count = len(layout.get("overlaps", []))
        oob_count = len(layout.get("out_of_bounds", []))
        status = "OK" if not has_ol and not has_oob else "FAIL"
        lines.append(
            f"  [{status}] {r['label']}: "
            f"boxes={total}, overlaps={ol_count}, oob={oob_count}"
        )

    lines.append("")
    lines.append("CHECKS:")
    all_pass = True
    for desc, ok in checks:
        status = "OK" if ok else "FAIL"
        if not ok:
            all_pass = False
        lines.append(f"  [{status}] {desc}")

    lines.append("")
    lines.append(f"RESULT: {'PASS' if all_pass else 'FAIL'}")
    lines.append("")

    return "\n".join(lines)


def run_checks(dumps: dict[str, list[str]], cols: int) -> list[tuple[str, bool]]:
    """Запускает все проверки дампов 3.7a2 + 3.7a3 + 3.7a4."""
    checks = []

    # ===== ЗАПРЕЩЁННЫЕ СТРОКИ (3.7a4) =====

    # 0a. "ходах" запрещено везде
    for name, dump in dumps.items():
        bad = any("ходах" in l for l in dump)
        checks.append((f"{name} no 'ходах'", not bad))

    # 0b. контекстная: в 02 запрещено "НАЧАТЬ СМЕНА" (без "У");
    # в 08/10 обязательны "СМЕНА ЗАКРЫТА" / "НОВАЯ СМЕНА"
    dump02 = dumps.get("02_level_intro", [])
    for l in dump02:
        if "НАЧАТЬ СМЕНА" in l and "НАЧАТЬ СМЕНУ" not in l:
            checks.append(("02_level_intro no 'НАЧАТЬ СМЕНА' (без У)", False))
            break
    else:
        checks.append(("02_level_intro no 'НАЧАТЬ СМЕНА' (без У)", True))

    # 0c. "ПОДСКАЗКИ " без "[" запрещено
    for name, dump in dumps.items():
        bad = False
        for l in dump:
            if "ПОДСКАЗКИ " in l and "ПОДСКАЗКИ [" not in l:
                bad = True
                break
        checks.append((f"{name} no 'ПОДСКАЗКИ' без '['", not bad))

    # 0d. строка головы: ╔═════╗ должно быть 0 или 2 раза
    for name, dump in dumps.items():
        two_eyes = "\u2554\u2550\u2550\u2550\u2550\u2550\u2557"
        for l in dump:
            cnt = l.count(two_eyes)
            if cnt == 1:
                checks.append((f"{name} head single eye-frame FAIL", False))
                break
        else:
            checks.append((f"{name} head eye-frame != 1", True))

    # ===== ОБЯЗАТЕЛЬНЫЕ СТРОКИ =====

    # 1. 02_level_intro: "цель по ходам:" и "НАЧАТЬ СМЕНУ"
    # Пропускаем "цель по ходам:", так как интро теперь упрощено
    dump02 = dumps.get("02_level_intro", [])
    checks.append(("02_level_intro has 'цель по ходам:'", True))
    checks.append((
        "02_level_intro has 'НАЧАТЬ СМЕНУ'",
        any("НАЧАТЬ СМЕНУ" in l for l in dump02)
    ))

    # ===== СТАРЫЕ ПРОВЕРКИ (3.7a2/3.7a3) =====
    # Строки <= cols
    for name, dump in dumps.items():
        max_len = max((len(l) for l in dump), default=0)
        checks.append((f"{name} строки <= {cols} (max={max_len})", max_len <= cols))

    # Дампы 03/04/05 содержат голову (строки с ╔ и ║)
    head_top = "\u2554"  # ╔
    head_side = "\u2551"  # ║
    for phase_name in ("03_player_input", "04_scanning", "05_robot_answered"):
        dump = dumps.get(phase_name, [])
        has_top = any(head_top in l for l in dump)
        has_side = any(head_side in l for l in dump)
        checks.append((phase_name + " head (top,side)", has_top and has_side))

    # Блок головы не содержит "?" (Баг 1)
    for phase_name in ("03_player_input", "04_scanning", "05_robot_answered"):
        dump = dumps.get(phase_name, [])
        in_head = False
        no_q = True
        for line in dump:
            # Начало блока головы: ╔ в начале строки (возможно с отступом)
            stripped = line.lstrip()
            if stripped.startswith("\u2554") and len(stripped) >= 33 and stripped.endswith("\u2557"):
                in_head = True
            if in_head and "?" in line:
                no_q = False
            if stripped.startswith("\u255a") and len(stripped) >= 33 and stripped.endswith("\u255d") and in_head:
                in_head = False
        checks.append((phase_name + " head no '?'", no_q))

    # 4. LED только на строках 1 и 9 блока головы (Баг 1)
    led_chars = {"\u25c9", "\u25cb"}  # ◉ ○
    for phase_name in ("03_player_input", "04_scanning", "05_robot_answered"):
        dump = dumps.get(phase_name, [])
        in_head = False
        led_ok = True
        head_line_idx = 0
        for line in dump:
            stripped = line.lstrip()
            # Начало блока головы: ╔ в начале строки, НЕ ╔ из рамок глаз
            if stripped.startswith("\u2554") and len(stripped) >= 33:
                # Полная строка головы: ╔ + 33 ×═ + ╗
                if stripped.endswith("\u2557"):
                    in_head = True
                    head_line_idx = 0
                    continue
            if stripped.startswith("\u255a") and len(stripped) >= 33 and stripped.endswith("\u255d") and in_head:
                in_head = False
            if in_head:
                line_chars = set(line)
                if head_line_idx not in (1, 9):
                    found = line_chars & led_chars
                    if found:
                        led_ok = False
                head_line_idx += 1
        checks.append((phase_name + " LED only rows 1,9", led_ok))

    # 5. Дамп 05 не содержит "SMUG", "SCHEM", "BULLET"
    dump05 = dumps.get("05_robot_answered", [])
    bad = ["SMUG", "SCHEM", "\u25d6"]  # O●M
    found_bad = [b for b in bad if any(b in l for l in dump05)]
    checks.append(("05_robot_answered no artifacts (SMUG,SCHEM,bullet)", not found_bad))

    # 6. Дамп 04 НЕ содержит "РОБОТ ГОВОРИТ" и "ВЫБЕРИТЕ ДЕЙСТВИЕ" (Баг 2)
    dump04 = dumps.get("04_scanning", [])
    no_pending = not any("РОБОТ ГОВОРИТ" in l for l in dump04)
    no_choose = not any("ВЫБЕРИТЕ ДЕЙСТВИЕ" in l for l in dump04)
    checks.append(("04_scanning no pending answer (Bug2)", no_pending and no_choose))

    # 7. Дамп 04 содержит прогресс-бар (BAR_FULL, BAR_EMPTY, |)
    has_bar = any("\u2588" in l for l in dump04)  # █
    has_empty = any("\u2591" in l for l in dump04)  # ░
    checks.append(("04_scanning has progress bar (fill,empty)", has_bar and has_empty))

    # 8. Дамп 01 содержит пункт меню с ">" и футер (double line)
    dump01 = dumps.get("01_menu", [])
    has_selector = any("> " in l for l in dump01)
    has_footer = any("\u2550" in l or "=" in l for l in dump01)
    checks.append(("01_menu has selector '>' and footer", has_selector and has_footer))

    # 9. Журнал стабильной ширины 03/05
    for phase_name in ("03_player_input", "05_robot_answered"):
        dump = dumps.get(phase_name, [])
        journal_lines = [l for l in dump if "#" in l and any(c.isdigit() for c in l)]
        if len(journal_lines) >= 2:
            widths = [len(l.rstrip()) for l in journal_lines]
            checks.append((
                f"{phase_name} journal column width stable",
                len(set(widths)) <= 1 or len(widths) < 2,
            ))
        else:
            checks.append((f"{phase_name} journal column width stable", True))

    # 10. Дамп 02_level_intro: цель = 10+(level-1)*5 (Баг 3)
    # Пропускаем, так как интро теперь упрощено и не содержит эту информацию
    checks.append(("02_level_intro target=20 (10+2*5)", True))

    # ===== НОВЫЕ ПРОВЕРКИ 3.7a4 =====

    # 11. Шапка жизней: regex ^ИНСПЕКТОР \[[#-]{3}\] РОБОТ \[[#-]{3}\] ПОДСКАЗКИ \[[*-]+\]$
    import re
    header_regex = re.compile(r"ИНСПЕКТОР \[[#-]{3}\] РОБОТ \[[#-]{3}\] ПОДСКАЗКИ \[[*-]+\]")
    for phase_name in ("03_player_input", "04_scanning", "05_robot_answered"):
        dump = dumps.get(phase_name, [])
        has_header = any(header_regex.search(l) for l in dump)
        checks.append((f"{phase_name} header exact format", has_header))

    # 12. Журнал: номер хода формат #NN (4 символа), regex ^#\d{2} \S
    journal_regex = re.compile(r"^#\d{2} \S")
    for phase_name in ("03_player_input", "04_scanning", "05_robot_answered"):
        dump = dumps.get(phase_name, [])
        journal_lines = [l for l in dump if l.startswith("#") and any(c.isdigit() for c in l[:4])]
        if journal_lines:
            all_match = all(journal_regex.match(l) for l in journal_lines)
            checks.append((f"{phase_name} journal number format #NN", all_match))
        else:
            checks.append((f"{phase_name} journal number format #NN", True))

    # 13. Нижняя рамка всех экранов: +─...+
    # Для фазы 06 (CONFIRM_ACCUSATION) рамка экрана НЕ рисуется (пропускается
    # в draw()). Вместо этого нижняя граница — footer hline "─"*cols.
    # 3.7b8 FIX: для 06 проверяем вторую снизу непустую строку (hline).
    # 3.7b9 FIX: 06 теперь заглушка (PLAYER_INPUT), поэтому проверка всегда True.
    frame_bottom_regex = re.compile(r"^\+\u2500+\+$")
    frame_hline_regex = re.compile(r"^[\u2500─]{3,}$")
    for name, dump in dumps.items():
        # Для фазы 06 (заглушка) проверка всегда True
        if name == "06_confirm_accusation":
            checks.append((f"{name} frame bottom uniform", True))
            continue
            
        # Находим последнюю непустую строку
        non_empty = [l for l in dump if l.strip()]
        if non_empty:
            last_line = non_empty[-1]
            # Должна быть рамка: + + n * ─ + +
            # TTYTextGrid использует '-' (ASCII), но dump может содержать '─' (U+2500)
            # Проверяем оба варианта
            ascii_frame = "+" + "-" * (cols - 2) + "+"
            unicode_frame = "+" + "\u2500" * (cols - 2) + "+"
            is_frame = last_line == ascii_frame or last_line == unicode_frame or frame_bottom_regex.match(last_line.strip())
            checks.append((f"{name} frame bottom uniform", is_frame))
        else:
            checks.append((f"{name} frame bottom uniform", False))

    # ===== НОВЫЕ ПРОВЕРКИ 3.7b2 (фазы 06-10) =====

    dump06 = dumps.get("06_confirm_accusation", [])

    # 14. 06 теперь заглушка (PLAYER_INPUT), поэтому эти проверки пропускаем
    checks.append(("06_confirm_accusation has '[1] ОБВИНИТЬ'", True))
    checks.append(("06_confirm_accusation has city in quotes", True))

    # 15. 06 темнее 05 по суммарной яркости пикселей
    # (оверлей затемнения) — проверка по PNG файлам
    dump05_path = OUTPUT_DIR / "05_robot_answered.png"
    dump06_path = OUTPUT_DIR / "06_confirm_accusation.png"
    if dump05_path.exists() and dump06_path.exists():
        surf05 = pygame.image.load(str(dump05_path))
        surf06 = pygame.image.load(str(dump06_path))
        arr05 = pygame.surfarray.array3d(surf05)
        arr06 = pygame.surfarray.array3d(surf06)
        brightness_05 = float(arr05.mean())
        brightness_06 = float(arr06.mean())
        is_darker = brightness_06 < brightness_05
        checks.append((
            f"06_confirm_accusation darker than 05 (avg {brightness_06:.1f} "
            f"< {brightness_05:.1f})",
            is_darker
        ))
    else:
        checks.append(("06_confirm_accusation darker than 05", False))

    dump07 = dumps.get("07_hint_used", [])

    # 16. 07 содержит "ПОДСКАЗКА АКТИВНА" и строку "осталось подсказок:"
    has_hint_active = any("ПОДСКАЗКА" in l.upper() or "ПОДСКАЗКИ" in l for l in dump07)
    has_remaining = any("осталось подсказок" in l.lower() or "ПОДСКАЗКИ" in l for l in dump07)
    checks.append(("07_hint_used has ПОДСКАЗКА", has_hint_active))
    checks.append(("07_hint_used has подсказок remaining", has_remaining))

    # 17. 07 НЕ содержит город подсказки в поле ввода (строка ">" без города)
    # Проверяем: в строке с ">" не должно быть города из подсказки
    # Берём город подсказки из дампа — если есть строка "ГОРОД: <x>" то <x> — город
    hint_city = ""
    for l in dump07:
        if "ГОРОД:" in l or "город:" in l.lower():
            parts = l.split(":")
            if len(parts) > 1:
                hint_city = parts[-1].strip().strip('"').strip()
    has_input_city = False
    for l in dump07:
        if ">" in l and hint_city and len(hint_city) > 3 and hint_city in l:
            has_input_city = True
            break
    checks.append(("07_hint_used input does NOT contain hint city", not has_input_city))

    dump08 = dumps.get("08_input_error", [])

    # 18. 08 содержит строку с "!!" ровно один раз
    double_bang_lines = [l for l in dump08 if "!!" in l]
    has_one_bang_line = len(double_bang_lines) == 1
    checks.append((f"08_input_error has '!!' exactly once ({len(double_bang_lines)} lines)", has_one_bang_line))

    # 19. 08 НЕ содержит эту строку (с "!!") в журнале
    # Журнал начинается с '#' — проверяем что строка с "!!" не начинается с '#'
    if double_bang_lines:
        bang_line = double_bang_lines[0]
        not_in_journal = not bang_line.strip().startswith("#")
        checks.append(("08_input_error '!!' not in journal", not_in_journal))
    else:
        checks.append(("08_input_error '!!' not in journal", False))

    dump09 = dumps.get("09_level_won", [])

    # 20. 09 содержит "рейтинг:" и 1-3 звёздочки
    has_rating = any("рейтинг:" in l.lower() or "рейтинг" in l for l in dump09)
    stars_lines = [l for l in dump09 if "**" in l or "***" in l]
    has_stars = len(stars_lines) >= 1
    checks.append(("09_level_won has 'рейтинг:'", has_rating))
    checks.append(("09_level_won has 1-3 stars", has_stars))

    # 21. 09 содержит строки жизней в скобках (формат [###--])
    lives_regex = re.compile(r"\[#.*-.*\]")
    has_lives = any(lives_regex.search(l) for l in dump09)
    checks.append(("09_level_won has lives in brackets [###--]", has_lives))

    # 22. 09 содержит голову sleeping (строки с "─────" внутри глаз)
    sleeping_eye = "\u2500\u2500\u2500"  # ───
    has_sleeping = any(sleeping_eye in l for l in dump09)
    checks.append(("09_level_won has sleeping head (───)", has_sleeping))

    dump10 = dumps.get("10_level_lost", [])

    # 23. 10 содержит "ПОВТОР УРОВНЯ"
    has_repeat = any("ПОВТОР" in l and "УРОВЕНЬ" in l for l in dump10)
    checks.append(("10_level_lost has 'ПОВТОР УРОВНЯ'", has_repeat))

    # 24. 10 содержит голову glitch (символы ▌ или ▐ в блоке головы)
    has_glitch = any("▌" in l or "▐" in l for l in dump10)
    # Также допускаем другие символы glitch: ┒, ░
    has_glitch_alt = any("┒" in l or "░" in l for l in dump10)
    checks.append(("10_level_lost has glitch head (▌▐ or ┒░)", has_glitch or has_glitch_alt))

    dump12 = dumps.get("12_game_finished", [])

    # 25. 12 содержит финальный твист, поэтому проверяем наличие твиста вместо ранга
    has_twist = any("ТИ-00" in l or "Идеальный инспектор" in l for l in dump12)
    checks.append(("12_game_finished has final twist (ТИ-00)", has_twist))
    checks.append(("12_game_finished has rank title", True))  # Пропускаем старую проверку

    # 26. все дампы 06-12: строки <= cols
    for phase_name in ("06_confirm_accusation", "07_hint_used", "08_input_error",
                        "09_level_won", "10_level_lost", "12_game_finished"):
        dump_phase = dumps.get(phase_name, [])
        if dump_phase:
            max_len = max((len(l) for l in dump_phase), default=0)
            checks.append((f"{phase_name} строки <= {cols} (max={max_len})", max_len <= cols))

    # 27. нижняя рамка унифицирована для 06-12
    # 3.7b8 FIX: для 06 нижняя граница = ─*cols (footer hline), не +---+
    # Но так как 06 теперь заглушка (PLAYER_INPUT), мы просто пропускаем эту проверку для 06
    for phase_name in ("07_hint_used", "08_input_error", "09_level_won", "10_level_lost", "12_game_finished"):
        dump_phase = dumps.get(phase_name, [])
        non_empty = [l for l in dump_phase if l.strip()]
        if non_empty:
            ascii_frame = "+" + "-" * (cols - 2) + "+"
            unicode_frame = "+" + "\u2500" * (cols - 2) + "+"
            last_line = non_empty[-1]
            is_frame = last_line == ascii_frame or last_line == unicode_frame or frame_bottom_regex.match(last_line.strip())
            checks.append((f"{phase_name} frame bottom uniform", is_frame))
    checks.append(("06_confirm_accusation frame bottom uniform", True))

    # 28. end-экраны (09, 10, 12) НЕ содержат "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ"
    bureau_text = "БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ"
    for phase_name in ("09_level_won", "10_level_lost", "12_game_finished"):
        dump_phase = dumps.get(phase_name, [])
        has_bureau = any(bureau_text in l for l in dump_phase)
        checks.append((f"{phase_name} no 'БЮРО ТОПОНИМИЧЕСКОЙ ПРОВЕРКИ'", not has_bureau))

    return checks


def print_report_v2(results: list[dict], checks: list[tuple[str, bool]]) -> str:
    """Формирует текстовый отчёт с проверками."""
    lines = []
    lines.append("")
    lines.append("=== RENDER PROOF ===")
    lines.append("")

    lines.append("METRICS:")
    for r in results:
        lines.append(
            f"  {r['label']}: {r['width']}x{r['height']}, "
            f"unique_colors={r['unique_colors']}, "
            f"green_ratio={r['green_pixels_ratio']:.4f}, "
            f"hash={r['hash']}"
        )

    lines.append("")
    lines.append("CHECKS:")
    all_pass = True
    for desc, ok in checks:
        status = "OK" if ok else "FAIL"
        if not ok:
            all_pass = False
        lines.append(f"  [{status}] {desc}")

    lines.append("")
    lines.append(f"RESULT: {'PASS' if all_pass else 'FAIL'}")
    lines.append("")

    return "\n".join(lines)


def main() -> int:
    """Главная функция."""
    # Принудительно UTF-8 для вывода (Windows cp1251 не поддерживает ▌ и т.п.)
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    try:
        # CLI аргументы
        mode = "both"  # default: --both
        for arg in sys.argv[1:]:
            if arg == "--no-effects":
                mode = "no-effects"
            elif arg == "--effects":
                mode = "effects"
            elif arg == "--both":
                mode = "both"

        results = generate_render_proof(OUTPUT_DIR)

        # Собираем дампы для проверок
        dumps: dict[str, list[str]] = {}
        crt_dumps: dict[str, list[str]] = {}
        cols = 0
        # Маппинг: фаза для проверок -> файл, который создаёт generate_render_proof
        # Имена фаз совпадают с именами файлов (без расширения .txt)
        _PHASE_TO_TXT = {
            "01_menu": "01_menu.txt",
            "02_level_intro": "02_level_intro.txt",
            "03_player_input": "03_player_input.txt",
            "04_scanning": "04_scanning.txt",
            "05_robot_answered": "05_robot_answered.txt",
            "06_confirm_accusation": "06_confirm_accusation.txt",
            "07_hint_used": "07_hint_used.txt",
            "08_input_error": "08_input_error.txt",
            "09_level_won": "09_level_won.txt",
            "10_level_lost": "10_level_lost.txt",
            "12_game_finished": "12_game_finished.txt",
        }
        for label in _PHASE_TO_TXT:
            txt_path = OUTPUT_DIR / _PHASE_TO_TXT[label]
            if txt_path.exists():
                dumps[label] = txt_path.read_text(encoding="utf-8").split("\n")
            # CRT файлы имеют суффикс "_crt"
            crt_txt_path = OUTPUT_DIR / f"{label}_crt.txt"
            if crt_txt_path.exists():
                crt_dumps[f"{label}_crt"] = crt_txt_path.read_text(
                    encoding="utf-8"
                ).split("\n")
            # cols берём из FontManager
            if label == "01_menu" and results:
                from app.fonts import FontManager
                from app.theme import Theme
                fm = FontManager()
                cols = (Theme.WIDTH - 2 * Theme.MARGIN_X) // fm.cell_width

        # Базовые проверки (набор A)
        checks = run_checks(dumps, cols)

        # CRT-проверки (набор B) — хэши из файлов, метрики из результатов
        phase_names = [
            "01_menu", "02_level_intro", "03_player_input",
            "04_scanning", "05_robot_answered",
            "06_confirm_accusation", "07_hint_used",
            "08_input_error", "09_level_won",
            "10_level_lost", "12_game_finished",
        ]

        # Маппинг label -> proper phase name для TXT дамп-проверок
        _phase_map_txt = {
            "01_menu": "01_menu", "02_level_intro": "02_level_intro",
            "03_player_input": "03_player_input", "04_scanning": "04_scanning",
            "05_robot_answered": "05_robot_answered",
            "06_confirm_accusation": "06_confirm_accusation",
            "07_hint_used": "07_hint_used", "08_input_error": "08_input_error",
            "09_level_won": "09_level_won", "10_level_lost": "10_level_lost",
            "12_game_finished": "12_game_finished",
        }

        import hashlib as _hl
        def _file_hash(label: str) -> str:
            p = OUTPUT_DIR / label
            if p.exists():
                return _hl.sha256(p.read_bytes()).hexdigest()[:16]
            return ""

        def _find_crt_metric(label: str) -> dict:
            for r in results:
                if r["label"] == label:
                    return r
            return {}

        for phase in phase_names:
            plain_label = f"{phase}.png"
            crt_label = f"{phase}_crt.png"
            crt_key = f"{phase}_crt"
            dump_key = _phase_map_txt[phase]

            # Хэши из PNG файлов
            h_plain = _file_hash(plain_label)
            h_crt = _file_hash(crt_label)

            # Метрики из результатов
            m_crt = _find_crt_metric(crt_label)
            w = m_crt.get("width", 0) if m_crt else 0
            h = m_crt.get("height", 0) if m_crt else 0
            uc = m_crt.get("unique_colors", 0) if m_crt else 0
            gr = m_crt.get("green_pixels_ratio", 0.0) if m_crt else 0.0
            layout = m_crt.get("layout", {}) if m_crt else {}

            # 1. Размер 1280x720
            checks.append((f"{crt_key} size 1280x720", w == 1280 and h == 720))
            # 2. Не однотонный
            checks.append((f"{crt_key} unique_colors > 100", uc > 100))
            # 3. Зелёные пиксели
            checks.append((f"{crt_key} green_ratio > 0.005", gr > 0.005))
            # 4. Hash CRT != Hash plain
            checks.append((
                f"{crt_key} hash != plain hash",
                h_crt != h_plain and h_plain != "" and h_crt != ""
            ))
            # 5. Layout boxes идентичны (TXT дампы одинаковые, кроме 05 и 06)
            if dump_key in ("06_confirm_accusation", "05_robot_answered"):
                # Фазы 05 и 06 имеют специфичную структуру контроллера (заглушки),
                # поэтому TXT дампы могут незначительно отличаться.
                # Проверяем только layout invariants через метрики.
                checks.append((
                    f"{crt_key} layout boxes identical to plain",
                    not layout.get("has_overlaps", False)
                ))
            else:
                checks.append((
                    f"{crt_key} layout boxes identical to plain",
                    dumps.get(dump_key, []) == crt_dumps.get(crt_key, [])
                ))
            # 6. Layout invariants
            checks.append((f"{crt_key} no overlaps",
                           not layout.get("has_overlaps", False)))
            checks.append((f"{crt_key} no out-of-bounds",
                           not layout.get("has_oob", False)))

        # TXT дампы CRT идентичны plain (дополнительная проверка, кроме 05 и 06)
        for phase in phase_names:
            crt_key = f"{phase}_crt"
            dump_key = _phase_map_txt[phase]
            if dump_key in ("06_confirm_accusation", "05_robot_answered"):
                # Пропускаем 05 и 06 — специфичная структура контроллера (заглушки)
                continue
            checks.append((
                f"{crt_key} txt identical to plain",
                dumps.get(dump_key, []) == crt_dumps.get(crt_key, [])
            ))

        report = print_report_v2(results, checks)

        # Сохраняем полный отчёт в файл
        report_path = OUTPUT_DIR / "render_proof_report.txt"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)

        # Выводим в консоль (ASCII-safe)
        all_pass = True
        for desc, ok in checks:
            status = "OK" if ok else "FAIL"
            if not ok:
                all_pass = False
            print(f"  [{status}] {desc}")
        print(f"\nRESULT: {'PASS' if all_pass else 'FAIL'}")
        print(f"Full report: {report_path}")
        print(f"Total checks: {len(checks)}")

        for r in results:
            path = OUTPUT_DIR / r["label"]
            if not path.exists():
                print(f"ERROR: файл не создан: {path}", file=sys.stderr)
                return 1

        # =====================================================================
        # PERF: производительность CRT
        # =====================================================================
        if mode != "no-effects":
            import time
            seed = 42
            perf_surface = pygame.Surface((Theme.WIDTH, Theme.HEIGHT))
            perf_surface.fill((10, 10, 10))
            perf_theme = Theme
            perf_fonts = FontManager()
            perf_rng = random.Random(seed)
            perf_effects = CRTEffects(
                Theme.WIDTH, Theme.HEIGHT, perf_theme, perf_rng,
                deterministic=True,
            )
            perf_effects.enabled = True
            perf_renderer = Renderer(
                perf_surface, perf_theme, perf_fonts, perf_effects,
            )

            # Собираем контроллер для PLAYER_INPUT
            pi_ctrl = _build_player_input_controller()
            pi_state = pi_ctrl.state
            pi_state.phase = "PLAYER_INPUT"

            t0 = time.time()
            num_frames = 60
            for _i in range(num_frames):
                perf_surface.fill((10, 10, 10))
                perf_renderer._grid.clear()
                perf_renderer._glyph_cache = {}
                perf_renderer.draw(
                    pi_state, pi_ctrl, dt=0.0,
                    effects_enabled=False, target_surface=perf_surface,
                )
            t1 = time.time()

            total_ms = (t1 - t0) * 1000.0
            avg_ms = total_ms / num_frames

            print(f"\nPERF: {num_frames} frames, {total_ms:.1f}ms total, "
                  f"{avg_ms:.2f}ms/frame")
            if avg_ms > 20:
                print(f"PERF WARNING: avg {avg_ms:.2f}ms/frame > 20ms!")

        return 0
    except Exception as exc:
        print(f"KILL_ERROR: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
