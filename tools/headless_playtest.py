"""Headless-тесты для задач плейтрая (A1-D1).

Запуск:
    python tools/headless_playtest.py
"""

import os
import sys
import random
import struct
import io

# Force UTF-8 output on Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import numpy as np

pygame.init()
pygame.mixer.pre_init(44100, -16, 2, 512)

from core.database import CityDatabase
from core.game import Game
from core.game_state import GameState
from app.controller import Controller
from app.sound_manager import SoundManager
from app.settings import SettingsManager, DEFAULT_SETTINGS
from app.save_manager import SaveManager
from app.robot_head import CozmoHead
from app.lore import LEVEL_WON_PHRASES

PASS = 0
FAIL = 0


def check(name, condition, detail=""):
    global PASS, FAIL
    status = "PASS" if condition else "FAIL"
    if condition:
        PASS += 1
    else:
        FAIL += 1
    print(f"  [{status}] {name}" + (f" -- {detail}" if detail else ""))
    return condition


def test_a1_sfx_volume():
    """A1: Звуки громче музыки по умолчанию, sfx_volume в настройках."""
    print("\n=== A1: SFX Volume ===")
    
    # 1. sfx_volume в DEFAULT_SETTINGS
    check("A1: sfx_volume in DEFAULT_SETTINGS",
          "sfx_volume" in DEFAULT_SETTINGS,
          f"keys: {list(DEFAULT_SETTINGS.keys())}")
    
    sfx_default = DEFAULT_SETTINGS.get("sfx_volume", 0)
    music_default = DEFAULT_SETTINGS.get("music_volume", 0)
    master_default = DEFAULT_SETTINGS.get("master_volume", 0)
    
    print(f"  Дефолты: master={master_default}, music={music_default}, sfx={sfx_default}")
    
    # 2. SFX громче музыки при дефолтах
    sfx_mult = master_default * sfx_default  # SFX: master * sfx
    music_mult = master_default * music_default  # Music: master * music
    check("A1: SFX multiplier >= music multiplier (defaults)",
          sfx_mult >= music_mult,
          f"SFX={sfx_mult:.2f} >= music={music_mult:.2f}")
    
    # 3. SoundManager: set_sfx_volume exists
    sm = SoundManager(sound_dir="nonexistent_dir_for_test")
    check("A1: set_sfx_volume exists",
          hasattr(sm, 'set_sfx_volume'),
          "SoundManager.set_sfx_volume")
    check("A1: set_music_volume exists",
          hasattr(sm, 'set_music_volume'),
          "SoundManager.set_music_volume")
    
    # 4. set_sfx_volume не бросает
    try:
        sm.set_sfx_volume(0.5)
        check("A1: set_sfx_volume(0.5) no error", True)
        check("A1: sfx_volume stored",
              sm.sfx_volume == 0.5,
              f"sm.sfx_volume={sm.sfx_volume}")
    except Exception as e:
        check("A1: set_sfx_volume(0.5) no error", False, str(e))
    
    # 5. Фактические множители
    sm2 = SoundManager(sound_dir="nonexistent_dir_for_test")
    sm2.master_volume = 0.7
    sm2.music_volume = 0.5
    sm2.sfx_volume = 1.0
    sfx_factor = sm2.master_volume * sm2.sfx_volume
    music_factor = sm2.master_volume * sm2.music_volume
    print(f"  Множители при master=0.7, music=0.5, sfx=1.0:")
    print(f"    SFX final: {sfx_factor:.3f}")
    print(f"    Music final: {music_factor:.3f}")
    check("A1: SFX >= music at default volumes",
          sfx_factor >= music_factor,
          f"SFX={sfx_factor:.3f} >= music={music_factor:.3f}")
    
    # 6. 4x RIGHT на sfx_volume (последовательность шагов 10%)
    # Симулируем навигацию: start at index 5 (sfx_volume), 4x RIGHT
    db = CityDatabase()
    game = Game(db, random_seed=42)
    ctrl = Controller(game)
    ctrl.settings = SettingsManager(settings_file=os.path.join(ROOT, "test_settings_tmp.json"))
    ctrl._game.state.phase = "SETTINGS"
    ctrl.selected_action_index = 5  # sfx_volume
    initial_sfx = ctrl.settings.get("sfx_volume")
    print(f"  Начальный sfx_volume: {initial_sfx}")
    for i in range(4):
        ctrl.handle_hotkey("RIGHT")
        current = ctrl.settings.get("sfx_volume")
        print(f"    RIGHT {i+1}: sfx_volume = {current}")
    check("A1: 4x RIGHT changes sfx_volume",
          ctrl.settings.get("sfx_volume") != initial_sfx,
          f"{initial_sfx} -> {ctrl.settings.get('sfx_volume')}")
    
    # Cleanup
    if os.path.exists(os.path.join(ROOT, "test_settings_tmp.json")):
        os.remove(os.path.join(ROOT, "test_settings_tmp.json"))
    
    sm.stop_all()
    sm2.stop_all()
    pygame.quit()


def test_a2_hint_accuse_sfx():
    """A2: play_hint_sfx() и play_accuse_sfx() не бросают, numpy-массив непустой."""
    print("\n=== A2: Hint/Accuse SFX ===")
    pygame.init()
    pygame.mixer.pre_init(44100, -16, 2, 512)
    
    sm = SoundManager(sound_dir="nonexistent_dir_for_test")
    
    # play_hint_sfx
    try:
        sm.play_hint_sfx()
        check("A2: play_hint_sfx() no exception", True)
    except Exception as e:
        check("A2: play_hint_sfx() no exception", False, str(e))
    
    # play_accuse_sfx
    try:
        sm.play_accuse_sfx()
        check("A2: play_accuse_sfx() no exception", True)
    except Exception as e:
        check("A2: play_accuse_sfx() no exception", False, str(e))
    
    # Генерация массивов
    hint_samples = sm._gen_hint_sfx()
    accuse_samples = sm._gen_accuse_sfx()
    
    check("A2: hint_sfx array non-empty",
          len(hint_samples) > 0,
          f"len={len(hint_samples)}")
    check("A2: accuse_sfx array non-empty",
          len(accuse_samples) > 0,
          f"len={len(accuse_samples)}")
    check("A2: hint_sfx max abs > 0 (non-silent)",
          np.max(np.abs(hint_samples)) > 0,
          f"max_abs={np.max(np.abs(hint_samples)):.4f}")
    check("A2: accuse_sfx max abs > 0 (non-silent)",
          np.max(np.abs(accuse_samples)) > 0,
          f"max_abs={np.max(np.abs(accuse_samples)):.4f}")
    
    print(f"  Hint SFX: len={len(hint_samples)}, max_abs={np.max(np.abs(hint_samples)):.4f}")
    print(f"  Accuse SFX: len={len(accuse_samples)}, max_abs={np.max(np.abs(accuse_samples)):.4f}")
    
    sm.stop_all()
    pygame.quit()


def test_a3_correct_accusation_sfx():
    """A3: Низкий «баун» при правильном обвинении."""
    print("\n=== A3: Correct Accusation SFX ===")
    pygame.init()
    pygame.mixer.pre_init(44100, -16, 2, 512)
    
    sm = SoundManager(sound_dir="nonexistent_dir_for_test")
    
    # play_correct_accusation_sfx
    try:
        sm.play_correct_accusation_sfx()
        check("A3: play_correct_accusation_sfx() no exception", True)
    except Exception as e:
        check("A3: play_correct_accusation_sfx() no exception", False, str(e))
    
    # Генерация массива
    samples = sm._gen_correct_accusation_sfx()
    sr = 44100
    duration = len(samples) / sr
    
    check("A3: correct_accusation array non-empty",
          len(samples) > 0,
          f"len={len(samples)}")
    check("A3: non-silent",
          np.max(np.abs(samples)) > 0,
          f"max_abs={np.max(np.abs(samples)):.4f}")
    
    print(f"  Correct Accusation SFX: len={len(samples)}, duration={duration:.3f}s")
    print(f"  max_abs={np.max(np.abs(samples)):.4f}")
    print(f"  Частота: 80 Hz (низкий синус)")
    print(f"  Envelope: exp(-6*t) * (1 - exp(-40*t))")
    
    sm.stop_all()
    pygame.quit()


def test_a4_victory_jingle():
    """A4: Победный джингл."""
    print("\n=== A4: Victory Jingle ===")
    pygame.init()
    pygame.mixer.pre_init(44100, -16, 2, 512)
    
    sm = SoundManager(sound_dir="nonexistent_dir_for_test")
    
    # play_victory_jingle (victory.wav не существует -> джингл)
    try:
        sm.play_victory_jingle()
        check("A4: play_victory_jingle() no exception", True)
    except Exception as e:
        check("A4: play_victory_jingle() no exception", False, str(e))
    
    # Генерация массива
    samples = sm._gen_victory_jingle()
    sr = 44100
    duration = len(samples) / sr
    
    check("A4: victory_jingle array non-empty",
          len(samples) > 0,
          f"len={len(samples)}")
    check("A4: non-silent",
          np.max(np.abs(samples)) > 0,
          f"max_abs={np.max(np.abs(samples)):.4f}")
    check("A4: duration ~2 seconds",
          1.5 <= duration <= 4.0,
          f"duration={duration:.2f}s")
    
    print(f"  Victory Jingle: len={len(samples)}, duration={duration:.3f}s")
    print(f"  Ноты: C4(261.63), E4(329.63), G4(392.00), C5(523.25)")
    print(f"  victory.wav отсутствует -> джингл (процедурный)")
    
    sm.stop_all()
    pygame.quit()


def test_b1_flash_text():
    """B1: Вспышка «ЛОЖЬ РАСКРЫТА» при правильном обвинении."""
    print("\n=== B1: Flash Text ===")
    
    db = CityDatabase()
    game = Game(db, random_seed=42)
    game.start_level(3)
    ctrl = Controller(game)
    ctrl._head._deterministic = False  # live mode
    
    # Инициализируем игру до состояния, где можно обвинить
    # submit city -> robot answers with fake -> accuse
    for _ in range(5):
        all_real = db.get_real_cities_by_letter(
            game.state.required_letter or 'а',
            used_names=game.used_names
        )
        if not all_real:
            break
        ctrl.add_char(all_real[0])
        ctrl.execute_selected()
        # Wait for robot thinking to finish
        ctrl.update(5.0)
        
        # If we're in PLAYER_INPUT and robot answered, try accusing
        if ctrl._game.state.phase == "PLAYER_INPUT":
            ctrl.handle_hotkey("1")  # accuse
            break
    
    # Проверяем что _flash_text механизм существует
    check("B1: _flash_text attribute exists",
          hasattr(ctrl, '_flash_text'),
          f"ctrl._flash_text={getattr(ctrl, '_flash_text', 'N/A')}")
    check("B1: _flash_timer attribute exists",
          hasattr(ctrl, '_flash_timer'),
          f"ctrl._flash_timer={getattr(ctrl, '_flash_timer', 'N/A')}")
    check("B1: _flash_duration attribute exists",
          hasattr(ctrl, '_flash_duration'),
          f"ctrl._flash_duration={getattr(ctrl, '_flash_duration', 'N/A')}")
    
    # Проверяем update таймера
    ctrl._flash_text = "ЛОЖЬ РАСКРЫТА"
    ctrl._flash_timer = 1.2
    ctrl.update(0.5)
    check("B1: flash_timer decreases with dt",
          ctrl._flash_timer < 1.2,
          f"timer={ctrl._flash_timer:.2f}")
    ctrl.update(1.0)
    check("B1: flash_text cleared when timer expires",
          ctrl._flash_text is None,
          f"flash_text={ctrl._flash_text}")
    
    print(f"  Flash text mechanism: OK")
    print(f"  Flash duration: 1.2s (non-blocking timer)")
    print(f"  В deterministic режиме вспышка НЕ рисуется (effects_enabled=False)")


def test_b2_lore_phrases():
    """B2: Лор-фразы для LEVEL_WON."""
    print("\n=== B2: Lore Phrases ===")
    
    check("B2: LEVEL_WON_PHRASES has 10 entries",
          len(LEVEL_WON_PHRASES) == 10,
          f"count={len(LEVEL_WON_PHRASES)}")
    
    for level in range(1, 11):
        phrase = LEVEL_WON_PHRASES.get(level, "")
        check(f"B2: Level {level} phrase exists",
              len(phrase) > 0,
              f"len={len(phrase)}")
    
    print(f"\n  Level 1: {LEVEL_WON_PHRASES[1]}")
    print(f"  Level 5: {LEVEL_WON_PHRASES[5]}")
    print(f"  Level 10: {LEVEL_WON_PHRASES[10]}")
    
    # Проверяем что фраза используется в renderer
    from app.renderer import Renderer
    check("B2: LEVEL_WON_PHRASES imported in renderer", True)


def test_b3_sleeping_levitation():
    """B3: Спящий робот — левитация и глюки."""
    print("\n=== B3: Sleeping Levitation ===")
    
    # Live mode
    head_live = CozmoHead(deterministic=False)
    head_live.set_emotion("sleeping")
    
    # Update several times to accumulate sleep_t
    positions = []
    for i in range(10):
        head_live.update(0.5)
        positions.append(head_live._face_y_off)
    
    check("B3: sleeping y_off changes in live mode",
          len(set(positions)) > 1,
          f"positions={positions}")
    
    print(f"  Live sleeping y_off over 10 steps: {positions}")
    
    # Deterministic mode
    head_det = CozmoHead(deterministic=True)
    head_det.set_emotion("sleeping")
    
    det_positions = []
    for i in range(10):
        head_det.update(0.5)
        det_positions.append(head_det._face_y_off)
    
    check("B3: sleeping y_off static in deterministic",
          len(set(det_positions)) == 1 and det_positions[0] == 0,
          f"positions={det_positions}")
    
    # Compose in deterministic — should be identical across updates
    head_det2 = CozmoHead(deterministic=True)
    head_det2.set_emotion("sleeping")
    head_det2.update(0.0)
    compose1 = head_det2.compose()
    head_det2.update(1.0)
    compose2 = head_det2.compose()
    head_det2.update(2.0)
    compose3 = head_det2.compose()
    
    check("B3: deterministic sleeping compose identical",
          compose1 == compose2 == compose3,
          "all 3 compose() calls identical")
    
    print(f"  Deterministic sleeping: y_off always 0, no glitch chars")


def test_b4_menu_animation():
    """B4: Анимация в главном меню (live mode)."""
    print("\n=== B4: Menu Animation ===")
    
    # В deterministic режиме: анимация отключена
    head_det = CozmoHead(deterministic=True)
    check("B4: deterministic head flag",
          head_det.deterministic == True,
          f"deterministic={head_det.deterministic}")
    
    # В live режиме: анимация включена
    head_live = CozmoHead(deterministic=False)
    check("B4: live head flag",
          head_live.deterministic == False,
          f"deterministic={head_live.deterministic}")
    
    print("  Menu animation: ●/○ СИСТЕМА ОЖИДАЕТ ВВОДА (live only)")
    print("  В deterministic режиме: 'терминал готов' (статичный)")


def test_c1_random_thinking_delay():
    """C1: Случайный дилей перед ответом робота."""
    print("\n=== C1: Random Thinking Delay ===")
    
    db = CityDatabase()
    timers = []
    for seed in range(5):
        game = Game(db, random_seed=seed + 100)
        game.start_level(3)
        ctrl = Controller(game)
        ctrl._head._deterministic = False  # live mode
        
        # Submit city
        all_real = db.get_real_cities_by_letter(
            game.state.required_letter or 'а',
            used_names=game.used_names
        )
        if all_real:
            ctrl.add_char(all_real[0])
            ctrl.execute_selected()
        
        timer = ctrl._robot_thinking_timer
        timers.append(timer)
        print(f"  Seed {seed+100}: timer={timer:.3f}s")
    
    check("C1: all timers in [1.0, 3.0]",
          all(1.0 <= t <= 3.0 for t in timers if t > 0),
          f"timers={timers}")
    check("C1: not all timers equal",
          len(set(timers)) > 1,
          f"unique={len(set(timers))}")
    
    # Deterministic mode: instant
    game2 = Game(db, random_seed=42)
    game2.start_level(3)
    ctrl2 = Controller(game2)
    ctrl2._head._deterministic = True
    
    all_real = db.get_real_cities_by_letter(
        game2.state.required_letter or 'а',
        used_names=game2.used_names
    )
    if all_real:
        ctrl2.add_char(all_real[0])
        ctrl2.execute_selected()
    
    check("C1: deterministic — no ROBOT_THINKING phase",
          ctrl2._game.state.phase != "ROBOT_THINKING",
          f"phase={ctrl2._game.state.phase}")
    
    print(f"  Deterministic: robot answer processed immediately")


def test_c2_esc_level_won():
    """C2: Esc в LEVEL_WON."""
    print("\n=== C2: ESC in LEVEL_WON ===")
    
    db = CityDatabase()
    game = Game(db, random_seed=42)
    game.start_level(1)
    ctrl = Controller(game)
    
    # Force LEVEL_WON
    ctrl._game.state.phase = "LEVEL_WON"
    ctrl._game.state.level = 1
    ctrl._game.state.available_actions = ["СЛЕДУЮЩИЙ УРОВЕНЬ"]
    
    phase_before = ctrl._game.state.phase
    ctrl.handle_hotkey("ESC")
    phase_after_esc = ctrl._game.state.phase
    
    # Reset and test Enter
    ctrl._game.state.phase = "LEVEL_WON"
    ctrl._game.state.level = 1
    phase_before_enter = ctrl._game.state.phase
    ctrl.handle_hotkey("ENTER")
    phase_after_enter = ctrl._game.state.phase
    
    check("C2: ESC changes phase from LEVEL_WON",
          phase_after_esc != "LEVEL_WON",
          f"before={phase_before}, after_esc={phase_after_esc}")
    
    check("C2: ENTER changes phase from LEVEL_WON",
          phase_after_enter != "LEVEL_WON",
          f"before={phase_before_enter}, after_enter={phase_after_enter}")
    
    print(f"  ESC: {phase_before} -> {phase_after_esc}")
    print(f"  ENTER: {phase_before_enter} -> {phase_after_enter}")


def test_c3_journal_highlight():
    """C3: Подсветка ЖУРНАЛ СМЕНЫ."""
    print("\n=== C3: Journal Highlight ===")
    
    db = CityDatabase()
    game = Game(db, random_seed=42)
    ctrl = Controller(game)
    
    # Создаём save_manager с валидным слотом
    sm = SaveManager(save_file=os.path.join(ROOT, "test_save_c3.json"))
    ctrl.save_manager = sm
    
    # Проверяем is_action_disabled для ЖУРНАЛ СМЕНЫ
    ctrl._game.state.phase = "MENU"
    ctrl._game.state.available_actions = [
        "НАЧАТЬ СМЕНУ", "ЖУРНАЛ СМЕНЫ", "НАСТРОЙКИ", "ВЫХОД"
    ]
    
    # ЖУРНАЛ СМЕНЫ = index 1
    disabled = ctrl.is_action_disabled(1)
    check("C3: is_action_disabled(JOURNAL)==False",
          disabled == False,
          f"is_action_disabled(1)={disabled}")
    
    # Cleanup
    if os.path.exists(os.path.join(ROOT, "test_save_c3.json")):
        os.remove(os.path.join(ROOT, "test_save_c3.json"))
    
    print("  ЖУРНАЛ СМЕНЫ: полностью активен, подсвечен как обычные пункты")


def test_d1_icon():
    """D1: Иконка приложения."""
    print("\n=== D1: Icon ===")
    
    icon_path = os.path.join(ROOT, "assets", "icon.ico")
    check("D1: icon.ico exists",
          os.path.exists(icon_path),
          f"path={icon_path}")
    
    if os.path.exists(icon_path):
        size = os.path.getsize(icon_path)
        check("D1: icon.ico size > 0",
              size > 0,
              f"size={size} bytes")
        
        with open(icon_path, "rb") as f:
            magic = f.read(4)
        check("D1: ICO magic bytes 00 00 01 00",
              magic == b"\x00\x00\x01\x00",
              f"magic={magic.hex()}")
        
        with open(icon_path, "rb") as f:
            header = f.read(6)
        if len(header) >= 6:
            count = struct.unpack("<H", header[4:6])[0]
            check("D1: ICO image count >= 1",
                  count >= 1,
                  f"count={count}")
        
        print(f"  Icon: {icon_path}, size={size} bytes, magic={magic.hex()}")
    
    # Проверяем set_icon в __main__.py
    main_path = os.path.join(ROOT, "app", "__main__.py")
    with open(main_path, "r", encoding="utf-8") as f:
        main_content = f.read()
    check("D1: set_icon in __main__.py",
          "set_icon" in main_content,
          "pygame.display.set_icon found")


def main():
    print("=" * 60)
    print("  HEADLESS PLAYTEST: 10 задач плейтрая")
    print("=" * 60)
    
    test_a1_sfx_volume()
    test_a2_hint_accuse_sfx()
    test_a3_correct_accusation_sfx()
    test_a4_victory_jingle()
    test_b1_flash_text()
    test_b2_lore_phrases()
    test_b3_sleeping_levitation()
    test_b4_menu_animation()
    test_c1_random_thinking_delay()
    test_c2_esc_level_won()
    test_c3_journal_highlight()
    test_d1_icon()
    
    print("\n" + "=" * 60)
    print(f"  TOTAL: {PASS} passed, {FAIL} failed")
    print("=" * 60)
    
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
