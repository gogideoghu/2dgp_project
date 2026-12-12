"""Shared SDL display for the development map and tutorial."""
from contextlib import contextmanager
from collections import OrderedDict
from ctypes import byref, c_float
import warnings

import pico2d as p
from pico2d import pico2d as canvas
import settings as s
import ui_art as art
from world import scenery_image
from visibility import Sight


def set_fullscreen(enabled):
    flags = p.SDL_WINDOW_FULLSCREEN_DESKTOP if enabled else 0
    if p.SDL_SetWindowFullscreen(canvas.window, flags) < 0:
        warnings.warn(f'Could not change display mode: {p.SDL_GetError()!r}')
        return False
    return True


def is_fullscreen():
    return bool(p.SDL_GetWindowFlags(canvas.window) & p.SDL_WINDOW_FULLSCREEN)


@contextmanager
def game_canvas(windowed=False):
    # SDL reads Windows DPI awareness at video initialization.
    p.SDL_SetHint(p.SDL_HINT_WINDOWS_DPI_AWARENESS, b'permonitorv2')
    p.SDL_SetHint(p.SDL_HINT_RENDER_SCALE_QUALITY, b'linear')
    p.open_canvas(s.WIDTH, s.HEIGHT)
    try:
        # pico2d 1.5.1 checks for None, but SDL can return a null ctypes pointer.
        if not canvas.renderer:
            canvas.renderer = p.SDL_CreateRenderer(canvas.window, -1, p.SDL_RENDERER_SOFTWARE)
        # SDL fits the logical canvas and maps mouse events into those same units.
        if p.SDL_RenderSetLogicalSize(canvas.renderer, s.WIDTH, s.HEIGHT) < 0:
            raise RuntimeError(f'Could not set logical canvas size: {p.SDL_GetError()!r}')
        p.SDL_SetRenderDrawBlendMode(canvas.renderer, p.SDL_BLENDMODE_BLEND)
        if not windowed:
            set_fullscreen(True)
        yield
    finally:
        from combat import Combat, Enemy
        from vessel_skills import VesselSkills
        Enemy._melee_image = Enemy._ranged_image = None
        Combat._effects_image = Combat._chain_wall_image = None
        VesselSkills.skill_image = None
        art.texture.cache_clear()
        scenery_image.cache_clear()
        import gc
        gc.collect()
        p.close_canvas()


class DisplayFont:
    """Rasterize glyphs at the viewport's pixel size, keeping logical layout."""

    def __init__(self, path, size):
        self.path, self.size = path, size
        self.labels = OrderedDict()

    def __enter__(self):
        self.font = p.TTF_OpenFont(self.path.encode(), self.size)
        if not self.font:
            raise OSError(f'Could not load {self.path}: {p.SDL_GetError()!r}')
        self.pixels = self.size
        return self

    def __exit__(self, *exc):
        self.labels.clear()
        p.TTF_CloseFont(self.font)

    def draw(self, x, y, text, color=(0, 0, 0)):
        if not text:
            return
        sx, sy = c_float(), c_float()
        p.SDL_RenderGetScale(canvas.renderer, sx, sy)
        pixels = max(1, round(self.size * sy.value))
        if pixels != self.pixels:
            if p.TTF_SetFontSize(self.font, pixels) < 0:
                raise RuntimeError(f'Could not resize font: {p.SDL_GetError()!r}')
            self.pixels = pixels
            self.labels.clear()
        key = (text, color)
        if key not in self.labels:
            surface = p.TTF_RenderUTF8_Blended(self.font, text.encode(), p.SDL_Color(*color, 255))
            if not surface:
                raise RuntimeError(f'Could not render text: {p.SDL_GetError()!r}')
            try:
                texture = p.SDL_CreateTextureFromSurface(canvas.renderer, surface)
                if not texture:
                    raise RuntimeError(f'Could not create text texture: {p.SDL_GetError()!r}')
                self.labels[key] = p.Image(texture)
            finally:
                p.SDL_FreeSurface(surface)
            if len(self.labels) > 64:
                self.labels.popitem(last=False)
        image = self.labels[key]
        self.labels.move_to_end(key)
        width, height = image.w * self.size / pixels, image.h * self.size / pixels
        dest = p.SDL_FRect(x, s.HEIGHT-y-height/2, width, height)
        p.SDL_RenderCopyF(canvas.renderer, image.texture, None, dest)


def game_events(on_fullscreen_change=None):
    # pico2d.get_events drops window events, including focus loss while a key is held.
    p.print_fps()
    raw = p.SDL_Event()
    while p.SDL_PollEvent(byref(raw)):
        event = p.Event(raw.type)
        if raw.type in (p.SDL_KEYDOWN, p.SDL_KEYUP):
            if raw.key.repeat:
                continue
            event.key = raw.key.keysym.sym
            if raw.type == p.SDL_KEYDOWN and event.key == p.SDLK_F11:
                enabled = not is_fullscreen()
                if set_fullscreen(enabled) and on_fullscreen_change:
                    on_fullscreen_change(enabled)
                continue
        elif raw.type == p.SDL_WINDOWEVENT:
            if raw.window.event != p.SDL_WINDOWEVENT_FOCUS_LOST:
                continue
            event.event = raw.window.event
        elif raw.type in (p.SDL_MOUSEBUTTONDOWN, p.SDL_MOUSEBUTTONUP):
            event.button, event.x, event.y = raw.button.button, raw.button.x, raw.button.y
        elif raw.type == p.SDL_MOUSEMOTION:
            event.x, event.y = raw.motion.x, raw.motion.y
        elif raw.type == p.SDL_MOUSEWHEEL:
            event.x, event.y = raw.wheel.x, raw.wheel.y
        elif raw.type != p.SDL_QUIT:
            continue
        yield event


def draw_scene(player, combat, font):
    world = player.world
    # RenderClear covers the letterbox bars as well as the logical viewport.
    p.SDL_SetRenderDrawColor(canvas.renderer, 0, 0, 0, 255)
    p.SDL_RenderClear(canvas.renderer)
    cx = cy = 0
    sight = None
    if world:
        world.follow(player)
        world.draw()
        cx, cy = world.camera_x, world.camera_y
        sight = Sight(player, world)
        sight.draw_fog()
    else:
        p.draw_rectangle(0, 0, s.WIDTH-1, s.HEIGHT-1, *s.BACKGROUND_COLOR, filled=True)
        p.draw_rectangle(0, 0, s.WIDTH-1, s.GROUND_Y, *s.GROUND_COLOR, filled=True)
    player.draw(cx, cy, combat.animation_state, combat.animation_elapsed, combat.attack_facing,
                opacity=108 if combat.cloak else 255)
    combat.draw(font, cx, cy, sight=sight)
