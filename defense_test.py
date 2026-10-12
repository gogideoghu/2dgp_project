"""Run matched attack-versus-defense tests without changing the game rules."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import balance_test as base
from tactical_policy import tactical_policy
from defensive_policy import defensive_policy

legacy = base.policy


def dispatch(game, kind, rng):
    if kind == 'territory_defense':
        return defensive_policy(game, rng)
    if kind == 'tactical_skills':
        return tactical_policy(game, rng)
    return legacy(game, kind, rng)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds', type=int, default=50)
    parser.add_argument('--output', default='defense_results_current')
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error('positive seeds required')
    output = Path(args.output)
    output.mkdir(exist_ok=True)
    base.policy = dispatch
    rows, examples, summaries = [], {}, {}
    suites = {
        'legacy_defense': [('territory', 'tactical_skills'), ('tactical_skills', 'territory')],
        'combo_aware_defense': [('territory_defense', 'tactical_skills'), ('tactical_skills', 'territory_defense')],
        'defense_mirror': [('territory_defense', 'territory_defense')],
    }
    for suite, matchups in suites.items():
        for seed in range(args.seeds):
            for policies in matchups:
                for first in (0, 1):
                    row, log = base.play(seed, policies, first, suite)
                    rows.append(row)
                    key = f"{suite}_{row['winner_policy']}_{row['reason']}_{row['first_won']}"
                    examples.setdefault(key, dict(match=row, actions=log))
            if (seed+1)%10 == 0:
                print(f'{suite}: seeds {seed+1}/{args.seeds}', flush=True)
        selected = [r for r in rows if r['suite']==suite]
        summary = base.summarize(selected)
        if suite != 'defense_mirror':
            summary['attacker_order'] = {}
            for first in (True, False):
                subset = [r for r in selected if (r[f"p{r['first']}"]=='tactical_skills') == first]
                summary['attacker_order']['first' if first else 'second'] = dict(
                    games=len(subset), wins=sum(r['winner_policy']=='tactical_skills' for r in subset),
                    draws=sum(r['draw'] for r in subset))
            summary['averages'] = {}
            for kind in ('attacker', 'defender'):
                summary['averages'][kind] = {metric: round(sum(
                    r[f"{metric}{next(i for i in (0,1) if (r[f'p{i}']=='tactical_skills') == (kind=='attacker'))}"]
                    for r in selected)/len(selected), 3)
                    for metric in ('move', 'attack', 'claim', 'teleport', 'territory', 'hp')}
        summaries[suite] = summary
        print(json.dumps({suite: summary}), flush=True)
        # Checkpoint after each complete suite.
        with (output/'matches.csv').open('w', newline='', encoding='utf-8') as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (output/'example_replays.json').write_text(json.dumps(examples, indent=2), encoding='utf-8')
        summaries['metadata'] = dict(seeds=args.seeds, games=len(rows), hashes={
            name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in
            ('game_model.py', 'balance_test.py', 'tactical_policy.py', 'defensive_policy.py', 'defense_test.py')})
        (output/'summary.json').write_text(json.dumps(summaries, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
