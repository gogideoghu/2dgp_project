"""Bake horizontal contact bands from the same PNG frames used by the renderer."""
import json
from pathlib import Path

import pygame as pg

ROOT = Path(__file__).resolve().parents[1]


def bands(image, rect, step, front=None):
    x, y, w, h = rect
    rows = []
    for low in range(0, h, step):
        left = front or 0
        high = min(h, low+step)
        strip = image.subsurface((x+left, image.get_height()-y-high, w-left, high-low))
        bounds = strip.get_bounding_rect(min_alpha=72)
        if bounds.width:
            rows.append([left+bounds.left, high-bounds.bottom, left+bounds.right, high-bounds.top])
    return rows


def main():
    manifest = json.loads((ROOT/'atlas_manifest.json').read_text('utf-8-sig'))
    data = {}
    for name, info in manifest.items():
        image = pg.image.load(str(ROOT/f'{name}_atlas.png'))
        frames = {}
        for key, rect in info['frames'].items():
            if key.startswith(('combat.', 'air_combat.', 'skill.')):
                frames[f'{rect[0]},{rect[1]}'] = bands(image, rect, 12, 256)
        data[name] = frames
    image = pg.image.load(str(ROOT/'assets/vessel_skills.png'))
    data['effects'] = [[bands(image, (col*192,image.get_height()-(row+1)*192,192,192),12)
                        for col in range(6)] for row in range(image.get_height()//192)]
    (ROOT/'assets/attack_bands.json').write_text(json.dumps(data,separators=(',',':')), 'utf8')


if __name__ == '__main__':
    main()
