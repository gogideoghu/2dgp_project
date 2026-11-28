import json
from pathlib import Path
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
    def test_shadow_inventory_selection_never_heals(self):
        ui = Inventory()
        ui.is_open = True
        self.combat.hp = 20
        ui.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_6), self.player, self.combat)
        self.assertEqual((self.player.character.name, self.combat.hp), ('shadow', 20))
        self.combat.equip_character(CHARACTERS[0])
        ui.handle_event(SimpleNamespace(type=p.SDL_MOUSEBUTTONDOWN, button=p.SDL_BUTTON_LEFT,
                                       x=900, y=719-180), self.player, self.combat)
        self.assertEqual(self.player.character.name, 'shadow')

    def setUp(self):
        self.loader = patch('player.p.load_image')
        self.load_image = self.loader.start()
        self.addCleanup(self.loader.stop)
        self.player = Player()
        self.combat = Combat(self.player)
        self.combat.quiet_time = 4.0

    def test_health_cap_never_heals(self):
        self.combat.take_damage(50)
        self.combat.equip_character(CHARACTERS[2])
        self.assertEqual(self.combat.hp, 50)
        self.combat.hp = 20
        self.combat.equip_character(CHARACTERS[0])
        self.assertEqual(self.combat.shield, 50)
        self.assertEqual((self.combat.hp, self.combat.max_hp), (20, 50))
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
            with patch('player.draw_pose') as render:
                self.player.draw()
                self.assertEqual(render.call_args.args[10], 'walk')
            self.assertLess(self.player.frame_index, len(character.frames))
        self.assertEqual(distances, [30, 36, 43, 33, 40, 41])

    def test_each_character_loads_one_atlas_with_safe_frame_gaps(self):
        for character in CHARACTERS:
            self.load_image.reset_mock()
            self.player.equip_character(character)
            self.assertEqual(self.load_image.call_count, 1)
            self.assertTrue(self.load_image.call_args.args[0].endswith(character.name + '_atlas.png'))
            atlas = ATLAS_MANIFEST[character.name]
            frames = list(atlas['frames'].values())
            self.assertEqual((atlas['width'], atlas['height']),
                             (4096, 3584 if character.name in ('chain', 'gauntlet') else 3072))
            self.assertEqual(atlas['anchor'], [256, 128])
            self.assertEqual(atlas['reference_height'], 128)
            self.assertEqual(len({tuple(frame[:2]) for frame in frames}), len(frames))
            for x, y, width, height in frames:
                self.assertEqual((width, height), (512, 512))
                self.assertEqual((x % 512, y % 512), (0, 0))
                self.assertGreaterEqual(min(x, y), 0)
                self.assertLessEqual(x + width, atlas['width'])
                self.assertLessEqual(y + height, atlas['height'])
            for left, bottom, width, height in atlas['content_bounds'].values():
                self.assertGreaterEqual(min(left, bottom), 32)
                self.assertLessEqual(left + width, 480)
                self.assertLessEqual(bottom + height, 480)

    def test_hd_atlases_preserve_all_original_pose_extents(self):
        recipe = json.loads((Path(__file__).resolve().parents[1] / 'tools/atlas_sources/recipe.json')
                            .read_text(encoding='utf-8-sig'))
        for character in CHARACTERS:
            self.assertGreaterEqual(character.sprite('idle')[2], 300)
            atlas = ATLAS_MANIFEST[character.name]
            for key, placement in recipe[character.name].items():
                with self.subTest(character=character.name, frame=key):
                    reference = character.frame_heights[tuple(atlas['frames'][key])]
                    density = reference / atlas['reference_height']
                    pivot_y = 256 if key.startswith('hook.') else 128
                    left, bottom, width, height = atlas['content_bounds'][key]
                    original = (256 + (left-256)/density, pivot_y + (bottom-pivot_y)/density,
                                width/density, height/density)
                    for value, expected in zip(original, placement['bounds']):
                        self.assertAlmostEqual(value, expected)

    def test_inventory_keyboard_and_mouse(self):
        ui = Inventory()
        ui.is_open = True
        ui.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_3), self.player, self.combat)
        self.assertEqual(self.player.character.name, 'tail')
        ui.handle_event(SimpleNamespace(type=p.SDL_MOUSEBUTTONDOWN, button=p.SDL_BUTTON_LEFT,
                                       x=900, y=719-455), self.player, self.combat)
        self.assertEqual(self.player.character.name, 'dummy')
        self.assertEqual(self.combat.hp, 50)
