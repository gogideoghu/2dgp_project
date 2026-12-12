"""Run a deterministic camera tour inside the current SDL driver, isolated from saved games."""

import ctypes
import gc
import os
import platform
import sys
from pathlib import Path
from statistics import quantiles
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pico2d as p
from pico2d import pico2d as canvas

from display import DisplayFont, game_canvas, game_events
from levels.campaign import PADS, CampaignLevel


def peak_mb():
    class Counters(ctypes.Structure):
        _fields_ = [
            ('size', ctypes.c_uint32),
            ('faults', ctypes.c_uint32),
            ('peak', ctypes.c_size_t),
            ('current', ctypes.c_size_t),
            ('other', ctypes.c_size_t * 6),
        ]

    counters = Counters()
    counters.size = ctypes.sizeof(counters)
    if os.name != 'nt':
        return None
    if ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(-1), ctypes.byref(counters), counters.size
    ):
        return round(counters.peak / 1048576, 1)


def tour(path, font):
    level = CampaignLevel(save_path=path)
    times = []
    peak_cells = peak_actors = peak_textures = 0
    cuts = []
    # Sample a populated encounter, movement and all zone transitions. The harness
    # opens progression gates for the benchmark only. Gameplay uses playthrough_v4.
    stops = [
        ('start', level.world.view.start),
        ('patrol', (9430, 7507)),
        *PADS.items(),
        ('chain', (11900, 7384)),
        ('shadow', (19400, 8120)),
        ('core', (15950, 11020)),
    ]
    for zone, pos in stops:
        if zone == 'A3':
            level.world.view.entry = True
            level.flags.update({'A2', 'H0', 'stern_pass', 'P12.LOCK', 'D0', 'G1', 'P19.CAP', 'F0'})
        if any(e.type == p.SDL_QUIT for e in game_events()):
            raise InterruptedError('Game window closed')
        for frame in range(64):
            start = perf_counter()
            if frame == 0:
                level.place(pos)
                level.player.keys.add(p.SDLK_d)
            elif frame == 32:
                level.player.keys.clear()
                level.player.keys.add(p.SDLK_a)
            level.update(1 / 120)
            level.update(1 / 120)
            level.draw(font)
            p.update_canvas()
            times.append((perf_counter() - start) * 1000)
            if frame == 0:
                cuts.append(times[-1])
            peak_cells = max(peak_cells, len(level.world.terrain.chunks))
            peak_actors = max(peak_actors, len(level.encounters.live))
        peak_textures = max(peak_textures, sum(isinstance(o, p.Image) for o in gc.get_objects()))
    pct = quantiles(times, n=100, method='inclusive')
    print(platform.platform(), os.environ.get('PROCESSOR_IDENTIFIER'), p.SDL_GetCurrentVideoDriver())
    renderer = p.SDL_RendererInfo()
    if p.SDL_GetRendererInfo(canvas.renderer, ctypes.byref(renderer)) == 0:
        print('renderer', renderer.name)
    print(
        'cuts',
        len(cuts),
        'max cut ms',
        round(max(cuts), 2),
        'over 16.7 ms',
        sum(t > 16.7 for t in times),
    )
    print('frames', len(times), 'p50/p95/p99 ms', *[round(pct[i], 2) for i in (49, 94, 98)])
    print(
        'peak chunks',
        peak_cells,
        'peak actors',
        peak_actors,
        'sampled pico2d images',
        peak_textures,
        'records',
        level.world.view.reads,
        'payload bytes',
        level.world.view.bytes_read,
        'peak MiB',
        peak_mb(),
    )
    level.close()


if __name__ == '__main__':
    with (
        TemporaryDirectory() as root,
        game_canvas(True),
        DisplayFont('C:/Windows/Fonts/malgun.ttf', 20) as font,
    ):
        tour(Path(root) / 'benchmark.json', font)
