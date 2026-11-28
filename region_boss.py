"""Boss patterns for the workshop, surveillance lab and power station."""
import pico2d as p
from boss import BossEnemy
from combat import forward_box, overlaps
from settings import GROUND_Y


class RegionBoss(BossEnemy):
    max_hp = 320

    def __init__(self, world, x, name):
        super().__init__(world, x, GROUND_Y, name)
        self.name = name
        self.attack_pose = {'tail':'piercing_dash', 'shadow':'execution_cut', 'shock':'charge_orb'}[name]

    def update(self, dt, arena):
        if not self.hp or not arena.hp:
            return
        a = self.actor
        a.x, a.y = self.x, self.y
        self.timer -= dt
        self.animation_time += dt
        speed = 0
        player = arena.player
        if self.state in ('stunned', 'hurt', 'recover'):
            if self.timer <= 0:
                self.set_state('idle')
        elif self.state == 'windup':
            if self.timer <= 0:
                self.set_state('attack', .31)
                self.hit = False
                if self.name == 'shock':
                    arena.projectiles.append([self.x+self.facing*40,self.y+68,self.facing*360,10])
        elif self.state == 'attack':
            speed = {'tail':700,'shadow':500,'shock':0}[self.name]*self.facing
            if self.name != 'shock' and not self.hit:
                box = forward_box(self.x, self.y, self.facing, 104)
                if overlaps(box, player.get_bb()) and not arena.blocked(self.x, player.x, box[1], box[3]):
                    self.hit = True
                    arena.receive_hit(self, damage=14)
            if self.timer <= 0 and self.state == 'attack':
                self.set_state('recover', 1.10)
        elif arena.cloak <= 0:
            dx = player.x-self.x
            self.facing = 1 if dx >= 0 else -1
            if abs(dx) < (480 if self.name == 'shock' else 280):
                self.set_state('windup', .78)
            else:
                self.set_state('chase')
                speed = 180*self.facing
        else:
            self.set_state('idle')
        a.facing = self.facing
        a.update(dt, forced_vx=speed)
        self.x, self.y = a.x, a.y

    def draw_sprite(self, cx, cy):
        pose = self.attack_pose if self.state in ('windup','attack') else self.state
        time = self.animation_time + (.22 if self.state == 'attack' else 0)
        self.actor.x, self.actor.y = self.x, self.y
        self.actor.draw(cx, cy, pose, time, self.facing,
                        opacity=105 if self.name == 'shadow' and self.state == 'windup' else 255)
        if self.state == 'windup':
            p.draw_rectangle(self.x-cx-5,self.y-cy+150,self.x-cx+5,self.y-cy+172,255,182,73,filled=True)

