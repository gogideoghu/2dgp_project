"""Small current-rule combat tempo and rendering integration check."""
import json
from pathlib import Path
import random
import tempfile
import balance_test as runner
from tactical_policy import tactical_policy
from game_model import Game


def main():
    runner.policy = lambda game, kind, rng: tactical_policy(game, rng)
    rows = []
    for seed in range(6):
        for first in (0, 1):
            row, log = runner.play(seed, ('tactical', 'tactical'), first, 'current_tempo', max_simulation_turns=100)
            rows.append(row)
    summary = runner.summarize(rows)
    summary['minimum_end_turn'] = min(r['end_turn'] for r in rows)
    summary['maximum_end_turn'] = max(r['end_turn'] for r in rows)
    summary['scope'] = '12 integration matches, not a balanced-strategy win-rate study'
    Path('current_validation.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary), flush=True)
    from moving import App, WIDTH, HEIGHT
    from shape_assets import create_assets
    import pico2d as p
    with tempfile.TemporaryDirectory(prefix='land_lords_verify_') as directory:
        assets = create_assets(directory)
        p.open_canvas(WIDTH, HEIGHT)
        try:
            app = App(assets)
            for count in (2, 3, 7, 30):
                for index, tile in enumerate(app.game.tiles.values()):
                    tile.owner = 0 if index < count else 1
                app.game.turn = 101
                for action in ('move', 'attack', 'teleport', 'claim', 'passive'):
                    app.action = action
                    app.draw()
            app.game.deal_damage(1, app.game.players[1].hp)
            app.draw()
            print('Rendered scaling boundaries, all skill details, turn 101, and KO overlay.', flush=True)
        finally:
            p.close_canvas()


if __name__ == '__main__':
    main()
