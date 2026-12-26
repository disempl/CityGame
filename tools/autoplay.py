"""Авто-игрок: проходит смены по стратегиям и ищет баги ядра.

Без pygame, звука и ввода человека. Прогоняет все 10 смен несколькими
стратегиями поведения и детектит: крэши, софтлоки (нет хода при живых
жизнях), нарушения инвариантов (жизни < 0, использованный город дважды,
ответ робота не на требуемую букву, ход после конца смены).

Запуск:
    python tools/autoplay.py [--seeds 3] [--levels 10] [--strategy all]
    стратегии: honest, liar-accuser, passive, junk

Код возврата: 0 — всё чисто; 1 — найдены баги (список в отчёте).
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.database import CityDatabase
from core.game import Game
from core.game_state import (
    PLAYER_INPUT,
    ROBOT_ANSWERED,
    LEVEL_WON,
    LEVEL_LOST,
    GAME_FINISHED,
)
from core.city_utils import get_next_letter
from core import events as ev

LAST_LEVEL = 10
MAX_STEPS_PER_LEVEL = 500  # защита от софтлока: ходов за смену больше не бывает


class Bug(Exception):
    """Найден баг ядра."""


def check_invariants(game: Game, context: str,
                     warnings: list | None = None) -> None:
    """Проверяет инварианты состояния после каждого действия.

    Нарушение инварианта → Bug. Подозрительное, но не однозначное
    (например, ходов больше цели — правило не определено ядром) →
    добавляется в warnings для отчёта, не валит прогон.
    """
    s = game.state
    if s.player_lives < 0:
        raise Bug(f"{context}: жизни инспектора < 0 ({s.player_lives})")
    if s.robot_lives < 0:
        raise Bug(f"{context}: жизни робота < 0 ({s.robot_lives})")
    valid_phases = {PLAYER_INPUT, ROBOT_ANSWERED, LEVEL_WON, LEVEL_LOST,
                    GAME_FINISHED}
    if s.phase not in valid_phases:
        raise Bug(f"{context}: неизвестная фаза {s.phase!r}")
    if warnings is not None and s.moves_used > s.target_moves:
        # ADR-0002 (решение автора 2026-12-26): target_moves — параметр
        # кривой лжи, не лимит; перерасход — норма, не баг. Предупреждение
        # остаётся как информация для балансировки.
        warnings.append(
            f"{context}: ходов {s.moves_used} больше цели {s.target_moves} "
            f"— допустимо по ADR-0002 (target_moves — не лимит ходов)")


def pick_city(game: Game, db: CityDatabase, strategy: str,
              rng: random.Random) -> str:
    """Выбирает город для хода по стратегии. Возвращает строку ввода."""
    letter = game.state.required_letter or ""
    if letter:
        candidates = db.get_real_cities_by_letter(letter, game.used_names)
    else:
        # В начале смены буква не задана — доступен любой город
        candidates = db.get_all_unused_real_cities(game.used_names)
    if not candidates:
        # Буква без городов — честный тупик; вернём пустую строку,
        # ядро ответит отказом, стратегия обработает.
        return ""
    city = rng.choice(candidates)

    if strategy == "junk":
        # 30% ходов — мусорный ввод (пусто, латиница, не та буква, мусор)
        roll = rng.random()
        if roll < 0.10:
            return ""
        if roll < 0.20:
            return "abc123"
        if roll < 0.25:
            other = [c for c in db.get_all_unused_real_cities(game.used_names)
                     if c[:1] != letter[:1]]
            return rng.choice(other) if other else city
        if roll < 0.30:
            return "город " + city  # с префиксом — нормализация должна снять
    return city


def play_level(game: Game, db: CityDatabase, strategy: str,
               rng: random.Random, warnings: list) -> str:
    """Играет одну смену до терминального состояния.

    Возвращает 'won' / 'lost' / 'finished'. Бросает Bug при нарушении.
    """
    steps = 0
    used_seen: set[str] = set()

    while steps < MAX_STEPS_PER_LEVEL:
        steps += 1
        phase = game.state.phase

        if phase == PLAYER_INPUT:
            raw = pick_city(game, db, strategy, rng)
            events = game.submit_city(raw)
            check_invariants(game, f"submit_city({raw!r})", warnings)
            accepted = any(isinstance(e, ev.CityAccepted) for e in events)
            if accepted:
                norm = game.state.last_player_city
                if norm and norm in used_seen:
                    raise Bug(f"город {norm!r} принят повторно")
                if norm:
                    used_seen.add(norm)
                # Робот ответил — буква следующего города должна браться
                # из его ответа
                if game.state.phase == ROBOT_ANSWERED:
                    letter = game.state.required_letter
                    last = game.state.last_robot_answer
                    if letter and last:
                        if get_next_letter(last) != letter:
                            raise Bug(
                                f"требуюмая буква {letter!r} не совпадает "
                                f"с последней буквой ответа {last!r}")
            # Терминальные состояния внутри submit_city (архив исчерпан)
            if game.state.phase in (LEVEL_WON, LEVEL_LOST, GAME_FINISHED):
                return _terminal(game)

        elif phase == ROBOT_ANSWERED:
            last_fake = _last_answer_was_fake(game)
            if strategy == "honest":
                # Знает правду (для теста): обвиняет только ложь
                action = game.accuse_robot() if last_fake else game.accept_robot_answer()
            elif strategy == "liar-accuser":
                # Обвиняет всегда — проверяем ветку ложного обвинения
                action = game.accuse_robot()
            elif strategy == "passive":
                # Никогда не обвиняет — проверяем ветку пропущенной лжи
                action = game.accept_robot_answer()
            else:  # junk
                if last_fake and rng.random() < 0.7:
                    action = game.accuse_robot()
                else:
                    action = game.accept_robot_answer()
            check_invariants(game, "robot_answered", warnings)
            if game.state.phase in (LEVEL_WON, LEVEL_LOST, GAME_FINISHED):
                return _terminal(game)

        elif phase in (LEVEL_WON, LEVEL_LOST, GAME_FINISHED):
            return _terminal(game)

        else:
            raise Bug(f"неизвестная фаза {phase!r} на шаге {steps}")

    raise Bug(f"софтлок: смена не закончилась за {MAX_STEPS_PER_LEVEL} шагов")


def _last_answer_was_fake(game: Game) -> bool:
    """Знает ли «честный» бот, был ли ответ робота ложью.

    Читает внутреннее состояние намеренно: авто-игрок — тестовый инструмент,
    а не игрок; ему положено знать правду, чтобы проверять ветки обвинений.
    """
    pending = game.pending_robot_answer
    return bool(pending and pending.is_fake)


def _terminal(game: Game) -> str:
    phase = game.state.phase
    if phase == LEVEL_WON:
        return "won"
    if phase == LEVEL_LOST:
        return "lost"
    return "finished"


def run_strategy(db: CityDatabase, strategy: str, seed: int,
                 max_level: int) -> dict:
    """Прогоняет смены одной стратегией. Возвращает статистику.

    Стратегии liar-accuser и passive заведомо проигрывают (обвиняют
    правду / пропускают ложь) — их поражения ожидаемы и багом не считаются.
    Багом являются только крэши, софтлоки и нарушения инвариантов.
    """
    rng = random.Random(seed)
    game = Game(db, random_seed=seed)
    warnings: list[str] = []
    result = {"strategy": strategy, "seed": seed, "levels_won": 0,
              "levels_lost": 0, "bug": None, "reached_level": 0,
              "note": None, "warnings": warnings}

    level = 1
    while level <= max_level:
        result["reached_level"] = level
        game.start_level(level)
        check_invariants(game, f"start_level({level})", warnings)
        try:
            outcome = play_level(game, db, strategy, rng, warnings)
        except Bug as b:
            result["bug"] = f"уровень {level}: {b}"
            return result
        except Exception:
            result["bug"] = (f"уровень {level}: необработанные исключения\n"
                             + traceback.format_exc())
            return result
        if outcome in ("won", "finished"):
            result["levels_won"] += 1
            if outcome == "finished" or level >= LAST_LEVEL:
                break
            level += 1
        else:  # lost
            result["levels_lost"] += 1
            if strategy in ("liar-accuser", "passive"):
                # Ожидаемое поражение: останавливаем прогон, это не баг
                break
            if strategy == "honest":
                # Честная стратегия со знанием правды не должна проигрывать:
                # повторные поражения — признак софтлока/нечестного баланса
                if result["levels_lost"] >= 3:
                    result["bug"] = (
                        f"уровень {level}: стратегия 'honest' проиграла "
                        "3 раза подряд — подозрение на софтлок/нечестный баланс")
                    return result
            else:
                # junk намеренно пропускает часть лжи — поражения допустимы;
                # ограничиваем повторы, чтобы прогон не уходил в бесконечность
                if result["levels_lost"] >= 6:
                    result["note"] = (
                        f"уровень {level}: {result['levels_lost']} поражений "
                        "подряд (junk намеренно несовершенен) — прогон остановлен")
                    return result

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Авто-игрок ядра игры")
    parser.add_argument("--seeds", type=int, default=3,
                        help="сколько сидей на стратегию")
    parser.add_argument("--levels", type=int, default=LAST_LEVEL,
                        help="максимальный номер смены")
    parser.add_argument("--strategy", default="all",
                        help="honest | liar-accuser | passive | junk | all")
    args = parser.parse_args()

    db = CityDatabase()
    if not db.real_cities or not db.fake_cities:
        print("ОШИБКА: словари городов пусты (data/cities_ru.txt).")
        return 2

    strategies = (["honest", "liar-accuser", "passive", "junk"]
                  if args.strategy == "all" else [args.strategy])

    bugs: list[str] = []
    all_warnings: list[str] = []
    print(f"АВТО-ИГРОК | сидей: {args.seeds} | уровней: {args.levels} | "
          f"стратегии: {', '.join(strategies)}")
    print("=" * 70)

    for strategy in strategies:
        for seed in range(args.seeds):
            r = run_strategy(db, strategy, seed, args.levels)
            status = "OK" if r["bug"] is None else "БАГ"
            print(f"[{status}] {strategy:<13} seed={seed:<3} "
                  f"побед: {r['levels_won']:<3} поражений: {r['levels_lost']:<3} "
                  f"дошёл до смены: {r['reached_level']}")
            if r["bug"]:
                bugs.append(f"{strategy}/seed{seed}: {r['bug']}")
            if r["note"]:
                print(f"       заметка: {r['note']}")
            all_warnings.extend(r["warnings"])

    print("=" * 70)
    if all_warnings:
        uniq = sorted(set(all_warnings))
        print(f"ПРЕДУПРЕЖДЕНИЙ: {len(uniq)} (требуют решения автора)")
        for w in uniq[:20]:
            print(f"  ! {w}")
    if bugs:
        print(f"НАЙДЕНО БАГОВ: {len(bugs)}")
        for b in bugs:
            print(f"  - {b}")
        return 1
    print("ВСЕ ПРОГОНЫ ЧИСТЫЕ. Багов ядра не найдено.")
    return 0


if __name__ == "__main__":
    sys.exit(main())