from pathlib import Path

WIDTH, HEIGHT = 1280, 720
GROUND_Y = 80
PLAYER_START_X = WIDTH / 2
PLAYER_START_Y = GROUND_Y
MOVE_SPEED = 300.0
GRAVITY = 1800.0
JUMP_HEIGHT = 180.0
JUMP_SPEED = (2 * GRAVITY * JUMP_HEIGHT) ** 0.5
DASH_SPEED = 850.0
DASH_DURATION = 0.16
DASH_COOLDOWN = 0.6
PLAYER_HEIGHT = 150
COLLISION_WIDTH, COLLISION_HEIGHT = 48, 145
IMAGE_PATH = Path(__file__).resolve().parent / 'dummy.png'
# Equal-width cells preserve the poses' original scale and horizontal alignment.
# Both rows are anchored at their feet; coordinates use the bottom-left origin.
SPRITE_HEIGHT = 309
WALK_FRAMES = tuple((198 * i, 363, 198, SPRITE_HEIGHT) for i in range(8))
DASH_FRAMES = tuple((198 * i, 0, 198, SPRITE_HEIGHT) for i in range(8))
PLAYER_FRAME = WALK_FRAMES[0]
WALK_FPS = 12.0
BACKGROUND_COLOR = (40, 47, 61)
GROUND_COLOR = (95, 114, 104)
