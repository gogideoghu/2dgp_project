import unittest
from unittest.mock import patch
from types import SimpleNamespace
import pico2d as p
from player import Player
from combat import Combat
from characters import CHARACTERS
from characters import ATLAS_MANIFEST
from inventory import Inventory


class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.loader = patch('player.p.load_image')
        self.load_image = self.loader.start()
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
        self.assertEqual(distances, [30, 36, 43, 33, 40])

    def test_each_character_loads_one_atlas_with_safe_frame_gaps(self):
        for character in CHARACTERS:
            self.load_image.reset_mock()
            self.player.equip_character(character)
            self.assertEqual(self.load_image.call_count, 1)
            self.assertTrue(self.load_image.call_args.args[0].endswith(character.name + '_atlas.png'))
            atlas = ATLAS_MANIFEST[character.name]
            frames = list(atlas['frames'].values())
            for index, first in enumerate(frames):
                for second in frames[index + 1:]:
                    first_right, second_right = first[0] + first[2], second[0] + second[2]
                    first_top, second_top = first[1] + first[3], second[1] + second[3]
                    horizontal_overlap = first[0] < second_right and second[0] < first_right
                    vertical_overlap = first[1] < second_top and second[1] < first_top
                    if horizontal_overlap:
                        self.assertGreaterEqual(max(second[1] - first_top, first[1] - second_top), 128)
                    if vertical_overlap:
                        self.assertGreaterEqual(max(second[0] - first_right, first[0] - second_right), 128)
            for x, y, width, height in frames:
                self.assertGreaterEqual(x, 64)
                self.assertGreaterEqual(y, 64)
                self.assertLessEqual(x + width + 64, atlas['width'])
                self.assertLessEqual(y + height + 64, atlas['height'])

    def test_inventory_keyboard_and_mouse(self):
        ui = Inventory()
        ui.is_open = True
        ui.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_3), self.player, self.combat)
        self.assertEqual(self.player.character.name, 'tail')
        ui.handle_event(SimpleNamespace(type=p.SDL_MOUSEBUTTONDOWN, button=p.SDL_BUTTON_LEFT,
                                       x=900, y=719-455), self.player, self.combat)
        self.assertEqual(self.player.character.name, 'dummy')
        self.assertEqual(self.combat.hp, 50)
