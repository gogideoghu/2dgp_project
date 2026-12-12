"""Rendering checks for the painted rooms and devices in Dry Dock 7."""

import math
import os
import unittest
from unittest.mock import patch

from display import game_canvas
from levels.drydock_art import CORE, SHEETS, SPRITES, DrydockArt, join_spans


class DrydockArtTests(unittest.TestCase):
    def setUp(self):
        self.art = DrydockArt()

    def test_every_source_rectangle_fits_the_shipped_sheet(self):
        self.assertEqual(len(SPRITES), sum(len(sheet) for sheet in SHEETS.values()))
        with patch.dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'), game_canvas(True):
            try:
                for name, (sheet, (x, y, width, height)) in SPRITES.items():
                    with self.subTest(sprite=name):
                        texture = self.art.texture(sheet)
                        self.assertGreater(min(width, height), 0)
                        self.assertGreaterEqual(min(x, y), 0)
                        self.assertLessEqual(x + width, texture.w)
                        self.assertLessEqual(y + height, texture.h)
                        self.art.sprite(name, 640, 360, 70, tint=(129, 193, 212), alpha=200)
                for pose in CORE:
                    for direction in (-1, 1):
                        self.art.core(640, 240, pose, direction)
                for sheet in ('deck', 'crane', 'engine'):
                    self.assertGreaterEqual(self.art.texture(sheet).w, 1280)
                    self.assertGreaterEqual(self.art.texture(sheet).h, 720)
            finally:
                self.art.images.clear()

    def test_region_transitions_and_shared_effect_cache(self):
        with (
            patch('levels.drydock_art.p.load_image') as load,
            patch('levels.drydock_art.p.SDL_SetTextureScaleMode'),
            patch('levels.drydock_art.p.SDL_SetTextureColorMod'),
            patch('levels.drydock_art.p.SDL_SetTextureAlphaMod'),
        ):
            load.return_value.w = 1672
            load.return_value.h = 941
            for y, expected in (
                (1000, {'engine'}),
                (3900, {'engine', 'deck'}),
                (8100, {'deck'}),
                (10600, {'crane'}),
            ):
                self.art.backdrop(9000, y)
                self.art.finish()
                self.assertEqual(set(self.art.images), expected)
            self.art.core(600, 220, 'idle', 1)
            self.art.sprite('sparks', 650, 260, 230)
            self.art.finish()
            self.assertEqual(set(self.art.images), {'core', 'fx'})
            self.art.finish()
            self.assertEqual(set(self.art.images), {'fx'})
            self.art.sprite('bolt', 650, 260, 120)
            self.assertEqual(load.call_count, 5)

    def test_rotated_gate_overlap_and_off_screen_culling(self):
        with (
            patch('levels.drydock_art.p.load_image') as load,
            patch('levels.drydock_art.p.SDL_SetTextureScaleMode'),
        ):
            load.return_value.h = 887
            self.art.sprite('armored', 240, -300, 320, 40, angle=math.pi / 2)
            load.assert_not_called()
            self.art.sprite('armored', 240, -90, 320, 40, angle=math.pi / 2)
            load.return_value.clip_composite_draw.assert_called_once()

    def test_trim_joins_subdivisions_but_keeps_real_gaps(self):
        faces = [(0, 1, 10, 20), (0, 56, 10, 76), (10, 5, 15, 20), (16, 5, 32, 20)]
        self.assertCountEqual(join_spans(faces), [(0, 5, 15, 20), (16, 5, 32, 20), (0, 56, 10, 76)])

    def test_beam_follows_landing_plane_without_pixel_gaps(self):
        with patch.object(self.art, 'sprite') as draw:
            self.art.beam('bridge', 23, 980, 415, 29, 380)
            edge = 23
            for call in draw.call_args_list:
                _, x, y, width, height = call.args
                self.assertEqual(x - width / 2, edge)
                self.assertEqual(y + height / 2, 415)
                edge = x + width / 2
            self.assertEqual(edge, 980)
