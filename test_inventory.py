import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pico2d as p
from inventory import Inventory
from tutorial import handle_events


class InventoryTests(unittest.TestCase):
    def test_arrows_cycle_owned_characters_through_normal_switch_rules(self):
        from characters import CHARACTERS
        from combat import Combat
        from player import Player

        owned = (CHARACTERS[0], CHARACTERS[2], CHARACTERS[-1])
        ui = Inventory(owned)
        with patch('player.p.load_image'):
            player = Player()
            combat = Combat(player)
            combat.enemies.clear()
            def press(key, repeat=False):
                return ui.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=key, repeat=repeat),
                                       player, combat)
            self.assertFalse(press(p.SDLK_UP))
            press(p.SDLK_TAB)
            for key, expected in ((p.SDLK_UP, owned[2]), (p.SDLK_DOWN, owned[0]),
                                  (p.SDLK_DOWN, owned[1])):
                press(key)
                self.assertIs(player.character, expected)
            press(p.SDLK_DOWN, repeat=True)
            self.assertIs(player.character, owned[1])
            combat.take_damage(1)
            press(p.SDLK_UP)
            self.assertIs(player.character, owned[1])
            ui.characters = (player.character,)
            with patch.object(combat, 'try_equip_character') as equip:
                press(p.SDLK_DOWN)
                equip.assert_not_called()

    def test_locked_row_does_not_equip_a_character(self):
        from characters import CHARACTERS
        from inventory import row_bounds
        ui = Inventory(CHARACTERS[:1])
        ui.is_open = True
        l,b,r,t = row_bounds(1)
        combat = Mock()
        ui.handle_event(SimpleNamespace(type=p.SDL_MOUSEBUTTONDOWN,button=p.SDL_BUTTON_LEFT,
                                        x=(l+r)//2,y=719-(b+t)//2),Mock(),combat)
        combat.try_equip_character.assert_not_called()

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
        with patch('tutorial.p.get_events', return_value=[event(p.SDLK_u), event(p.SDLK_r)]):
            self.assertTrue(handle_events(player, combat, ui))
        combat.handle_event.assert_not_called()
        player.handle_event.assert_not_called()
        with patch('tutorial.p.get_events', return_value=[event(p.SDLK_ESCAPE)]):
            self.assertTrue(handle_events(player, combat, ui))
        self.assertFalse(ui.is_open)
        ui.handle_event(event(p.SDLK_TAB, p.SDL_KEYUP), player)
        ui.handle_event(event(p.SDLK_TAB), player)
        with patch('tutorial.p.get_events', return_value=[SimpleNamespace(type=p.SDL_QUIT)]):
            self.assertFalse(handle_events(player, combat, ui))
