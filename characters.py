"""Character definitions and packed-atlas frame lookup."""
from dataclasses import dataclass
import json
import settings as s


with (s.IMAGE_PATH.parent / 'atlas_manifest.json').open(encoding='utf-8-sig') as source:
    ATLAS_MANIFEST = json.load(source)


def atlas_frame(name, group, index):
    """Return one individually packed crop from a character atlas."""
    return tuple(ATLAS_MANIFEST[name]['frames'][f'{group}.{index}'])


def atlas_frames(name, group):
    """Return a numbered animation group in frame order."""
    frames = ATLAS_MANIFEST[name]['frames']
    prefix = f'{group}.'
    return tuple(tuple(frames[f'{prefix}{index}'])
                 for index in range(sum(key.startswith(prefix) for key in frames)))


@dataclass(frozen=True)
class Character:
    name: str
    max_hp: int
    speed: float
    frames: tuple
    dash_frames: tuple
    idle_frame: tuple
    action_frames: tuple
    combat_frames: tuple
    combat_reference_height: float
    combat_x_offsets: tuple
    air_combat_frames: tuple
    air_combat_reference_height: float
    skills: tuple
    skill_frames: dict

    def sprite(self, animation, index=0):
        if self.name == 'shock' and animation == 'wall':
            return 'actions', self.action_frames[4], self.action_frames[4][3]
        if animation == 'idle':
            return 'idle', self.idle_frame, self.idle_frame[3]
        if animation == 'walk':
            return 'walk', self.frames[index], max(frame[3] for frame in self.frames)
        indices = {'dash': (8, 9, 10, 11), 'jump': (0, 1, 2),
                   'fall': (2,), 'fast_fall': (6,), 'wall': (4, 5),
                   'wall_jump': (7,), 'land': (3,)}
        reference = (self.action_frames[2][3] if self.name == 'shock' else
                     max(self.action_frames[i][3] for i in (2, 4)))
        return 'actions', self.action_frames[indices[animation][index]], reference

    def combat_sprite(self, index):
        reference = self.combat_reference_height
        if self.name == 'shock':
            reference = 420 if index < 3 else max(f[3] for f in self.combat_frames[3:])
        return 'combat', self.combat_frames[index], reference

    def combat_x_offset(self, index):
        return self.combat_x_offsets[index]

    def air_combat_sprite(self, index):
        reference = 160 if self.name == 'chain' else self.air_combat_reference_height
        return 'air_combat', self.air_combat_frames[index], reference

    def air_combat_anchor(self, index):
        """Body/ground anchor in local bottom-left sprite pixels."""
        if self.name == 'chain':
            # Corrected source is packed at half resolution. Do not use the
            # transparent cell edge as the feet or include the wave in body height.
            return ((140, 31), (124, 48), (123, 31),
                    (95, 77), (112, 72), (136, 67))[index]
        frame = self.air_combat_frames[index]
        return frame[2] / 2, 0

    def skill_sprite(self, skill, index):
        frames = self.skill_frames[skill]
        return 'skill', frames[index], max(frame[3] for frame in frames)


COMBAT_X_OFFSETS = {'tail': (88, -43, 106, 0, 0, 0, 0, 0, 0, 0, 0, 0),
                    'shock': (10, 20, 35, 0, 0, 0, 0, 0, 0, 0, 0, 0)}


def character(name, hp, speed, skills):
    walk = atlas_frames(name, 'walk')
    actions = atlas_frames(name, 'actions')
    combat = atlas_frames(name, 'combat')
    idle = atlas_frame(name, 'idle', 0)
    frames = ATLAS_MANIFEST[name]['frames']
    air = atlas_frames(name, 'air_combat') if 'air_combat.0' in frames else ()
    skills_frames = {skill: atlas_frames(name, f'skill.{skill}')
                     for skill in skills if skill and f'skill.{skill}.0' in frames}
    return Character(name, hp, speed, walk, actions[8:12], idle, actions, combat,
                     max(frame[3] for frame in combat), COMBAT_X_OFFSETS.get(name, (0,) * len(combat)),
                     air, max((frame[3] for frame in air), default=0), skills, skills_frames)


CHARACTERS = tuple(character(*values) for values in (
    ('dummy', 100, 300, (None, None, None)),
    ('chain', 75, 360, (None, None, None)),
    ('tail', 50, 430, ('grapple', None, None)),
    ('gauntlet', 125, 330, (None, None, None)),
    ('shock', 80, 400, (None, None, None)),
))
