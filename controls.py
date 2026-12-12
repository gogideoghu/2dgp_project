"""Shared character input for every level; physics and combat stay independent."""
import pico2d as p

import settings as s

SKILL_KEYS = {p.SDLK_i: 0, p.SDLK_j: 1, p.SDLK_k: 2}
ACTION_BUFFER_TIME = .12
DASH_KEYS = (p.SDLK_LSHIFT, p.SDLK_RSHIFT)
LEFT_KEYS = {p.SDLK_a, p.SDLK_LEFT}
RIGHT_KEYS = {p.SDLK_d, p.SDLK_RIGHT}
UP_KEYS = {p.SDLK_w, p.SDLK_UP}
DOWN_KEYS = {p.SDLK_s, p.SDLK_DOWN}
HORIZONTAL_KEYS = LEFT_KEYS | RIGHT_KEYS
MENU_ARROWS = {p.SDLK_w: p.SDLK_UP, p.SDLK_s: p.SDLK_DOWN,
               p.SDLK_a: p.SDLK_LEFT, p.SDLK_d: p.SDLK_RIGHT}
GRAB_DIRECTIONS = {
    p.SDLK_w: 'jump', p.SDLK_UP: 'jump', p.SDLK_s: 'down', p.SDLK_DOWN: 'down',
    p.SDLK_a: -1, p.SDLK_LEFT: -1, p.SDLK_d: 1, p.SDLK_RIGHT: 1,
}


def horizontal_direction(keys):
    return int(not RIGHT_KEYS.isdisjoint(keys)) - int(not LEFT_KEYS.isdisjoint(keys))


def menu_key(key):
    return MENU_ARROWS.get(key, key)


def start_player_attack(combat):
    player = combat.player
    combat.start_basic_attack()
    if not player.is_grounded:
        if player.character.name == 'tail':
            player.wall_side = 0
            player.wall_release = s.WALL_JUMP_RELEASE
            player.fast_falling = False
            player.vy = (2 * s.GRAVITY * s.TAIL_ATTACK_RISE) ** .5
        elif player.character.name == 'chain':
            combat.start_slam()


def buffer_action(player, action):
    player.buffered_action = action
    player.action_buffer_time = ACTION_BUFFER_TIME


def update_action_buffer(combat, dt):
    player = combat.player
    action = player.buffered_action
    if action is None:
        return
    player.action_buffer_time -= dt
    if (player.action_buffer_time <= 0 or combat.state not in ('attack', 'idle')
            or not combat.hp or combat.throw_velocity is not None):
        player.buffered_action = None
    elif combat.state == 'idle' and player.dash_remaining <= 0:
        if action == 'attack':
            player.buffered_action = None
            start_player_attack(combat)
        elif player.cooldown <= 0:
            player.buffered_action = None
            player.dash_requested = True


def handle_combat(event, combat):
    player = combat.player
    if event.type != p.SDL_KEYDOWN or event.key in player.keys or getattr(event, 'repeat', False):
        return
    if combat.grabbed_by or combat.throw_velocity is not None:
        return
    if combat.grab_target and event.key in GRAB_DIRECTIONS:
        direction = GRAB_DIRECTIONS[event.key]
        if isinstance(direction, int):
            direction = 'forward' if direction == combat.grab_facing else 'back'
        combat.start_finish(direction)
        return
    if event.key in DASH_KEYS:
        if combat.hp and (combat.state == 'attack' or (combat.state == 'idle' and player.cooldown > 0)):
            buffer_action(player, 'dash')
        else:
            player.buffered_action = None
        return
    slot = SKILL_KEYS.get(event.key)
    if slot is not None:
        if combat.grapple and slot == 0:
            combat.cancel_grapple()
            combat.message = 'Grapple released.'
        elif combat.hp and combat.state == 'idle' and player.dash_remaining <= 0:
            combat.use_skill(slot)
        return
    if not combat.hp:
        return
    if combat.state != 'idle' or player.dash_remaining > 0:
        if event.key == p.SDLK_u and combat.state in ('attack', 'idle'):
            buffer_action(player, 'attack')
        return
    if event.key == p.SDLK_u:
        player.buffered_action = None
        start_player_attack(combat)
    elif event.key == p.SDLK_SPACE:
        combat.try_parry()


def clear_input(player):
    player.keys.clear()
    player.jump_requested = player.dash_requested = False
    player.fast_fall_requested = False
    player.jump_waiting = player.dash_waiting = False
    player.landing_jump_buffer = player.action_buffer_time = 0.
    player.buffered_action = None


def handle_movement(event, player):
    if event.type == p.SDL_KEYDOWN and event.key not in player.keys and not getattr(event, 'repeat', False):
        if event.key in UP_KEYS and UP_KEYS.isdisjoint(player.keys):
            player.jump_requested = True
        if (event.key in DOWN_KEYS and DOWN_KEYS.isdisjoint(player.keys) and player.is_grounded
                and hasattr(getattr(player, 'world', None), 'drop') and player.world.drop(player)):
            player.keys.add(event.key)
            return
        if event.key in DOWN_KEYS and DOWN_KEYS.isdisjoint(player.keys) and not player.is_grounded:
            player.fast_fall_requested = True
        player.keys.add(event.key)
        if event.key in DASH_KEYS:
            player.dash_requested = True
    elif event.type == p.SDL_KEYUP:
        player.keys.discard(event.key)
    elif event.type == p.SDL_WINDOWEVENT and event.event == p.SDL_WINDOWEVENT_FOCUS_LOST:
        clear_input(player)
    if event.type in (p.SDL_KEYDOWN, p.SDL_KEYUP) and event.key in HORIZONTAL_KEYS:
        direction = horizontal_direction(player.keys)
        if direction:
            player.facing = direction


def handle_character_event(event, player, combat):
    """Dispatch actions before recording keydown, with one press per release.

    Menus and level-specific restart/exit events must be consumed by the caller.
    Always forward keyup and focus-loss events, even while a level is complete.
    """
    finishing_grab = event.type == p.SDL_KEYDOWN and event.key in DOWN_KEYS and bool(getattr(combat, 'grab_target', None))
    combat.handle_event(event)
    if not finishing_grab:
        handle_movement(event, player)
