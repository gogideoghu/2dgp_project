"""Territory-first defender with combo-aware one-turn danger estimation."""
import copy
import heapq
import weakref
from game_model import distance, MAX_COST
from game_data import TILES_PER_STAGE
from balance_test import claim_value
from tactical_policy import routes

_plans = weakref.WeakKeyDictionary()


def incoming_damage(game, defender):
    """Conservative next-turn threat bound, including possible stage gains.

    Use the largest range/damage available after spending all approach cost on
    captures. This deliberately overestimates danger; it is not exact minimax.
    """
    attacker = 1-defender
    actor = game.players[attacker]
    attack_cost = game.skill_info(attacker, 'attack')['cost']
    budget = actor.max_cost-attack_cost
    stage = (game.territory(attacker)+budget)//TILES_PER_STAGE
    skills = actor.definition.skills
    tele_range = skills['teleport'].effect.resolve(stage)['final']
    claim_range = skills['claim'].effect.resolve(stage)['final']
    damage = skills['attack'].effect.resolve(stage)['final']
    target = game.players[defender].position
    start = actor.position
    costs, queue = {start: 0}, [(0, start)]
    best = 0
    while queue:
        cost, pos = heapq.heappop(queue)
        if cost != costs[pos]:
            continue
        if distance(pos, target) == 1:
            best = max(best, ((actor.max_cost-cost)//attack_cost)*damage)
        for dest, tile in game.tiles.items():
            if dest in (target, pos):
                continue
            d = distance(pos, dest)
            step = skills['move'].cost if d == 1 else 999
            if tile.owner == attacker and d <= tele_range:
                step = min(step, skills['teleport'].cost)
            elif d <= min(tele_range, claim_range):
                step = min(step, skills['teleport'].cost+skills['claim'].cost)
            total = cost+step
            if total <= budget and total < costs.get(dest, 999):
                costs[dest] = total
                heapq.heappush(queue, (total, dest))
    return best


def danger_score(game, defender):
    damage = incoming_damage(game, defender)
    # Reserve one additional HP for potential passive fire; this is conservative.
    upper = damage+game.skill_info(1-defender, 'passive')['cap']
    return -(10000 if game.players[defender].hp <= upper else 0)-damage*20


def fill_claims(game, rng):
    plan = []
    defender = game.active
    while game.players[defender].cost and not game.finished:
        enemy = game.players[1-defender]
        if enemy.hp <= game.effect(defender, 'attack') and game.error('attack', enemy.position) is None:
            action = ('attack', enemy.position)
        else:
            candidates = sorted(game.valid_targets('claim'))
            if not candidates:
                break
            scored = []
            for target in candidates:
                value = claim_value(game, target)
                original = game.tiles[target].owner
                game.tiles[target].owner = defender
                risk = danger_score(game, defender)
                game.tiles[target].owner = original
                scored.append((risk+value*3+rng.uniform(-.2, .2), target))
            action = ('claim', max(scored)[1])
        assert game.act(*action)
        plan.append(action)
    return plan


def plan_turn(game, rng):
    defender = game.active
    paths = routes(game)
    # Consider staying and the 15 best relocation candidates; every candidate
    # has a full remaining-cost claim plan, not only a single greedy movement.
    ranked = []
    original_position = game.players[defender].position
    for target, path in paths.items():
        game.players[defender].position = target
        risk = danger_score(game, defender)
        game.players[defender].position = original_position
        room = sum(t.owner != defender and distance(target, pos) <= 4 for pos, t in game.tiles.items())
        ranked.append((risk-len(path)*2+room*.05, target))
    candidates = [original_position]+[t for _, t in sorted(ranked, reverse=True)[:15] if t != original_position]
    best = None
    for target in candidates:
        clone = copy.deepcopy(game)
        plan = list(paths[target])
        for action in plan:
            assert clone.act(*action), (action, clone.message)
        plan += fill_claims(clone, rng)
        clone.end_turn()
        if clone.finished:
            score = 100000 if clone.winner == defender else 0 if clone.winner is None else -100000
        else:
            score = danger_score(clone, defender)
            score += 3*(clone.territory(defender)-clone.territory(1-defender))
            score += clone.players[defender].hp*.5
        score += rng.uniform(-.1, .1)
        if best is None or score > best[0]:
            best = score, plan
    return best[1]


def defensive_policy(game, rng):
    entry = _plans.get(game)
    if entry is None or entry[0] != game.turn:
        entry = game.turn, plan_turn(game, rng)
        _plans[game] = entry
    if not entry[1]:
        return None
    action = entry[1].pop(0)
    assert game.error(*action) is None
    return action
