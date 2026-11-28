"""DUMMY tutorial with the diagram's platforms, three traps and CHAIN boss."""
import pico2d as p
import settings as s
from combat import Enemy, overlaps
from world import World
from controls import clear_input
from boss import ChainBoss
from inventory import Inventory
from characters import CHARACTERS
from levels import Level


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
            self.animation_time += dt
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
        self.opened = False
        self.checkpoint = point(25, 250)

    def draw(self):
        super().draw()
        self.draw_spikes(self.hazards)
        self.draw_marker(self.gate, (60, 190, 230) if self.opened else (60, 40, 220))

    def draw_marker(self, box, color):
        l, b, r, t = box
        p.draw_rectangle(l-self.camera_x, b-self.camera_y,
                         r-self.camera_x, t-self.camera_y, *color, filled=True)


class TutorialLevel(Level):
    def __init__(self, play_sound=None):
        super().__init__(TutorialWorld(), play_sound)
        self.player.x, self.player.y = self.world.checkpoint
        self.player.is_grounded = True
        self.combat.enemies = [TutorialEnemy(*entry) for entry in (
            (148, 338, 'melee', (55, 226)),
            (133, 460, 'melee', (25, 192)), (163, 460, 'melee', (25, 192)),
            (240, 460, 'ranged', (210, 283)), (397, 280, 'melee', (360, 412)),
            (468, 280, 'melee', (447, 500)), (490, 280, 'melee', (447, 500)),
            (525, 255, 'ranged', (518, 534)))]
        self.boss = ChainBoss(self.world, *point(397, 347))
        self.combat.enemies.append(self.boss)
        self.world.follow(self.player)

    @property
    def remaining_enemies(self):
        return sum(enemy.hp > 0 for enemy in self.combat.enemies if enemy is not self.boss)

    def update(self, dt):
        super().update(dt)
        self.update_objectives()

    def update_objectives(self):
        world, player, combat = self.world, self.player, self.combat
        if self.inventory is None and self.boss.hp <= 0:
            self.inventory = Inventory(tuple(c for c in CHARACTERS if c.name in ('dummy', 'chain')))
        if not world.opened and self.remaining_enemies == 0:
            world.opened = True
            world.walls = world.base_walls + tuple(world.chain_walls)
        if any(overlaps(player.get_bb(), hazard) for hazard in world.hazards):
            if combat.hazard_cooldown <= 0 and combat.take_damage(15):
                combat.hazard_cooldown = 1.0
        if (world.opened and combat.hp > 0 and self.boss.hp <= 0
                and player.x > 550 * 6 and player.y > point(550, 320)[1]):
            self.complete = True
            clear_input(player)

    def draw(self, font):
        super().draw(font)
        font.draw(20, s.HEIGHT-30, f'{self.player.character.name.upper()} 튜토리얼   A/D 이동 · W 점프/벽점프 · Shift 대시 · S 급강하', (255,255,255))
        font.draw(20, s.HEIGHT-60, 'U 공격 · Space 패링      R 재시작 · Esc 메인 메뉴', (255,240,180))
        goal = '튜토리얼 완료!   R 다시 시작 · Esc 메인 메뉴' if self.complete else f'남은 일반 적 {self.remaining_enemies}   ·   일반 적을 모두 처치하면 파란 문이 열립니다.'
        font.draw(20, s.HEIGHT-90, goal, (130,230,255))
        if self.inventory:
            font.draw(20, s.HEIGHT-120, 'CHAIN 해금!   Tab 캐릭터 교체', (130,230,255))
