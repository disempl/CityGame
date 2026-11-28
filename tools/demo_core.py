"""Headless-демонстрация игрового ядра.

Запуск:
    python demo_core.py --seed 42 --level 1
    python demo_core.py --seed 42 --level 2

Не использует pygame, input(), threading.
Только публичный API core/.
"""

import argparse
import random

from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
)
from core.events import (
    LevelStarted,
    CityAccepted,
    CityRejected,
    RobotAnswered,
    ChoiceResolved,
    HintUsed,
    HintUnavailable,
    PlayerLostLife,
    RobotLostLife,
    LieExposed,
    LieMissed,
    WrongAccusation,
    LevelWon,
    LevelLost,
    ArchiveExhausted,
)

DEFAULT_MAX_TURNS = 300


class DemoResult:
    """Результат headless-прогона уровня."""

    def __init__(
        self,
        finished: bool,
        outcome: str,
        level: int,
        turns: int,
        message: str,
        events_trace: list[str],
    ):
        self.finished = finished
        self.outcome = outcome
        self.level = level
        self.turns = turns
        self.message = message
        self.events_trace = events_trace

    def __str__(self) -> str:
        lines = [
            f"  outcome:  {self.outcome}",
            f"  level:    {self.level}",
            f"  turns:    {self.turns}",
            f"  message:  {self.message}",
            f"  events:   {len(self.events_trace)} записей",
        ]
        return "\n".join(lines)


def _fmt_event_summary(events: list, trace: list[str]) -> None:
    """Формирует строки трейса из списка событий."""
    for ev in events:
        if isinstance(ev, LevelStarted):
            line = (
                f"[EVENT] LevelStarted: level={ev.level_number} "
                f"moves={ev.target_moves} hints={ev.hints_remaining}"
            )
            trace.append(line)
        elif isinstance(ev, CityAccepted):
            line = (
                f"[EVENT] CityAccepted: {ev.city_display} "
                f"moves_used={ev.moves_used}"
            )
            trace.append(line)
        elif isinstance(ev, CityRejected):
            line = f"[EVENT] CityRejected: {ev.message}"
            trace.append(line)
        elif isinstance(ev, RobotAnswered):
            fake_tag = "FAKE" if ev.is_fake else "real"
            line = (
                f"[EVENT] RobotAnswered: {ev.display_name} "
                f"is_fake={fake_tag}"
            )
            trace.append(line)
        elif isinstance(ev, ChoiceResolved):
            line = f"[EVENT] ChoiceResolved: {ev.message}"
            trace.append(line)
        elif isinstance(ev, HintUsed):
            line = f"[EVENT] HintUsed: {ev.city_display} rem={ev.hints_remaining}"
            trace.append(line)
        elif isinstance(ev, HintUnavailable):
            line = f"[EVENT] HintUnavailable: {ev.message}"
            trace.append(line)
        elif isinstance(ev, PlayerLostLife):
            line = f"[EVENT] PlayerLostLife: lives={ev.lives_remaining}"
            trace.append(line)
        elif isinstance(ev, RobotLostLife):
            line = f"[EVENT] RobotLostLife: lives={ev.lives_remaining}"
            trace.append(line)
        elif isinstance(ev, LieExposed):
            line = f"[EVENT] LieExposed: {ev.lie_display_name}"
            trace.append(line)
        elif isinstance(ev, LieMissed):
            line = f"[EVENT] LieMissed: {ev.lie_display_name}"
            trace.append(line)
        elif isinstance(ev, WrongAccusation):
            line = f"[EVENT] WrongAccusation: {ev.message}"
            trace.append(line)
        elif isinstance(ev, LevelWon):
            line = f"[RESULT] LEVEL_WON: level={ev.level_number} {ev.message}"
            trace.append(line)
        elif isinstance(ev, LevelLost):
            line = f"[RESULT] LEVEL_LOST: level={ev.level_number} {ev.message}"
            trace.append(line)
        elif isinstance(ev, ArchiveExhausted):
            line = f"[RESULT] ArchiveExhausted: level={ev.level_number}"
            trace.append(line)


def _find_city_for_letter(
    db: CityDatabase,
    letter: str,
    used: set[str],
) -> str | None:
    """Найти реальный город на заданную букву, не использованный."""
    cands = db.get_real_cities_by_letter(letter, used)
    if cands:
        return db.get_display_name(cands[0])
    return None


def _find_any_city(
    db: CityDatabase,
    used: set[str],
) -> str | None:
    """Найти любой реальный город, не использованный."""
    cands = db.get_all_unused_real_cities(used)
    if cands:
        return db.get_display_name(cands[0])
    return None


def run_demo_level(
    seed: int,
    level_number: int,
    max_turns: int = DEFAULT_MAX_TURNS,
) -> DemoResult:
    """Запускает автоигрока для одного уровня.

    Args:
        seed: Сид рандома.
        level_number: Номер уровня (1-10).
        max_turns: Максимальное число ходов.

    Returns:
        DemoResult с результатом прогона.
    """
    db = CityDatabase()
    game = Game(db, random_seed=seed)
    events = game.start_level(level_number)
    trace: list[str] = []
    _fmt_event_summary(events, trace)

    used: set[str] = set()
    turn = 0

    while turn < max_turns:
        turn += 1
        state = game.snapshot()

        header = (
            f"[TURN {turn:03d}] phase={state.phase} "
            f"letter={state.required_letter or '-'} "
            f"p={state.player_lives} r={state.robot_lives} "
            f"hints={state.hints_remaining}"
        )
        trace.append(header)

        # === LEVEL_WON ===
        if state.phase == LEVEL_WON:
            trace.append("[RESULT] LEVEL_WON")
            return DemoResult(
                finished=True,
                outcome="LEVEL_WON",
                level=state.level,
                turns=turn,
                message=state.message,
                events_trace=trace,
            )

        # === LEVEL_LOST ===
        if state.phase == LEVEL_LOST:
            trace.append("[RESULT] LEVEL_LOST")
            return DemoResult(
                finished=True,
                outcome="LEVEL_LOST",
                level=state.level,
                turns=turn,
                message=state.message,
                events_trace=trace,
            )

        # === PLAYER_INPUT ===
        if state.phase == PLAYER_INPUT:
            city = None
            if state.required_letter:
                city = _find_city_for_letter(
                    db, state.required_letter, used
                )
            if city is None:
                city = _find_any_city(db, used)

            if city is None:
                # Нет городов — пробуем подсказку
                hint_events = game.use_hint()
                _fmt_event_summary(hint_events, trace)

                hint_used = None
                for ev in hint_events:
                    if isinstance(ev, HintUsed):
                        hint_used = ev
                        break

                if hint_used:
                    city = hint_used.city_display
                    trace.append(f"[HINT] Using hint: {city}")
                else:
                    trace.append("[ERROR] No cities, hint unavailable")
                    return DemoResult(
                        finished=False,
                        outcome="NO_CITIES_AVAILABLE",
                        level=state.level,
                        turns=turn,
                        message="Нет доступных городов и подсказок",
                        events_trace=trace,
                    )

            trace.append(f"[ACTION] submit_city: {city}")
            sub_events = game.submit_city(city)
            _fmt_event_summary(sub_events, trace)

            for ev in sub_events:
                if isinstance(ev, CityAccepted):
                    used.add(ev.normalized_name)
                elif isinstance(ev, RobotAnswered):
                    used.add(ev.normalized_name)
                elif isinstance(ev, CityRejected):
                    trace.append(f"[REJECT] {ev.message}")

        # === ROBOT_ANSWERED ===
        elif state.phase == ROBOT_ANSWERED:
            pending = game.pending_robot_answer
            if pending is None:
                trace.append("[ERROR] No pending robot answer")
                return DemoResult(
                    finished=False,
                    outcome="NO_PENDING_ANSWER",
                    level=state.level,
                    turns=turn,
                    message="Нет pending ответа робота",
                    events_trace=trace,
                )

            fake_tag = "FAKE" if pending.is_fake else "real"
            trace.append(
                f"[CHOICE] Robot: {pending.display_name} is_fake={fake_tag}"
            )

            if pending.is_fake:
                trace.append("[ACTION] accuse_robot")
                accuse_events = game.accuse_robot()
                _fmt_event_summary(accuse_events, trace)
                used.discard(pending.normalized_name)
                for ev in accuse_events:
                    if isinstance(ev, RobotAnswered):
                        used.add(ev.normalized_name)
            else:
                trace.append("[ACTION] accept_robot_answer")
                accept_events = game.accept_robot_answer()
                _fmt_event_summary(accept_events, trace)

        else:
            trace.append(f"[ERROR] Unknown phase: {state.phase}")
            return DemoResult(
                finished=False,
                outcome=f"UNKNOWN_PHASE_{state.phase}",
                level=state.level,
                turns=turn,
                message=f"Неизвестная фаза: {state.phase}",
                events_trace=trace,
            )

    trace.append(f"[ERROR] Max turns exceeded ({max_turns})")
    return DemoResult(
        finished=False,
        outcome="MAX_TURNS_EXCEEDED",
        level=state.level,
        turns=turn,
        message=f"Превышен лимит {max_turns} ходов",
        events_trace=trace,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Headless demo of CityGame core"
    )
    parser.add_argument(
        "--seed", type=int, default=42, help="Random seed (default: 42)"
    )
    parser.add_argument(
        "--level", type=int, default=1, help="Level number 1-10 (default: 1)"
    )
    parser.add_argument(
        "--max-turns",
        type=int,
        default=DEFAULT_MAX_TURNS,
        help="Max turns per level (default: 300)",
    )
    args = parser.parse_args()

    print("=== DEMO CORE ===")
    print(f"  seed:    {args.seed}")
    print(f"  level:   {args.level}")
    print(f"  max:     {args.max_turns}")
    print()

    result = run_demo_level(
        seed=args.seed,
        level_number=args.level,
        max_turns=args.max_turns,
    )

    print(result)
    print()

    if not result.finished:
        print("--- EVENTS TRACE ---")
        for line in result.events_trace:
            print(f"  {line}")
        exit(1)
    else:
        print("--- EVENTS TRACE (last 20) ---")
        for line in result.events_trace[-20:]:
            print(f"  {line}")
        exit(0)


if __name__ == "__main__":
    main()
