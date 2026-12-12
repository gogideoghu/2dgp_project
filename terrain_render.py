"""Cached stonework aligned to each level's collision geometry."""
import ctypes
import math
from collections import OrderedDict
from functools import lru_cache
import weakref

import pico2d as p
import pico2d.pico2d as canvas
import settings as s


CHUNK = 512
TILE = 384
RADIUS = 12
# The edge marks the actual walking surface even on a thin ledge.
CAP_LAYERS = ((0, 2, 176), (2, 4, 128), (4, 6, 87), (6, 9, 53), (9, 13, 22))


class Outline:
    def __init__(self, blocks):
        # Join solids within each vertical slab before deciding which edges see air.
        xs = sorted({x for l, b, r, t in blocks for x in (l, r)})
        columns = []
        for l, r in zip(xs, xs[1:]):
            spans = []
            for b, t in sorted((b, t) for x, b, end, t in blocks if x <= l < end):
                if spans and b <= spans[-1][1]:
                    spans[-1] = (spans[-1][0], max(t, spans[-1][1]))
                else:
                    spans.append((b, t))
            columns.append(spans)
        self.faces = []
        self.corners = []
        for i, spans in enumerate(columns):
            l, r = xs[i:i+2]
            for b, t in spans:
                self.faces.append((l, b, r, t))
                for x, direction, neighbor in ((l, 1, i-1), (r, -1, i+1)):
                    adjacent = columns[neighbor] if 0 <= neighbor < len(columns) else ()
                    for y, vertical in ((b, 1), (t, -1)):
                        if any(low <= y <= high for low, high in adjacent):
                            continue
                        # A subdivision elsewhere in the room must not flatten this corner.
                        width = 0
                        col = i
                        while 0 <= col < len(columns) and width < 2*RADIUS:
                            if not any((low if vertical == 1 else high) == y for low, high in columns[col]):
                                break
                            width += xs[col+1]-xs[col]
                            col += direction
                        clearance = min((vertical*(edge-y) for span in adjacent for edge in span
                                         if vertical*(edge-y) > 0), default=RADIUS)
                        radius = min(RADIUS, width//2, (t-b)*3//10, clearance)
                        if radius:
                            self.corners.append((x, y, direction, vertical, radius))


def surface(width, height):
    result = p.SDL_CreateRGBSurfaceWithFormat(0, width, height, 32, p.SDL_PIXELFORMAT_RGBA32)
    if not result:
        raise RuntimeError(p.SDL_GetError())
    return result


class Material:
    def __init__(self, path):
        source = p.IMG_Load(str(path).encode('utf-8'))
        if not source:
            raise OSError(f'Cannot load terrain texture {path}')
        try:
            self.tile = surface(TILE, TILE)
            weakref.finalize(self, p.SDL_FreeSurface, self.tile)
            if p.SDL_BlitScaled(source, None, self.tile, None) != 0:
                raise RuntimeError(p.SDL_GetError())
        finally:
            p.SDL_FreeSurface(source)
        p.SDL_SetSurfaceBlendMode(self.tile, p.SDL_BLENDMODE_BLEND)

    def paint(self, dest, rect, origin):
        left, bottom, right, top = rect
        ox, oy = origin
        while top > bottom:
            v = -top % TILE
            height = min(TILE-v, top-bottom)
            x = left
            while x < right:
                u = x % TILE
                width = min(TILE-u, right-x)
                src = p.SDL_Rect(u, v, width, height)
                dst = p.SDL_Rect(x-ox, oy+CHUNK-top, width, height)
                p.SDL_BlitSurface(self.tile, src, dest, dst)
                x += width
            top -= height


@lru_cache(maxsize=1)
def materials():
    folder = s.IMAGE_PATH.parent / 'assets' / 'environment'
    return Material(folder/'vessel_stone.png'), Material(folder/'vessel_floor.png')


def round_corners(dest, corners, ox, oy):
    # Only the alpha channel changes. The stone grain continues to the curved edge.
    p.SDL_LockSurface(dest)
    try:
        pixels = dest.contents.pixels
        pitch = dest.contents.pitch
        for x, y, dx, dy, radius in corners:
            if not ox-radius <= x <= ox+CHUNK+radius or not oy-radius <= y <= oy+CHUNK+radius:
                continue
            for j in range(radius):
                py = y+j if dy > 0 else y-j-1
                if not oy <= py < oy+CHUNK:
                    continue
                row = pixels+(oy+CHUNK-1-py)*pitch
                for i in range(radius):
                    px = x+i if dx > 0 else x-i-1
                    if ox <= px < ox+CHUNK:
                        distance = math.hypot(radius-i-.5, radius-j-.5)
                        coverage = radius+.5-distance
                        if coverage < 1:
                            ctypes.c_ubyte.from_address(row+(px-ox)*4+3).value = round(255*max(0, coverage))
    finally:
        p.SDL_UnlockSurface(dest)


class StoneTerrain:
    def __init__(self, color, *, wall=None):
        self.wall = Material(wall) if wall else None
        self.tint = tuple(215+c*40//255 for c in color)
        self.body_color = tuple(base + c//18 for base,c in zip((39,43,44),color))
        self.blocks = None
        self.chunks = OrderedDict()

    def set_blocks(self, blocks):
        if self.blocks != blocks:
            self.blocks = blocks
            self.outline = Outline(blocks)
            self.chunks.clear()

    def paint_chunk(self, ox, oy):
        faces = [(max(ox,l), max(oy,b), min(ox+CHUNK,r), min(oy+CHUNK,t), t)
                 for l,b,r,t in self.outline.faces if l < ox+CHUNK and r > ox and b < oy+CHUNK and t > oy]
        if not faces:
            return None
        dest = surface(CHUNK, CHUNK)
        try:
            p.SDL_FillRect(dest, None, 0)
            stone, cap = materials()
            if self.wall:
                stone = self.wall
            for material in (stone, cap):
                p.SDL_SetSurfaceColorMod(material.tile, *self.tint)
            p.SDL_SetSurfaceAlphaMod(stone.tile, 235 if self.wall else 80)
            matte = p.SDL_MapRGBA(dest.contents.format, *self.body_color, 255)
            for l,b,r,t,edge in faces:
                # The matte base shows through a light, world-aligned grain.
                rect = p.SDL_Rect(l-ox, oy+CHUNK-t, r-l, t-b)
                p.SDL_FillRect(dest, rect, matte)
                stone.paint(dest, (l,b,r,t), (ox,oy))
                # Feather the paving into the wall face along exposed walkable tops.
                for start,end,alpha in CAP_LAYERS:
                    bottom, top = max(b,edge-end), min(t,edge-start)
                    if top > bottom:
                        p.SDL_SetSurfaceAlphaMod(cap.tile, alpha)
                        cap.paint(dest, (l,bottom,r,top), (ox,oy))
            round_corners(dest, self.outline.corners, ox, oy)
            texture = p.SDL_CreateTextureFromSurface(canvas.renderer, dest)
            if not texture:
                raise RuntimeError(p.SDL_GetError())
            return p.Image(texture)
        finally:
            p.SDL_FreeSurface(dest)

    def draw(self, camera_x, camera_y):
        x, y = round(camera_x), round(camera_y)
        for bottom in range(y//CHUNK*CHUNK, y+s.HEIGHT, CHUNK):
            for left in range(x//CHUNK*CHUNK, x+s.WIDTH, CHUNK):
                key = (left, bottom)
                if key not in self.chunks:
                    self.chunks[key] = self.paint_chunk(left, bottom)
                    if len(self.chunks) > 24:
                        self.chunks.popitem(last=False)
                self.chunks.move_to_end(key)
                image = self.chunks[key]
                if image:
                    image.draw_to_origin(left-x, bottom-y)
