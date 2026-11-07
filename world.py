"""Gray block movement test map and camera."""
import pico2d as p
import settings as s

WORLD_WIDTH = 3800
SPAWN_X = 1900
WALLS = (
    (720, s.GROUND_Y, 880, s.GROUND_Y + 300),
    (1250, s.GROUND_Y, 1380, s.GROUND_Y + 140),
    (2600, s.GROUND_Y, 2730, s.GROUND_Y + 600),
    (3070, s.GROUND_Y, 3200, s.GROUND_Y + 600),
)


class World:
    width = WORLD_WIDTH
    height = s.WORLD_HEIGHT

    def __init__(self):
        self.walls = WALLS
        self.camera_x = 0
        self.camera_y = 0

    def follow(self, player):
        self.camera_x = max(0, min(self.width - s.WIDTH, player.x - s.WIDTH / 2))
        self.camera_y = max(0, min(self.height - s.HEIGHT, player.y - s.CAMERA_FOLLOW_HEIGHT))

    def resolve(self, player, old_x, old_y):
        half, height = s.COLLISION_WIDTH / 2, s.COLLISION_HEIGHT
        # Sweep horizontal movement using the previous vertical position.
        for left, bottom, right, top in self.walls:
            if old_y < top and old_y + height > bottom:
                if old_x + half <= left and player.x + half > left:
                    player.x = left - half
                    player.vx = 0
                elif old_x - half >= right and player.x - half < right:
                    player.x = right + half
                    player.vx = 0
        player.is_grounded = False
        for left, bottom, right, top in self.walls:
            if player.x + half > left and player.x - half < right:
                if old_y >= top and player.y <= top:
                    player.y, player.vy, player.is_grounded = top, 0.0, True
                elif old_y + height <= bottom and player.y + height >= bottom:
                    player.y, player.vy = bottom - height, 0.0
        if player.y <= s.GROUND_Y:
            player.y, player.vy, player.is_grounded = s.GROUND_Y, 0.0, True

    def attach_wall(self, player):
        player.wall_side = 0
        if player.is_grounded or player.fast_falling or player.wall_release > 0 or player.vy > 0:
            return
        direction = int(p.SDLK_d in player.keys) - int(p.SDLK_a in player.keys)
        half = s.COLLISION_WIDTH / 2
        for left, bottom, right, top in self.walls:
            if player.y >= top or player.y + s.COLLISION_HEIGHT <= bottom:
                continue
            if direction >= 0 and 0 <= left - (player.x + half) <= s.WALL_CONTACT_DISTANCE:
                player.x, player.wall_side = left - half, 1
            elif direction <= 0 and 0 <= player.x - half - right <= s.WALL_CONTACT_DISTANCE:
                player.x, player.wall_side = right + half, -1
            if player.wall_side:
                player.vx = player.air_boost = 0.0
                player.vy = -s.WALL_SLIDE_SPEED
                player.dash_remaining = 0.0
                player.dash_jump_timer = 0.0
                return

    def draw(self):
        color = (155, 158, 163)
        p.draw_rectangle(-self.camera_x, -self.camera_y, self.width-self.camera_x, s.GROUND_Y-self.camera_y,
                         *color, filled=True)
        for left, bottom, right, top in self.walls:
            p.draw_rectangle(left-self.camera_x, bottom-self.camera_y, right-self.camera_x, top-self.camera_y,
                             *color, filled=True)
