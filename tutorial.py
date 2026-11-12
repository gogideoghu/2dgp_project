"""Standalone DUMMY tutorial. Run: python tutorial.py [--smoke-test]."""
import os
from pathlib import Path

import pico2d as p
import settings as s
from player import Player
from combat import Combat, Enemy, overlaps
from world import World
from controls import handle_character_event, clear_input


# Coordinates trace the PDF diagram; 25 diagram pixels = one 150px character.
def point(x, y):
    return x * 6, s.GROUND_Y + (460 - y) * 6


def rect(left, top, right, bottom):
    x, y = point(left, bottom)
    r, t = point(right, top)
    return x, y, r, t


class TutorialEnemy(Enemy):
    def __init__(self, x, surface, kind, patrol):
        super().__init__(point(x, surface)[0], kind)
        self.y = point(x, surface)[1]
        self.patrol = tuple(v * 6 for v in patrol)

    def update(self, dt, arena):
        # Do not attack through floors or walk off elevated platforms.
        if abs(arena.player.y - self.y) > 160 and self.state in ('idle', 'chase'):
            self.set_state('idle')
            return
        super().update(dt, arena)
        self.x = max(self.patrol[0] + 24, min(self.patrol[1] - 24, self.x))


class TutorialWorld(World):
    width, height = 3600, 1832

    def __init__(self):
        super().__init__()
        self.base_walls = tuple(rect(*box) for box in (
            (0, 168, 600, 193), (0, 250, 170, 286),
            (57, 229, 82, 250), (0, 286, 25, 460),
            (55, 338, 226, 374), (226, 193, 251, 374),
            (192, 450, 210, 460), (283, 280, 309, 460),
            (334, 280, 360, 460), (360, 280, 540, 295),
            (389, 347, 405, 460), (459, 350, 475, 460),
            (516, 350, 532, 460), (412, 255, 429, 280),
            (518, 255, 534, 280), (567, 193, 600, 460)))
        self.gate = rect(540, 276, 567, 301)
        self.hazards = tuple(rect(*box) for box in (
            (309, 450, 334, 460), (429, 270, 447, 280),
            (500, 270, 518, 280)))
        self.walls = self.base_walls + (self.gate,)
        self.opened = self.complete = self.checkpoint_active = False
        self.checkpoint = point(25, 250)

    def update(self, combat):
        player = combat.player
        if not self.opened and all(enemy.hp == 0 for enemy in combat.enemies):
            self.opened = True
            self.walls = self.base_walls
        cx, cy = point(397, 347)
        if abs(player.x - cx) < 70 and abs(player.y - cy) < 70:
            self.checkpoint_active = True
            self.checkpoint = (cx, cy)
        if any(overlaps(player.get_bb(), hazard) for hazard in self.hazards):
            if combat.invulnerable <= 0 and combat.hp > 0:
                combat.hp = max(0, combat.hp - 15)
                combat.invulnerable = 1.0
                player.x, player.y = self.checkpoint
                player.vx = player.vy = player.air_boost = 0.0
                player.wall_side = 0
                player.dash_remaining = 0.0
                player.fast_falling = False
                if combat.hp == 0:
                    combat.state = 'dead'
        if self.opened and player.x > 550 * 6 and player.y > point(550, 320)[1]:
            self.complete = True
            clear_input(player)

    def draw(self):
        super().draw()
        for box in self.hazards:
            self.draw_marker(box, (210, 35, 240))
        self.draw_marker(rect(389, 327, 403, 347),
                         (65, 210, 130) if self.checkpoint_active else (240, 210, 40))
        self.draw_marker(self.gate, (60, 190, 230) if self.opened else (60, 40, 220))

    def draw_marker(self, box, color):
        l, b, r, t = box
        p.draw_rectangle(l-self.camera_x, b-self.camera_y,
                         r-self.camera_x, t-self.camera_y, *color, filled=True)


def create_session():
    world = TutorialWorld()
    player = Player()  # DUMMY is the default; no inventory or character switching.
    player.world = world
    player.x, player.y = world.checkpoint
    player.is_grounded = True
    combat = Combat(player)
    combat.enemies = [TutorialEnemy(*entry) for entry in (
        (148, 338, 'melee', (55, 226)),
        (133, 460, 'melee', (25, 192)), (163, 460, 'melee', (25, 192)),
        (240, 460, 'ranged', (210, 283)),
        (397, 280, 'melee', (360, 412)),
        (468, 280, 'melee', (447, 500)), (490, 280, 'melee', (447, 500)),
        (525, 255, 'ranged', (518, 534))) ]
    world.follow(player)
    return world, player, combat


def main(smoke_test=False):
    os.chdir(Path(__file__).resolve().parent)
    p.open_canvas(s.WIDTH, s.HEIGHT)
    try:
        font = p.load_font('C:/Windows/Fonts/malgun.ttf', 20)
        world, player, combat = create_session()
        previous, accumulator, frames = p.get_time(), 0.0, 0
        running = True
        while running:
            for event in p.get_events():
                if event.type == p.SDL_QUIT or (event.type == p.SDL_KEYDOWN and event.key == p.SDLK_ESCAPE):
                    running = False
                elif event.type == p.SDL_KEYDOWN and event.key == p.SDLK_r:
                    world, player, combat = create_session()
                    accumulator = 0.0
                elif not world.complete:
                    handle_character_event(event, player, combat)
            now = p.get_time()
            accumulator += min(now - previous, .25)
            previous = now
            while accumulator >= 1/120:
                if not world.complete:
                    combat.update(1/120)
                    world.update(combat)
                accumulator -= 1/120
            world.follow(player)
            p.clear_canvas()
            world.draw()
            player.draw(world.camera_x, world.camera_y, combat.animation_state, combat.animation_elapsed, combat.attack_facing)
            combat.draw(font, world.camera_x, world.camera_y)
            font.draw(20, s.HEIGHT-30, 'DUMMY 튜토리얼 | A/D 이동 · W 점프/벽점프 · Shift 대시 · S 급강하', (255,255,255))
            font.draw(20, s.HEIGHT-60, 'U 공격 · Space 패링 | 보라색: 함정 · 노란색: 체크포인트 · R 재시작', (255,240,180))
            remaining = sum(enemy.hp > 0 for enemy in combat.enemies)
            text = '튜토리얼 완료! R: 다시 시작' if world.complete else f'남은 적: {remaining} | 모든 적을 처치하면 오른쪽 파란 문이 열립니다.'
            font.draw(20, s.HEIGHT-90, text, (130,230,255))
            p.update_canvas()
            p.delay(.001)
            frames += 1
            if smoke_test and frames >= 5:
                break
    finally:
        p.close_canvas()


if __name__ == '__main__':
    import sys
    main('--smoke-test' in sys.argv)
