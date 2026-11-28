"""Fixed connections and collision layouts for the Vessel world map."""
import math
import pico2d as p
from dataclasses import dataclass, field
from functools import lru_cache
from world import World
from controls import DOWN_KEYS, UP_KEYS
from floorplan import PLANS, LINKS, open_rectangles
import settings as s

G = s.GROUND_Y
REGIONS = {
    'chain': ('격납고 잔해', (252, 143, 153)),
    'tail': ('공중 작업장', (207, 153, 251)),
    'gauntlet': ('붕괴 채굴장', (252, 176, 93)),
    'shadow': ('감시 연구동', (155, 146, 241)),
    'shock': ('전력 제어 시설', (77, 220, 230)),
}
NEUTRAL = (182, 204, 202)

# Feet in floor-plan coordinates. Keep the original melee and ranged slots
# first in veteran rooms so previously saved damage follows the same enemies.
ENCOUNTERS = {
    'start': ((245, 571, 'melee'),),
    'outer': ((395, 567, 'melee'), (474, 572, 'ranged'), (442, 572, 'melee')),
    'chain': ((298, 373, 'melee'), (784, 326, 'ranged'), (664, 370, 'melee'),
              (898, 278, 'ranged'), (731, 140, 'melee')),
    'tail': ((1003, 371, 'melee'), (1302, 330, 'ranged'), (1075, 289, 'melee'),
             (1166, 221, 'ranged'), (1220, 334, 'melee'), (1388, 126, 'melee')),
    'gauntlet': ((1054, 610, 'melee'), (1254, 610, 'ranged'), (876, 577, 'melee'),
                 (994, 577, 'ranged'), (1124, 610, 'melee')),
    'shadow': ((229, 751, 'melee'), (447, 853, 'ranged'), (621, 692, 'melee'),
               (453, 738, 'melee'), (279, 686, 'ranged'), (322, 807, 'melee')),
    'shock': ((873, 824, 'melee'), (1136, 780, 'ranged'), (1037, 850, 'melee'),
              (836, 689, 'ranged'), (1055, 710, 'melee')),
}

# One field cabinet per approach or exploration room, at the end of a detour.
MEDKITS = {
    'start': (91, 558), 'outer': (344, 573), 'hub': (946, 534),
    'chain': (925, 229), 'tail': (1411, 202), 'gauntlet': (1316, 610),
    'shadow': (263, 890), 'shock': (1052, 890),
}
MEDKIT_HP = 15


@dataclass(frozen=True)
class Door:
    to: str
    x: int
    y: int = G
    bonus: bool = False
    forward: bool = False


@dataclass
class Room:
    title: str
    width: int
    region: str = ''
    foes: tuple = ()
    boss: str = ''
    cache: bool = False
    doors: list = field(default_factory=list)
    medkit: tuple = None

    @property
    def color(self):
        return REGIONS[self.region][1] if self.region else NEUTRAL


def layout():
    rooms = {}
    names = {'start':'기지 잔해','outer':'외곽 통로','hub':'중앙 허브'}
    for key,plan in PLANS.items():
        region,_,kind = key.partition('_')
        title = names.get(key) or REGIONS[region][0]
        if kind == 'boss':
            title = region.upper()+' 보스실'
        elif kind == 'cache':
            title += ' · 보급실'
        _,_,r,b = plan.bounds
        foes = tuple((*plan.landing(x, y), enemy) for x, y, enemy in ENCOUNTERS.get(key, ()))
        if kind == 'cache':
            foes = ((plan.world(r-12,b)[0],G,'melee'),)
        rooms[key] = Room(title,plan.world_bounds[2]+180,
                          region if region in REGIONS else '',foes=foes,
                          boss=region if kind=='boss' else '',cache=kind=='cache',
                          medkit=plan.world(*MEDKITS[key]) if key in MEDKITS else None)
    for a,b,entry,back in LINKS:
        rooms[a].doors.append(Door(b,*PLANS[a].landing(*entry),bonus=b.endswith('_cache'),forward=True))
        rooms[b].doors.append(Door(a,*PLANS[b].landing(*back)))
    return rooms


ROOMS = layout()


@lru_cache(maxsize=None)
def checkpoint_position(room_id):
    plan = PLANS[room_id]
    if ROOMS[room_id].boss or ROOMS[room_id].cache:
        return plan.landing(plan.bounds[0]+12,plan.bounds[3])
    points = {'start':(132,495),'outer':(491,549),'hub':(722,520),'chain':(472,242),
              'tail':(1375,312),'gauntlet':(1090,503),'shadow':(344,660),'shock':(988,828)}
    return plan.landing(*points[room_id])


class RegionWorld(World):
    def __init__(self, room_id, memory=None):
        super().__init__()
        self.room_id = room_id
        spec = ROOMS[room_id]
        self.terrain_color = spec.color
        self.width = spec.width
        plan = PLANS[room_id]
        self.map_bounds = plan.world_bounds
        self._mapped_walls = plan.walls
        self._passages = plan.passages
        self.terminal = (750, G) if spec.cache else None
        self.medkit_used = bool(memory and memory.get('medkit_used'))
        self.height = max(s.HEIGHT,plan.world(0,plan.bounds[1])[1]+160)
        self.walls = plan.walls
        def rect(l,t,r,b):
            return (*plan.world(l,b),*plan.world(r,t))
        def ladder(l,t,r,b):
            cx, bottom = plan.world((l+r)/2,b)
            _, top = plan.world(l,t)
            return (cx-36,bottom,cx+36,top)
        # Surveyed equipment and hazards share the same origin as collisions and the HUD.
        self.ladders = tuple(ladder(*v) for v in {
            'chain':((411,272,426,373),(677,184,694,373),(752,137,766,373),
                     (821,276,836,326),(839,227,854,278)),
            'tail':((1038,286,1052,371),(1098,225,1113,289),(1207,154,1222,227),
                    (1296,125,1311,295),(1400,124,1415,202)),
            'gauntlet':((1229,458,1244,610),(1011,522,1026,610)),
            'shadow':((543,738,558,853),(408,683,424,853),(173,749,187,890)),
            'shock':((853,686,868,827),(990,779,1004,850)),
        }.get(room_id,()))
        self.hazards = tuple(rect(*v) for v in {
            'start':((186,562,209,571),),'outer':((350,565,375,573),),
            'chain':((307,365,352,373),(580,365,632,373),(851,270,877,278)),
            'tail':((1017,363,1032,371),(1140,325,1190,334)),
            'gauntlet':((1170,602,1216,610),),'shadow':((314,849,328,853),(475,846,495,853)),
            'shock':((907,843,959,850),(1060,882,1198,890),(927,718,1030,723))
        }.get(room_id,()))
        if room_id == 'tail':
            self.anchors = tuple(plan.world(x,y) for x,y in ((1088,275),(1120,223),(1196,201),(1225,143)))
        if room_id == 'gauntlet':
            self.fragile_wall = rect(1148,476,1154,511)
            self.walls += (self.fragile_wall,)
        if room_id == 'shadow':
            self.sensor_gate = rect(575,696,578,738)
            self.walls += (self.sensor_gate,)
        if room_id == 'shock':
            self.sensor_gate = rect(1228,753,1231,780)
            self.walls += (self.sensor_gate,)
            self.install_power_gate(plan.world(930,836),rect(955,823,959,850))
        self.scanners = tuple(plan.world(x,y) for x,y in ((282,747),(192,857))) if room_id=='shadow' else ()
        self.safe = False
        self.scan_time = 0.
        if memory:
            self.safe = memory.get('status') == 'complete'
            if room_id == 'shock' and memory.get('authorized'):
                self.unlock_sensor()
            if self.fragile_wall and memory.get('broken'):
                self.walls = tuple(w for w in self.walls if w != self.fragile_wall)
                self.fragile_wall = None
            if self.power_node and memory.get('powered'):
                self.activate_power(*self.power_node, 1)

    @property
    def passages(self):
        # Collision changes replace the tuple, including individual frames of a rising wall.
        if self.walls is not self._mapped_walls:
            self._passages = open_rectangles(self.map_bounds, self.walls)
            self._mapped_walls = self.walls
        return self._passages

    def unlock_sensor(self):
        self.walls = tuple(w for w in self.walls if w != self.sensor_gate)
        self.sensor_gate = None

    def activate_power(self,x,y,radius):
        was_on = self.powered
        super().activate_power(x,y,radius)
        if self.room_id == 'shock' and self.powered and not was_on:
            plan = PLANS['shock']
            self.walls += ((*plan.world(1062,886),*plan.world(1196,882)),)

    def scan_center(self):
        return self.scanners[0][0] + 170 + 75*math.sin(self.scan_time*1.2)

    def passed_cache_sensor(self, player):
        left, bottom, _, _ = player.get_bb()
        _, floor, gate_end, _ = self.sensor_gate
        return gate_end <= left <= gate_end+110 and floor <= bottom < floor+180

    def detected(self, player):
        if self.safe:
            return False
        for x,y in self.scanners:
            reach = self.scan_center()-self.scanners[0][0]
            dx = player.x-x
            if 0 <= dx <= reach and abs(player.y+55-y) <= 35+dx*.35:
                return True
        return False

    def ladder_at(self, x, y):
        return next((ladder for ladder in self.ladders
                     if ladder[0]-6 <= x <= ladder[2]+6 and ladder[1]-32 <= y <= ladder[3]+10), None)

    def climb(self, player, dt):
        direction = bool(player.keys & UP_KEYS) - bool(player.keys & DOWN_KEYS)
        if not direction:
            return
        x,y = player.x,player.y
        ladder = self.ladder_at(x,y)
        if ladder:
            _,bottom,_,top = ladder
            player.y = min(top+10,max(bottom-32,y+direction*400*dt))
            player.vy = 0
            player.fast_falling = player.is_grounded = False
            self.resolve(player,x,y)

    def draw(self):
        super().draw()
        for l,b,r,t in self.ladders:
            l,r,b,t = l-self.camera_x,r-self.camera_x,b-self.camera_y,t-self.camera_y
            if r < 0 or l > s.WIDTH or t < 0 or b > s.HEIGHT:
                continue
            for x in (l,r):
                p.draw_rectangle(x-4,b,x+4,t,39,39,36,filled=True)
                p.draw_rectangle(x-3,b,x+1,t,99,87,68,filled=True)
                p.draw_line(x-2,b,x-2,t,137,119,92)
            first = round(b+12)
            first += max(0, math.ceil((-4-first)/30))*30
            for y in range(first,min(round(t)-4,s.HEIGHT+4),30):
                p.draw_rectangle(l,y-2,r,y+2,67,65,57,filled=True)
                p.draw_line(l+2,y+2,r-2,y+2,153,143,121)
        if not self.safe:
            for x,y in self.scanners:
                reach = self.scan_center()-self.scanners[0][0]
                for offset in range(-80,81,12):
                    p.draw_line(x-self.camera_x,y-self.camera_y,x+reach-self.camera_x,
                                y+offset-self.camera_y,183,84,154)
        if not self.safe and not self.powered:
            if self.room_id == 'shock':
                for left,bottom,right,top in self.hazards:
                    for x in range(left,right,16):
                        y = top-self.camera_y
                        h = 9*math.sin(x+self.scan_time*22)
                        p.draw_line(x-self.camera_x,y+h,x+8-self.camera_x,y-h,85,207,255)
                        p.draw_line(x+8-self.camera_x,y-h,x+16-self.camera_x,y+h,85,207,255)
            else:
                self.draw_spikes(self.hazards)
