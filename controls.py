"""Shared character input for every level; physics and combat stay independent."""
import pico2d as p
import settings as s

SKILL_KEYS = {p.SDLK_i: 0, p.SDLK_j: 1, p.SDLK_k: 2}
GRAB_DIRECTIONS = {
    p.SDLK_w: 'jump', p.SDLK_UP: 'jump', p.SDLK_s: 'down', p.SDLK_DOWN: 'down',
    p.SDLK_a: -1, p.SDLK_LEFT: -1, p.SDLK_d: 1, p.SDLK_RIGHT: 1,
}


def handle_combat(event, combat):
    player = combat.player
    if event.type != p.SDL_KEYDOWN or event.key in player.keys:
        return
    if combat.grabbed_by or combat.throw_velocity is not None:
        return
    if combat.grab_target and event.key in GRAB_DIRECTIONS:
        direction = GRAB_DIRECTIONS[event.key]
        if isinstance(direction, int):
            direction = 'forward' if direction == combat.grab_facing else 'back'
        combat.start_finish(direction)
        return
    slot = SKILL_KEYS.get(event.key)
    if slot is not None:
        if combat.grapple and slot == 0:
            combat.cancel_grapple()
            combat.message = 'Grapple released.'
        elif combat.hp and combat.state == 'idle' and player.dash_remaining <= 0:
            combat.use_skill(slot)
        return
    if combat.hp == 0 or combat.state != 'idle' or player.dash_remaining > 0:
        return
    if event.key == p.SDLK_u:
        combat.start_basic_attack()
        if not player.is_grounded:
            if player.character.name == 'tail':
                player.wall_side = 0
                player.wall_release = s.WALL_JUMP_RELEASE
                player.fast_falling = False
                player.vy = (2 * s.GRAVITY * s.TAIL_ATTACK_RISE) ** .5
            elif player.character.name == 'chain':
                combat.start_slam()
    elif event.key == p.SDLK_SPACE:
        combat.try_parry()


def clear_input(player):
    player.keys.clear()
    player.jump_requested = player.dash_requested = False
    player.fast_fall_requested = False
    player.jump_waiting = player.dash_waiting = False


def handle_movement(event, player):
    if event.type == p.SDL_KEYDOWN and event.key not in player.keys:
        player.keys.add(event.key)
        if event.key == p.SDLK_w and (player.is_grounded or player.wall_side or player.air_jump_available):
            player.jump_requested = True
        if event.key == p.SDLK_s and not player.is_grounded:
            player.fast_fall_requested = True
        if event.key in (p.SDLK_LSHIFT, p.SDLK_RSHIFT):
            player.dash_requested = True
    elif event.type == p.SDL_KEYUP:
        player.keys.discard(event.key)
    elif event.type == p.SDL_WINDOWEVENT and event.event == p.SDL_WINDOWEVENT_FOCUS_LOST:
        clear_input(player)


def handle_character_event(event, player, combat):
    """Dispatch actions before recording keydown, with one press per release.

    Menus and level-specific restart/exit events must be consumed by the caller.
    Always forward keyup and focus-loss events, even while a level is complete.
    """
    combat.handle_event(event)
    handle_movement(event, player)
