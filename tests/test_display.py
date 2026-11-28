import ctypes
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import pico2d as p
from characters import CHARACTERS
from display import DisplayFont, canvas, game_canvas, game_events
from inventory import Inventory
import settings as s


class DisplayTests(unittest.TestCase):
    def test_fullscreen_preference_preserves_existing_sound_option(self):
        with TemporaryDirectory() as directory, patch.object(s, 'PREFERENCES', Path(directory)/'options.json'):
            s.PREFERENCES.write_text('{"sound": false}', encoding='utf-8')
            s.remember_fullscreen(False)
            self.assertEqual(s.read_preferences(), {'fullscreen': False, 'sound': False})

    def test_text_rasterization_tracks_output_scale(self):
        with patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'), game_canvas(True):
            with DisplayFont('C:/Windows/Fonts/consola.ttf', 18) as font:
                for scale in (1, 2, 1):
                    p.SDL_SetWindowSize(canvas.window, s.WIDTH*scale, s.HEIGHT*scale)
                    list(game_events())
                    font.draw(0, 30, 'Shield 50')
                    self.assertEqual(font.pixels, 18*scale)

    def push(self, event):
        self.assertEqual(p.SDL_PushEvent(ctypes.byref(event)), 1)
        return list(game_events())

    def toggle(self):
        event = p.SDL_Event()
        event.type = p.SDL_KEYDOWN
        event.key.windowID = p.SDL_GetWindowID(canvas.window)
        event.key.keysym.sym = p.SDLK_F11
        self.assertFalse(any(e.type == p.SDL_KEYDOWN for e in self.push(event)))

    def test_focus_loss_and_fresh_press_survive_the_sdl_queue_in_order(self):
        with patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'), game_canvas(True):
            list(game_events())
            raw = p.SDL_Event()
            raw.type, raw.key.keysym.sym = p.SDL_KEYDOWN, p.SDLK_d
            p.SDL_PushEvent(ctypes.byref(raw))
            raw.key.repeat = 1
            p.SDL_PushEvent(ctypes.byref(raw))
            focus = p.SDL_Event()
            focus.type, focus.window.event = p.SDL_WINDOWEVENT, p.SDL_WINDOWEVENT_FOCUS_LOST
            p.SDL_PushEvent(ctypes.byref(focus))
            raw.key.repeat = 0
            events = self.push(raw)
            self.assertEqual([e.type for e in events], [p.SDL_KEYDOWN, p.SDL_WINDOWEVENT, p.SDL_KEYDOWN])
            self.assertEqual(events[1].event, p.SDL_WINDOWEVENT_FOCUS_LOST)

    def test_fullscreen_toggle_and_inventory_mouse_mapping(self):
        with patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'), game_canvas():
            desktop = p.SDL_WINDOW_FULLSCREEN_DESKTOP
            self.assertEqual(p.SDL_GetWindowFlags(canvas.window) & desktop, desktop)
            logical_w, logical_h = ctypes.c_int(), ctypes.c_int()
            p.SDL_RenderGetLogicalSize(canvas.renderer, logical_w, logical_h)
            self.assertEqual((logical_w.value, logical_h.value), (s.WIDTH, s.HEIGHT))
            self.toggle()
            self.assertFalse(p.SDL_GetWindowFlags(canvas.window) & p.SDL_WINDOW_FULLSCREEN)

            inventory = Inventory()
            inventory.is_open = True
            for width, height in ((1600, 900), (1024, 768)):
                p.SDL_SetWindowSize(canvas.window, width, height)
                list(game_events())
                # Click the third row using physical pixels, including the 4:3 bars.
                scale = min(width / s.WIDTH, height / s.HEIGHT)
                click = p.SDL_Event()
                click.type = p.SDL_MOUSEBUTTONDOWN
                click.button.windowID = p.SDL_GetWindowID(canvas.window)
                click.button.button = p.SDL_BUTTON_LEFT
                click.button.x = round((width - s.WIDTH * scale)/2 + 900 * scale)
                click.button.y = round((height - s.HEIGHT * scale)/2 + 370 * scale)
                combat = Mock()
                for event in self.push(click):
                    inventory.handle_event(event, Mock(), combat)
                combat.try_equip_character.assert_called_once_with(CHARACTERS[2])
            self.toggle()
            self.assertEqual(p.SDL_GetWindowFlags(canvas.window) & desktop, desktop)
