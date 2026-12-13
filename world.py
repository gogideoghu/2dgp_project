"""Shared collision, camera and scenery for side-scrolling levels."""
import math
from functools import lru_cache
import pico2d as p
import settings as s
from terrain_render import StoneTerrain
from controls import horizontal_direction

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


def follow_axis(current, target, dt, rate, margin):
    """Ease toward a real position without passing it or losing sight of the hero."""
    distance = target - current
    if abs(distance) < 0.25:
        return target
    # Close large gaps more promptly. Keep the final approach gentle after landing.
    response = rate + 8 * min(1, (distance / margin) ** 2)
    remaining = distance * math.exp(-response * dt)
    return target - max(-margin, min(margin, remaining))


class World:
    base_walls = ()
    camera_height = s.CAMERA_FOLLOW_HEIGHT
    background_file = 'vessel_vaults.png'
    terrain_color = (182, 204, 202)

    def __init__(self):
        self.walls = self.base_walls
        self.chain_walls = set()
        self.fragile_wall = self.sensor_gate = None
        self.anchors = ()
        self.power_gate = None
        self.power_node = None
        self.powered = False
        self.camera_x = 0
        self.camera_y = 0
        self._rise_speed = self._pan_speed = 0.0
        self.textures = None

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
        # Establish the initial view before the first simulation tick.
        self.track(player, snap=True)

    def pan_horizontal(self, center, dt):
        target = max(center - 56, min(self.camera_x, center + 56))
        eased = follow_axis(self.camera_x, target, dt, rate=8, margin=270)
        # Pulls and knockbacks can move the body hundreds of pixels in one tick.
        # Accelerate into the pan, but stop as soon as the player is back inside.
        direction = 1 if eased > self.camera_x else -1
        speed = min(840, max(0, direction * self._pan_speed) + 4200 * dt)
        x = self.camera_x + direction * min(abs(eased - self.camera_x), speed * dt)
        return max(center - 420, min(center + 420, x))

    def pan_vertical(self, player, target, dt):
        if not player.is_grounded:
            if player.fast_fall_requested or player.fast_falling:
                # Cancel a climb immediately on DOWN, even before the next physics step.
                target = min(target, self.camera_y)
            else:
                target = max(target - s.JUMP_HEIGHT - 8, min(self.camera_y, target))
        if target <= self.camera_y:
            # Never lead the feet on descent. Limit the gap on deep drops.
            return follow_axis(self.camera_y, target, dt, rate=7, margin=145)

        # Ease into a higher landing, keeping room for the head on repeated jumps.
        speed = min(self._rise_speed + 2700 * dt, 440 if player.is_grounded else 900)
        eased = follow_axis(self.camera_y, target, dt, rate=7, margin=160)
        headroom = player.y + s.PLAYER_HEIGHT + 48 - s.HEIGHT
        return max(headroom, min(eased, self.camera_y + speed * dt))

    def track(self, player, snap=False, dt=1/120):
        if not snap and dt <= 0:
            return
        x = player.x - s.WIDTH / 2
        y = player.y - self.camera_height
        if not snap:
            x = self.pan_horizontal(x, dt)
            y = self.pan_vertical(player, y, dt)
        x = max(0, min(self.width - s.WIDTH, x))
        y = max(0, min(self.height - s.HEIGHT, y))
        self._pan_speed = 0.0 if snap else (x - self.camera_x) / dt
        self._rise_speed = 0.0 if snap else max(0.0, (y - self.camera_y) / dt)
        self.camera_x, self.camera_y = x, y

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
