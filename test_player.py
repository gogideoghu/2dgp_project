import unittest
from types import SimpleNamespace
from unittest.mock import patch
import pico2d as p
import settings as s
from player import Player


class MovementTests(unittest.TestCase):
    def setUp(self):
        with patch('player.p.load_image'):
            self.player = Player()

    def key(self, key, down=True):
        self.player.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN if down else p.SDL_KEYUP, key=key))

    def test_input_and_boundaries(self):
        self.key(p.SDLK_a)
        self.player.update(.1)
        self.assertEqual(self.player.x, s.PLAYER_START_X - 30)
        self.assertEqual(self.player.facing, -1)
        self.key(p.SDLK_d)
        x = self.player.x
        self.player.update(.1)
        self.assertEqual(self.player.x, x)
        self.key(p.SDLK_a, False)
        self.player.update(10)
        self.assertLessEqual(self.player.x + self.player.display_width / 2, s.WIDTH)
        self.key(p.SDLK_d, False)
        x = self.player.x
        self.player.update(.1)
        self.assertEqual(self.player.x, x)

    def test_jump_allows_one_air_jump_but_not_a_third(self):
        self.key(p.SDLK_w)
        self.player.update(.1)
        self.assertGreater(self.player.y, s.GROUND_Y)
        self.key(p.SDLK_w, False)
        self.key(p.SDLK_w)
        self.player.update(.1)
        self.assertAlmostEqual(self.player.vy, s.JUMP_SPEED - s.GRAVITY * .1)
        self.assertFalse(self.player.air_jump_available)
        self.key(p.SDLK_w, False)
        self.key(p.SDLK_w)
        vy = self.player.vy
        self.player.update(.1)
        self.assertAlmostEqual(self.player.vy, vy - s.GRAVITY * .1)
        for _ in range(120):
            self.key(p.SDLK_w)
            self.player.update(1 / 60)
        self.assertEqual(self.player.y, s.GROUND_Y)
        self.assertEqual(self.player.vy, 0)
        self.assertTrue(self.player.is_grounded)

    def test_frame_rate_independence(self):
        results = []
        for fps in (30, 60, 144):
            self.setUp()
            self.key(p.SDLK_d)
            self.key(p.SDLK_w)
            self.key(p.SDLK_LSHIFT)
            for _ in range(fps // 2):
                self.player.update(1 / fps)
            results.append((self.player.x, self.player.y))
        for x, y in results[1:]:
            self.assertAlmostEqual(x, results[0][0])
            self.assertAlmostEqual(y, results[0][1])

    def test_animation_and_dash_facing(self):
        self.key(p.SDLK_d)
        self.player.update(.1)
        self.assertEqual(self.player.animation, 'walk')
        self.assertEqual(self.player.frame_index, 1)
        self.key(p.SDLK_LSHIFT)
        self.player.update(.02)
        self.assertEqual(self.player.animation, 'dash')
        first = self.player.frame_index
        self.key(p.SDLK_d, False)
        self.key(p.SDLK_a)
        self.player.update(.04)
        self.assertGreater(self.player.frame_index, first)
        self.player.draw()
        self.assertEqual(self.player.image.clip_composite_draw.call_args.args[5], '')
        self.player.update(.2)
        self.assertEqual(self.player.animation, 'walk')
        self.player.draw()
        self.assertEqual(self.player.image.clip_composite_draw.call_args.args[5], 'h')
        self.key(p.SDLK_a, False)
        self.player.update(.1)
        self.assertEqual((self.player.animation, self.player.frame_index), ('idle', 0))


if __name__ == '__main__':
    unittest.main()
