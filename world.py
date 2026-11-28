"""Textured movement test map and camera."""
import math
from functools import lru_cache
import pico2d as p
import settings as s
from terrain_render import StoneTerrain
from controls import horizontal_direction

WORLD_WIDTH = 3800
SPAWN_X = 1900
WALLS = (
    (720, s.GROUND_Y, 880, s.GROUND_Y + 300),
    (1250, s.GROUND_Y, 1380, s.GROUND_Y + 140),
    (2600, s.GROUND_Y, 2730, s.GROUND_Y + 600),
    (3070, s.GROUND_Y, 3200, s.GROUND_Y + 600),
)


@lru_cache(maxsize=8)
def scenery_image(filename):
    return p.load_image(str(s.IMAGE_PATH.parent / 'assets' / 'environment' / filename))


def sweep_box(box, dx, dy, walls):
    """Clip an axis-by-axis displacement. Return movement and floor contact."""
    left, bottom, right, top = box
    for l, b, r, t in walls:
        if bottom < t and top > b:
            if dx > 0 and right <= l:
                dx = min(dx, l-right)
            elif dx < 0 and left >= r:
                dx = max(dx, r-left)
    floor = s.GROUND_Y
    for l, b, r, t in walls:
        if left+dx < r and right+dx > l:
            if bottom >= t:
                floor = max(floor, t)
            elif dy > 0 and top <= b:
                dy = min(dy, b-top)
    grounded = bottom + dy <= floor
    return dx, max(dy, floor-bottom), grounded


class World:
    width = WORLD_WIDTH
    height = s.WORLD_HEIGHT
    background_file = 'vessel_vaults.png'
    terrain_color = (182, 204, 202)

    def __init__(self):
        self.walls = WALLS
        self.chain_walls = set()
        self.fragile_wall = self.sensor_gate = None
        self.anchors = ()
        self.power_gate = None
        self.power_node = None
        self.powered = False
        self.camera_x = 0
        self.camera_y = 0
        self.textures = None

    def install_skill_objects(self):
        ground = s.GROUND_Y
        self.fragile_wall = (375, ground, 419, ground+167)
        self.sensor_gate = (1460, ground, 1480, ground+180)
        self.anchors = ((2470, ground+216),)
        for bounds in (self.fragile_wall, self.sensor_gate):
            if bounds not in self.walls:
                self.walls += (bounds,)
        self.install_power_gate((3520, ground+60), (3600, ground, 3632, ground+185))

    def update_sensor(self, cloaked, player_box):
        gate = self.sensor_gate
        if not gate:
            return
        if cloaked and gate in self.walls:
            self.walls = tuple(w for w in self.walls if w != gate)
        elif not cloaked and gate not in self.walls:
            l, b, r, t = player_box
            if r <= gate[0] or l >= gate[2] or b >= gate[3] or t <= gate[1]:
                self.walls += (gate,)

    def install_power_gate(self, node, gate):
        self.power_gate, self.power_node = gate, node
        self.powered = False
        if gate not in self.walls:
            self.walls += (gate,)

    def activate_power(self, x, y, radius):
        if self.power_node and math.dist((x, y), self.power_node) <= radius:
            self.powered = True
            self.walls = tuple(w for w in self.walls if w != self.power_gate)

    def load_textures(self):
        # Lazy loading keeps physics-only worlds independent of an SDL canvas.
        self.textures = {'background': scenery_image(self.background_file)}
        p.SDL_SetTextureColorMod(self.textures['background'].texture, *s.BACKGROUND_TINT)
        self.terrain = StoneTerrain(self.terrain_color)

    def follow(self, player):
        self.camera_x = max(0, min(self.width - s.WIDTH, player.x - s.WIDTH / 2))
        self.camera_y = max(0, min(self.height - s.HEIGHT, player.y - s.CAMERA_FOLLOW_HEIGHT))

    def track(self, player, dt):
        # Look into a run. A small vertical dead zone keeps short hops from
        # dragging the floor up and down, while long falls still stay in frame.
        lead = max(-100, min(100, player.vx * .28))
        target_x = player.x - s.WIDTH / 2 + lead
        screen_y = player.y - self.camera_y
        target_y = self.camera_y + screen_y - max(180, min(332, screen_y))
        target_x = max(0, min(self.width-s.WIDTH, target_x))
        target_y = max(0, min(self.height-s.HEIGHT, target_y))
        blend = 1 - math.exp(-10 * dt)
        self.camera_x += (target_x-self.camera_x)*blend
        self.camera_y += (target_y-self.camera_y)*blend

    def resolve(self, player, old_x, old_y):
        half = s.COLLISION_WIDTH / 2
        box = (old_x-half, old_y, old_x+half, old_y+s.COLLISION_HEIGHT)
        dx, dy = player.x-old_x, player.y-old_y
        mx, my, player.is_grounded = sweep_box(box, dx, dy, self.walls)
        if mx != dx:
            player.vx = 0
        if my != dy or player.is_grounded:
            player.vy = 0
        player.x, player.y = old_x+mx, old_y+my

    def attach_wall(self, player):
        player.wall_side = 0
        if player.is_grounded or player.fast_falling or player.wall_release > 0 or player.vy > 0:
            return
        direction = horizontal_direction(player.keys)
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

    def draw_background(self):
        # Show one panorama. Its far edge comes into view at the map boundary.
        background = self.textures['background']
        density = min(2, background.w/(s.WIDTH*1.15), background.h/(s.HEIGHT*1.15))
        w, h = round(s.WIDTH*density), round(s.HEIGHT*density)
        x = round((background.w-w) * self.camera_x / max(1, self.width-s.WIDTH))
        y = round((background.h-h) * self.camera_y / max(1, self.height-s.HEIGHT))
        background.clip_draw(x, y, w, h, s.WIDTH/2, s.HEIGHT/2, s.WIDTH, s.HEIGHT)

    def draw_terrain(self):
        blocks = ((0, 0, self.width, s.GROUND_Y),) + tuple(
            wall for wall in self.walls if wall != self.sensor_gate and wall not in self.chain_walls)
        self.terrain.set_blocks(blocks)
        self.terrain.draw(self.camera_x, self.camera_y)

    def draw_spikes(self, hazards):
        for left,bottom,right,top in hazards:
            left,right = left-self.camera_x,right-self.camera_x
            bottom,top = bottom-self.camera_y,top-self.camera_y
            if right < 0 or left > s.WIDTH or top < 0 or bottom > s.HEIGHT:
                continue
            image = scenery_image('spiked_barricade.png')
            height = top-bottom
            count = max(1, round((right-left)/(height*image.w/image.h)))
            width = (right-left)/count
            for i in range(count):
                image.draw(left+(i+.5)*width,bottom+height/2,width,height)

    def draw(self):
        if self.textures is None:
            self.load_textures()
        self.draw_background()
        self.draw_terrain()
        for ax, ay in self.anchors:
            x, y = ax-self.camera_x, ay-self.camera_y
            for dx, dy, ex, ey in ((-10,0,0,10),(0,10,10,0),(10,0,0,-10),(0,-10,-10,0)):
                p.draw_line(x+dx,y+dy,x+ex,y+ey,87,228,201)
        if self.sensor_gate:
            l, b, r, t = self.sensor_gate
            color = (217,80,110) if self.sensor_gate in self.walls else (96,75,126)
            for offset in (3, 10, 17):
                p.draw_line(l+offset-self.camera_x,b-self.camera_y,
                            l+offset-self.camera_x,t-self.camera_y,*color)
        if self.power_node:
            x, y = self.power_node
            x, y = x-self.camera_x, y-self.camera_y
            color = (66, 255, 202) if self.powered else (248, 172, 56)
            p.draw_rectangle(x-13, y-17, x+13, y+17, 38, 54, 64, filled=True)
            p.draw_rectangle(x-13, y-17, x+13, y+17, *color)
            for dx, dy, ex, ey in ((4, 12, -5, 0), (-5, 0, 5, 0), (5, 0, -4, -12)):
                p.draw_line(x+dx, y+dy, x+ex, y+ey, *color)
        if self.fragile_wall and self.fragile_wall in self.walls:
            left, _, _, top = self.fragile_wall
            x, y = left-self.camera_x, top-self.camera_y
            for dx, dy, ex, ey in ((30,0,11,-46),(11,-46,31,-60),(31,-60,8,-107)):
                p.draw_line(x+dx,y+dy,x+ex,y+ey,230,184,120)
