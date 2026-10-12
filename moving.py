"""Run: python moving.py. Two players share mouse and keyboard."""
import math
import os
from pathlib import Path
import tempfile
import pico2d as p
from game_model import Game, distance
from shape_assets import create_assets
from game_data import TILES_PER_STAGE

WIDTH, HEIGHT = 1280, 900
HEX_SIZE = 40
BOARD_X, BOARD_Y = 355, 510
WHITE, MUTED = (229, 235, 247), (151, 165, 189)
COLORS = ((124, 219, 255), (255, 160, 143))
BUTTONS = [('move', '1  MOVE', '', 470),
           ('attack', '2  FLAME STRIKE', '', 402),
           ('teleport', '3  FLAME STEP', '', 334),
           ('claim', '4  IGNITE LAND', '', 266),
           ('passive', '5  SPREADING FIRE (INFO)', '', 198)]



def center(tile):
    q, r = tile
    return BOARD_X + math.sqrt(3)*HEX_SIZE*(q+r/2), BOARD_Y + HEX_SIZE*1.5*r


def pick_tile(x, y, tiles):
    for tile in tiles:
        cx, cy = center(tile)
        dx, dy = abs(x-cx), abs(y-cy)
        if dx <= math.sqrt(3)*HEX_SIZE/2 and dy <= HEX_SIZE - dx/math.sqrt(3):
            return tile
    return None


def rect(x1, y1, x2, y2, color):
    p.draw_rectangle(x1, y1, x2, y2, *color, filled=True)


class App:
    def __init__(self, assets):
        font_path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'consola.ttf'
        if not font_path.exists():
            font_path = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
        self.font = p.load_font(str(font_path), 16)
        self.title_font = p.load_font(str(font_path), 30)
        self.images = {name: p.load_image(str(assets / f'{name}.png'))
                       for name in ('neutral', 'blue', 'red', 'highlight', 'p1', 'p2')}
        self.game = Game()
        self.action = 'move'
        self.hover = None
        self.hover_skill = None
        self.running = True
        self.notice_revision = 0
        self.notice_until = 0

    def text(self, x, y, text, color=WHITE, large=False):
        (self.title_font if large else self.font).draw(x, y, text, color)

    def events(self):
        for event in p.get_events():
            if event.type == p.SDL_QUIT:
                self.running = False
            elif event.type == p.SDL_KEYDOWN:
                if event.key == p.SDLK_ESCAPE:
                    self.running = False
                elif event.key == p.SDLK_r:
                    self.game = Game()
                    self.action = 'move'
                    self.notice_revision = 0
                    self.notice_until = 0
                elif event.key in (p.SDLK_RETURN, p.SDLK_SPACE):
                    self.game.end_turn()
                    self.action = 'move'
                else:
                    for key, action in zip((p.SDLK_1, p.SDLK_2, p.SDLK_3, p.SDLK_4, p.SDLK_5),
                                           ('move', 'attack', 'teleport', 'claim', 'passive')):
                        if event.key == key:
                            self.action = action
            elif event.type == p.SDL_MOUSEMOTION:
                self.hover = pick_tile(event.x, HEIGHT-1-event.y, self.game.tiles)
                self.hover_skill = next((action for action, _, _, bottom in BUTTONS
                    if 735 <= event.x <= 1250 and bottom <= HEIGHT-1-event.y <= bottom+58), None)
            elif event.type == p.SDL_MOUSEBUTTONDOWN and event.button == p.SDL_BUTTON_LEFT:
                self.click(event.x, HEIGHT-1-event.y)

    def click(self, x, y):
        if self.game.finished:
            return
        for action, _, _, bottom in BUTTONS:
            if 735 <= x <= 1250 and bottom <= y <= bottom+58:
                self.action = action
                return
        if 735 <= x <= 1250 and 120 <= y <= 172:
            self.game.end_turn()
            self.action = 'move'
            return
        target = pick_tile(x, y, self.game.tiles)
        if target is not None:
            self.game.act(self.action, target)

    def draw(self):
        game = self.game
        p.clear_canvas()
        rect(0, 0, WIDTH, HEIGHT, (16, 22, 34))
        rect(710, 25, 1265, 835, (24, 32, 47))
        self.text(30, 861, 'LAND LORDS', large=True)
        self.text(310, 861, 'TERRITORY = POWER / KO TO WIN', MUTED)
        self.text(735, 861, f'P{game.active+1} ACTIVE', COLORS[game.active], large=True)
        valid = game.valid_targets(self.action)
        for tile, state in game.tiles.items():
            x, y = center(tile)
            if tile in valid:
                self.images['highlight'].draw(x, y)
            name = 'neutral' if state.owner is None else ('blue', 'red')[state.owner]
            self.images[name].draw(x, y)
            if state.direction and state.spread_remaining > 0:
                dx, dy = center((tile[0]+state.direction[0], tile[1]+state.direction[1]))
                length = math.hypot(dx-x, dy-y)
                ux, uy = (dx-x)/length, (dy-y)/length
                ax, ay = x+ux*23, y+uy*23
                p.draw_line(x+ux*13, y+uy*13, ax, ay, *MUTED)
                p.draw_line(ax, ay, ax-ux*5-uy*3, ay-uy*5+ux*3, *MUTED)
                p.draw_line(ax, ay, ax-ux*5+uy*3, ay-uy*5-ux*3, *MUTED)
        for i, actor in enumerate(game.players):
            x, y = center(actor.position)
            self.images[f'p{i+1}'].draw(x, y)
            self.text(x-5, y+1, str(i+1), (16, 22, 34))
            if i == game.active:
                self.text(x-4, y+33, 'v')
            sy = 803-i*115
            self.text(735, sy, f'P{i+1} FIRE    HP {actor.hp:g} / {actor.max_hp:g}', COLORS[i])
            rect(735, sy-24, 1245, sy-14, (45, 53, 67))
            if actor.hp:
                rect(735, sy-24, 735+510*actor.hp/actor.max_hp, sy-14, COLORS[i])
            self.text(735, sy-43, f'TILES {game.territory(i)} / STAGE {game.tile_stage(i)} / COST {actor.cost}')
            values = '  '.join(f'{label} {game.effect(i, action):g}' for label, action in
                              [('ATK', 'attack'), ('TP', 'teleport'), ('CLAIM', 'claim'), ('BURN', 'passive')])
            self.text(735, sy-67, values, COLORS[i])
            bonuses = '  '.join(f'+{game.skill_info(i, action)["bonus"]:g}' for action in
                               ('attack', 'teleport', 'claim', 'passive'))
            self.text(735, sy-88, 'Territory bonuses: '+bonuses, MUTED)
        actor = game.players[game.active]
        self.text(735, 556, f'COST {actor.cost} / {actor.max_cost}   |   {TILES_PER_STAGE} tiles = 1 stage', (228, 195, 103))
        for action, label, _, bottom in BUTTONS:
            selected = action == self.action
            info = game.skill_info(game.active, action)
            rect(735, bottom, 1250, bottom+58, (63, 73, 88) if selected else (36, 45, 62))
            self.text(750, bottom+39, label, (228, 195, 103) if selected else WHITE)
            self.text(750, bottom+17, f'Cost {info["cost"]} | {info["base"]:g} + {info["bonus"]:g} = {info["final"]:g} {info["unit"]}', MUTED)
        rect(735, 120, 1250, 172, (57, 97, 89))
        self.text(835, 146, 'END TURN [ENTER / SPACE]')
        if self.hover_skill:
            for index, line in enumerate(game.skill_lines(game.active, self.hover_skill)[1:]):
                self.text(735, 94-index*24, line, MUTED)
        else:
            self.text(735, 91, 'Passive: '+str(actor.definition.spread_steps)+' spread steps per capture', MUTED)
            self.text(735, 65, '1 step / owner turn; enemy land can be taken.', MUTED)
        self.text(30, 211, 'SELECTED SKILL', (228, 195, 103))
        for index, line in enumerate(game.skill_lines(game.active, self.action)):
            self.text(30, 184-index*23, line)
        self.text(30, 84, game.message, MUTED)
        if game.feedback_revision != self.notice_revision:
            self.notice_revision = game.feedback_revision
            self.notice_until = p.get_time()+2.5
        if p.get_time() < self.notice_until:
            self.text(30, 786, game.feedback, (228, 195, 103))
        self.text(30, 52, '1-4: action | 5: passive details | click target', MUTED)
        self.text(30, 28, 'ENTER: end turn | R: restart | ESC: quit', MUTED)
        if game.finished:
            rect(100, 365, 1180, 530, (10, 16, 27))
            self.text(145, 488, game.result, large=True)
            self.text(145, 441, f'HP: {game.players[0].hp:g} / {game.players[0].max_hp:g}  vs  {game.players[1].hp:g} / {game.players[1].max_hp:g}')
            self.text(145, 398, 'Press R for a new match. ESC to quit.', MUTED)
        p.update_canvas()


def main(smoke_test=False):
    with tempfile.TemporaryDirectory(prefix='land_lords_') as directory:
        assets = create_assets(directory)
        p.open_canvas(WIDTH, HEIGHT)
        try:
            app = App(assets)
            frames = 0
            while app.running:
                started = p.get_time()
                app.events()
                app.draw()
                p.delay(max(.001, 1/60 - (p.get_time()-started)))
                frames += 1
                if smoke_test and frames >= 3:
                    break
        finally:
            p.close_canvas()


if __name__ == '__main__':
    import sys
    main('--smoke-test' in sys.argv)
