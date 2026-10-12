"""Reproducible policy playtests against the unmodified game_model.Game.
Run: python balance_test.py --seeds 250
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import random
from game_model import Game, distance, outward, MAX_COST


def claim_value(game, target):
    me = game.active
    origin = game.players[me].position
    direction = outward(origin, target)
    value = 2.0 if game.tiles[target].owner == 1-me else 1.0
    if direction:
        pos = target
        for discount in (0.8, 0.4, 0.2):
            pos = pos[0]+direction[0], pos[1]+direction[1]
            if pos not in game.tiles:
                break
            owner = game.tiles[pos].owner
            value += discount * (2 if owner == 1-me else 1 if owner is None else 0)
    return value


def choose(options, score, rng):
    # Sorted targets + seeded small noise prevent set iteration / tie-order bias.
    return max(sorted(options), key=lambda t: score(t) + rng.uniform(-0.35, 0.35))


def escape_score(game, target, anticipate_teleport=False):
    enemy = game.players[1-game.active].position
    dist = distance(target, enemy)
    # Enemy can move (d-1) then attack for 2: range <= 4 is dangerous.
    travel = max(0, dist-1)
    if anticipate_teleport:
        enemy_index = 1-game.active
        routes = [1 + max(0, distance(pos, target)-1)
                  for pos, tile in game.tiles.items()
                  if tile.owner == enemy_index and pos not in (target, enemy)]
        travel = min([travel] + routes)
    danger = max(0, (MAX_COST-travel)//2)
    nearby = sum(game.tiles[t].owner != game.active and distance(target, t) <= 4
                 for t in game.tiles)
    return -danger*20 + min(dist, 6)*2 + nearby*.06


def policy(game, kind, rng):
    me = game.players[game.active]
    enemy = game.players[1-game.active]
    if kind.startswith('territory'):
        safety = lambda t: escape_score(game, t, kind == 'territory_aware')
        if distance(me.position, enemy.position) <= 4:
            current = safety(me.position)
            teleports = game.valid_targets('teleport')
            if teleports:
                target = choose(teleports, lambda t: safety(t), rng)
                if safety(target) > current + 1:
                    return 'teleport', target
            # Acquire a safe destination now, teleport there on the next action.
            if me.cost >= 2:
                claims = game.valid_targets('claim')
                safe = {t for t in claims if safety(t) > current + 5}
                if safe:
                    target = choose(safe, lambda t: safety(t) + claim_value(game, t), rng)
                    return 'claim', target
        claims = game.valid_targets('claim')
        if claims:
            return 'claim', choose(claims, lambda t: claim_value(game, t), rng)
        moves = game.valid_targets('move')
        better = {t for t in moves if safety(t) > safety(me.position)+1}
        if better:
            return 'move', choose(better, lambda t: safety(t), rng)
        return None
    attacks = game.valid_targets('attack')
    if attacks:
        return 'attack', next(iter(attacks))
    current = distance(me.position, enemy.position)
    options = [('move', t) for t in game.valid_targets('move')
               if distance(t, enemy.position) < current]
    if kind == 'assault_teleport':
        options += [('teleport', t) for t in game.valid_targets('teleport')
                    if distance(t, enemy.position) < current]
    if options:
        action, target = max(sorted(options), key=lambda pair:
            -distance(pair[1], enemy.position)*10
            + (game.tiles[pair[1]].owner != game.active)*.5
            + rng.uniform(-.35, .35))
        return action, target
    # An adjacent attacker with one remaining cost claims instead of wasting it.
    claims = game.valid_targets('claim')
    if claims:
        return 'claim', choose(claims, lambda t: claim_value(game, t), rng)
    return None


def play(seed, policies, first, suite, max_simulation_turns=200):
    game = Game(first)
    rngs = [random.Random(seed*1009 + (17 if k.startswith('territory') else 31)) for k in policies]
    actions = [Counter(), Counter()]
    log = []
    while not game.finished and game.turn <= max_simulation_turns:
        actor = game.active
        steps = 0
        while not game.finished and game.players[actor].cost:
            decision = policy(game, policies[actor], rngs[actor])
            if decision is None:
                break
            action, target = decision
            before = game.players[actor].cost
            assert game.act(action, target), (seed, policies, action, target, game.message)
            assert game.players[actor].cost < before
            actions[actor][action] += 1
            log.append({'turn': game.turn, 'player': actor, 'action': action, 'target': target,
                        'hp': [p.hp for p in game.players], 'cost': game.players[actor].cost})
            steps += 1
            assert steps <= MAX_COST
        if not game.finished:
            game.end_turn()
        assert all(0 <= p.hp <= p.max_hp and 0 <= p.cost <= p.max_cost for p in game.players)
        assert game.players[0].position != game.players[1].position
    row = dict(suite=suite, seed=seed, p0=policies[0], p1=policies[1], first=first,
               winner=-1 if game.winner is None else game.winner,
               winner_policy='unresolved' if not game.finished else policies[game.winner],
               first_won=game.winner == first, draw=False, stopped=not game.finished,
               end_turn=game.turn, reason='KO' if game.finished else 'simulation_budget',
               territory0=game.territory(0), territory1=game.territory(1),
               hp0=game.players[0].hp, hp1=game.players[1].hp)
    for player in (0, 1):
        for action in ('move', 'attack', 'claim', 'teleport'):
            row[f'{action}{player}'] = actions[player][action]
    return row, log


def summarize(rows):
    n = len(rows)
    return dict(games=n, first_wins=sum(r['first_won'] for r in rows),
                second_wins=sum(not r['first_won'] and r['winner'] >= 0 for r in rows),
                draws=sum(r['draw'] for r in rows), unresolved=sum(r.get('stopped', False) for r in rows),
                policy_wins=dict(Counter(r['winner_policy'] for r in rows)),
                KO=sum(r['reason']=='KO' for r in rows),
                mean_end_turn=round(sum(r['end_turn'] for r in rows)/n, 2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds', type=int, default=250)
    parser.add_argument('--output', default='playtest_results_current')
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error('--seeds must be positive')
    out = Path(args.output)
    out.mkdir(exist_ok=True)
    rows, examples = [], {}
    suites = {
        'main': [('territory', 'assault'), ('assault', 'territory')],
        'territory_mirror': [('territory', 'territory')],
        'assault_mirror': [('assault', 'assault')],
        'aware_sensitivity': [('territory_aware', 'assault_teleport'), ('assault_teleport', 'territory_aware')],
        'teleport_sensitivity': [('territory', 'assault_teleport'), ('assault_teleport', 'territory')],
    }
    for suite, matchups in suites.items():
        for seed in range(args.seeds):
            for policies in matchups:
                for first in (0, 1):
                    row, log = play(seed, policies, first, suite)
                    rows.append(row)
                    key = f"{suite}_{row['winner_policy']}_{row['reason']}_{'first' if row['first_won'] else 'second'}"
                    if key not in examples:
                        examples[key] = dict(match=row, actions=log)
        print(suite, json.dumps(summarize([r for r in rows if r['suite']==suite])), flush=True)
    with (out/'matches.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {suite: summarize([r for r in rows if r['suite']==suite]) for suite in suites}
    main_rows = [r for r in rows if r['suite']=='main']
    summary['main_by_territory_order'] = {}
    for first in (True, False):
        subset = [r for r in main_rows if (r[f"p{r['first']}"] == 'territory') == first]
        summary['main_by_territory_order']['first' if first else 'second'] = summarize(subset)
    summary['main_player_averages'] = {}
    for kind in ('territory', 'assault'):
        totals = defaultdict(float)
        for row in main_rows:
            player = 0 if row['p0'] == kind else 1
            for metric in ('territory', 'hp', 'move', 'attack', 'claim', 'teleport'):
                totals[metric] += row[f'{metric}{player}']
        summary['main_player_averages'][kind] = {k: round(v/len(main_rows), 3) for k, v in totals.items()}
    summary['metadata'] = dict(seeds=args.seeds, total_games=len(rows),
        model_sha256=hashlib.sha256(Path('game_model.py').read_bytes()).hexdigest(),
        policy_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        note='Seeded heuristic agents, not human win rates. Mirrored games are correlated.')
    (out/'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (out/'example_replays.json').write_text(json.dumps(examples, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    main()
