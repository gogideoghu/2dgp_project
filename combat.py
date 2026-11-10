"""Flat combat sandbox with character-owned I/J/K skill slots."""
from dataclasses import dataclass
import math
import pico2d as p
import settings as s
from characters import atlas_frame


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
ATTACK_DURATION = s.ATTACK_ANIMATION_DURATION
MAX_HP = 100
PARRY_WINDOW, PARRY_RECOVERY = .18, .35
HIT_STUN, HIT_INVULNERABILITY = .18, .55
DASH_INVULNERABILITY = .10
ENEMY_DAMAGE, ENEMY_HP = 15, 75
MELEE_DISPLAY_HEIGHT = 150
# Crops were measured from melee_enemy.png after transparent-background processing.
MELEE_FRAMES = (
    (134, 625, 188, 275), (428, 625, 203, 271), (714, 625, 204, 276),
    (1008, 625, 240, 268), (1342, 625, 197, 268),
    (54, 312, 282, 313), (423, 312, 427, 313), (860, 312, 402, 313),
    (1268, 312, 283, 313), (133, 14, 229, 298), (473, 16, 297, 296),
    (870, 22, 272, 290), (1261, 12, 313, 180),
)
MELEE_REFERENCE_HEIGHT = 313
RANGED_DISPLAY_HEIGHT = 150
RANGED_FRAMES = (
    (122, 619, 237, 298), (423, 619, 275, 282), (759, 619, 234, 271),
    (1016, 619, 278, 274), (1340, 619, 280, 275),
    (112, 300, 290, 310), (460, 300, 443, 290), (944, 300, 290, 319),
    (1345, 309, 283, 310), (112, 0, 281, 309), (461, 1, 300, 308),
    (891, 1, 379, 308), (1270, 0, 320, 180),
)
RANGED_REFERENCE_HEIGHT = 310
EFFECT_FRAMES = (
    (69, 638, 303, 271), (469, 628, 340, 270), (891, 637, 345, 268), (1368, 659, 252, 223),
    (48, 310, 334, 304), (452, 326, 359, 247), (904, 310, 308, 300), (1342, 327, 265, 241),
    (9, 64, 382, 246), (480, 20, 303, 250), (846, 79, 406, 231), (1346, 35, 280, 222),
)
EFFECT_REFERENCE_HEIGHT = 304
GRAPPLE_HOOK_REFERENCE_HEIGHT = 438
SKILL_KEYS = {p.SDLK_i: 0, p.SDLK_j: 1, p.SDLK_k: 2}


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

    def hurt(self, damage, stun=0.0):
        self.hp = max(0, self.hp - damage)
        if self.hp == 0:
            self.state, self.timer = 'dead', 0.0
        elif stun > 0:
            self.state, self.timer = 'stunned', stun
        else:
            self.state, self.timer = 'hurt', .3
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
        # Weapon/flash width must not shift the body away from its hit box.
        offset = 0.0
        if self.kind == 'ranged' and self.state in ('windup', 'attack', 'recover'):
            anchor = {5: 125, 6: 155, 7: 120, 8: 120}
            index = RANGED_FRAMES.index(frame)
            offset = (frame[2] / 2 - anchor[index]) * display_height / reference
        image.clip_composite_draw(*frame, 0, 'h' if self.facing < 0 else '',
                                  self.x - camera_x + self.facing * offset,
                                  self.y - camera_y + height / 2, width, height)

    def muzzle_position(self):
        # Attack-frame gun tip (local 315, 215), relative to body anchor 155.
        scale = RANGED_DISPLAY_HEIGHT / RANGED_REFERENCE_HEIGHT
        return self.x + self.facing * 160 * scale, self.y + 215 * scale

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
                    muzzle_x, muzzle_y = self.muzzle_position()
                    arena.projectiles.append([muzzle_x, muzzle_y, self.facing * 330])
                    # The attack sheet already includes a correctly oriented flash.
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
    _grapple_hook_image = None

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
        # Every character owns three slots.  Entries are ability IDs or None;
        # this keeps future I/J/K skills out of the input and combat plumbing.
        self.skill_cooldowns = [0.0, 0.0, 0.0]
        self.grapple = None
        self.message = 'U: attack   I/J/K: skills   SPACE: parry   SHIFT: dash   R: restart'

    @property
    def max_hp(self):
        return self.player.character.max_hp

    def equip_character(self, character):
        self.cancel_grapple()
        self.player.equip_character(character)
        self.hp = min(self.hp, self.max_hp)

    def cancel_grapple(self):
        self.grapple = None
        if self.state in ('grapple_cast', 'grapple_pull'):
            self.state, self.elapsed = 'idle', 0.0

    def grapple_source(self, direction=None):
        """World position of tail's casting hand, updated every frame."""
        direction = self.attack_facing if direction is None else direction
        return (self.player.x + direction * s.TAIL_GRAPPLE_HAND_X,
                self.player.y + s.TAIL_GRAPPLE_HAND_Y)

    def use_skill(self, slot):
        """Start the equipped character's skill in an I/J/K slot, if any."""
        skill = self.player.character.skills[slot]
        if skill is None or self.skill_cooldowns[slot] > 0:
            return False
        if skill == 'grapple':
            self.attack_facing = self.player.facing
            source_x, source_y = self.grapple_source(self.attack_facing)
            self.grapple = {
                'phase': 'flying', 'x': source_x, 'y': source_y,
                'direction': self.attack_facing, 'distance': 0.0,
                'timer': s.TAIL_GRAPPLE_DURATION, 'target': None,
            }
            self.skill_cooldowns[slot] = s.TAIL_GRAPPLE_COOLDOWN
            self.state, self.elapsed = 'grapple_cast', 0.0
            self.message = 'GRAPPLE: attach to an enemy or wall. I: cancel'
            return True
        return False

    def handle_event(self, event):
        if event.type != p.SDL_KEYDOWN or event.key in self.player.keys:
            return
        slot = SKILL_KEYS.get(event.key)
        if slot is not None:
            if self.grapple:
                self.cancel_grapple()
                self.message = 'Grapple released.'
                return
            if self.hp and self.state == 'idle' and self.player.dash_remaining <= 0:
                self.use_skill(slot)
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

    def attach_grapple(self, x, y, target=None):
        self.grapple.update(phase='attached', x=x, y=y, target=target,
                            timer=s.TAIL_GRAPPLE_DURATION)
        self.state, self.elapsed = 'grapple_pull', 0.0

    def update_grapple(self, dt):
        grapple = self.grapple
        if not grapple:
            return
        if grapple['phase'] == 'flying':
            # Keep both the chain origin and projectile height aligned with the
            # casting hand.  This prevents a detached-looking chain in air.
            _, grapple['y'] = self.grapple_source(grapple['direction'])
            previous_x = grapple['x']
            distance = s.TAIL_GRAPPLE_SPEED * dt
            grapple['x'] += grapple['direction'] * distance
            grapple['distance'] += distance
            # Enemies are checked before walls so a target in front of a wall
            # can be used as the anchor point.
            for enemy in self.enemies:
                if enemy.hp and abs(enemy.x - grapple['x']) <= s.TAIL_GRAPPLE_HIT_RADIUS and abs(enemy.y + 55 - grapple['y']) <= 90:
                    enemy.hurt(s.TAIL_GRAPPLE_DAMAGE, s.TAIL_GRAPPLE_STUN)
                    self.spawn_effect(enemy.x, enemy.y + 55, 4, 105, .16)
                    self.message = 'GRAPPLE HIT! Enemy staggered.'
                    self.attach_grapple(enemy.x, enemy.y + 55, enemy)
                    return
            if self.player.world:
                for left, bottom, right, top in self.player.world.walls:
                    hit_x = left if grapple['direction'] > 0 else right
                    crossed = ((previous_x <= hit_x <= grapple['x']) if grapple['direction'] > 0
                               else (previous_x >= hit_x >= grapple['x']))
                    if crossed and bottom <= grapple['y'] <= top:
                        self.attach_grapple(hit_x, grapple['y'])
                        return
            if grapple['distance'] >= s.TAIL_GRAPPLE_RANGE:
                self.cancel_grapple()
                self.message = 'Grapple missed.'
            return
        target = grapple['target']
        if target is not None:
            if target.hp == 0:
                self.cancel_grapple()
                return
            grapple['x'], grapple['y'] = target.x, target.y + 55
        grapple['timer'] -= dt
        dx, dy = grapple['x'] - self.player.x, grapple['y'] - (self.player.y + s.COLLISION_HEIGHT * .55)
        length = math.hypot(dx, dy)
        if grapple['timer'] <= 0 or length <= 35:
            self.cancel_grapple()
            self.message = 'Grapple released.'
            return
        step = min(s.TAIL_GRAPPLE_PULL_SPEED * dt, length)
        old_x, old_y = self.player.x, self.player.y
        self.player.x += dx / length * step
        self.player.y += dy / length * step
        self.player.is_grounded = False
        self.player.wall_side = 0
        self.player.vx = dx / length * s.TAIL_GRAPPLE_PULL_SPEED
        self.player.vy = dy / length * s.TAIL_GRAPPLE_PULL_SPEED
        margin = max(self.player.display_width, s.COLLISION_WIDTH) / 2
        world_width = self.player.world.width if self.player.world else s.WIDTH
        self.player.x = max(margin, min(world_width - margin, self.player.x))
        if self.player.world:
            self.player.world.resolve(self.player, old_x, old_y)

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
        self.skill_cooldowns = [max(0.0, cooldown - dt) for cooldown in self.skill_cooldowns]
        self.impact_timer = max(0.0, self.impact_timer - dt)
        for effect in self.effects:
            effect[4] -= dt
        self.effects[:] = [effect for effect in self.effects if effect[4] > 0]
        self.invulnerable = max(0, self.invulnerable - dt)
        # An attack ends at the final hit frame.  The remaining source-sheet
        # frames are recovery poses and are deliberately not played.
        duration = {'attack': ATTACK_DURATION,
                    'parry': PARRY_WINDOW + PARRY_RECOVERY, 'hurt': HIT_STUN,
                    'slam_recovery': s.CHAIN_SLAM_RECOVERY}
        if self.state in duration and self.elapsed >= duration[self.state]:
            self.state, self.elapsed = 'idle', 0.0
        if self.state != 'idle':
            self.player.dash_requested = False
        original_x, original_y = self.player.x, self.player.y
        keys = self.player.keys.copy()
        if self.state in ('parry', 'hurt', 'dead', 'slam', 'slam_recovery', 'grapple_cast', 'grapple_pull'):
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
        self.update_grapple(dt)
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
        if self.grapple:
            hook = self.grapple
            source_x, source_y = self.grapple_source(hook['direction'])
            p.draw_line(source_x-camera_x, source_y-camera_y, hook['x']-camera_x, hook['y']-camera_y,
                        72, 220, 220)
            frame = atlas_frame('tail', 'hook', 0 if hook['phase'] == 'flying' else 1)
            height = 38
            width = frame[2] * height / GRAPPLE_HOOK_REFERENCE_HEIGHT
            angle = (0 if hook['direction'] > 0 else math.pi) if hook['phase'] == 'flying' else math.atan2(hook['y'] - source_y, hook['x'] - source_x)
            self.player.images['atlas'].clip_composite_draw(*frame, angle, '', hook['x']-camera_x,
                                                             hook['y']-camera_y, width, height)
        font.draw(20, 58, f'HP {self.hp}/{self.max_hp}   {self.state.upper()}   {self.weapon.name}', (240, 240, 240))
        font.draw(20, 27, self.message, (230, 230, 230))
