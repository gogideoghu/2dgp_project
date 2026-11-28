import os
import unittest
from ctypes import byref
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pico2d as p

from campaign_menu import CampaignApp
from main import main
from save_files import slot_path


class CampaignMenuTests(unittest.TestCase):
    def test_launch_with_existing_save_and_play_from_the_menu(self):
        # Each key goes through SDL after the preceding screen has actually rendered.
        route = [
            ('title', p.SDLK_s), ('title', p.SDLK_RETURN), ('load', p.SDLK_KP_ENTER),
            ('play', p.SDLK_m), ('map', p.SDLK_ESCAPE),
            ('play', p.SDLK_TAB), ('inventory', p.SDLK_ESCAPE),
            ('play', p.SDLK_ESCAPE), ('pause', p.SDLK_w),
            ('pause', p.SDLK_RETURN), ('confirm', p.SDLK_DOWN), ('confirm', p.SDLK_RETURN),
            ('title', p.SDLK_RETURN), ('new', p.SDLK_RETURN), ('play', None),
        ]
        draw = CampaignApp.draw
        visited = []

        def draw_and_press(app, font, heading_font):
            draw(app, font, heading_font)
            screen = app.screen
            if screen == 'play' and app.game.map_open:
                screen = 'map'
            elif screen == 'play' and app.game.inventory.is_open:
                screen = 'inventory'
            expected, key = route[len(visited)]
            self.assertEqual(screen, expected)
            visited.append(screen)
            if screen == 'title':
                self.assertIsNone(app.game)
            raw = p.SDL_Event()
            if key is None:
                self.assertEqual(app.game.save, slot_path(2, directory))
                raw.type = p.SDL_QUIT
                self.assertEqual(p.SDL_PushEvent(byref(raw)), 1)
            else:
                for kind in (p.SDL_KEYDOWN, p.SDL_KEYUP):
                    raw.type, raw.key.keysym.sym = kind, key
                    self.assertEqual(p.SDL_PushEvent(byref(raw)), 1)

        with TemporaryDirectory() as temp:
            directory = Path(temp)
            old_save = slot_path(1, directory)
            original = b'{"rooms": {}, "last": "start"}'
            old_save.write_bytes(original)
            with (patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'),
                  patch('main.SAVE', old_save), patch.object(CampaignApp, 'draw', draw_and_press)):
                main(windowed=True)
            self.assertEqual(visited, [screen for screen, _ in route])
            self.assertEqual(old_save.read_bytes(), original)
            self.assertTrue(slot_path(2, directory).is_file())
