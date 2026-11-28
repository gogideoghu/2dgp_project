"""Exercise every player pose with the real pico2d renderer, then release it."""
import ctypes
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pico2d as p
from pico2d import pico2d as canvas
from characters import CHARACTERS, GROUND_SWINGS
from vessel_skills import SKILLS
from combat import Combat, Enemy
from player import Player
from display import game_canvas
import settings as s


def capture(draw):
    """Read back a fixed region around the test actor from the SDL renderer."""
    p.SDL_SetRenderDrawColor(canvas.renderer, 0, 0, 0, 255)
    p.SDL_RenderClear(canvas.renderer)
    draw()
    area = p.SDL_Rect(s.WIDTH//2-220, s.HEIGHT-345, 440, 340)
    pixels = (ctypes.c_ubyte * (area.w*area.h*4))()
    if p.SDL_RenderReadPixels(canvas.renderer, area, p.SDL_PIXELFORMAT_RGBA32, pixels, area.w*4) < 0:
        raise RuntimeError(p.SDL_GetError())
    rgba = bytes(pixels)
    if not any(rgba[::4]):
        raise AssertionError('The pose rendered an empty silhouette')
    return rgba


def contact_edge(rgba, facing):
    red = rgba[::4]
    columns = (x for x in range(440) if any(red[x::440]))
    return max(columns) if facing > 0 else min(columns)


def main():
    with game_canvas(windowed=True):
        player = Player()
        count = 0
        for character in CHARACTERS:
            player.equip_character(character)
            for facing in (-1, 1):
                player.facing = player.dash_direction = player.wall_side = facing
                for state, frames in (('idle', 1), ('walk', 6), ('jump', 3),
                                      ('dash', 4), ('wall', 1), ('wall_jump', 1),
                                      ('fall', 1), ('fast_fall', 1), ('land', 1)):
                    for index in range(frames):
                        player.animation, player.frame_index = state, index
                        player.animation_time = index / s.WALK_FPS
                        capture(player.draw)
                        count += 1
                states = ['attack', 'hurt', 'dead', 'grabbed', 'parry', 'parry_success']
                states.extend(skill for skill in character.skills if skill in SKILLS)
                states.extend(state for state in GROUND_SWINGS.get(character.name, ()) if state != 'attack')
                if character.name == 'chain':
                    states.extend((*character.skills, 'slam', 'slam_recovery'))
                    states.extend(('windup', 'warn_chain_rise', 'warn_chain_wall', 'warn_chain_dash', 'warn_slam', 'stunned'))
                elif character.name == 'tail':
                    states.extend(('grapple_cast', 'grapple_pull'))
                elif character.name == 'gauntlet':
                    states.extend(('gauntlet_offhand', 'gauntlet_knee', 'gauntlet_heavy',
                                   'gauntlet_heavy_recovery', 'gauntlet_grab', 'gauntlet_lift',
                                   'gauntlet_hold', 'gauntlet_jump', 'gauntlet_jump_end', 'gauntlet_down', 'gauntlet_down_end',
                                   'gauntlet_forward', 'gauntlet_forward_end', 'gauntlet_back', 'gauntlet_back_end'))
                for state in states:
                    for grounded in ((True, False) if state == 'attack' else (False,)):
                        player.is_grounded = grounded
                        for elapsed in (0, .05, .10, .15, .20, .30, 1):
                            capture(lambda: player.draw(combat_state=state, combat_elapsed=elapsed, combat_facing=facing))
                            count += 1
                for state in ('idle', 'wall'):
                    player.animation, player.frame_index = state, 0
                    player.animation_time = 0
                    first = capture(player.draw)
                    player.animation_time = .42
                    second = capture(player.draw)
                    assert first != second, (character.name, state, facing)
                    if state == 'wall':
                        assert abs(contact_edge(first, facing) - contact_edge(second, facing)) <= 1, (character.name, facing)
                corpse = lambda t: capture(lambda: player.draw(combat_state='dead', combat_elapsed=t))
                assert corpse(.5) == corpse(2), (character.name, 'dead', facing)
        combat = Combat(player)
        for name, skill in SKILLS.items():
            combat.state = name
            for facing in (-1, 1):
                combat.attack_facing = facing
                samples = set()
                for frame in range(6):
                    combat.elapsed = skill.duration*(frame+.1)/6
                    samples.add(capture(lambda: combat.draw_vessel_skills(0, 0)))
                    count += 1
                assert len(samples) >= 5, (name, facing, 'effect animation')
        combat.state = 'idle'
        wave_samples = []
        for facing in (-1, 1):
            combat.waves = [[s.WIDTH/2, 150, facing, .5, set()]]
            rgba = capture(lambda: combat.draw_vessel_skills(0, 0))
            assert any(b > r+40 and b > 100 for r, b in zip(rgba[::4], rgba[2::4])), 'blue blade wave'
            wave_samples.append(rgba)
            count += 1
        assert wave_samples[0] != wave_samples[1], 'blade wave facing'
        for kind in ('melee', 'ranged'):
            enemy = Enemy(s.WIDTH/2, kind)
            for facing in (-1, 1):
                enemy.facing = facing
                for state in ('idle','chase','windup','attack','recover','hurt','stunned','grabbed','dead'):
                    enemy.state = state
                    for elapsed in (0, .06, .36):
                        enemy.animation_time = elapsed
                        capture(lambda: enemy.draw_sprite(0, 0))
                        count += 1
        print(f'Checked {count} nonempty state/direction samples, breathing, wall contact poses and settled deaths')


if __name__ == '__main__':
    main()
