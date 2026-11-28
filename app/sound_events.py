"""Маппинг игровых событий на звуковые запросы.

Функция get_sound_for_event(event) возвращает список SoundRequest,
который можно передать в SoundManager.play().
"""

from __future__ import annotations

from dataclasses import dataclass

from core.events import (
    ArchiveExhausted,
    ChoiceRequired,
    ChoiceResolved,
    CityAccepted,
    CityRejected,
    GameEvent,
    GameFinished,
    HintUnavailable,
    HintUsed,
    LevelLost,
    LevelStarted,
    LevelWon,
    LieExposed,
    LieMissed,
    PlayerLostLife,
    RobotAnswered,
    RobotLostLife,
    WrongAccusation,
)


@dataclass
class SoundRequest:
    """Запрос на воспроизведение звука."""
    name: str
    volume: float = 1.0


# Маппинг: тип события -> (имя_звука, громкость)
EVENT_SOUND_MAP: dict[type[GameEvent], tuple[str, float]] = {
    CityRejected: ("error", 0.65),
    HintUsed: ("ui_confirm", 0.40),
    HintUnavailable: ("error", 0.50),
    RobotAnswered: ("type_char", 0.25),
    ChoiceRequired: ("ui_blip", 0.35),
    PlayerLostLife: ("life_lost", 0.75),
    RobotLostLife: ("robot_hit", 0.65),
    LieExposed: ("robot_hit", 0.65),
    LieMissed: ("missed_lie", 0.65),
    WrongAccusation: ("error", 0.65),
    LevelWon: ("level_complete", 0.55),
    LevelLost: ("power_off", 0.60),
    GameFinished: ("level_complete", 0.55),
}


def get_sound_for_event(event: GameEvent) -> list[SoundRequest]:
    """Возвращает список звуковых запросов для данного события.

    Args:
        event: Игровое событие из ядра.

    Returns:
        Список SoundRequest. Пустой список если звук не определён.
    """
    event_type = type(event)
    mapping = EVENT_SOUND_MAP.get(event_type)
    if mapping is None:
        return []

    sound_name, volume = mapping
    return [SoundRequest(name=sound_name, volume=volume)]
