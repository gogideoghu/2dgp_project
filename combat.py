"""Flat combat sandbox with character-owned I/J/K skill slots."""
from dataclasses import dataclass
import math
import pico2d as p
import settings as s
import ui_art as art
from characters import atlas_frame, GROUND_SWINGS
from sprite_motion import draw_pose
from controls import handle_combat, update_action_buffer, HORIZONTAL_KEYS, SKILL_KEYS
from vessel_skills import VesselSkills, SKILLS
from gauntlet import GauntletSkills, advance_throw
from visibility import clear_sight, player_eye


@dataclass(frozen=True)
class Weapon:
    name: str = 'Test sword'
    damage: int = s.BASIC_ATTACK_DAMAGE
    defense: int = 0
    attacks_per_second: float = 2
    reach: float = 100
    windup: float = s.BASIC_ATTACK_WINDUP
    active: float = .12
    move_multiplier: float = .4


WEAPON = Weapon()
ATTACK_DURATION = s.ATTACK_ANIMATION_DURATION
OUT_OF_COMBAT_DELAY = 4.0
MAX_HP = 50
PARRY_WINDOW, PARRY_RECOVERY = s.PARRY_WINDOW, s.PARRY_RECOVERY
PARRY_SUCCESS_DURATION = .24
# Leave a few simulation ticks for the windup-to-hit state transition.
PARRY_CUE_LEAD = PARRY_WINDOW * .8
SHOT_SPEED = 330
HIT_STUN, HIT_INVULNERABILITY = .18, .55
ENEMY_DAMAGE, ENEMY_HP = 15, 75
MELEE_DISPLAY_HEIGHT = 150
# Bottom-left crops include the planted foot throughout the walk cycle.
MELEE_FRAMES = (
    (132, 618, 192, 284), (426, 622, 208, 276), (712, 618, 208, 285),
    (1006, 623, 241, 272), (1330, 618, 212, 278),
    (52, 307, 286, 290), (421, 309, 432, 263), (883, 309, 377, 255),
    (1264, 307, 279, 272), (156, 13, 208, 287), (528, 15, 233, 276),
    (867, 21, 279, 202), (1259, 10, 317, 180),
)
MELEE_REFERENCE_HEIGHT = 313
RANGED_DISPLAY_HEIGHT = 150
RANGED_FRAMES = (
    (120, 617, 239, 302), (420, 618, 271, 286), (715, 618, 275, 283),
    (1015, 620, 287, 276), (1333, 617, 282, 280),
    (112, 300, 290, 310), (460, 300, 443, 290), (900, 300, 334, 318),
    (1344, 299, 286, 292), (129, 0, 266, 295), (521, 0, 242, 288),
    (889, 0, 319, 227), (1263, 0, 330, 180),
)
RANGED_REFERENCE_HEIGHT = 310
ENEMY_DEFEAT_DURATION = .48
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


def contact_delay(arena, x, facing, reach, bottom, top, speed=0):
    """Time for the front of a hitbox to reach the player's current position."""
    left, low, right, high = arena.player.get_bb()
    if top <= low or bottom >= high or (right < x if facing > 0 else left > x):
        return math.inf
    edge = left if facing > 0 else right
    if arena.blocked(x, max(x, edge) if facing > 0 else min(x, edge), bottom, top):
        return math.inf
    gap = max(0, (edge-x)*facing - reach)
    return gap/speed if speed else (math.inf if gap else 0.)


def shot_delay(arena, x, y, vx):
    facing = 1 if vx > 0 else -1
    return contact_delay(arena, x-8*facing, facing, 16, y-5, y+5, abs(vx))


def draw_parry_cue(x, y, delay):
    if not 0 <= delay <= PARRY_CUE_LEAD:
        return
    pulse = math.sin(math.pi * delay / PARRY_CUE_LEAD)
    radius = round(9 + 9*pulse)
    x, y = round(x), round(y)
    for dy in range(-radius, radius+1):
        width = round(radius * (1-abs(dy)/radius)**4)
        p.draw_line(x-width-1, y+dy, x+width+1, y+dy, 235, 160, 63)
        p.draw_line(x-width, y+dy, x+width, y+dy, 255, 247, 201)


class Enemy:
    ignores_hit_stun = False
    _melee_image = None
    _ranged_image = None

    def __init__(self, x, kind):
        self.x, self.y, self.kind = x, s.GROUND_Y, kind
        self.hp = ENEMY_HP
        self.hit_flash, self.hp_before_hit = 0., self.hp
        self.state, self.timer = 'idle', 0.0
        self.facing = -1
        self.hit = False
        self.fall_speed = None
        self.animation_time = 0.0
        self.reacquire_delay = 0.
        self.player_visible = True
        self.grabbed_by = self.throw_velocity = None

    @property
    def controller(self):
        return self

    def get_bb(self):
        return self.x - 23, self.y, self.x + 23, self.y + 110

    def hurt(self, damage, stun=0.0):
        if self.hp > 0 and damage > 0:
            self.hit_flash, self.hp_before_hit = .32, self.hp
        self.hp = max(0, self.hp - damage)
        if self.hp == 0:
            self.state, self.timer = 'dead', 0.0
            if self.grabbed_by:
                self.grabbed_by.cancel_gauntlet()
            self.throw_velocity = None
        elif self.grabbed_by:
            return
        elif self.ignores_hit_stun or stun is None:
            return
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
            return frames[11 if self.animation_time < .14 else 12]
        if self.state == 'hurt':
            return frames[10]
        if self.state in ('stunned', 'grabbed'):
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
        # Weapon/flash width must not shift the body away from its hit box.
        anchor = frame[2] / 2
        if self.state in ('windup', 'attack', 'recover'):
            if self.kind == 'ranged':
                anchor = (125, 155, 164, 120)[RANGED_FRAMES.index(frame)-5]
            else:
                anchor = (178, 155, 117, 164)[MELEE_FRAMES.index(frame)-5]
        draw_pose(image, frame, reference, (0, 0, *frame[2:]), (anchor, 0),
                  self.x-camera_x, self.y-camera_y, display_height, self.facing,
                  self.kind, self.state, self.animation_time)

    @property
    def targets_player(self):
        return self.hp > 0 and self.player_visible and self.state in ('chase', 'windup', 'attack', 'recover')

    def sees_player(self, player):
        if player.world is None:
            return True
        left, bottom, right, top = self.get_bb()
        return clear_sight(player_eye(player), (left+right)/2, (bottom+top)/2, player.world.walls)

    def muzzle_position(self):
        # Attack-frame gun tip (local 315, 215), relative to body anchor 155.
        scale = RANGED_DISPLAY_HEIGHT / RANGED_REFERENCE_HEIGHT
        return self.x + self.facing * 160 * scale, self.y + 215 * scale

    def time_to_hit(self, arena):
        if self.state != 'windup':
            return math.inf
        if self.kind == 'ranged':
            x, y = self.muzzle_position()
            if arena.blocked(self.x, x, y-5, y+5):
                return math.inf
            return self.timer + shot_delay(arena, x, y, self.facing*SHOT_SPEED)
        return self.timer + contact_delay(arena, self.x, self.facing, 85, self.y+20, self.y+115)

    def update(self, dt, arena):
        if self.hp == 0:
            self.animation_time = min(ENEMY_DEFEAT_DURATION, self.animation_time + dt)
            return
        if arena.hp == 0:
            return
        if self.fall_speed is not None:
            floor = s.GROUND_Y
            walls = arena.player.world.walls if arena.player.world else ()
            for left, _, right, top in walls:
                if left < self.x+23 and right > self.x-23 and top <= self.y:
                    floor = max(floor, top)
            self.fall_speed += s.GRAVITY * dt
            self.y = max(floor, self.y-self.fall_speed*dt)
            if self.y == floor:
                self.fall_speed = None
        self.timer -= dt
        self.animation_time += dt
        self.player_visible = self.sees_player(arena.player)
        if self.state in ('hurt', 'stunned', 'recover'):
            if self.timer <= 0:
                self.set_state('idle')
            return
        if arena.cloak > 0 or arena.state == 'shadow_step':
            self.reacquire_delay = .42
            self.set_state('idle')
            return
        if self.reacquire_delay > 0:
            self.reacquire_delay -= dt
            return
        if not self.player_visible:
            self.set_state('idle')
            return
        if self.state == 'windup':
            if self.timer <= 0:
                self.set_state('attack', .12)
                self.hit = False
                if self.kind == 'ranged':
                    muzzle_x, muzzle_y = self.muzzle_position()
                    if not arena.blocked(self.x, muzzle_x, muzzle_y-5, muzzle_y+5):
                        arena.projectiles.append([muzzle_x, muzzle_y, self.facing * SHOT_SPEED])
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
        self.choose_action(dt, arena)

    def choose_action(self, dt, arena):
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


class CharacterSkills(GauntletSkills):
    """Skill execution shared by input and AI. Each owner supplies its targets."""
    def init_skills(self):
        self.init_gauntlet()
        self.chain_rise_target = self.chain_slam_target = None
        self.chain_dash_targets = set()
        self.chain_pushes = []
        self.chain_walls = []
        self.skill_world = self.player.world

    def start_basic_attack(self):
        self.state, self.elapsed = 'attack', 0.
        self.attack_facing = self.player.facing
        self.attack_offhand = self.player.character.name == 'gauntlet' and self.next_offhand
        if self.player.character.name == 'gauntlet':
            self.next_offhand = not self.next_offhand
        self.hit_targets.clear()

    def attack_active(self):
        return self.state == 'attack' and self.weapon.windup <= self.elapsed < self.weapon.windup + self.weapon.active

    def step_basic_attack(self):
        if self.attack_active():
            self.strike(self.weapon.reach, self.weapon.damage + 18 * getattr(self, 'ambush', False))

    def forward_targets(self, reach):
        x, y = self.player.x, self.player.y
        box = forward_box(x, y, self.attack_facing, reach)
        return (enemy for enemy in self.enemies if enemy.hp and overlaps(box, enemy.get_bb())
                and not self.blocked(x, enemy.x, box[1], box[3]))

    def strike(self, reach, damage):
        for enemy in self.forward_targets(reach):
            if enemy not in self.hit_targets:
                self.hit_targets.add(enemy)
                self.deal_damage(enemy, damage)
                self.spawn_effect(enemy.x, enemy.y+60, 0, 120, .18)

    def start_chain_skill(self, slot):
        skill = self.player.character.skills[slot]
        self.update_chain_walls(0)
        if self.skill_cooldowns[slot] > 0:
            return False
        if skill == 'chain_rise':
            self.attack_facing = self.player.facing
            self.state, self.elapsed = 'chain_rise', 0.0
            self.hit_targets.clear()
            self.player.vy, self.player.is_grounded = s.CHAIN_RISE_SPEED, False
            self.chain_rise_target = None
            self.skill_cooldowns[slot] = s.CHAIN_RISE_COOLDOWN
        elif skill == 'chain_dash':
            self.attack_facing = self.player.facing
            self.state, self.elapsed = 'chain_dash', 0.0
            self.chain_dash_targets.clear()
            self.chain_pushes.clear()
            self.skill_cooldowns[slot] = s.CHAIN_DASH_COOLDOWN
        elif skill == 'chain_wall':
            if not self.player.is_grounded:
                return False
            self.attack_facing = self.player.facing
            self.state, self.elapsed = 'chain_wall', 0.0
            self.spawn_chain_wall()
            self.skill_cooldowns[slot] = s.CHAIN_WALL_COOLDOWN
        else:
            return False
        self.message = {'chain_rise': 'CHAIN RISE!', 'chain_dash': 'CHAIN DASH!',
                        'chain_wall': 'CHAIN WALL!'}[skill]
        return True


    def start_slam(self):
        self.hit_targets.clear()
        self.state, self.elapsed = 'slam', 0.0
        self.player.wall_side = self.player.air_boost = 0
        self.player.fast_falling = True
        self.player.vy = -s.CHAIN_SLAM_SPEED

    def step_chain_skill(self, dt):
        if self.state == 'chain_rise':
            self.update_chain_rise()
        if self.state == 'chain_dash':
            dash_x = self.player.x
            self.player.x += self.attack_facing * s.CHAIN_DASH_SPEED * dt
            if self.player.world:
                self.player.world.resolve(self.player, dash_x, self.player.y)
            self.update_chain_dash(dt)
        if self.state == 'slam':
            self.update_chain_slam_grab()
        if self.state == 'slam' and self.player.is_grounded:
            self.land_slam()

    def land_slam(self):
        x, y = self.player.x, self.player.y
        radius = s.CHAIN_SLAM_RADIUS
        self.impact_box = (x-radius, y, x+radius, y+95)
        self.impact_timer = .25
        for enemy in self.enemies:
            if enemy.hp and overlaps(self.impact_box, enemy.get_bb()) and not self.blocked(x, enemy.x, y+1, y+95):
                self.deal_damage(enemy, s.CHAIN_SLAM_DAMAGE)
                self.spawn_effect(enemy.x, enemy.y + 55, 1, 150, .22)
        if self.state == 'slam':
            self.state, self.elapsed = 'slam_recovery', 0.0
        self.chain_slam_target = self.chain_rise_target = None

    def cancel_chain_skills(self, clear_walls=False):
        self.chain_rise_target = self.chain_slam_target = None
        self.chain_pushes.clear()
        self.chain_dash_targets.clear()
        if self.state in ('chain_rise', 'chain_dash', 'chain_wall'):
            self.state, self.elapsed = 'idle', 0.0
        if clear_walls:
            for wall in self.chain_walls[:]:
                self.remove_chain_wall(wall)

    def remove_chain_wall(self, wall):
        world, bounds = wall['world'], wall['bounds']
        world.walls = tuple(item for item in world.walls if item != bounds)
        world.chain_walls.discard(bounds)
        self.chain_walls.remove(wall)

    def wall_push_plan(self, bounds, obstacles):
        """Plan every displacement before committing the new solid."""
        arena = getattr(self, 'arena', self)
        occupants = [arena.player] + [e for e in arena.enemies if e.hp]
        moves = []
        l, _, r, _ = bounds
        for obj in occupants:
            body = getattr(obj, 'actor', obj)
            box = body.get_bb()
            if not overlaps(bounds, box):
                continue
            left, bottom, right, top = box
            for dx in sorted((l-right, r-left), key=abs):
                sweep = (min(left, left+dx), bottom, max(right, right+dx), top)
                margin = max(getattr(body, 'display_width', 0), right-left)/2
                if (margin <= body.x+dx <= self.player.world.width-margin
                        and not any(overlaps(sweep, solid) for solid in obstacles)):
                    moves.append((obj, body, dx))
                    break
            else:
                return None
        return moves

    def find_wall_site(self, facing=None):
        if facing is None:
            facing = self.attack_facing
        world = self.player.world
        terrain = [box for box in world.walls if box not in world.chain_walls]
        obstacles = terrain + [(l,b,r,b+s.CHAIN_WALL_HEIGHT) for l,b,r,_ in world.chain_walls]
        if hasattr(world, 'gate'):
            obstacles.append(world.gate)
        half = s.CHAIN_WALL_WIDTH / 2
        for distance in range(int(s.CHAIN_WALL_DISTANCE), -1, -1):
            center = self.player.x + facing * distance
            if not half <= center <= world.width-half:
                continue
            floor = max([s.GROUND_Y] + [t for l,_,r,t in terrain
                                        if l <= center <= r and t <= self.player.y])
            bounds = (center-half, floor, center+half, floor+s.CHAIN_WALL_HEIGHT)
            if any(overlaps(bounds, solid) for solid in obstacles):
                continue
            moves = self.wall_push_plan(bounds, obstacles)
            if moves is not None:
                return bounds, moves
        return None

    def spawn_chain_wall(self):
        if not self.player.world:
            return False
        site = self.find_wall_site()
        if site is None:
            self.message = 'CHAIN WALL blocked.'
            return False
        full, moves = site
        for obj, body, dx in moves:
            body.x += dx
            obj.x = body.x
        bounds = (*full[:3], full[1]+1)
        self.player.world.walls = tuple(self.player.world.walls) + (bounds,)
        self.player.world.chain_walls.add(bounds)
        self.chain_walls.append({'world': self.player.world, 'bounds': bounds, 'timer': s.CHAIN_WALL_DURATION})
        impact = forward_box(self.player.x, self.player.y, self.attack_facing, s.CHAIN_WALL_REACH)
        for enemy in self.enemies:
            if enemy.hp and overlaps(impact, enemy.get_bb()) and not self.blocked(self.player.x, enemy.x, self.player.y+20, self.player.y+115):
                self.deal_damage(enemy, s.CHAIN_WALL_DAMAGE, .25)
        return True

    def chain_wall_collision(self, enemy, old_x, new_x):
        if not self.player.world:
            return False
        for left, bottom, right, top in self.player.world.walls:
            if enemy.y >= top or enemy.y + 110 <= bottom:
                continue
            if old_x + 23 <= left < new_x + 23:
                enemy.x = left - 23
                return True
            if old_x - 23 >= right > new_x - 23:
                enemy.x = right + 23
                return True
        return False

    def carry(self, target, x, y):
        left, bottom, right, top = target.get_bb()
        dx, dy = x-target.x, y-target.y
        walls = self.player.world.walls if self.player.world else ()
        for l, b, r, t in walls:
            if bottom < t and top > b:
                if dx > 0 and right <= l:
                    dx = min(dx, l-right)
                elif dx < 0 and left >= r:
                    dx = max(dx, r-left)
        for l, b, r, t in walls:
            if left+dx < r and right+dx > l:
                if dy > 0 and top <= b:
                    dy = min(dy, b-top)
                elif dy < 0 and bottom >= t:
                    dy = max(dy, t-bottom)
        target.x += dx
        target.y += dy
        if isinstance(target, Enemy):
            target.fall_speed = 0.
        else:
            target.body.is_grounded = False
            target.body.vy = 0.
        return abs(target.y-y) < .01 and abs(target.x-x) < .01

    def update_chain_rise(self):
        if self.chain_rise_target is None:
            hitbox = forward_box(self.player.x, self.player.y, self.attack_facing, s.CHAIN_RISE_REACH)
            for enemy in self.enemies:
                if enemy.hp and overlaps(hitbox, enemy.get_bb()):
                    if enemy in self.hit_targets or self.blocked(self.player.x, enemy.x, self.player.y+20,self.player.y+115):
                        continue
                    self.hit_targets.add(enemy)
                    if self.deal_damage(enemy, s.CHAIN_RISE_DAMAGE, s.CHAIN_RISE_DURATION) is False or enemy.ignores_hit_stun:
                        break
                    self.chain_rise_target = enemy
                    break
        target = self.chain_rise_target
        if target and target.hp:
            if not self.carry(target, self.player.x+self.attack_facing*55, self.player.y):
                self.chain_rise_target = None
                return
            target.state, target.timer = 'stunned', s.CHAIN_RISE_DURATION
        else:
            self.chain_rise_target = None

    def update_chain_slam_grab(self):
        if self.chain_slam_target is None:
            hitbox = (self.player.x-50, self.player.y-150, self.player.x+50, self.player.y+35)
            for enemy in self.enemies:
                if enemy.hp and enemy.y > s.GROUND_Y and overlaps(hitbox, enemy.get_bb()):
                    if enemy in self.hit_targets:
                        continue
                    self.hit_targets.add(enemy)
                    if self.deal_damage(enemy, s.CHAIN_SLAM_GRAB_DAMAGE, .1) is False or enemy.ignores_hit_stun:
                        break
                    self.chain_slam_target = enemy
                    break
        target = self.chain_slam_target
        if target and target.hp:
            if not self.carry(target, self.player.x, self.player.y):
                self.chain_slam_target = None
                return
            target.state, target.timer = 'stunned', .1
        else:
            self.chain_slam_target = None

    def update_chain_dash(self, dt):
        hitbox = forward_box(self.player.x, self.player.y, self.attack_facing, 90)
        for enemy in self.enemies:
            if enemy.hp and enemy not in self.chain_dash_targets and overlaps(hitbox, enemy.get_bb()) and not self.blocked(self.player.x, enemy.x, self.player.y+20, self.player.y+115):
                self.chain_dash_targets.add(enemy)
                if self.deal_damage(enemy, s.CHAIN_DASH_DAMAGE, .12) is False or enemy.ignores_hit_stun:
                    continue
                self.chain_pushes.append({'enemy': enemy, 'direction': self.attack_facing, 'wall_hit': False})
        for push in self.chain_pushes[:]:
            enemy = push['enemy']
            if enemy.hp == 0 or push['wall_hit']:
                self.chain_pushes.remove(push)
                continue
            old_x = enemy.x
            enemy.x += push['direction'] * s.CHAIN_DASH_PUSH_SPEED * dt
            if self.chain_wall_collision(enemy, old_x, enemy.x):
                self.deal_damage(enemy, s.CHAIN_DASH_WALL_DAMAGE, s.CHAIN_DASH_WALL_STUN)
                push['wall_hit'] = True
                self.spawn_effect(enemy.x, enemy.y + 55, 1, 155, .22)
            else:
                enemy.state, enemy.timer = 'stunned', .08

    def update_chain_walls(self, dt):
        if self.skill_world is not self.player.world:
            self.cancel_chain_skills(clear_walls=True)
            self.skill_world = self.player.world
        for wall in self.chain_walls[:]:
            wall['timer'] -= dt
            if wall['timer'] <= 0:
                self.remove_chain_wall(wall)
                continue
            world = wall['world']
            old = wall['bounds']
            l, b, r, t = old
            progress = min(1., (s.CHAIN_WALL_DURATION-wall['timer'])/s.CHAIN_WALL_RISE_TIME)
            new = (l, b, r, b+max(1., s.CHAIN_WALL_HEIGHT*progress))
            if new[3] <= t:
                continue
            solids = [box for box in world.walls if box != old]
            moves = self.wall_push_plan(new, solids)
            if moves is None:
                continue
            for obj, body, dx in moves:
                body.x += dx
                obj.x = body.x
            world.walls = tuple(new if box == old else box for box in world.walls)
            world.chain_walls.discard(old)
            world.chain_walls.add(new)
            wall['bounds'] = new


class Combat(CharacterSkills, VesselSkills):
    _effects_image = None
    _grapple_hook_image = None
    _chain_wall_image = None

    def __init__(self, player, play_sound=None):
        self.player = player
        self.play_sound = play_sound
        self.weapon = WEAPON
        self.swing_indices = {}
        self.ground_swing = None
        self.hp = self.max_hp
        self.shield = float(self.max_shield)
        self.hazard_cooldown = 0.0
        self.quiet_time = OUT_OF_COMBAT_DELAY
        self.recovery_time = 0.0
        self.state, self.elapsed = 'idle', 0.0
        self.invulnerable = 0.0
        self.parry_success_timer = 0.0
        self.parry_waiting = False
        self.parry_rewarded = False
        self.attack_facing = 1
        self.hit_targets = set()
        self.enemies = [Enemy(930, 'melee'), Enemy(240, 'ranged')]
        self.projectiles = []  # Enemy shots: [x, y, vx] with optional attack-specific damage.
        self.effects = []
        self.impact_box = None
        self.impact_timer = 0.0
        # Every character owns three slots.  Entries are ability IDs or None;
        # this keeps future I/J/K skills out of the input and combat plumbing.
        self.skill_cooldowns = [0.0, 0.0, 0.0]
        self.grapple = None
        self.grabbed_by = self.throw_velocity = None
        self.init_skills()
        self.reset_vessel_skills()
        self.message = 'U: attack   I/J/K: skills   SPACE: parry   SHIFT: dash   R: restart'

    @property
    def animation_state(self):
        if self.state == 'attack' and self.ground_swing:
            return self.ground_swing
        return 'parry_success' if self.state == 'idle' and self.parry_success_timer > 0 else self.gauntlet_motion()

    def start_basic_attack(self):
        self.begin_shadow_attack()
        super().start_basic_attack()
        if self.play_sound:
            self.play_sound('swing')
        name = self.player.character.name
        self.ground_swing = None
        if self.player.is_grounded and name in GROUND_SWINGS:
            swings = GROUND_SWINGS[name]
            index = self.swing_indices.get(name, 0)
            self.ground_swing = swings[index]
            self.swing_indices[name] = (index + 1) % len(swings)

    @property
    def animation_elapsed(self):
        return PARRY_SUCCESS_DURATION - self.parry_success_timer if self.animation_state == 'parry_success' else self.elapsed

    max_hp = MAX_HP

    @property
    def max_shield(self):
        return self.player.character.max_shield

    def deal_damage(self, target, damage, *stun):
        hp_before = target.hp
        result = target.hurt(damage, *stun)
        if target.hp < hp_before:
            self.record_damage()
            if self.play_sound:
                self.play_sound('hit' if target.hp else 'defeat')
        return result

    def record_damage(self):
        self.quiet_time = 0.0
        self.recovery_time = 0.0

    def is_out_of_combat(self):
        return self.quiet_time >= OUT_OF_COMBAT_DELAY and not any(enemy.targets_player for enemy in self.enemies)

    def take_damage(self, amount):
        if amount <= 0 or self.hp <= 0 or self.player.dash_remaining > 0:
            return False
        absorbed = min(self.shield, amount)
        self.shield -= absorbed
        self.hp = max(0, self.hp - (amount - absorbed))
        self.record_damage()
        if self.hp == 0:
            self.reset_vessel_skills()
            self.state, self.elapsed = 'dead', 0.0
            self.clear_gauntlet_control()
            self.cancel_grapple()
            self.cancel_chain_skills(clear_walls=True)
        return True

    def update_recovery(self, dt):
        self.quiet_time += dt
        active = min(dt, self.quiet_time - OUT_OF_COMBAT_DELAY)
        if active <= 0 or not self.hp or self.shield >= self.max_shield:
            return
        if not self.is_out_of_combat():
            return
        while active > 0 and self.shield < self.max_shield:
            stage = int(self.recovery_time) + 1
            span = min(active, stage - self.recovery_time)
            self.shield = min(self.max_shield, self.shield + span * stage * self.max_shield / 10)
            self.recovery_time += span
            active -= span

    def equip_character(self, character):
        self.reset_vessel_skills()
        self.clear_gauntlet_control()
        self.cancel_grapple()
        self.cancel_chain_skills(clear_walls=True)
        ratio = self.shield / self.max_shield
        self.player.equip_character(character)
        self.shield = ratio * self.max_shield

    def can_switch_character(self):
        return (self.player.is_grounded and self.hp > 0 and self.is_out_of_combat()
                and not self.grabbed_by and not self.grab_target and self.throw_velocity is None)

    def try_equip_character(self, character):
        if not self.can_switch_character():
            self.message = 'Character switching requires ground and no combat.'
            return False
        self.equip_character(character)
        return True

    def try_parry(self):
        if self.hp == 0 or self.state != 'idle' or self.player.dash_remaining > 0 or self.throw_velocity:
            return False
        if not self.player.spend_stamina():
            self.parry_waiting = True
            return False
        self.state, self.elapsed = 'parry', 0.0
        self.attack_facing = self.player.facing
        self.parry_waiting = self.parry_rewarded = False
        return True

    def cancel_grapple(self):
        self.grapple = None
        if self.state in ('grapple_cast', 'grapple_pull'):
            self.state, self.elapsed = 'idle', 0.0

    def clear_gauntlet_control(self):
        if self.grabbed_by:
            self.grabbed_by.cancel_gauntlet()
        self.cancel_gauntlet()
        self.throw_velocity = None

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
        if skill in SKILLS:
            return self.start_vessel_skill(skill, slot)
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
        if skill.startswith('gauntlet_'):
            return self.start_gauntlet(slot)
        return self.start_chain_skill(slot)

    def handle_event(self, event):
        handle_combat(event, self)

    def attack_box(self):
        return forward_box(self.player.x, self.player.y, self.attack_facing, self.weapon.reach)

    def spawn_effect(self, x, y, frame=0, size=110, duration=.16):
        self.effects.append([x, y, frame, size, duration])

    def blocked(self, x1, x2, bottom, top):
        if not self.player.world:
            return False
        return any(overlaps((min(x1, x2), bottom, max(x1, x2), top), wall)
                   for wall in self.player.world.walls)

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
                    self.deal_damage(enemy, s.TAIL_GRAPPLE_DAMAGE, s.TAIL_GRAPPLE_STUN)
                    self.spawn_effect(enemy.x, enemy.y + 55, 4, 105, .16)
                    self.message = 'GRAPPLE HIT!'
                    self.attach_grapple(enemy.x, enemy.y + 55, enemy)
                    return
            if self.player.world:
                for ax, ay in self.player.world.anchors:
                    if (min(previous_x, grapple['x'])-8 <= ax <= max(previous_x, grapple['x'])+8
                            and abs(ay-grapple['y']) <= 22
                            and not self.blocked(previous_x, ax, ay-2, ay+2)):
                        self.attach_grapple(ax, ay)
                        return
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

    def break_owned_walls(self, hitbox):
        x, y = self.player.x, self.player.y
        for wall in self.chain_walls[:]:
            left, bottom, right, top = wall['bounds']
            if not overlaps(hitbox, wall['bounds']):
                continue
            edge = max(left, min(right, x))
            if self.blocked(x, edge, max(bottom, hitbox[1]), min(top, hitbox[3])):
                continue
            self.remove_chain_wall(wall)
            self.spawn_effect(edge, max(bottom, min(y+55, top)), 1, 120, .2)

    def strike(self, reach, damage):
        super().strike(reach, damage)
        world = self.player.world
        if self.state == 'gauntlet_heavy' and world and world.fragile_wall:
            wall = world.fragile_wall
            box = forward_box(self.player.x, self.player.y, self.attack_facing, reach)
            edge = wall[0] if self.attack_facing > 0 else wall[2]
            if overlaps(box, wall) and not self.blocked(self.player.x, edge, box[1], box[3]):
                world.walls = tuple(w for w in world.walls if w != wall)
                world.fragile_wall = None
                self.spawn_effect(edge, self.player.y+58, 1, 136, .22)

    def spawn_chain_wall(self):
        self.break_owned_walls(forward_box(self.player.x, self.player.y,
                                           self.attack_facing, s.CHAIN_WALL_REACH))
        return super().spawn_chain_wall()

    def check_wall_impact(self, action):
        if not self.chain_walls:
            return
        x, y = self.player.x, self.player.y
        direction = self.attack_facing if action == 'chain_dash' else self.player.dash_step
        if direction:
            left, bottom, right, top = self.player.get_bb()
            edge = right if direction > 0 else left
            # Collision resolution leaves the two faces touching exactly.
            self.break_owned_walls((edge-.001, bottom, edge+.001, top))
        if self.attack_active():
            self.break_owned_walls(self.attack_box())
        elif action == 'chain_rise':
            self.break_owned_walls(forward_box(x, y, self.attack_facing, s.CHAIN_RISE_REACH))
        elif action == 'slam':
            self.break_owned_walls((x-50, y-150, x+50, y+35))
            if self.player.is_grounded:
                self.break_owned_walls(self.impact_box)

    def deflect_hit(self, enemy=None, followup=False):
        if self.hp == 0 or self.player.dash_remaining > 0 or (self.invulnerable > 0 and not followup):
            return True
        if self.state == 'shadow_step':
            return True
        if self.state == 'parry' and self.elapsed < PARRY_WINDOW:
            self.state, self.elapsed = 'idle', 0.0
            self.parry_success_timer = PARRY_SUCCESS_DURATION
            if self.play_sound:
                self.play_sound('parry')
            self.invulnerable = .15
            self.message = 'PARRY! Counterattack now.'
            if not self.parry_rewarded:
                self.player.restore_stamina()
                self.parry_rewarded = True
            if enemy:
                if isinstance(enemy, CharacterSkills):
                    enemy.cancel_chain_skills()
                    enemy.cancel_gauntlet()
                enemy.state, enemy.timer = 'stunned', .9
                self.spawn_effect(self.player.x, self.player.y + 70, 4, 140, .20)
            return True
        return False

    def receive_hit(self, enemy=None, damage=ENEMY_DAMAGE, stun=HIT_STUN, followup=False):
        if self.deflect_hit(enemy, followup):
            return
        if self.grabbed_by and self.grabbed_by is not enemy:
            self.grabbed_by.cancel_gauntlet()
        self.cancel_gauntlet()
        self.cancel_chain_skills()
        self.cloak = 0.
        self.take_damage(max(1, damage - self.weapon.defense))
        self.state, self.elapsed = ('dead' if self.hp == 0 else 'hurt'), 0.0
        if self.grabbed_by:
            self.state = 'grabbed'
        if self.hp > 0:
            self.elapsed = min(0, HIT_STUN - stun)
        self.invulnerable = HIT_INVULNERABILITY
        self.player.dash_remaining = 0.0
        self.spawn_effect(self.player.x, self.player.y + 70, 0, 115, .16)
        self.message = 'Defeated. Press R to restart.' if self.hp == 0 else 'HIT!'

        return True

    def update(self, dt):
        if self.skill_world is not self.player.world:
            self.reset_vessel_skills()
            if self.grab_world is not self.player.world:
                self.cancel_gauntlet()
            self.throw_velocity = None
            for enemy in self.enemies:
                enemy.throw_velocity = None
        if self.grab_target and not self.state.startswith('gauntlet_'):
            self.cancel_gauntlet()
        if self.grabbed_by and (self.state != 'grabbed' or self.grabbed_by not in self.enemies or not self.grabbed_by.hp
                                or self.grabbed_by.grab_world is not self.player.world
                                or not self.grabbed_by.state.startswith('gauntlet_')):
            self.grabbed_by.cancel_gauntlet()
        self.update_recovery(dt)
        self.update_fields(dt)
        if self.player.world:
            self.player.world.update_sensor(self.cloak > 0, self.player.get_bb())
        self.update_chain_walls(dt)
        self.hazard_cooldown = max(0, self.hazard_cooldown - dt)
        self.elapsed += dt
        self.parry_success_timer = max(0.0, self.parry_success_timer - dt) if self.state == 'idle' else 0.0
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
                    'slam_recovery': s.CHAIN_SLAM_RECOVERY,
                    'chain_rise': s.CHAIN_RISE_DURATION,
                    'chain_dash': s.CHAIN_DASH_DURATION,
                    'chain_wall': s.CHAIN_WALL_CAST_DURATION}
        if self.state in duration and self.elapsed >= duration[self.state]:
            self.state, self.elapsed = 'idle', 0.0
        update_action_buffer(self, dt)
        if p.SDLK_SPACE not in self.player.keys:
            self.parry_waiting = False
        if self.state != 'idle':
            self.player.dash_requested = self.player.dash_waiting = False
        original_x, original_y = self.player.x, self.player.y
        keys = self.player.keys.copy()
        if self.state in ('parry', 'hurt', 'dead', 'slam', 'slam_recovery', 'grapple_cast', 'grapple_pull',
                          'chain_rise', 'chain_dash', 'chain_wall'):
            self.player.keys.difference_update(HORIZONTAL_KEYS)
            self.player.jump_requested = self.player.jump_waiting = False
            self.player.landing_jump_buffer = 0.
            self.player.fast_fall_requested = False
        if self.state == 'slam':
            self.player.vy = min(self.player.vy, -s.CHAIN_SLAM_SPEED)
        if self.grabbed_by or self.throw_velocity is not None:
            self.player.stop_forced_motion()
            self.player.update_stamina(dt)
            self.player.cooldown = max(0., self.player.cooldown-dt)
            if self.throw_velocity is not None:
                advance_throw(self.player, self, self.player.world, dt)
        elif self.state in SKILLS:
            self.skill_movement(dt)
            self.step_vessel_skill(original_x)
        elif self.state.startswith('gauntlet_'):
            self.step_gauntlet(dt)
        else:
            self.player.update(dt)
        self.player.keys = keys
        if self.parry_waiting and p.SDLK_SPACE in self.player.keys:
            self.try_parry()
        wall_action = self.state
        self.step_chain_skill(dt)
        if self.state == 'attack':
            self.player.x = original_x + (self.player.x - original_x) * self.weapon.move_multiplier
            if self.player.world:
                self.player.world.resolve(self.player, original_x, original_y)
        self.step_basic_attack()
        self.check_wall_impact(wall_action)
        for enemy in self.enemies:
            enemy.hit_flash = max(0., enemy.hit_flash-dt)
            if enemy.grabbed_by:
                enemy.animation_time += dt
                continue
            if enemy.throw_velocity is not None:
                advance_throw(enemy, enemy, self.player.world, dt)
            else:
                enemy.update(dt, self)
        self.update_grapple(dt)
        for shot in self.projectiles[:]:
            old_x = shot[0]
            shot[0] += shot[2] * dt
            if self.blocked(min(old_x, shot[0])-8, max(old_x, shot[0])+8, shot[1]-5, shot[1]+5):
                self.projectiles.remove(shot)
                continue
            if overlaps((shot[0]-8, shot[1]-5, shot[0]+8, shot[1]+5), self.player.get_bb()):
                self.receive_hit(damage=shot[3] if len(shot) > 3 else ENEMY_DAMAGE)
                self.projectiles.remove(shot)
            elif shot[0] < 0 or shot[0] > (self.player.world.width if self.player.world else s.WIDTH):
                self.projectiles.remove(shot)

    def draw(self, font, camera_x=0, camera_y=0, *, sight=None):
        can_cue = (self.hp > 0 and self.state == 'idle' and self.player.stamina >= 1
                   and self.player.dash_remaining <= 0 and self.throw_velocity is None)
        def rectangle(left, bottom, right, top, *args, **kwargs):
            p.draw_rectangle(left-camera_x, bottom-camera_y, right-camera_x, top-camera_y, *args, **kwargs)
        for enemy in self.enemies:
            if (enemy.x < camera_x-200 or enemy.x > camera_x+s.WIDTH+200
                    or enemy.y < camera_y-250 or enemy.y > camera_y+s.HEIGHT+60):
                continue
            if sight:
                left, bottom, right, top = enemy.get_bb()
                if not sight.visible((left+right)/2, (bottom+top)/2):
                    continue
            if not enemy.hp:
                if (enemy.kind in ('melee', 'ranged') and enemy.state == 'dead'
                        and enemy.animation_time < ENEMY_DEFEAT_DURATION):
                    enemy.draw_sprite(camera_x, camera_y)
                continue
            color = (240, 170, 60) if enemy.state == 'windup' else (155, 65, 70)
            if enemy.state in ('hurt', 'stunned'):
                color = (160, 180, 240)
            if enemy.kind in ('melee', 'ranged') or enemy.kind.endswith('_boss'):
                enemy.draw_sprite(camera_x, camera_y)
            else:
                rectangle(*enemy.get_bb(), *color, filled=True)
            left, y = enemy.x-28, enemy.y+139
            maximum = getattr(enemy, 'max_hp', ENEMY_HP)
            rectangle(left-1,y-1,left+57,y+5,25,22,27,filled=True)
            if enemy.hit_flash:
                rectangle(left,y,left+56*enemy.hp_before_hit/maximum,y+4,255,213,151,filled=True)
            rectangle(left,y,left+56*enemy.hp/maximum,y+4,219,87,73,filled=True)
            font.draw(enemy.x-30-camera_x, enemy.y+158-camera_y, enemy.kind, (230, 230, 230))
            if can_cue:
                draw_parry_cue(enemy.x-camera_x + enemy.facing*32, enemy.y+112-camera_y,
                               enemy.time_to_hit(self))
        self.draw_vessel_skills(camera_x, camera_y)
        for x, y, vx, *_ in self.projectiles:
            if sight and not sight.visible(x, y):
                continue
            tail = x - math.copysign(23, vx)
            rectangle(min(x,tail),y-2,max(x,tail),y+2,210,108,54,filled=True)
            rectangle(x-8,y-4,x+8,y+4,250,187,87,filled=True)
            rectangle(x-4,y-1,x+4,y+1,255,240,187,filled=True)
            if can_cue:
                draw_parry_cue(x-camera_x, y-camera_y, shot_delay(self, x, y, vx))
        if self.effects:
            if Combat._effects_image is None:
                Combat._effects_image = p.load_image(str(s.IMAGE_PATH.parent / 'combat_effects.png'))
            for x, y, index, size, _ in self.effects:
                if sight and not sight.visible(x, y):
                    continue
                frame = EFFECT_FRAMES[index]
                width = frame[2] * size / EFFECT_REFERENCE_HEIGHT
                height = frame[3] * size / EFFECT_REFERENCE_HEIGHT
                Combat._effects_image.clip_draw(*frame, x-camera_x, y-camera_y, width, height)
        if self.player.world and self.player.world.chain_walls:
            if Combat._chain_wall_image is None:
                Combat._chain_wall_image = p.load_image(str(s.IMAGE_PATH.parent / 'assets' / 'chain_monolith.png'))
            # The supplied wall sheet's upper-left intact monolith is used for
            # the temporary collision wall; later sheet cells remain available
            # for a future break/despawn animation.
            for left, bottom, right, top in self.player.world.chain_walls:
                rock = Combat._chain_wall_image
                height = top-bottom
                shown = max(1, round(rock.h * height / s.CHAIN_WALL_HEIGHT))
                rock.clip_draw(0, rock.h-shown, rock.w, shown, (left+right)/2-camera_x,
                               bottom+height/2-camera_y, right-left, height)
        if self.grapple:
            hook = self.grapple
            source_x, source_y = self.grapple_source(hook['direction'])
            p.draw_line(source_x-camera_x, source_y-camera_y, hook['x']-camera_x, hook['y']-camera_y,
                        72, 220, 220)
            frame = atlas_frame('tail', 'hook', 0 if hook['phase'] == 'flying' else 1)
            height = width = frame[2] * 38 / self.player.character.frame_heights[frame]
            angle = (0 if hook['direction'] > 0 else math.pi) if hook['phase'] == 'flying' else math.atan2(hook['y'] - source_y, hook['x'] - source_x)
            self.player.images['atlas'].clip_composite_draw(*frame, angle, '', hook['x']-camera_x,
                                                             hook['y']-camera_y, width, height)
        gauge_width = self.player.max_stamina * 15 - 2
        self.player.draw_stamina_gauge(self.player.x-camera_x-gauge_width/2,
                                       self.player.y-camera_y-14, 13, 5)
        art.panel(6,43,383,130,'hud')
        for y, value, maximum, color in ((106, self.hp, self.max_hp, (210, 55, 55)),
                                         (83, self.shield, self.max_shield, (65, 150, 235))):
            p.draw_rectangle(20, y, 220, y+8, 55, 55, 60, filled=True)
            if value > 0:
                p.draw_rectangle(20, y, 20+200*value/maximum, y+8, *color, filled=True)
        self.player.draw_stamina_gauge(20, 61, 18, 7)
        font.draw(232,110,f'HP   {self.hp:.0f}/{self.max_hp}',art.IVORY)
        font.draw(232,87,f'실드   {self.shield:.0f}/{self.max_shield}',art.IVORY)
        font.draw(232,64,f'스태미나  {self.player.stamina}/{self.player.max_stamina}',art.MUTED)
        if self.state != 'idle':
            font.draw(22,146,self.state.replace('_',' ').upper(),art.BRASS)
        if self.message:
            font.draw(20,19,self.message,art.IVORY)
