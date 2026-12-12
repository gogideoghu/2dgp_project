"""Start VESSEL at the dry dock and development level menu."""
import argparse
from functools import partial

import pico2d as p

import settings as s
from combat_audio import combat_audio
from display import DisplayFont, game_canvas, game_events
from game_menu import Game
from levels.sandbox import SandboxLevel


def main(smoke_test=False, windowed=False, initial_level=None):
    options = s.read_preferences()
    with (game_canvas(windowed or not options['fullscreen']), combat_audio() as play_sound,
          DisplayFont('C:/Windows/Fonts/malgun.ttf', 20) as font,
          DisplayFont('C:/Windows/Fonts/malgunbd.ttf', 60) as heading_font):
        game = Game(play_sound if options['sound'] else None)
        if initial_level is not None:
            game.start(initial_level)
        previous, accumulator, frames = p.get_time(), 0.0, 0
        while True:
            before_events = game.level
            for event in game_events(None if smoke_test else s.remember_fullscreen):
                if not game.event(event):
                    game.level = before_events = None
                    return
            now = p.get_time()
            if before_events is game.level:
                accumulator += min(.25, now - previous)
            else:
                # Texture loading during a level change is outside simulation time.
                accumulator = 0.0
            previous = now
            while accumulator >= 1/120:
                game.update(1/120)
                accumulator -= 1/120
            game.draw(font, heading_font)
            p.update_canvas()
            p.delay(.001)
            frames += 1
            if smoke_test and frames >= 5:
                if hasattr(game.level, 'close'):
                    game.level.close()
                game.level = before_events = None
                return


def cli(initial_level=None):
    parser = argparse.ArgumentParser(description='VESSEL V4 · 7번 건선거')
    parser.add_argument('--campaign', action='store_true')
    parser.add_argument('--windowed', action='store_true')
    parser.add_argument('--smoke-test', action='store_true')
    if initial_level is SandboxLevel:
        parser.add_argument('--gauntlet-boss', action='store_true')
    args = parser.parse_args()
    if args.campaign and initial_level is None:
        from levels.campaign import CampaignLevel
        initial_level = CampaignLevel
    if getattr(args, 'gauntlet_boss', False):
        initial_level = partial(SandboxLevel, gauntlet_boss=True)
    main(smoke_test=args.smoke_test, windowed=args.windowed, initial_level=initial_level)


if __name__ == '__main__':
    cli()
