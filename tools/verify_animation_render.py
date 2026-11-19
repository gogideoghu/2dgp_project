"""Exercise every player pose with the real pico2d renderer, then release it."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pico2d as p
from characters import CHARACTERS
from player import Player


def main():
    p.open_canvas(1280, 720)
    try:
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
                        p.clear_canvas()
                        player.draw()
                        p.update_canvas()
                        count += 1
                states = ('attack', 'hurt', 'dead', 'slam', 'slam_recovery', 'grapple_cast', 'grapple_pull')
                if character.name == 'chain':
                    states += character.skills
                for state in states:
                    for elapsed in (0, .10, .20, .30, 1):
                        player.is_grounded = state not in ('attack', 'slam', 'grapple_pull')
                        p.clear_canvas()
                        player.draw(combat_state=state, combat_elapsed=elapsed, combat_facing=facing)
                        p.update_canvas()
                        count += 1
        print(f'Rendered {count} state/direction samples successfully')
    finally:
        p.close_canvas()


if __name__ == '__main__':
    main()
