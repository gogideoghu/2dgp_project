"""Pack the painted effects master into character action strips."""
import json
from pathlib import Path
import pygame as pg

ASSETS = Path(__file__).resolve().parents[1]/'assets'
CELL = 192
# (start scale, peak rotation, horizontal travel, vertical travel).
MOTION = (
    (.50, -4, 38, 0), (.65, 8, 16, 0), (.55, 48, 24, -8),
    (.68, 42, 0, 0), (.40, -4, 36, 0), (.54, -32, 0, -9),
    (.48, -8, 32, -4), (.52, 24, 17, 0), (.53, -48, 0, 0),
    (.52, 4, 27, 5), (.26, 26, 0, 0),
)


def extract(sheet, index):
    w,h = sheet.get_size()
    col,row = index%4,index//4
    l,r = round(col*w/4),round((col+1)*w/4)
    top,b = round(row*h/3),round((row+1)*h/3)
    cut = sheet.subsurface((l,top,r-l,b-top)).copy()
    # Isolate neighbouring bloom and taper translucent paint at the crop edge.
    width,height = cut.get_size()
    for y in range(height):
        for x in range(width):
            edge = min(x,width-1-x,y,height-1-y)
            if edge < 13:
                color = cut.get_at((x,y))
                color.a = round(color.a*edge/13)
                cut.set_at((x,y),color)
    return cut


def dummy_blade_wave():
    root = ASSETS.parent
    with (root/'atlas_manifest.json').open(encoding='utf-8-sig') as source:
        x, y, w, h = json.load(source)['dummy']['frames']['combat.2']
    atlas = pg.image.load(str(root/'dummy_atlas.png'))
    impact = atlas.subsurface((x, atlas.get_height()-y-h, w, h))
    # The airborne hit drawing bakes the crescent and swordsman into one cell.
    wave = pg.Surface((w, h), pg.SRCALPHA)
    for py in range(105, 355):
        for px in range(195, 462):
            color = impact.get_at((px, py))
            blue = color.b > color.r + 24 and color.g > color.r + 8
            white_core = px > 365 and min(color.r, color.g, color.b) > 195
            if color.a and (blue or white_core):
                wave.set_at((px, py), color)
    return wave.subsurface(wave.get_bounding_rect()).copy()


def main():
    sheet = pg.image.load(str(ASSETS/'painted_effects.png'))
    atlas = pg.Surface((6*CELL,len(MOTION)*CELL),pg.SRCALPHA)
    for index,(start,arc,dx,dy) in enumerate(MOTION):
        art = dummy_blade_wave() if index == 0 else extract(sheet,index)
        for frame,phase in enumerate((0,.20,.46,.70,.87,1)):
            size = (.79*CELL/art.get_width())*(start+(1-start)*phase)
            sprite = pg.transform.rotozoom(art,arc*(phase-.60),size)
            sprite.fill((255,255,255,(120,198,255,246,182,94)[frame]),
                        special_flags=pg.BLEND_RGBA_MULT)
            tile = pg.Surface((CELL,CELL),pg.SRCALPHA)
            center = (CELL/2+dx*(phase-.5),CELL/2+dy*(phase-.5))
            tile.blit(sprite,sprite.get_rect(center=center))
            atlas.blit(tile,(frame*CELL,index*CELL))
    pg.image.save(atlas,str(ASSETS/'vessel_skills.png'))


if __name__ == '__main__':
    main()

