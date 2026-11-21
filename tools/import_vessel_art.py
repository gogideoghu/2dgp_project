"""Import the environment and sprite sources used from VESSEL_sprites_and_assets.zip."""
import argparse
from collections import deque
import ctypes
from pathlib import Path
import zipfile

import pico2d as p

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENT = ROOT / 'assets' / 'environment'


def white_field(rgb, width, height):
    """Include antialiased field edges while protecting enclosed armour highlights."""
    field = bytearray(width*height)
    queue = deque()
    for i in range(len(field)):
        if min(rgb[4*i:4*i+3]) >= 245:
            field[i] = 1
            queue.append(i)
    while queue:
        i = queue.popleft()
        for j in (i-1, i+1, i-width, i+width):
            if not 0 <= j < len(field) or field[j] or abs(i % width - j % width) > 1:
                continue
            r, g, b = rgb[4*j:4*j+3]
            if min(r, g, b) >= 145 or (b-r > 25 and b >= 165):
                field[j] = 1
                queue.append(j)
    return field


def cutout(data, output, box=None):
    """Remove the white JPEG field and unmix it from antialiased edges."""
    source = p.IMG_Load_RW(p.SDL_RWFromConstMem(data, len(data)), 1)
    if not source:
        raise ValueError(f'Cannot decode {output.name}')
    image = p.SDL_ConvertSurfaceFormat(source, p.SDL_PIXELFORMAT_RGBA32, 0)
    p.SDL_FreeSurface(source)
    if not image:
        raise RuntimeError(p.SDL_GetError())
    try:
        surface = image.contents
        left, top, width, height = box or (0, 0, surface.w, surface.h)
        rgba = bytearray(b''.join(ctypes.string_at(surface.pixels + y*surface.pitch + left*4, width*4)
                                  for y in range(top, top+height)))
        for i, exposed in enumerate(white_field(rgba, width, height)):
            if exposed:
                offset = i*4
                rgb = rgba[offset:offset+3]
                alpha = max(0, min(255, (250-min(rgb))*255//160))
                rgba[offset:offset+3] = (bytes(max(0, 255-(255-v)*255//alpha) for v in rgb)
                                         if alpha else b'\0\0\0')
                rgba[offset+3] = alpha
    finally:
        p.SDL_FreeSurface(image)
    buffer = (ctypes.c_ubyte * len(rgba)).from_buffer(rgba)
    result = p.SDL_CreateRGBSurfaceWithFormatFrom(buffer, width, height, 32, width*4,
                                                  p.SDL_PIXELFORMAT_RGBA32)
    if not result:
        raise RuntimeError(p.SDL_GetError())
    try:
        if p.IMG_SavePNG(result, str(output).encode()) < 0:
            raise OSError(p.SDL_GetError())
    finally:
        p.SDL_FreeSurface(result)


def main(archive):
    with zipfile.ZipFile(archive) as source:
        for name in ('map_background_3000x2000.png', 'background_wall_seamless.jpg',
                     'ground_surface_cross_section_seamless.jpg', 'platform_block_gothic_seamless.jpg',
                     'foreground_wall_block_seamless.jpg'):
            (ENVIRONMENT / name).write_bytes(source.read('03_environments_and_textures/' + name))
        cutout(source.read('01_characters/dummy_3hit_longsword_combo_4x3.jpg'),
               ROOT / 'tools' / 'atlas_sources' / 'dummy_longsword.png')
        cutout(source.read('01_characters/chain_reverse_shove_leap_stomp_4x3.jpg'),
               ROOT / 'tools' / 'atlas_sources' / 'chain_shove.png', (0, 0, 1040, 273))
        cutout(source.read('02_traps_and_obstacles/spiked_barricade_traps_front_3types.jpg'),
               ENVIRONMENT / 'spiked_barricade.png', (913, 145, 454, 390))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    main(parser.parse_args().archive)
