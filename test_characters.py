import unittest
from unittest.mock import patch
from types import SimpleNamespace
import pico2d as p
from player import Player
from combat import Combat
from characters import CHARACTERS
from inventory import Inventory


class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.loader = patch('player.p.load_image')
        self.loader.start()
        self.addCleanup(self.loader.stop)
        self.player = Player()
        self.combat = Combat(self.player)

    def test_health_cap_never_heals(self):
        self.combat.equip_character(CHARACTERS[2])
        self.assertEqual(self.combat.hp, 50)
        self.combat.hp = 20
        self.combat.equip_character(CHARACTERS[0])
        self.assertEqual((self.combat.hp, self.combat.max_hp), (20, 100))
        self.combat.equip_character(CHARACTERS[1])
        self.assertEqual(self.combat.hp, 20)
        self.combat.hp = 0
        self.combat.state = 'dead'
        self.combat.equip_character(CHARACTERS[0])
        self.assertEqual((self.combat.hp, self.combat.state), (0, 'dead'))

    def test_speed_order_and_render_frames(self):
        distances = []
        for character in CHARACTERS:
            self.combat.equip_character(character)
            self.player.x = 640
            self.player.keys = {p.SDLK_d}
            self.player.update(.1)
            distances.append(self.player.x - 640)
            self.player.draw()
            self.assertLess(self.player.frame_index, len(character.frames))
        self.assertEqual(distances, [30, 36, 43])

    def test_inventory_keyboard_and_mouse(self):
        ui = Inventory()
        ui.is_open = True
        ui.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_3), self.player, self.combat)
        self.assertEqual(self.player.character.name, 'tail')
        ui.handle_event(SimpleNamespace(type=p.SDL_MOUSEBUTTONDOWN, button=p.SDL_BUTTON_LEFT,
                                       x=900, y=719-390), self.player, self.combat)
        self.assertEqual(self.player.character.name, 'dummy')
        self.assertEqual(self.combat.hp, 50)
