"""Replay camera movement with real key events and 120 Hz game updates."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pico2d as p

import settings as s
from game_menu import Game
from levels.campaign import CampaignLevel
from levels.sandbox import SandboxLevel
from levels.tutorial import TutorialLevel


class CameraTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for mock in (
            patch('levels.campaign.SAVE', Path(temp.name) / 'test.json'),
            patch('player.p.load_image'),
        ):
            mock.start()
            self.addCleanup(mock.stop)
        self.game = Game()
        self.game.start(CampaignLevel)
        self.level = self.game.level
        self.addCleanup(self.level.close)
        self.world, self.hero = self.level.world, self.level.player

    def key(self, key, down):
        self.game.event(SimpleNamespace(type=p.SDL_KEYDOWN if down else p.SDL_KEYUP, key=key))

    def tap(self, key):
        self.key(key, True)
        self.key(key, False)

    def tick(self, count):
        positions = []
        for _ in range(count):
            self.game.update(1 / 120)
            positions.append(self.world.camera_y)
        return positions

    def test_normal_jump_and_fast_fall_hold_the_same_floor(self):
        start = self.world.camera_y
        for key in (None, p.SDLK_s, p.SDLK_DOWN):
            with self.subTest(key=key):
                self.tap(p.SDLK_w)
                heights = self.tick(46)
                self.assertFalse(self.hero.is_grounded)
                if key is not None:
                    self.tap(key)
                    heights.extend(self.tick(1))
                    self.assertLessEqual(self.hero.vy, -s.FAST_FALL_SPEED)
                heights.extend(self.tick(150))
                self.assertTrue(self.hero.is_grounded)
                self.assertEqual(set(heights), {start})

    def test_fast_fall_cancels_an_upward_pan_without_rebound(self):
        start = self.world.camera_y
        self.tap(p.SDLK_w)
        self.tick(45)
        self.tap(p.SDLK_w)
        self.tick(30)
        peak = self.world.camera_y
        self.assertGreater(peak, start)
        self.tap(p.SDLK_DOWN)
        heights = [peak, *self.tick(190)]
        self.assertEqual(heights, sorted(heights, reverse=True))
        self.assertEqual(heights[-1], start)

    def test_deep_drop_follows_feet_and_stops_at_new_landing(self):
        self.level.place((9120, 8198))
        self.tap(p.SDLK_s)
        self.tick(6)
        self.assertFalse(self.hero.is_grounded)
        self.tap(p.SDLK_DOWN)
        for _ in range(230):
            before = self.world.camera_y
            self.tick(1)
            self.assertLessEqual(self.world.camera_y, before)
            self.assertLess(before - self.world.camera_y, 18)
            feet = self.hero.y - self.world.camera_y
            self.assertGreaterEqual(feet, 90)
            self.assertLessEqual(feet, self.world.camera_height)
        self.assertEqual(self.hero.y, 7507)
        self.assertEqual(self.world.camera_y, 7507 - self.world.camera_height)

    def test_higher_landing_eases_up_without_a_single_frame_jump(self):
        start = self.world.camera_y
        self.key(p.SDLK_d, True)
        self.tap(p.SDLK_w)
        heights = self.tick(72)
        self.key(p.SDLK_d, False)
        heights.extend(self.tick(190))
        self.assertEqual(heights, sorted(heights))
        self.assertEqual(heights[-1] - start, 156)
        self.assertLess(max(b - a for a, b in zip(heights, heights[1:])), 4)

    def test_short_reversals_and_a_sudden_pull(self):
        x = self.world.camera_x
        for key in (p.SDLK_d, p.SDLK_a):
            self.key(key, True)
            self.tick(17)
            self.key(key, False)
            self.assertEqual(self.world.camera_x, x)
        self.hero.x += 270
        for _ in range(180):
            before = self.world.camera_x
            self.world.track(self.hero)
            self.assertLessEqual(self.world.camera_x - before, 7)
            self.assertGreaterEqual(self.world.camera_x, before)
        self.assertGreater(self.world.camera_x, x)

    def test_pause_and_relocation_reset_view_without_drift(self):
        self.hero.x += 240
        self.tick(8)
        eye = self.world.eye
        self.level.map_open = True
        self.tick(120)
        self.level.map_open = False
        self.level.inventory.is_open = True
        self.tick(120)
        self.level.inventory.is_open = False
        self.assertEqual(eye, self.world.eye)
        self.level.place((9120, 8198))
        x, y = self.world.camera_x, self.world.camera_y
        self.assertEqual((x, y), (9120 - s.WIDTH / 2, 8198 - self.world.camera_height))
        self.assertEqual(self.world.eye, (x, y, x + s.WIDTH, y + s.HEIGHT))
        self.tick(30)
        self.assertEqual((self.world.camera_x, self.world.camera_y), (x, y))

    def test_other_levels_use_the_same_airborne_window(self):
        for factory in (SandboxLevel, TutorialLevel):
            level = factory()
            world, player = level.world, level.player
            player.y = world.camera_height + 160
            world.follow(player)
            start = world.camera_y
            player.is_grounded = False
            player.y += s.JUMP_HEIGHT
            world.track(player)
            self.assertEqual(world.camera_y, start)
            player.fast_falling = True
            player.vy = -s.FAST_FALL_SPEED
            world.track(player)
            self.assertEqual(world.camera_y, start)
