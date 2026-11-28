"""Pack the painted effects master into action strips and a doorway texture."""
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


def main():
    sheet = pg.image.load(str(ASSETS/'painted_effects.png'))
    atlas = pg.Surface((6*CELL,len(MOTION)*CELL),pg.SRCALPHA)
    for index,(start,arc,dx,dy) in enumerate(MOTION):
        art = extract(sheet,index)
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
    pg.image.save(extract(sheet,11),str(ASSETS/'travel_gate.png'))


if __name__ == '__main__':
    main()

