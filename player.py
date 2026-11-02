import pico2d as p
import settings as s


class Player:
    def __init__(self):
        self.image = p.load_image(str(s.IMAGE_PATH))
        self.x, self.y = s.PLAYER_START_X, s.PLAYER_START_Y
        self.vx = self.vy = 0.0
        self.is_grounded = self.y <= s.GROUND_Y
        self.facing = 1
        self.keys = set()
        self.jump_requested = self.dash_requested = False
        self.dash_remaining = self.cooldown = 0.0
        self.dash_direction = 1
        self.animation = 'idle'
        self.animation_time = 0.0
        self.frame_index = 0
        self.display_height = s.PLAYER_HEIGHT
        self.display_width = self.display_height * s.PLAYER_FRAME[2] / s.PLAYER_FRAME[3]

    def handle_event(self, event):
        if event.type == p.SDL_KEYDOWN and event.key not in self.keys:
            self.keys.add(event.key)
            if event.key == p.SDLK_w and self.is_grounded:
                self.jump_requested = True
            if event.key in (p.SDLK_LSHIFT, p.SDLK_RSHIFT):
                self.dash_requested = True
        elif event.type == p.SDL_KEYUP:
            self.keys.discard(event.key)
        elif event.type == p.SDL_WINDOWEVENT and event.event == p.SDL_WINDOWEVENT_FOCUS_LOST:
            self.keys.clear()
            self.jump_requested = self.dash_requested = False

    def get_bb(self):
        return (self.x - s.COLLISION_WIDTH / 2, self.y,
                self.x + s.COLLISION_WIDTH / 2, self.y + s.COLLISION_HEIGHT)

    def update(self, dt):
        direction = int(p.SDLK_d in self.keys) - int(p.SDLK_a in self.keys)
        if direction:
            self.facing = direction
        if self.jump_requested and self.is_grounded:
            self.vy = s.JUMP_SPEED
            self.is_grounded = False
        if self.dash_requested and self.cooldown <= 0 and self.dash_remaining <= 0:
            self.dash_remaining = s.DASH_DURATION
            self.cooldown = s.DASH_COOLDOWN
            self.dash_direction = self.facing
        self.jump_requested = self.dash_requested = False
        dash_dt = min(dt, self.dash_remaining)
        self.x += self.dash_direction * s.DASH_SPEED * dash_dt + direction * s.MOVE_SPEED * (dt - dash_dt)
        self.dash_remaining = max(0.0, self.dash_remaining - dt)
        self.cooldown = max(0.0, self.cooldown - dt)
        self.vx = self.dash_direction * s.DASH_SPEED if self.dash_remaining > 0 else direction * s.MOVE_SPEED
        margin = max(self.display_width, s.COLLISION_WIDTH) / 2
        self.x = max(margin, min(s.WIDTH - margin, self.x))
        if not self.is_grounded:
            self.y += self.vy * dt - 0.5 * s.GRAVITY * dt * dt
            self.vy -= s.GRAVITY * dt
        if self.y <= s.GROUND_Y:
            self.y = s.GROUND_Y
            self.vy = 0.0
            self.is_grounded = True
        self.update_animation(dt, direction)

    def update_animation(self, dt, direction):
        if self.dash_remaining > 0:
            self.animation = 'dash'
            self.animation_time = s.DASH_DURATION - self.dash_remaining
            self.frame_index = min(len(s.DASH_FRAMES) - 1,
                                   int(self.animation_time / s.DASH_DURATION * len(s.DASH_FRAMES)))
            return
        animation = 'walk' if direction and self.is_grounded else 'idle'
        if animation != self.animation:
            self.animation_time = 0.0
        self.animation = animation
        self.animation_time += dt
        self.frame_index = int(self.animation_time * s.WALK_FPS) % len(s.WALK_FRAMES) if animation == 'walk' else 0

    def draw(self):
        frames = s.DASH_FRAMES if self.animation == 'dash' else s.WALK_FRAMES
        facing = self.dash_direction if self.animation == 'dash' else self.facing
        self.image.clip_composite_draw(*frames[self.frame_index], 0, 'h' if facing < 0 else '',
                                       self.x, self.y + self.display_height / 2,
                                       self.display_width, self.display_height)
