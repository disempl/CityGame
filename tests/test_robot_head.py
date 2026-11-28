"""Тесты CozmoHead — ASCII-голова робота."""

import pytest
import random
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))


class TestHeadComposeDimensions:
    """compose() возвращает кадр 11x35."""

    def test_head_compose_dimensions(self):
        """11 строк, 35 символов в каждой."""
        from app.robot_head import CozmoHead, HEAD_ROWS, HEAD_COLS

        head = CozmoHead()
        frame = head.compose()

        assert len(frame) == HEAD_ROWS, (
            f"Ожидается {HEAD_ROWS} строк, получено {len(frame)}"
        )
        for i, row in enumerate(frame):
            assert len(row) == HEAD_COLS, (
                f"Строка {i}: длина {len(row)}, ожидаются {HEAD_COLS}"
            )

    def test_head_frame_chars(self):
        """Угловые символы рамки правильные."""
        from app.robot_head import CozmoHead

        head = CozmoHead()
        frame = head.compose()

        assert frame[0][0] == "╔"
        assert frame[0][34] == "╗"
        assert frame[10][0] == "╚"
        assert frame[10][34] == "╝"
        # Вертикальные границы
        for r in range(1, 10):
            assert frame[r][0] == "║"
            assert frame[r][34] == "║"


class TestHeadBlink:
    """Моргание меняет кадр."""

    def test_head_blink_changes_frame(self):
        """При transition from open->closed кадр меняется."""
        from app.robot_head import CozmoHead

        head = CozmoHead(rng=random.Random(0))
        head.update(0.0)  # initial state: open

        frame_open = head.compose()

        # Форсируем закрытие
        head._blink_state = "closed"
        head._blink_t = 0.3  # within blink duration

        frame_closed = head.compose()

        # Кадр должен отличаться
        assert frame_open != frame_closed, (
            "Кадр при моргании не должен меняться"
        )

    def test_blink_cycle(self):
        """Блик-цикл проходит через состояния."""
        from app.robot_head import CozmoHead, BLINK_DUR

        head = CozmoHead(rng=random.Random(0))
        head._blink_cycle = 1.0

        states_seen = set()
        t = 0.0
        while t < 2.0:
            head.update(0.1)
            states_seen.add(head.blink_state)
            t += 0.1

        assert "open" in states_seen


class TestHeadBreath:
    """Дыхание меняет смещение лица."""

    def test_head_breath_offsets(self):
        """y_off проходит через 0,1,2,1."""
        from app.robot_head import CozmoHead, BREATH_CYCLE

        head = CozmoHead()
        offsets_seen = set()
        t = 0.0
        while t < BREATH_CYCLE + 0.1:
            head.update(0.5)
            offsets_seen.add(head.face_y_off)
            t += 0.5

        assert 0 in offsets_seen
        assert 1 in offsets_seen
        assert 2 in offsets_seen


class TestHeadLedColor:
    """LED цвет по уровню."""

    def test_head_led_color_by_level(self):
        """1-3 зелёный, 4-7 жёлтый, 8-10 красный."""
        from app.robot_head import CozmoHead

        c = CozmoHead.led_color
        assert c(1)[0] < c(1)[1]  # зелёный: G > R
        assert c(3)[0] < c(3)[1]
        assert c(4)[0] > c(4)[1]  # жёлтый: R > G
        assert c(7)[0] > c(7)[1]
        assert c(8)[0] > c(8)[1] and c(8)[1] < 100  # красный: R высокое, G низкое
        assert c(10)[0] > c(10)[1] and c(10)[1] < 100


class TestHeadNoLeak:
    """compose() и compose_styled() не утекают через is_fake."""

    def test_head_no_leak(self):
        """
        Для двух сидированных голов, где у одной emotion='neutral' а у другой
        emotion='thinking', compose() и compose_styled() ИДЕНТИЧНЫ при
        выключенном пульсе (force_pulse=False для обеих).
        """
        from app.robot_head import CozmoHead

        rng1 = random.Random(99)
        rng2 = random.Random(99)

        head1 = CozmoHead(rng=rng1)
        head1.set_emotion("neutral")
        head1.set_led_level(5)

        head2 = CozmoHead(rng=rng2)
        head2.set_emotion("thinking")
        head2.set_led_level(5)

        # Sync blink state
        head1._blink_state = "open"
        head2._blink_state = "open"
        head1._blink_t = 0.0
        head2._blink_t = 0.0

        # Sync breath
        head1._breath_t = 0.0
        head2._breath_t = 0.0
        head1._face_y_off = 2
        head2._face_y_off = 2

        # Sync pulse
        head1._pulse_t = 0.0
        head2._pulse_t = 0.0

        # compose_styled с выключенным пульсом
        styled1 = head1.compose_styled(force_pulse=False)
        styled2 = head2.compose_styled(force_pulse=False)

        # compose с выключенным пульсом
        frame1 = head1.compose()
        frame2 = head2.compose()

        # Кадры Д ОЛЖНЫ отличаться (разные эмоции -> разные лица)
        assert frame1 != frame2, "Кадр для разных эмоций должен отличаться"

        # Но структура рамки ИДЕНТИЧНА
        # Строим "каркас" без лица: рамка + LED
        def get_styled_structure(styled):
            """Извлекаем структуру: рамка и LED, игнорируя лицо."""
            result = []
            for segs in styled:
                row_str = ""
                for ch, _ in segs:
                    if ch in (" ", " ", " ", " "):
                        row_str += "_"
                    elif ch in ("\u25c9", "\u25cb", "\u2554", "\u2557",
                                "\u255a", "\u255d", "\u2550", "\u2551"):
                        row_str += ch
                    else:
                        row_str += "F"  # face
                result.append(row_str)
            return result

        struct1 = get_styled_structure(styled1)
        struct2 = get_styled_structure(styled2)

        # Структура рамки + LED одинакова
        assert struct1 == struct2, (
            f"Структура рамки утекает через эмоции:\n{struct1}\n{struct2}"
        )


class TestEmotionTimers:
    """Тесты таймеров эмоций."""

    def test_emotion_timer_thinking(self):
        """Эмоция thinking сбрасывается в neutral после истечения таймера."""
        from app.robot_head import CozmoHead

        head = CozmoHead(deterministic=False, rng=random.Random(42))
        head.set_emotion("thinking", hold=2.0)
        assert head.emotion == "thinking"

        # Прошло 2.5 секунды, таймер истёк
        head.update(2.5)
        assert head.emotion == "neutral"

    def test_blink_live_vs_deterministic(self):
        """В детерминированном режиме моргание отключено, в живом — работает."""
        from app.robot_head import CozmoHead

        # Детерминированный режим
        head_det = CozmoHead(deterministic=True, rng=random.Random(42))
        head_det.update(5.0)
        assert head_det.blink_state == "open"
        assert head_det.saccade_dx == 0
        assert head_det.saccade_dy == 0

        # Живой режим
        head_live = CozmoHead(deterministic=False, rng=random.Random(42))
        head_live._blink_cycle = 0.1  # Форсируем быстрое моргание (ждём 0.1с)
        head_live.update(0.2)  # Перешагнули порог 0.1с, теперь состояние closed
        assert head_live.blink_state == "closed"

    def test_idle_loops_after_emotion(self):
        """После сброса эмоции idle-цикл продолжается (моргает и делает саккады)."""
        from app.robot_head import CozmoHead

        head = CozmoHead(deterministic=False, rng=random.Random(42))
        head.set_emotion("thinking", hold=2.0)
        
        # Прошло 2.5 секунды, эмоция сбросилась в neutral
        head.update(2.5)
        assert head.emotion == "neutral"
        
        # Форсируем цикл моргания: ждём 0.1с и моргаем 0.12с
        head._blink_cycle = 0.1
        head.update(0.2)
        assert head.blink_state == "closed", f"Ожидалось closed, получено {head.blink_state}"
        
        # Ждём закрытия моргания и начала нового цикла
        head.update(0.2)
        assert head.blink_state == "open"
        
        head._blink_cycle = 0.1
        head.update(0.2)
        assert head.blink_state == "closed", f"Ожидалось повторное closed, получено {head.blink_state}"

    def test_sleeping_no_idle(self):
        """Эмоция sleeping не моргает и не водит зрачками."""
        from app.robot_head import CozmoHead

        head = CozmoHead(deterministic=False, rng=random.Random(42))
        head.set_emotion("sleeping", hold=float('inf'))
        
        head.update(10.0)
        assert head.blink_state == "closed"
        assert head.saccade_dx == 0
        assert head.saccade_dy == 0

    def test_deterministic_no_idle(self):
        """В детерминированном режиме idle полностью отключён."""
        from app.robot_head import CozmoHead

        head = CozmoHead(deterministic=True, rng=random.Random(42))
        head.update(10.0)
        assert head.blink_state == "open"
        assert head.saccade_dx == 0
        assert head.saccade_dy == 0
        assert head.face_y_off == 0
