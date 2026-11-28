import unittest
from unittest.mock import patch
from types import SimpleNamespace
import pico2d as p
import settings as s
from player import Player
from levels.sandbox import SandboxWorld
from characters import CHARACTERS


class AdvancedMovementTests(unittest.TestCase):
    def make(self):
        with patch('player.p.load_image'):
            return Player()

    def press(self, player, key):
        player.handle_event(SimpleNamespace(type=p.SDL_KEYUP, key=key))
        player.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=key))

    def advance(self, player, seconds):
        for _ in range(round(seconds * 120)):
            player.update(1/120)

    def test_dash_jump_boost_and_expiration(self):
        for direction, key in ((1, p.SDLK_d), (-1, p.SDLK_a)):
            player = self.make()
            player.facing = direction
            self.press(player, p.SDLK_LSHIFT)
            self.advance(player, .18)
            x = player.x
            self.press(player, p.SDLK_w)
            self.advance(player, .15)
            self.assertGreater((player.x-x)*direction, 60)
            self.assertFalse(player.is_grounded)
        player = self.make()
        self.press(player, p.SDLK_LSHIFT)
        self.advance(player, .5)
        self.press(player, p.SDLK_w)
        player.update(1/120)
        self.assertEqual(player.air_boost, 0)

    def test_same_wall_repeat_for_each_character(self):
        for character in CHARACTERS:
            player = self.make()
            player.character = character
            player.world = SandboxWorld()
            player.x, player.y = 2576, 150
            player.is_grounded = False
            player.keys = {p.SDLK_d}
            self.advance(player, .05)
            self.assertEqual(player.wall_side, 1)
            y = player.y
            self.advance(player, .5)
            self.assertAlmostEqual(player.y, y - s.WALL_SLIDE_SPEED * .5)
            for _ in range(3):
                y = player.y
                self.press(player, p.SDLK_w)
                self.advance(player, .5)
                self.assertGreater(player.y, y + 50)
                self.assertEqual(player.wall_side, 1)

    def test_wall_slide_both_sides_frame_rates_and_landing(self):
        for x, side in ((2576, 1), (2754, -1)):
            for fps in (30, 60, 144):
                player = self.make()
                player.world = SandboxWorld()
                player.x, player.y = x, 400
                player.is_grounded = False
                player.world.attach_wall(player)
                for _ in range(fps):
                    player.update(1 / fps)
                self.assertAlmostEqual(player.y, 400 - s.WALL_SLIDE_SPEED)
                self.assertEqual(player.wall_side, side)
                self.assertEqual(player.animation, 'wall')
                self.assertEqual(player.x, x)
                self.advance(player, 6)
                self.assertEqual((player.y, player.vy, player.wall_side), (s.GROUND_Y, 0, 0))
                self.assertTrue(player.is_grounded)

    def test_moving_away_restores_gravity(self):
        player = self.make()
        player.world = SandboxWorld()
        player.x, player.y = 2576, 400
        player.is_grounded = False
        player.world.attach_wall(player)
        self.press(player, p.SDLK_a)
        player.update(.1)
        self.assertEqual(player.wall_side, 0)
        self.assertLess(player.vy, -s.WALL_SLIDE_SPEED)

    def test_air_jump_is_available_once_for_every_character(self):
        for character in CHARACTERS:
            player = self.make()
            player.character = character
            self.press(player, p.SDLK_w)
            player.update(1/120)
            first_y = player.y
            self.advance(player, .2)
            self.press(player, p.SDLK_w)
            player.update(1/120)
            self.assertGreater(player.vy, s.JUMP_SPEED - s.GRAVITY / 60, character.name)
            self.assertFalse(player.air_jump_available, character.name)
            self.advance(player, .1)
            second_y = player.y
            self.press(player, p.SDLK_w)
            player.update(1/120)
            self.assertLess(player.vy, s.JUMP_SPEED - s.GRAVITY / 120, character.name)
            self.assertGreater(second_y, first_y, character.name)

    def test_late_ledge_jump_preserves_the_air_jump_until_grace_expires(self):
        for delay, free in ((.05, True), (.15, False)):
            with self.subTest(delay=delay):
                player = self.make()
                player.world = SandboxWorld()
                player.x, player.y = 1403, s.GROUND_Y + 140
                self.press(player, p.SDLK_d)
                self.advance(player, delay)
                self.assertFalse(player.is_grounded)
                self.press(player, p.SDLK_w)
                self.advance(player, 1/120)
                self.assertGreater(player.vy, 0)
                self.assertEqual(player.air_jump_available, free)
                self.assertEqual(player.stamina, player.max_stamina - int(not free))
                if free:
                    self.press(player, p.SDLK_w)
                    self.advance(player, 1/120)
                    self.assertFalse(player.air_jump_available)

    def test_jump_tap_before_landing_is_consumed_once_or_expires(self):
        for clearance, should_jump in ((16, True), (160, False)):
            for surface in (s.GROUND_Y, s.GROUND_Y + 140):
                with self.subTest(clearance=clearance, surface=surface):
                    player = self.make()
                    player.world = SandboxWorld()
                    player.x = 1315 if surface > s.GROUND_Y else 550
                    player.y, player.vy = surface + clearance, -300
                    player.is_grounded = player.air_jump_available = False
                    self.press(player, p.SDLK_w)
                    player.handle_event(SimpleNamespace(type=p.SDL_KEYUP, key=p.SDLK_w))
                    self.advance(player, .35)
                    self.assertEqual(player.y > surface, should_jump)
                    self.assertEqual(player.stamina, player.max_stamina)
                    self.advance(player, 1.3)
                    self.assertTrue(player.is_grounded)
                    self.assertEqual(player.y, surface)

    def test_s_fast_falls_each_character_from_air_or_wall(self):
        for character in CHARACTERS:
            player = self.make()
            player.character = character
            player.world = SandboxWorld()
            player.x, player.y = 2576, 400
            player.is_grounded = False
            player.world.attach_wall(player)
            self.press(player, p.SDLK_s)
            player.update(1/120)
            self.assertTrue(player.fast_falling, character.name)
            self.assertEqual(player.wall_side, 0, character.name)
            self.assertLessEqual(player.vy, -s.FAST_FALL_SPEED, character.name)
            self.advance(player, .5)
            self.assertEqual(player.y, s.GROUND_Y, character.name)
            self.assertFalse(player.fast_falling, character.name)

    def test_fast_fall_platform_and_no_key_repeat(self):
        player = self.make()
        player.world = SandboxWorld()
        player.x, player.y = 1315, 500
        player.is_grounded = False
        self.press(player, p.SDLK_s)
        player.handle_event(SimpleNamespace(type=p.SDL_KEYDOWN, key=p.SDLK_s))
        self.assertTrue(player.fast_fall_requested)
        self.advance(player, .05)
        self.advance(player, .4)
        self.assertEqual(player.y, s.GROUND_Y + 140)
        self.assertTrue(player.is_grounded)
