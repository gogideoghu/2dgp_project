"""Flat combat sandbox. All values are provisional; no equipment UI yet."""
from dataclasses import dataclass
import pico2d as p
import settings as s


@dataclass(frozen=True)
class Weapon:
    name: str = 'Test sword'
    damage: int = 25
    defense: int = 0
    attacks_per_second: float = 2
    reach: float = 100
    windup: float = .10
    active: float = .12
    move_multiplier: float = .4


WEAPON = Weapon()
MAX_HP = 100
PARRY_WINDOW, PARRY_RECOVERY = .18, .35
HIT_STUN, HIT_INVULNERABILITY = .18, .55
DASH_INVULNERABILITY = .10
ENEMY_DAMAGE, ENEMY_HP = 15, 75
MELEE_DISPLAY_HEIGHT = 150
# Crops were measured from melee_enemy.png after transparent-background processing.
MELEE_FRAMES = (
    (134, 625, 188, 275), (428, 625, 203, 271), (714, 625, 204, 276),
    (1008, 625, 334, 268), (1342, 625, 197, 268),
    (54, 312, 282, 313), (423, 312, 416, 313), (839, 312, 419, 313),
    (1258, 312, 283, 313), (133, 14, 229, 298), (473, 16, 297, 296),
    (870, 22, 272, 290), (1261, 12, 313, 300),
)
MELEE_REFERENCE_HEIGHT = 313
RANGED_DISPLAY_HEIGHT = 150
RANGED_FRAMES = (
    (122, 619, 217, 298), (339, 619, 339, 282), (678, 619, 309, 271),
    (1016, 619, 339, 274), (1355, 619, 257, 275),
    (112, 309, 284, 310), (460, 309, 387, 277), (847, 309, 379, 304),
    (1345, 309, 283, 310), (112, 0, 281, 309), (461, 1, 300, 308),
    (891, 1, 379, 308), (1270, 0, 320, 309),
)
RANGED_REFERENCE_HEIGHT = 310
EFFECT_FRAMES = (
    (69, 638, 303, 271), (469, 628, 340, 270), (891, 637, 345, 268), (1368, 659, 252, 223),
    (48, 310, 334, 304), (452, 326, 359, 247), (904, 310, 308, 300), (1342, 327, 265, 241),
    (9, 64, 382, 246), (480, 20, 303, 250), (846, 79, 406, 231), (1346, 35, 280, 222),
)
EFFECT_REFERENCE_HEIGHT = 304


def overlaps(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def forward_box(x, y, facing, reach):
    return (x, y + 20, x + reach, y + 115) if facing > 0 else (x - reach, y + 20, x, y + 115)


class Enemy:
    _melee_image = None
    _ranged_image = None

    def __init__(self, x, kind):
        self.x, self.y, self.kind = x, s.GROUND_Y, kind
        self.hp = ENEMY_HP
        self.state, self.timer = 'idle', 0.0
        self.facing = -1
        self.hit = False
        self.animation_time = 0.0

    def get_bb(self):
        return self.x - 23, self.y, self.x + 23, self.y + 110

    def hurt(self, damage):
        self.hp = max(0, self.hp - damage)
        self.state = 'dead' if self.hp == 0 else 'hurt'
        self.timer = .3
        self.animation_time = 0.0

    def set_state(self, state, timer=0.0):
        if self.state != state:
            self.animation_time = 0.0
        self.state, self.timer = state, timer

    def sprite_frame(self):
        frames = RANGED_FRAMES if self.kind == 'ranged' else MELEE_FRAMES
        if self.state == 'dead':
            return frames[12]
        if self.state == 'hurt':
            return frames[10]
        if self.state == 'stunned':
            return frames[9]
        if self.state == 'windup':
            return frames[5]
        if self.state == 'attack':
            return frames[6]
        if self.state == 'recover':
            return frames[7 if self.animation_time < .32 else 8]
        if self.state == 'chase':
            return frames[1 + int(self.animation_time * 10) % 4]
        return frames[0]

    def draw_sprite(self, camera_x, camera_y):
        if self.kind == 'ranged':
            if Enemy._ranged_image is None:
                Enemy._ranged_image = p.load_image(str(s.IMAGE_PATH.parent / 'ranged_enemy.png'))
            image, display_height, reference = Enemy._ranged_image, RANGED_DISPLAY_HEIGHT, RANGED_REFERENCE_HEIGHT
        else:
            if Enemy._melee_image is None:
                Enemy._melee_image = p.load_image(str(s.IMAGE_PATH.parent / 'melee_enemy.png'))
            image, display_height, reference = Enemy._melee_image, MELEE_DISPLAY_HEIGHT, MELEE_REFERENCE_HEIGHT
        frame = self.sprite_frame()
        width = frame[2] * display_height / reference
        height = frame[3] * display_height / reference
        image.clip_composite_draw(*frame, 0, 'h' if self.facing < 0 else '',
                                  self.x - camera_x, self.y - camera_y + height / 2, width, height)

    def update(self, dt, arena):
        if self.hp == 0 or arena.hp == 0:
            return
        self.timer -= dt
        self.animation_time += dt
        if self.state in ('hurt', 'stunned', 'recover'):
            if self.timer <= 0:
                self.set_state('idle')
            return
        if self.state == 'windup':
            if self.timer <= 0:
                self.set_state('attack', .12)
                self.hit = False
                if self.kind == 'ranged':
                    arena.projectiles.append([self.x, self.y + 65, self.facing * 330])
                    arena.spawn_effect(self.x + self.facing * 55, self.y + 70, 10, 110, .12)
            return
        if self.state == 'attack':
            if (self.kind == 'melee' and not self.hit and overlaps(forward_box(self.x, self.y, self.facing, 85), arena.player.get_bb())
                    and not arena.blocked(self.x, arena.player.x, self.y+20, self.y+115)):
                self.hit = True
                arena.receive_hit(self)
            if self.state == 'attack' and self.timer <= 0:
                self.set_state('recover', .65)
            return
        distance = arena.player.x - self.x
        self.facing = 1 if distance >= 0 else -1
        reach = 380 if self.kind == 'ranged' else 75
        if abs(distance) > 550:
            self.set_state('idle')
        elif abs(distance) > reach:
            self.set_state('chase')
            old_x = self.x
            self.x += self.facing * 100 * dt
            if arena.player.world:
                for left, bottom, right, top in arena.player.world.walls:
                    if self.y < top and self.y + 110 > bottom:
                        if old_x + 23 <= left < self.x + 23:
                            self.x = left - 23
                        elif old_x - 23 >= right > self.x - 23:
                            self.x = right + 23
        else:
            self.set_state('windup', .65)


class Combat:
    _effects_image = None

    def __init__(self, player):
        self.player = player
        self.weapon = WEAPON
        self.hp = player.character.max_hp
        self.state, self.elapsed = 'idle', 0.0
        self.invulnerable = 0.0
        self.attack_facing = 1
        self.hit_targets = set()
        self.enemies = [Enemy(930, 'melee'), Enemy(240, 'ranged')]
        self.projectiles = []
        self.effects = []
        self.impact_box = None
        self.impact_timer = 0.0
        self.message = 'U: attack   SPACE: parry   SHIFT: dash   R: restart'

    @property
    def max_hp(self):
        return self.player.character.max_hp

    def equip_character(self, character):
        self.player.equip_character(character)
        self.hp = min(self.hp, self.max_hp)

    def handle_event(self, event):
        if event.type != p.SDL_KEYDOWN or event.key in self.player.keys:
            return
        if self.hp == 0 or self.state != 'idle' or self.player.dash_remaining > 0:
            return
        if event.key == p.SDLK_u:
            self.state, self.elapsed = 'attack', 0.0
            self.attack_facing = self.player.facing
            self.hit_targets.clear()
            if not self.player.is_grounded:
                if self.player.character.name == 'tail':
                    self.player.wall_side = 0
                    self.player.wall_release = s.WALL_JUMP_RELEASE
                    self.player.fast_falling = False
                    self.player.vy = (2 * s.GRAVITY * s.TAIL_ATTACK_RISE) ** .5
                elif self.player.character.name == 'chain':
                    self.state = 'slam'
                    self.player.wall_side = 0
                    self.player.fast_falling = True
                    self.player.air_boost = 0.0
                    self.player.vy = -s.CHAIN_SLAM_SPEED
        elif event.key == p.SDLK_SPACE:
            self.state, self.elapsed = 'parry', 0.0

    def attack_box(self):
        return forward_box(self.player.x, self.player.y, self.attack_facing, self.weapon.reach)

    def spawn_effect(self, x, y, frame=0, size=110, duration=.16):
        self.effects.append([x, y, frame, size, duration])

    def blocked(self, x1, x2, bottom, top):
        if not self.player.world:
            return False
        return any(overlaps((min(x1, x2), bottom, max(x1, x2), top), wall)
                   for wall in self.player.world.walls)

    def land_slam(self):
        x, y = self.player.x, self.player.y
        radius = s.CHAIN_SLAM_RADIUS
        self.impact_box = (x-radius, y, x+radius, y+95)
        self.impact_timer = .25
        for enemy in self.enemies:
            if enemy.hp and overlaps(self.impact_box, enemy.get_bb()) and not self.blocked(x, enemy.x, y+1, y+95):
                enemy.hurt(s.CHAIN_SLAM_DAMAGE)
                self.spawn_effect(enemy.x, enemy.y + 55, 1, 150, .22)
        self.state, self.elapsed = 'slam_recovery', 0.0

    def attack_active(self):
        return self.state == 'attack' and self.weapon.windup <= self.elapsed < self.weapon.windup + self.weapon.active

    def receive_hit(self, enemy=None):
        if self.hp == 0 or self.invulnerable > 0:
            return
        if self.state == 'parry' and self.elapsed < PARRY_WINDOW:
            self.state, self.elapsed = 'idle', 0.0
            self.invulnerable = .15
            self.message = 'PARRY! Counterattack now.'
            if enemy:
                enemy.state, enemy.timer = 'stunned', .9
                self.spawn_effect(self.player.x, self.player.y + 70, 4, 140, .20)
            return
        if self.player.dash_remaining > s.DASH_DURATION - DASH_INVULNERABILITY:
            return
        self.hp = max(0, self.hp - max(1, ENEMY_DAMAGE - self.weapon.defense))
        self.state, self.elapsed = ('dead' if self.hp == 0 else 'hurt'), 0.0
        self.invulnerable = HIT_INVULNERABILITY
        self.player.dash_remaining = 0.0
        self.spawn_effect(self.player.x, self.player.y + 70, 0, 115, .16)
        self.message = 'Defeated. Press R to restart.' if self.hp == 0 else 'HIT!'

    def update(self, dt):
        self.elapsed += dt
        self.impact_timer = max(0.0, self.impact_timer - dt)
        for effect in self.effects:
            effect[4] -= dt
        self.effects[:] = [effect for effect in self.effects if effect[4] > 0]
        self.invulnerable = max(0, self.invulnerable - dt)
        duration = {'attack': 1 / self.weapon.attacks_per_second,
                    'parry': PARRY_WINDOW + PARRY_RECOVERY, 'hurt': HIT_STUN,
                    'slam_recovery': s.CHAIN_SLAM_RECOVERY}
        if self.state in duration and self.elapsed >= duration[self.state]:
            self.state, self.elapsed = 'idle', 0.0
        if self.state != 'idle':
            self.player.dash_requested = False
        original_x, original_y = self.player.x, self.player.y
        keys = self.player.keys.copy()
        if self.state in ('parry', 'hurt', 'dead', 'slam', 'slam_recovery'):
            self.player.keys.difference_update((p.SDLK_a, p.SDLK_d))
            self.player.jump_requested = False
            self.player.fast_fall_requested = False
        if self.state == 'slam':
            self.player.vy = min(self.player.vy, -s.CHAIN_SLAM_SPEED)
        self.player.update(dt)
        self.player.keys = keys
        if self.state == 'slam' and self.player.is_grounded:
            self.land_slam()
        if self.state == 'attack':
            self.player.x = original_x + (self.player.x - original_x) * self.weapon.move_multiplier
            if self.player.world:
                self.player.world.resolve(self.player, original_x, original_y)
        if self.attack_active():
            for enemy in self.enemies:
                if (enemy.hp and enemy not in self.hit_targets and overlaps(self.attack_box(), enemy.get_bb())
                        and not self.blocked(self.player.x, enemy.x, self.player.y+20, self.player.y+115)):
                    enemy.hurt(self.weapon.damage)
                    self.hit_targets.add(enemy)
                    self.spawn_effect(enemy.x, enemy.y + 60, 0, 120, .18)
        for enemy in self.enemies:
            enemy.update(dt, self)
        for shot in self.projectiles[:]:
            old_x = shot[0]
            shot[0] += shot[2] * dt
            if self.blocked(min(old_x, shot[0])-8, max(old_x, shot[0])+8, shot[1]-5, shot[1]+5):
                self.projectiles.remove(shot)
                continue
            if overlaps((shot[0]-8, shot[1]-5, shot[0]+8, shot[1]+5), self.player.get_bb()):
                self.receive_hit()
                self.projectiles.remove(shot)
            elif shot[0] < 0 or shot[0] > (self.player.world.width if self.player.world else s.WIDTH):
                self.projectiles.remove(shot)

    def draw(self, font, camera_x=0, camera_y=0):
        def rectangle(left, bottom, right, top, *args, **kwargs):
            p.draw_rectangle(left-camera_x, bottom-camera_y, right-camera_x, top-camera_y, *args, **kwargs)
        for enemy in self.enemies:
            if not enemy.hp:
                continue
            color = (240, 170, 60) if enemy.state == 'windup' else (155, 65, 70)
            if enemy.state in ('hurt', 'stunned'):
                color = (160, 180, 240)
            if enemy.kind in ('melee', 'ranged'):
                enemy.draw_sprite(camera_x, camera_y)
            else:
                rectangle(*enemy.get_bb(), *color, filled=True)
            rectangle(enemy.x-25, enemy.y+125, enemy.x-25+50*enemy.hp/ENEMY_HP, enemy.y+131, 220, 70, 70, filled=True)
            font.draw(enemy.x-30-camera_x, enemy.y+148-camera_y, enemy.kind, (230, 230, 230))
            if enemy.state == 'attack' and enemy.kind == 'melee':
                rectangle(*forward_box(enemy.x, enemy.y, enemy.facing, 85), 255, 80, 60)
        for x, y, _ in self.projectiles:
            rectangle(x-8, y-5, x+8, y+5, 240, 180, 60, filled=True)
        if self.effects:
            if Combat._effects_image is None:
                Combat._effects_image = p.load_image(str(s.IMAGE_PATH.parent / 'combat_effects.png'))
            for x, y, index, size, _ in self.effects:
                frame = EFFECT_FRAMES[index]
                width = frame[2] * size / EFFECT_REFERENCE_HEIGHT
                height = frame[3] * size / EFFECT_REFERENCE_HEIGHT
                Combat._effects_image.clip_draw(*frame, x-camera_x, y-camera_y, width, height)
        if self.attack_active():
            rectangle(*self.attack_box(), 240, 230, 140)
        if self.state == 'slam':
            rectangle(*self.player.get_bb(), 255, 180, 70)
        if self.impact_timer > 0:
            rectangle(*self.impact_box, 255, 180, 70)
        if self.state == 'parry' and self.elapsed < PARRY_WINDOW:
            rectangle(*self.player.get_bb(), 80, 200, 255)
        font.draw(20, 58, f'HP {self.hp}/{self.max_hp}   {self.state.upper()}   {self.weapon.name}', (240, 240, 240))
        font.draw(20, 27, self.message, (230, 230, 230))
