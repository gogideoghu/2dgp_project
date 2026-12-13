"""Fixed deck fittings, selected by the same events that open the dry dock.

Each (x, y) is a spot on a walkable surface, never a destination for moving
the player. Bearings are attached to the deck, not to the camera.
"""

import pico2d as p


def opening(flags, gone):
    if 'P18.BACK' in flags:
        # Approach the same landings from below after powering the hull.
        yield 6635, 7250, 'up'
        yield 6670, 7540, 'ne'
        yield 6870, 7819, 'ne'
        yield 7460, 8087, 'east'
        yield 7810, 8087, 'ne'
        yield 8010, 8354, 'nw'
        yield 7610, 8622, 'up'
        if 'P19.CAP' not in flags:
            yield 7310, 9380, 'power'
        return

    # The player turns twice before the first checkpoint. The low landing
    # remains a way back to a missed guard.
    yield 6840, 8622, 'ne'
    yield 7005, 8778, 'land'
    yield 7440, 8622, 'east'
    yield 7700, 8622, 'se'
    yield 7950, 8087, 'land'
    yield 7330, 8087, 'west'
    yield 7070, 8087, 'sw'
    if 'A0.N01' in gone:
        yield 6618, 7540, 'down'
        yield 7070, 7250, 'east'
        yield 7540, 7250, 'ne' if {'A0.N02', 'A0.N03'} <= gone else 'west'
    else:
        yield 6635, 7250, 'up'
        yield 6670, 7540, 'ne'
        yield 6870, 7819, 'ne'

    if 'A2' not in flags:
        # A shut hatch means someone was bypassed. Lead back along the
        # catwalk instead of pointing into the closed bulkhead.
        yield 11625, 8722, 'west'
        if 'A1' not in flags:
            yield 10800, 8722, 'west'
            yield 9700, 8722, 'west'
            yield 8930, 8722, 'down'
    if 'A0' not in flags:
        yield 8360, 7250, 'west'
        yield 9130, 7507, 'sw'
        yield 9220, 8198, 'down'
        return
    yield 8300, 7250, 'east'
    yield 8720, 7250, 'ne'
    yield 9050, 7507, 'land'
    yield 9470, 7507, 'east'
    yield 9940, 7507, 'ne'
    # The last two guards on the right are the turning point. Use the
    # pass-through ledge to recover a skipped fight on the lower tier.
    if not {'A1.N08', 'A1.N09'} <= gone:
        yield 10225, 7808, 'ne'
        yield 9650, 8198, 'down'
        return
    yield 10640, 7808, 'nw'
    yield 10120, 7997, 'nw'
    if not {'A1.N05', 'A1.N06', 'A1.N07'} <= gone:
        yield 9360, 8198, 'down'
        return
    yield 9480, 8198, 'west'
    if 'A1' not in flags:
        return
    yield 8920, 8198, 'nw'
    yield 8690, 8466, 'ne'
    yield 9340, 8722, 'ne'
    yield 9650, 8722, 'land'
    yield 9960, 8722, 'dash'
    yield 10550, 8722, 'land'
    if 'A2' in flags:
        yield 11320, 8722, 'east'
        if 'A.HATCH01' not in flags:
            yield 11950, 8722, 'down'
        if 'A3' in flags and 'A.HATCH02' not in flags:
            yield 11950, 7384, 'down'


def west_deck(flags):
    # W0 is the bell route, W1 is a second way to release the same stern gate.
    eastbound = 'T0' in flags
    direction = 'east' if eastbound else 'west'
    for x in (6050, 6760, 7500, 8930, 9670, 10500, 11250, 12020):
        yield x, 4930, direction
    yield (8020 if eastbound else 8340), 4930, 'ne' if eastbound else 'nw'
    if 'stern_pass' not in flags:
        yield 4930, 4930, 'east'
        yield 5655, 4930, 'bell'
        yield 10040, 4930, 'down'
    else:
        yield 4960, 4930, direction
    if 'W1.TAG' not in flags:
        yield 9425, 3770, 'cargo'
        yield 5800, 3770, 'cargo'
    if eastbound:
        yield 4060, 4930, 'east' if 'T0.anchor139' in flags else 'grapple'
        yield 12740, 4930, 'east'
        if 'D0' not in flags:
            yield 13296, 4930, 'grapple'
            yield 13860, 4930, 'land'
            yield 13840, 4640, 'west'
            yield 13428, 4640, 'nw'


def branches(flags):
    # Two equally valid choices. The lower shaft is distinct from the later
    # shortcut just to its left; neither branch requires finishing the other.
    if 'G1' not in flags:
        yield 14947, 4930, 'down'
    yield 14380, 4930, 'east'
    if 'G0' not in flags:
        yield 15300, 2755, 'east'
    else:
        yield 15780, 2755, 'west'
        yield 15220, 2755, 'west'
        yield 14650, 2755, 'down'
        yield 14000, 1450, 'west'
        yield 13340, 1450, 'west'
        if 'G1' not in flags:
            yield 12800, 1450, 'fracture'
        else:
            yield 12400, 1450, 'west'
    if 'S0' not in flags:
        yield 15176, 4930, 'east'
        yield 15410, 4930, 'ne'
        yield 16250, 4930, 'east'
        yield 17020, 4930, 'east'
        yield 17835, 4930, 'east' if 'P12.LOCK' in flags else 'grapple'
        yield 18880, 4930, 'east'
        yield 19480, 4930, 'up'
        yield 19110, 8120, 'east'
        yield 19980, 4930, 'west'
    else:
        for x in (19110, 18330, 17610, 16880, 16150, 15410, 14740):
            yield x, 8120, 'west'
        yield 14244, 8120, 'down'
        if 'P24.UNDER' in flags:
            yield 14244, 4930, 'down'
        yield 14080, 3480, 'west'
        if 'S1' not in flags:
            if 'S1.SCAN_88.5' not in flags:
                yield 13340, 3480, 'cloak'
            else:
                yield 12325, 3480, 'open'
        else:
            yield 11860, 3480, 'west'
            yield 11390, 3480, 'down'
    if 'S1' in flags or 'G1' in flags:
        yield 11500, 1450, 'west'


def return_circuit(flags):
    if 'P17.LOCK' not in flags:
        yield 9790, 1450, 'west'
        yield 9140, 1450, 'west'
        yield 8640, 1450, 'power'
    elif 'R0.RELAY_W' not in flags:
        yield 7975, 1450, 'power'
    else:
        yield 7290, 1450, 'west'
        yield 6540, 1450, 'west'
        yield 5890, 1450, 'up'
        yield 5020, 1885, 'west'
        yield 4430, 1885, 'up'
        yield 3730, 2320, 'west'
        yield 3290, 2320, 'up'
        yield 2250, 2755, 'up'
        yield 2180, 4930, 'up'
        yield 2310, 5945, 'ne'
        for x in (2550, 3290, 4060, 4750):
            yield x, 7250, 'east'
        if 'P18.BACK' not in flags:
            yield 5075, 7250, 'power'
        else:
            yield 5590, 7250, 'east'
            yield 6160, 7250, 'east'


def roof(flags):
    yield 7780, 10875, 'east'
    if 'F0.LOCK_J' not in flags:
        yield 8430, 10875, 'plate'
        return
    for x in (9020, 9780, 10530):
        yield x, 10875, 'east'
    if 'F0.anchor142' not in flags:
        yield 11107, 10875, 'grapple'
        yield 11690, 10875, 'land'
        yield 11340, 10658, 'nw'
        return
    yield 12120, 10875, 'east'
    yield 12740, 10875, 'east'
    yield 13240, 10875, 'ne'
    if 'F0' not in flags:
        yield 13775, 11020, 'power'
    else:
        yield 14100, 11020, 'east'
        yield 14840, 11020, 'east'
        yield 15560, 11020, 'east'


def side_decks(flags):
    # Keep a way out visible when returning from a bonus pad or fast travel.
    yield 10040, 3770, 'up'
    if 'W1' in flags:
        yield 5290, 3770, 'up'
    if 'P21.LOCK' not in flags:
        yield 7415, 3770, 'plate'
    else:
        if 'B1' not in flags:
            yield 8100, 3770, 'down'
        if 'B1' in flags:
            yield 8180, 2610, 'up'
            yield 7630, 3770, 'up'
        else:
            yield 8410, 2610, 'book'
    if 'D0' in flags:
        if 'B2.anchor141' not in flags:
            yield 16820, 6670, 'grapple'
        if 'B2' not in flags:
            yield 15805, 6670, 'book'
        else:
            yield 16140, 6670, 'east'
            yield 16840, 6670, 'down'
    if {'G0', 'S0'} <= flags:
        if 'P23.LOCK' not in flags:
            yield 18180, 2755, 'cloak'
        elif 'B3' not in flags:
            yield 18750, 2755, 'up'
            if 'B3.crack' not in flags:
                yield 19060, 3915, 'fracture'
            else:
                yield 19720, 3915, 'record'
        else:
            yield 19380, 3915, 'west'
            yield 18750, 3915, 'down'
            yield 18750, 2755, 'west'


def lights(flags, gone):
    if 'F1' in flags:
        return
    yield from opening(flags, gone)
    if 'A3' not in flags:
        return
    if 'H0' not in flags:
        yield 11620, 6380, 'plate'
        yield 12440, 6380, 'west'
        return
    yield from side_decks(flags)
    yield 12240, 6380, 'east'
    if 'H0.hatch073' not in flags:
        yield 12610, 6380, 'down'
    if 'E0' in flags and 'R0.RELAY_W' in flags:
        # The west service gate becomes a shortcut back to the powered lift.
        for x in (12020, 11250, 10500, 9670, 8930, 8340, 7500, 6760, 6050, 4960, 4060, 3240):
            yield x, 4930, 'nw' if x == 8340 else 'west'
    else:
        yield from west_deck(flags)
    if 'D0' in flags:
        yield from branches(flags)
    if 'E0' in flags:
        yield from return_circuit(flags)
        if 'P19.CAP' in flags:
            yield from roof(flags)


# On long ladders the light belongs to the actual tread, not an estimated
# height. Use the inside end so it leads to a reachable landing.
def ladder(uid, box, flags):
    l, _, r, top = box
    if 'F1' in flags:
        return
    if uid.startswith('A0.') and 'P18.BACK' in flags and top != 9380:
        return (l + r) // 2, top, 'up'
    if uid.startswith('F0.') and 'P19.CAP' in flags and top < 10875:
        return (l + r) // 2, top, 'up'
    if uid.startswith('W1.') and r - l <= 422 and top > 4090 and 'H0' in flags:
        if (l < 5800 and 'W1' in flags) or r > 9500 or 'B1' in flags:
            return (l + r) // 2, top, 'up'
    if uid.startswith('B3.') and r - l <= 422 and 'P23.LOCK' in flags:
        return (l + r) // 2, top, 'down' if 'B3' in flags else 'up'
    if uid.startswith('B2.') and r - l <= 422 and 'D0' in flags:
        return (l + r) // 2, top, 'down' if 'B2' in flags else 'up'
    if uid.startswith('R0.') and 'R0.RELAY_W' in flags and r - l <= 422 and top != 5945:
        if top <= 2755:
            return (l + r) // 2, top, 'nw'
        axis = 2300 if top > 5945 else 2030
        return max(l + 60, min(r - 60, axis)), top, 'up'
    if uid.startswith('S0.') and 'P12.LOCK' in flags and top < 8120 and r - l <= 422:
        axis = 19440 if top <= 5800 else 18990
        return max(l + 60, min(r - 60, axis)), top, 'up'
    if uid.startswith('H0.') and 'A3' in flags:
        axis = 11950 if top > 6380 else 12610
    elif uid.startswith('G0.') and 'D0' in flags and r - l <= 422:
        axis = 14947
    elif uid.startswith('G1.') and 'G0' in flags and 1450 < top < 2755:
        axis = 14650
    elif uid.startswith('S1.') and 'S0' in flags and top not in (3480, 8120):
        axis = 14244 if top > 3480 else 11390
        if top < 3480 and 'S1' not in flags:
            return
    elif uid in ('B1.oneway122', 'B1.oneway124', 'B1.oneway126') and 'P21.LOCK' in flags:
        return 8140, top, 'up' if 'B1' in flags else 'down'
    elif uid == 'A.R06' and 'A.HATCH01' in flags:
        axis = 11950
    else:
        return
    if l - 24 < axis < r + 24:
        return max(l + 48, min(r - 48, axis)), top, 'down'


BEARING = {
    'east': (1, 0), 'west': (-1, 0), 'up': (0, 1), 'down': (0, -1),
    'ne': (1, 1), 'nw': (-1, 1), 'se': (1, -1), 'sw': (-1, -1), 'dash': (1, 0),
}


def chevron(x, y, dx, dy):
    # Angled launches have a shaft so they cannot be mistaken for a
    # vertical drop-through command on solid ground.
    if dx and dy:
        for d in (-1, 0, 1):
            p.draw_line(x - 8 * dx + d, y - 8 * dy, x + 7 * dx + d, y + 7 * dy, 255, 232, 157)
            p.draw_line(x + 8 * dx + d, y - 3 * dy, x + 8 * dx + d, y + 8 * dy, 255, 232, 157)
            p.draw_line(x - 3 * dx, y + 8 * dy + d, x + 8 * dx, y + 8 * dy + d, 255, 232, 157)
        return
    # Twin enamel chevrons inset into the front lip of the iron tread.
    for i in (-1, 1):
        tip_x, tip_y = x + dx * (4 + 6 * i), y + dy * (4 + 6 * i)
        for side in (-1, 1):
            xx = tip_x - dx * 8 + dy * side * 7
            yy = tip_y - dy * 8 - dx * side * 7
            for d in (-1, 0, 1):
                p.draw_line(tip_x + d * dx, tip_y + d * dy, xx + d * dx, yy + d * dy, 255, 227, 148)


def fixture(art, x, y, kind):
    # Bronze end caps and a thin pool of amber light sit on the real top edge.
    half = 39 if kind in ('up', 'down', 'grapple') else 56
    for pad, opacity in ((12, 13), (7, 26), (3, 61)):
        p.draw_rectangle(x - half - pad, y - 4, x + half + pad, y + pad, 255, 161, 48, opacity, filled=True)
    p.draw_rectangle(x - half, y - 4, x + half, y, 106, 63, 22, filled=True)
    p.draw_rectangle(x - half + 3, y - 2, x + half - 3, y, 255, 197, 85, filled=True)
    p.draw_line(x - half + 6, y, x + half - 6, y, 255, 243, 184)
    for side in (-1, 1):
        end = x + side * half
        p.draw_rectangle(end - 3, y - 5, end + 3, y + 1, 125, 86, 46, filled=True)
        p.draw_rectangle(end - 1, y - 3, end + 1, y, 255, 229, 150, filled=True)
    if kind == 'land':
        art.sprite('lantern', x, y - 55, 92, 108)
        return
    if kind in BEARING:
        art.beam('iron', x - 22, x + 22, y - 3, 25)
        p.draw_rectangle(x - 17, y - 25, x + 17, y - 5, 17, 26, 30, 225, filled=True)
        chevron(x, y - 15, *BEARING[kind])
        if kind == 'dash':
            for offset in (36, 53, 70, 87):
                for line in range(5):
                    p.draw_line(x - offset - 8 + line, y - 21, x - offset + line, y - 7, 244, 172, 67)
        return
    # Inlaid medallions identify the exact casting spot, not a distant door.
    art.sprite('pennant', x, y - 58, 73, 106)
    art.sprite('iron', x, y - 39, 48, 41)
    art.sprite(kind, x, y - 39, 39, 37)


def draw_route(world, cx, cy):
    # At the fork, the abilities earned below and to the east have matching
    # heraldry on the map. Keep both ways visibly open.
    if 'D0' in world.flags and 'S0' not in world.flags and 'F1' not in world.flags:
        for x, symbol in ((14947, 'fracture'), (15176, 'cloak')):
            if symbol == 'fracture' and 'G1' in world.flags:
                continue
            world.art.sprite('pennant', x - cx, 4848 - cy, 80, 118)
            world.art.sprite('iron', x - cx, 4856 - cy, 51, 47)
            world.art.sprite(symbol, x - cx, 4856 - cy, 44, 40)

    def draw(x, y, kind):
        if -100 <= x - cx <= 1380 and -16 <= y - cy <= 844:
            fixture(world.art, x - cx, y - cy, kind)

    for x, y, kind in world.route_lights:
        # A normal jump can reach the ring without engaging it. Point back
        # to the cast point until the grapple has actually registered.
        if (x, y) == (13860, 4930) and world.hero.x > 13750 and world.hero.is_grounded:
            kind = 'west'
        draw(x, y, kind)
    for uid, box in world.planes.items():
        if not world.view.entry and world.view.inside_mask(uid):
            continue
        light = ladder(uid, box, world.flags)
        if light:
            draw(*light)
