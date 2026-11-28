import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
import pico2d as p
from levels.tutorial import TutorialLevel
from controls import handle_character_event


class ControlsTests(unittest.TestCase):
    def setUp(self):
        with patch('player.p.load_image', return_value=Mock()):
            level = TutorialLevel()
            self.player, self.combat = level.player, level.combat

    def send(self, key, kind=p.SDL_KEYDOWN):
        handle_character_event(SimpleNamespace(type=kind, key=key), self.player, self.combat)

    def test_attack_release_and_repress(self):
        self.send(p.SDLK_u)
        self.assertEqual(self.combat.state, 'attack')
        self.combat.state = 'idle'
        self.send(p.SDLK_u)
        self.assertEqual(self.combat.state, 'idle')
        self.send(p.SDLK_u, p.SDL_KEYUP)
        self.send(p.SDLK_u)
        self.assertEqual(self.combat.state, 'attack')

    def advance(self, steps):
        self.combat.enemies.clear()
        for _ in range(steps):
            self.combat.update(1/120)

    def tap(self, key):
        self.send(key)
        self.send(key, p.SDL_KEYUP)

    def test_turn_and_attack_before_the_next_physics_tick(self):
        self.send(p.SDLK_a)
        self.send(p.SDLK_u)
        self.assertEqual(self.combat.attack_facing, -1)

    def test_arrow_movement_and_overlapping_wasd_release(self):
        self.send(p.SDLK_LEFT)
        self.assertEqual(self.player.facing, -1)
        self.send(p.SDLK_a)
        self.send(p.SDLK_LEFT, p.SDL_KEYUP)
        x = self.player.x
        self.advance(1)
        self.assertLess(self.player.x, x)
        self.send(p.SDLK_a, p.SDL_KEYUP)
        self.send(p.SDLK_RIGHT)
        x = self.player.x
        self.advance(1)
        self.assertGreater(self.player.x, x)
        self.send(p.SDLK_UP)
        self.advance(1)
        self.assertGreater(self.player.vy, 0)
        self.send(p.SDLK_w)
        self.advance(1)
        self.assertTrue(self.player.air_jump_available)
        self.send(p.SDLK_DOWN)
        self.advance(1)
        self.assertTrue(self.player.fast_falling)

    def test_tap_near_end_of_swing_chains_once_after_release(self):
        self.tap(p.SDLK_u)
        self.advance(19)
        self.tap(p.SDLK_u)
        self.advance(10)
        self.assertEqual(self.combat.state, 'attack')
        self.assertLess(self.combat.elapsed, .05)
        self.advance(28)
        self.assertEqual(self.combat.state, 'idle')

    def test_latest_tap_can_dodge_after_a_swing_and_attack_after_the_dodge(self):
        self.tap(p.SDLK_u)
        self.advance(20)
        self.tap(p.SDLK_u)
        self.tap(p.SDLK_LSHIFT)
        self.advance(9)
        self.assertGreater(self.player.dash_remaining, 0)
        self.assertEqual(self.combat.state, 'idle')
        self.advance(10)
        self.tap(p.SDLK_u)
        self.advance(10)
        self.assertEqual(self.combat.state, 'attack')
        self.assertEqual(self.player.stamina, self.player.max_stamina-1)

    def test_early_tap_expires_and_focus_loss_discards_a_late_tap(self):
        self.tap(p.SDLK_u)
        self.advance(1)
        self.tap(p.SDLK_u)
        self.advance(28)
        self.assertEqual(self.combat.state, 'idle')
        self.tap(p.SDLK_u)
        self.advance(20)
        self.tap(p.SDLK_LSHIFT)
        handle_character_event(SimpleNamespace(type=p.SDL_WINDOWEVENT,
            event=p.SDL_WINDOWEVENT_FOCUS_LOST), self.player, self.combat)
        self.advance(10)
        self.assertEqual(self.player.dash_remaining, 0)

    def test_parry_and_skill_dispatch(self):
        self.send(p.SDLK_SPACE)
        self.assertEqual(self.combat.state, 'parry')
        self.combat.state = 'idle'
        with patch.object(self.combat, 'use_skill') as skill:
            for key in (p.SDLK_i, p.SDLK_j, p.SDLK_k):
                self.send(key)
            self.assertEqual([call.args[0] for call in skill.call_args_list], [0, 1, 2])

    def test_focus_loss_clears_movement_requests(self):
        self.send(p.SDLK_w)
        self.send(p.SDLK_LSHIFT)
        self.assertTrue(self.player.jump_requested)
        handle_character_event(SimpleNamespace(type=p.SDL_WINDOWEVENT,
            event=p.SDL_WINDOWEVENT_FOCUS_LOST), self.player, self.combat)
        self.assertFalse(self.player.keys)
        self.assertFalse(self.player.jump_requested or self.player.dash_requested)
