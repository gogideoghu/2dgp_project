"""GAUNTLET actions shared by the combat controller and the character boss."""
import settings as s
from world import sweep_box


def move_target(target, world, dx, dy):
    body = getattr(target, 'actor', target)
    left, bottom, right, top = body.get_bb()
    width = world.width if world else s.WIDTH
    dx = max(-left, min(width-right, dx))
    dx, dy, grounded = sweep_box((left, bottom, right, top), dx, dy, world.walls if world else ())
    body.x += dx
    body.y += dy
    target.x, target.y = body.x, body.y
    return dx, dy, grounded


def advance_throw(target, controller, world, dt):
    vx, vy = controller.throw_velocity
    dy = vy*dt - .5*s.GRAVITY*dt*dt
    mx, my, grounded = move_target(target, world, vx*dt, dy)
    if grounded:
        controller.throw_velocity = None
    else:
        controller.throw_velocity = (vx if abs(mx-vx*dt) < .001 else 0,
                                     vy-s.GRAVITY*dt if abs(my-dy) < .001 else 0)
    body = getattr(target, 'actor', target)
    if hasattr(body, 'is_grounded'):
        body.is_grounded = grounded
        body.vy = 0


class GauntletSkills:
    grab_reach = s.GAUNTLET_GRAB_REACH

    def init_gauntlet(self):
        self.grab_target = None
        self.grab_facing = 1
        self.grab_world = None
        self.finish = None
        self.next_offhand = self.attack_offhand = False

    def start_gauntlet(self, slot):
        if self.state != 'idle' or not self.hp or self.skill_cooldowns[slot] > 0:
            return False
        skill = self.player.character.skills[slot]
        self.state, self.elapsed = skill, 0.
        self.attack_facing = self.player.facing
        self.grab_world = self.player.world
        self.grab_facing = self.attack_facing
        self.hit_targets.clear()
        self.player.stop_forced_motion()
        self.skill_cooldowns[slot] = (s.GAUNTLET_GRAB_COOLDOWN, s.GAUNTLET_KNEE_COOLDOWN,
                                     s.GAUNTLET_HEAVY_COOLDOWN)[slot]
        return True

    def release_grab(self):
        target = self.grab_target
        self.grab_target = None
        if target is None:
            return
        victim = target.controller
        if victim.grabbed_by is self:
            victim.grabbed_by = None
            if victim.state == 'grabbed':
                victim.state = 'waiting' if getattr(victim, 'kind', '') == 'chain_boss' else 'idle'
                if hasattr(victim, 'elapsed'):
                    victim.elapsed = 0.
            if hasattr(target, 'fall_speed'):
                target.fall_speed = 0.

    def cancel_gauntlet(self):
        self.release_grab()
        self.finish = self.grab_world = None
        if self.state.startswith('gauntlet_'):
            self.state, self.elapsed = 'idle', 0.

    def try_capture(self):
        for target in self.forward_targets(self.grab_reach):
            victim = target.controller
            if victim.grabbed_by or (hasattr(target, 'actor') and not s.GAUNTLET_GRAB_BOSSES):
                continue
            if hasattr(target, 'body') and victim.deflect_hit(self):
                self.cancel_gauntlet()
                return
            if hasattr(victim, 'cancel_gauntlet'):
                victim.cancel_gauntlet()
                victim.cancel_chain_skills()
            if hasattr(victim, 'cancel_grapple'):
                victim.cancel_grapple()
            body = getattr(target, 'body', getattr(target, 'actor', None))
            if body:
                body.stop_forced_motion()
                body.is_grounded = False
                body.vy = 0.
            victim.grabbed_by, victim.throw_velocity = self, None
            victim.state = 'grabbed'
            self.grab_target = target
            self.state, self.elapsed = 'gauntlet_lift', 0.
            return
        self.cancel_gauntlet()

    def start_finish(self, finish):
        if self.state not in ('gauntlet_hold', 'gauntlet_lift') or not self.grab_target:
            return False
        self.finish = finish
        self.state, self.elapsed = 'gauntlet_finish', 0.
        if finish == 'jump':
            self.player.vy = s.GAUNTLET_JUMP_SPEED
            self.player.is_grounded = False
        return True

    def carry_to_hand(self, offset, height):
        target = self.grab_target
        return move_target(target, self.player.world, self.player.x+self.grab_facing*offset-target.x,
                           self.player.y+height-target.y)

    def step_forward_rush(self, dt):
        target = self.grab_target
        actor = self.player
        self.carry_to_hand(s.GAUNTLET_HAND_X, s.GAUNTLET_HAND_Y)
        active = min(dt, max(0., s.GAUNTLET_RUSH_TIME - (self.elapsed-dt)))
        distance = s.GAUNTLET_RUSH_SPEED * active
        facing = self.grab_facing
        # Include the endpoint so contact on the final tick wins over the throw.
        probe = distance + 1e-6
        walls = actor.world.walls if actor.world else ()
        clearance = min(abs(sweep_box(body.get_bb(), facing*probe, 0., walls)[0])
                        for body in (actor, target))
        travel = min(distance, clearance)
        actor.update(dt, forced_vx=facing*travel/dt if dt else 0.)
        self.carry_to_hand(s.GAUNTLET_HAND_X, s.GAUNTLET_HAND_Y)
        if clearance <= distance:
            self.spawn_effect(target.x, target.y+45, 1, 160, .20)
            self.deal_damage(target, s.GAUNTLET_RUSH_WALL_DAMAGE)
            if self.grab_target is None:
                return
        elif self.elapsed >= s.GAUNTLET_RUSH_TIME:
            target.controller.throw_velocity = (facing*s.GAUNTLET_THROW_VX, s.GAUNTLET_THROW_VY)
        else:
            return
        self.release_grab()
        self.state, self.elapsed = 'gauntlet_recovery', 0.

    def step_finish(self, dt):
        target = self.grab_target
        progress = min(1., self.elapsed/s.GAUNTLET_FINISH_WINDUP)
        offset = s.GAUNTLET_HAND_X
        height = s.GAUNTLET_HAND_Y
        if self.finish == 'back':
            offset *= 1-3*progress
            height += 4*progress*(1-progress)*s.GAUNTLET_HAND_X
        if self.finish == 'jump' and not self.player.is_grounded:
            if self.player.vy <= 0:
                world = self.player.world
                _, remaining, _ = sweep_box(self.player.get_bb(), 0., -height,
                                             world.walls if world else ())
                height = -remaining
            self.carry_to_hand(offset, height)
            return
        if progress < 1:
            self.carry_to_hand(offset, height)
            return
        dx = self.player.x+self.grab_facing*offset-target.x
        _, _, landed = move_target(target, self.player.world, dx, -s.GAUNTLET_SLAM_SPEED*dt)
        if not landed:
            return
        self.deal_damage(target, s.GAUNTLET_IMPACT_DAMAGE[self.finish])
        self.spawn_effect(target.x, target.y+12, 1, 140, .18)
        if self.grab_target is None:  # Lethal damage already ended the grab.
            return
        self.state, self.elapsed = 'gauntlet_recovery', 0.

    def step_gauntlet(self, dt):
        """Advance caster physics exactly once, then resolve the timed action."""
        actor, state = self.player, self.state
        if (self.grab_world is not actor.world or
                self.grab_target and (not self.grab_target.hp or self.grab_target not in self.enemies)):
            self.cancel_gauntlet()
            return
        if state == 'gauntlet_finish' and self.finish == 'forward':
            self.step_forward_rush(dt)
            return
        vx = 0.
        if state == 'gauntlet_knee' and self.elapsed <= s.GAUNTLET_KNEE_WINDUP+s.GAUNTLET_KNEE_ACTIVE:
            vx = self.attack_facing*s.GAUNTLET_KNEE_SPEED
            left, bottom, right, top = actor.get_bb()
            for target in self.enemies:
                l, b, r, t = target.get_bb()
                if target.hp and bottom < t and top > b and dt > 0:
                    if vx > 0 and target.x >= actor.x:
                        vx = min(vx, max(0., l-right)/dt)
                    elif vx < 0 and target.x <= actor.x:
                        vx = max(vx, min(0., r-left)/dt)
        if state == 'gauntlet_finish' and self.finish == 'jump' and actor.vy <= 0:
            actor.vy = -s.GAUNTLET_SLAM_SPEED
        actor.update(dt, forced_vx=vx)
        if state == 'gauntlet_grab' and self.elapsed >= s.GAUNTLET_GRAB_WINDUP:
            self.try_capture()
        elif state in ('gauntlet_lift', 'gauntlet_hold'):
            height = min(1., self.elapsed/s.GAUNTLET_LIFT_TIME) if state == 'gauntlet_lift' else 1.
            self.carry_to_hand(s.GAUNTLET_HAND_X, height*s.GAUNTLET_HAND_Y)
            if state == 'gauntlet_lift' and height == 1:
                self.state, self.elapsed = 'gauntlet_hold', 0.
            elif state == 'gauntlet_hold' and self.elapsed >= s.GAUNTLET_HOLD_TIME:
                self.cancel_gauntlet()
        elif state == 'gauntlet_finish':
            self.step_finish(dt)
        elif state == 'gauntlet_recovery' and self.elapsed >= s.GAUNTLET_FINISH_RECOVERY:
            self.cancel_gauntlet()
        elif state == 'gauntlet_knee':
            end = s.GAUNTLET_KNEE_WINDUP+s.GAUNTLET_KNEE_ACTIVE
            if s.GAUNTLET_KNEE_WINDUP <= self.elapsed < end:
                self.strike(s.GAUNTLET_KNEE_REACH, s.GAUNTLET_KNEE_DAMAGE)
            elif self.elapsed >= end+s.GAUNTLET_KNEE_RECOVERY:
                self.cancel_gauntlet()
        elif state == 'gauntlet_heavy' and self.elapsed >= s.GAUNTLET_HEAVY_WINDUP:
            self.strike(s.GAUNTLET_HEAVY_REACH, s.GAUNTLET_HEAVY_DAMAGE)
            if self.state == state:
                self.state, self.elapsed = 'gauntlet_heavy_recovery', 0.
        elif state == 'gauntlet_heavy_recovery' and self.elapsed >= s.GAUNTLET_HEAVY_RECOVERY:
            self.cancel_gauntlet()

    def gauntlet_motion(self):
        if self.state == 'attack' and self.attack_offhand:
            return 'gauntlet_offhand'
        if self.state in ('gauntlet_finish', 'gauntlet_recovery'):
            return 'gauntlet_' + self.finish + ('_end' if self.state == 'gauntlet_recovery' else '')
        return self.state
