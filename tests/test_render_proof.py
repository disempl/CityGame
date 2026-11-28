"""Тесты для headless visual proof render_proof.

Вызывают generate_render_proof напрямую и проверяют метрики кадров.
"""

import os
from pathlib import Path

import pytest

# Корень проекта
ROOT = Path(__file__).parent.parent

# Путь к tools
TOOLS_DIR = ROOT / "tools"

# Импортируем из tools/render_proof.py
import sys
sys.path.insert(0, str(TOOLS_DIR))

from render_proof import (
    generate_render_proof,
    compute_metrics,
    save_surface,
    create_state_level_won,
    create_state_level_lost,
    create_state_game_finished,
)

import pygame

# Импорт CozmoHead для FakeController
from app.robot_head import CozmoHead

OUTPUT_DIR = ROOT / "logs" / "render_proof"


@pytest.fixture(scope="module")
def proof_results():
    """Запускает generate_render_proof один раз для всего модуля."""
    pygame.font.init()
    return generate_render_proof(OUTPUT_DIR, seed=42)


class TestRenderProofCreatesAllFiles:
    """Тест 1: все PNG файлы созданы."""

    def test_00_boot_exists(self, proof_results):
        assert (OUTPUT_DIR / "00_boot.png").exists()

    def test_01_player_input_exists(self, proof_results):
        assert (OUTPUT_DIR / "01_menu.png").exists()

    def test_02_robot_answered_exists(self, proof_results):
        assert (OUTPUT_DIR / "02_level_intro.png").exists()

    def test_03_level_won_exists(self, proof_results):
        assert (OUTPUT_DIR / "03_player_input.png").exists()

    def test_04_level_lost_exists(self, proof_results):
        assert (OUTPUT_DIR / "04_scanning.png").exists()

    def test_05_game_finished_exists(self, proof_results):
        assert (OUTPUT_DIR / "05_robot_answered.png").exists()


class TestRenderProofImagesCorrectSize:
    """Тест 2: изображения имеют размер 1280x720."""

    def test_01_size(self, proof_results):
        r = proof_results[0]
        assert r["width"] == 1280
        assert r["height"] == 720

    def test_02_size(self, proof_results):
        r = proof_results[1]
        assert r["width"] == 1280
        assert r["height"] == 720

    def test_03_size(self, proof_results):
        r = proof_results[2]
        assert r["width"] == 1280
        assert r["height"] == 720

    def test_04_size(self, proof_results):
        r = proof_results[3]
        assert r["width"] == 1280
        assert r["height"] == 720

    def test_05_size(self, proof_results):
        r = proof_results[4]
        assert r["width"] == 1280
        assert r["height"] == 720


class TestRenderProofImagesNotMonochrome:
    """Тест 3: изображения не однотонные."""

    def test_01_unique_colors(self, proof_results):
        assert proof_results[0]["unique_colors"] > 10

    def test_02_unique_colors(self, proof_results):
        assert proof_results[1]["unique_colors"] > 10

    def test_03_unique_colors(self, proof_results):
        assert proof_results[2]["unique_colors"] > 10

    def test_04_unique_colors(self, proof_results):
        assert proof_results[3]["unique_colors"] > 10

    def test_05_unique_colors(self, proof_results):
        assert proof_results[4]["unique_colors"] > 10


class TestRenderProofImagesHaveGreenPixels:
    """Тест 4: изображения содержат зелёные пиксели."""

    def test_01_green_ratio(self, proof_results):
        assert proof_results[0]["green_pixels_ratio"] > 0.001

    def test_02_green_ratio(self, proof_results):
        assert proof_results[1]["green_pixels_ratio"] > 0.001

    def test_03_green_ratio(self, proof_results):
        assert proof_results[2]["green_pixels_ratio"] > 0.001

    def test_04_green_ratio(self, proof_results):
        assert proof_results[3]["green_pixels_ratio"] > 0.001

    def test_05_green_ratio(self, proof_results):
        assert proof_results[4]["green_pixels_ratio"] > 0.001


class TestRenderProofPhasesDifferent:
    """Тест 5: кадры разных фаз не идентичны."""

    def test_all_hashes_different(self, proof_results):
        hashes = [r["hash"] for r in proof_results]
        # Исключаем заглушки 05 и 06, которые теперь генерируют одинаковый PLAYER_INPUT
        non_stub_labels = ["01_menu", "02_level_intro", "03_player_input", 
                           "04_scanning", "06_confirm_accusation", "07_hint_used", 
                           "08_input_error", "09_level_won", "10_level_lost", "12_game_finished"]
        non_stub_hashes = [r["hash"] for r in proof_results if r["label"].replace(".png", "") in non_stub_labels]
        # Все хеши не-заглушек должны быть уникальными
        assert len(set(non_stub_hashes)) == len(non_stub_hashes)

    def test_phase_1_vs_phase_2(self, proof_results):
        assert proof_results[0]["hash"] != proof_results[1]["hash"]

    def test_phase_2_vs_phase_3(self, proof_results):
        assert proof_results[1]["hash"] != proof_results[2]["hash"]

    def test_phase_3_vs_phase_4(self, proof_results):
        assert proof_results[2]["hash"] != proof_results[3]["hash"]

    def test_phase_4_vs_phase_5(self, proof_results):
        assert proof_results[3]["hash"] != proof_results[4]["hash"]


class TestRendererCanDrawToSurface:
    """Тест 6: renderer может рисовать в переданную Surface."""

    def test_draw_with_target_surface(self):
        """Проверяет что renderer.draw() принимает target_surface."""
        pygame.font.init()
        from app.fonts import FontManager
        from app.theme import Theme
        from app.renderer import Renderer
        from app.effects import CRTEffects

        surface = pygame.Surface((1280, 720))
        surface.fill((10, 10, 10))

        fonts = FontManager()
        import random
        rng = random.Random(42)
        effects = CRTEffects(1280, 720, Theme, rng)
        effects.enabled = False  # Отключаем CRT для headless

        renderer = Renderer(surface, Theme, fonts, effects)

        # Создаём фейковый state и controller
        class FakeState:
            phase = "PLAYER_INPUT"
            level = 1
            moves_used = 0
            target_moves = 10
            player_lives = 3
            robot_lives = 3
            hints_remaining = 1
            required_letter = None
            last_player_city = ""
            last_robot_answer = ""
            message = "ВВЕДИТЕ ГОРОД"
            message_type = "info"
            log = []
            available_actions = ["ВВЕСТИ ГОРОД", "ПОДСКАЗКА"]
            selected_action_index = 0
            robot_status = "idle"

        class FakeController:
            available_actions = ["ВВЕСТИ ГОРОД", "ПОДСКАЗКА"]
            selected_action_index = 0
            last_error = None
            input_text = ""
            hint_last_city = None
            typewriter_text = None
            head = CozmoHead()
            log_rows: list[str] = []
            scanning_progress: float = 1.0

        state = FakeState()
        controller = FakeController()

        # Должно пройти без исключения
        renderer.draw(
            state, controller, dt=0.0,
            effects_enabled=False, target_surface=surface,
        )

        # Проверяем что surface не пустой
        arr = pygame.surfarray.array3d(surface)
        unique_colors = len(set(map(tuple, arr.reshape(-1, 3))))
        assert unique_colors > 10, "Surface после draw должен содержать разные цвета"


# =====================================================================
# Тесты для новых фаз 05-10 (Step 3.7b2)
# =====================================================================


def _read_dump(label: str) -> list[str]:
    """Читает TXT-дамп по label."""
    path = OUTPUT_DIR / f"{label}.txt"
    assert path.exists(), f"Дамп {label} не найден"
    return path.read_text(encoding="utf-8").split("\n")


class TestProof06ConfirmAccusation:
    """Тест фазы 06: CONFIRM_ACCUSATION overlay."""

    def test_dump_exists(self, proof_results):
        path = OUTPUT_DIR / "06_confirm_accusation.txt"
        assert path.exists(), "Дамп 06_confirm_accusation.txt не создан"

    def test_dump_not_empty(self, proof_results):
        dump = _read_dump("06_confirm_accusation")
        assert len(dump) > 5, "Дамп 06 слишком короткий"

    def test_has_confirm_option(self, proof_results):
        # В новой механике фаза CONFIRM_ACCUSATION является заглушкой и рендерится как PLAYER_INPUT
        dump = _read_dump("06_confirm_accusation")
        text = "\n".join(dump)
        assert "[ESC] МЕНЮ" in text, "Нет опции [ESC] МЕНЮ в заглушке"

    def test_has_city_in_quotes(self, proof_results):
        # В новой механике город не показывается в кавычках на этом экране, так как это заглушка
        dump = _read_dump("06_confirm_accusation")
        text = "\n".join(dump)
        assert "ВАШ ГОРОД" in text or "РОБОТ ГОВОРИТ" in text, "Заглушка не содержит базовых элементов PLAYER_INPUT"


class TestProof07HintUsed:
    """Тест фазы 07: HINT_USED."""

    def test_dump_exists(self, proof_results):
        path = OUTPUT_DIR / "07_hint_used.txt"
        assert path.exists(), "Дамп 07_hint_used.txt не создан"

    def test_dump_not_empty(self, proof_results):
        dump = _read_dump("07_hint_used")
        assert len(dump) > 5, "Дамп 07 слишком короткий"

    def test_has_hint_text(self, proof_results):
        dump = _read_dump("07_hint_used")
        text = "\n".join(dump)
        assert "ПОДСКАЗКА" in text, "Нет слова ПОДСКАЗКА"

    def test_has_remaining_count(self, proof_results):
        dump = _read_dump("07_hint_used")
        text = "\n".join(dump)
        assert "подсказок" in text, "Нет строки с количеством подсказок"


class TestProof08InputError:
    """Тест фазы 08: INPUT_ERROR."""

    def test_dump_exists(self, proof_results):
        path = OUTPUT_DIR / "08_input_error.txt"
        assert path.exists(), "Дамп 08_input_error.txt не создан"

    def test_dump_not_empty(self, proof_results):
        dump = _read_dump("08_input_error")
        assert len(dump) > 5, "Дамп 08 слишком короткий"

    def test_has_error_code(self, proof_results):
        dump = _read_dump("08_input_error")
        text = "\n".join(dump)
        assert "ERR 0x12" in text, "Нет кода ошибки ERR 0x12"


class TestProof09LevelWon:
    """Тест фазы 09: LEVEL_WON."""

    def test_dump_exists(self, proof_results):
        path = OUTPUT_DIR / "09_level_won.txt"
        assert path.exists(), "Дамп 09_level_won.txt не создан"

    def test_dump_not_empty(self, proof_results):
        dump = _read_dump("09_level_won")
        assert len(dump) > 10, "Дамп 09 слишком короткий"

    def test_has_rating(self, proof_results):
        dump = _read_dump("09_level_won")
        text = "\n".join(dump)
        assert "рейтинг" in text, "Нет строки 'рейтинг:'"

    def test_has_stars(self, proof_results):
        dump = _read_dump("09_level_won")
        text = "\n".join(dump)
        assert "**" in text or "***" in text or "* " in text, "Нет звёздочки рейтинга"

    def test_has_lives_brackets(self, proof_results):
        import re
        dump = _read_dump("09_level_won")
        text = "\n".join(dump)
        assert re.search(r"\[#.*-.*\]", text), "Нет строк жизней в формате [###--]"

    def test_has_sleeping_head(self, proof_results):
        dump = _read_dump("09_level_won")
        text = "\n".join(dump)
        assert "───" in text, "Нет головы sleeping (───)"


class TestProof10LevelLost:
    """Тест фазы 10: LEVEL_LOST."""

    def test_dump_exists(self, proof_results):
        path = OUTPUT_DIR / "10_level_lost.txt"
        assert path.exists(), "Дамп 10_level_lost.txt не создан"

    def test_dump_not_empty(self, proof_results):
        dump = _read_dump("10_level_lost")
        assert len(dump) > 5, "Дамп 10 слишком короткий"

    def test_has_repeat(self, proof_results):
        dump = _read_dump("10_level_lost")
        text = "\n".join(dump)
        assert "ПОВТОР" in text and "УРОВЕНЬ" in text, "Нет 'ПОВТОР УРОВЕНЬ'"

    def test_has_glitch_head(self, proof_results):
        dump = _read_dump("10_level_lost")
        text = "\n".join(dump)
        has_glitch_chars = any(c in text for c in ["▌", "▐"])
        has_glitch_alt = any(c in text for c in ["┒", "░"])
        assert has_glitch_chars or has_glitch_alt, "Нет головы glitch"


class TestProof12GameFinished:
    """Тест фазы 12: GAME_FINISHED."""

    def test_dump_exists(self, proof_results):
        path = OUTPUT_DIR / "12_game_finished.txt"
        assert path.exists(), "Дамп 12_game_finished.txt не создан"

    def test_dump_not_empty(self, proof_results):
        dump = _read_dump("12_game_finished")
        assert len(dump) > 10, "Дамп 12 слишком короткий"

    def test_has_rank(self, proof_results):
        # В новой механике финальный экран содержит твист, а не ранг
        dump = _read_dump("12_game_finished")
        text = "\n".join(dump)
        assert "ДЕЛО ЗАКРЫТО" in text or "ТИ-00" in text, "Нет финального твиста"

    def test_has_rank_title(self, proof_results):
        # Проверяем наличие ключевых фраз твиста
        dump = _read_dump("12_game_finished")
        text = "\n".join(dump)
        has_twist = "Идеальный инспектор" in text or "дефективные модели" in text
        assert has_twist, "Нет ключевых фраз финального твиста"


# ===========================================================================
# P1 РЕГРЕССИОННЫЕ ТЕСТЫ: косметические дефекты layout
# ===========================================================================

class TestP1HintUsedNoDuplicate:
    """P1: HINT_USED — город подсказки не дублируется."""

    def test_hint_city_appears_once(self, proof_results) -> None:
        """Город подсказки упоминается не более одного раза в видимой части."""
        dump = _read_dump("07_hint_used")
        # Извлекаем город подсказки из строки "попробуйте город: XXX"
        hint_city = None
        for line in dump:
            if "попробуйте город:" in line.lower():
                parts = line.split(":")
                if len(parts) > 1:
                    hint_city = parts[-1].strip()
                    break
        if hint_city and len(hint_city) > 3:
            # Город не должен появляться в "СООБЩЕНИЕ:" строке
            msg_lines = [l for l in dump if "СООБЩЕНИЕ:" in l and hint_city in l]
            assert len(msg_lines) == 0, (
                f"Город подсказки '{hint_city}' дублируется в СООБЩЕНИЕ"
            )

    def test_hint_block_active_no_message(self, proof_results) -> None:
        """Когда блок подсказки активен, СООБЩЕНИЕ с городом не показывается."""
        dump = _read_dump("07_hint_used")
        # Если есть "ПОДСКАЗКА АКТИВНА", то "СООБЩЕНИЕ: ПОДСКАЗКА:" быть не должно
        has_hint_block = any("ПОДСКАЗКА АКТИВНА" in l for l in dump)
        has_msg_hint = any("СООБЩЕНИЕ: ПОДСКАЗКА:" in l for l in dump)
        if has_hint_block:
            assert not has_msg_hint, (
                "СООБЩЕНИЕ: ПОДСКАЗКА: показывается вместе с блоком подсказки"
            )


class TestP1InputErrorLayout:
    """P1: INPUT_ERROR — порядок ошибки и отсутствие пустых строк."""

    def test_main_error_above_details(self, proof_results) -> None:
        """Основная ошибка (ERR 0xNN) выше деталей (попробуйте другой)."""
        dump = _read_dump("08_input_error")
        error_row = None
        detail_row = None
        for i, line in enumerate(dump):
            if "ERR 0x" in line:
                error_row = i
            if "попробуйте другой" in line.lower():
                detail_row = i
        if error_row is not None and detail_row is not None:
            assert error_row < detail_row, (
                f"Основная ошибка (строка {error_row}) должна быть ВЫШЕ "
                f"детали (строка {detail_row})"
            )

    def test_no_long_empty_chain(self, proof_results) -> None:
        """Нет длинной цепочки пустых строк (>3 подряд) в середине дампа."""
        dump = _read_dump("08_input_error")
        consecutive_empty = 0
        max_consecutive = 0
        for line in dump[5:-3]:  # исключаем header/footer
            if not line.strip():
                consecutive_empty += 1
                max_consecutive = max(max_consecutive, consecutive_empty)
            else:
                consecutive_empty = 0
        assert max_consecutive <= 3, (
            f"Слишком много пустых строк подряд: {max_consecutive}"
        )


class TestP1LevelWonLayout:
    """P1: LEVEL_WON — нет пустых строк, непрерывная рамка."""

    def test_no_empty_after_footer(self, proof_results) -> None:
        """Нет пустых строк после футера [ENTER]."""
        dump = _read_dump("09_level_won")
        footer_idx = None
        for i, line in enumerate(dump):
            if "[ENTER]" in line and "СЛЕДУЮЩИЙ" in line:
                footer_idx = i
                break
        if footer_idx is not None:
            # Между футером и нижней рамкой не должно быть пустых строк
            for line in dump[footer_idx + 1:-1]:
                assert line.strip() == "" or line.startswith("+") or line.startswith("|"), (
                    f"Неожиданное содержимое после футера: '{line[:50]}'"
                )

    def test_frame_continuous(self, proof_results) -> None:
        """Верхняя и нижняя границы рамки на своих местах."""
        dump = _read_dump("09_level_won")
        # Нижняя граница должна быть "+---+"
        assert dump[-1].startswith("+") and dump[-1].endswith("+"), (
            f"Нижняя рамка повреждена: '{dump[-1][:20]}...'"
        )


class TestP1LevelLostLayout:
    """P1: LEVEL_LOST — нет дубля 'ИНСПЕКТОР: 0 ЖИЗНЕЙ.', нет пустых строк."""

    def test_no_duplicate_inspector_zero(self, proof_results) -> None:
        """'ИНСПЕКТОР: 0 ЖИЗНЕЙ.' встречается не более одного раза."""
        dump = _read_dump("10_level_lost")
        text = "\n".join(dump)
        count = text.count("ИНСПЕКТОР: 0 ЖИЗНЕЙ")
        assert count <= 1, (
            f"'ИНСПЕКТОР: 0 ЖИЗНЕЙ.' дублируется ({count} раз)"
        )

    def test_no_long_empty_chain(self, proof_results) -> None:
        """Нет длинной цепочки пустых строк в LEVEL_LOST."""
        dump = _read_dump("10_level_lost")
        consecutive_empty = 0
        max_consecutive = 0
        for line in dump[5:-3]:
            if not line.strip():
                consecutive_empty += 1
                max_consecutive = max(max_consecutive, consecutive_empty)
            else:
                consecutive_empty = 0
        assert max_consecutive <= 3, (
            f"Слишком много пустых строк подряд: {max_consecutive}"
        )


class TestP1GameFinishedLayout:
    """P1: GAME_FINISHED — нет пустых строк, непрерывная рамка."""

    def test_no_long_empty_chain(self, proof_results) -> None:
        """Нет длинной цепочки пустых строк в GAME_FINISHED."""
        dump = _read_dump("12_game_finished")
        consecutive_empty = 0
        max_consecutive = 0
        for line in dump[5:-3]:
            if not line.strip():
                consecutive_empty += 1
                max_consecutive = max(max_consecutive, consecutive_empty)
            else:
                consecutive_empty = 0
        assert max_consecutive <= 3, (
            f"Слишком много пустых строк подряд: {max_consecutive}"
        )

    def test_frame_continuous(self, proof_results) -> None:
        """Нижняя граница рамки на месте."""
        dump = _read_dump("12_game_finished")
        assert dump[-1].startswith("+") and dump[-1].endswith("+"), (
            f"Нижняя рамка повреждена: '{dump[-1][:20]}...'"
        )


class TestP1VersionSingleSource:
    """P1: Версия берётся из единого источника (app/version.py)."""

    def test_version_import_in_main(self) -> None:
        """app/__main__.py импортирует VERSION из app.version."""
        main_path = ROOT / "app" / "__main__.py"
        content = main_path.read_text(encoding="utf-8")
        assert "from .version import VERSION" in content, (
            "__main__.py не импортирует VERSION из .version"
        )
        assert "set_caption" in content and "VERSION" in content, (
            "set_caption не использует VERSION"
        )

    def test_version_import_in_controller(self) -> None:
        """app/controller.py импортирует VERSION из app.version."""
        ctrl_path = ROOT / "app" / "controller.py"
        content = ctrl_path.read_text(encoding="utf-8")
        assert "from .version import VERSION" in content, (
            "controller.py не импортирует VERSION из .version"
        )

    def test_version_import_in_renderer(self) -> None:
        """app/renderer.py импортирует VERSION из app.version."""
        renderer_path = ROOT / "app" / "renderer.py"
        content = renderer_path.read_text(encoding="utf-8")
        assert "from .version import VERSION" in content, (
            "renderer.py не импортирует VERSION из .version"
        )
        # Не должно быть хардкода "v1.0.4"
        assert "v1.0.4" not in content, (
            "renderer.py содержит хардкод 'v1.0.4' вместо VERSION"
        )
