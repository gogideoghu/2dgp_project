"""Fixed dry dock. Coordinates are global pixels, with the origin at bottom left."""

import json
import math

import pico2d as p
from pico2d import pico2d as canvas

import settings as s
from levels.stream import BASE, View, landing, touches
from terrain_render import CHUNK
from world import World

RULES = json.loads((BASE / 'rules.json').read_text('utf8'))
ZONES = RULES['zones']
OWNER = {uid: zone for zone, info in ZONES.items() for uid in info['entities']}
STATIC = {'solid', 'deck', 'partition'}
GATES = {'door', 'lock', 'hatch'}
ACTORS = {'boss', 'melee', 'ranged'}
INK = (237, 223, 183)
CYAN = (105, 229, 225)


# Extra physical dividers close open edges of the design cross-section.
# Horizontal decks have pass-through steps only at the designated shafts.
def rect(*coords):
    return tuple(round(n * 145) for n in coords)


SEALS = {
    'stern_pass': rect(32, 34, 32.2, 49.42),
    'W1.TAG': rect(34.6, 26, 34.9, 33.5),
    'P10.EXIT': rect(96.55, 31.4, 96.85, 36.7),
    'P12.LOCK': rect(127.7, 34, 128, 55.7),
    'P15.LOCK': rect(124.7, 51, 125.1, 70),
    'P16.LOCK': rect(84.2, 24, 84.6, 33.4),
    'P17.LOCK': rect(58.75, 10, 59.05, 17.1),
    'P20.LOCK': rect(98.8, 76, 99.2, 88),
    'P23.LOCK': rect(126, 19, 126.35, 21.9),
    'P14.LOCK': rect(87.4, 10, 87.67, 14.2),
    'P13.LOCK': rect(96.2, 18.5, 104, 18.8),
}
EXTRA = [
    rect(89.25, 37, 89.54, 38),
    rect(89.5, 37, 94.0, 37.3),
    rect(72, 25, 72.3, 33.42),
    rect(78, 25, 78.3, 33.42),
    rect(104, 10, 104.3, 19),
    rect(81, 14.2, 83.5, 14.5),
    rect(17.6, 49.7, 18, 50),
    rect(18, 33.1, 34.6, 33.42),
    rect(34.6, 25.42, 35, 26),
    rect(51, 17.6, 51.3, 25.42),
    rect(61, 17.6, 61.3, 25.42),
    rect(71.6, 26, 72, 33.42),
    rect(17.65, 39, 18, 49.7),
    rect(132, 18.42, 140, 19),
    rect(125.8, 14.4, 126.2, 19),
    rect(140, 14.4, 140.4, 34),
    rect(141, 34, 141.35, 55.4),
    rect(143, 55.4, 143.4, 67),
    rect(125, 70, 125.4, 88),
    rect(43.5, 67, 44, 88),
    rect(44, 74.55, 48, 74.7),
    rect(57.08, 63.85, 57.45, 74.42),
    rect(96.2, 14.2, 96.5, 18.5),
    rect(94, 36.7, 94.2, 49),
    rect(99, 21, 100.1, 24),
    rect(72, 25, 74.8, 25.4),
    rect(89, 31.4, 96.55, 31.7),
    rect(88.6, 31.4, 89, 33.5),
    rect(96.55, 31.4, 96.85, 31.7),
    rect(96.2, 18.5, 96.5, 23.42),
    rect(59, 15, 75, 15.3),
    rect(59, 15, 59.3, 17.1),
    rect(122, 40, 127.9, 40.3),
    rect(121, 37, 121.4, 55.42),
    rect(125.1, 55.45, 128, 55.72),
    rect(124.7, 62, 125, 74.4),
    rect(18, 37, 31.9, 37.3),
]
# The two floor hatches need an explicit key press, even after unlocking.
HATCHES = {'A.HATCH01': 'A2', 'A.HATCH02': 'A3', 'H0.hatch073': 'H0'}
PLATES = {'H0.CHAIN_STOP': (11890, 6380), 'P21.LOCK': (53 * 145, 3770), 'F0.LOCK_J': (8700, 10875)}
ELECTRODES = {
    'P17.LOCK': (8640, 1508),
    'R0.RELAY_W': (7975, 1508),
    'R0.RELAY_N': (5075, 7308),
    'P19.CAP': (7310, 9438),
    'F0.FINAL_K': (13775, 11078),
}
REQUIRES = {
    'R0.RELAY_W': 'P17.LOCK',
    'R0.RELAY_N': 'R0.RELAY_W',
    'P19.CAP': 'P18.BACK',
    'F0.FINAL_K': 'F0.anchor142',
}


class Dock(World):
    width, height = 23200, 12760
    arena_bounds = (11087, 7384, 12816, 8611)

    def __init__(self, flags):
        super().__init__()
        self.view = View()
        self.flags = flags
        self.skip = None
        self.hook = None
        self.play_sound = None
        self.planes = {}
        self.safe = set()
        self.camera_x = self.camera_y = 0
        self.fixed = tuple(tuple(b) for b, k, _, _ in self.view.ix.values() if k in STATIC) + tuple(
            EXTRA
        )
        self.gates = {uid: tuple(b) for uid, (b, k, _, _) in self.view.ix.items() if k in GATES}
        self.gates.update(SEALS)
        # Replace adjacent seams with a single blocking cross-section.
        self.gates['P24.UNDER'] = rect(94, 33.42, 100.5, 33.93)
        self.gates['P24.LOCK'] = rect(94, 36.45, 100.5, 36.7)
        self.gates['P10.LOCK'] = rect(88.95, 31.4, 89.25, 42)
        self.gates['P25.LOCK'] = rect(17.6, 34, 18, 37)
        self.gates['B3.crack'] = rect(132.1, 27, 132.4, 33.42)
        self.targets = {'P14.LOCK': self.gates['P14.LOCK'], 'B3.crack': self.gates['B3.crack']}
        self.anchors = ()

    def follow(self, player):
        # Camera advances in simulation ticks, independently of drawing frequency.
        pass

    def track(self, player, snap=False):
        bias = min(135, max(-135, player.vx * 0.30))
        x = player.x - 640 + bias
        y = player.y - 245 + min(0, player.vy * 0.22)
        alpha = 1 if snap else 0.105
        self.camera_x = max(0, min(self.width - 1280, self.camera_x + alpha * (x - self.camera_x)))
        self.camera_y = max(0, min(self.height - 720, self.camera_y + alpha * (y - self.camera_y)))
        self.eye = (self.camera_x, self.camera_y, self.camera_x + 1280, self.camera_y + 720)

    def refresh(self, player):
        # Include dash, falling and grapple reach around the entire viewport.
        l, b, r, t = self.eye
        sweep = (
            min(l, player.x - 660),
            min(b, player.y - 270),
            max(r, player.x + 660),
            max(t, player.y + 400),
        )
        self.anchors = tuple(
            tuple(pin)
            for cast, pin in RULES['pins'].values()
            if sweep[0] <= pin[0] < sweep[2] and sweep[1] <= pin[1] < sweep[3]
        )
        local = self.view.collision(sweep)
        self.planes = {u: v for u, v in local.items() if self.view.ix[u][1] == 'oneway'}
        solids = [v for u, v in local.items() if self.view.ix[u][1] in STATIC]
        solids.extend(v for v in EXTRA if touches(v, sweep))
        self.closed = {u: v for u, v in self.gates.items() if u not in self.flags and touches(v, sweep)}
        self.walls = tuple(solids) + tuple(self.closed.values()) + tuple(self.chain_walls)
        self.fragile_wall = next((v for u, v in self.targets.items() if u in self.closed), None)

    def resolve(self, player, old_x, old_y):
        # Subpixel gravity between hook steps can snag a level deck lip.
        if self.hook and player is self.hero:
            height = RULES['pins'][self.hook][0][1]
            if height - 2 < old_y < height and abs(player.y - height) < 2:
                old_y = player.y = height
        super().resolve(player, old_x, old_y)
        if player is not getattr(self, 'hero', None):
            return
        if self.skip and (self.skip not in self.planes or player.y < self.planes[self.skip][1]):
            self.skip = None
        plane = landing(old_y, player.y, player.x - 24, player.x + 24, self.planes, self.skip)
        if plane:
            player.y = plane[1]
            player.vy = 0
            player.is_grounded = True

    def drop(self, player):
        for uid, (_, _, _, top) in self.closed.items():
            if uid in HATCHES and HATCHES[uid] in self.flags and abs(player.y - top) < 1:
                left, _, right, _ = self.closed[uid]
                if left + 24 <= player.x <= right - 24:
                    self.flags.add(uid)
                    if self.play_sound:
                        self.play_sound('hatch')
                    self.skip = 'A.R06' if uid == 'A.HATCH01' else None
                    self.refresh(player)
                    break
        else:
            plane = landing(player.y, player.y, player.x - 24, player.x + 24, self.planes)
            if not plane:
                return False
            if any(
                l < player.x + 24 and player.x - 24 < r and 0 <= player.y - t < 65
                for l, b, r, t in self.closed.values()
            ):
                return False
            self.skip = plane[0]
            if self.play_sound:
                self.play_sound('drop')
        player.is_grounded = False
        player.ledge_grace = 0
        player.vy = -60
        return True

    def on_hook(self, x, y, origin):
        for uid, (cast, pin) in RULES['pins'].items():
            if origin and math.dist(origin, cast) < 115 and math.dist(pin, (x, y)) < 1:
                self.hook = uid

    def activate_power(self, x, y, radius):
        for uid, (ax, ay) in ELECTRODES.items():
            if uid == 'P17.LOCK' and 'E0' not in self.flags:
                continue
            if uid in self.flags or math.dist((x, y), (ax, ay)) > radius:
                continue
            if uid in REQUIRES and REQUIRES[uid] not in self.flags:
                continue
            if any(
                touches((min(x, ax) - 1, min(y, ay) - 1, max(x, ax) + 1, max(y, ay) + 1), w)
                for w in self.walls
            ):
                continue
            self.flags.add(uid)

    def load_textures(self):
        # Scale and tint the shared panorama once, not every software frame.
        from terrain_render import StoneTerrain, surface

        source = p.IMG_Load(
            str(s.IMAGE_PATH.parent / 'assets' / 'environment' / self.background_file).encode()
        )
        if not source:
            raise OSError(self.background_file)
        width = 1536
        height = max(800, round(width * source.contents.h / source.contents.w))
        dest = surface(width, height)
        try:
            p.SDL_SetSurfaceColorMod(source, *s.BACKGROUND_TINT)
            if p.SDL_BlitScaled(source, None, dest, None):
                raise RuntimeError(p.SDL_GetError())
            texture = p.SDL_CreateTextureFromSurface(canvas.renderer, dest)
            if not texture:
                raise RuntimeError(p.SDL_GetError())
            p.SDL_SetTextureBlendMode(texture, p.SDL_BLENDMODE_NONE)
            self.textures = {'background': p.Image(texture)}
        finally:
            p.SDL_FreeSurface(source)
            p.SDL_FreeSurface(dest)
        self.terrain = StoneTerrain(self.terrain_color)

    def draw_background(self):
        image = self.textures['background']
        x = round((image.w - 1280) * self.camera_x / (self.width - 1280))
        y = round((image.h - 720) * self.camera_y / (self.height - 720))
        image.clip_draw(x, y, 1280, 720, 640, 360)

    def draw_terrain(self):
        if self.terrain.blocks is None:
            self.terrain.set_blocks(self.fixed)
        x, y = round(self.camera_x), round(self.camera_y)
        for key in list(self.terrain.chunks):
            a, b = key
            if not touches((a, b, a + CHUNK, b + CHUNK), (x, y, x + 1280, y + 720)):
                del self.terrain.chunks[key]
        self.terrain.draw(x, y)

    def draw(self):
        super().draw()
        cx, cy = self.camera_x, self.camera_y

        def panel(bounds, color):
            l, b, r, t = bounds
            p.draw_rectangle(l - cx, b - cy, r - cx, t - cy, *color, filled=True)

        for obj in self.view.active.values():
            l, b, r, t = obj['box']
            if obj['kind'] == 'oneway':
                panel((l, t - 16, r, t), (54, 64, 70))
                panel((l, t - 11, r, t - 3), (111, 124, 132))
                panel((l, t - 3, r, t), INK)
                for point in range(max(l + 5, round(cx) // 52 * 52), min(r - 4, round(cx) + 1280), 52):
                    panel((point, t - 10, point + 4, t - 6), (47, 58, 63))
                for end in (l, r - 11):
                    panel((end, t - 16, end + 11, t - 3), (171, 143, 92))
            if obj['kind'] == 'sensor':
                active = obj['id'] in self.flags
                beam = CYAN if active else (237, 139, 119)
                mid = (l + r) // 2
                for y in range(b, t + 30, 15):
                    panel((mid - 2, y, mid + 2, y + 8), beam)
                panel((l, b, r, b + 9), beam)
            if obj['kind'] == 'hazard' and obj['zone'] not in self.safe:
                self.draw_spikes([(l, b, r, t)])
        for uid, (x, y) in PLATES.items():
            if touches((x - 310, y, x + 50, y + 35), self.eye):
                panel((x - 48, y, x + 48, y + 10), CYAN if uid in self.flags else INK)
                if uid not in self.flags:
                    for dx in (-16, 4):
                        panel((x - 270 + dx, y, x - 258 + dx, y + 6), CYAN)
        for uid, (x, y) in ELECTRODES.items():
            if touches((x - 22, y - 60, x + 22, y + 25), self.eye):
                color = CYAN if uid in self.flags else (239, 174, 80)
                panel((x - 6, y - 58, x + 6, y), (65, 57, 52))
                panel((x - 17, y - 17, x + 17, y + 17), color)
                panel((x - 12, y - 12, x + 12, y + 12), (25, 37, 41))
                panel((x - 5, y - 5, x + 5, y + 5), color)
        for uid, bounds in self.closed.items():
            if not touches(bounds, self.eye):
                continue
            l, b, r, t = bounds
            panel(bounds, (65, 53, 45))
            color = CYAN if uid in HATCHES and HATCHES[uid] in self.flags else (222, 133, 66)
            if uid in HATCHES:
                if HATCHES[uid] not in self.flags:
                    color = (195, 136, 232)
                for xpos in range(l + 18, r - 22, 32):
                    panel((xpos, b + 12, xpos + 12, t - 12), (101, 93, 98))
            panel((l, b, r, b + 5), color)
            panel((l, t - 6, r, t), color)
            panel((l, b, l + 4, t), color)
        if not self.view.entry and touches(self.view.mask, self.eye):
            panel(self.view.mask, (9, 15, 19))
