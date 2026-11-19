import pico2d as p
import settings as s
from player import Player
from combat import Combat, Enemy
from inventory import Inventory
from world import World, SPAWN_X
from controls import handle_character_event
from boss import GauntletBoss


def setup_map(player, combat, world, gauntlet_boss=False):
    combat.clear_gauntlet_control()
    player.world = world
    player.x = SPAWN_X
    combat.enemies = [Enemy(x, kind) for x, kind in
                      ((1050, 'melee'), (1670, 'melee'), (2160, 'melee'),
                       (2390, 'ranged'), (2870, 'ranged'), (3440, 'melee'))]
    if gauntlet_boss:
        combat.enemies.append(GauntletBoss(world, SPAWN_X+300, s.GROUND_Y))
    world.follow(player)


def handle_events(player, combat, inventory, gauntlet_boss=False):
    running = True
    for event in p.get_events():
        if event.type == p.SDL_QUIT:
            running = False
            continue
        if inventory.handle_event(event, player, combat):
            continue
        if event.type == p.SDL_QUIT or (event.type == p.SDL_KEYDOWN and event.key == p.SDLK_ESCAPE):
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
    p.clear_canvas()
    p.draw_rectangle(0, 0, s.WIDTH - 1, s.HEIGHT - 1, *s.BACKGROUND_COLOR, filled=True)
    camera_x = camera_y = 0
    if player.world:
        player.world.follow(player)
        player.world.draw()
        camera_x = player.world.camera_x
        camera_y = player.world.camera_y
    else:
        p.draw_rectangle(0, 0, s.WIDTH - 1, s.GROUND_Y, *s.GROUND_COLOR, filled=True)
    player.draw(camera_x, camera_y, combat.animation_state, combat.animation_elapsed, combat.attack_facing)
    combat.draw(font, camera_x, camera_y)
    inventory.draw(player, combat, font)
    p.update_canvas()


def main(smoke_test=False, gauntlet_boss=False):
    p.open_canvas(s.WIDTH, s.HEIGHT)
    try:
        player = Player()
        combat = Combat(player)
        setup_map(player, combat, World(), gauntlet_boss)
        inventory = Inventory()
        font = p.load_font('C:/Windows/Fonts/consola.ttf', 18)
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
    finally:
        p.close_canvas()


if __name__ == '__main__':
    import sys
    main('--smoke-test' in sys.argv, '--gauntlet-boss' in sys.argv)
