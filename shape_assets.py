"""Generate PNG placeholder sprites with the Python standard library."""
import struct
import zlib
from pathlib import Path


def write_shape(path, size, color, shape):
    w, h = size
    # Estimate pixel coverage with 8 x 8 subpixel samples. Partial alpha
    # smooths diagonal edges without introducing another imaging library.
    samples = 8
    offsets = [(i + .5) / samples for i in range(samples)]
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            covered = 0
            for oy in offsets:
                ny = abs((y + oy - h/2) / (h/2))
                for ox in offsets:
                    nx = abs((x + ox - w/2) / (w/2))
                    inside = nx*nx + ny*ny <= 1 if shape == 'circle' else ny <= 1 - nx/2
                    covered += inside
            alpha = round(255 * covered / (samples * samples))
            # Keep the shape color even in transparent pixels: no dark fringe
            # if a renderer interpolates neighboring pixels later.
            rows.extend((*color, alpha))
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', w, h, 8, 6, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(bytes(rows))) + chunk(b'IEND', b''))


def create_assets(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    specs = {
        'neutral': ((64, 74), (43, 53, 72), 'hex'),
        'blue': ((64, 74), (40, 100, 158), 'hex'),
        'red': ((64, 74), (154, 64, 72), 'hex'),
        'highlight': ((70, 80), (228, 195, 103), 'hex'),
        'p1': ((38, 38), (124, 219, 255), 'circle'),
        'p2': ((38, 38), (255, 160, 143), 'circle'),
    }
    for name, (size, color, shape) in specs.items():
        write_shape(directory / f'{name}.png', size, color, shape)
    return directory
