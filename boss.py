"""CHAIN boss using the same collision, jump, wall-slide and dash as players."""
import pico2d as p
import settings as s
from characters import CHARACTERS
from player import Player
from combat import Enemy


class ChainBoss(Enemy):
    max_hp = 450

    def __init__(self, world, x, y):
        super().__init__(x, 'chain_boss')
        self.hp = self.max_hp
        self.actor = Player()
        self.actor.equip_character(next(c for c in CHARACTERS if c.name == 'chain'))
        self.actor.world = world
        self.actor.x, self.actor.y = x, y
        self.actor.is_grounded = True
        self.y = y
        self.state = 'waiting'
        self.elapsed = 0.0
        self.cycles = 0
        self.target = None

    def phase(self, state):
        self.state, self.elapsed = state, 0.0

    def choose_height(self):
        a = self.actor
        pillars = [w for w in a.world.walls if 80 <= w[2]-w[0] <= 180
                   and w[1] == s.GROUND_Y and w[3] > s.GROUND_Y+250
                   and w[0] > 2100]
        self.target = min(pillars, key=lambda w: abs((w[0]+w[2])/2-a.x))

    def update(self, dt, arena):
        if not self.hp or not arena.hp:
            return
        a = self.actor
        a.keys.clear()
        self.elapsed += dt
        if self.state == 'waiting':
            if abs(arena.player.x-self.x) < 650 and abs(arena.player.y-self.y) < 900:
                self.choose_height()
                self.phase('climb')
            return
        if self.state in ('hurt', 'stunned'):
            self.timer -= dt
            if self.timer <= 0:
                self.choose_height()
                self.phase('climb')
        elif self.state == 'climb':
            left, bottom, right, top = self.target
            center = (left+right)/2
            direction = 1 if center > a.x else -1
            a.keys.add(p.SDLK_d if direction > 0 else p.SDLK_a)
            if a.is_grounded and a.y >= top-2 and left-24 <= a.x <= right+24:
                self.phase('windup')
            elif a.is_grounded or (a.wall_side and a.wall_release <= 0):
                a.jump_requested = True
            elif a.vy < 80 and a.air_jump_available and not a.wall_side:
                a.jump_requested = True
            if abs(center-a.x) > 240 and a.is_grounded and a.cooldown <= 0:
                a.dash_requested = True
        elif self.state == 'windup':
            if self.elapsed >= .65:
                a.jump_requested = True
                a.facing = 1 if arena.player.x > a.x else -1
                self.phase('leap')
        elif self.state == 'leap':
            direction = 1 if arena.player.x > a.x else -1
            a.keys.add(p.SDLK_d if direction > 0 else p.SDLK_a)
            if .10 < self.elapsed < .14 and abs(arena.player.x-a.x) > 160:
                a.dash_requested = True
            if self.elapsed > .42:
                a.dash_remaining = 0
                a.air_boost = 0
                a.wall_side = 0
                a.fast_falling = True
                self.phase('slam')
        elif self.state == 'slam':
            a.vy = -s.CHAIN_SLAM_SPEED
            a.wall_side = 0
        elif self.state == 'slam_recovery' and self.elapsed > .8:
            self.cycles += 1
            self.choose_height()
            self.phase('climb')
        a.update(dt)
        self.x, self.y, self.facing = a.x, a.y, a.facing
        if self.state == 'slam' and a.is_grounded:
            self.phase('slam_recovery')
            arena.spawn_effect(self.x, self.y+30, 10, 240, .3)
            if (abs(arena.player.x-self.x) < s.CHAIN_SLAM_RADIUS
                    and abs(arena.player.y-self.y) < 90
                    and not arena.blocked(self.x, arena.player.x, self.y+5, self.y+70)):
                arena.receive_hit(self)

    def draw_sprite(self, camera_x, camera_y):
        state = self.state if self.state in ('slam', 'slam_recovery', 'hurt') else 'idle'
        self.actor.draw(camera_x, camera_y, state, self.elapsed, self.facing)
