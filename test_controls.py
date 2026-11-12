import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
import pico2d as p
from tutorial import create_session
from controls import handle_character_event


class ControlsTests(unittest.TestCase):
    def setUp(self):
        with patch('player.p.load_image', return_value=Mock()):
            self.world, self.player, self.combat = create_session()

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
