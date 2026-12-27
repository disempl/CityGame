"""F-02 (фикс): детектор автоповтора по интервалу (app.__main__).

pygame 2.6.1 не даёт event.repeat у KEYDOWN-событий (в src_c/event.c
key-событие получает только unicode/key/mod/scancode), поэтому
прежняя проверка `event.repeat` валила на любом нажатии клавиши
(AttributeError → окно закрывалось). Детектор работает без атрибутов
pygame: тот же ключ быстрее AUTO_REPEAT_GAP_SEC после предыдущего
нажатия — автоповтор.
"""
import pygame

from app.__main__ import AUTO_REPEAT_GAP_SEC, _is_key_repeat

K_RETURN = pygame.K_RETURN
K_1 = pygame.K_1


def test_first_press_is_not_repeat():
    """Первое нажатие: предыдущего нет — не автоповтор."""
    assert _is_key_repeat(K_RETURN, None, 0.0, 1.0) is False


def test_same_key_within_gap_is_repeat():
    """Тот же ключ через 10 мс после предыдущего нажатия — автоповтор."""
    assert _is_key_repeat(K_1, K_1, 1.000, 1.010) is True


def test_same_key_after_gap_is_not_repeat():
    """Тот же ключ через 200 мс — обычное новое нажатие."""
    assert _is_key_repeat(K_1, K_1, 1.000, 1.200) is False


def test_different_key_is_not_repeat():
    """Другой ключ внутри интервала — не автоповтор."""
    assert _is_key_repeat(K_RETURN, K_1, 1.000, 1.010) is False


def test_boundary_equal_to_gap_is_not_repeat():
    """Интервал ровно AUTO_REPEAT_GAP_SEC — не автоповтор
    (строгое <: ручной дабл-тап должен проходить)."""
    gap = AUTO_REPEAT_GAP_SEC
    assert _is_key_repeat(K_1, K_1, 1.0, 1.0 + gap) is False


def test_typematic_interval_is_repeat():
    """Типематика Windows: ~30 мс между повторами — гасится
    (30 мс < AUTO_REPEAT_GAP_SEC)."""
    assert _is_key_repeat(K_1, K_1, 2.000, 2.030) is True