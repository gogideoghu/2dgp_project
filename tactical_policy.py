"""Cost-aware attack routes and territory denial for balance playtests."""
import heapq
import copy
from game_model import DIRECTIONS, distance, MAX_COST
from balance_test import claim_value, choose


def routes(game, allow_teleport=True):
    """Legal affordable paths with current range/scaling, one best path per tile."""
    start = game.players[game.active].position
    paths, costs, states = {start: ()}, {start: 0}, {start: copy.deepcopy(game)}
    queue = [(0, start)]
    while queue:
        cost, pos = heapq.heappop(queue)
        if cost != costs[pos]:
            continue
        state = states[pos]
        edges = [((('move', t),), t) for t in sorted(state.valid_targets('move'))]
        if allow_teleport:
            edges += [((('teleport', t),), t) for t in sorted(state.valid_targets('teleport'))]
            edges += [((('claim', t), ('teleport', t)), t) for t in sorted(state.valid_targets('claim'))]
        for steps, target in edges:
            new_cost = cost+sum(state.skill_info(state.active, action)['cost'] for action, _ in steps)
            if new_cost >= costs.get(target, 999):
                continue
            clone = copy.deepcopy(state)
            if not all(clone.act(*action) for action in steps):
                continue
            costs[target], paths[target], states[target] = new_cost, paths[pos]+steps, clone
            heapq.heappush(queue, (new_cost, target))
    return paths


def denial_value(game, target):
    me = game.players[game.active]
    enemy = game.players[1-game.active]
    escape = 0
    if game.tiles[target].owner == 1-game.active:
        # Remove destinations that let the enemy flee beyond one-turn walking attack range.
        escape = 3 + min(distance(me.position, target), 7)*.45
    # A forward claim also provides a future teleport attack staging tile.
    staging = max(0, 5-distance(target, enemy.position))*.65
    return claim_value(game, target) + escape + staging


def tactical_policy(game, rng, allow_teleport=True):
    me = game.players[game.active]
    enemy = game.players[1-game.active]
    paths = routes(game, allow_teleport)
    strikes = []
    for target, path in paths.items():
        preview = copy.deepcopy(game)
        for action in path:
            assert preview.act(*action)
        attacks = preview.players[game.active].cost//game.skill_info(game.active, 'attack')['cost']
        damage = preview.effect(game.active, 'attack')
        if distance(target, enemy.position) == 1 and attacks >= 1:
            # Prefer guaranteed KO, then damage, then cheaper routes.
            gains = sum(game.tiles[t].owner != game.active for action, t in path
                        if action in ('move', 'claim'))
            score = (1000 if attacks*damage >= enemy.hp else 0) + attacks*damage*10-len(path)*2+gains*.3
            strikes.append((score + rng.uniform(-.1, .1), path))
    if strikes:
        path = max(strikes, key=lambda item: item[0])[1]
        return path[0] if path else ('attack', enemy.position)
    # When an attack cannot fit this turn, approach only until the enemy is
    # inside next turn's walking attack range; use remaining cost for claims.
    # Without this, a walking agent can stay at spawn and only paint tiles.
    if distance(me.position, enemy.position) > MAX_COST-1:
        forward = {t for t in game.valid_targets('move')
                   if distance(t, enemy.position) < distance(me.position, enemy.position)}
        if forward:
            return 'move', choose(forward, lambda t: -distance(t, enemy.position)
                                 + (game.tiles[t].owner != game.active)*.1, rng)
    claims = game.valid_targets('claim')
    enemy_claims = {t for t in claims if game.tiles[t].owner == 1-game.active}
    if enemy_claims:
        return 'claim', choose(enemy_claims, lambda t: denial_value(game, t), rng)
    # If no attack is possible, establish forward territory rather than spending
    # every cost chasing. This can become a teleport route later in the turn.
    if claims:
        return 'claim', choose(claims, lambda t: denial_value(game, t), rng)
    moves = game.valid_targets('move')
    forward = {t for t in moves if distance(t, enemy.position) < distance(me.position, enemy.position)}
    if forward:
        return 'move', choose(forward, lambda t: -distance(t, enemy.position), rng)
    return None
