"""VESSEL world campaign entry point."""
import argparse
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

import pico2d as p
from campaign_menu import CampaignApp
from combat_audio import combat_audio
from display import DisplayFont, game_canvas, game_events
from save_files import SAVE, SLOT_COUNT


def main(smoke_test=False, windowed=False, slot=1):
    with (TemporaryDirectory() if smoke_test else nullcontext(SAVE.parent)) as directory:
        app = CampaignApp(Path(directory), preferred_slot=slot)
        with (game_canvas(windowed or not app.options['fullscreen']),
              DisplayFont('C:/Windows/Fonts/malgun.ttf', 18) as font,
              DisplayFont('C:/Windows/Fonts/malgunbd.ttf', 29) as title_font,
              DisplayFont('C:/Windows/Fonts/malgunbd.ttf', 60) as heading_font,
              combat_audio() as play_sound):
            app.title_font, app.play_sound = title_font, play_sound
            previous, accumulator, frames = p.get_time(), 0., 0
            while True:
                for event in game_events(lambda: app.change_option('fullscreen')):
                    if not app.event(event):
                        return
                now = p.get_time()
                accumulator += min(.25, now-previous)
                previous = now
                while accumulator >= 1/120:
                    app.update(1/120)
                    accumulator -= 1/120
                app.draw(font, heading_font)
                p.update_canvas()
                p.delay(.001)
                frames += 1
                if smoke_test and frames >= 5:
                    return


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='VESSEL 월드 캠페인')
    parser.add_argument('--windowed', action='store_true')
    parser.add_argument('--smoke-test', action='store_true')
    parser.add_argument('--slot', type=int, choices=range(1, SLOT_COUNT+1), default=1, help='메뉴에서 우선 선택할 저장 슬롯')
    main(**vars(parser.parse_args()))
