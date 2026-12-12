"""Visible combatants and compact state for sleeping enemies."""

import math
from typing import ClassVar

import pico2d as p

from boss import ChainBoss, GauntletBoss
from characters import CHARACTERS
from combat import Enemy
from levels.dock import ACTORS, RULES
from levels.stream import touches
from player import Player
from visibility import clear_sight, player_eye


class Patrol(Enemy):
    def update(self, dt, arena):
        if abs(self.y - arena.player.y) > 155 or not self.permit:
            if self.state in ('chase', 'attack', 'windup'):
                self.set_state('idle')
            if self.state == 'idle':
                self.animation_time += dt
                return
        super().update(dt, arena)
        if self.fall_speed is None and self.state not in ('grabbed', 'dead'):
            self.x = max(self.band[0] + 23, min(self.band[1] - 23, self.x))


class Warden(Enemy):
    ignores_hit_stun = True
    sequences: ClassVar[dict[str, tuple[str, ...]]] = {
        'TAIL': ('pull', 'push'),
        'SHADOW': ('slash',),
        'SHOCK': ('arc',),
        'CORE': ('pull', 'rush', 'arc'),
    }

    def __init__(self, name, x, y):
        super().__init__(x, 'melee')
        self.name = name
        self.kind = name.lower() + '_boss'
        self.y = y
        self.hp = self.max_hp = 450 if name == 'CORE' else 270
        self.actor = (
            None if name == 'CORE' else Player(next(c for c in CHARACTERS if c.name == name.lower()))
        )
        self.turn = 0
        self.aim = x
        self.start = x
        self.set_state('idle', 0.35)

    @property
    def move(self):
        seq = self.sequences[self.name]
        return seq[self.turn % len(seq)]

    def time_to_hit(self, arena):
        return self.timer if self.state == 'windup' else math.inf

    def update(self, dt, arena):
        if not self.hp or not arena.hp:
            return
        target = arena.player
        self.timer -= dt
        self.animation_time += dt
        self.player_visible = self.sees_player(target) and not arena.cloak
        if self.state in ('recover', 'stunned', 'hurt'):
            if self.timer <= 0:
                self.set_state('idle')
            return
        if self.state == 'idle':
            if self.timer > 0 or not self.player_visible or abs(target.y - self.y) > 320:
                return
            self.facing = 1 if target.x > self.x else -1
            self.aim = target.x
            self.start = self.x
            if self.name == 'SHOCK':
                self.aim = self.x + self.facing * 142
            self.hit = False
            self.set_state('windup', 0.65)
        elif self.state == 'windup':
            if self.move == 'slash':
                self.x = self.start + (self.aim - self.start) * min(1, self.animation_time / 0.55)
            if self.timer <= 0:
                self.set_state('attack', 0.27)
        elif self.state == 'attack':
            move = self.move
            if move == 'rush':
                self.x += self.facing * 1050 * dt
            if move == 'arc':
                contact = abs(target.x - self.aim) < self.arc_width and target.y < self.y + 110
            elif move == 'pull':
                contact = abs(target.y - self.y) < 95 and 0 < (target.x - self.x) * self.facing < 530
            else:
                contact = abs(target.x - self.x) < 130 and abs(target.y - self.y) < 125
            if contact and not self.hit and self.sees_player(target):
                self.hit = True
                arena.receive_hit(self, 14)
                if self.state == 'stunned':
                    return
                if arena.state == 'hurt' and move in ('pull', 'push'):
                    old = target.x
                    target.x += self.facing * (
                        145 if move == 'push' else -min(270, abs(target.x - self.x))
                    )
                    target.world.resolve(target, old, target.y)
            if self.timer <= 0:
                self.turn += 1
                self.set_state('recover', 0.8)

    @property
    def arc_width(self):
        return 165 if self.name == 'SHOCK' else 88

    def draw_core(self, x, y, warning):
        if warning:
            pose = {'pull': 'grab', 'rush': 'brace', 'arc': 'charge'}[self.move]
        elif self.state == 'attack':
            pose = self.move
        elif self.state == 'recover':
            pose = 'brace'
        else:
            pose = 'rise' if self.animation_time % 0.9 > 0.45 else 'idle'
        self.art.core(x, y, pose, self.facing)

    def draw_sprite(self, cx, cy):
        x, y = self.x - cx, self.y - cy
        warning = self.state == 'windup'
        active = self.state == 'attack'
        if warning or active:
            phase = self.animation_time
            if self.move == 'arc':
                center = self.aim - cx
                width = self.arc_width
                if warning:
                    self.art.sprite(
                        'sparks',
                        center,
                        y + 38,
                        width * 1.9,
                        78,
                        alpha=145 + round(95 * math.sin(phase * 25)),
                    )
                    p.draw_rectangle(center - width, y, center + width, y + 4, 237, 169, 84, filled=True)
                    if self.name == 'SHOCK':
                        self.art.sprite('power', x - self.facing * 123, y + 31, 26)
                else:
                    flipped = phase > 0.13
                    self.art.sprite('bolt', center, y + 121, 178, 262, flip=flipped)
                    # Localize the upper discharge at a flickering point of light.
                    tip = center + (-11 if flipped else 11)
                    glow = 74 + 10 * math.sin(phase * 48)
                    self.art.sprite('burst', tip, y + 235, glow, tint=(66, 207, 255))
                    self.art.sprite('sparks', tip, y + 236, 122, 53, flip=flipped)
                    self.art.sprite('blast', center, y + 65, width * 2, 145)
            elif self.move == 'slash':
                if warning:
                    for i in range(4):
                        trail = self.start - cx + (self.x - self.start) * i / 4
                        self.art.sprite(
                            'mist', trail, y + 43, 89, 77, alpha=100 + i * 28, flip=self.facing < 0
                        )
                self.art.sprite(
                    'cut' if warning else 'talons',
                    x + self.facing * 43,
                    y + 77,
                    148 if warning else 214,
                    158,
                    alpha=142 if warning else 230,
                    flip=self.facing < 0,
                )
            else:
                reach = {'pull': 530, 'push': 125, 'rush': 282}[self.move]
                edge = x + self.facing * reach
                if warning:
                    p.draw_line(x, y + 60, edge, y + 60, 245, 159, 82)
                    self.art.sprite(
                        'sigil', x + self.facing * 48, y + 66, 83, alpha=185, angle=phase * 3
                    )
                elif self.move == 'pull':
                    for n in range(0, reach, 24):
                        self.art.sprite('ring', x + self.facing * n, y + 60, 20, 29, angle=math.pi / 2)
                    self.art.sprite('burst', edge, y + 60, 76)
                else:
                    self.art.sprite('wake', x + self.facing * 65, y + 68, 196, 123, flip=self.facing < 0)
        if self.name == 'CORE':
            self.draw_core(x, y, warning)
            return
        self.actor.x, self.actor.y, self.actor.facing = self.x, self.y, self.facing
        self.actor.draw(
            cx,
            cy,
            'hurt' if self.hit_flash > 0.24 and self.state == 'recover' else self.state,
            self.animation_time,
            self.facing,
            opacity=50 if warning and self.move == 'slash' else 255,
        )


def spawn(record, world):
    uid = record['id']
    l, y, r, _ = record['box']
    x = (l + r) / 2
    kind = record['kind']
    if kind == 'boss':
        name = record['unlock']
        if name == 'CHAIN':
            enemy = ChainBoss(world, x, y)
        elif name == 'GAUNTLET':
            enemy = GauntletBoss(world, x, y)
        else:
            enemy = Warden(name, x, y)
            enemy.art = world.art
    else:
        enemy = Patrol(x, kind)
        enemy.y = y
        enemy.band = RULES['bands'].get(uid, (x - 230, x + 230))
        enemy.permit = False
    enemy.display_name = {'melee': '갑판병', 'ranged': '사수', 'CORE': '관제기'}.get(
        record.get('unlock', kind), record.get('unlock', kind)
    )
    for key, value in record['state'].items():
        setattr(enemy, key, value)
    # Interrupt live attacks. After a camera cut an enemy must telegraph again.
    if kind == 'boss' and name in ('CHAIN', 'GAUNTLET'):
        enemy.set_state('waiting' if name == 'CHAIN' else 'idle')
        enemy.next_decision = 0.32
    elif enemy.state not in ('idle', 'recover', 'hurt', 'stunned'):
        enemy.set_state('idle', 0.32)
    enemy.reacquire_delay = 0.32
    return enemy


class Encounters:
    def __init__(self, world, combat):
        self.world = world
        self.combat = combat
        self.live = {}
        self.grace = 0.65
        self.fringe = []

    def permitted(self, uid):
        flags = self.world.flags
        if uid == 'A3.CHAIN':
            return self.world.view.entry and 'A2' in flags
        if uid == 'T0.TAIL':
            return 'H0' in flags and 'stern_pass' in flags
        if uid == 'G0.GAUNTLET':
            return 'D0' in flags
        if uid == 'S0.SHADOW':
            return 'P12.LOCK' in flags
        if uid == 'E0.SHOCK':
            return bool(flags.intersection({'G1', 'S1'}))
        return 'F0' in flags and 'P19.CAP' in flags

    def sync(self):
        w = self.world
        view = w.view
        player = self.combat.player
        hidden = set()
        for uid in view.query(w.eye):
            _bounds, kind, *_ = view.ix[uid]
            if kind not in ACTORS:
                continue
            if kind == 'boss' and not self.permitted(uid):
                hidden.add(uid)
                continue
            l, b, r, t = view.render_box(uid)
            if not any(
                clear_sight(player_eye(player), x, y, w.walls)
                for x in (l + 1, r - 1)
                for y in (b + 5, t - 5)
            ):
                hidden.add(uid)
        added, removed = view.update(w.eye, occluded=hidden)
        for uid in removed:
            actor = self.live.pop(uid, None)
            if actor:
                self.combat.hit_targets.discard(actor)
                self.combat.lifted.pop(actor, None)
                if hasattr(actor, 'cancel_chain_skills'):
                    actor.cancel_chain_skills(clear_walls=True)
                    actor.cancel_gauntlet()
                    actor.enemies.clear()
                if actor.grabbed_by:
                    actor.grabbed_by.cancel_gauntlet()
                if self.combat.grapple and self.combat.grapple.get('target') is actor:
                    self.combat.cancel_grapple()
                view.states[uid] = {
                    k: getattr(actor, k)
                    for k in (
                        'hp',
                        'facing',
                        'turn',
                        'animation_time',
                        'fall_speed',
                        'band',
                        'vx',
                        'vy',
                        'state',
                        'timer',
                        'player_visible',
                        'aim',
                        'start',
                        'skill_turn',
                    )
                    if hasattr(actor, k)
                }
        for uid in sorted(added):
            obj = view.active[uid]
            if obj['kind'] in ACTORS:
                self.live[uid] = spawn(obj, w)
        slots = {'melee': 2, 'ranged': 1}
        enemies = []
        self.fringe.clear()
        for uid, actor in sorted(self.live.items(), key=lambda pair: abs(pair[1].x - player.x)):
            if not touches(view.ix[uid][0], w.eye):
                # Sprite fringe is visible. Keep it, with no offscreen attacks.
                self.fringe.append(actor)
                continue
            if uid == 'A3.CHAIN' and self.grace > 0:
                self.fringe.append(actor)
                continue
            if isinstance(actor, Patrol):
                actor.permit = slots[actor.kind] > 0 and abs(actor.y - player.y) < 155
                if actor.permit:
                    slots[actor.kind] -= 1
            enemies.append(actor)
        self.combat.enemies[:] = enemies
        self.combat.projectiles[:] = [
            shot
            for shot in self.combat.projectiles
            if touches((shot[0] - 8, shot[1] - 5, shot[0] + 8, shot[1] + 5), w.eye)
        ]

    def finish(self, dt):
        view = self.world.view
        if view.entry and (
            (self.combat.player.is_grounded and self.combat.player.y <= 7986) or self.grace < 0.65
        ):
            self.grace = max(0, self.grace - dt)
        dead = []
        for uid, actor in list(self.live.items()):
            if actor.hp <= 0:
                if hasattr(actor, 'cancel_chain_skills'):
                    actor.cancel_chain_skills(clear_walls=True)
                    actor.enemies.clear()
                self.combat.hit_targets.discard(actor)
                self.combat.lifted.pop(actor, None)
                if uid == 'F1.CORE':
                    self.world.art.wreck = (actor.x, actor.y)
                dead.append(uid)
                view.retire(uid)
                del self.live[uid]
                continue
            if uid == 'A3.CHAIN':
                left, floor, right, _ = self.world.arena_bounds
                actor.x = actor.actor.x = max(left + 24, min(right - 24, actor.x))
                actor.y = actor.actor.y = max(floor, actor.y)
            if isinstance(actor, Warden):
                left, right = {
                    'TAIL': (18, 32),
                    'SHADOW': (125, 143),
                    'SHOCK': (59, 84),
                    'CORE': (99, 125),
                }[actor.name]
                actor.x = max(left * 145 + 30, min(right * 145 - 30, actor.x))
            l, b, r, t = view.ix[uid][0]
            half = (r - l) / 2
            if (l + half, b) != (actor.x, actor.y):
                view.move(uid, (actor.x - half, actor.y, actor.x + half, actor.y + t - b))
        return dead
