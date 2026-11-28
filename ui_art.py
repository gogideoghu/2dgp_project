"""Painted UI textures, shared by all game modes for one canvas lifetime."""
from functools import lru_cache
import pico2d as p
import settings as s

ROOT = s.IMAGE_PATH.parent/'assets'/'ui'
IVORY = (237,230,210)
BRASS = (225,191,126)
MUTED = (180,179,166)
CRYSTAL = (142,222,221)


@lru_cache(maxsize=None)
def texture(name):
    return p.load_image(str(ROOT/(name+'.png')))


def panel(left,bottom,right,top,style='iron'):
    """Preserve the painted caps and bevels at every panel size."""
    if right <= left or top <= bottom:
        return
    image = texture(style)
    # The offline pack normalizes plaques to 512 x 96.
    cap = min(24,(right-left)/3)
    rim = min(11,(top-bottom)/3)
    xs = ((0,72,left,cap),(72,368,left+cap,right-left-2*cap),(440,72,right-cap,cap))
    ys = ((0,22,bottom,rim),(22,52,bottom+rim,top-bottom-2*rim),(74,22,top-rim,rim))
    for sx,sw,x,w in xs:
        for sy,sh,y,h in ys:
            image.clip_draw(sx,sy,sw,sh,x+w/2,y+h/2,w,h)


def divider(left,right,y):
    texture('divider').draw((left+right)/2,y,right-left,10)


def portrait(index,x,y,size):
    texture('portraits').clip_draw(index*96,0,96,96,x,y,size,size)

