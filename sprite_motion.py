"""Draw a keyframed pose directly from the original high-resolution texture."""
from ctypes import c_int
from functools import lru_cache
import math

import pico2d as p
from pico2d import pico2d as canvas

from motion import sample
from attack_geometry import BANDS
from characters import BODY_ANCHOR


def ramp(value, start, end):
    t = min(1., max(0., (value-start)/(end-start)))
    return t*t*(3-2*t)


def weighted_point(x, y):
    hip = ramp(y, .02, .43)
    chest = ramp(y, .24, .83)
    arm = ramp(x, -.07, .40)*ramp(y, .06, .47)
    # Rear cape and loose armour trail the shoulder in opposite phase.
    drape = (1-ramp(x, -.48, -.09))*ramp(y, .06, .35)*(1-ramp(y, .67, .91))
    return x,y,hip,chest,arm,drape


@lru_cache(maxsize=512)
def lattice(frame, bounds, pivot, reference, texture_size):
    """Source vertices and skin weights in body-height units, local Y up."""
    left, bottom, width, height = bounds
    # Preserve the antialiased outline outside the nominal source footprint.
    x0, y0 = max(0, math.floor(left)-2), max(0, math.floor(bottom)-2)
    x1, y1 = min(frame[2], math.ceil(left+width)+2), min(frame[3], math.ceil(bottom+height)+2)
    def axis(lo, hi, origin, joints):
        cuts = {lo, hi}
        cuts.update(origin + reference*j for j in joints if lo < origin + reference*j < hi)
        return sorted(cuts)
    xs = axis(x0, x1, pivot[0], (-.80, -.46, -.24, 0, .14, .29, .48, .76, 1.1))
    ys = axis(y0, y1, pivot[1], (0, .07, .23, .43, .58, .70, .83, 1.0))
    points = []
    for sy in ys:
        y = (sy-pivot[1])/reference
        for sx in xs:
            x = (sx-pivot[0])/reference
            points.append((*weighted_point(x,y),
                           (frame[0]+sx)/texture_size[0], 1-(frame[1]+sy)/texture_size[1]))
    indices = []
    for row in range(len(ys)-1):
        for col in range(len(xs)-1):
            a = row*len(xs)+col
            b = a+len(xs)
            indices.extend((a, a+1, b, b, a+1, b+1))
    return points, (c_int * len(indices))(*indices)


def offsets(point, pose, cosine, sine):
    x,y,hip,chest,arm,drape = point[:6]
    # Swing the weapon about the shoulder. The outer shaft/blade rotates
    # rigidly while the elbow and torso share the movement near the grip.
    rx, ry = x-.09, y-.70
    dx = (pose.hip*hip + pose.lean*chest + pose.reach*arm - pose.lean*.65*drape)/100
    dy = pose.rise*(hip*.64+chest*.36)/100
    return dx+arm*(rx*(cosine-1)-ry*sine), dy+arm*(rx*sine+ry*(cosine-1))


def draw_pose(image, frame, reference, bounds, pivot, x, y, height, facing,
              character, action, elapsed, grounded=True, opacity=255):
    """x/y is the world-space body anchor after camera and wall alignment."""
    pose = sample(character, action, elapsed, grounded)
    angle = math.radians(pose.arc)
    cs, sn = math.cos(angle), math.sin(angle)
    points, indices = lattice(frame, bounds, pivot, reference, (image.w, image.h))
    # Pin the whole contact side during a wall slide. Tether/carry poses also
    # leave the forward hand in the key drawing where the game attaches it.
    wall_edge = (bounds[0]+bounds[2]-pivot[0])/reference
    hold = action in ('grapple_cast', 'grapple_pull', 'gauntlet_hold')
    vertices = (p.SDL_Vertex * len(points))()
    white = p.SDL_Color(255, 255, 255, opacity)
    for vertex, point in zip(vertices, points):
        px, py = point[:2]
        dx, dy = offsets(point, pose, cs, sn)
        if action == 'wall':
            pin = 1-ramp(px, wall_edge-.25, wall_edge-.025)
        elif hold:
            pin = 1-ramp(px, -.02, .14)*ramp(py, .21, .46)
        else:
            pin = 1
        vertex.position.x = x + facing*height*(px+dx*pin)
        vertex.position.y = canvas.canvas_height - y - height*(py+dy*pin)
        vertex.tex_coord.x, vertex.tex_coord.y = point[6:]
        vertex.color = white
    if p.SDL_RenderGeometry(canvas.renderer, image.texture, vertices, len(points), indices, len(indices)) < 0:
        raise RuntimeError(f'Could not render {character}/{action}: {p.SDL_GetError()!r}')

@lru_cache(maxsize=512)
def pose_band_points(name, frame, reference):
    bands = BANDS[name][f'{frame[0]},{frame[1]}']
    return [[weighted_point((sx-BODY_ANCHOR[0])/reference, (sy-BODY_ANCHOR[1])/reference)
             for sx,sy in ((l,b),(l,t),(r,b),(r,t))] for l,b,r,t in bands]


def pose_attack_boxes(actor, action, elapsed, facing):
    character = actor.character
    _, frame, reference = character.combat_pose(action, elapsed, actor.is_grounded, actor.vy)
    pose = sample(character.name, action, elapsed, actor.is_grounded)
    angle = math.radians(pose.arc)
    cs, sn = math.cos(angle), math.sin(angle)
    boxes = []
    for band in pose_band_points(character.name, frame, reference):
        corners = []
        for point in band:
            dx, dy = offsets(point, pose, cs, sn)
            corners.append((actor.x+facing*actor.display_height*(point[0]+dx),
                            actor.y+actor.display_height*(point[1]+dy)))
        xs, ys = zip(*corners)
        boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return boxes
