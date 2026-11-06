import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pico2d as p
from inventory import Inventory
from main import handle_events


class InventoryTests(unittest.TestCase):
    def test_toggle_repeat_close_and_input_block(self):
        ui = Inventory()
        player, combat = Mock(), Mock()
        player.keys = {p.SDLK_d}
        def event(key, kind=p.SDL_KEYDOWN):
            return SimpleNamespace(type=kind, key=key)
        ui.handle_event(event(p.SDLK_TAB), player)
        self.assertTrue(ui.is_open)
        self.assertFalse(player.keys)
        ui.handle_event(event(p.SDLK_TAB), player)
        self.assertTrue(ui.is_open)
        with patch('main.p.get_events', return_value=[event(p.SDLK_u), event(p.SDLK_r)]):
            self.assertTrue(handle_events(player, combat, ui))
        combat.handle_event.assert_not_called()
        player.handle_event.assert_not_called()
        with patch('main.p.get_events', return_value=[event(p.SDLK_ESCAPE)]):
            self.assertTrue(handle_events(player, combat, ui))
        self.assertFalse(ui.is_open)
        ui.handle_event(event(p.SDLK_TAB, p.SDL_KEYUP), player)
        ui.handle_event(event(p.SDLK_TAB), player)
        with patch('main.p.get_events', return_value=[SimpleNamespace(type=p.SDL_QUIT)]):
            self.assertFalse(handle_events(player, combat, ui))
