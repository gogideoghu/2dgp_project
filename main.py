"""VESSEL world campaign entry point."""
import argparse

import pico2d as p
from campaign import Campaign, SAVE
from combat_audio import combat_audio
from display import DisplayFont, game_canvas, game_events


def main(smoke_test=False, windowed=False, slot=1):
    save = SAVE if slot == 1 else SAVE.with_name('vessel_world_save_2.json')
    with (game_canvas(windowed), DisplayFont('C:/Windows/Fonts/malgun.ttf', 18) as font,
          DisplayFont('C:/Windows/Fonts/malgunbd.ttf', 29) as title_font,
          combat_audio() as play_sound):
        game = Campaign(None if smoke_test else save, title_font, play_sound=play_sound)
        previous, accumulator, frames = p.get_time(), 0., 0
        while True:
            for event in game_events():
                if not game.event(event):
                    return
            now = p.get_time()
            accumulator += min(.25, now-previous)
            previous = now
            while accumulator >= 1/120:
                if not game.map_open and not game.inventory.is_open:
                    game.update(1/120)
                accumulator -= 1/120
            game.draw(font)
            p.update_canvas()
            p.delay(.001)
            frames += 1
            if smoke_test and frames >= 5:
                return



if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='VESSEL 월드 캠페인')
    parser.add_argument('--windowed', action='store_true')
    parser.add_argument('--smoke-test', action='store_true')
    parser.add_argument('--slot', type=int, choices=(1, 2), default=1, help='사용할 저장 슬롯')
    main(**vars(parser.parse_args()))
