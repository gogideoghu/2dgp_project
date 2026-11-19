"""Standalone DUMMY tutorial. Run: python tutorial.py [--smoke-test]."""
import os
from pathlib import Path

import pico2d as p
import settings as s
from player import Player
from combat import Combat, Enemy, overlaps
from world import World
from controls import handle_character_event, clear_input
from boss import ChainBoss
from inventory import Inventory
from characters import CHARACTERS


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
        self.opened = self.complete = False
        self.inventory = None
        self.checkpoint = point(25, 250)

    @staticmethod
    def remaining_gate_enemies(combat):
        return sum(enemy.hp > 0 for enemy in combat.enemies if enemy.kind != 'chain_boss')

    def update(self, combat):
        player = combat.player
        if self.inventory is None and any(e.kind == 'chain_boss' and e.hp == 0 for e in combat.enemies):
            self.inventory = Inventory(tuple(c for c in CHARACTERS if c.name in ('dummy', 'chain')))
        if not self.opened and self.remaining_gate_enemies(combat) == 0:
            self.opened = True
            self.walls = self.base_walls + tuple(self.chain_walls)
        if any(overlaps(player.get_bb(), hazard) for hazard in self.hazards):
            if combat.hazard_cooldown <= 0 and combat.hp > 0:
                combat.take_damage(15)
                combat.hazard_cooldown = 1.0
        if (self.opened and combat.hp > 0 and all(enemy.hp <= 0 for enemy in combat.enemies)
                and player.x > 550 * 6 and player.y > point(550, 320)[1]):
            self.complete = True
            clear_input(player)

    def draw(self):
        super().draw()
        for box in self.hazards:
            self.draw_marker(box, (210, 35, 240))
        self.draw_marker(self.gate, (60, 190, 230) if self.opened else (60, 40, 220))

    def draw_marker(self, box, color):
        l, b, r, t = box
        p.draw_rectangle(l-self.camera_x, b-self.camera_y,
                         r-self.camera_x, t-self.camera_y, *color, filled=True)


def create_session():
    world = TutorialWorld()
    player = Player()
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
    combat.enemies.append(ChainBoss(world, *point(397, 347)))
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
                if event.type == p.SDL_QUIT:
                    running = False
                elif world.inventory and world.inventory.handle_event(event, player, combat):
                    continue
                elif event.type == p.SDL_KEYDOWN and event.key == p.SDLK_ESCAPE:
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
                if not world.complete and not (world.inventory and world.inventory.is_open):
                    combat.update(1/120)
                    world.update(combat)
                accumulator -= 1/120
            world.follow(player)
            p.clear_canvas()
            world.draw()
            player.draw(world.camera_x, world.camera_y, combat.animation_state, combat.animation_elapsed, combat.attack_facing)
            combat.draw(font, world.camera_x, world.camera_y)
            font.draw(20, s.HEIGHT-30, f'{player.character.name.upper()} 튜토리얼 | A/D 이동 · W 점프/벽점프 · Shift 대시 · S 급강하', (255,255,255))
            font.draw(20, s.HEIGHT-60, 'U 공격 · Space 패링 | 보라색: 함정 · CHAIN: 보스 · R 재시작', (255,240,180))
            remaining = world.remaining_gate_enemies(combat)
            text = '튜토리얼 완료! R: 다시 시작' if world.complete else f'남은 일반 적: {remaining} | 일반 적을 모두 처치하면 파란 문이 열립니다.'
            font.draw(20, s.HEIGHT-90, text, (130,230,255))
            if world.inventory:
                font.draw(20, s.HEIGHT-120, 'CHAIN 해금! Tab: 캐릭터 교체', (130,230,255))
                world.inventory.draw(player, combat, font)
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
