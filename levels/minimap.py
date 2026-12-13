"""Shared chart visibility and a camera-relative HUD for Dry Dock 7."""

import pico2d as p

import settings as s
import ui_art as ui
from levels.dock import CYAN, GATES, OWNER, ZONES

TERRAIN = {'solid', 'deck', 'oneway'} | GATES
LOCKED = (240, 141, 72)
SCALE = 20
# Interior of the metal frame, in logical screen coordinates.
RIGHT, TOP = s.WIDTH - 27, s.HEIGHT - 27
LEFT, BOTTOM = RIGHT - 200, TOP - 110
CX, CY = (LEFT + RIGHT) // 2, (BOTTOM + TOP) // 2


def charted(view, seen, uid):
    return OWNER.get(uid) in seen and (view.entry or not view.inside_mask(uid))


def draw_minimap(world, player, seen, waypoints):
    # Anchor the chart to the camera. A short jump moves only the marker.
    x = world.camera_x + s.WIDTH / 2
    y = world.camera_y + s.HEIGHT / 2
    half_w, half_h = (RIGHT - CX) * SCALE, (TOP - CY) * SCALE
    region = (x - half_w, y - half_h, x + half_w, y + half_h)

    def xy(wx, wy):
        return CX + round((wx - x) / SCALE), CY + round((wy - y) / SCALE)

    frame = ui.texture('hud')
    p.SDL_SetTextureAlphaMod(frame.texture, 205)
    try:
        ui.panel(LEFT - 11, BOTTOM - 11, RIGHT + 11, TOP + 11, 'hud')
    finally:
        p.SDL_SetTextureAlphaMod(frame.texture, 255)
    p.draw_rectangle(LEFT, BOTTOM, RIGHT, TOP, 5, 22, 29, 125, filled=True)
    for i in range(LEFT + 20, RIGHT, 20):
        p.draw_line(i, BOTTOM, i, TOP, 91, 155, 162, 36)
    for j in range(CY - 40, TOP, 20):
        p.draw_line(LEFT, j, RIGHT, j, 91, 155, 162, 36)

    # Query only the spatial index. Never stream or wake actors for the minimap.
    view = world.view
    for uid in sorted(view.query(region), key=lambda u: (view.ix[u][1] in GATES, u)):
        box, kind, *_ = view.ix[uid]
        if kind not in TERRAIN or not charted(view, seen, uid):
            continue
        l, b = xy(box[0], box[1])
        r, t = xy(box[2], box[3])
        l, b, r, t = max(LEFT, l), max(BOTTOM, b), min(RIGHT, r), min(TOP, t)
        if kind in GATES:
            color = CYAN if uid in world.flags else LOCKED
            p.draw_rectangle(l, b, r, t, *color, filled=True)
        elif kind == 'oneway':
            p.draw_rectangle(l, max(b, t - 1), r, t, 146, 191, 194, filled=True)
        else:
            p.draw_rectangle(l, b, r, t, 77, 108, 120, filled=True)
            if box[3] <= region[3]:
                p.draw_line(l, t, r, t, 179, 207, 209)

    # Show the current field of view and keep all icons inside the bezel.
    p.draw_rectangle(*xy(*world.eye[:2]), *xy(*world.eye[2:]), 163, 221, 219, 130)
    for zone in waypoints:
        u, v = xy(*ZONES[zone]['waypoint'])
        if LEFT + 7 <= u <= RIGHT - 7 and BOTTOM + 7 <= v <= TOP - 7:
            world.art.sprite('bonus', u, v, 14)
    u, v = xy(player.x, player.y)
    world.art.sprite('position', u, v + 7, 14, 16)
