"""Painted dry dock artwork. Atlas rectangles use top-left pixel coordinates."""

import math
from pathlib import Path

import pico2d as p

ROOT = Path(__file__).resolve().parents[1] / 'assets' / 'v4' / 'art'
NATURAL = (255, 255, 255)
TEAL = (111, 240, 242)
HARDWARE = {
    'ring': (75, 33, 268, 357),
    'seam': (488, 34, 278, 352),
    'terminal': (935, 13, 221, 373),
    'sensor': (139, 444, 147, 370),
    'plate': (425, 543, 405, 207),
    'bell': (948, 444, 195, 369),
    'lock': (31, 851, 356, 363),
    'open': (448, 851, 357, 362),
    'door': (867, 843, 356, 375),
}
STRUCTURE = {
    'bridge': (22, 42, 1730, 148),
    'hatch': (28, 247, 1719, 185),
    'trim': (26, 485, 1722, 140),
    'iron': (31, 673, 1713, 178),
    'armored': (60, 255, 1650, 164),
}
INSIGNIA = {
    'position': (54, 15, 230, 289),
    'locked': (347, 11, 248, 291),
    'complete': (650, 60, 263, 217),
    'incomplete': (951, 11, 291, 294),
    'bonus': (14, 322, 288, 294),
    'grapple': (339, 330, 264, 278),
    'fracture': (678, 319, 219, 301),
    'cloak': (955, 322, 284, 298),
    'power': (63, 643, 181, 288),
    'cargo': (278, 690, 335, 215),
    'book': (634, 668, 303, 237),
    'record': (952, 688, 292, 188),
    'parry': (43, 947, 227, 293),
    'drop': (363, 964, 211, 267),
    'swap': (656, 969, 232, 248),
    'save': (987, 939, 211, 289),
}
CORE = {
    'idle': (59, 33, 313, 362),
    'rise': (475, 15, 308, 380),
    'brace': (884, 71, 318, 324),
    'grab': (39, 453, 338, 341),
    'pull': (390, 453, 407, 341),
    'rush': (849, 476, 378, 318),
    'charge': (41, 850, 333, 373),
    'arc': (453, 846, 341, 377),
    'halt': (857, 935, 368, 278),
}
FX = {
    'mist': (68, 130, 270, 234),
    'cut': (455, 70, 341, 310),
    'talons': (836, 27, 416, 355),
    'sparks': (60, 526, 300, 182),
    'bolt': (478, 408, 293, 412),
    'blast': (843, 489, 389, 299),
    'sigil': (12, 831, 396, 391),
    'burst': (418, 828, 392, 400),
    'wake': (821, 903, 428, 278),
}
FITTINGS = {
    'pier': (247, 15, 145, 484),
    'lantern': (566, 6, 401, 502),
    'winch': (1077, 5, 239, 494),
    'valve': (199, 518, 201, 492),
    'pennant': (610, 523, 318, 498),
    'cargo_stack': (1042, 580, 333, 415),
}
SHEETS = {
    'hardware': HARDWARE,
    'insignia': INSIGNIA,
    'core': CORE,
    'structure': STRUCTURE,
    'fx': FX,
    'fittings': FITTINGS,
}
# Decoration positions are fixed world pixels. The last coordinate is rendered height.
DECOR = [
    ('pennant', 6585, 8974, 269),
    ('lantern', 6950, 9005, 201),
    ('winch', 7880, 8780, 278),
    ('valve', 6670, 8180, 184),
    ('lantern', 7350, 7644, 225),
    ('cargo_stack', 8300, 7316, 132),
    ('pennant', 8990, 7950, 212),
    ('winch', 10330, 8450, 262),
    ('lantern', 10700, 9086, 215),
    ('lantern', 11560, 9130, 223),
    ('lantern', 11240, 8456, 239),
    ('lantern', 12655, 8456, 239),
    ('pennant', 11225, 7722, 229),
    ('pennant', 12660, 7722, 229),
    ('valve', 11460, 6495, 230),
    ('lantern', 12170, 6904, 247),
    ('pennant', 11620, 5320, 286),
    ('cargo_stack', 7417, 4984, 108),
    ('lantern', 5526, 5300, 290),
    ('valve', 5640, 3896, 252),
    ('cargo_stack', 9370, 3822, 104),
    ('pennant', 2950, 5245, 229),
    ('winch', 3970, 5230, 234),
    ('lantern', 13730, 5276, 244),
    ('winch', 15070, 5594, 288),
    ('lantern', 16914, 5257, 245),
    ('pennant', 17750, 5353, 245),
    ('valve', 16045, 2877, 244),
    ('valve', 17360, 2877, 244),
    ('lantern', 12652, 1873, 212),
    ('winch', 19300, 8658, 282),
    ('lantern', 20302, 8452, 252),
    ('lantern', 13309, 3855, 256),
    ('valve', 9700, 1558, 216),
    ('valve', 10900, 1558, 216),
    ('lantern', 9020, 1832, 249),
    ('pier', 10024, 7746, 478),
    ('pier', 3880, 5169, 478),
    ('winch', 5196, 7800, 334),
    ('lantern', 4355, 7579, 231),
    ('winch', 9550, 11682, 366),
    ('pennant', 13438, 11532, 231),
    ('winch', 15605, 11568, 296),
    ('lantern', 16756, 11530, 283),
]

SPRITES = {key: (sheet, bounds) for sheet, regions in SHEETS.items() for key, bounds in regions.items()}


class DrydockArt:
    """Keep shared art while in use. Release out-of-view paintings and boss sheets."""

    def __init__(self):
        self.images = {}
        self.used = set()
        self.time = 0
        self.wreck = None

    def texture(self, name):
        if name not in self.images:
            img = p.load_image(str(ROOT / (name + '.png')))
            p.SDL_SetTextureScaleMode(img.texture, p.SDL_ScaleModeLinear)
            self.images[name] = img
        self.used.add(name)
        return self.images[name]

    def finish(self):
        # Common sheets stay resident between short effects and repeated devices.
        for key in ('engine', 'deck', 'crane', 'core'):
            if key not in self.used:
                self.images.pop(key, None)
        self.used.clear()

    def sprite(self, name, x, y, width, height=None, *, tint=NATURAL, alpha=255, flip=False, angle=0):
        sheet, (u, v, w, h) = SPRITES[name]
        height = height if height is not None else round(width * h / w)
        # A rotated gate section can reach past an edge along its long side.
        if angle:
            c, s = abs(math.cos(angle)), abs(math.sin(angle))
            extent_x, extent_y = (width * c + height * s) / 2, (height * c + width * s) / 2
        else:
            extent_x, extent_y = width / 2, height / 2
        if x + extent_x < 0 or x - extent_x > 1280 or y + extent_y < 0 or y - extent_y > 720:
            return
        image = self.texture(sheet)
        if tint != NATURAL:
            p.SDL_SetTextureColorMod(image.texture, *tint)
        if alpha != 255:
            p.SDL_SetTextureAlphaMod(image.texture, alpha)
        try:
            if flip or angle:
                image.clip_composite_draw(
                    u,
                    image.h - v - h,
                    w,
                    h,
                    angle,
                    'h' if flip else '',
                    round(x),
                    round(y),
                    round(width),
                    round(height),
                )
            else:
                image.clip_draw(
                    u, image.h - v - h, w, h, round(x), round(y), round(width), round(height)
                )
        finally:
            if tint != NATURAL:
                p.SDL_SetTextureColorMod(image.texture, *NATURAL)
            if alpha != 255:
                p.SDL_SetTextureAlphaMod(image.texture, 255)

    def backdrop(self, cx, cy):
        # The upper rigging runs lower at the eastern end, above the SHADOW approach.
        crane_line = 9400 - 2450 * max(0, min(1, (cx - 13100) / 4400))
        height = cy + 360
        if height < 4490:
            lower, upper, blend = 'engine', 'deck', (height - 3980) / 510
        else:
            lower, upper, blend = 'deck', 'crane', (height - crane_line) / 580
        blend = max(0, min(1, blend))
        blend = blend * blend * (3 - 2 * blend)
        for name, opacity in ((lower, 255 if blend < 1 else 0), (upper, round(255 * blend))):
            if opacity == 0:
                continue
            image = self.texture(name)
            p.SDL_SetTextureColorMod(image.texture, 203, 211, 217)
            p.SDL_SetTextureAlphaMod(image.texture, opacity)
            dx = round((image.w - 1280) * (0.5 + 0.47 * math.sin(cx / 2050 - 2.30)))
            dy = round((image.h - 720) * (0.5 + 0.44 * math.sin(cy / 2310 - 2.70)))
            image.clip_draw(dx, dy, 1280, 720, 640, 360)
            if opacity != 255:
                p.SDL_SetTextureAlphaMod(image.texture, 255)

    def beam(self, name, left, right, top, height, target_width=410, **style):
        # Keep the upper rim directly on the collision plane even on wide spans.
        if right <= 0 or left >= 1280 or top < 0 or top - height > 720 or right <= left:
            return
        sections = max(1, round((right - left) / target_width))
        length = (right - left) / sections
        for i in range(sections):
            a = round(left + i * length)
            b = round(left + (i + 1) * length)
            self.sprite(name, (a + b) / 2, top - height / 2, b - a, height, **style)

    def glint(self, x, y):
        # A small reflection on usable objects, separate from combat's parry flash.
        wave = math.sin(self.time * 2.6)
        self.sprite('bonus', x, y + wave * 3, 23, 23, alpha=round(212 + 35 * wave))

    def bulkhead(self, bounds, uid, unlocked):
        l, b, r, t = bounds
        height = t - b
        width = r - l
        if width >= height:
            self.beam('hatch', l, r, t, height, max(327, height * 6), tint=TEAL if unlocked else NATURAL)
            if unlocked:
                # Two moving highlights converge on the center of the passable hatch.
                span = min(width * 0.36, 142)
                offset = span * (0.68 + 0.28 * math.cos(self.time * 2.6))
                for side in (-1, 1):
                    x = (l + r) / 2 + side * offset
                    p.draw_rectangle(x - 10, t - 4, x + 10, t - 2, *TEAL, filled=True)
            if width > 100 and height > 34:
                self.sprite(
                    'open' if unlocked else 'lock',
                    (l + r) / 2,
                    (b + t) / 2 + (3 * math.cos(self.time * 2.6) if unlocked else 0),
                    min(74, height * 0.92),
                )
        else:
            steps = max(1, round(height / 290))
            step = height / steps
            for i in range(steps):
                # Vertical modules butt together. They are the rotated iron hatch skin.
                y = b + (i + 0.5) * step
                if -step / 2 < y < 720 + step / 2:
                    self.sprite('armored', (l + r) / 2, y, step + 1, width, angle=math.pi / 2)
            if uid in ('B3.crack', 'P14.LOCK'):
                self.sprite('seam', (l + r) / 2, b + 86, width + 13, 172)
            elif uid != 'P23.LOCK':
                self.sprite('lock', (l + r) / 2, b + min(100, height / 2), min(57, width + 12))

    def cladding(self, faces, cx, cy):
        # Overlay a single strip per walkable edge; split only on actual gaps.
        for left, bottom, right, top in faces:
            if right <= cx or left >= cx + 1280 or top <= cy or bottom >= cy + 720:
                continue
            l = left - cx
            r = right - cx
            t = top - cy
            depth = top - bottom
            if depth > 54 and r - l > 58:
                self.beam('iron', l, r, t - 4, min(81, depth - 5), 550, tint=(156, 163, 175))
            if r - l > 30:
                self.beam('trim', l, r, t, min(36, depth), 420, tint=(194, 195, 197))

    def core(self, x, y, pose, facing):
        # Keep the boiler hub centered when the claw extends.
        _, _, w, h = CORE[pose]
        scale = 0.414
        center = 26 if pose == 'pull' else 9 if pose == 'rush' else 3
        self.sprite(pose, x + center * facing, y + h * scale / 2, w * scale, h * scale, flip=facing > 0)

    def fittings(self, cx, cy):
        for name, x, y, h in DECOR:
            sx, sy = x - cx, y - cy
            if -h / 2 < sx < 1280 + h / 2 and -h / 2 < sy < 720 + h / 2:
                _, _, w0, h0 = FITTINGS[name]
                self.sprite(name, sx, sy, h * w0 / h0, h, tint=(198, 210, 216), alpha=222)


def join_spans(faces):
    rows = {}
    for l, b, r, t in faces:
        if t in rows and rows[t][-1][2] == l:
            left, bottom, _, _ = rows[t][-1]
            rows[t][-1] = (left, max(bottom, b), r, t)
        else:
            rows.setdefault(t, []).append((l, b, r, t))
    return tuple(span for row in rows.values() for span in row)
