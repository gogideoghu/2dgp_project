"""Fixed dry dock. Coordinates are global pixels, with the origin at bottom left."""

import json
import math

import pico2d as p

from levels.drydock_art import NATURAL, ROOT, TEAL, DrydockArt, join_spans
from levels.stream import BASE, View, landing, touches
from levels.signals import draw_seal
from levels.wayfinding import draw_route, lights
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
EXTRA_BY_ZONE = {
    'H0': (
        rect(89.25, 37, 89.54, 38),
        rect(89.5, 37, 94.0, 37.3),
    ),
    'W1': (
        rect(72, 25, 72.3, 33.42),
        rect(34.6, 25.42, 35, 26),
        rect(71.6, 26, 72, 33.42),
        rect(72, 25, 74.8, 25.4),
    ),
    'S1': (
        rect(78, 25, 78.3, 33.42),
        rect(94, 36.7, 94.2, 49),
        rect(124.7, 62, 125, 74.4),
    ),
    'G0': (
        rect(104, 10, 104.3, 19),
        rect(99, 21, 100.1, 24),
    ),
    'E0': (
        rect(81, 14.2, 83.5, 14.5),
    ),
    'R0': (
        rect(17.6, 49.7, 18, 50),
        rect(59, 15, 75, 15.3),
        rect(59, 15, 59.3, 17.1),
    ),
    'T0': (
        rect(18, 33.1, 34.6, 33.42),
        rect(17.65, 39, 18, 49.7),
        rect(18, 37, 31.9, 37.3),
    ),
    'B1': (
        rect(51, 17.6, 51.3, 25.42),
        rect(61, 17.6, 61.3, 25.42),
    ),
    'B3': (
        rect(132, 18.42, 140, 19),
        rect(125.8, 14.4, 126.2, 19),
        rect(140, 14.4, 140.4, 34),
    ),
    'S0': (
        rect(141, 34, 141.35, 55.4),
        rect(143, 55.4, 143.4, 67),
        rect(125.1, 55.45, 128, 55.72),
    ),
    'F1': (
        rect(125, 70, 125.4, 88),
    ),
    'F0': (
        rect(43.5, 67, 44, 88),
        rect(44, 74.55, 48, 74.7),
        rect(57.08, 63.85, 57.45, 74.42),
    ),
    'G1': (
        rect(96.2, 14.2, 96.5, 18.5),
        rect(96.2, 18.5, 96.5, 23.42),
    ),
    'D0': (
        rect(89, 31.4, 96.55, 32),
        rect(88.6, 31.4, 89, 33.5),
        rect(96.55, 31.4, 96.85, 32),
    ),
    'B2': (
        rect(122, 40, 127.9, 40.3),
        rect(121, 37, 121.4, 55.42),
    ),
}
EXTRA = tuple(box for walls in EXTRA_BY_ZONE.values() for box in walls)
INTERACT = {'W0.BELL', 'W1.TAG', 'W1.TAG2', 'B1.LEDGER', 'B2.LOG', 'B3.SAFE', 'S1.HANDLE'}
INTERACT_FLAGS = {'W1.TAG2': 'W1.TAG'}
INTERACT_REQUIRES = {'B2.LOG': 'B2.anchor141', 'B3.SAFE': 'B3.crack', 'S1.HANDLE': 'S1.SCAN_88.5'}

# The roof stairs only extend once the return circuit has power.
ROOF_STEPS = {f'A0.oneway{i:03}' for i in range(58, 63)}

# Floor hatches need an explicit key press, even after unlocking.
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


# Redundant catwalks above the bell, cargo, fork and hook recovery deck.
# Keep the authored IDs stable for the streaming index and old saves.
UNUSED_STEPS = {
    'W0.oneway088', 'W0.oneway090', 'W0.oneway091', 'W1.oneway097',
    'D0.oneway133', 'D0.oneway135', 'S1.oneway227',
}


class Dock(World):
    width, height = 23200, 12760
    camera_height = 245
    arena_bounds = (11087, 7384, 12816, 8611)

    def __init__(self, flags):
        super().__init__()
        self.view = View()
        self.view.retracted.update(UNUSED_STEPS | ROOF_STEPS | {'A.R03'})
        self.hero = None
        self.art = DrydockArt()
        self.terrain = None
        self.flags = flags
        self.skip = None
        self.hook = None
        self.play_sound = None
        self.planes = {}
        self.route_lights = ()
        self.safe = set()
        self.camera_x = self.camera_y = 0
        self.fixed = tuple(tuple(b) for b, k, _, _ in self.view.ix.values() if k in STATIC) + EXTRA
        self.gates = {uid: tuple(b) for uid, (b, k, _, _) in self.view.ix.items() if k in GATES}
        self.gates.update(SEALS)
        # Replace adjacent seams with a single blocking cross-section.
        self.gates['P24.UNDER'] = rect(94, 33.42, 100.5, 34)
        self.gates['P24.LOCK'] = rect(94, 36.45, 100.5, 36.7)
        self.gates['P10.LOCK'] = rect(88.95, 31.4, 89.25, 42)
        self.gates['P25.LOCK'] = rect(17.6, 34, 18, 37)
        self.gates['B3.crack'] = rect(132.1, 27, 132.4, 33.42)
        self.targets = {'P14.LOCK': self.gates['P14.LOCK'], 'B3.crack': self.gates['B3.crack']}
        self.anchors = ()

    def track(self, player, snap=False, dt=1/120):
        super().track(player, snap=snap, dt=dt)
        self.eye = (self.camera_x, self.camera_y, self.camera_x + 1280, self.camera_y + 720)

    def refresh(self, player):
        # First drop goes straight to the guard. Restore the return step after
        # the encounter. Both access changes are derived again when loading.
        if 'A0.N01' in self.view.gone or 'P18.BACK' in self.flags:
            self.view.retracted.discard('A.R03')
        if 'P18.BACK' in self.flags:
            self.view.retracted.difference_update(ROOF_STEPS)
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

    def interaction_target(self, uid, bounds):
        # Use exactly the same conditions for the visual cue and the E action.
        if uid not in INTERACT or not self.hero:
            return None
        target = INTERACT_FLAGS.get(uid, uid)
        needed = INTERACT_REQUIRES.get(uid)
        if target in self.flags or (needed and needed not in self.flags):
            return None
        l, b, r, _ = bounds
        if math.hypot(self.hero.x - (l + r) / 2, self.hero.y - b) <= 130:
            return target
        return None

    def draw_terrain(self):
        from terrain_render import StoneTerrain

        if self.terrain is None:
            self.terrain = StoneTerrain(self.terrain_color, wall=ROOT / 'hull.png')
            self.terrain.set_blocks(self.fixed)
            self.ledges = join_spans(self.terrain.outline.faces)
        x, y = round(self.camera_x), round(self.camera_y)
        for key in list(self.terrain.chunks):
            a, b = key
            if not touches((a, b, a + CHUNK, b + CHUNK), (x, y, x + 1280, y + 720)):
                del self.terrain.chunks[key]
        self.terrain.draw(x, y)
        self.art.cladding(self.ledges, x, y)

    def draw(self):
        cx, cy = round(self.camera_x), round(self.camera_y)
        art = self.art
        art.backdrop(cx, cy)
        art.fittings(cx, cy)
        self.draw_terrain()
        for uid, obj in self.view.active.items():
            l, b, r, t = obj['box']
            x = (l + r) / 2 - cx
            y = b - cy
            solved = uid in self.flags
            if obj['kind'] == 'oneway':
                if uid == 'D0.oneway129' and 'P24.UNDER' not in self.flags:
                    # The closed return hatch already has its own deck skin.
                    l = self.gates['P24.UNDER'][2]
                art.beam('bridge', l - cx, r - cx, t - cy, 29, 380)
            elif obj['kind'] == 'hazard' and obj['zone'] not in self.safe:
                self.draw_spikes([(l, b, r, t)])
            elif obj['kind'] == 'sensor':
                for dy in range(0, 153, 14):
                    p.draw_rectangle(
                        x - 1,
                        y + dy,
                        x + 1,
                        y + dy + 9,
                        *(CYAN if solved else (247, 98, 66)),
                        filled=True,
                    )
                art.sprite('sensor', x, y + 59, 48, 118, tint=TEAL if solved else NATURAL)
            elif uid in INTERACT:
                solved = INTERACT_FLAGS.get(uid, uid) in self.flags
                if uid == 'W0.BELL':
                    # Hang the bell from a freestanding frame, not a walkable ledge.
                    for side in (-60, 60):
                        art.sprite('pier', x + side, y + 84, 27, 168)
                    art.beam('trim', x - 78, x + 78, y + 170, 21)
                    art.sprite('bell', x, y + 77, 79, 151, tint=TEAL if solved else NATURAL)
                else:
                    name = {'B1.LEDGER': 'book', 'B2.LOG': 'book',
                            'B3.SAFE': 'record', 'S1.HANDLE': 'open'}.get(uid, 'cargo')
                    art.sprite('pier', x, y + 36, 33, 72)
                    art.sprite('iron', x, y + 68, 95, 66)
                    art.sprite(name if not solved else 'complete', x, y + 68,
                               68 if not solved else 36, 44 if not solved else 30)

        for uid, ((ax, ay), (px, py)) in RULES['pins'].items():
            if uid not in self.flags:
                art.sprite(
                    'position', ax - cx, ay - cy + 8, 14, 17, angle=-math.copysign(math.pi / 2, px - ax)
                )
            art.sprite(
                'ring', px - cx, py - cy + 11, 54, 72, tint=TEAL if uid in self.flags else NATURAL
            )
        for uid, (x, y) in PLATES.items():
            solved = uid in self.flags
            h = 16 if solved else 32
            art.sprite('plate', x - cx, y - cy + h / 2, 110, h, tint=TEAL if solved else NATURAL)
            if not solved:
                art.sprite('position', x - cx - 270, y - cy + 7, 13, 16, angle=-math.pi / 2)
        for uid, (x, y) in ELECTRODES.items():
            art.sprite(
                'terminal',
                x - cx,
                y - cy + 1,
                70,
                118,
                tint=NATURAL if uid in self.flags else (239, 172, 118),
            )
        for uid, (l, b, r, t) in self.closed.items():
            if not touches((l, b, r, t), self.eye):
                continue
            box = (l - cx, b - cy, r - cx, t - cy)
            ready = uid in HATCHES and HATCHES[uid] in self.flags
            art.bulkhead(box, uid, ready)
            if not ready and uid != 'A.HATCH01':
                draw_seal(art, uid, self.flags, box)
            if uid == 'P23.LOCK':
                art.sprite('sensor', (l + r) / 2 - cx, b - cy + 67, 54, 134)
        self.route_lights = tuple(lights(self.flags, self.view.gone))
        draw_route(self, cx, cy)
        if not self.view.entry and touches(self.view.mask, self.eye):
            l, b, r, t = self.view.mask
            p.draw_rectangle(l - cx, b - cy, r - cx, t - cy, 11, 17, 21, filled=True)
            for y in range(t, b, -110):
                art.beam('iron', l - cx, r - cx, y - cy, min(110, y - b), 705, tint=(95, 103, 122))
            art.sprite('door', (l + r) / 2 - cx, t - cy - 135, 169, 205, tint=(162, 170, 181))
        if art.wreck:
            x, y = art.wreck
            art.core(x - cx, y - cy, 'halt', -1)
