import unittest
from unittest.mock import Mock, patch
import pico2d as p
import settings as s
from player import Player
from characters import CHARACTERS
from levels.sandbox import SandboxWorld, SPAWN_X


class WorldTests(unittest.TestCase):
    def test_panorama_samples_inside_the_original_at_both_map_edges(self):
        world = SandboxWorld()
        image = Mock(w=3000, h=2000)
        world.textures = {'background': image}
        for x, y, expected in ((0, 0, (0, 0)), (world.width-s.WIDTH, world.height-s.HEIGHT, (440, 560))):
            world.camera_x, world.camera_y = x, y
            world.draw_background()
            image.clip_draw.assert_called_with(*expected, 2560, 1440, s.WIDTH/2, s.HEIGHT/2, s.WIDTH, s.HEIGHT)

    def make_player(self, character):
        with patch('player.p.load_image'):
            player = Player()
            player.equip_character(character)
        player.world = SandboxWorld()
        return player

    def test_low_wall_single_jump_for_all_characters(self):
        for character in CHARACTERS:
            player = self.make_player(character)
            player.x = 1410
            player.keys = {p.SDLK_a}
            player.jump_requested = True
            landed = False
            for _ in range(120):
                player.update(1/120)
                # Release horizontal input over the platform rather than overshooting it.
                if player.x <= 1315:
                    player.keys.clear()
                if player.is_grounded and player.y > s.GROUND_Y:
                    landed = True
                    break
            self.assertTrue(landed, character.name)
            self.assertEqual(player.y, s.GROUND_Y + 140)
            self.assertEqual(player.vy, 0)

    def test_taller_walls_block_jump_and_dash(self):
        for character in CHARACTERS:
            for left, _, right, top in (SandboxWorld().walls[0], *SandboxWorld().walls[2:]):
                player = self.make_player(character)
                player.x = left - 30
                player.keys = {p.SDLK_d}
                player.jump_requested = player.dash_requested = True
                for _ in range(120):
                    player.update(1/120)
                    self.assertLessEqual(player.x + s.COLLISION_WIDTH/2, left)
                    self.assertLess(player.y, top)
                self.assertLess(player.y, top)

    def test_walk_off_and_camera_and_swap(self):
        player = self.make_player(CHARACTERS[0])
        player.x, player.y = 1370, s.GROUND_Y + 140
        player.keys = {p.SDLK_d}
        for _ in range(120):
            player.update(1/120)
        self.assertEqual(player.y, s.GROUND_Y)
        player.x = SPAWN_X
        with patch('player.p.load_image'):
            player.equip_character(CHARACTERS[2])
        self.assertEqual(player.x, SPAWN_X)
        player.world.follow(player)
        self.assertEqual(player.x-player.world.camera_x, s.WIDTH/2)
        player.x = player.world.width
        player.world.follow(player)
        self.assertEqual(player.world.camera_x, player.world.width-s.WIDTH)

    def test_camera_follows_vertical_jump_and_clamps_to_world(self):
        player = self.make_player(CHARACTERS[0])
        player.x, player.y = SPAWN_X, s.CAMERA_FOLLOW_HEIGHT + 120
        player.world.follow(player)
        self.assertAlmostEqual(player.world.camera_y, 120)
        player.y = player.world.height + 500
        player.world.follow(player)
        self.assertEqual(player.world.camera_y, player.world.height - s.HEIGHT)
