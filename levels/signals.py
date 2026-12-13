"""Shared door emblems and local input hints for Dry Dock 7."""

import ui_art as ui
from levels.mechanics import PORTRAITS

# Match the inventory portraits, the pennant at the control and the map legend.
SKILLS = {
    'plate': ('chain', 'J', 'A3'),
    'grapple': ('tail', 'I', 'T0'),
    'fracture': ('gauntlet', 'K', 'G0'),
    'cloak': ('shadow', 'I', 'S0'),
    'power': ('shock', 'K', 'E0'),
}

GATE_MARKS = {
    'H0.hatch073': 'plate', 'P21.LOCK': 'plate',
    'P10.EXIT': 'grapple', 'P12.LOCK': 'grapple',
    'P14.LOCK': 'fracture', 'B3.crack': 'fracture',
    'P16.LOCK': 'cloak', 'P23.LOCK': 'cloak',
    'P17.LOCK': 'power', 'P18.BACK': 'power', 'P19.CAP': 'power',
    'stern_pass': 'bell', 'W1.TAG': 'cargo',
    'P24.LOCK': 'drop', 'P24.UNDER': 'drop',
}
# Boss seals indicate the encounter that releases them. They never ask for a skill.
BOSS_SEALS = {'P10.LOCK': 'tail', 'P13.LOCK': 'gauntlet', 'P15.LOCK': 'shadow',
              'A.HATCH02': 'chain', 'P25.LOCK': 'shock'}


def gate_mark(uid, flags):
    if uid in ('P24.LOCK', 'P24.UNDER') and 'S0' not in flags:
        return 'locked'
    if uid == 'P16.LOCK' and 'S1.SCAN_88.5' in flags:
        return 'open'
    if uid == 'P20.LOCK':
        if 'F0.LOCK_J' not in flags:
            return 'plate'
        return 'power' if 'F0.anchor142' in flags else 'grapple'
    return GATE_MARKS.get(uid, 'locked')


def emblem(art, uid, flags, x, y, size):
    if uid in BOSS_SEALS:
        ui.portrait(PORTRAITS[BOSS_SEALS[uid]], x, y, size)
        art.sprite('locked', x + size * .34, y - size * .25, size * .46, size * .51)
        return
    mark = gate_mark(uid, flags)
    width = size * {'bell': .55, 'power': .69, 'fracture': .74}.get(mark, 1)
    height = size * {'plate': .55, 'cargo': .68}.get(mark, 1)
    art.sprite(mark, x, y, width, height)


def draw_seal(art, uid, flags, box):
    l, b, r, t = box
    x = (l + r) / 2
    if r - l >= t - b:
        y = (b + t) / 2
        if uid == 'H0.hatch073':
            y -= 12
    else:
        # Align the mark with the approach deck, even on a multi-floor gate.
        y = b + {'P10.EXIT': 475, 'P10.LOCK': 475, 'P15.LOCK': 825,
                 'P23.LOCK': 174, 'P14.LOCK': 218, 'B3.crack': 218}.get(uid, 100)
    if uid == 'P10.EXIT' and -40 <= x <= 1320 and -140 <= b <= 650:
        # The lower recovery lane has its own lock, far below the hook.
        ui.panel(x - 32, b + 70, x + 32, b + 130, 'selected')
        emblem(art, uid, flags, x, b + 100, 39)
    if -40 <= x <= 1320 and -40 <= y <= 760:
        ui.panel(x - 32, y - 30, x + 32, y + 30, 'selected')
        emblem(art, uid, flags, x, y, 39)


def keycap(font, x, y, key, hero=None):
    left = x - (42 if hero else 21)
    right = x + (42 if hero else 21)
    ui.panel(left, y - 21, right, y + 21, 'selected')
    if hero:
        ui.portrait(PORTRAITS[hero], x - 18, y, 32)
        x += 18
    font.draw(x - (3 if key == 'I' else 6), y, key, (255, 236, 171))


def draw_prompt(world, font):
    hero = world.hero
    cx, cy = round(world.camera_x), round(world.camera_y)
    for uid, obj in world.view.active.items():
        box = obj['box']
        if world.interaction_target(uid, box):
            x = (box[0] + box[2]) / 2
            # Keep the cap on the device, clear of the hero's head.
            y = box[1] + (201 if uid == 'W0.BELL' else 143)
            if abs(hero.x - x) < 55:
                y = max(hero.y + 184, y)
            keycap(font, x - cx, y - cy, 'E')
            return
    # A skill is suggested at its activation point, never at a remote lock.
    if not hero.is_grounded:
        return
    for x, y, mark in world.route_lights:
        if mark not in SKILLS or abs(hero.y - y) > 5:
            continue
        name, key, boss = SKILLS[mark]
        radius = {'plate': 44, 'grapple': 110}.get(mark, 105)
        if boss in world.flags and abs(hero.x - x) <= radius:
            keycap(font, x - cx, y - cy + 190, key, name)
            return
