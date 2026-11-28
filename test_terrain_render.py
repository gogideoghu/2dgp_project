import ctypes
from unittest import TestCase
from unittest.mock import patch

import pico2d as p

from terrain_render import CHUNK, RADIUS, Outline, StoneTerrain, round_corners, surface


class TerrainRenderTests(TestCase):
    def test_adjoining_floor_tiles_render_like_one_continuous_slab(self):
        terrain = StoneTerrain((182,204,202))
        pixels = []
        def capture(renderer, dest):
            pixels.append(ctypes.string_at(dest.contents.pixels, dest.contents.pitch*CHUNK))
            return True
        def render(blocks):
            pixels.clear()
            terrain.set_blocks(blocks)
            for x in (0,CHUNK):
                terrain.paint_chunk(x,0)
            return tuple(pixels)
        with patch('terrain_render.p.SDL_CreateTextureFromSurface',side_effect=capture), patch('terrain_render.p.Image'):
            continuous = render(((30,70,950,340),))
            divided = render(((30,70,350,340),(350,70,509,340),(509,70,517,340),(517,70,950,340)))
        self.assertEqual(continuous,divided)
        for chunk in continuous:
            def color_at(x,y):
                offset = ((CHUNK-1-y)*CHUNK+x)*4
                return chunk[offset:offset+4]
            self.assertEqual(color_at(56,360)[3],0)
            self.assertGreaterEqual(color_at(56,220)[3],250)
            self.assertNotEqual(color_at(56,339),color_at(56,220))

    def test_only_exposed_corners_of_the_union_are_rounded(self):
        # The narrow third block splits the other walls' columns far below their tops.
        blocks = ((30, 40, 90, 80), (90, 40, 150, 80), (148, 0, 150, 20))
        outline = Outline(blocks)
        corners = {(x,y): radius for x,y,dx,dy,radius in outline.corners}
        self.assertNotIn((90,80), corners)
        self.assertEqual(corners[(150,80)], RADIUS)
        self.assertEqual(corners[(30,80)], RADIUS)
        thin = Outline(((10,10,210,37),))
        self.assertEqual({corner[-1] for corner in thin.corners}, {8})

        dest = surface(CHUNK, CHUNK)
        try:
            white = p.SDL_MapRGBA(dest.contents.format, 255, 255, 255, 255)
            p.SDL_FillRect(dest, None, white)
            round_corners(dest, outline.corners, 0, 0)
            def alpha(x, y):
                addr = dest.contents.pixels+(CHUNK-1-y)*dest.contents.pitch+x*4+3
                return ctypes.c_ubyte.from_address(addr).value
            self.assertEqual(alpha(149,79), 0)
            self.assertEqual(alpha(90,79), 255)
            self.assertEqual(alpha(145,73), 255)
            self.assertTrue(any(0 < alpha(x,78) < 255 for x in range(138,150)))
        finally:
            p.SDL_FreeSurface(dest)

    def test_solid_updates_invalidate_the_cached_collision_outline(self):
        terrain = StoneTerrain((200,200,200))
        floor, gate = (0,0,500,80), (280,80,320,260)
        terrain.set_blocks((floor,gate))
        terrain.chunks[(0,0)] = None
        terrain.set_blocks((floor,gate))
        self.assertIn((0,0), terrain.chunks)
        terrain.set_blocks((floor,))
        self.assertFalse(terrain.chunks)
        self.assertEqual(terrain.outline.faces, [floor])
