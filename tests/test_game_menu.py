import os
import unittest
from ctypes import byref
from types import SimpleNamespace
from unittest.mock import patch

import pico2d as p
from display import canvas
from game_menu import CHOICES, Game, button_bounds
from levels.sandbox import SandboxLevel
from levels.tutorial import TutorialLevel
from main import main
import settings as s


class MenuTests(unittest.TestCase):
    def test_main_renders_both_levels_and_returns_to_the_same_menu(self):
        self.assertEqual([label for label, _ in CHOICES], ['본편 · 7번 건선거', '기본 테스트맵', '튜토리얼 레벨', 'VESSEL 월드 V2'])
        route = [('menu', p.SDLK_DOWN), ('menu', p.SDLK_DOWN), ('menu', p.SDLK_RETURN), ('tutorial', p.SDLK_ESCAPE),
                 ('menu', 'click sandbox'), ('sandbox', p.SDLK_TAB),
                 ('inventory', p.SDLK_ESCAPE), ('sandbox', p.SDLK_ESCAPE),
                 ('menu', p.SDLK_ESCAPE)]
        visited = []
        draw = Game.draw

        def draw_and_press(game, font, heading_font):
            draw(game, font, heading_font)
            expected, key = route[len(visited)]
            active = {type(None): 'menu', TutorialLevel: 'tutorial', SandboxLevel: 'sandbox'}[type(game.level)]
            if game.level and game.level.inventory and game.level.inventory.is_open:
                active = 'inventory'
            self.assertEqual(active, expected)
            visited.append(active)
            raw = p.SDL_Event()
            if key == 'click sandbox':
                left, bottom, right, top = button_bounds(1)
                raw.type = p.SDL_MOUSEBUTTONDOWN
                raw.button.windowID = p.SDL_GetWindowID(canvas.window)
                raw.button.button = p.SDL_BUTTON_LEFT
                raw.button.x, raw.button.y = (left+right)//2, s.HEIGHT-1-(bottom+top)//2
                self.assertEqual(p.SDL_PushEvent(byref(raw)), 1)
            else:
                for kind in (p.SDL_KEYDOWN, p.SDL_KEYUP):
                    raw.type, raw.key.keysym.sym = kind, key
                    self.assertEqual(p.SDL_PushEvent(byref(raw)), 1)

        with (patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'),
              patch.object(Game, 'draw', draw_and_press)):
            main(windowed=True)
        self.assertEqual(len(visited), len(route))

    @patch('player.p.load_image')
    def test_reentry_and_restart_create_fresh_level_state(self, _images):
        game = Game()

        def press(key):
            game.event(SimpleNamespace(type=p.SDL_KEYDOWN, key=key))
            game.event(SimpleNamespace(type=p.SDL_KEYUP, key=key))

        press(p.SDLK_s)
        press(p.SDLK_KP_ENTER)
        sandbox = game.level
        self.assertIsInstance(sandbox, SandboxLevel)
        self.assertEqual(len(sandbox.inventory.characters), 6)
        sandbox.world.activate_power(*sandbox.world.power_node, 1)
        self.assertTrue(sandbox.world.powered)
        press(p.SDLK_r)
        self.assertFalse(game.level.world.powered)
        self.assertIsNot(game.level, sandbox)
        press(p.SDLK_ESCAPE)
        press(p.SDLK_s)
        press(p.SDLK_SPACE)
        tutorial = game.level
        self.assertIsInstance(tutorial, TutorialLevel)
        tutorial.boss.hp = 0
        tutorial.update_objectives()
        self.assertEqual(len(tutorial.inventory.characters), 2)
        press(p.SDLK_ESCAPE)
        press(p.SDLK_RETURN)
        self.assertIsNone(game.level.inventory)
        self.assertEqual(game.level.remaining_enemies, 8)
        self.assertEqual(game.level.boss.hp, 450)
