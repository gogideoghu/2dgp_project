import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import warnings


PREFERENCES = Path(__file__).with_name('vessel_settings.json')


def read_preferences():
    options = {'fullscreen': True, 'sound': True}
    try:
        data = json.loads(PREFERENCES.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return options
    if isinstance(data, dict):
        options.update({key: data[key] for key in options if isinstance(data.get(key), bool)})
    return options


def remember_fullscreen(enabled):
    options = read_preferences()
    options['fullscreen'] = enabled
    temporary = None
    try:
        with NamedTemporaryFile('w', encoding='utf-8', dir=PREFERENCES.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(options, stream)
        temporary.replace(PREFERENCES)
    except OSError as error:
        warnings.warn(f'Could not save display preference: {error}')
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


WIDTH, HEIGHT = 1280, 720
WORLD_HEIGHT = 1100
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
DASH_JUMP_WINDOW = 0.15
DASH_JUMP_BOOST = 600.0
AIR_BOOST_DECAY = 2.5
WALL_CONTACT_DISTANCE = 5.0
WALL_SLIDE_SPEED = 60.0
# Start following slightly above ground so a normal jump also moves the view.
CAMERA_FOLLOW_HEIGHT = HEIGHT * .32
WALL_JUMP_PUSH = 240.0
WALL_JUMP_RELEASE = 0.20
FAST_FALL_SPEED = 1200.0
TAIL_ATTACK_RISE = 80.0
CHAIN_SLAM_SPEED = 1400.0
CHAIN_SLAM_RADIUS = 180.0
CHAIN_SLAM_DAMAGE = 40
CHAIN_SLAM_RECOVERY = 0.35
CHAIN_SLAM_GRAB_DAMAGE = 12
CHAIN_RISE_DAMAGE = 30
CHAIN_RISE_SPEED = 680.0
CHAIN_RISE_DURATION = .34
CHAIN_RISE_REACH = 125
CHAIN_RISE_COOLDOWN = .75
CHAIN_DASH_SPEED = 900.0
CHAIN_DASH_DURATION = .42
CHAIN_DASH_DAMAGE = 20
CHAIN_DASH_PUSH_SPEED = 1050.0
CHAIN_DASH_WALL_DAMAGE = 35
CHAIN_DASH_WALL_STUN = 1.0
CHAIN_DASH_COOLDOWN = 1.0
CHAIN_WALL_DAMAGE = 25
CHAIN_WALL_REACH = 180
CHAIN_WALL_DISTANCE = 270
CHAIN_WALL_WIDTH = 90
CHAIN_WALL_HEIGHT = 240
CHAIN_WALL_DURATION = 5.0
CHAIN_WALL_RISE_TIME = .30
CHAIN_WALL_COOLDOWN = 3.0
CHAIN_WALL_CAST_DURATION = .22
PARRY_WINDOW = 0.30
PARRY_RECOVERY = 0.45
STAMINA_RECOVERY_INTERVAL = 1.0
# Basic attacks use only windup and impact frames; source-sheet recovery poses
# are not played.
ATTACK_ANIMATION_DURATION = 0.22
BASIC_ATTACK_DAMAGE = 25
BASIC_ATTACK_WINDUP = .10
TAIL_GRAPPLE_SPEED = 1100.0
TAIL_GRAPPLE_PULL_SPEED = 1050.0
TAIL_GRAPPLE_RANGE = 560.0
TAIL_GRAPPLE_DURATION = 0.75
TAIL_GRAPPLE_COOLDOWN = 0.70
TAIL_GRAPPLE_HIT_RADIUS = 34.0
TAIL_GRAPPLE_DAMAGE = 18
TAIL_GRAPPLE_STUN = 0.55
# Visual launch anchor: tail's casting hand, relative to the collision feet.
TAIL_GRAPPLE_HAND_X = 43.0
TAIL_GRAPPLE_HAND_Y = 80.0
PLAYER_HEIGHT = 150
COLLISION_WIDTH, COLLISION_HEIGHT = 48, 145
IMAGE_PATH = Path(__file__).resolve().parent / 'dummy.png'
WALK_FPS = 12.0
WALL_POSE_FPS = 5.0
LANDING_POSE_TIME = 0.10
BACKGROUND_COLOR = (40, 47, 61)
# pico2d equivalent of a SpriteRenderer color tint for distant scenery.
BACKGROUND_TINT = (195, 195, 195)
GROUND_COLOR = (95, 114, 104)
BOSS_SKILL_DAMAGE_SCALE = .65
BOSS_FOLLOWUP_DAMAGE_SCALE = .45
CHAIN_BOSS_WARNING = .52
CHAIN_BOSS_COMBO_WARNING = .28
CHAIN_BOSS_RECOVERY = .85
CHAIN_BOSS_WALL_STUN = .40

# Provisional GAUNTLET tuning (seconds, pixels and pixels/second).
GAUNTLET_GRAB_REACH = 92
GAUNTLET_GRAB_WINDUP = .12
GAUNTLET_LIFT_TIME = .23
GAUNTLET_HOLD_TIME = 2.0
GAUNTLET_GRAB_COOLDOWN = 1.0
GAUNTLET_GRAB_BOSSES = False
GAUNTLET_HAND_X, GAUNTLET_HAND_Y = 30, 115
GAUNTLET_SLAM_SPEED = 1050
GAUNTLET_JUMP_SPEED = 860
GAUNTLET_RUSH_SPEED, GAUNTLET_RUSH_TIME = 720, .32
GAUNTLET_RUSH_WALL_DAMAGE = 55
GAUNTLET_THROW_VX, GAUNTLET_THROW_VY = 620, 210
GAUNTLET_FINISH_WINDUP = .16
GAUNTLET_FINISH_RECOVERY = .20
GAUNTLET_IMPACT_DAMAGE = {'down': 28, 'jump': 35, 'back': 30}
GAUNTLET_KNEE_SPEED, GAUNTLET_KNEE_REACH = 720, 76
GAUNTLET_KNEE_WINDUP, GAUNTLET_KNEE_ACTIVE, GAUNTLET_KNEE_RECOVERY = .10, .13, .18
GAUNTLET_KNEE_DAMAGE, GAUNTLET_KNEE_COOLDOWN = 22, .85
GAUNTLET_HEAVY_WINDUP, GAUNTLET_HEAVY_RECOVERY = .55, .32
GAUNTLET_HEAVY_DAMAGE, GAUNTLET_HEAVY_REACH, GAUNTLET_HEAVY_COOLDOWN = 40, 120, 1.25
GAUNTLET_BOSS_HP, GAUNTLET_BOSS_AGGRO = 250, 550
GAUNTLET_BOSS_HEIGHT_RANGE = 95
GAUNTLET_BOSS_WARNING = .38
GAUNTLET_BOSS_GRAB_REACH = 72
GAUNTLET_BOSS_PAUSE, GAUNTLET_BOSS_HOLD = .90, .12
GAUNTLET_BOSS_ACTIONS = ('attack', 'gauntlet_grab', 'gauntlet_knee', 'gauntlet_heavy')
GAUNTLET_BOSS_FINISHES = ('down', 'forward', 'back', 'jump')
