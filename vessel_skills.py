"""Timing, movement and hit rules for the four additional player kits."""
from dataclasses import dataclass

import pico2d as p
import settings as s


@dataclass(frozen=True)
class Skill:
    duration: float
    cooldown: float
    impact: float
    reach: int
    damage: int
    speed: int
    poses: tuple


# Ordered by row in assets/vessel_skills.png. Poses use each actor's combat atlas.
SKILLS = {
    'guard_thrust': Skill(.38, 1.4, .12, 112, 34, 365, (0, 1, 2, 3)),
    'counter_guard': Skill(.53, 2.4, 0, 0, 0, 0, (0, 4, 4, 3)),
    'rush_slash': Skill(.42, 1.8, .19, 114, 38, 790, (0, 1, 2, 5)),
    'wire_spin': Skill(.54, 2.1, .08, 116, 12, 0, (5, 1, 2, 0)),
    'piercing_dash': Skill(.30, 1.7, .04, 65, 30, 960, (3, 0, 2, 5)),
    'shadow_cloak': Skill(.22, 4.5, 0, 0, 0, 0, (3, 5, 0, 3)),
    'shadow_step': Skill(.17, 1.6, 0, 0, 0, 1150, (3, 0, 1, 5)),
    'execution_cut': Skill(.54, 2.2, .32, 108, 43, 0, (3, 0, 2, 5)),
    'charge_orb': Skill(.36, 1.25, .13, 0, 24, 0, (3, 1, 2, 5)),
    'lightning_run': Skill(.33, 2.3, .02, 48, 16, 830, (5, 0, 2, 3)),
    'overload': Skill(.72, 3.4, .46, 178, 42, 0, (3, 0, 2, 5)),
}
ROWS = {name: i for i, name in enumerate(SKILLS)}
CELL = 192


class VesselSkills:
    skill_image = None

    def reset_vessel_skills(self):
        self.cloak = 0.
        self.ambush = False
        self.orbs = []
        self.trails = []
        self.skill_tick = -1
        if self.state in SKILLS:
            self.state, self.elapsed = 'idle', 0.

    def start_vessel_skill(self, name, slot):
        self.state, self.elapsed = name, 0.
        self.attack_facing = self.player.facing
        self.hit_targets.clear()
        self.skill_tick = -1
        self.skill_cooldowns[slot] = SKILLS[name].cooldown
        if name == 'shadow_cloak':
            self.cloak = 2.5
        if name == 'execution_cut':
            self.begin_shadow_attack()
        if name == 'counter_guard':
            self.parry_rewarded = False
        self.message = name.replace('_', ' ').title()
        return True

    def begin_shadow_attack(self):
        self.ambush = self.cloak > 0
        self.cloak = 0.

    def skill_movement(self, dt):
        skill = SKILLS[self.state]
        active = min(dt, max(0., skill.duration - (self.elapsed-dt)))
        if self.state in ('guard_thrust', 'rush_slash'):
            active = min(active, max(0., skill.impact - (self.elapsed-dt)))
        if self.state == 'wire_spin' and not self.player.is_grounded:
            self.player.vy = max(self.player.vy, -28.)
        speed = self.attack_facing * skill.speed * active/dt if dt else 0
        self.player.update(dt, forced_vx=speed)

    def nearby(self, x, y, reach):
        for enemy in self.enemies:
            if not enemy.hp:
                continue
            l, b, r, t = enemy.get_bb()
            dx = max(l-x, x-r, 0)
            dy = max(b-y, y-t, 0)
            if dx*dx+dy*dy <= reach*reach and not self.blocked(x, enemy.x, y-2, y+2):
                yield enemy

    def step_vessel_skill(self, old_x):
        name = self.state
        skill = SKILLS[name]
        x, y = self.player.x, self.player.y+58
        if self.elapsed >= skill.impact:
            tick = 0
            if name == 'wire_spin':
                tick = min(2, int((self.elapsed-skill.impact)/.15))
            if name == 'lightning_run':
                tick = min(4, int(self.elapsed/.07))
            fresh = tick != self.skill_tick
            self.skill_tick = tick
            if fresh and name == 'charge_orb':
                self.orbs.append([x, y, self.attack_facing, .85])
            if fresh and name == 'lightning_run':
                self.trails.append([x, self.player.y+12, .64, set()])
            if fresh and name == 'overload' and self.player.world:
                self.player.world.activate_power(x, y, skill.reach)
            if name == 'wire_spin' and fresh:
                self.hit_targets.clear()
            if name in ('overload', 'wire_spin'):
                targets = self.nearby(x, y, skill.reach)
            elif name in ('piercing_dash', 'lightning_run'):
                targets = self.nearby((x+old_x)/2, y, skill.reach+abs(x-old_x)/2)
            else:
                targets = self.forward_targets(skill.reach)
            if name == 'execution_cut':
                target = min(targets, key=lambda enemy: abs(enemy.x-x), default=None)
                targets = (target,) if fresh and target is not None else ()
            if skill.damage and name != 'charge_orb':
                for enemy in targets:
                    if enemy in self.hit_targets:
                        continue
                    self.hit_targets.add(enemy)
                    damage = skill.damage
                    if name == 'execution_cut':
                        behind = (x-enemy.x)*enemy.facing < 0
                        damage += 22 * behind + 18 * self.ambush
                    self.deal_damage(enemy, damage, .65 if name in ('guard_thrust', 'overload') else 0.)
                    self.spawn_effect(enemy.x, enemy.y+58, 0, 80, .12)
        if self.elapsed >= skill.duration:
            self.state, self.elapsed = 'idle', 0.
            self.ambush = False

    def update_fields(self, dt):
        self.cloak = max(0., self.cloak-dt)
        for orb in self.orbs[:]:
            x, y, facing, life = orb
            end = x + facing * 630 * min(life, dt)
            hits = sorted(self.enemies, key=lambda e: (e.x-x)*facing)
            for enemy in hits:
                l, b, r, t = enemy.get_bb()
                if enemy.hp and b-8 < y < t+8 and l-8 <= max(x,end) and r+8 >= min(x,end):
                    contact = max(min(x,end), min(max(x,end), l-8 if facing > 0 else r+8))
                    if not self.blocked(x, contact, y-8, y+8):
                        self.deal_damage(enemy, SKILLS['charge_orb'].damage, .55)
                        self.spawn_effect(enemy.x, y, 4, 86, .15)
                    self.orbs.remove(orb)
                    break
            else:
                if life <= dt or self.blocked(x, end, y-8, y+8):
                    self.orbs.remove(orb)
                else:
                    orb[0], orb[3] = end, life-dt
        for trail in self.trails[:]:
            x, y, life, hit = trail
            for enemy in self.nearby(x, y, 36):
                if enemy not in hit:
                    self.deal_damage(enemy, 5, .12)
                    hit.add(enemy)
            trail[2] -= dt
            if trail[2] <= 0:
                self.trails.remove(trail)

    def draw_vessel_skills(self, cx, cy):
        def draw(name, phase, x, y, width, height, facing=1):
            if VesselSkills.skill_image is None:
                VesselSkills.skill_image = p.load_image(str(s.IMAGE_PATH.parent/'assets'/'vessel_skills.png'))
            row = len(ROWS)-1-ROWS[name]
            col = min(5, max(0, int(phase*6)))
            VesselSkills.skill_image.clip_composite_draw(col*CELL, row*CELL, CELL, CELL,
                0, 'h' if facing < 0 else '', x-cx, y-cy, width, height)

        x, y = self.player.x, self.player.y+58
        if self.state in SKILLS:
            skill = SKILLS[self.state]
            size = max(136, skill.reach*2)
            draw(self.state, self.elapsed/skill.duration, x, y, size, size, self.attack_facing)
        elif self.cloak:
            draw('shadow_cloak', (2.5-self.cloak)%1., x, y, 136, 136)
        for x, y, facing, life in self.orbs:
            draw('charge_orb', (.85-life)*4%1, x, y, 58, 58, facing)
        for x, y, life, _ in self.trails:
            draw('lightning_run', 1-life/.64, x, y, 85, 32)

