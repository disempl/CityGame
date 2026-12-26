"""Тесты поведения клавиши ESC."""
import pytest
from app.controller import Controller
from core.game import Game
from core.database import CityDatabase


def test_esc_in_player_input_shows_confirmation():
    """ESC в PLAYER_INPUT должен установить флаг подтверждения."""
    db = CityDatabase()
    game = Game(db)
    game.start_level(1)
    controller = Controller(game)
    controller._phase = "PLAYER_INPUT"
    
    controller.confirm_exit_to_menu_action()
    assert controller.confirm_exit_to_menu is True


def test_esc_in_menu_closes_game():
    """ESC в MENU должен установить флаг выхода (баг F-12: флаг, не sentinel)."""
    db = CityDatabase()
    game = Game(db)
    controller = Controller(game)
    controller._game.state.phase = "MENU"

    controller.handle_hotkey("ESC")
    assert controller.should_exit()


def test_confirm_exit_transitions_to_menu():
    """Подтверждение выхода должно показать модалку сохранения, а после ответа — перейти в MENU."""
    db = CityDatabase()
    game = Game(db)
    game.start_level(1)
    controller = Controller(game)
    controller._game.state.phase = "PLAYER_INPUT"
    controller.confirm_exit_to_menu_action()
    controller.execute_exit_to_menu()
    # После execute_exit_to_menu показывается модалка сохранения
    assert controller.save_on_exit_modal is True
    assert controller.confirm_exit_to_menu is False
    # Отвечаем "НЕТ" — переход в меню без сохранения
    controller.save_on_exit_no()
    assert controller._game.state.phase == "MENU"
    assert controller.save_on_exit_modal is False
