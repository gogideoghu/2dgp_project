import pico2d as p
import math
import settings as s
from characters import CHARACTERS, BODY_ANCHOR, gauntlet_pose
from controls import handle_movement


class Player:
    def __init__(self):
        self.x, self.y = s.PLAYER_START_X, s.PLAYER_START_Y
        self.vx = self.vy = 0.0
        self.is_grounded = self.y <= s.GROUND_Y
        self.facing = 1
        self.keys = set()
        self.jump_requested = self.dash_requested = False
        self.jump_waiting = self.dash_waiting = False
        self.dash_remaining = self.cooldown = 0.0
        self.dash_direction = 1
        self.animation = 'idle'
        self.animation_time = 0.0
        self.frame_index = 0
        self.display_height = s.PLAYER_HEIGHT
        self.character = CHARACTERS[0]
        self.stamina = 0
        self.stamina_recovery_time = 0.0
        self.world = None
        self.wall_side = 0
        self.wall_release = 0.0
        self.air_boost = 0.0
        self.dash_jump_timer = 0.0
        self.fast_falling = False
        self.fast_fall_requested = False
        self.air_jump_available = True
        self.equip_character(self.character)

    def equip_character(self, character):
        atlas = p.load_image(str(s.IMAGE_PATH.parent / (character.name + '_atlas.png')))
        if character.name in ('chain', 'gauntlet') and isinstance(atlas, p.Image):
            p.SDL_SetTextureScaleMode(atlas.texture, p.SDL_ScaleModeLinear)
        # Sheet names remain aliases for draw code, but each alias shares one
        # GPU texture.  A character switch therefore loads exactly one PNG.
        self.images = {kind: atlas for kind in ('atlas', 'walk', 'idle', 'actions', 'combat',
                                                  'air_combat', 'skill', 'hook')}
        self.image = atlas
        self.character = character
        self.refill_stamina()
        # Reserve enough room for the widest pose at the outer world boundaries.
        self.display_width = max(self.display_height * character.content_bounds(frame)[2] / reference
                                 for state, count in (('idle', 1), ('walk', 6), ('dash', 4))
                                 for index in range(count)
                                 for _, frame, reference in [character.sprite(state, index)])
        self.animation, self.animation_time, self.frame_index = 'idle', 0.0, 0
        margin = max(self.display_width, s.COLLISION_WIDTH) / 2
        self.x = max(margin, min((self.world.width if self.world else s.WIDTH) - margin, self.x))

    def handle_event(self, event):
        handle_movement(event, self)

    @property
    def max_stamina(self):
        return self.character.max_stamina

    def spend_stamina(self, amount=1):
        if self.stamina < amount:
            return False
        self.stamina -= amount
        # Leaving a full gauge starts a new recovery interval.  Partial gauges
        # deliberately retain their elapsed interval when spent from again.
        if self.stamina < self.max_stamina and self.stamina + amount >= self.max_stamina:
            self.stamina_recovery_time = 0.0
        return True

    def restore_stamina(self, amount=1):
        self.stamina = min(self.max_stamina, self.stamina + amount)
        if self.stamina >= self.max_stamina:
            self.stamina_recovery_time = 0.0

    def refill_stamina(self):
        self.stamina = self.max_stamina
        self.stamina_recovery_time = 0.0

    def update_stamina(self, dt):
        if self.stamina >= self.max_stamina:
            self.stamina_recovery_time = 0.0
            return
        self.stamina_recovery_time += dt
        while self.stamina_recovery_time >= s.STAMINA_RECOVERY_INTERVAL and self.stamina < self.max_stamina:
            self.stamina += 1
            self.stamina_recovery_time -= s.STAMINA_RECOVERY_INTERVAL
        if self.stamina >= self.max_stamina:
            self.stamina_recovery_time = 0.0

    def _start_jump(self):
        if not (self.is_grounded or self.wall_side or self.air_jump_available):
            return False
        air_jump = not self.is_grounded and not self.wall_side
        if air_jump and not self.spend_stamina():
            self.jump_waiting = True
            return False
        self.vy = s.JUMP_SPEED
        if self.wall_side and not self.is_grounded:
            self.air_boost = -self.wall_side * s.WALL_JUMP_PUSH
            self.wall_release = s.WALL_JUMP_RELEASE
            self.wall_side = 0
        elif air_jump:
            self.air_jump_available = False
        elif self.dash_jump_timer > 0:
            self.air_boost = self.dash_direction * s.DASH_JUMP_BOOST
            self.dash_remaining = 0.0
        self.dash_jump_timer = 0.0
        self.fast_falling = False
        self.is_grounded = False
        self.jump_waiting = False
        return True

    def _start_dash(self):
        if self.cooldown > 0 or self.dash_remaining > 0:
            return False
        if not self.spend_stamina():
            self.dash_waiting = True
            return False
        self.dash_remaining = s.DASH_DURATION
        self.cooldown = s.DASH_COOLDOWN
        self.dash_direction = self.facing
        self.dash_jump_timer = s.DASH_DURATION + s.DASH_JUMP_WINDOW
        self.wall_release = s.WALL_JUMP_RELEASE
        self.wall_side = 0
        self.air_boost = 0.0
        self.dash_waiting = False
        return True

    def get_bb(self):
        return (self.x - s.COLLISION_WIDTH / 2, self.y,
                self.x + s.COLLISION_WIDTH / 2, self.y + s.COLLISION_HEIGHT)

    def stop_forced_motion(self):
        self.dash_remaining = self.dash_jump_timer = self.air_boost = 0.
        self.wall_side = self.vx = 0.
        self.fast_falling = False
        self.jump_requested = self.fast_fall_requested = self.dash_requested = False
        self.jump_waiting = self.dash_waiting = False

    def update(self, dt, forced_vx=None):
        old_x, old_y = self.x, self.y
        direction = int(p.SDLK_d in self.keys) - int(p.SDLK_a in self.keys)
        if forced_vx is not None:
            self.stop_forced_motion()
            direction = 0
        if direction:
            self.facing = direction
        if p.SDLK_w not in self.keys:
            self.jump_waiting = False
        if p.SDLK_LSHIFT not in self.keys and p.SDLK_RSHIFT not in self.keys:
            self.dash_waiting = False
        if self.jump_requested:
            self._start_jump()
        if self.dash_requested:
            self._start_dash()
        if self.fast_fall_requested and not self.is_grounded:
            self.fast_falling = True
            self.wall_side = 0
            self.dash_remaining = 0.0
            self.dash_jump_timer = 0.0
            self.air_boost = 0.0
            self.vy = -s.FAST_FALL_SPEED
        self.fast_fall_requested = False
        self.jump_requested = self.dash_requested = False
        self.update_stamina(dt)
        # A resource-starved held input is retried only until it performs one
        # action; successful actions clear the matching waiting flag.
        if self.jump_waiting and p.SDLK_w in self.keys and not self.is_grounded:
            self._start_jump()
        if self.dash_waiting and (p.SDLK_LSHIFT in self.keys or p.SDLK_RSHIFT in self.keys):
            self._start_dash()
        dash_dt = min(dt, self.dash_remaining)
        self.dash_step = self.dash_direction if dash_dt > 0 else 0
        self.x += self.dash_direction * s.DASH_SPEED * dash_dt + direction * self.character.speed * (dt - dash_dt)
        self.dash_remaining = max(0.0, self.dash_remaining - dt)
        self.cooldown = max(0.0, self.cooldown - dt)
        self.vx = self.dash_direction * s.DASH_SPEED if self.dash_remaining > 0 else direction * self.character.speed
        if forced_vx is not None:
            self.vx = forced_vx
            self.x += forced_vx * dt
        if not self.is_grounded:
            decay = math.exp(-s.AIR_BOOST_DECAY * dt)
            self.x += self.air_boost * (1 - decay) / s.AIR_BOOST_DECAY
            self.air_boost *= decay
            self.vx += self.air_boost
        margin = max(self.display_width, s.COLLISION_WIDTH) / 2
        self.x = max(margin, min((self.world.width if self.world else s.WIDTH) - margin, self.x))
        # Moving away releases the wall; jump/dash/fast fall already release it above.
        if self.wall_side and direction == -self.wall_side:
            self.wall_side = 0
        if not self.is_grounded and self.wall_side:
            self.vy = -s.WALL_SLIDE_SPEED
            self.y += self.vy * dt
        elif not self.is_grounded:
            self.y += self.vy * dt - 0.5 * s.GRAVITY * dt * dt
            self.vy -= s.GRAVITY * dt
        if self.y <= s.GROUND_Y:
            self.y = s.GROUND_Y
            self.vy = 0.0
            self.is_grounded = True
        if self.world:
            self.world.resolve(self, old_x, old_y)
            if self.vx == 0:
                self.air_boost = 0.0
            if forced_vx is None:
                self.world.attach_wall(self)
        if self.is_grounded:
            self.air_boost = 0.0
            self.air_jump_available = True
            self.fast_falling = False
            self.wall_side = 0
        self.wall_release = max(0.0, self.wall_release - dt)
        self.dash_jump_timer = max(0.0, self.dash_jump_timer - dt)
        self.update_animation(dt, direction)

    def update_animation(self, dt, direction):
        if self.dash_remaining > 0:
            self.animation = 'dash'
            self.animation_time = s.DASH_DURATION - self.dash_remaining
            self.frame_index = min(len(self.character.dash_frames) - 1,
                                   int(self.animation_time / s.DASH_DURATION * len(self.character.dash_frames)))
            return
        if self.wall_side:
            animation = 'wall'
        elif not self.is_grounded:
            animation = ('fast_fall' if self.fast_falling else
                         'wall_jump' if self.wall_release > 0 and self.vy > 0 else
                         'jump' if self.vy > 0 else 'fall')
        elif self.animation in ('jump', 'fall', 'fast_fall', 'wall_jump', 'wall'):
            animation = 'land'
        elif self.animation == 'land' and self.animation_time < s.LANDING_POSE_TIME:
            animation = 'land'
        else:
            animation = 'walk' if direction else 'idle'
        if animation != self.animation:
            self.animation_time = 0.0
        self.animation = animation
        self.animation_time += dt
        self.frame_index = int(self.animation_time * s.WALK_FPS) % len(self.character.frames) if animation == 'walk' else 0
        if animation == 'wall':
            self.frame_index = 0
        elif animation == 'jump':
            self.frame_index = 0 if self.animation_time < .05 else (1 if self.vy > 120 else 2)

    def draw(self, camera_x=0, camera_y=0, combat_state='idle', combat_elapsed=0.0, combat_facing=None):
        air_combat_frame = None
        if self.character.name == 'shadow' and not self.is_grounded and combat_state == 'attack':
            air_combat_frame = min(2, int(combat_elapsed / s.ATTACK_ANIMATION_DURATION * 3))
        if self.character.name == 'tail' and not self.is_grounded and combat_state == 'attack':
            air_combat_frame = min(4, int(combat_elapsed * 10))
        elif self.character.name == 'chain' and combat_state == 'slam':
            air_combat_frame = min(2, int(combat_elapsed * 12))
        elif self.character.name == 'chain' and combat_state == 'slam_recovery':
            # Ground-slam recovery is intentional: the skill has a longer
            # post-landing delay than a normal basic attack.
            air_combat_frame = 3 + min(2, int(combat_elapsed / s.CHAIN_SLAM_RECOVERY * 3))
        skill_frame = None
        if self.character.name == 'tail' and combat_state == 'grapple_cast':
            skill_frame = min(2, int(combat_elapsed * 15))
        elif self.character.name == 'tail' and combat_state == 'grapple_pull':
            # The final two source poses release/land, not travel along the rope.
            skill_frame = 3
        combat_frame = None
        if self.character.name == 'gauntlet' and combat_state.startswith('gauntlet_'):
            group, index = gauntlet_pose(combat_state, combat_elapsed, self.vy)
            if group == 'combat':
                combat_frame = index
            else:
                skill_frame = index
                sheet, frame, reference = self.character.skill_sprite(group, index)
        elif combat_state in self.character.skill_frames and combat_state.startswith('chain_'):
            frames = self.character.skill_frames[combat_state]
            duration = {'chain_rise': s.CHAIN_RISE_DURATION, 'chain_wall': s.CHAIN_WALL_CAST_DURATION,
                        'chain_dash': s.CHAIN_DASH_DURATION}[combat_state]
            skill_frame = min(len(frames)-1, int(combat_elapsed / duration * len(frames)))
            sheet, frame, reference = self.character.skill_sprite(combat_state, skill_frame)
        elif skill_frame is not None:
            sheet, frame, reference = self.character.skill_sprite('grapple', skill_frame)
        elif air_combat_frame is not None:
            sheet, frame, reference = self.character.air_combat_sprite(air_combat_frame)
        elif combat_state == 'attack':
            # Only windup and impact poses (the first three frames) are used.
            # Recovery poses from the supplied sheet made every strike feel
            # overly long before returning to the player's normal animation.
            combat_frame = min(2, int(combat_elapsed / s.ATTACK_ANIMATION_DURATION * 3))
        elif combat_state in ('hurt', 'grabbed'):
            combat_frame = 8
        elif combat_state in ('parry', 'parry_success'):
            combat_frame = self.character.parry_frame(combat_elapsed, combat_state == 'parry_success')
        elif combat_state == 'dead':
            combat_frame = (9 + min(2, int(combat_elapsed / .15))
                            if self.character.name == 'shadow' else 11)
        if skill_frame is None and air_combat_frame is None and combat_frame is None:
            sheet, frame, reference = self.character.sprite(self.animation, self.frame_index)
        elif skill_frame is None and air_combat_frame is None:
            sheet, frame, reference = self.character.combat_sprite(combat_frame)
        facing = self.dash_direction if self.animation == 'dash' else self.facing
        locked_pose = (combat_state.startswith('gauntlet_') or combat_state in
                       ('attack', 'parry', 'parry_success', 'grapple_cast', 'grapple_pull',
                        'chain_rise', 'chain_wall', 'chain_dash'))
        if locked_pose and combat_facing is not None:
            facing = combat_facing
        width, height = frame[2] * self.display_height / reference, frame[3] * self.display_height / reference
        scale = self.display_height / reference
        x = self.x - camera_x
        y = self.y - camera_y + (frame[3] / 2 - BODY_ANCHOR[1]) * scale
        if self.animation == 'wall' and combat_frame is None and air_combat_frame is None and skill_frame is None:
            facing = self.wall_side
            left, _, content_width, _ = self.character.content_bounds(frame)
            hand_edge = (left + content_width - BODY_ANCHOR[0]) * scale
            x += self.wall_side * (s.COLLISION_WIDTH / 2 - hand_edge)
        self.images[sheet].clip_composite_draw(*frame, 0, 'h' if facing < 0 else '',
                                               x, y, width, height)
        self.draw_stamina_gauge(self.x - camera_x, self.y - camera_y - 14, 13, 5)

    def draw_stamina_gauge(self, x, y, cell_width=18, cell_height=7):
        """Draw cells from the one shared stamina value (HUD or world)."""
        # Unit tests render sprite calls without opening an SDL canvas.
        if not hasattr(p, 'renderer'):
            return
        for index in range(self.max_stamina):
            left = x + index * (cell_width + 2)
            p.draw_rectangle(left, y, left + cell_width, y + cell_height, 35, 40, 48, filled=True)
            fill = 1.0 if index < self.stamina else (self.stamina_recovery_time if index == self.stamina else 0.0)
            if fill:
                p.draw_rectangle(left, y, left + cell_width * min(1.0, fill), y + cell_height,
                                 94, 220, 128, filled=True)
