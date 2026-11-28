"""Development test map with all six characters."""
import pico2d as p
import settings as s
from player import Player
from combat import Combat, Enemy
from inventory import Inventory
from world import World, SPAWN_X
from controls import handle_character_event
from boss import GauntletBoss
from display import DisplayFont, game_canvas, game_events, draw_scene


def setup_map(player, combat, world, gauntlet_boss=False):
    combat.clear_gauntlet_control()
    player.world = world
    world.install_skill_objects()
    player.x = SPAWN_X
    combat.enemies = [Enemy(x, kind) for x, kind in
                      ((1050, 'melee'), (1670, 'melee'), (2160, 'melee'),
                       (2390, 'ranged'), (2870, 'ranged'), (3440, 'melee'))]
    if gauntlet_boss:
        combat.enemies.append(GauntletBoss(world, SPAWN_X+300, s.GROUND_Y))
    world.follow(player)


def handle_events(player, combat, inventory, gauntlet_boss=False):
    running = True
    for event in game_events():
        if event.type == p.SDL_QUIT:
            running = False
            continue
        if inventory.handle_event(event, player, combat):
            continue
        if event.type == p.SDL_KEYDOWN and event.key == p.SDLK_ESCAPE:
            running = False
        if event.type == p.SDL_KEYDOWN and event.key == p.SDLK_r:
            combat.clear_gauntlet_control()
            combat.cancel_chain_skills(clear_walls=True)
            world = player.world
            player.__init__()
            combat.__init__(player)
            if world:
                setup_map(player, combat, world, gauntlet_boss)
        handle_character_event(event, player, combat)
    return running


def draw(player, combat, font, inventory):
    draw_scene(player, combat, font)
    inventory.draw(player, combat, font)
    p.update_canvas()


def main(smoke_test=False, gauntlet_boss=False, windowed=False):
    with game_canvas(windowed), DisplayFont('C:/Windows/Fonts/malgun.ttf', 18) as font:
        player = Player()
        combat = Combat(player)
        setup_map(player, combat, World(), gauntlet_boss)
        inventory = Inventory()
        previous = p.get_time()
        accumulator = 0.0
        frames = 0
        while handle_events(player, combat, inventory, gauntlet_boss):
            now = p.get_time()
            dt, previous = now - previous, now
            if inventory.is_open:
                accumulator = 0.0
            else:
                accumulator += min(dt, .25)
            while accumulator >= 1 / 120:
                combat.update(1 / 120)
                accumulator -= 1 / 120
            draw(player, combat, font, inventory)
            p.delay(0.001)
            frames += 1
            if smoke_test and frames >= 5:
                break


if __name__ == '__main__':
    import sys
    main(smoke_test='--smoke-test' in sys.argv, gauntlet_boss='--gauntlet-boss' in sys.argv,
         windowed='--windowed' in sys.argv)
