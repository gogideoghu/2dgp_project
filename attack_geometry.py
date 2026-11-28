"""World-space contact bands for drawn combat frames."""
import json
import math

import settings as s

with (s.IMAGE_PATH.parent/'assets/attack_bands.json').open() as source:
    BANDS = json.load(source)


def envelope(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def effect_boxes(row, phase, x, y, width, height, facing=1, angle=0.):
    column = min(5, max(0, int(phase*6)))
    cs, sn = math.cos(angle), math.sin(angle)
    boxes = []
    for l, b, r, t in BANDS['effects'][row][column]:
        corners = []
        for sx, sy in ((l,b),(l,t),(r,b),(r,t)):
            dx, dy = facing*(sx/192-.5)*width, (sy/192-.5)*height
            corners.append((x+cs*dx-sn*dy, y+sn*dx+cs*dy))
        xs, ys = zip(*corners)
        boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return boxes


def hit(boxes, target, blocked, origin):
    l, b, r, t = target
    for left, bottom, right, top in boxes:
        if left < r and l < right and bottom < t and b < top:
            low, high = max(bottom,b), min(top,t)
            contact = max(l, min(r, origin))
            if not blocked(origin, contact, low, high):
                return True
    return False


def swept(boxes, dx):
    return [(l+min(0,dx), b, r+max(0,dx), t) for l,b,r,t in boxes]


def contact_distance(boxes, target, facing):
    """Horizontal travel to first visible contact; infinity when paths miss."""
    l, b, r, t = target
    distances = []
    for left, bottom, right, top in boxes:
        if top <= b or bottom >= t:
            continue
        if facing > 0 and left <= r:
            distances.append(max(0., l-right))
        elif facing < 0 and right >= l:
            distances.append(max(0., left-r))
    return min(distances, default=math.inf)
