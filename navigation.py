"""Campaign cartography, local minimap and room arrival overlays."""
from dataclasses import dataclass
import math
import pico2d as p
import ui_art as art
import settings as s
from floorplan import PLANS
from campaign_rooms import ROOMS, checkpoint_position

INK = (12,20,26)
MUTED = (165,183,182)
PAPER = (237,236,221)
GOLD = (241,202,119)
SUPPLY_HINT = {
    'chain': 'CHAIN J  상층에 벽 세우기',
    'tail': 'TAIL I  갈고리를 앵커에 연결',
    'gauntlet': 'GAUNTLET K  균열 벽 파괴',
    'shadow': 'SHADOW I  보안선 통과',
    'shock': 'SHOCK K  전력 단자 가동',
}
# Map coordinates use world units (x right, y up). The printed plan supplies
# room placement only. Separate interiors need their own space on the atlas.
ATLAS_PLACEMENT = {
    'gauntlet': (870, 473),
    'chain_boss': (824, 6), 'tail_boss': (1489, 65),
    'gauntlet_boss': (1338, 451), 'shadow_boss': (588, 765), 'shock_boss': (1257, 722),
    'chain_cache': (366, 161), 'tail_cache': (1448, 244), 'gauntlet_cache': (1156, 377),
    'shadow_cache': (497, 606), 'shock_cache': (749, 869),
}
FULL = (14, 100, 958, 631)
LOCAL = (987, 569, 1243, 667)
OPEN_DOOR = (116, 216, 179)
LOCKED_DOOR = (182, 143, 98)
FOE = (251, 117, 96)
BEACON = (100, 194, 245)
MEDICAL = (146, 231, 184)


@dataclass(frozen=True)
class MapView:
    scale: float
    offset_x: float
    offset_y: float
    clip: tuple

    def point(self, x, y):
        return self.offset_x + x*self.scale, self.offset_y + y*self.scale

    def world_point(self, x, y):
        return (x-self.offset_x)/self.scale, (y-self.offset_y)/self.scale

    def visible_rect(self, rect):
        l,b = self.point(*rect[:2])
        r,t = self.point(*rect[2:])
        left,bottom,right,top = self.clip
        l,b,r,t = max(l,left),max(b,bottom),min(r,right),min(t,top)
        if l <= r and b <= t:
            return l,b,r,t

    def marker(self, x, y):
        point = self.point(x,y)
        if contains(self.clip, *point):
            return point


def contains(rect, x, y, margin=0):
    return rect[0]-margin <= x <= rect[2]+margin and rect[1]-margin <= y <= rect[3]+margin


def atlas_views():
    # All rooms share a single pixels-per-world-unit scale, including arenas
    # that used different horizontal and vertical scales on the paper drawing.
    origins = {}
    extent = []
    for key, plan in PLANS.items():
        paper_x, paper_y = ATLAS_PLACEMENT.get(key, plan.bounds[:2])
        l,b,r,t = plan.world_bounds
        x, y = paper_x*9, -paper_y*9
        origins[key] = (x-l, y-t)
        extent.append((x, y-(t-b), x+(r-l), y))
    left = min(rect[0] for rect in extent)
    bottom = min(rect[1] for rect in extent)
    right = max(rect[2] for rect in extent)
    top = max(rect[3] for rect in extent)
    l,b,r,t = FULL
    scale = min((r-l-26)/(right-left), (t-b-24)/(top-bottom))
    x0, y0 = (l+r-(left+right)*scale)/2, (b+t-(bottom+top)*scale)/2
    return {key: MapView(scale, x0+x*scale, y0+y*scale, FULL) for key,(x,y) in origins.items()}


def local_view(world):
    l,b,r,t = world.map_bounds
    left,bottom,right,top = LOCAL
    width, height = right-left, top-bottom
    scale = max(min(width/(r-l), height/(t-b)), min(width/(1.8*s.WIDTH), height/(1.6*s.HEIGHT)))
    # Small rooms fit in full. In a large room the crop follows the play camera.
    def center(low, high, span, target):
        if span >= high-low:
            return (low+high)/2
        return max(low+span/2, min(high-span/2, target))
    cx = center(l,r,width/scale,world.camera_x+s.WIDTH/2)
    cy = center(b,t,height/scale,world.camera_y+s.HEIGHT/2)
    return MapView(scale, (left+right)/2-cx*scale, (bottom+top)/2-cy*scale, LOCAL)


ATLAS_VIEWS = atlas_views()


def room_focus(plan):
    l,t,r,b = plan.bounds
    x,y = plan.landing((l+r)/2, (t+b)/2)
    return x, y+s.COLLISION_HEIGHT/2


FOCUS = {key:room_focus(plan) for key,plan in PLANS.items()}
POINTS = {key:ATLAS_VIEWS[key].point(*focus) for key,focus in FOCUS.items()}


def box(l,b,r,t,color):
    p.draw_rectangle(round(l),round(b),round(r),round(t),*color,filled=True)


def line(x,y,u,v,color):
    p.draw_line(round(x),round(y),round(u),round(v),*color)


def diamond(x,y,r,color):
    for dx,dy,ex,ey in ((0,r,r,0),(r,0,0,-r),(0,-r,-r,0),(-r,0,0,r)):
        line(x+dx,y+dy,x+ex,y+ey,color)


def medical_cross(x, y, radius, color):
    arm = max(1, radius//3)
    box(x-arm,y-radius,x+arm,y+radius,color)
    box(x-radius,y-arm,x+radius,y+arm,color)


def mark_floor(view, left, right, y, color):
    edge = view.visible_rect((left,y,right,y))
    if edge:
        line(*edge,color)


def draw_room(game, key, view, *, local=False):
    world = game.world_for_map(key)
    spec = ROOMS[key]
    selected = local or key == game.selected_room
    fill = tuple(24+c//(3 if selected else 5) for c in spec.color)
    edge = tuple(33+c//(2 if selected else 3) for c in spec.color)
    # The same air/solid boundary drives both charts. In particular a closed
    # gate or temporary wall cuts a real gap in the coloured passage.
    for rect in world.passages:
        visible = view.visible_rect(rect)
        if visible:
            box(*visible, fill)
            mark_floor(view, rect[0], rect[2], rect[1], edge)
    for l,b,r,t in world.ladders:
        x = (l+r)/2
        rail = view.visible_rect((x,b,x,t))
        if rail:
            line(*rail, (164,149,108))
    if not world.safe and not world.powered:
        for l,_,r,t in world.hazards:
            mark_floor(view,l,r,t,(178,115,86))
    if not world.safe:
        for x,y in world.scanners:
            point = view.marker(x,y)
            if point:
                diamond(*point,2,(215,128,171))
    for barrier in (world.fragile_wall, world.sensor_gate, world.power_gate):
        if barrier and barrier in world.walls:
            l,b,r,t = barrier
            x = (l+r)/2
            gate = view.visible_rect((x,b,x,t))
            if gate:
                line(*gate,LOCKED_DOOR)
    for l,_,r,t in world.chain_walls:
        mark_floor(view,l,r,t,(163,174,199))
    if world.power_node:
        point = view.marker(*world.power_node)
        if point:
            diamond(*point,2,OPEN_DOOR if world.powered else GOLD)
    for anchor in world.anchors:
        point = view.marker(*anchor)
        if point:
            diamond(*point,2,OPEN_DOOR)
    if world.terminal:
        point = view.marker(*world.terminal)
        if point:
            x,y = point
            box(x-2,y,x+2,y+4,BEACON)
    if spec.medkit:
        point = view.marker(*spec.medkit)
        if point:
            x,y = point
            medical_cross(x,y+2,3,MUTED if world.medkit_used else MEDICAL)
    if world.safe:
        point = view.marker(*checkpoint_position(key))
        if point:
            x,y = point
            box(x-2,y,x+2,y+4,BEACON)
    for door in spec.doors:
        point = view.marker(door.x,door.y)
        if point:
            x,y = point
            color = OPEN_DOOR if game.door_open(door, key) else LOCKED_DOOR
            box(x-1.5,y,x+1.5,y+(6 if local else 4),color)

    if not local and (spec.boss or spec.cache):
        x,y = view.point(*FOCUS[key])
        if spec.boss:
            for i in range(7):
                line(x-i,y+4-i,x+i,y+4-i,FOE)
        else:
            registered = game.records.get(key,{}).get('status') == 'complete'
            diamond(x,y,4,BEACON if registered else MUTED)
            if registered:
                box(x-1,y-1,x+1,y+1,BEACON)
    if key == game.room_id:
        for enemy in game.combat.enemies:
            point = view.marker(enemy.x,enemy.y)
            if enemy.hp and point:
                x,y = point
                box(x-2,y,x+2,y+4,FOE)


def player_marker(game, view):
    # The tip sits at the same foot position used for standing on platforms.
    x,y = view.point(game.player.x, game.player.y)
    for row in range(6):
        line(x-row,y+row,x+row,y+row,INK)
        if row:
            line(x-row+1,y+row,x+row-1,y+row,GOLD)
    line(x,y,x,y,GOLD)


def draw_link(start, end, color):
    x,y = start
    dx,dy = end[0]-x,end[1]-y
    length = math.hypot(dx,dy)
    for offset in range(0,math.ceil(length),7):
        a,b = offset/length,min(offset+4,length)/length
        line(x+dx*a,y+dy*a,x+dx*b,y+dy*b,color)


def draw_atlas(game):
    box(*FULL,INK)
    for key, spec in ROOMS.items():
        for door in spec.doors:
            if door.forward:
                reverse = next(d for d in ROOMS[door.to].doors if d.to == key)
                color = MUTED if game.selected_room in (key,door.to) else (99,127,130)
                draw_link(ATLAS_VIEWS[key].point(door.x,door.y),
                          ATLAS_VIEWS[door.to].point(reverse.x,reverse.y),color)
    for key, view in ATLAS_VIEWS.items():
        draw_room(game,key,view)
    player_marker(game,ATLAS_VIEWS[game.room_id])


def pick_room(game, x, y):
    if not contains(FULL,x,y):
        return None
    # At adjoining room edges the rounded portal pixel belongs to its door.
    for key, room in ROOMS.items():
        for door in room.doors:
            dx, dy = ATLAS_VIEWS[key].point(door.x, door.y)
            if (x, y) == (round(dx), round(dy)):
                return key
    for key, view in ATLAS_VIEWS.items():
        wx,wy = view.world_point(x,y)
        # Drawing rounds the edge to the nearest pixel. Its centre may be up to
        # half a pixel outside the mathematical floor, including at door pins.
        margin = .5/view.scale
        if (contains(PLANS[key].world_bounds,wx,wy,margin)
                and any(contains(rect,wx,wy,margin) for rect in game.world_for_map(key).passages)):
            return key
    return None


def direction_room(key, dx, dy):
    x,y = POINTS[key]
    neighbors = {door.to for door in ROOMS[key].doors}
    candidates = []
    for dest,(u,v) in POINTS.items():
        along = (u-x)*dx+(v-y)*dy
        side = abs((v-y)*dx-(u-x)*dy)
        if along > 0:
            # Prefer a real exit in the requested direction. At the edge of
            # the atlas the next room can also lie diagonally ahead.
            candidates.append((side > along, dest not in neighbors, along+2*side, dest))
    return min(candidates)[-1] if candidates else key


def status(game,key):
    if key == game.room_id:
        return game.status
    return game.session.get(key,game.records.get(key,{})).get('status','')


def warp_reason(game,key):
    if not ROOMS[key].cache:
        return '보급실에서 빠른 이동 가능'
    if game.records.get(key,{}).get('status') != 'complete':
        return '단말 가동 및 적 처치 필요'
    if game.status != 'complete':
        return '현재 방 클리어 필요'
    if not game.player.is_grounded:
        return '지상에서 이동 가능'
    if not game.combat.hp or not game.combat.is_out_of_combat():
        return '비전투 상태 필요'
    return ''


def draw_map(game,font):
    box(0,0,1280,720,INK)
    art.panel(0,0,1280,720,'hud')
    title = game.title_font or font
    title.draw(24,672,'월드맵',PAPER)
    font.draw(164,670,ROOMS[game.room_id].title+'   ·   현재 위치',GOLD)
    count = sum(rec['status']=='complete' for rec in game.records.values())
    font.draw(990,670,f'탐사 완료    {count:02d} / {len(ROOMS)}',GOLD)
    draw_atlas(game)
    x,y = POINTS[game.selected_room]
    for sign in (-1,1):
        line(x+sign*14,y-8,x+sign*14,y+8,GOLD)
        line(x+sign*14,y+8,x+sign*10,y+8,GOLD)
        line(x+sign*14,y-8,x+sign*10,y-8,GOLD)
    key = game.selected_room
    spec = ROOMS[key]
    art.panel(967,92,1272,636)
    art.divider(988,1248,613)
    font.draw(990,586,spec.region.upper() or '중앙 연결 구역',spec.color)
    title.draw(990,540,'보급실' if spec.cache else spec.title,PAPER)
    states = {'complete':'완전 클리어','partial':'단말 가동','uncleared':'탐사 중','':'미탐사'}
    font.draw(990,494,states[status(game,key)],MUTED)
    if status(game,key) == 'complete':
        font.draw(990,462,'현재 부활 지점' if key==game.last else '체크포인트 등록됨',(133,219,245))
    elif spec.cache:
        font.draw(990,462,SUPPLY_HINT[spec.region],GOLD)
    font.draw(990,417,'연결된 출입구',MUTED)
    for i,d in enumerate(spec.doors):
        font.draw(990,384-i*28,ROOMS[d.to].title,PAPER)
    reason = warp_reason(game,key)
    art.panel(982,106,1256,164,'iron' if reason else 'selected')
    font.draw(994,135,reason or 'Enter   보급실 이동',MUTED if reason else PAPER)
    for x,color,label in ((993,OPEN_DOOR,'열린 문'),(1105,LOCKED_DOOR,'잠긴 문')):
        box(x,189,x+4,198,color)
        font.draw(x+13,194,label,MUTED)
    font.draw(20,55,'금색 핀  내 위치    ▲ 보스실    ◇ 보급실    ■ 체크포인트    + 응급함    점선  방 연결',PAPER)
    font.draw(762,55,'클릭 / 방향키   구역 선택      Enter   빠른 이동      M   닫기',MUTED)


def draw_local(game,font):
    spec = ROOMS[game.room_id]
    world = game.player.world
    view = local_view(world)
    art.panel(969,532,1261,717,'hud')
    box(981,562,1249,674,INK)
    draw_room(game,game.room_id,view,local=True)
    # Corner ticks show the portion of the room currently on screen.
    l,b,r,t = world.map_bounds
    x,y = world.camera_x,world.camera_y
    frame = view.visible_rect((max(l,x), max(b,y), min(r,x+s.WIDTH), min(t,y+s.HEIGHT)))
    if frame:
        l,b,r,t = frame
        for x,dx in ((l,4),(r,-4)):
            for y,dy in ((b,4),(t,-4)):
                line(x,y,x+dx,y,MUTED)
                line(x,y,x,y+dy,MUTED)
    player_marker(game,view)
    remaining = sum(enemy.hp > 0 for enemy in game.combat.enemies)
    if game.status == 'complete':
        objective = '탐사 완료'
    elif spec.cache and not game.goal:
        objective = 'E  단말 가동'
    else:
        objective = '남은 적'
    font.draw(984,550,objective,MUTED)
    if remaining:
        font.draw(1150,550,f'◆  {remaining}',(251,134,109))
    font.draw(984,696,spec.title,PAPER)
    font.draw(1228,696,'M',GOLD)


def draw_boss_health(boss, font):
    left, right = 427, 895
    art.panel(left-12,640,right+12,708,'hud')
    font.draw(left+6,685,boss.kind.removesuffix('_boss').upper(),PAPER)
    box(left,653,right,665,INK)
    if boss.hit_flash:
        box(left+1,655,left+1+(right-left-2)*boss.hp_before_hit/boss.max_hp,663,GOLD)
    box(left+1,655,left+1+(right-left-2)*boss.hp/boss.max_hp,663,(190,69,72))
    for quarter in (1,2,3):
        x = left+(right-left)*quarter/4
        line(x,653,x,665,INK)


def draw_arrival(game,font):
    if game.arrival <= 0:
        return
    t = 1.8-game.arrival
    width = min(320, int(max(0,t)*1750),int(game.arrival*1750))
    art.panel(16,535,21+width,613)

    if width > 250:
        old = ROOMS[game.previous].title if game.previous else '탐사 시작'
        font.draw(37,590,old,MUTED)
        title = game.title_font or font
        title.draw(37,560,ROOMS[game.room_id].title,PAPER)

