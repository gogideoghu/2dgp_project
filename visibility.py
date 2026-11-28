"""Horizontal slices of the shadows cast by rectangular collision walls."""
import math
from functools import lru_cache

import pico2d as p
from pico2d import pico2d as canvas
import settings as s


FOG_COLOR = (33, 35, 38, 95)
STRIP_HEIGHT = 3


def shadow_span(eye, wall, y):
    """World x interval blocked on row y, projected from the player's eye."""
    ex, ey = eye
    left, bottom, right, top = wall
    dy = y - ey
    if dy == 0:
        if not bottom < ey < top:
            return None
        near, far = 0, 1
    else:
        a, b = (bottom-ey)/dy, (top-ey)/dy
        near, far = max(0, min(a, b)), min(1, max(a, b))
        if near >= far:
            return None
    # At fraction t along the sight line, wall x projects to ex + (x-ex)/t.
    lo = (left-ex)/far
    hi = (right-ex)/far
    if left < ex:
        lo = (left-ex)/near if near else -math.inf
    if right > ex:
        hi = (right-ex)/near if near else math.inf
    return ex + lo, ex + hi


def clear_sight(eye, x, y, walls):
    for wall in walls:
        span = shadow_span(eye, wall, y)
        if span and span[0] < x < span[1]:
            return False
    return True


def player_eye(player):
    return player.x, player.y + s.COLLISION_HEIGHT * .8


class Sight:
    def __init__(self, player, world):
        self.eye = player_eye(player)
        self.cx, self.cy = world.camera_x, world.camera_y
        # Include a margin for actors whose sprites extend into the viewport.
        self.walls = tuple(w for w in world.walls
                           if w[2] >= self.cx-200 and w[0] <= self.cx+s.WIDTH+200
                           and w[3] >= self.cy-250 and w[1] <= self.cy+s.HEIGHT+200)

    def visible(self, x, y):
        return clear_sight(self.eye, x, y, self.walls)

    def draw_fog(self):
        rects = fog_rects(self.eye, self.walls, self.cx, self.cy)
        if rects:
            p.SDL_SetRenderDrawColor(canvas.renderer, *FOG_COLOR)
            p.SDL_RenderFillRects(canvas.renderer, rects, len(rects))


@lru_cache(maxsize=1)
def fog_rects(eye, walls, cx, cy):
    rects = []
    for row in range(0, s.HEIGHT, STRIP_HEIGHT):
        height = min(STRIP_HEIGHT, s.HEIGHT-row)
        y = cy + s.HEIGHT - row - height/2
        spans = []
        for wall in walls:
            span = shadow_span(eye, wall, y)
            if span:
                left = max(cx, span[0])
                right = min(cx+s.WIDTH, span[1])
                if left < right:
                    spans.append((round(left-cx), round(right-cx)))
        # Paint each pixel once even when several walls cast the same shadow.
        start = end = 0
        for left, right in sorted(spans):
            if left > end:
                if start < end:
                    rects.append(p.SDL_Rect(start, row, end-start, height))
                start = left
            end = max(end, right)
        if start < end:
            rects.append(p.SDL_Rect(start, row, end-start, height))
    return (p.SDL_Rect * len(rects))(*rects)
