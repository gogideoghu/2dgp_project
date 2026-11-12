"""Shared character input for every level; physics and combat stay independent."""
import pico2d as p
import settings as s

SKILL_KEYS = {p.SDLK_i: 0, p.SDLK_j: 1, p.SDLK_k: 2}


def handle_combat(event, combat):
    player = combat.player
    if event.type != p.SDL_KEYDOWN or event.key in player.keys:
        return
    slot = SKILL_KEYS.get(event.key)
    if slot is not None:
        if combat.grapple:
            combat.cancel_grapple()
            combat.message = 'Grapple released.'
        elif combat.hp and combat.state == 'idle' and player.dash_remaining <= 0:
            combat.use_skill(slot)
        return
    if combat.hp == 0 or combat.state != 'idle' or player.dash_remaining > 0:
        return
    if event.key == p.SDLK_u:
        combat.state, combat.elapsed = 'attack', 0.0
        combat.attack_facing = player.facing
        combat.hit_targets.clear()
        if not player.is_grounded:
            if player.character.name == 'tail':
                player.wall_side = 0
                player.wall_release = s.WALL_JUMP_RELEASE
                player.fast_falling = False
                player.vy = (2 * s.GRAVITY * s.TAIL_ATTACK_RISE) ** .5
            elif player.character.name == 'chain':
                combat.state = 'slam'
                player.wall_side = 0
                player.fast_falling = True
                player.air_boost = 0.0
                player.vy = -s.CHAIN_SLAM_SPEED
    elif event.key == p.SDLK_SPACE:
        combat.state, combat.elapsed = 'parry', 0.0
        combat.attack_facing = player.facing


def clear_input(player):
    player.keys.clear()
    player.jump_requested = player.dash_requested = False
    player.fast_fall_requested = False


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
