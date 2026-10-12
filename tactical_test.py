"""Compare legacy, tactical walking, and tactical skill-enabled attackers.
Run: python tactical_test.py --seeds 100
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import balance_test as base
from tactical_policy import tactical_policy

legacy_policy = base.policy


def dispatch(game, kind, rng):
    if kind == 'tactical_walk':
        return tactical_policy(game, rng, allow_teleport=False)
    if kind == 'tactical_skills':
        return tactical_policy(game, rng, allow_teleport=True)
    return legacy_policy(game, kind, rng)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds', type=int, default=100)
    parser.add_argument('--output', default='tactical_results_current')
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error('positive seeds required')
    out = Path(args.output)
    out.mkdir(exist_ok=True)
    base.policy = dispatch
    rows, examples, summaries = [], {}, {}
    suites = {
        'legacy': [('territory', 'assault'), ('assault', 'territory')],
        'tactical_walk': [('territory', 'tactical_walk'), ('tactical_walk', 'territory')],
        'tactical_skills': [('territory', 'tactical_skills'), ('tactical_skills', 'territory')],
        'tactical_mirror': [('tactical_skills', 'tactical_skills')],
    }
    for suite, matchups in suites.items():
        for seed in range(args.seeds):
            for policies in matchups:
                for first in (0, 1):
                    row, log = base.play(seed, policies, first, suite)
                    rows.append(row)
                    key = f"{suite}_{row['winner_policy']}_{row['reason']}_{row['first_won']}"
                    examples.setdefault(key, dict(match=row, actions=log))
        selected = [r for r in rows if r['suite']==suite]
        summary = base.summarize(selected)
        if suite != 'tactical_mirror':
            summary['attacker_order'] = {}
            for first in (True, False):
                subset = [r for r in selected if (r[f"p{r['first']}"]!='territory') == first]
                summary['attacker_order']['first' if first else 'second'] = dict(
                    games=len(subset), wins=sum(r['winner_policy'] not in ('territory', 'draw', 'unresolved') for r in subset))
            summary['attacker_average'] = {}
            for metric in ('move', 'attack', 'claim', 'teleport', 'territory', 'hp'):
                summary['attacker_average'][metric] = round(sum(
                    r[f"{metric}{0 if r['p0']!='territory' else 1}"] for r in selected)/len(selected), 3)
        summaries[suite] = summary
        print(suite, json.dumps(summary), flush=True)
    with (out/'matches.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summaries['metadata'] = dict(seeds=args.seeds, games=len(rows), hashes={
        name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
        for name in ('game_model.py', 'balance_test.py', 'tactical_policy.py', 'tactical_test.py')})
    (out/'summary.json').write_text(json.dumps(summaries, indent=2), encoding='utf-8')
    (out/'example_replays.json').write_text(json.dumps(examples, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
