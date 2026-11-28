"""Character bosses drive player bodies and shared combat actions through AI."""
import pico2d as p
import settings as s
from characters import CHARACTERS
from player import Player
from combat import Enemy, CharacterSkills, HIT_STUN, ATTACK_DURATION, WEAPON


class PlayerTarget:
    """Expose the enemy-facing hit interface while retaining player defenses."""
    ignores_hit_stun = False

    def __init__(self, arena, boss):
        self.arena, self.boss = arena, boss
        self.body = arena.player

    hp = property(lambda self: self.arena.hp)
    controller = property(lambda self: self.arena)
    x = property(lambda self: self.body.x, lambda self, x: setattr(self.body, 'x', x))
    y = property(lambda self: self.body.y, lambda self, y: setattr(self.body, 'y', y))

    @property
    def timer(self):
        return HIT_STUN-self.arena.elapsed

    @timer.setter
    def timer(self, seconds):
        if self.arena.state == 'hurt':
            self.arena.elapsed = min(self.arena.elapsed, HIT_STUN-seconds)

    def get_bb(self):
        return self.body.get_bb()

    def hurt(self, damage, stun=HIT_STUN):
        boss = self.boss
        wall_impact = boss.state == 'chain_dash' and damage == s.CHAIN_DASH_WALL_DAMAGE
        followup = (wall_impact or
                    (damage == s.CHAIN_SLAM_GRAB_DAMAGE and boss.chain_rise_target is self) or
                    (boss.chain_slam_target is self and boss.state == 'slam'))
        # Skill data also drives the unlocked character. Tune only hits on the player.
        finishing_hit = boss.state == 'gauntlet_finish' or followup
        scale = s.BOSS_FOLLOWUP_DAMAGE_SCALE if finishing_hit else s.BOSS_SKILL_DAMAGE_SCALE
        damage = max(1, round(damage * scale))
        if wall_impact:
            stun = min(stun, s.CHAIN_BOSS_WALL_STUN)
        return bool(self.arena.receive_hit(boss, damage, stun, followup))


class BossBody(Player):
    def spend_stamina(self, amount=1):
        return True


class BossEnemy(Enemy):
    ignores_hit_stun = True

    def __init__(self, world, x, y, character):
        super().__init__(x, character + '_boss')
        self.hp = self.max_hp
        self.actor = BossBody(next(c for c in CHARACTERS if c.name == character))
        self.actor.world = world
        self.actor.x, self.actor.y = x, y
        self.actor.is_grounded = True
        self.y = y


class CharacterBoss(BossEnemy, CharacterSkills):
    def __init__(self, world, x, y, character):
        super().__init__(world, x, y, character)
        self.state = 'waiting'
        self.elapsed = 0.0
        self.player = self.actor
        self.skill_cooldowns = [0.0] * 3
        self.hit_targets = set()
        self.init_skills()
        self.skill_turn = 0
        self.next_decision = 0.
        self.enemies = []

    def hurt(self, damage, stun=0):
        super().hurt(damage, stun)
        if not self.hp:
            self.cancel_chain_skills(clear_walls=True)
            self.cancel_gauntlet()

    def deal_damage(self, target, damage, *stun):
        # The player's receive_hit path handles defenses and records shield or HP loss.
        return target.hurt(damage, *stun)

    def spawn_effect(self, *args):
        self.arena.spawn_effect(*args)

    def blocked(self, *args):
        return self.arena.blocked(*args)

    def bind_arena(self, arena):
        self.arena = arena
        if not self.enemies or self.enemies[0].body is not arena.player:
            self.enemies = [PlayerTarget(arena, self)]

    def phase(self, state):
        self.state, self.elapsed = state, 0.0


class ChainBoss(CharacterBoss):
    max_hp = 450

    def __init__(self, world, x, y):
        super().__init__(world, x, y, 'chain')
        self.cycles = 0
        self.target = self.pending = None

    def consider_skill(self, target):
        dx, dy = target.x-self.x, target.y-self.y
        if abs(dy) > 110:
            return False
        candidates = []
        if abs(dx) < s.CHAIN_RISE_REACH:
            candidates.append('chain_rise')
        if self.actor.is_grounded and abs(dx) < s.CHAIN_WALL_DISTANCE:
            candidates.append('chain_wall')
        if abs(dx) < s.CHAIN_DASH_SPEED*s.CHAIN_DASH_DURATION:
            candidates.append('chain_dash')
        if not self.actor.is_grounded and not target.is_grounded:
            candidates.append('slam')
        candidates = [k for k in candidates if k == 'slam' or
                      self.skill_cooldowns[self.actor.character.skills.index(k)] <= 0]
        if not candidates:
            return False
        self.pending = candidates[self.skill_turn % len(candidates)]
        if 'chain_dash' in candidates and any((w['bounds'][0]-target.x)*dx > 0
                                               for w in self.chain_walls):
            self.pending = 'chain_dash'
        self.skill_turn += 1
        self.actor.facing = 1 if dx >= 0 else -1
        self.phase('skill_warning')
        return True

    @property
    def targets_player(self):
        return self.hp > 0 and self.state != 'waiting'

    def choose_height(self):
        a = self.actor
        pillars = [w for w in a.world.walls if 80 <= w[2]-w[0] <= 180
                   and w[1] == s.GROUND_Y and w[3] > s.GROUND_Y+250
                   and w[0] > 2100]
        self.target = min(pillars, default=(self.actor.x-30,s.GROUND_Y,self.actor.x+30,s.GROUND_Y), key=lambda w: abs((w[0]+w[2])/2-a.x))

    def update(self, dt, arena):
        if not self.hp or not arena.hp:
            self.cancel_chain_skills(clear_walls=True)
            return
        self.bind_arena(arena)
        self.update_chain_walls(dt)
        self.skill_cooldowns = [max(0, c-dt) for c in self.skill_cooldowns]
        self.next_decision -= dt
        a = self.actor
        a.keys.clear()
        self.elapsed += dt
        if self.state == 'waiting':
            a.update_animation(dt, 0)
            if abs(arena.player.x-self.x) < 650 and abs(arena.player.y-self.y) < 900:
                self.choose_height()
                self.phase('climb')
            return
        if self.state in ('hurt', 'stunned'):
            self.timer -= dt
            if self.timer <= 0:
                self.choose_height()
                self.phase('climb')
        elif self.state == 'skill_warning':
            warning = (s.CHAIN_BOSS_COMBO_WARNING if self.pending == 'slam' and self.chain_rise_target
                       else s.CHAIN_BOSS_WARNING)
            if self.elapsed >= warning:
                if self.pending == 'slam' and not a.is_grounded:
                    self.start_slam()
                elif self.pending != 'slam' and self.start_chain_skill(a.character.skills.index(self.pending)):
                    pass
                else:
                    self.chain_rise_target = None
                    self.phase('skill_recovery')
        elif self.state in a.character.skills:
            duration = {'chain_rise': s.CHAIN_RISE_DURATION, 'chain_wall': s.CHAIN_WALL_CAST_DURATION,
                        'chain_dash': s.CHAIN_DASH_DURATION}[self.state]
            if self.elapsed >= duration:
                if self.state == 'chain_rise' and self.chain_rise_target and self.skill_turn % 3 == 1:
                    self.pending = 'slam'
                    self.phase('skill_warning')
                else:
                    self.chain_rise_target = None
                    self.phase('skill_recovery')
        elif self.state == 'skill_recovery':
            if self.elapsed >= s.CHAIN_BOSS_RECOVERY:
                self.next_decision = 1.2
                self.phase('climb')
        elif self.state == 'climb':
            if self.next_decision <= 0 and self.consider_skill(arena.player):
                return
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
            if self.elapsed >= .85:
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
                self.start_slam()
        elif self.state == 'slam':
            a.vy = -s.CHAIN_SLAM_SPEED
            a.wall_side = 0
        elif self.state == 'slam_recovery' and self.elapsed > 1.15:
            self.cycles += 1
            self.choose_height()
            self.phase('climb')
        a.update(dt)
        self.step_chain_skill(dt)
        self.x, self.y, self.facing = a.x, a.y, a.facing

    def draw_sprite(self, camera_x, camera_y):
        state = self.pending if self.state == 'skill_warning' else self.state
        if self.state == 'skill_warning':
            self.actor.draw(camera_x, camera_y, 'warn_' + state, self.elapsed, self.facing)
            p.draw_rectangle(self.x-camera_x-5, self.y-camera_y+160, self.x-camera_x+5, self.y-camera_y+181, 255, 175, 45, filled=True)
            return
        self.actor.draw(camera_x, camera_y, state, self.elapsed, self.facing)


class GauntletBoss(CharacterBoss):
    max_hp = s.GAUNTLET_BOSS_HP
    weapon = WEAPON
    grab_reach = s.GAUNTLET_BOSS_GRAB_REACH

    def __init__(self, world, x, y):
        super().__init__(world, x, y, 'gauntlet')
        self.finish_turn = 0
        self.pending = None

    def get_bb(self):
        return self.actor.get_bb()

    @property
    def targets_player(self):
        return self.hp > 0 and self.state not in ('waiting', 'grabbed')

    def choose_action(self, distance):
        actor = self.actor
        actions = s.GAUNTLET_BOSS_ACTIONS
        reach = {'attack': WEAPON.reach, 'gauntlet_grab': self.grab_reach,
                 'gauntlet_heavy': s.GAUNTLET_HEAVY_REACH,
                 'gauntlet_knee': s.GAUNTLET_KNEE_REACH+s.GAUNTLET_KNEE_SPEED*s.GAUNTLET_KNEE_WINDUP}
        for offset in range(len(actions)):
            index = (self.skill_turn+offset) % len(actions)
            skill = actions[index]
            if distance > reach[skill]:
                continue
            if skill != 'attack' and self.skill_cooldowns[actor.character.skills.index(skill)] > 0:
                continue
            self.pending = skill
            self.phase('windup')
            self.skill_turn = (index+1) % len(actions)
            return True
        return False

    def update(self, dt, arena):
        if not self.hp or not arena.hp or self.actor.world is not arena.player.world:
            self.cancel_gauntlet()
            return
        self.bind_arena(arena)
        self.elapsed += dt
        self.skill_cooldowns = [max(0., t-dt) for t in self.skill_cooldowns]
        self.next_decision -= dt
        actor = self.actor
        actor.keys.clear()
        dx = arena.player.x-actor.x
        if self.state in ('waiting', 'idle'):
            if abs(dx) > s.GAUNTLET_BOSS_AGGRO:
                self.phase('waiting')
            else:
                self.state = 'idle'
                actor.facing = 1 if dx >= 0 else -1
                if self.next_decision <= 0 and abs(arena.player.y-actor.y) < s.GAUNTLET_BOSS_HEIGHT_RANGE:
                    self.choose_action(abs(dx))
                if self.state == 'idle' and abs(dx) > WEAPON.reach*.8:
                    actor.keys.add(p.SDLK_d if dx > 0 else p.SDLK_a)
        elif self.state == 'windup' and self.elapsed >= s.GAUNTLET_BOSS_WARNING:
            self.phase('idle')
            if self.pending == 'attack':
                self.start_basic_attack()
            else:
                self.start_gauntlet(actor.character.skills.index(self.pending))
        if self.state.startswith('gauntlet_'):
            if self.state == 'gauntlet_hold' and self.elapsed >= s.GAUNTLET_BOSS_HOLD:
                finishes = s.GAUNTLET_BOSS_FINISHES
                self.start_finish(finishes[self.finish_turn % len(finishes)])
                self.finish_turn += 1
            self.step_gauntlet(dt)
            if self.state == 'gauntlet_recovery' and self.grab_target:
                self.release_grab()
            if self.state == 'idle':
                self.next_decision = s.GAUNTLET_BOSS_PAUSE
        else:
            actor.update(dt)
            if self.state == 'attack':
                self.step_basic_attack()
                if self.state == 'attack' and self.elapsed >= ATTACK_DURATION:
                    self.phase('idle')
                    self.next_decision = s.GAUNTLET_BOSS_PAUSE
            elif self.state in ('hurt', 'stunned'):
                self.timer -= dt
                if self.timer <= 0:
                    self.phase('idle')
        self.x, self.y, self.facing = actor.x, actor.y, actor.facing

    def draw_sprite(self, camera_x, camera_y):
        if self.state == 'windup':
            self.actor.draw(camera_x, camera_y, self.pending, 0., self.facing)
            x, y = self.x-camera_x, self.y-camera_y+160
            color = (255,106,88) if self.pending == 'gauntlet_grab' else (255,182,73)
            p.draw_rectangle(x-4,y,x+4,y+17,*color,filled=True)
            p.draw_rectangle(x-4,y-8,x+4,y-3,*color,filled=True)
            return
        self.actor.draw(camera_x, camera_y, self.gauntlet_motion(), self.elapsed, self.facing)
