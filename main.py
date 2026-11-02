import pico2d as p
import settings as s
from player import Player


def handle_events(player):
    running = True
    for event in p.get_events():
        if event.type == p.SDL_QUIT or (event.type == p.SDL_KEYDOWN and event.key == p.SDLK_ESCAPE):
            running = False
        player.handle_event(event)
    return running


def draw(player):
    p.clear_canvas()
    p.draw_rectangle(0, 0, s.WIDTH - 1, s.HEIGHT - 1, *s.BACKGROUND_COLOR, filled=True)
    p.draw_rectangle(0, 0, s.WIDTH - 1, s.GROUND_Y, *s.GROUND_COLOR, filled=True)
    player.draw()
    p.update_canvas()


def main(smoke_test=False):
    p.open_canvas(s.WIDTH, s.HEIGHT)
    try:
        player = Player()
        previous = p.get_time()
        frames = 0
        while handle_events(player):
            now = p.get_time()
            dt, previous = now - previous, now
            player.update(dt)
            draw(player)
            p.delay(0.001)
            frames += 1
            if smoke_test and frames >= 5:
                break
    finally:
        p.close_canvas()


if __name__ == '__main__':
    import sys
    main('--smoke-test' in sys.argv)
