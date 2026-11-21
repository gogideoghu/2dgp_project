"""Export the game renderer's poses as transparent animated PNGs (requires Pillow)."""
import argparse
import ctypes
import io
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
import pico2d as p
from pico2d import pico2d as canvas
from characters import CHARACTERS, GROUND_SWINGS
from combat import Enemy
from display import game_canvas
from motion import STYLES, action_track
from player import Player
import settings as s


MOVEMENT = ('idle', 'walk', 'jump', 'fall', 'fast_fall', 'wall', 'wall_jump', 'land', 'dash')
SPECIAL = {
    'chain': ('chain_rise','chain_wall','chain_dash','slam','slam_recovery','windup',
              'warn_chain_rise','warn_chain_wall','warn_chain_dash','warn_slam'),
    'tail': ('grapple_cast','grapple_pull'),
    'gauntlet': ('gauntlet_offhand','gauntlet_knee','gauntlet_heavy','gauntlet_heavy_recovery',
                 'gauntlet_grab','gauntlet_lift','gauntlet_hold','gauntlet_jump','gauntlet_jump_end',
                 'gauntlet_down','gauntlet_down_end','gauntlet_forward','gauntlet_forward_end',
                 'gauntlet_back','gauntlet_back_end'),
}


def player_clips(actor):
    name = actor.character.name
    ground = GROUND_SWINGS.get(name, ('attack',))
    actions = (*MOVEMENT, *ground, 'parry','parry_success','hurt','grabbed','stunned','dead',
               *SPECIAL.get(name, ()))
    for action in actions:
        yield action, action, True
    if name != 'chain':  # CHAIN's airborne U enters slam directly.
        yield 'air_attack', 'attack', False
    if name == 'gauntlet':
        yield 'air_offhand', 'gauntlet_offhand', False
        yield 'gauntlet_jump_fall', 'gauntlet_jump', False


def draw_player(actor, action, elapsed, grounded):
    actor.animation, actor.frame_index = 'idle', 0
    actor.is_grounded, actor.vy = grounded, (350 if grounded else -350)
    if action in MOVEMENT:
        actor.animation, actor.animation_time = action, elapsed
        if action == 'walk':
            actor.frame_index = int(elapsed*s.WALK_FPS) % len(actor.character.frames)
        elif action == 'dash':
            actor.frame_index = min(3, int(4*elapsed/s.DASH_DURATION))
        elif action == 'jump':
            actor.frame_index = 0 if elapsed < .05 else (1 if elapsed < (s.JUMP_SPEED-120)/s.GRAVITY else 2)
        actor.draw()
    else:
        actor.draw(combat_state=action, combat_elapsed=elapsed, combat_facing=1)


def write_clip(archive, label, duration, loop, draw, rect, buffer, fps, anchor):
    frames = []
    count = max(3, math.ceil(duration*fps))
    for i in range(count):
        # Finite actions include their settled pose; loops omit the duplicate endpoint.
        elapsed = duration*i/(count if loop else count-1)
        p.SDL_SetRenderDrawColor(canvas.renderer, 0, 0, 0, 0)
        p.SDL_RenderClear(canvas.renderer)
        draw(elapsed)
        if p.SDL_RenderReadPixels(canvas.renderer, rect, p.SDL_PIXELFORMAT_RGBA32, buffer, rect.w*4) < 0:
            raise RuntimeError(p.SDL_GetError())
        frames.append(Image.frombytes('RGBa', (rect.w, rect.h), buffer.raw).convert('RGBA'))
    boxes = [im.getbbox() for im in frames]
    if any(box is None for box in boxes):
        raise ValueError(f'Empty frame: {label}')
    x = min(b[0] for b in boxes)-2
    y = min(b[1] for b in boxes)-2
    right = max(b[2] for b in boxes)+2
    bottom = max(b[3] for b in boxes)+2
    if min(x, y, rect.w-right, rect.h-bottom) < 0:
        raise ValueError(f'Cropped silhouette: {label}')
    frames = [im.crop((x,y,right,bottom)) for im in frames]
    ticks = [round(i*duration*1000/count) for i in range(count+1)]
    output = io.BytesIO()
    frames[0].save(output, format='PNG', save_all=True, append_images=frames[1:],
                   duration=[b-a for a,b in zip(ticks, ticks[1:])], loop=0 if loop else 1,
                   disposal=0, blend=0, compress_level=5)
    archive.writestr(label+'.png', output.getvalue())
    return {'anchor_from_top_left': [anchor[0]-rect.x-x, s.HEIGHT-anchor[1]-rect.y-y],
            'duration_ms': ticks[-1], 'loop': loop}


def export(path, fps):
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {}
    with game_canvas(windowed=True), ZipFile(path, 'w', compression=ZIP_STORED) as archive:
        target = p.SDL_CreateTexture(canvas.renderer,p.SDL_PIXELFORMAT_RGBA8888,p.SDL_TEXTUREACCESS_TARGET,s.WIDTH,s.HEIGHT)
        if not target or p.SDL_SetRenderTarget(canvas.renderer, target) < 0:
            raise RuntimeError(p.SDL_GetError())
        rect = p.SDL_Rect(190, 55, 900, 630)
        buffer = ctypes.create_string_buffer(rect.w*rect.h*4)
        anchor = (s.WIDTH//2, 235)
        try:
            for name in (*[c.name for c in CHARACTERS], 'melee','ranged'):
                if name in ('melee','ranged'):
                    enemy = Enemy(anchor[0], name)
                    enemy.y, enemy.facing = anchor[1], 1
                    clips = [(a,a,True) for a in ('idle','chase','windup','attack','recover','hurt','stunned','grabbed','dead')]
                    def draw(action, elapsed, grounded):
                        enemy.state, enemy.animation_time = action, elapsed
                        enemy.draw_sprite(0,0)
                else:
                    actor = Player(next(c for c in CHARACTERS if c.name == name))
                    actor.x, actor.y = anchor
                    actor.display_height, actor.wall_side = 220, 1
                    clips = player_clips(actor)
                    def draw(action, elapsed, grounded):
                        draw_player(actor, action, elapsed, grounded)
                for label, action, grounded in clips:
                    track = action_track(name, action, grounded)
                    seconds = track.seconds
                    if track.loop and action not in ('walk','chase'):
                        seconds /= STYLES[name][0]
                    if action == 'jump':
                        seconds = s.JUMP_SPEED/s.GRAVITY
                    key = name+'/'+label
                    manifest[key] = write_clip(archive, key, seconds, track.loop,
                                               lambda t: draw(action,t,grounded), rect,buffer,fps,anchor)
                print(name, flush=True)
            archive.writestr('clips.json', json.dumps(manifest, indent=2))
        finally:
            p.SDL_SetRenderTarget(canvas.renderer, None)
            p.SDL_DestroyTexture(target)
    print(f'Exported {len(manifest)} clips to {path}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--fps', type=int, choices=range(12,61), default=30, metavar='12..60')
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as folder:
        temporary = Path(folder) / args.output.name
        export(temporary, args.fps)
        temporary.replace(args.output)
