"""Short original equipment and checkpoint cues, PCM mono at 44.1 kHz."""

import math
import wave
from pathlib import Path
from struct import pack

RATE = 44100
# Each voice has an onset, frequency in Hz, duration and pitch bend.
CUES = {
    'hatch': [(0, 89, 0.28, -42), (0.10, 455, 0.12, -100), (0.18, 160, 0.33, -80)],
    'drop': [(0, 540, 0.14, -380)],
    'plate': [(0, 148, 0.38, -74), (0.06, 675, 0.32, 0), (0.06, 1012, 0.22, 0)],
    'save': [(0, 440, 0.44, 0), (0.07, 660, 0.47, 0), (0.15, 880, 0.58, 0)],
    'ready': [(0, 550, 0.17, 0), (0.055, 825, 0.25, 0)],
    'power': [(0, 110, 0.38, 660), (0.1, 220, 0.36, 660), (0.18, 880, 0.46, 0)],
}


def synthesize(path, voices):
    pcm = bytearray()
    for i in range(round(RATE * max(start + duration for start, _, duration, _ in voices))):
        value = 0
        for onset, freq, duration, bend in voices:
            t = i / RATE - onset
            if 0 <= t < duration:
                phase = math.tau * t * (freq + 0.5 * bend * t / duration)
                envelope = min(1, t * 240) * (1 - t / duration) ** 2
                value += envelope * (math.sin(phase) + 0.19 * math.sin(2.01 * phase))
        pcm.extend(pack('<h', round(9000 * value)))
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((1, 2, RATE, 0, 'NONE', ''))
        stream.writeframes(pcm)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1] / 'assets' / 'audio'
    for cue, voices in CUES.items():
        synthesize(root / (cue + '.wav'), voices)
