"""Character definitions and packed-atlas frame lookup."""
from dataclasses import dataclass
import json
import settings as s

FRAME_SIZE = 512
REFERENCE_HEIGHT = 128
BODY_ANCHOR = (256, 128)


with (s.IMAGE_PATH.parent / 'atlas_manifest.json').open(encoding='utf-8-sig') as source:
    ATLAS_MANIFEST = json.load(source)

for name, atlas in ATLAS_MANIFEST.items():
    if (atlas.get('version') != 2 or atlas.get('cell_size') != FRAME_SIZE
            or atlas.get('reference_height') != REFERENCE_HEIGHT
            or tuple(atlas.get('anchor', ())) != BODY_ANCHOR):
        raise ValueError(f'{name}: rebuild with tools/build_uniform_atlases.ps1')


def atlas_frame(name, group, index):
    """Return one fixed-size cell from a character atlas."""
    return tuple(ATLAS_MANIFEST[name]['frames'][f'{group}.{index}'])


def atlas_frames(name, group):
    """Return a numbered animation group in frame order."""
    frames = ATLAS_MANIFEST[name]['frames']
    prefix = f'{group}.'
    return tuple(tuple(frames[f'{prefix}{index}'])
                 for index in range(sum(key.startswith(prefix) for key in frames)))


def gauntlet_pose(state, elapsed, vy):
    """Visual timing only. Each tuple selects a strip and a pose in that strip."""
    if state == 'gauntlet_offhand':
        return state, min(2, int(elapsed / s.ATTACK_ANIMATION_DURATION * 3))
    if state == 'gauntlet_knee':
        if elapsed < s.GAUNTLET_KNEE_WINDUP:
            return state, int(elapsed >= s.GAUNTLET_KNEE_WINDUP/2)
        return state, 2 if elapsed < s.GAUNTLET_KNEE_WINDUP+s.GAUNTLET_KNEE_ACTIVE else 3
    if state == 'gauntlet_heavy':
        return 'combat', int(elapsed >= s.GAUNTLET_HEAVY_WINDUP*.65)
    if state == 'gauntlet_heavy_recovery':
        return 'combat', 2 if elapsed < s.GAUNTLET_HEAVY_RECOVERY/3 else 3
    if state == 'gauntlet_grab':
        return state, 0
    if state == 'gauntlet_lift':
        return 'gauntlet_grab', 1+min(2, int(elapsed/s.GAUNTLET_LIFT_TIME*3))
    if state == 'gauntlet_hold' or (state == 'gauntlet_jump' and vy > 0):
        return 'gauntlet_grab', 3
    group = state.removesuffix('_end')
    if group == 'gauntlet_jump':
        group = 'gauntlet_down'
    if state.endswith('_end'):
        return group, 2 if elapsed < s.GAUNTLET_FINISH_RECOVERY*.6 else 3
    return group, min(1, int(elapsed/s.GAUNTLET_FINISH_WINDUP*2))


@dataclass(frozen=True)
class Character:
    name: str
    max_shield: int
    max_stamina: int
    speed: float
    frames: tuple
    dash_frames: tuple
    idle_frame: tuple
    action_frames: tuple
    combat_frames: tuple
    air_combat_frames: tuple
    skills: tuple
    skill_frames: dict

    def sprite(self, animation, index=0):
        if animation == 'idle':
            return 'idle', self.idle_frame, REFERENCE_HEIGHT
        if animation == 'walk':
            return 'walk', self.frames[index], REFERENCE_HEIGHT
        indices = {'dash': (8, 9, 10, 11), 'jump': (0, 1, 2),
                   'fall': (2,), 'fast_fall': (6,), 'wall': (4, 5),
                   'wall_jump': (7,), 'land': (3,)}
        return 'actions', self.action_frames[indices[animation][index]], REFERENCE_HEIGHT

    def combat_sprite(self, index):
        return 'combat', self.combat_frames[index], REFERENCE_HEIGHT

    def parry_frame(self, elapsed, success=False):
        # Existing combat sheets: 0 weapon-ready, 3 recover, 4 block impact,
        # 5 weapon return. Never show the impact flash on an unsuccessful guard.
        if success:
            return 4 if elapsed < .12 else 5
        return 0 if elapsed < s.PARRY_WINDOW else 3

    def air_combat_sprite(self, index):
        return 'air_combat', self.air_combat_frames[index], REFERENCE_HEIGHT

    def air_combat_anchor(self, index):
        """Body/ground anchor in local bottom-left sprite pixels."""
        return BODY_ANCHOR

    def content_bounds(self, frame):
        atlas = ATLAS_MANIFEST[self.name]
        key = next(key for key, value in atlas['frames'].items() if tuple(value) == frame)
        return atlas['content_bounds'][key]

    def skill_sprite(self, skill, index):
        frames = self.skill_frames[skill]
        return 'skill', frames[index], REFERENCE_HEIGHT


def character(name, max_shield, max_stamina, speed, skills):
    walk = atlas_frames(name, 'walk')
    actions = atlas_frames(name, 'actions')
    combat = atlas_frames(name, 'combat')
    idle = atlas_frame(name, 'idle', 0)
    frames = ATLAS_MANIFEST[name]['frames']
    air = atlas_frames(name, 'air_combat') if 'air_combat.0' in frames else ()
    skills_frames = {key[6:-2]: atlas_frames(name, key[:-2]) for key in frames
                     if key.startswith('skill.') and key.endswith('.0')}
    return Character(name, max_shield, max_stamina, speed, walk, actions[8:12], idle, actions, combat,
                     air, skills, skills_frames)


CHARACTERS = tuple(character(*values) for values in (
    ('dummy', 100, 3, 300, (None, None, None)),
    ('chain', 75, 3, 360, ('chain_rise', 'chain_wall', 'chain_dash')),
    ('tail', 50, 4, 430, ('grapple', None, None)),
    ('gauntlet', 125, 2, 330, ('gauntlet_grab', 'gauntlet_knee', 'gauntlet_heavy')),
    ('shock', 80, 4, 400, (None, None, None)),
    ('shadow', 65, 4, 410, (None, None, None)),
))
