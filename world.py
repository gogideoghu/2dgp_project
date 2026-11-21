"""Textured movement test map and camera."""
import math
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
    background_file = 'map_background_3000x2000.png'

    def __init__(self):
        self.walls = WALLS
        self.chain_walls = set()
        self.camera_x = 0
        self.camera_y = 0
        self.textures = None

    def load_textures(self):
        # Lazy loading keeps physics-only worlds independent of an SDL canvas.
        folder = s.IMAGE_PATH.parent / 'assets' / 'environment'
        self.textures = {name: p.load_image(str(folder / filename)) for name, filename in (
            ('floor', 'ground_surface_cross_section_seamless.jpg'),
            ('wall', 'foreground_wall_block_seamless.jpg'),
            ('platform', 'platform_block_gothic_seamless.jpg'), ('background', self.background_file))}
        # Keep the tiled scenery behind the collision tiles and characters.
        p.SDL_SetTextureColorMod(self.textures['background'].texture, *s.BACKGROUND_TINT)
        p.SDL_SetTextureColorMod(self.textures['wall'].texture, 184, 181, 176)

    def draw_tiles(self, image, crop, bounds, tile_width, tile_height):
        left, bottom, right, top = bounds
        visible_left = max(left, self.camera_x)
        visible_right = min(right, self.camera_x + s.WIDTH)
        visible_bottom = max(bottom, self.camera_y)
        visible_top = min(top, self.camera_y + s.HEIGHT)
        if visible_left >= visible_right or visible_bottom >= visible_top:
            return
        sx, sy, sw, sh = crop
        # Anchor rows to the upper collision surface so the floor's lip is visible.
        column = max(0, math.floor((visible_left - left) / tile_width))
        row = max(0, math.floor((top - visible_top) / tile_height))
        tile_top = top - row * tile_height
        while tile_top > visible_bottom:
            x = left + column * tile_width
            while x < visible_right:
                l, r = max(x, visible_left), min(x + tile_width, visible_right)
                b, t = max(tile_top - tile_height, visible_bottom), min(tile_top, visible_top)
                source_left = round(sx + (l-x) * sw/tile_width)
                source_bottom = round(sy + (b-tile_top+tile_height) * sh/tile_height)
                source_right = round(sx + (r-x) * sw/tile_width)
                source_top = round(sy + (t-tile_top+tile_height) * sh/tile_height)
                if source_right > source_left and source_top > source_bottom:
                    image.clip_draw(source_left, source_bottom, source_right-source_left,
                                    source_top-source_bottom, (l+r)/2-self.camera_x,
                                    (b+t)/2-self.camera_y, r-l, t-b)
                x += tile_width
            tile_top -= tile_height

    def follow(self, player):
        self.camera_x = max(0, min(self.width - s.WIDTH, player.x - s.WIDTH / 2))
        self.camera_y = max(0, min(self.height - s.HEIGHT, player.y - s.CAMERA_FOLLOW_HEIGHT))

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

    def draw_background(self):
        # Show one panorama. Its far edge comes into view at the map boundary.
        background = self.textures['background']
        density = min(2, background.w/s.WIDTH, background.h/s.HEIGHT)
        w, h = round(s.WIDTH*density), round(s.HEIGHT*density)
        x = round((background.w-w) * self.camera_x / max(1, self.width-s.WIDTH))
        y = round((background.h-h) * self.camera_y / max(1, self.height-s.HEIGHT))
        background.clip_draw(x, y, w, h, s.WIDTH/2, s.HEIGHT/2, s.WIDTH, s.HEIGHT)

    def draw(self):
        if self.textures is None:
            self.load_textures()
        self.draw_background()
        floor = self.textures['floor']
        self.draw_tiles(floor, (0, 0, floor.w, floor.h), (0, 0, self.width, s.GROUND_Y), 320, 320)
        for bounds in self.walls:
            if bounds in self.chain_walls:
                continue
            left, bottom, right, top = bounds
            image = self.textures['platform' if right-left > top-bottom else 'wall']
            self.draw_tiles(image, (0, 0, image.w, image.h), bounds, 256, 256)
