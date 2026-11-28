"""Тесты для app/sound_events.py.

Тестируют маппинг событий ядра на звуковые запросы.
"""

import os
import unittest

# Настраиваем dummy-аудиодрайвер до импорта pygame
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from core.events import (
    CityRejected,
    GameFinished,
    HintUnavailable,
    HintUsed,
    LevelLost,
    LevelWon,
    LieExposed,
    LieMissed,
    PlayerLostLife,
    RobotAnswered,
    RobotLostLife,
    WrongAccusation,
)
from core.events import GameEvent as CoreGameEvent
from app.sound_events import get_sound_for_event, SoundRequest


class TestSoundEvents(unittest.TestCase):
    """Тесты маппинга событий на звуки."""

    def test_city_rejected_maps_to_error(self) -> None:
        """CityRejected -> error с громкостью 0.65."""
        event = CityRejected(reason="not_found", message="НЕ НАЙДЕН")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertIsInstance(requests[0], SoundRequest)
        self.assertEqual(requests[0].name, "error")
        self.assertEqual(requests[0].volume, 0.65)

    def test_player_lost_life_maps_to_life_lost(self) -> None:
        """PlayerLostLife -> life_lost с громкостью 0.75."""
        event = PlayerLostLife(lives_remaining=2, message="ЖИЗНЬ ПОТЕРЯНА")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "life_lost")
        self.assertEqual(requests[0].volume, 0.75)

    def test_robot_lost_life_maps_to_robot_hit(self) -> None:
        """RobotLostLife -> robot_hit с громкостью 0.65."""
        event = RobotLostLife(lives_remaining=0, message="РОБОТ ПОЙМАН")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "robot_hit")
        self.assertEqual(requests[0].volume, 0.65)

    def test_lie_exposed_maps_to_robot_hit(self) -> None:
        """LieExposed -> robot_hit с громкостью 0.65."""
        event = LieExposed(lie_display_name="фальшивый город", message="ЛОЖЬ!")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "robot_hit")
        self.assertEqual(requests[0].volume, 0.65)

    def test_lie_missed_maps_to_missed_lie(self) -> None:
        """LieMissed -> missed_lie с громкостью 0.65."""
        event = LieMissed(lie_display_name="пропущенный город", message="ПРОПУЩЕНО")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "missed_lie")
        self.assertEqual(requests[0].volume, 0.65)

    def test_wrong_accusation_maps_to_error(self) -> None:
        """WrongAccusation -> error с громкостью 0.65."""
        event = WrongAccusation(message="НЕ ПОДТВЕРДИЛ")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "error")
        self.assertEqual(requests[0].volume, 0.65)

    def test_level_won_maps_to_level_complete(self) -> None:
        """LevelWon -> level_complete с громкостью 0.55."""
        event = LevelWon(level_number=1, message="УРОВЕНЬ ПРОЙДЕН")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "level_complete")
        self.assertEqual(requests[0].volume, 0.55)

    def test_level_lost_maps_to_power_off(self) -> None:
        """LevelLost -> power_off с громкостью 0.60."""
        event = LevelLost(level_number=1, message="УРОВЕНЬ ПРОИГРАН")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "power_off")
        self.assertEqual(requests[0].volume, 0.60)

    def test_hint_used_maps_to_ui_confirm(self) -> None:
        """HintUsed -> ui_confirm с громкостью 0.40."""
        event = HintUsed(
            city_display="Москва", hints_remaining=0, message="ПОДСКАЗКА"
        )
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "ui_confirm")
        self.assertEqual(requests[0].volume, 0.40)

    def test_hint_unavailable_maps_to_error(self) -> None:
        """HintUnavailable -> error с громкостью 0.50."""
        event = HintUnavailable(message="НЕТ ПОДСКАЗОК")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "error")
        self.assertEqual(requests[0].volume, 0.50)

    def test_unknown_event_no_crash(self) -> None:
        """Неизвестное событие не падает, возвращает пустой список."""
        # Создаём произвольное событие
        class FakeEvent(CoreGameEvent):
            pass

        event = FakeEvent()
        requests = get_sound_for_event(event)
        self.assertEqual(requests, [])

    def test_game_finished_maps_to_level_complete(self) -> None:
        """GameFinished -> level_complete с громкостью 0.55."""
        event = GameFinished(message="ИГРА ЗАВЕРШЕНА")
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "level_complete")
        self.assertEqual(requests[0].volume, 0.55)

    def test_robot_answered_maps_to_type_char(self) -> None:
        """RobotAnswered -> type_char с громкостью 0.25."""
        event = RobotAnswered(
            display_name="Санкт-Петербург",
            normalized_name="санкт-петербург",
            is_fake=True,
            required_letter="п",
        )
        requests = get_sound_for_event(event)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].name, "type_char")
        self.assertEqual(requests[0].volume, 0.25)


if __name__ == "__main__":
    unittest.main()
