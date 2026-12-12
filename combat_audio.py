"""Short combat cues played through the mixer's open game device."""
from contextlib import contextmanager
from pathlib import Path

import pico2d as p


CUES = ('swing', 'hit', 'defeat', 'parry', 'hatch', 'drop', 'plate', 'save', 'ready', 'power')
AUDIO_DIR = Path(__file__).parent / 'assets' / 'audio'


@contextmanager
def combat_audio():
    # pico2d opens the mixer with the canvas and may run without a device.
    chunks = {}
    try:
        if p.Mix_QuerySpec(None, None, None) > 0:
            p.Mix_AllocateChannels(len(CUES))
            for channel, cue in enumerate(CUES):
                chunk = p.Mix_LoadWAV(str(AUDIO_DIR / f'{cue}.wav').encode('utf-8'))
                if chunk:
                    chunks[cue] = (channel, chunk)
                    p.Mix_VolumeChunk(chunk, 56)

        def play(cue):
            if cue in chunks:
                channel, chunk = chunks[cue]
                # A sweep that hits several targets plays one impact sound.
                if not p.Mix_Playing(channel):
                    p.Mix_PlayChannel(channel, chunk, 0)

        yield play
    finally:
        for channel, chunk in chunks.values():
            p.Mix_HaltChannel(channel)
            p.Mix_FreeChunk(chunk)
