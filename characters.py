"""Character definitions and packed-atlas frame lookup."""
from dataclasses import dataclass
import json
import settings as s
from vessel_skills import SKILLS

FRAME_SIZE = 512
REFERENCE_HEIGHT = 128
BODY_ANCHOR = (256, 128)
DUMMY_SWINGS = ('sword_down', 'sword_thrust', 'sword_up')
GROUND_SWINGS = {
    'dummy': DUMMY_SWINGS,
    'chain': ('attack', 'mace_shove', 'mace_rise'),
    'tail': ('attack', 'whip_return', 'whip_snap'),
    'shock': ('attack', 'spear_lunge', 'spear_lift'),
    'shadow': ('attack', 'blade_return', 'blade_cross'),
}
# Named source drawings for the additional ground attacks. CHAIN's shove
# comes directly from the supplied reverse-grip sequence.
SWING_DRAWINGS = {
    'mace_shove': ('mace_shove', (0, 1, 2)), 'mace_rise': ('combat', (3, 1, 2)),
    'whip_return': ('combat', (5, 1, 0)), 'whip_snap': ('combat', (3, 0, 2)),
    'spear_lunge': ('combat', (3, 0, 2)), 'spear_lift': ('combat', (5, 1, 0)),
    'blade_return': ('combat', (3, 0, 1)), 'blade_cross': ('combat', (5, 1, 2)),
}
CHAIN_POSE_DURATIONS = {
    'chain_rise': s.CHAIN_RISE_DURATION,
    'chain_wall': s.CHAIN_WALL_CAST_DURATION,
    'chain_dash': s.CHAIN_DASH_DURATION,
}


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


def strike_frame(elapsed):
    if elapsed >= s.BASIC_ATTACK_WINDUP:
        return 2
    return int(elapsed >= .55 * s.BASIC_ATTACK_WINDUP)


def gauntlet_pose(state, elapsed, vy):
    """Visual timing only. Each tuple selects a strip and a pose in that strip."""
    if state == 'gauntlet_offhand':
        return state, strike_frame(elapsed)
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
    frame_heights: dict
    bounds_by_frame: dict

    def pose(self, sheet, frame):
        """Keep world size constant across different packed pixel densities."""
        return sheet, frame, self.frame_heights[frame]

    def sprite(self, animation, index=0):
        if animation == 'idle':
            return self.pose('idle', self.idle_frame)
        if animation == 'walk':
            return self.pose('walk', self.frames[index])
        indices = {'dash': (8, 9, 10, 11), 'jump': (0, 1, 2),
                   'fall': (2,), 'fast_fall': (6,), 'wall': (4, 5),
                   'wall_jump': (7,), 'land': (3,)}
        return self.pose('actions', self.action_frames[indices[animation][index]])

    def combat_sprite(self, index):
        return self.pose('combat', self.combat_frames[index])

    def combat_pose(self, state, elapsed, grounded, vy):
        """Select the action overlay. None lets movement supply the pose."""
        elapsed = max(0.0, elapsed)
        if state in SKILLS:
            skill = SKILLS[state]
            # Put the impact drawing on the same tick as the hit.
            if skill.impact and elapsed < skill.impact:
                index = min(1, int(2 * elapsed / skill.impact))
            else:
                phase = (elapsed-skill.impact)/(skill.duration-skill.impact)
                index = min(3, 2+int(2*phase)) if skill.impact else min(3, int(4*phase))
            if state == 'rising_slash':
                return self.skill_sprite('sword_up', (0, 1, 2, 2)[index])
            return self.combat_sprite(skill.poses[index])
        if self.name == 'dummy' and state in DUMMY_SWINGS:
            return self.skill_sprite(state, strike_frame(elapsed))
        if state != 'attack' and state in GROUND_SWINGS.get(self.name, ()):
            group, frames = SWING_DRAWINGS[state]
            index = frames[strike_frame(elapsed)]
            return self.combat_sprite(index) if group == 'combat' else self.skill_sprite(group, index)
        if self.name == 'gauntlet' and state.startswith('gauntlet_'):
            group, index = gauntlet_pose(state, elapsed, vy)
            return self.combat_sprite(index) if group == 'combat' else self.skill_sprite(group, index)
        if state in CHAIN_POSE_DURATIONS and state in self.skill_frames:
            count = len(self.skill_frames[state])
            index = min(count - 1, int(elapsed * count / CHAIN_POSE_DURATIONS[state]))
            return self.skill_sprite(state, index)
        if self.name == 'chain' and state == 'slam':
            return self.air_combat_sprite(min(2, int(elapsed * 12)))
        if self.name == 'chain' and state == 'slam_recovery':
            return self.air_combat_sprite(3 + min(2, int(elapsed / s.CHAIN_SLAM_RECOVERY * 3)))
        if self.name == 'tail' and state in ('grapple_cast', 'grapple_pull'):
            index = 3 if state == 'grapple_pull' else min(2, int(elapsed * 15))
            return self.skill_sprite('grapple', index)
        if state == 'attack':
            progress = elapsed / s.ATTACK_ANIMATION_DURATION
            if not grounded and self.name in ('tail', 'shadow'):
                count = 5 if self.name == 'tail' else 3
                return self.air_combat_sprite(min(count - 1, int(progress * count)))
            return self.combat_sprite(strike_frame(elapsed))
        if state == 'hurt':
            return self.combat_sprite(6 + min(2, int(elapsed / .06)))
        if state in ('grabbed', 'stunned'):
            return self.combat_sprite(8)
        if self.name == 'chain' and state == 'windup':
            return self.air_combat_sprite(0)
        if self.name == 'chain' and state.startswith('warn_'):
            return self.combat_pose(state[5:], 0, grounded, vy)
        if state in ('parry', 'parry_success'):
            return self.combat_sprite(self.parry_frame(elapsed, state == 'parry_success'))
        if state == 'dead':
            return self.combat_sprite(9 + min(2, int(elapsed / .15)))
        return None

    def parry_frame(self, elapsed, success=False):
        # Existing combat sheets: 0 weapon-ready, 3 recover, 4 block impact,
        # 5 weapon return. Never show the impact flash on an unsuccessful guard.
        if success:
            return 4 if elapsed < .12 else 5
        return 0 if elapsed < s.PARRY_WINDOW else 3

    def air_combat_sprite(self, index):
        return self.pose('air_combat', self.air_combat_frames[index])

    def air_combat_anchor(self, index):
        """Body/ground anchor in local bottom-left sprite pixels."""
        return BODY_ANCHOR

    def content_bounds(self, frame):
        return self.bounds_by_frame[frame]

    def skill_sprite(self, skill, index):
        frames = self.skill_frames[skill]
        return self.pose('skill', frames[index])


def character(name, max_shield, max_stamina, speed, skills):
    walk = atlas_frames(name, 'walk')
    actions = atlas_frames(name, 'actions')
    combat = atlas_frames(name, 'combat')
    idle = atlas_frame(name, 'idle', 0)
    frames = ATLAS_MANIFEST[name]['frames']
    air = atlas_frames(name, 'air_combat') if 'air_combat.0' in frames else ()
    skills_frames = {key[6:-2]: atlas_frames(name, key[:-2]) for key in frames
                     if key.startswith('skill.') and key.endswith('.0')}
    # Older uniform atlases stored all poses at the same reference height.
    references = ATLAS_MANIFEST[name].get('frame_reference_heights')
    heights = {tuple(frame): references[key] if references is not None else REFERENCE_HEIGHT
               for key, frame in frames.items()}
    return Character(name, max_shield, max_stamina, speed, walk, actions[8:12], idle, actions, combat,
                     air, skills, skills_frames, heights,
                     {tuple(frame): tuple(ATLAS_MANIFEST[name]['content_bounds'][key]) for key, frame in frames.items()})


CHARACTERS = tuple(character(*values) for values in (
    ('dummy', 100, 3, 300, ('blade_wave', 'rising_slash', 'spinning_advance')),
    ('chain', 75, 3, 360, ('chain_rise', 'chain_wall', 'chain_dash')),
    ('tail', 50, 4, 430, ('grapple', 'wire_spin', 'piercing_dash')),
    ('gauntlet', 125, 2, 330, ('gauntlet_grab', 'gauntlet_knee', 'gauntlet_heavy')),
    ('shock', 80, 4, 400, ('charge_orb', 'lightning_run', 'overload')),
    ('shadow', 65, 4, 410, ('shadow_cloak', 'shadow_step', 'execution_cut')),
))
