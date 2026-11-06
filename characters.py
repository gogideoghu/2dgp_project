from dataclasses import dataclass
import json
import settings as s


@dataclass(frozen=True)
class Character:
    name: str
    max_hp: int
    speed: float
    frames: tuple
    dash_frames: tuple
    idle_frame: tuple
    action_frames: tuple

    def sprite(self, animation, index=0):
        """Return sheet, crop and scale reference; collision size stays independent."""
        if animation == 'idle':
            return 'idle', self.idle_frame, self.idle_frame[3]
        if animation == 'walk':
            return 'walk', self.frames[index], max(f[3] for f in self.frames)
        indices = {'dash': (8, 9, 10, 11), 'jump': (0, 1, 2),
                   'fall': (2,), 'fast_fall': (6,), 'wall': (4, 5),
                   'wall_jump': (7,), 'land': (3,)}
        return 'actions', self.action_frames[indices[animation][index]], max(
            self.action_frames[i][3] for i in (2, 4))


# Crops use pico2d's bottom-left coordinates, measured from the transparent assets.
with (s.IMAGE_PATH.parent / 'sprite_frames.json').open(encoding='utf-8-sig') as source:
    FRAME_DATA = json.load(source)


def character(name, hp, speed):
    data = FRAME_DATA[name]
    actions = tuple(tuple(f) for f in data['actions'])
    return Character(name, hp, speed, tuple(tuple(f) for f in data['walk']),
                     actions[8:12], tuple(data['idle'][0]), actions)


CHARACTERS = tuple(character(*values) for values in
                   (('dummy', 100, 300), ('chain', 75, 360), ('tail', 50, 430)))
