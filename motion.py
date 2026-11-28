"""Keyframed body and weapon tracks, sampled on the gameplay state's clock.

Translations are percentages of standing height. Arc is the rotation of the
weapon side about the shoulder, in degrees in right-facing character space.
"""
from dataclasses import dataclass
from typing import NamedTuple

import settings as s
from vessel_skills import SKILLS


class Pose(NamedTuple):
    hip: float = 0
    rise: float = 0
    lean: float = 0
    reach: float = 0
    arc: float = 0


REST = Pose()
# Source drawings already contain the stride and lunge. Keep fore/aft
# displacement subtle while retaining more of the authored weapon arc.
LAYER_STRENGTH = Pose(hip=.45, rise=.75, lean=.45, reach=.55, arc=.60)


@dataclass(frozen=True)
class Track:
    seconds: float
    keys: tuple
    loop: bool = False

    def at(self, elapsed):
        t = max(0., elapsed) / self.seconds
        t = t % 1. if self.loop else min(1., t)
        previous, a = self.keys[0]
        for end, b in self.keys[1:]:
            if t <= end:
                f = (t - previous) / (end - previous)
                f *= f * (3 - 2*f)
                return Pose(*(v + (w-v)*f for v, w in zip(a, b)))
            previous, a = end, b
        return a


def track(seconds, *keys, loop=False):
    return Track(seconds, tuple((t, Pose(*values)) for t, values in keys), loop)


# Each contact and recoil is timed on the action clock. Walk has two different
# weight transfers per six drawings, with the weapon countering the shoulders.
TRACKS = {
    'idle': track(1.9, (0, REST), (.43, (-.5, 0, -.9, -.7, 0)),
                  (.70, (.2, 0, .3, .7, 0)), (1, REST), loop=True),
    'walk': track(6/s.WALK_FPS, (0, (-2,-2,3,2,-4)), (.17, (1,1,1,-2,4)),
                  (.33, (2,2,-2,-3,6)), (.5, (2,-2,1,-2,3)),
                  (.70, (-1,1,3,2,-4)), (.84, (-2,2,1,3,-6)), (1, (-2,-2,3,2,-4)), loop=True),
    'dash': track(s.DASH_DURATION, (0, (-3,-6,1,-4,10)), (.24, (5,-4,11,5,-12)),
                  (.7, (3,-2,8,4,-8)), (1, (0,-1,3,0,-3))),
    'jump': track(.35, (0, (-2,-5,4,-2,-5)), (.25, (1,4,-4,1,9)),
                  (.72, (0,1,-2,-1,6)), (1, (-1,0,1,1,3))),
    'fall': track(.42, (0, (-1,1,-3,-2,8)), (.48, (1,0,2,2,1)), (1, (1,-2,4,3,-5))),
    'fast_fall': track(.20, (0, (0,2,-4,-3,12)), (.45, (1,-4,6,2,-10)), (1, (2,-5,7,3,-13))),
    'wall': track(.84, (0, (0,-1,1,0,0)), (.5, (-2,-3,-2,0,0)), (1, (0,-1,1,0,0)), loop=True),
    'wall_jump': track(s.WALL_JUMP_RELEASE, (0, (-4,-4,-6,-4,10)), (.35, (3,3,7,4,-9)), (1, (1,1,2,1,-3))),
    'land': track(s.LANDING_POSE_TIME, (0, (1,0,1,0,0)), (.32, (2,0,8,2,0)), (1, REST)),
    'hurt': track(.18, (0, (0,-1,-3,0,4)), (.22, (-5,-5,-12,-5,18)), (.64, (-2,-3,-7,-4,8)), (1, REST)),
    'grabbed': track(.78, (0, (-1,-2,-3,-2,4)), (.38, (1,1,3,2,-5)), (1, (-1,-2,-3,-2,4)), loop=True),
    'parry': track(s.PARRY_WINDOW+s.PARRY_RECOVERY, (0, (0,-1,0,1,3)), (.10, (-2,-4,-4,4,16)),
                   (.40, (-2,-3,-3,4,14)), (.64, (0,-1,1,1,4)), (1, REST)),
    'parry_success': track(.24, (0, (0,-3,-3,4,14)), (.20, (-4,-6,-9,-2,20)), (.52, (2,-1,6,4,-6)), (1, REST)),
    'dead': track(.46, (0, (0,1,-2,1,7)), (.26, (-2,-6,-9,-4,17)),
                  (.58, (-3,-9,-11,-3,6)), (.74, (1,-3,4,1,-6)), (1, REST)),
}


def strike(load, contact, finish):
    # A normal strike first reaches its target when the .10s windup expires.
    return track(s.ATTACK_ANIMATION_DURATION, (0, REST), (.24, load),
                 (s.BASIC_ATTACK_WINDUP/s.ATTACK_ANIMATION_DURATION, contact), (.72, finish), (1, REST))


TRACKS.update({
    'sword_down': strike((-3,-3,-7,-3,22), (3,-6,9,5,-20), (3,-4,6,7,-13)),
    'sword_thrust': strike((-5,-4,-7,-8,3), (5,-2,10,13,1), (3,-3,8,9,-2)),
    'sword_up': strike((-3,-7,2,-2,-23), (3,3,6,6,24), (1,2,0,4,21)),
    'mace_sweep': strike((-5,-5,-9,-4,18), (4,-4,11,9,-17), (3,-6,8,6,-22)),
    'mace_shove': strike((-5,-4,-7,-8,-5), (6,-3,11,12,2), (3,-4,7,8,-4)),
    'mace_rise': strike((-3,-6,1,-4,-19), (3,3,7,6,20), (0,2,-3,3,16)),
    'whip_lash': strike((-3,1,-6,-4,18), (3,-3,7,10,-12), (1,-1,3,8,-16)),
    'whip_return': strike((2,-2,4,3,-17), (-2,2,-6,-3,21), (-2,0,-3,1,14)),
    'whip_snap': strike((-4,-4,-7,-6,-8), (4,1,10,12,9), (1,0,1,4,-4)),
    'gauntlet_jab': strike((-4,-5,-7,-6,4), (5,-3,11,12,-5), (3,-3,5,8,-4)),
    'gauntlet_offhand': strike((-2,-6,-4,-5,-11), (4,1,8,9,16), (1,1,3,6,12)),
    'spear_point': strike((-4,-2,-6,-7,4), (5,-2,9,12,0), (2,-1,5,6,-3)),
    'spear_lunge': strike((-5,-6,-6,-8,8), (7,-5,12,14,-9), (4,-4,7,8,-6)),
    'spear_lift': strike((-2,-5,1,-4,-17), (3,2,6,7,16), (0,2,-2,4,12)),
    'blade_cut': strike((-3,-3,-7,-4,17), (3,-3,9,7,-19), (1,-2,6,5,-11)),
    'blade_return': strike((3,-4,5,2,-22), (-2,2,-6,3,22), (-1,1,-4,1,14)),
    'blade_cross': strike((-4,0,-6,-3,13), (4,-4,7,9,-21), (1,1,-3,4,16)),
    'whip_air': strike((-3,-4,-6,-3,-14), (2,3,7,9,22), (-1,-1,-4,3,-12)),
    'blade_air': strike((-3,2,-7,-1,20), (3,-4,8,6,-23), (1,1,-2,2,12)),
    'sword_air': strike((-2,3,-6,-3,20), (2,-4,8,5,-24), (0,-2,3,4,-15)),
    'gauntlet_air': strike((-3,2,-5,-5,8), (3,-3,9,9,-12), (1,-2,4,5,-7)),
    'spear_air': strike((-3,2,-4,-6,14), (3,-3,8,10,-17), (1,-1,4,5,-12)),
    'chain_rise': track(s.CHAIN_RISE_DURATION, (0, (-3,-6,3,-3,-21)), (.32, (4,3,8,8,25)), (1, (0,1,-3,0,8))),
    'chain_dash': track(s.CHAIN_DASH_DURATION, (0, (-3,-6,-4,-4,8)), (.22, (5,-3,10,10,-8)), (1, (3,-4,7,7,-4))),
    'chain_wall': track(s.CHAIN_WALL_CAST_DURATION, (0, (-3,1,-8,-4,22)), (.45, (4,-8,10,7,-25)), (1, (1,-3,3,2,-7))),
    'slam': track(.25, (0, (-2,2,-6,-4,16)), (.48, (2,-3,8,6,-18)), (1, (2,-5,9,5,-22))),
    'slam_recovery': track(s.CHAIN_SLAM_RECOVERY, (0, (2,-7,8,4,-18)), (.20, (3,-9,9,2,-13)),
                           (.56, (-1,-3,-1,-3,5)), (1, REST)),
    'grapple_cast': track(.23, (0, (-3,-3,-5,-6,10)), (.40, (4,-1,7,9,-7)), (1, (1,-2,2,4,0))),
    'grapple_pull': track(.36, (0, (-3,-3,-4,1,2)), (.55, (1,1,3,0,-4)), (1, (-3,-3,-4,1,2)), loop=True),
    'gauntlet_knee': track(s.GAUNTLET_KNEE_WINDUP+s.GAUNTLET_KNEE_ACTIVE+s.GAUNTLET_KNEE_RECOVERY,
                           (0, (-3,-5,-3,-3,7)), (.25, (6,4,10,6,-10)), (.55, (4,1,7,3,-7)), (1, REST)),
    'gauntlet_heavy': track(s.GAUNTLET_HEAVY_WINDUP, (0, REST), (.60, (-5,-7,-9,-7,12)),
                            (.85, (-5,-8,-10,-8,14)), (1, (6,-3,11,12,-7))),
    'gauntlet_heavy_recovery': track(s.GAUNTLET_HEAVY_RECOVERY, (0, (6,-3,11,12,-7)), (.3, (3,-5,6,7,-12)), (1, REST)),
    'gauntlet_grab': track(s.GAUNTLET_GRAB_WINDUP, (0, (-2,-4,-4,-4,4)), (1, (4,-2,8,9,1))),
    'gauntlet_lift': track(s.GAUNTLET_LIFT_TIME, (0, (3,-6,6,4,-12)), (.7, (-2,3,-4,1,15)), (1, (0,1,-2,0,6))),
    'gauntlet_hold': track(.85, (0, (0,0,-2,0,4)), (.45, (-1,-2,-4,0,6)), (1, (0,0,-2,0,4)), loop=True),
    'gauntlet_jump': track(.38, (0, (0,-5,-4,-3,6)), (.3, (1,3,3,1,10)), (1, (3,-4,8,4,-15))),
    'gauntlet_down': track(s.GAUNTLET_FINISH_WINDUP, (0, (-2,3,-6,0,14)), (1, (4,-7,9,4,-22))),
    'gauntlet_forward': track(s.GAUNTLET_FINISH_WINDUP, (0, (-4,-4,-8,-3,9)), (1, (5,1,10,9,14))),
    'gauntlet_back': track(s.GAUNTLET_FINISH_WINDUP, (0, (3,-5,7,2,-8)), (.5, (-2,3,-5,-2,18)), (1, (-5,-4,-12,-7,27))),
})
# Peak poses give each skill a distinct silhouette at its contact or release.
for name, peak, at in (
    ('blade_wave', (4,-3,9,13,-6), .32),
    ('rising_slash', (-3,-5,-4,4,18), .23),
    ('spinning_advance', (6,-4,10,9,-22), .47),
    ('wire_spin', (3,4,5,11,26), .40),
    ('piercing_dash', (6,-5,12,14,-7), .28),
    ('shadow_cloak', (-3,-7,-6,-5,8), .58),
    ('shadow_step', (5,-6,11,-4,13), .46),
    ('execution_cut', (5,-4,9,12,-28), .60),
    ('charge_orb', (2,2,5,11,-8), .36),
    ('lightning_run', (6,-3,12,4,-14), .30),
    ('overload', (0,5,-4,8,18), .64),
):
    TRACKS[name] = track(SKILLS[name].duration, (0, REST), (at*.6, (-2,-3,-4,-3,5)),
                         (at, peak), (1, REST))

for name in ('down', 'jump', 'forward', 'back'):
    end = TRACKS['gauntlet_' + name].keys[-1][1]
    TRACKS['gauntlet_' + name + '_end'] = track(s.GAUNTLET_FINISH_RECOVERY, (0, end), (.25, end), (1, REST))

TRACKS.update({
    'chase': track(.40, (0, (-2,-3,4,1,-4)), (.25, (1,2,-1,-3,6)),
                   (.5, (2,-3,2,-1,3)), (.75, (-1,1,4,3,-6)), (1, (-2,-3,4,1,-4)), loop=True),
    'windup': track(.65, (0, REST), (.6, (-3,-4,-6,-4,10)), (1, (-4,-5,-8,-6,16))),
    'warning': track(s.CHAIN_BOSS_WARNING, (0, REST), (.55, (-3,-4,-5,-3,8)), (1, (-4,-5,-7,-4,12))),
    'aim': track(.65, (0, (-2,-2,-3,-2,-6)), (.7, (0,-3,3,2,2)), (1, REST)),
    'melee_strike': track(.12, (0, (1,-4,3,3,10)), (.38, (5,-5,10,8,-16)), (1, (2,-3,5,4,-8))),
    'fire': track(.12, (0, REST), (.28, (-4,-2,-7,-6,7)), (1, (-1,-1,-3,-1,3))),
    'recover': track(.55, (0, (2,-4,4,3,-6)), (.44, (-1,-2,-3,-2,5)), (1, REST)),
    'stunned': track(.52, (0, (-2,-3,-5,-2,7)), (.52, (1,-2,2,1,-4)), (1, (-2,-3,-5,-2,7)), loop=True),
})

# Resting tempo, weight transfer, shoulder lead and weapon follow-through.
STYLES = {
    'dummy': (1.00, 1.00, 1.00, 1.00), 'chain': (.79, 1.15, .90, 1.12),
    'tail': (1.14, .85, 1.10, 1.25), 'gauntlet': (.85, 1.20, 1.12, .79),
    'shock': (1.07, .88, 1.04, .87), 'shadow': (.94, .75, 1.20, 1.17),
    'melee': (.87, 1.05, 1.04, 1.02), 'ranged': (.94, .82, .91, .78),
}
BASIC = dict(dummy='sword_down', chain='mace_sweep', tail='whip_lash',
             gauntlet='gauntlet_jab', shock='spear_point', shadow='blade_cut')
AIR = dict(dummy='sword_air', chain='mace_sweep', tail='whip_air',
           gauntlet='gauntlet_air', shock='spear_air', shadow='blade_air')


def action_track(name, action, grounded=True):
    if action.startswith('warn_'):
        action = 'warning'
    elif name in ('melee', 'ranged'):
        if action == 'attack':
            action = 'fire' if name == 'ranged' else 'melee_strike'
        elif action == 'windup' and name == 'ranged':
            action = 'aim'
    elif action == 'attack':
        action = (BASIC if grounded else AIR)[name]
    return TRACKS[action]


def sample(name, action, elapsed, grounded=True):
    tempo, weight, shoulder, weapon = STYLES[name]
    motion = action_track(name, action, grounded)
    # Walk is already synchronized to the planted foot in the source drawings.
    beat = elapsed * tempo if motion.loop and action not in ('walk', 'chase') else elapsed
    hip, rise, lean, reach, arc = motion.at(beat)
    return Pose(hip * weight * LAYER_STRENGTH.hip,
                rise * weight * LAYER_STRENGTH.rise,
                lean * shoulder * LAYER_STRENGTH.lean,
                reach * weapon * LAYER_STRENGTH.reach,
                arc * weapon * LAYER_STRENGTH.arc)
